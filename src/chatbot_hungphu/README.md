# Manwah Vision — Chatbot (standalone)

An analytics assistant for the Manwah Vision console. Built as its own project;
it will be wired into the web app **later, once it's solid**.

## What it answers
- **Live/analytics questions over the DB** — "độ sẵn sàng quầy hôm nay?", "chi
  nhánh nào hay hết hàng nhất tuần qua?", "camera nào đang offline?" — via
  **guarded, read-only text-to-SQL** plus a few curated tools for the expensive
  aggregates.
- **How-to / operations questions** — via a small **knowledge base** (RAG) of
  operating docs (later phase).

## Access & security model (decided)
- **Only `admin` and `bu`** may use the chatbot (both see all restaurants). `nh`
  is **excluded** — so there is no per-restaurant leak surface. Enforce this at
  the chat API/auth layer (verify the Supabase JWT → allow only admin/bu).
- **Read-only, always.** All DB access goes through the dedicated Postgres role
  **`chatbot_ro`** (see `db/01_chatbot_ro.sql`):
  - `SELECT` only, on an **allowlist**: `ai_events`, `ai_event_summaries`,
    `ai_cameras`, `ai_servers`, `restaurants`, `areas`.
  - **Never** `ai_keys` (holds full API keys) or `profiles`/`auth.*` (PII).
  - Role-level `default_transaction_read_only = on` + `statement_timeout = 5s`.
- The SQL layer must additionally: accept **one `SELECT` only** (reject `;`
  chains, DDL/DML, and dangerous functions like `pg_read_file`/`copy`/`dblink`),
  auto-append a `LIMIT`, and run inside `SET TRANSACTION READ ONLY`.

## Planned architecture (build order)
1. **Foundations (this commit):** `chatbot_ro` role + `knowledge/database.md`
   (the semantic schema + few-shot the LLM reasons from).
2. **FastAPI service (SSE):** verify JWT (admin/bu) → agent loop → stream tokens.
   - Tools: `run_sql(query)` (guarded, `chatbot_ro`) + a few RPC-backed tools for
     expensive aggregates (top empty zones, refill time, current empty zones).
   - LLM: Gemini 2.5 Flash / DeepSeek / Claude Haiku 4.5 (pick + eval).
3. **Knowledge base (RAG):** ops docs → embed → retrieve tool.
4. **Deep-agent + code interpreter + docx/xlsx/pdf/pptx skills:** report
   generation & ad-hoc analysis (last, sandboxed).
5. **Wire into the web:** a chat widget that opens the SSE stream with the user's
   JWT. Only after 1–4 are good.

## Layout
```
db/01_chatbot_ro.sql     # read-only role + allowlist grants (applied to the DB)
knowledge/database.md    # semantic schema + business rules + few-shot NL→SQL
.env                     # chatbot_ro credentials (gitignored — never commit)
```

## DB connection (for the future FastAPI)
The chatbot connects to the same self-hosted Supabase Postgres as `chatbot_ro`.
Credentials live in `.env` (gitignored). Prefer the supavisor pooler; keep the
statement timeout on.
