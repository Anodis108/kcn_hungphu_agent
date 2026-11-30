import json
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Iterator

from openai import OpenAI

from . import config
from .charts import build_chart
from .prompts import SYSTEM_PROMPT
from .tools import run_sql
from .usage_log import log_usage

client = OpenAI(base_url=config.LLM_BASE_URL, api_key=config.LLM_API_KEY)

# Bật/tắt "thinking" qua chat_template_kwargs cho model chạy chat-template (vLLM/llama.cpp: Qwen3,
# Nemotron…). None = không gửi → an toàn cho DeepSeek. Truyền qua extra_body của mọi lời gọi create().
if config.LLM_ENABLE_THINKING:
    _EXTRA_BODY = {"chat_template_kwargs": {"enable_thinking": True}}
elif config.LLM_DISABLE_THINKING:
    _EXTRA_BODY = {"chat_template_kwargs": {"enable_thinking": False}}
else:
    _EXTRA_BODY = None

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "run_sql",
            "description": (
                "Chạy MỘT câu SELECT PostgreSQL (chỉ đọc) trên MỘT database và trả về các dòng dạng JSON. "
                "Hệ thống gồm NHIỀU database tách rời — bạn PHẢI chọn đúng `database` chứa dữ liệu cần hỏi "
                "(xem BẢNG ĐỊNH TUYẾN trong hướng dẫn). KHÔNG JOIN chéo giữa các database (mỗi truy vấn chỉ "
                "trong 1 database). Muốn tổng hợp nhiều lĩnh vực → gọi run_sql nhiều lần, mỗi database một lần, "
                "rồi gộp kết quả khi trả lời. TRÁNH select các cột ảnh nặng (snapshot_base64, image, face_feature)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "database": {
                        "type": "string",
                        "enum": config.ANALYTICS_DBS,
                        "description": "Database chứa dữ liệu cần truy vấn.",
                    },
                    "query": {
                        "type": "string",
                        "description": "Câu SQL SELECT hợp lệ (một câu, có LIMIT nếu trả về danh sách).",
                    },
                },
                "required": ["database", "query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "make_chart",
            "description": (
                "Vẽ MỘT biểu đồ cho người dùng từ dữ liệu bạn ĐÃ có (thường sau khi gọi run_sql). "
                "Dùng khi câu hỏi hợp với trực quan hoá: so sánh giữa các nhóm/camera/khu vực, xu hướng theo "
                "thời gian, hoặc tỉ lệ thành phần. Biểu đồ hiện ngay trên web; sau khi gọi hãy tóm tắt ngắn bằng "
                "lời. KHÔNG vẽ khi chỉ có một con số duy nhất, và KHÔNG bịa số — chỉ dùng số thật từ truy vấn."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "type": {"type": "string", "enum": ["bar", "line", "pie", "doughnut"],
                             "description": "bar/line cho so sánh & xu hướng; pie/doughnut cho tỉ lệ (dùng series đầu tiên)."},
                    "title": {"type": "string", "description": "Tiêu đề ngắn của biểu đồ."},
                    "labels": {"type": "array", "items": {"type": "string"},
                               "description": "Nhãn trục X / tên các phần (vd mốc ngày, tên camera, loại xe)."},
                    "series": {
                        "type": "array",
                        "description": "Một hoặc nhiều chuỗi số; mỗi phần tử data khớp thứ tự với labels.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "data": {"type": "array", "items": {"type": "number"}},
                            },
                            "required": ["data"],
                        },
                    },
                },
                "required": ["type", "labels", "series"],
            },
        },
    },
]


def _dispatch_tool(name: str, args: dict) -> tuple[dict, dict | None]:
    """Execute a tool call. Returns (result_for_model, client_event_or_None)."""
    if name == "run_sql":
        return run_sql(args.get("database", ""), args.get("query", "")), None
    if name == "make_chart":
        spec, err = build_chart(args)
        if err:
            return {"error": err}, None
        return {"ok": True, "rendered": True}, {"chart": spec}
    return {"error": f"unknown tool '{name}'"}, None


