"""Phản hồi chào hỏi (chat) và câu hỏi ngoài phạm vi (out_of_scope) có gợi ý dẫn dắt."""
from __future__ import annotations
import logging
import re
from datetime import datetime, timezone, timedelta
from src.shared.settings import settings
from src.domain.guardrails import OUT_OF_SCOPE_REPLY
from src.infra.llm.client import invoke_text, use_offline_tools
from src.infra.llm.params import BALANCED
from src.infra.prompts import registry
logger = logging.getLogger(__name__)
_DAYS_VN = {0: 'Thứ Hai', 1: 'Thứ Ba', 2: 'Thứ Tư', 3: 'Thứ Năm', 4: 'Thứ Sáu', 5: 'Thứ Bảy', 6: 'Chủ Nhật'}

def get_system_time_vietnam() -> str:
    """Lấy thời gian hiện tại theo múi giờ Việt Nam (UTC+7)."""
    try:
        import zoneinfo
        tz = zoneinfo.ZoneInfo('Asia/Ho_Chi_Minh')
        now = datetime.now(tz)
    except Exception:
        now = datetime.now(timezone(timedelta(hours=7)))
    day_name = _DAYS_VN[now.weekday()] if now.weekday() in _DAYS_VN else ''
    return f"{day_name}, ngày {now.strftime('%d/%m/%Y, %H:%M:%S')} (Giờ Việt Nam)"

def _out_of_scope_reply(question: str, current_time: str) -> str:
    """OOS luôn chứa 'ngoài phạm vi' (golden/smoke); câu hỏi thời gian được kèm giờ VN."""
    q_low = (question or '').lower()
    if any(k in q_low for k in ('ngày', 'thứ', 'mấy giờ', 'thời gian', 'hôm nay là', 'thời tiết')):
        return f'Hôm nay là {current_time}. {OUT_OF_SCOPE_REPLY}'
    return OUT_OF_SCOPE_REPLY

def generate_inline_response(question: str, intent: str='chat', memories: list[str] | None=None) -> str:
    """Tạo phản hồi thân thiện, trả lời ngắn gọn và chủ động gợi ý về VMS KCN Hưng Phú."""
    q_clean = (question or '').strip()
    current_time = get_system_time_vietnam()
    mem_lines = '\n'.join((f'- {m}' for m in memories or []))
    # OOS: cố định OUT_OF_SCOPE_REPLY (khớp golden must_include) — không soft-redirect LLM.
    if intent == 'out_of_scope':
        return _out_of_scope_reply(q_clean, current_time)
    if use_offline_tools():
        q_low = q_clean.lower()
        if intent == 'chat':
            if memories and any((k in q_low for k in ('tôi là ai', 'tên tôi', 'tôi tên', 'biết gì về tôi', 'vai trò của tôi'))):
                return f'Theo thông tin tôi ghi nhận về bạn:\n{mem_lines}\nTôi có thể hỗ trợ gì cho bạn về hệ thống camera và dữ liệu KCN Hưng Phú hôm nay?'
            return 'Chào bạn! Tôi là trợ lý AI giám sát camera VMS KCN Hưng Phú. Tôi có thể hỗ trợ bạn tra cứu lượt xe ra/vào hôm nay, kiểm tra các sự kiện an ninh hoặc hướng dẫn thao tác trên hệ thống AIOC.'
        return 'Chào bạn, bạn cần tôi hỗ trợ gì về hệ thống camera và sự kiện tại KCN Hưng Phú?'
    try:
        system_prompt = registry().render('respond_inline', current_time=current_time)
        user_prompt = f'Ý định người dùng: {intent}\nCâu hỏi: {q_clean}'
        if mem_lines:
            user_prompt = f'Thông tin đã biết về user:\n{mem_lines}\n\n{user_prompt}'
        if settings.llm_backend == 'self_hosted' or 'qwen' in settings.model_name.lower():
            user_prompt = f'/nothink\n{user_prompt}'
        raw = invoke_text(system_prompt, user_prompt, max_tokens=settings.sql_respond_max_tokens or 256, params=BALANCED, substep='respond_inline')
        cleaned = re.sub('<think>.*?</think>', '', raw or '', flags=re.DOTALL).strip()
        if cleaned:
            return cleaned
    except Exception as e:
        logger.warning(f'Lỗi khi gọi LLM cho respond_inline: {e}')
    return 'Chào bạn! Tôi là trợ lý AI giám sát camera VMS KCN Hưng Phú. Tôi có thể hỗ trợ gì cho bạn về dữ liệu camera, sự kiện hoặc hướng dẫn sử dụng hệ thống?'
