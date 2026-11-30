import psycopg

from . import config
from .sql_guard import SqlError, sanitize_select


def run_sql(database: str, query: str) -> dict:
    """Execute one read-only SELECT against ONE analytics database, as role `chatbot`.

    Multi-database design: `database` MUST be one of config.ANALYTICS_DBS — a single
    Postgres connection is one database, so cross-DB joins are impossible; the model
    picks the right DB per question. Layered safety: allow-listed dbname, guarded SQL,
    READ ONLY transaction + statement timeout, and a role that only has SELECT.
    """
    if database not in config.ANALYTICS_DBS:
        return {"error": f"database '{database}' không hợp lệ — chọn một trong: {', '.join(config.ANALYTICS_DBS)}"}
    try:
        safe = sanitize_select(query, config.MAX_ROWS)
    except SqlError as e:
        return {"error": f"truy vấn bị từ chối: {e}"}

    try:
        with psycopg.connect(**config.DB_RO, dbname=database, connect_timeout=8) as conn:
            conn.read_only = True
            with conn.cursor() as cur:
                cur.execute("set local statement_timeout = '8s'")
                cur.execute(safe)
                cols = [d.name for d in cur.description] if cur.description else []
                rows = cur.fetchall()
        data = [dict(zip(cols, r)) for r in rows]
        return {"database": database, "sql": safe, "row_count": len(data), "rows": data}
    except Exception as e:  # noqa: BLE001 — surface any DB error back to the model
        return {"database": database, "sql": safe, "error": str(e)}