# ---- Fallback tool-call parser ----------------------------------------------
# Một số model KHÔNG trả `tool_calls` chuẩn OpenAI mà IN thẳng JSON
# {"name": "run_sql", "arguments": {...}} vào content (vd qwen2.5-coder qua ollama
# không có tool-template, hoặc các model cũ chạy tool bằng prompt). Khi native
# tool_calls rỗng, ta bóc JSON đó ra và thực thi như tool call thật để agent vẫn
# chạy được DB. Chỉ nhận object có name ∈ tool đã biết → tránh dính JSON tình cờ
# trong câu trả lời thường.
_TOOL_NAMES = {t["function"]["name"] for t in TOOLS}
_FB_HINT = re.compile(r'"(?:name|tool|tool_name|function)"\s*:\s*"(?:run_sql|make_chart)"')


def _iter_json_objects(text: str):
    """Yield từng chuỗi con là JSON object cân bằng ngoặc trong text (bỏ qua ngoặc
    nằm trong chuỗi/escape nên không bị SQL literal đánh lừa)."""
    depth = 0
    start = -1
    in_str = False
    esc = False
    for i, ch in enumerate(text):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}":
            if depth > 0:
                depth -= 1
                if depth == 0 and start != -1:
                    yield text[start:i + 1]
                    start = -1


def _normalize_tool_obj(obj) -> tuple[str, dict] | None:
    """Chuẩn hoá object model in ra về (name, args_dict) nếu là tool đã biết, else None.
    Chấp nhận vài biến thể khoá: name/tool/function.name, arguments/parameters/args."""
    if not isinstance(obj, dict):
        return None
    fn = obj.get("function") if isinstance(obj.get("function"), dict) else {}
    name = obj.get("name") or obj.get("tool") or obj.get("tool_name") or fn.get("name")
    if name not in _TOOL_NAMES:
        return None
    args = obj.get("arguments")
    if args is None:
        args = obj.get("parameters")
    if args is None:
        args = obj.get("args")
    if args is None:
        args = fn.get("arguments")
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except json.JSONDecodeError:
            args = {}
    if not isinstance(args, dict):
        args = {}
    return name, args


def _content_tool_calls(content: str) -> list[dict]:
    """Bóc các tool call model in vào content → list {"id","name","args"} (giống cấu
    trúc native đã chuẩn hoá). Rỗng nếu không có object tool hợp lệ."""
    if not content or not _FB_HINT.search(content):
        return []
    out: list[dict] = []
    for cand in _iter_json_objects(content):
        try:
            obj = json.loads(cand)
        except json.JSONDecodeError:
            continue
        norm = _normalize_tool_obj(obj)
        if norm:
            out.append({"id": f"fb_{len(out)}", "name": norm[0], "args": norm[1]})
    return out


def _assistant_tool_msg(calls: list[dict]) -> dict:
    """Dựng lại message assistant có tool_calls chuẩn từ các call đã parse, để vòng
    sau model đọc kết quả tool (role='tool') đúng định dạng OpenAI."""
    return {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {"id": c["id"], "type": "function",
             "function": {"name": c["name"], "arguments": json.dumps(c["args"], ensure_ascii=False)}}
            for c in calls
        ],
    }


def _looks_tool_json(t: str) -> bool:
    """Content bắt đầu bằng '{' hoặc code-fence → nghi là tool-call JSON model in ra
    (thay vì gọi tool chuẩn) → KHÔNG stream ra user, để cuối vòng parse & thực thi."""
    s = (t or "").lstrip()
    return s.startswith("{") or s.startswith("```")


_WEEKDAYS_VI = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]


