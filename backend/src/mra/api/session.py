"""The signed session cookie: the user id and an HMAC-SHA256 signature, made with the stdlib."""

import hashlib
import hmac


def sign(user_id: str, secret: bytes) -> str:
    """`<user id>.<hex signature>`."""
    return f"{user_id}.{_signature(user_id, secret)}"


def verify(cookie: str | None, secret: bytes) -> str | None:
    """The user id of a cookie signed with `secret`; None for any other value."""
    if not cookie or "." not in cookie:
        return None
    user_id, _, signature = cookie.rpartition(".")
    if not user_id:
        return None
    if not hmac.compare_digest(signature.encode("utf-8"), _signature(user_id, secret).encode()):
        return None
    return user_id


def _signature(user_id: str, secret: bytes) -> str:
    return hmac.new(secret, user_id.encode("utf-8"), hashlib.sha256).hexdigest()
