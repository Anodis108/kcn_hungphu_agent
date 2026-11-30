import os
from dotenv import load_dotenv

load_dotenv()

_HOST = os.getenv("CHATBOT_DB_HOST", "192.168.1.200")
_PORT = int(os.getenv("CHATBOT_DB_PORT", "18644"))

# Read-only role `chatbot` — SELECT-only on every analytics DB. The dbname is chosen
# PER QUERY (multi-database design), so it's not fixed here; run_sql passes it in.
DB_RO = dict(
    host=_HOST, port=_PORT,
    user=os.getenv("CHATBOT_DB_USER", "chatbot"),
    password=os.getenv("CHATBOT_DB_PASSWORD", ""),
)
# The databases the chatbot is allowed to query (comma-separated in .env).
ANALYTICS_DBS = [d.strip() for d in os.getenv("CHATBOT_ANALYTICS_DBS", "").split(",") if d.strip()]

# Write role `chatbot_app` — ONLY the isolated history DB (cannot read analytics).
DB_APP = dict(
    host=_HOST, port=_PORT,
    user=os.getenv("CHATBOT_APP_DB_USER", "chatbot_app"),
    password=os.getenv("CHATBOT_APP_DB_PASSWORD", ""),
    dbname=os.getenv("CHATBOT_HISTORY_DB", "chatbot_history"),
)

# LLM. Provider "openai" = mọi endpoint chuẩn OpenAI (DeepSeek, vLLM/Qwen, llama.cpp/Nemotron);
# "anthropic" = Claude qua Anthropic SDK gốc (app/llm_anthropic.py), LLM_MODEL vd claude-haiku-5-5.
# Tích hợp vào kcn_hungphu_agent: dùng CHUNG model/endpoint/key với agent chính (src.shared.settings)
# để so sánh công bằng — đổi LLM_* / MODEL_* trong .env là cả hai API cùng đổi.
from src.shared.settings import settings as _agent

LLM_PROVIDER = "openai"
LLM_BASE_URL = _agent.effective_base_url or "https://api.openai.com/v1"
LLM_MODEL = _agent.effective_model
LLM_API_KEY = (_agent.model_api_key if _agent.llm_backend == "self_hosted"
               else _agent.llm_api_key or (_agent.api_keys[0] if _agent.api_keys else "")) or "EMPTY"
# Claude: mức effort (low|medium|high|xhigh|max); rỗng = mặc định của model.
LLM_EFFORT = os.getenv("LLM_EFFORT", "").strip().lower()
# Ghi usage token từng lời gọi LLM ra file JSONL (để đo chi phí); rỗng = tắt.
LLM_USAGE_LOG = os.getenv("LLM_USAGE_LOG", "").strip()

# Guards
MAX_ROWS = int(os.getenv("MAX_ROWS", "200"))
MAX_TOOL_ROUNDS = int(os.getenv("MAX_TOOL_ROUNDS", "6"))

# Tắt "thinking" của model dạng Qwen3 (truyền chat_template_kwargs.enable_thinking=false).
# Mặc định model Qwen3 BẬT thinking → chậm + tốn token. DeepSeek không cần (để false).
LLM_DISABLE_THINKING = os.getenv("LLM_DISABLE_THINKING", "false").lower() in ("1", "true", "yes")
# Ngược lại: BẬT thinking cho model mặc định tắt (vd Nemotron-Bolt qua llama.cpp gọi tool tốt hơn khi
# suy luận). Ưu tiên hơn LLM_DISABLE_THINKING nếu cả hai cùng bật.
LLM_ENABLE_THINKING = os.getenv("LLM_ENABLE_THINKING", "false").lower() in ("1", "true", "yes")

# Auth. KCN has no Supabase yet → default open (REQUIRE_AUTH=false); wire Keycloak later.
JWT_SECRET = os.getenv("JWT_SECRET", "")
REQUIRE_AUTH = os.getenv("REQUIRE_AUTH", "false").lower() in ("1", "true", "yes")
ALLOWED_ROLES = tuple(r.strip() for r in os.getenv("ALLOWED_ROLES", "admin,bu").split(",") if r.strip())

# ---- Web/API split ----
# SERVE_STATIC: khi FE tách ra host riêng (nginx), đặt =false để API chỉ phục vụ API
# (không mount /static, không trả index.html tại "/"). Mặc định =true (tương thích bản gộp).
SERVE_STATIC = os.getenv("SERVE_STATIC", "true").lower() in ("1", "true", "yes")
# CORS_ORIGINS: danh sách origin được gọi API từ trình duyệt. "*" = mở tất cả (nội bộ
# LAN + cho phép nhúng widget từ web bất kỳ; app không dùng cookie nên '*' an toàn).
# Nhiều origin cách nhau bởi dấu phẩy, vd "https://a.vn,https://b.vn".
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()] or ["*"]
