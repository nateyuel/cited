import json
from collections.abc import Iterator
from typing import Any

import httpx2
import openai
import pytest

from cited.answer.llm import (
    FallbackLLM,
    LLMError,
    Message,
    OpenAICompatibleLLM,
    build_llm,
)
from cited.config import Settings

MESSAGES: list[Message] = [{"role": "user", "content": "hi"}]


def chunk(content: str | None, finish_reason: str | None = None) -> str:
    delta = {} if content is None else {"content": content}
    body = {
        "id": "x",
        "object": "chat.completion.chunk",
        "created": 0,
        "model": "m",
        "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
    }
    return f"data: {json.dumps(body)}\n\n"


def client(handler: httpx2.MockTransport) -> openai.OpenAI:
    return openai.OpenAI(
        base_url="http://test/v1",
        api_key="k",
        max_retries=0,
        http_client=httpx2.Client(transport=handler),
    )


def llm_for(response: httpx2.Response) -> OpenAICompatibleLLM:
    transport = httpx2.MockTransport(lambda request: response)
    return OpenAICompatibleLLM("test", "http://test/v1", "k", "m", client=client(transport))


def test_stream_yields_the_text_deltas() -> None:
    body = chunk("Hel") + chunk(None) + chunk("lo") + chunk(None, "stop") + "data: [DONE]\n\n"
    llm = llm_for(httpx2.Response(200, headers={"content-type": "text/event-stream"}, text=body))

    assert list(llm.stream(MESSAGES)) == ["Hel", "lo"]


@pytest.mark.parametrize("reason", ["length", "content_filter", None])
def test_a_reply_that_does_not_finish_normally_is_an_error(reason: str | None) -> None:
    body = chunk("Partial") + chunk(None, reason) + "data: [DONE]\n\n"
    llm = llm_for(httpx2.Response(200, headers={"content-type": "text/event-stream"}, text=body))
    stream = llm.stream(MESSAGES)

    assert next(stream) == "Partial"
    with pytest.raises(LLMError) as raised:
        next(stream)
    assert raised.value.code == "incomplete"


@pytest.mark.parametrize(
    ("status", "code"), [(429, "rate_limited"), (401, "unauthorized"), (500, "unavailable")]
)
def test_http_errors_become_typed_errors(status: int, code: str) -> None:
    llm = llm_for(httpx2.Response(status, json={"error": {"message": "no"}}))

    with pytest.raises(LLMError) as raised:
        list(llm.stream(MESSAGES))

    assert raised.value.code == code


def test_an_unreachable_server_is_unavailable() -> None:
    def refuse(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("refused")

    llm = OpenAICompatibleLLM(
        "test", "http://test/v1", "k", "m", client=client(httpx2.MockTransport(refuse))
    )

    with pytest.raises(LLMError) as raised:
        list(llm.stream(MESSAGES))

    assert raised.value.code == "unavailable"


class Scripted:
    """A provider that yields some tokens, then optionally fails."""

    def __init__(self, tokens: list[str], error: LLMError | None = None) -> None:
        self.tokens, self.error, self.calls = tokens, error, 0

    def stream(self, messages: list[Message]) -> Iterator[str]:
        self.calls += 1
        yield from self.tokens
        if self.error:
            raise self.error


def test_fallback_uses_the_next_provider_when_the_first_fails_before_any_text() -> None:
    first = Scripted([], LLMError("rate_limited", "limit"))
    second = Scripted(["ok"])

    assert list(FallbackLLM([first, second]).stream(MESSAGES)) == ["ok"]
    assert (first.calls, second.calls) == (1, 1)


def test_fallback_does_not_switch_after_text_has_been_sent() -> None:
    first = Scripted(["part"], LLMError("unavailable", "dropped"))
    second = Scripted(["other"])
    stream = FallbackLLM([first, second]).stream(MESSAGES)

    assert next(stream) == "part"
    with pytest.raises(LLMError):
        next(stream)
    assert second.calls == 0


def test_fallback_raises_the_last_error_when_every_provider_fails() -> None:
    providers = [
        Scripted([], LLMError("rate_limited", "a")),
        Scripted([], LLMError("unavailable", "b")),
    ]

    with pytest.raises(LLMError) as raised:
        list(FallbackLLM(providers).stream(MESSAGES))

    assert raised.value.code == "unavailable"


def test_no_providers_is_an_error_not_an_empty_answer() -> None:
    with pytest.raises(LLMError, match="no model provider") as raised:
        list(FallbackLLM([]).stream(MESSAGES))

    assert raised.value.code == "not_configured"


def settings(**values: Any) -> Settings:
    return Settings(_env_file=None, **values)


def test_providers_without_credentials_are_skipped() -> None:
    llm = build_llm(settings(llm_providers="groq,gemini,local"))

    with pytest.raises(LLMError, match="no model provider"):
        list(llm.stream(MESSAGES))


def test_configured_providers_are_built_in_order() -> None:
    llm = build_llm(
        settings(
            llm_providers="gemini,groq",
            groq_api_key="g",
            gemini_api_key="k",
            gemini_model="some-model",
        )
    )

    assert isinstance(llm, FallbackLLM)
    assert [p.name for p in llm._providers] == ["gemini", "groq"]  # type: ignore[attr-defined]


def test_gemini_needs_a_model_as_well_as_a_key() -> None:
    llm = build_llm(settings(llm_providers="gemini", gemini_api_key="k"))

    assert llm._providers == []  # type: ignore[attr-defined]


def test_an_unknown_provider_name_is_a_configuration_error() -> None:
    with pytest.raises(ValueError, match="unknown provider 'bard'"):
        build_llm(settings(llm_providers="bard"))
