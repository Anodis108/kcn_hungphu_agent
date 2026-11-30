import re

# Only read queries. The DB role `chatbot` is already read-only (SELECT only), so this
# is a second layer: clean errors + blocking obvious abuse before it reaches Postgres.
_FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|truncate|grant|revoke|copy|vacuum|"
    r"call|do|merge|reindex|cluster|listen|notify|prepare|execute|set|reset|refresh)\b",
    re.I,
)
_DANGEROUS = re.compile(
    r"\b(pg_read_file|pg_read_binary_file|pg_ls_dir|pg_sleep|dblink|lo_import|lo_export|"
    r"pg_stat_file|pg_logdir_ls)\b",
    re.I,
)
_LIMIT = re.compile(r"\blimit\s+\d+\b", re.I)


class SqlError(Exception):
    pass


def sanitize_select(sql: str, max_rows: int) -> str:
    """Return a safe single SELECT (LIMIT enforced) or raise SqlError. Schema-qualified
    names (e.g. plate.pd_kpi_snapshot) are allowed — the multi-schema DBs need them."""
    s = (sql or "").strip().rstrip(";").strip()
    if not s:
        raise SqlError("câu truy vấn rỗng")
    if ";" in s:
        raise SqlError("chỉ cho phép MỘT câu lệnh")
    low = s.lower()
    if not (low.startswith("select") or low.startswith("with")):
        raise SqlError("chỉ cho phép SELECT (hoặc WITH ... SELECT)")
    if _FORBIDDEN.search(s):
        raise SqlError("phát hiện từ khoá ghi/DDL — chỉ được đọc")
    if _DANGEROUS.search(s):
        raise SqlError("hàm không được phép")
    if not _LIMIT.search(low):
        s = f"{s}\nlimit {max_rows}"
    return s
