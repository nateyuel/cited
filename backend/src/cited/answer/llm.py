"""One streaming interface over OpenAI-compatible providers (Groq, Gemini, local)."""

from collections.abc import Iterator, Sequence
from typing import Literal, Protocol, TypedDict, cast

import openai
from openai.types.chat import ChatCompletionMessageParam

from cited.config import Settings

GROQ_URL = "https://api.groq.com/openai/v1"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
REQUEST_TIMEOUT_SECONDS = 60.0


class Message(TypedDict):
    role: Literal["system", "user", "assistant"]
    content: str


class LLMError(Exception):
    """A provider could not answer. `code` says why, so callers can react."""

    def __init__(
        self,
        code: Literal[
            "rate_limited", "unauthorized", "unavailable", "incomplete", "not_configured"
        ],
        message: str,
    ):
        super().__init__(message)
        self.code = code


class LLM(Protocol):
    def stream(self, messages: list[Message]) -> Iterator[str]: ...


class OpenAICompatibleLLM:
    """Any provider that speaks the OpenAI chat completions API."""

    def __init__(
        self,
        name: str,
        base_url: str,
        api_key: str,
        model: str,
        client: openai.OpenAI | None = None,
    ) -> None:
        self.name = name
        self._model = model
        # No client retries: a rate limit should fall through to the next provider
        # at once instead of waiting here.
        self._client = client or openai.OpenAI(
            base_url=base_url, api_key=api_key, max_retries=0, timeout=REQUEST_TIMEOUT_SECONDS
        )

    def stream(self, messages: list[Message]) -> Iterator[str]:
        try:
            # Message is the plain system/user/assistant subset of OpenAI's message union.
            response = self._client.chat.completions.create(
                model=self._model,
                messages=cast("list[ChatCompletionMessageParam]", messages),
                stream=True,
                temperature=0,
            )
            finish_reason = None
            for chunk in response:
                if not chunk.choices:
                    continue
                finish_reason = chunk.choices[0].finish_reason or finish_reason
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
            # Anything but "stop" (a length limit, a content filter, a dropped stream)
            # leaves a partial answer that must not be presented as a whole one.
            if finish_reason != "stop":
                raise LLMError("incomplete", f"{self.name} stopped early ({finish_reason})")
        except openai.RateLimitError as exc:
            raise LLMError("rate_limited", f"{self.name} is rate limited") from exc
        except openai.AuthenticationError as exc:
            raise LLMError("unauthorized", f"{self.name} rejected the API key") from exc
        except openai.APIConnectionError as exc:
            raise LLMError("unavailable", f"could not reach {self.name}") from exc
        except openai.APIStatusError as exc:
            raise LLMError("unavailable", f"{self.name} returned {exc.status_code}") from exc


class FallbackLLM:
    """Try providers in order. Only a failure before the first token moves on."""

    def __init__(self, providers: Sequence[LLM]) -> None:
        self._providers = providers

    def stream(self, messages: list[Message]) -> Iterator[str]:
        if not self._providers:
            raise LLMError("not_configured", "no model provider is configured")
        last: LLMError | None = None
        for provider in self._providers:
            started = False
            try:
                for token in provider.stream(messages):
                    started = True
                    yield token
                return
            except LLMError as exc:
                # Once text has reached the caller it cannot be taken back or mixed
                # with another model's answer.
                if started:
                    raise
                last = exc
        assert last is not None
        raise last


def build_llm(settings: Settings) -> LLM:
    """Build the provider chain named in `settings.llm_providers`.

    A provider without its key (or model) is skipped, so one `.env` can serve a
    laptop with only a local model and a server with hosted keys.
    """
    providers: list[LLM] = []
    for name in (n.strip() for n in settings.llm_providers.split(",") if n.strip()):
        if name == "groq":
            if settings.groq_api_key:
                providers.append(
                    OpenAICompatibleLLM(
                        "groq", GROQ_URL, settings.groq_api_key, settings.groq_model
                    )
                )
        elif name == "gemini":
            if settings.gemini_api_key and settings.gemini_model:
                providers.append(
                    OpenAICompatibleLLM(
                        "gemini", GEMINI_URL, settings.gemini_api_key, settings.gemini_model
                    )
                )
        elif name == "local":
            if settings.local_model:
                providers.append(
                    OpenAICompatibleLLM(
                        "local", settings.local_base_url, "not-needed", settings.local_model
                    )
                )
        else:
            raise ValueError(f"unknown provider {name!r}; use groq, gemini or local")
    return FallbackLLM(providers)
