import pytest

from mra.api import session

SECRET = b"secret-one"


def test_a_signed_cookie_gives_back_its_user() -> None:
    assert session.verify(session.sign("USER-1", SECRET), SECRET) == "USER-1"


def test_the_user_id_may_hold_a_dot() -> None:
    assert session.verify(session.sign("USER.1", SECRET), SECRET) == "USER.1"


@pytest.mark.parametrize("cookie", [None, "", "no-dot", ".only-signature", "USER-1."])
def test_a_malformed_cookie_is_refused(cookie: str | None) -> None:
    assert session.verify(cookie, SECRET) is None


def test_another_secret_or_another_user_is_refused() -> None:
    cookie = session.sign("USER-1", SECRET)
    assert session.verify(cookie, b"secret-two") is None
    assert session.verify(cookie.replace("USER-1", "USER-2"), SECRET) is None
