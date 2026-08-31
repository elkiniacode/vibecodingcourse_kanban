import json

import anthropic
import httpx2
from pytest import mark, raises

from app.ai import (
    AIAuthenticationError,
    AIMalformedResponseError,
    AIQuotaError,
    AIRequestError,
    AITimeoutError,
    AIUnavailableError,
)
from app.anthropic_client import ANTHROPIC_MODEL, AnthropicClient


def successful_response() -> dict:
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": ANTHROPIC_MODEL,
        "content": [{"type": "text", "text": "4"}],
        "stop_reason": "end_turn",
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 1},
    }


def error_response(
    error_type: str = "invalid_request_error",
    message: str = "secret provider detail",
) -> dict:
    return {
        "type": "error",
        "error": {"type": error_type, "message": message},
        "request_id": "req_test",
    }


def test_request_uses_server_key_fixed_haiku_model_and_messages_shape() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        assert request.method == "POST"
        assert str(request.url) == "https://api.anthropic.com/v1/messages"
        assert request.headers["x-api-key"] == "test-key"
        assert request.headers["anthropic-version"] == "2023-06-01"
        assert request.headers["content-type"] == "application/json"
        assert json.loads(request.content) == {
            "max_tokens": 1024,
            "messages": [{"role": "user", "content": "2+2"}],
            "model": "claude-haiku-4-5-20251001",
        }
        return httpx2.Response(200, json=successful_response())

    with AnthropicClient(
        " test-key ", transport=httpx2.MockTransport(handler)
    ) as client:
        result = client.complete("2+2")

    assert result.content == "4"
    assert result.provider == "anthropic"
    assert result.model == ANTHROPIC_MODEL
    assert result.response_id == "msg_test"
    assert result.status == "end_turn"
    assert result.usage == {
        "input_tokens": 10,
        "output_tokens": 1,
        "total_tokens": 11,
    }


def test_structured_request_sends_json_schema_output_config() -> None:
    schema = {
        "type": "object",
        "properties": {"message": {"type": "string", "minLength": 1}},
        "required": ["message"],
        "additionalProperties": False,
    }

    def handler(request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content)
        assert body["max_tokens"] == 2048
        assert body["output_config"] == {
            "format": {
                "type": "json_schema",
                "schema": anthropic.transform_schema(schema),
            }
        }
        transformed_message = body["output_config"]["format"]["schema"]["properties"][
            "message"
        ]
        assert "minLength" not in transformed_message
        assert transformed_message["description"] == "{minLength: 1}"
        return httpx2.Response(200, json=successful_response())

    with AnthropicClient("test-key", transport=httpx2.MockTransport(handler)) as client:
        assert client.complete("prompt", response_schema=schema).content == "4"


@mark.parametrize("status_code", [401, 403])
def test_authentication_errors_are_sanitized(status_code: int) -> None:
    transport = httpx2.MockTransport(
        lambda _request: httpx2.Response(
            status_code, json=error_response("authentication_error")
        )
    )

    with raises(AIAuthenticationError, match="rejected access") as error:
        with AnthropicClient("test-key", transport=transport) as client:
            client.complete("2+2")

    assert error.value.provider == "anthropic"
    assert "secret provider detail" not in str(error.value)


@mark.parametrize(
    ("status_code", "error_type"),
    [(402, "billing_error"), (429, "rate_limit_error")],
)
def test_quota_and_billing_errors_are_fallback_eligible(
    status_code: int, error_type: str
) -> None:
    transport = httpx2.MockTransport(
        lambda _request: httpx2.Response(
            status_code, json=error_response(error_type)
        )
    )

    with raises(AIQuotaError) as error:
        with AnthropicClient("test-key", transport=transport) as client:
            client.complete("2+2")

    assert error.value.fallback_allowed is True


def test_spend_limit_bad_request_is_fallback_eligible() -> None:
    transport = httpx2.MockTransport(
        lambda _request: httpx2.Response(
            400,
            json=error_response(
                "invalid_request_error", "Organization spend limit reached"
            ),
        )
    )

    with raises(AIQuotaError, match="spend limit"):
        with AnthropicClient("test-key", transport=transport) as client:
            client.complete("2+2")


def test_timeout_error_is_fallback_eligible() -> None:
    def timeout(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ReadTimeout("timed out", request=request)

    with raises(AITimeoutError, match="did not respond in time"):
        with AnthropicClient(
            "test-key", transport=httpx2.MockTransport(timeout)
        ) as client:
            client.complete("2+2")


@mark.parametrize(
    ("status_code", "error_type"),
    [
        (408, "request_timeout"),
        (409, "conflict_error"),
        (500, "api_error"),
        (529, "overloaded_error"),
    ],
)
def test_transient_provider_errors_are_fallback_eligible(
    status_code: int, error_type: str
) -> None:
    transport = httpx2.MockTransport(
        lambda _request: httpx2.Response(
            status_code, json=error_response(error_type)
        )
    )

    with raises(AIUnavailableError) as error:
        with AnthropicClient("test-key", transport=transport) as client:
            client.complete("2+2")

    assert error.value.status_code == status_code
    assert error.value.fallback_allowed is True


def test_invalid_request_is_not_fallback_eligible() -> None:
    transport = httpx2.MockTransport(
        lambda _request: httpx2.Response(400, json=error_response())
    )

    with raises(AIRequestError) as error:
        with AnthropicClient("test-key", transport=transport) as client:
            client.complete("2+2")

    assert error.value.fallback_allowed is False
    assert "secret provider detail" not in str(error.value)


def test_network_errors_are_fallback_eligible() -> None:
    def fail(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("connection failed", request=request)

    with raises(AIUnavailableError, match="could not be reached"):
        with AnthropicClient(
            "test-key", transport=httpx2.MockTransport(fail)
        ) as client:
            client.complete("2+2")


def test_provider_failure_does_not_print_or_log_the_key(caplog, capsys) -> None:
    key = "sentinel-secret-anthropic-key"
    transport = httpx2.MockTransport(
        lambda _request: httpx2.Response(
            500, json=error_response("api_error", "failed")
        )
    )

    with raises(AIUnavailableError):
        with AnthropicClient(key, transport=transport) as client:
            client.complete("2+2")

    output = capsys.readouterr()
    assert key not in output.out
    assert key not in output.err
    assert key not in caplog.text


@mark.parametrize(
    ("field", "value"),
    [
        ("model", ""),
        ("id", ""),
        ("stop_reason", None),
        ("content", []),
    ],
)
def test_malformed_success_responses_are_rejected(field: str, value: object) -> None:
    payload = successful_response()
    payload[field] = value
    transport = httpx2.MockTransport(
        lambda _request: httpx2.Response(200, json=payload)
    )

    with raises(AIMalformedResponseError, match="invalid response"):
        with AnthropicClient("test-key", transport=transport) as client:
            client.complete("2+2")
