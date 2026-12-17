"""The guard against a real model call, shared by the conftest of each package that exercises the
investigating agent (design 4): no key in the environment, and no socket can be opened or
resolved, so a test that reaches a real endpoint fails at once instead of spending money."""

from __future__ import annotations

import socket
from collections.abc import Callable
from typing import NoReturn

import pytest

ENV_KEY = "ANTHROPIC_API_KEY"


def _refuse(*_args: object, **_kwargs: object) -> NoReturn:
    raise AssertionError("a test opened a network connection")


@pytest.fixture(autouse=True)
def no_key_and_no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(ENV_KEY, raising=False)
    refuse: Callable[..., NoReturn] = _refuse
    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
