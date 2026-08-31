import json

import httpx2
from pytest import mark, raises

from app.ai import (
    AI_TIMEOUT,
    AIAuthenticationError,
    AIMalformedResponseError,
    AIQuotaError,
    AIRequestError,
    AITimeoutError,
    AIUnavailableError,
)
from app.openai_client import OPENAI_MODEL, OpenAIClient


def successful_response() -> dict:
    return {
        "id": "resp_test",
        "object": "response",
        "created_at": 1,
        "status": "completed",
        "error": None,
        "incomplete_details": None,
        "instructions": None,
        "max_output_tokens": 16,
        "model": OPENAI_MODEL,
        "output": [
            {
                "id": "msg_test",
                "type": "message",
                "status": "completed",
                "role": "assistant",
                "content": [
                    {"type": "output_text", "text": "4", "annotations": []}
                ],
            }
        ],
        "parallel_tool_calls": True,
        "previous_response_id": None,
        "store": False,
        "temperature": 1.0,
        "text": {"format": {"type": "text"}},
        "tool_choice": "auto",
        "tools": [],
        "top_p": 1.0,
        "truncation": "disabled",
        "usage": {
            "input_tokens": 10,
            "input_tokens_details": {"cached_tokens": 0},
            "output_tokens": 1,
            "output_tokens_details": {"reasoning_tokens": 0},
            "total_tokens": 11,
        },
    }


def error_response(message: str = "secret provider detail") -> dict:
    return {
        "error": {
            "message": message,
            "type": "invalid_request_error",
            "param": None,
            "code": "test_error",
        }
    }


def test_request_uses_server_key_fixed_model_and_responses_shape() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        assert request.method == "POST"
        assert str(request.url) == "https://api.openai.com/v1/responses"
        assert request.headers["authorization"] == "Bearer test-key"
        assert request.headers["content-type"] == "application/json"
        assert json.loads(request.content) == {
            "input": "2+2",
            "model": "gpt-4o-mini",
            "store": False,
        }
        return httpx2.Response(200, json=successful_response())

    with OpenAIClient(" test-key ", transport=httpx2.MockTransport(handler)) as client:
        result = client.complete("2+2")

    assert result.content == "4"
    assert result.provider == "openai"
    assert result.model == OPENAI_MODEL
    assert result.response_id == "resp_test"
    assert result.status == "completed"
    assert result.usage == {
        "input_tokens": 10,
        "output_tokens": 1,
        "total_tokens": 11,
    }


def test_structured_request_sends_strict_json_schema() -> None:
    schema = {
        "type": "object",
        "properties": {"message": {"type": "string"}},
        "required": ["message"],
        "additionalProperties": False,
    }

    def handler(request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content)
        assert body["max_output_tokens"] == 2048
        assert body["text"] == {
            "format": {
                "type": "json_schema",
                "name": "flowboard_chat_response",
                "strict": True,
                "schema": schema,
            }
        }
        return httpx2.Response(200, json=successful_response())

    with OpenAIClient("test-key", transport=httpx2.MockTransport(handler)) as client:
        assert client.complete("prompt", response_schema=schema).content == "4"


def test_transport_timeouts_are_explicit() -> None:
    assert AI_TIMEOUT.connect == 5.0
    assert AI_TIMEOUT.read == 60.0
    assert AI_TIMEOUT.write == 10.0
    assert AI_TIMEOUT.pool == 5.0


@mark.parametrize("status_code", [401, 403])
def test_authentication_errors_are_sanitized(status_code: int) -> None:
    transport = httpx2.MockTransport(
        lambda _request: httpx2.Response(status_code, json=error_response())
    )

    with raises(AIAuthenticationError, match="rejected access") as error:
        with OpenAIClient("test-key", transport=transport) as client:
            client.complete("2+2")

    assert error.value.provider == "openai"
    assert "secret provider detail" not in str(error.value)


@mark.parametrize("status_code", [402, 429])
def test_quota_and_billing_errors_are_fallback_eligible(status_code: int) -> None:
    transport = httpx2.MockTransport(
        lambda _request: httpx2.Response(status_code, json=error_response())
    )

    with raises(AIQuotaError) as error:
        with OpenAIClient("test-key", transport=transport) as client:
            client.complete("2+2")

    assert error.value.fallback_allowed is True


def test_timeout_error_is_fallback_eligible() -> None:
    def timeout(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ReadTimeout("timed out", request=request)

    with raises(AITimeoutError, match="did not respond in time"):
        with OpenAIClient(
            "test-key", transport=httpx2.MockTransport(timeout)
        ) as client:
            client.complete("2+2")


@mark.parametrize("status_code", [408, 409, 500, 503])
def test_transient_provider_errors_are_fallback_eligible(status_code: int) -> None:
    transport = httpx2.MockTransport(
        lambda _request: httpx2.Response(status_code, json=error_response())
    )

    with raises(AIUnavailableError) as error:
        with OpenAIClient("test-key", transport=transport) as client:
            client.complete("2+2")

    assert error.value.status_code == status_code
    assert error.value.fallback_allowed is True


def test_invalid_request_is_not_fallback_eligible() -> None:
    transport = httpx2.MockTransport(
        lambda _request: httpx2.Response(400, json=error_response())
    )

    with raises(AIRequestError) as error:
        with OpenAIClient("test-key", transport=transport) as client:
            client.complete("2+2")

    assert error.value.fallback_allowed is False
    assert "secret provider detail" not in str(error.value)


def test_network_errors_are_fallback_eligible() -> None:
    def fail(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("connection failed", request=request)

    with raises(AIUnavailableError, match="could not be reached"):
        with OpenAIClient(
            "test-key", transport=httpx2.MockTransport(fail)
        ) as client:
            client.complete("2+2")


def test_provider_failure_does_not_print_or_log_the_key(caplog, capsys) -> None:
    key = "sentinel-secret-openai-key"
    transport = httpx2.MockTransport(
        lambda _request: httpx2.Response(500, json=error_response("failed"))
    )

    with raises(AIUnavailableError):
        with OpenAIClient(key, transport=transport) as client:
            client.complete("2+2")

    output = capsys.readouterr()
    assert key not in output.out
    assert key not in output.err
    assert key not in caplog.text


@mark.parametrize(
    ("field", "value"),
    [
        ("status", "incomplete"),
        ("model", ""),
        ("id", ""),
        ("output", []),
    ],
)
def test_malformed_success_responses_are_rejected(field: str, value: object) -> None:
    payload = successful_response()
    payload[field] = value
    transport = httpx2.MockTransport(
        lambda _request: httpx2.Response(200, json=payload)
    )

    with raises(AIMalformedResponseError, match="invalid response"):
        with OpenAIClient("test-key", transport=transport) as client:
            client.complete("2+2")
