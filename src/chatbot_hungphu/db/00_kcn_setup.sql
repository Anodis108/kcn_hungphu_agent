-- KCN chatbot infrastructure — run once as a superuser on 192.168.1.200:18644.
-- Two roles by design: `chatbot` reads business data (never writes), `chatbot_app`
-- writes ONLY the isolated history DB. Passwords below are placeholders — set real
-- ones and put them in .env (gitignored). Grants are per-database, so the GRANT
-- block must run inside EACH analytics DB (see loop note). Verified read-only.

-- 1) Roles (run on any DB, e.g. postgres)
create role chatbot     login password 'CHANGE_ME_RO';   -- read-only analytics
create role chatbot_app login password 'CHANGE_ME_APP';  -- history writer only

-- 2) Isolated history database, owned by the writer role
create database chatbot_history owner chatbot_app;

-- 3) Read-only grants — RUN THESE CONNECTED TO EACH ANALYTICS DB:
--    anomaly, firesmoke, footfall, its, ppe, smart_face, thermal_db, virtual_fence
--    (for every non-system schema in that DB, including _timescaledb_internal so
--     hypertable reads work). Example for one DB:
--
--   grant connect on database its to chatbot;
--   grant usage  on schema public to chatbot;
--   grant select on all tables in schema public to chatbot;
--   alter default privileges in schema public grant select on tables to chatbot;
--   -- repeat `usage/select/alter default` for each schema the DB has.
--
-- Only USAGE + SELECT are granted → chatbot cannot INSERT/UPDATE/DELETE/CREATE.

-- 4) History tables (run connected to chatbot_history; owner = chatbot_app)
set role chatbot_app;
create table if not exists chat_sessions (
  id uuid primary key default gen_random_uuid(),
  user_id text, title text,
  created_at timestamptz default now(), updated_at timestamptz default now());
create table if not exists chat_messages (
  id bigint generated always as identity primary key,
  session_id uuid not null references chat_sessions(id) on delete cascade,
  role text not null check (role in ('user','assistant')),
  content text, charts jsonb, created_at timestamptz default now());
create index if not exists idx_chat_messages_session on chat_messages(session_id, id);
create table if not exists chat_feedback (
  id bigint generated always as identity primary key,
  message_id bigint not null references chat_messages(id) on delete cascade,
  user_id text, rating smallint check (rating in (-1,1)), category text, note text,
  created_at timestamptz default now(), updated_at timestamptz default now(),
  unique (message_id, user_id));  -- history.save_feedback upserts ON CONFLICT (message_id, user_id)
reset role;
