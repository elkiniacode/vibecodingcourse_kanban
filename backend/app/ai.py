from dataclasses import dataclass
from typing import Any, Literal, Protocol

import httpx2


AIProviderName = Literal["openai", "anthropic"]
AI_PROVIDERS: tuple[AIProviderName, ...] = ("openai", "anthropic")
AI_TIMEOUT = httpx2.Timeout(connect=5.0, read=60.0, write=10.0, pool=5.0)


@dataclass(frozen=True)
class AIResponse:
    content: str
    provider: AIProviderName
    model: str
    response_id: str
    status: str
    usage: dict[str, int]


class AIError(RuntimeError):
    code = "ai_error"
    fallback_allowed = False

    def __init__(
        self,
        message: str,
        *,
        provider: AIProviderName | None = None,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.status_code = status_code


class AIConfigurationError(AIError):
    code = "configuration"
    fallback_allowed = True


class AIAuthenticationError(AIError):
    code = "authentication"
    fallback_allowed = True


class AIQuotaError(AIError):
    code = "quota"
    fallback_allowed = True


class AITimeoutError(AIError):
    code = "timeout"
    fallback_allowed = True


class AIUnavailableError(AIError):
    code = "unavailable"
    fallback_allowed = True


class AIRequestError(AIError):
    code = "request"


class AIMalformedResponseError(AIError):
    code = "malformed_response"


class AIProvidersExhaustedError(AIError):
    code = "providers_exhausted"

    def __init__(self, attempts: tuple[tuple[AIProviderName, str], ...]) -> None:
        super().__init__("No configured AI provider could complete the request.")
        self.attempts = attempts


class AIProvider(Protocol):
    provider: AIProviderName
    model: str

    def complete(
        self, prompt: str, *, response_schema: dict[str, Any] | None = None
    ) -> AIResponse: ...

    def close(self) -> None: ...


class AIRouter:
    def __init__(
        self,
        clients: dict[AIProviderName, AIProvider],
        provider_order: tuple[AIProviderName, ...] = AI_PROVIDERS,
    ) -> None:
        if not provider_order:
            raise AIConfigurationError("AI_PROVIDER_ORDER must not be empty.")
        if len(set(provider_order)) != len(provider_order):
            raise AIConfigurationError("AI_PROVIDER_ORDER contains a duplicate provider.")
        if any(provider not in AI_PROVIDERS for provider in provider_order):
            raise AIConfigurationError("AI_PROVIDER_ORDER contains an unknown provider.")

        self._clients = clients
        self._provider_order = provider_order

    def close(self) -> None:
        for client in self._clients.values():
            client.close()

    def __enter__(self) -> "AIRouter":
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def complete(
        self,
        prompt: str,
        *,
        preferred_provider: AIProviderName | None = None,
        allow_fallback: bool = True,
        response_schema: dict[str, Any] | None = None,
    ) -> AIResponse:
        order = self._ordered_providers(preferred_provider)
        if not allow_fallback:
            order = order[:1]

        attempts: list[tuple[AIProviderName, str]] = []
        for provider in order:
            client = self._clients.get(provider)
            if client is None:
                error = AIConfigurationError(
                    f"{provider} API key is not configured.", provider=provider
                )
                if not allow_fallback:
                    raise error
                attempts.append((provider, error.code))
                continue

            try:
                if response_schema is None:
                    return client.complete(prompt)
                return client.complete(prompt, response_schema=response_schema)
            except AIError as error:
                if not allow_fallback or not error.fallback_allowed:
                    raise
                attempts.append((provider, error.code))

        raise AIProvidersExhaustedError(tuple(attempts))

    def _ordered_providers(
        self, preferred_provider: AIProviderName | None
    ) -> tuple[AIProviderName, ...]:
        if preferred_provider is None:
            return self._provider_order
        if preferred_provider not in AI_PROVIDERS:
            raise AIConfigurationError("Unknown preferred AI provider.")
        return (preferred_provider,) + tuple(
            provider
            for provider in self._provider_order
            if provider != preferred_provider
        )


def create_ai_router(
    *,
    openai_api_key: str | None,
    anthropic_api_key: str | None,
    provider_order: tuple[AIProviderName, ...] = AI_PROVIDERS,
) -> AIRouter:
    from .anthropic_client import AnthropicClient
    from .openai_client import OpenAIClient

    clients: dict[AIProviderName, AIProvider] = {}
    if openai_api_key and openai_api_key.strip():
        clients["openai"] = OpenAIClient(openai_api_key)
    if anthropic_api_key and anthropic_api_key.strip():
        clients["anthropic"] = AnthropicClient(anthropic_api_key)
    return AIRouter(clients, provider_order)
