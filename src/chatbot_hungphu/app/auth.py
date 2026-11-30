"""Auth gate. KCN has no Supabase yet, so REQUIRE_AUTH defaults to false: every
caller is treated as a single shared `public` account (history still persists under
that id). When REQUIRE_AUTH is on, verify a JWT (HS256, JWT_SECRET) and allow only
ALLOWED_ROLES — swap this out for Keycloak/RS256 when that lands."""
import jwt

from . import config


class AuthError(Exception):
    def __init__(self, status: int, msg: str):
        self.status = status
        self.msg = msg
        super().__init__(msg)


def verify(authorization: str | None) -> dict | None:
    """Return {user_id, role, email}. When auth is disabled, a shared anon identity
    (so conversations still persist to the history DB). Raises AuthError otherwise."""
    if not config.REQUIRE_AUTH:
        return {"user_id": "public", "role": "admin", "email": None}
    if not config.JWT_SECRET:
        raise AuthError(500, "server thiếu JWT_SECRET")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AuthError(401, "thiếu token đăng nhập")
    token = authorization.split(" ", 1)[1].strip()
    try:
        payload = jwt.decode(token, config.JWT_SECRET, algorithms=["HS256"], audience="authenticated")
    except jwt.PyJWTError as e:
        raise AuthError(401, f"token không hợp lệ: {e}")
    role = ((payload.get("user_metadata") or {}).get("role")) or "nh"
    if role not in config.ALLOWED_ROLES:
        raise AuthError(403, "trợ lý chỉ dành cho người dùng được cấp quyền")
    uid = payload.get("sub")
    if not uid:
        raise AuthError(401, "token thiếu định danh người dùng")
    return {"user_id": uid, "role": role, "email": payload.get("email")}