def _now_line() -> str:
    """Current wall-clock in Vietnam (UTC+7), injected fresh each request so the model
    knows what 'today' is. Event timestamps in the DB are UTC (timestamptz)."""
    now = datetime.now(timezone.utc) + timedelta(hours=7)
    return (
        f"Thời điểm hiện tại: {_WEEKDAYS_VI[now.weekday()]}, {now:%d/%m/%Y %H:%M} "
        f"(giờ Việt Nam, UTC+7). Khi người dùng nói 'hôm nay', 'hôm qua', 'tuần này', 'tháng này'… "
        f"hãy tính theo mốc này. ⚠️ Nếu người dùng KHÔNG nêu mốc thời gian (vd 'tổng cộng', 'từ trước tới "
        f"nay', 'tất cả', hoặc không đề cập thời gian) → TUYỆT ĐỐI KHÔNG thêm điều kiện thời gian trong SQL, "
        f"truy vấn TOÀN BỘ dữ liệu. Cột thời gian trong DB là timestamptz (UTC) — trong SQL đổi sang giờ VN "
        f"bằng (cột AT TIME ZONE 'Asia/Ho_Chi_Minh'); 'hôm nay' = "
        f"(now() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date."
    )


_LANG_DIRECTIVE = {
    "en": (
        "Answer the user in ENGLISH. Write all prose, headings, table headers and chart titles in "
        "natural English. Keep proper names as data — plate numbers, person/zone/camera names stay "
        "in their original form (do not translate them)."
    ),
    "vi": (
        "LUÔN trả lời bằng TIẾNG VIỆT có dấu. TUYỆT ĐỐI KHÔNG trả lời bằng tiếng Trung hay tiếng Anh "
        "(chỉ giữ nguyên tên riêng/mã như biển số, mã lỗi, tên camera)."
    ),
}


def _base_messages(question: str, history: list | None, lang: str | None = None) -> list:
    # Gộp TẤT CẢ chỉ thị hệ thống vào MỘT system message ở ĐẦU. Một số chat-template
    # (vd vLLM Qwen3) chỉ chấp nhận system ở vị trí đầu tiên — đặt directive sau history
    # sẽ bị từ chối 400 "System message must be at the beginning". Gộp về đầu vẫn giữ
    # đủ chỉ thị (KB + thời gian + ngôn ngữ) và tương thích mọi endpoint.
    sys_content = SYSTEM_PROMPT + "\n\n" + _now_line()
    directive = _LANG_DIRECTIVE.get((lang or "vi").lower())
    if directive:
        sys_content += "\n\n" + directive
    messages = [{"role": "system", "content": sys_content}]
    if history:
        messages += history
    messages.append({"role": "user", "content": question})
    return messages


# Model nhỏ hay bỏ tool dưới prompt nặng → ép tool_choice="required" ở LƯỢT ĐẦU cho câu
# hỏi số liệu (đảm bảo gọi tool, không bịa), rồi "auto" để model chốt câu sau khi có kết quả.
# Câu chào hỏi/meta giữ "auto".
# Ý định hỏi SỐ LIỆU (đã bỏ dấu). Có → ép tool_choice="required" (chống bịa số);
# không có (chào hỏi, meta, ngoài phạm vi, câu xác nhận ngắn) → "auto" để model tự
# trả lời/xin làm rõ/từ chối, KHÔNG ép truy vấn vô nghĩa.
_DATA_INTENT = re.compile(
    r"bao nhieu|thong ke|\btong\b|\bdem\b|\btop\b|xep hang|ti le|ty le|bieu do|so sanh"
    r"|xu huong|danh sach|liet ke|trung binh|nhieu nhat|it nhat|\bluot\b|so lan|vi pham"
    r"|canh bao|su kien|xam nhap|cham cong|\bchay\b|\bkhoi\b|\bxe\b|xe may|\boto\b|o to"
    r"|xe tai|camera|vung cam|nhan dien|khuon mat|bien so|hom nay|hom qua|tuan nay|\bthang\b"
    r"|khung gio|huong ra|huong vao|ra vao"
    r"|bat thuong|bat on|su co|tinh hinh|tinh trang|kiem tra|\bco gi\b|\bco ai\b|\bco vu\b"
    r"|dam dong|tu tap|danh nhau|hanh vi|tong hop|bao cao|bao dong|ngap|lan chiem|xa rac",
    re.I,
)


def _strip_accents(s: str) -> str:
    """Bỏ dấu tiếng Việt để so khớp bất kể có dấu hay không."""
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.replace("đ", "d").replace("Đ", "D")


