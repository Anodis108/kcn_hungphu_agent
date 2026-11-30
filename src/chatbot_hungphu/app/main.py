import json
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config, history
from .agent import run_agent, stream_agent
from .auth import AuthError, verify

app = FastAPI(title="KCN Hưng Phú — Chatbot")

# CORS: khi FE tách sang host riêng, trình duyệt gọi API cross-origin. Cho phép theo
# CORS_ORIGINS ("*" nội bộ). App không dùng cookie nên không bật allow_credentials
# (với "*" trình duyệt cũng cấm credentials) — auth khi cần đi qua header Authorization.
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

_STATIC = Path(__file__).resolve().parent / "static"
if config.SERVE_STATIC:
    app.mount("/static", StaticFiles(directory=_STATIC), name="static")


def _user(request: Request) -> dict | None:
    try:
        return verify(request.headers.get("authorization"))
    except AuthError as e:
        raise HTTPException(status_code=e.status, detail=e.msg)


class ChatIn(BaseModel):
    message: str
    session_id: str | None = None
    history: list | None = None  # only used when history persistence is disabled
    lang: str | None = None  # "vi" | "en"


class FeedbackIn(BaseModel):
    message_id: int
    rating: int  # 1 = 👍, -1 = 👎
    category: str | None = None
    note: str | None = None


@app.get("/")
def index():
    # FE gộp: trả trang chat. FE tách (SERVE_STATIC=false): "/" chỉ là mốc kiểm tra API.
    if config.SERVE_STATIC:
        return FileResponse(_STATIC / "index.html")
    return {"service": "kcn-chatbot-api", "ok": True, "docs": "/docs"}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/sessions")
def sessions(request: Request):
    u = _user(request)
    return {"sessions": history.list_sessions(u["user_id"]) if u else []}


@app.get("/sessions/{session_id}")
def session_messages(session_id: str, request: Request):
    u = _user(request)
    if not u:
        return {"messages": []}
    if not history.owns(session_id, u["user_id"]):
        raise HTTPException(404, "không tìm thấy hội thoại")
    return {"messages": history.get_messages(session_id, u["user_id"])}


@app.delete("/sessions/{session_id}")
def session_delete(session_id: str, request: Request):
    u = _user(request)
    if not u:
        raise HTTPException(401, "cần đăng nhập")
    if not history.delete_session(session_id, u["user_id"]):
        raise HTTPException(404, "không tìm thấy hội thoại")
    return {"ok": True}


@app.post("/ask")
def ask(body: ChatIn, request: Request):
    _user(request)
    return {"answer": run_agent(body.message, body.history)}


@app.post("/feedback")
def feedback(body: FeedbackIn, request: Request):
    u = _user(request)
    if not u:
        raise HTTPException(401, "cần đăng nhập")
    if body.rating not in (-1, 1):
        raise HTTPException(422, "rating phải là 1 hoặc -1")
    if not history.save_feedback(u["user_id"], body.message_id, body.rating, body.category, body.note):
        raise HTTPException(404, "không tìm thấy tin nhắn")
    return {"ok": True}


def _charts_recap(charts: list) -> str:
    """Gói gọn số liệu của (các) biểu đồ đã vẽ thành 1 dòng để nhét lại vào history.
    Nhờ đó câu tiếp theo ("đổi sang biểu đồ tròn") tái dùng ĐÚNG số cũ, không phải
    truy vấn lại hay bịa. Chỉ dùng cho assistant-message CÓ chart."""
    parts: list[str] = []
    for c in charts or []:
        try:
            labels = c.get("labels") or []
            series = c.get("series") or []
            data = (series[0].get("data") if series else []) or []
            pairs = ", ".join(f"{l}={v}" for l, v in zip(labels, data))
            title = c.get("title") or ""
            parts.append(f"[biểu đồ đã vẽ — type={c.get('type')}"
                         f"{'; ' + title if title else ''}; số liệu: {pairs}]")
        except Exception:  # noqa: BLE001
            continue
    return "\n".join(parts)


def _history_for_model(msgs: list[dict]) -> list[dict]:
    """Stored history for the model: role + content. Với assistant-message từng vẽ
    biểu đồ, đính kèm bản tóm tắt số liệu biểu đồ (charts KHÔNG tự nằm trong content)
    để follow-up đổi/định dạng lại biểu đồ dùng đúng dữ liệu. Message không có chart
    giữ nguyên → không ảnh hưởng các phần hội thoại khác."""
    out: list[dict] = []
    for m in msgs:
        content = m.get("content") or ""
        charts = m.get("charts") or []
        if m.get("role") == "assistant" and charts:
            recap = _charts_recap(charts)
            if recap:
                content = (content + "\n" + recap).strip()
        out.append({"role": m["role"], "content": content})
    return out


@app.post("/chat")
def chat(body: ChatIn, request: Request):
    """Streaming answer over SSE, persisted per account when history is enabled."""
    u = _user(request)

    session_id = body.session_id
    prior: list[dict] = []
    if u:
        if session_id and history.owns(session_id, u["user_id"]):
            prior = _history_for_model(history.get_messages(session_id, u["user_id"]))
        else:
            session_id = history.create_session(u["user_id"], body.message)
        history.append_message(session_id, "user", body.message)
        history.rename_if_default(session_id, body.message)
    else:
        prior = body.history or []

    def gen():
        # AG-UI-compatible SSE: RUN_STARTED → TEXT_MESSAGE_* + CUSTOM(chart) → RUN_FINISHED.
        run_id = uuid.uuid4().hex
        msg_id = uuid.uuid4().hex

        def sse(ev: dict) -> str:
            return f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"

        yield sse({"type": "RUN_STARTED", "threadId": session_id, "runId": run_id})
        yield sse({"type": "TEXT_MESSAGE_START", "messageId": msg_id, "role": "assistant"})
        answer_parts: list[str] = []
        charts: list = []
        try:
            for event in stream_agent(body.message, prior, body.lang):
                if "delta" in event:
                    answer_parts.append(event["delta"])
                    yield sse({"type": "TEXT_MESSAGE_CONTENT", "messageId": msg_id, "delta": event["delta"]})
                elif "chart" in event:
                    charts.append(event["chart"])
                    yield sse({"type": "CUSTOM", "name": "chart", "value": event["chart"]})
                elif "error" in event:
                    yield sse({"type": "RUN_ERROR", "error": event["error"]})
        except Exception as e:  # noqa: BLE001
            yield sse({"type": "RUN_ERROR", "error": str(e)})
        yield sse({"type": "TEXT_MESSAGE_END", "messageId": msg_id})
        if u and session_id:
            try:
                mid = history.append_message(session_id, "assistant", "".join(answer_parts), charts)
                yield sse({"type": "CUSTOM", "name": "message_persisted", "value": {"id": mid, "messageId": msg_id}})
            except Exception:  # noqa: BLE001
                pass
        yield sse({"type": "RUN_FINISHED", "threadId": session_id, "runId": run_id})
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )
