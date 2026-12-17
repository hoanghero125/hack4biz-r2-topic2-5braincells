"""The model client (agent-contracts 1).

The only code that imports the SDK, and only inside `AnthropicClient.__init__`, so every other
module imports and runs without the optional extra `ai`. The client never reads an environment
variable or a key: the SDK's own default resolves credentials when a call is made.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol, cast

from mra.agent.schema import JsonValue
from mra.agent.types import Usage


class ModelErrorKind(StrEnum):
    TIMEOUT = "TIMEOUT"  # the request timed out
    CONNECTION = "CONNECTION"  # the connection failed
    STATUS = "STATUS"  # the service answered with an error status, kept as `status_code`


class ModelCallError(Exception):
    """A call that did not return an answer. It names the kind and the status, never the request."""

    def __init__(self, kind: ModelErrorKind, status_code: int | None = None) -> None:
        super().__init__(kind.value if status_code is None else f"{kind.value} {status_code}")
        self.kind = kind
        self.status_code = status_code


class ModelUnavailable(RuntimeError):
    """The optional extra `ai` is not installed."""


@dataclass(frozen=True, slots=True)
class ModelResponse:
    message_id: str
    model: str
    stop_reason: str
    content: tuple[dict[str, JsonValue], ...]  # the blocks as returned, appended unchanged
    usage: Usage


class ModelClient(Protocol):
    def create(self, request: Mapping[str, JsonValue], *, timeout: float) -> ModelResponse: ...


# What the client uses of the SDK, as protocols, so the type check passes with or without the extra.
class _Block(Protocol):
    def to_dict(self, *, mode: str) -> dict[str, JsonValue]: ...


class _Usage(Protocol):
    input_tokens: int | None
    output_tokens: int | None
    cache_creation_input_tokens: int | None
    cache_read_input_tokens: int | None


class _Message(Protocol):
    id: str
    model: str
    stop_reason: str | None
    content: Iterable[_Block]
    usage: _Usage


class _Endpoint(Protocol):
    def create(self, **request: JsonValue) -> _Message: ...


class _Beta(Protocol):
    @property
    def messages(self) -> _Endpoint: ...


class _Options(Protocol):
    @property
    def messages(self) -> _Endpoint: ...

    @property
    def beta(self) -> _Beta: ...


class _Sdk(Protocol):
    def with_options(self, *, max_retries: int, timeout: float) -> _Options: ...


class AnthropicClient:
    """`ModelClient` over the `anthropic` SDK.

    With no `sdk` the SDK's own client is built with no arguments (agent-contracts 1); an injected
    object stands in for it."""

    def __init__(self, *, sdk: object | None = None) -> None:
        self._errors: tuple[type[BaseException], type[BaseException], type[BaseException]] | None
        try:
            import anthropic
        except ImportError as exc:
            if sdk is None:
                raise ModelUnavailable("the optional extra 'ai' is not installed") from exc
            self._errors = None
        else:
            if sdk is None:
                sdk = anthropic.Anthropic()
            self._errors = (
                anthropic.APITimeoutError,
                anthropic.APIConnectionError,
                anthropic.APIStatusError,
            )
        self._sdk = cast(_Sdk, sdk)

    def create(self, request: Mapping[str, JsonValue], *, timeout: float) -> ModelResponse:
        # Every call has no SDK retries and the loop's own timeout: the loop's deadline is the only
        # clock, and a retry would get the full timeout again (design 4.8).
        options = self._sdk.with_options(max_retries=0, timeout=timeout)
        endpoint = options.beta.messages if "betas" in request else options.messages
        try:
            message = endpoint.create(**request)
        except Exception as exc:
            failure = self._failure(exc)
            if failure is None:
                raise
            raise failure from exc
        usage = message.usage
        return ModelResponse(
            message_id=message.id,
            model=message.model,
            stop_reason=message.stop_reason or "",
            # The SDK's own serialisation, so a thinking block goes back byte for byte.
            content=tuple(block.to_dict(mode="json") for block in message.content),
            usage=Usage(
                usage.input_tokens or 0,
                usage.output_tokens or 0,
                usage.cache_creation_input_tokens or 0,
                usage.cache_read_input_tokens or 0,
            ),
        )

    def _failure(self, error: Exception) -> ModelCallError | None:
        """The typed error for an SDK error, or `None` for anything else (a programming error is
        not a failed call). The timeout is matched first: its class is a connection error too."""
        if self._errors is None:
            return None
        timeout_error, connection_error, status_error = self._errors
        if isinstance(error, timeout_error):
            return ModelCallError(ModelErrorKind.TIMEOUT)
        if isinstance(error, connection_error):
            return ModelCallError(ModelErrorKind.CONNECTION)
        if isinstance(error, status_error):
            status = getattr(error, "status_code", None)
            code = status if isinstance(status, int) else None
            return ModelCallError(ModelErrorKind.STATUS, code)
        return None
