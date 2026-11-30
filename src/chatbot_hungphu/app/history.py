"""Chat history (sessions + messages + feedback) in the isolated `chatbot_history`
DB via the writable `chatbot_app` role. Scoped by user_id so accounts can't read
each other's conversations. Charts are stored as jsonb for the web to redraw."""
import json

import psycopg

from . import config


def _conn():
    return psycopg.connect(**config.DB_APP, connect_timeout=8)


def list_sessions(user_id: str) -> list[dict]:
    with _conn() as c, c.cursor() as cur:
        cur.execute(
            "select id, title, updated_at from chat_sessions "
            "where user_id = %s order by updated_at desc limit 100",
            (user_id,),
        )
        return [{"id": str(r[0]), "title": r[1], "updated_at": r[2].isoformat()} for r in cur.fetchall()]


def create_session(user_id: str, title: str) -> str:
    with _conn() as c, c.cursor() as cur:
        cur.execute(
            "insert into chat_sessions (user_id, title) values (%s, %s) returning id",
            (user_id, (title or "Cuộc trò chuyện mới")[:120]),
        )
        return str(cur.fetchone()[0])


def owns(session_id: str, user_id: str) -> bool:
    with _conn() as c, c.cursor() as cur:
        cur.execute("select 1 from chat_sessions where id = %s and user_id = %s", (session_id, user_id))
        return cur.fetchone() is not None


def get_messages(session_id: str, user_id: str) -> list[dict]:
    """Messages for a session the user owns. Each row carries its id + the user's
    current feedback rating so the UI can restore 👍/👎 state."""
    with _conn() as c, c.cursor() as cur:
        cur.execute(
            "select m.id, m.role, m.content, m.charts, f.rating "
            "from chat_messages m join chat_sessions s on s.id = m.session_id "
            "left join chat_feedback f on f.message_id = m.id and f.user_id = %s "
            "where m.session_id = %s and s.user_id = %s order by m.id",
            (user_id, session_id, user_id),
        )
        return [
            {"id": r[0], "role": r[1], "content": r[2], "charts": r[3] or [], "feedback": r[4]}
            for r in cur.fetchall()
        ]


def append_message(session_id: str, role: str, content: str, charts: list | None = None) -> int:
    """Insert a message and return its id (used to attach feedback to the answer)."""
    with _conn() as c, c.cursor() as cur:
        cur.execute(
            "insert into chat_messages (session_id, role, content, charts) "
            "values (%s, %s, %s, %s) returning id",
            (session_id, role, content, json.dumps(charts) if charts else None),
        )
        mid = cur.fetchone()[0]
        cur.execute("update chat_sessions set updated_at = now() where id = %s", (session_id,))
        return mid


def save_feedback(user_id: str, message_id: int, rating: int, category: str | None, note: str | None) -> bool:
    """Upsert one user's feedback on one message (only if they own the session)."""
    with _conn() as c, c.cursor() as cur:
        cur.execute(
            "insert into chat_feedback (message_id, user_id, rating, category, note) "
            "select m.id, %s, %s, %s, %s from chat_messages m "
            "join chat_sessions s on s.id = m.session_id "
            "where m.id = %s and s.user_id = %s "
            "on conflict (message_id, user_id) do update set "
            "rating = excluded.rating, category = excluded.category, "
            "note = excluded.note, updated_at = now()",
            (user_id, rating, category, note, message_id, user_id),
        )
        return cur.rowcount > 0


def rename_if_default(session_id: str, title: str) -> None:
    with _conn() as c, c.cursor() as cur:
        cur.execute(
            "update chat_sessions set title = %s where id = %s and title = 'Cuộc trò chuyện mới'",
            ((title or "")[:120], session_id),
        )


def delete_session(session_id: str, user_id: str) -> bool:
    with _conn() as c, c.cursor() as cur:
        cur.execute("delete from chat_sessions where id = %s and user_id = %s", (session_id, user_id))
        return cur.rowcount > 0
