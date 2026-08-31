from dataclasses import dataclass, field
from typing import Any

from pytest import mark, raises

from app.ai import (
    AIAuthenticationError,
    AIConfigurationError,
    AIMalformedResponseError,
    AIProviderName,
    AIProvidersExhaustedError,
    AIQuotaError,
    AIRequestError,
    AIResponse,
    AIRouter,
    AIUnavailableError,
    create_ai_router,
)
from app.config import Settings


@dataclass
class FakeClient:
    provider: AIProviderName
    result: AIResponse | Exception
    model: str = "test-model"
    calls: list[str] = field(default_factory=list)
    schemas: list[dict[str, Any] | None] = field(default_factory=list)
    closed: bool = False

    def complete(
        self, prompt: str, *, response_schema: dict[str, Any] | None = None
    ) -> AIResponse:
        self.calls.append(prompt)
        self.schemas.append(response_schema)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result

    def close(self) -> None:
        self.closed = True


def response(provider: AIProviderName) -> AIResponse:
    return AIResponse(
        content="4",
        provider=provider,
        model=f"{provider}-model",
        response_id="response-id",
        status="completed",
        usage={},
    )


def test_configured_order_selects_first_provider() -> None:
    openai = FakeClient("openai", response("openai"))
    anthropic = FakeClient("anthropic", response("anthropic"))

    with AIRouter(
        {"openai": openai, "anthropic": anthropic},
        ("anthropic", "openai"),
    ) as router:
        result = router.complete("prompt")

    assert result.provider == "anthropic"
    assert anthropic.calls == ["prompt"]
    assert openai.calls == []
    assert anthropic.closed is True
    assert openai.closed is True


def test_preferred_provider_overrides_configured_order() -> None:
    openai = FakeClient("openai", response("openai"))
    anthropic = FakeClient("anthropic", response("anthropic"))
    router = AIRouter(
        {"openai": openai, "anthropic": anthropic},
        ("openai", "anthropic"),
    )

    result = router.complete("prompt", preferred_provider="anthropic")

    assert result.provider == "anthropic"
    assert anthropic.calls == ["prompt"]
    assert openai.calls == []


@mark.parametrize(
    "first_error",
    [
        AIConfigurationError("missing", provider="openai"),
        AIAuthenticationError("invalid key", provider="openai"),
        AIQuotaError("quota", provider="openai", status_code=429),
        AIUnavailableError("down", provider="openai", status_code=503),
    ],
)
def test_fallback_eligible_failure_uses_next_provider(first_error: Exception) -> None:
    openai = FakeClient("openai", first_error)
    anthropic = FakeClient("anthropic", response("anthropic"))
    router = AIRouter({"openai": openai, "anthropic": anthropic})

    result = router.complete("prompt")

    assert result.provider == "anthropic"
    assert openai.calls == ["prompt"]
    assert anthropic.calls == ["prompt"]


def test_structured_schema_is_preserved_across_fallback() -> None:
    schema = {"type": "object", "additionalProperties": False}
    openai = FakeClient(
        "openai", AIQuotaError("quota", provider="openai", status_code=429)
    )
    anthropic = FakeClient("anthropic", response("anthropic"))
    router = AIRouter({"openai": openai, "anthropic": anthropic})

    result = router.complete("prompt", response_schema=schema)

    assert result.provider == "anthropic"
    assert openai.schemas == [schema]
    assert anthropic.schemas == [schema]


def test_missing_key_is_skipped_without_constructing_or_calling_a_client() -> None:
    anthropic = FakeClient("anthropic", response("anthropic"))
    router = AIRouter({"anthropic": anthropic})

    result = router.complete("prompt")

    assert result.provider == "anthropic"
    assert anthropic.calls == ["prompt"]


def test_no_fallback_mode_raises_first_provider_failure() -> None:
    openai = FakeClient(
        "openai", AIQuotaError("quota", provider="openai", status_code=429)
    )
    anthropic = FakeClient("anthropic", response("anthropic"))
    router = AIRouter({"openai": openai, "anthropic": anthropic})

    with raises(AIQuotaError):
        router.complete("prompt", allow_fallback=False)

    assert anthropic.calls == []


@mark.parametrize(
    "first_error",
    [
        AIRequestError("bad request", provider="openai", status_code=400),
        AIMalformedResponseError("bad response", provider="openai"),
    ],
)
def test_non_fallback_failure_does_not_hide_contract_errors(
    first_error: Exception,
) -> None:
    openai = FakeClient("openai", first_error)
    anthropic = FakeClient("anthropic", response("anthropic"))
    router = AIRouter({"openai": openai, "anthropic": anthropic})

    with raises(type(first_error)):
        router.complete("prompt")

    assert anthropic.calls == []


def test_all_failures_return_sanitized_attempt_metadata() -> None:
    openai = FakeClient(
        "openai", AIQuotaError("secret openai detail", provider="openai")
    )
    anthropic = FakeClient(
        "anthropic", AIUnavailableError("secret anthropic detail", provider="anthropic")
    )
    router = AIRouter({"openai": openai, "anthropic": anthropic})

    with raises(AIProvidersExhaustedError) as error:
        router.complete("prompt")

    assert error.value.attempts == (
        ("openai", "quota"),
        ("anthropic", "unavailable"),
    )
    assert "secret" not in str(error.value)


def test_no_keys_fail_before_any_network_client_exists() -> None:
    with create_ai_router(
        openai_api_key=None,
        anthropic_api_key="  ",
    ) as router:
        with raises(AIProvidersExhaustedError) as error:
            router.complete("prompt")

    assert error.value.attempts == (
        ("openai", "configuration"),
        ("anthropic", "configuration"),
    )


@mark.parametrize(
    "provider_order",
    [(), ("openai", "openai"), ("unknown",)],
)
def test_invalid_provider_order_is_rejected(provider_order) -> None:
    with raises(AIConfigurationError, match="AI_PROVIDER_ORDER"):
        AIRouter({}, provider_order)


def test_settings_load_both_keys_and_provider_order(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "openai-key")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "anthropic-key")
    monkeypatch.setenv("AI_PROVIDER_ORDER", "anthropic, openai")

    settings = Settings.from_env()

    assert settings.openai_api_key == "openai-key"
    assert settings.anthropic_api_key == "anthropic-key"
    assert settings.ai_provider_order == ("anthropic", "openai")