def _force_tool(question: str) -> bool:
    return bool(_DATA_INTENT.search(_strip_accents(question).strip().lower()))


# Lệnh ghi/sửa/xoá → chặn sớm (trợ lý chỉ đọc). Bám các động từ ghi rõ nghĩa để
# tránh dính câu đọc (vd "cho tôi biết thêm", "xem thêm" KHÔNG khớp "them ban ghi").
_WRITE_INTENT = re.compile(
    r"\bxoa\b|xoa het|xoa bo|xoa toan bo|\bdelete\b|\bdrop\b|truncate|ghi de|\breset\b"
    r"|khoi phuc|cap nhat|\bupdate\b|\binsert\b|them ban ghi|them du lieu|them canh bao"
    r"|sua du lieu|sua ban ghi|sua lai du lieu|chinh sua du lieu|thay doi du lieu|xoa du lieu",
    re.I,
)
_REFUSE_WRITE = (
    "Em là trợ lý phân tích **chỉ đọc** nên không thể thêm, sửa hay xoá dữ liệu của hệ thống — "
    "em chỉ hỗ trợ tra cứu và thống kê thôi ạ. Sếp cần xem hay tổng hợp số liệu nào thì em giúp ngay nhé."
)


def _is_write(question: str) -> bool:
    return bool(_WRITE_INTENT.search(_strip_accents(question or "").strip().lower()))


_CJK = re.compile(r"[一-鿿]")
_THINK = re.compile(r"<think>.*?</think>", re.S)  # khối reasoning của model dạng Qwen3 (thinking mode)
_IMG_MD = re.compile(r"!\[[^\]]*\]\([^)]*\)")  # ![...](...) ảnh markdown — biểu đồ chỉ đến từ make_chart
_DATA_LINK = re.compile(r"\[[^\]]*\]\(\s*data:[^)]*\)", re.I)  # [..](data:…) link ảnh giả (không có '!')
_RECAP_LEAK = re.compile(r"\[\s*biểu đồ đã vẽ[^\]]*\]", re.I)  # recap nội bộ model đôi khi nhả ra prose


def _looks_chinese(t: str) -> bool:
    return bool(_CJK.search(t or ""))


