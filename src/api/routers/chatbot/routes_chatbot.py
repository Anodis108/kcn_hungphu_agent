"""API song song chạy nguyên lõi chatbot-hung-phu (text-to-SQL + tool) để so sánh với /api/agent/stream."""

from __future__ import annotations

import json
import uuid

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from src.chatbot_hungphu.app.agent import run_agent, stream_agent

router = APIRouter(prefix="/api/chatbot", tags=["chatbot"])


class ChatIn(BaseModel):
    message: str
    session_id: str | None = None
    history: list | None = None
    lang: str | None = None


def _sse(ev: dict) -> str:
    return f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"


@router.post("/ask")
def ask(body: ChatIn) -> dict:
    """Trả lời một lần (không stream)."""
    return {"answer": run_agent(body.message, body.history)}


@router.post("/chat")
def chat(body: ChatIn) -> StreamingResponse:
    """SSE kiểu AG-UI như chatbot gốc; stateless (history do client gửi)."""

    def gen():
        run_id, msg_id = uuid.uuid4().hex, uuid.uuid4().hex
        yield _sse({"type": "RUN_STARTED", "threadId": body.session_id, "runId": run_id})
        yield _sse({"type": "TEXT_MESSAGE_START", "messageId": msg_id, "role": "assistant"})
        try:
            for event in stream_agent(body.message, body.history or [], body.lang):
                if "delta" in event:
                    yield _sse({"type": "TEXT_MESSAGE_CONTENT", "messageId": msg_id, "delta": event["delta"]})
                elif "chart" in event:
                    yield _sse({"type": "CUSTOM", "name": "chart", "value": event["chart"]})
                elif "error" in event:
                    yield _sse({"type": "RUN_ERROR", "error": event["error"]})
        except Exception as e:  # noqa: BLE001
            yield _sse({"type": "RUN_ERROR", "error": str(e)})
        yield _sse({"type": "TEXT_MESSAGE_END", "messageId": msg_id})
        yield _sse({"type": "RUN_FINISHED", "threadId": body.session_id, "runId": run_id})
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )
