"""Auth: password hashing + signed session cookies. Stdlib only."""
import base64
import hashlib
import hmac
import os
import secrets
import time

SECRET = os.getenv("SECRET_KEY", "dev-insecure-change-me").encode()
SESSION_MAX_AGE = 60 * 60 * 12  # 12 jam


def hash_password(pw: str) -> str:
    """PBKDF2-SHA256, 200k iterasi. Format: pbkdf2$iter$salt$hash"""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 200_000)
    return "pbkdf2$200000${}${}".format(
        base64.urlsafe_b64encode(salt).decode(),
        base64.urlsafe_b64encode(digest).decode(),
    )


def verify_password(pw: str, stored: str) -> bool:
    try:
        algo, iters, salt_b64, hash_b64 = stored.split("$")
        if algo != "pbkdf2":
            return False
        salt = base64.urlsafe_b64decode(salt_b64)
        want = base64.urlsafe_b64decode(hash_b64)
        got = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, int(iters))
        return hmac.compare_digest(want, got)
    except (ValueError, TypeError):
        return False


def _sign(payload: str) -> str:
    mac = hmac.new(SECRET, payload.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac).decode().rstrip("=")


def make_session(employee_id: int) -> str:
    payload = f"{employee_id}.{int(time.time())}"
    return f"{payload}.{_sign(payload)}"


def read_session(token: str) -> int | None:
    """Return employee_id if signature valid and not expired."""
    try:
        emp, issued, sig = token.rsplit(".", 2)
        payload = f"{emp}.{issued}"
        if not hmac.compare_digest(_sign(payload), sig):
            return None
        if time.time() - int(issued) > SESSION_MAX_AGE:
            return None
        return int(emp)
    except (ValueError, TypeError):
        return None


def bot_token_ok(token: str | None) -> bool:
    want = os.getenv("BOT_TOKEN", "")
    return bool(want) and bool(token) and hmac.compare_digest(want, token)