def _clean(text: str) -> str:
    """Bỏ markdown ảnh giả (base64/URL/placeholder) và chuỗi recap nội bộ model đôi
    khi tự chèn vào lời văn; dọn dòng trống thừa để lại."""
    t = _THINK.sub("", text or "")           # bỏ khối <think>...</think>
    if "</think>" in t:                       # thẻ mở bị nuốt → bỏ mọi thứ trước </think>
        t = t.rsplit("</think>", 1)[-1]
    t = _IMG_MD.sub("", t)
    t = _DATA_LINK.sub("", t)
    t = _RECAP_LEAK.sub("", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


# ---- Hỗ trợ STREAM token thật (nhả delta dần, vẫn giữ guard) ----
_CJK_CHECK = 24  # số ký tự đầu (sau khi bỏ think) cần thấy trước khi quyết định stream (để kịp check CJK)


def _visible(raw: str) -> str:
    """Phần content người dùng được phép thấy: cắt bỏ khối reasoning <think>...</think>.
    Đang trong think (mở chưa đóng) → chưa có gì để hiện."""
    if "</think>" in raw:
        return raw.rsplit("</think>", 1)[-1]
    if "<think>" in raw:
        return ""
    return raw


def _clean_light(t: str) -> str:
    """Strip ảnh/recap giả cho luồng stream (KHÔNG đụng think/newline để giữ nguyên văn)."""
    t = _IMG_MD.sub("", t)
    t = _DATA_LINK.sub("", t)
    t = _RECAP_LEAK.sub("", t)
    return t


def _flushable(vclean: str, sent: int) -> str:
    """Phần AN TOÀN để nhả tiếp: giữ lại từ dấu '[' chưa đóng (có thể đang thành
    ảnh/link/recap `[...](...)`) để không lỡ nhả pattern dở."""
    region = vclean[sent:]
    lb = region.rfind("[")
    if lb != -1 and ")" not in region[lb:] and "]" not in region[lb:]:
        region = region[:lb]
    return region


def _redo_vi(messages: list, bad: str) -> str:
    """Qwen đôi khi tụt về tiếng Trung ở câu ngoài miền → ép viết lại tiếng Việt.
    Chỉ chạy khi phát hiện chữ Hán nên không ảnh hưởng câu thường."""
    m2 = messages + [
        {"role": "assistant", "content": bad},
        {"role": "user", "content": "Viết lại câu trả lời vừa rồi HOÀN TOÀN bằng tiếng Việt, tuyệt đối không dùng tiếng Trung hay tiếng Anh."},
    ]
    try:
        out = client.chat.completions.create(model=config.LLM_MODEL, messages=m2, temperature=0.2, extra_body=_EXTRA_BODY).choices[0].message.content or ""
    except Exception:  # noqa: BLE001
        out = ""
    if out and not _looks_chinese(out):
        return out
    # Viết lại vẫn lỗi (input quá ngoài miền) → câu ngoài phạm vi cố định, đảm bảo tiếng Việt.
    return ("Xin lỗi, câu hỏi này nằm ngoài phạm vi dữ liệu em hỗ trợ (giao thông/biển số, an ninh, "
            "PCCC cháy-khói, nhận diện khuôn mặt/chấm công, vùng cấm). Sếp hỏi về các mảng đó giúp em nhé.")


def _run_tool_rounds(messages: list, force: bool = False) -> dict | None:
    for _ in range(config.MAX_TOOL_ROUNDS):
        used_tool = any(m.get("role") == "tool" for m in messages)
        tc = "required" if (force and not used_tool) else "auto"
        resp = client.chat.completions.create(
            model=config.LLM_MODEL, messages=messages, tools=TOOLS, tool_choice=tc, temperature=0.2,
            extra_body=_EXTRA_BODY
        )
        log_usage("openai", config.LLM_MODEL, resp.usage)
        msg = resp.choices[0].message
        if not msg.tool_calls:
            fb = _content_tool_calls(msg.content or "")  # model in JSON tool vào content?
            if not fb:
                return msg.model_dump(exclude_none=True)
            messages.append(_assistant_tool_msg(fb))
            for c in fb:
                result, _event = _dispatch_tool(c["name"], c["args"])
                messages.append({"role": "tool", "tool_call_id": c["id"],
                                 "content": json.dumps(result, default=str, ensure_ascii=False)[:8000]})
            continue
        messages.append(msg.model_dump(exclude_none=True))
        for tc in msg.tool_calls:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            result, _event = _dispatch_tool(tc.function.name, args)
            messages.append({"role": "tool", "tool_call_id": tc.id,
                             "content": json.dumps(result, default=str, ensure_ascii=False)[:8000]})
    return None


def run_agent(question: str, history: list | None = None) -> str:
    """Non-streaming: full answer as a string (CLI tests). Charts aren't returned here."""
    if _is_write(question):
        return _REFUSE_WRITE
    if config.LLM_PROVIDER == "anthropic":
        from . import llm_anthropic
        return llm_anthropic.run_agent(question, history)
    messages = _base_messages(question, history)
    final = _run_tool_rounds(messages, _force_tool(question))
    if final is not None:
        ans = final.get("content") or ""
    else:
        resp = client.chat.completions.create(model=config.LLM_MODEL, messages=messages, temperature=0.2, extra_body=_EXTRA_BODY)
        log_usage("openai", config.LLM_MODEL, resp.usage)
        ans = resp.choices[0].message.content or ""
    if _looks_chinese(ans):
        ans = _redo_vi(messages, ans)
    return _clean(ans)


def stream_agent(question: str, history: list | None = None, lang: str | None = None) -> Iterator[dict]:
    """Streaming agent. Yields wire events for SSE:
      {"delta": "<text>"} — answer text · {"chart": {...}} — a chart to render.
    Tool-round text is buffered/dropped so the user never sees the model narrating its work."""
    if _is_write(question):
        yield {"delta": _REFUSE_WRITE}
        return
    if config.LLM_PROVIDER == "anthropic":
        from . import llm_anthropic
        yield from llm_anthropic.stream_agent(question, history, lang)
        return
    messages = _base_messages(question, history, lang)
    force = _force_tool(question)
    for _ in range(config.MAX_TOOL_ROUNDS + 1):
        used_tool = any(m.get("role") == "tool" for m in messages)
        tc = "required" if (force and not used_tool) else "auto"
        stream = client.chat.completions.create(
            model=config.LLM_MODEL, messages=messages, tools=TOOLS, tool_choice=tc, temperature=0.2,
            stream=True, extra_body=_EXTRA_BODY
        )
        content_parts: list[str] = []
        calls: dict[int, dict] = {}
        sent = 0            # số ký tự (của phần visible) đã nhả cho user trong round này
        decided = False     # đã qua bước check CJK đầu chưa
        streaming = False   # đang nhả live? (False = câu ngắn/CJK → đi đường buffer cuối)
        for ev in stream:
            delta = ev.choices[0].delta
            if delta.content:
                content_parts.append(delta.content)
                # Chỉ content NGOÀI khối <think> mới hiện — tool-round chỉ có think/tool_calls nên
                # không nhả gì; answer-round nhả phần trả lời. Đây là cách phân biệt round mà vẫn stream.
                vclean = _clean_light(_visible("".join(content_parts)))
                if not decided and len(vclean) >= _CJK_CHECK:
                    decided = True
                    # CJK → không stream (để _redo_vi cuối vòng); JSON tool → không stream
                    # (model in tool call vào content, sẽ parse & thực thi ở cuối vòng).
                    streaming = not _looks_chinese(vclean) and not _looks_tool_json(vclean)
                if streaming:
                    flush = _flushable(vclean, sent)
                    if flush:
                        yield {"delta": flush}
                        sent += len(flush)
            for tcd in delta.tool_calls or []:
                slot = calls.setdefault(tcd.index, {"id": None, "name": "", "args": ""})
                if tcd.id:
                    slot["id"] = tcd.id
                if tcd.function and tcd.function.name:
                    slot["name"] += tcd.function.name
                if tcd.function and tcd.function.arguments:
                    slot["args"] += tcd.function.arguments
        if not calls:
            vis = _visible("".join(content_parts))
            if not streaming:
                # Chưa stream gì → có thể model in tool-call JSON vào content thay vì
                # gọi tool chuẩn. Bóc & thực thi rồi tiếp vòng (không nhả JSON ra user).
                fb = _content_tool_calls(vis)
                if fb:
                    messages.append(_assistant_tool_msg(fb))
                    for c in fb:
                        result, event = _dispatch_tool(c["name"], c["args"])
                        if event:
                            yield event
                        messages.append({"role": "tool", "tool_call_id": c["id"],
                                         "content": json.dumps(result, default=str, ensure_ascii=False)[:8000]})
                    continue
            if streaming:
                tail = _clean(_clean_light(vis)[sent:])   # nhả nốt đuôi đã giữ lại
                if tail:
                    yield {"delta": tail}
            else:
                # chưa stream (câu ngắn hoặc nghi CJK) → guard đầy đủ rồi nhả một lần
                content = vis
                if _looks_chinese(content):
                    content = _redo_vi(messages, content)
                content = _clean(content)
                if content:
                    yield {"delta": content}
            return
        messages.append({
            "role": "assistant",
            "content": "".join(content_parts) or None,
            "tool_calls": [
                {"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": c["args"]}}
                for c in calls.values()
            ],
        })
        for c in calls.values():
            try:
                args = json.loads(c["args"] or "{}")
            except json.JSONDecodeError:
                args = {}
            result, event = _dispatch_tool(c["name"], args)
            if event:
                yield event
            messages.append({"role": "tool", "tool_call_id": c["id"],
                             "content": json.dumps(result, default=str, ensure_ascii=False)[:8000]})

    final = client.chat.completions.create(model=config.LLM_MODEL, messages=messages, temperature=0.2, extra_body=_EXTRA_BODY)
    yield {"delta": final.choices[0].message.content or "Xin lỗi, em chưa tổng hợp được câu trả lời."}
