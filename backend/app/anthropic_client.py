from typing import Any

import anthropic
import httpx2

from .ai import (
    AI_TIMEOUT,
    AIAuthenticationError,
    AIMalformedResponseError,
    AIQuotaError,
    AIRequestError,
    AIResponse,
    AITimeoutError,
    AIUnavailableError,
)


ANTHROPIC_MODEL = "claude-haiku-4-5-20251001"


class AnthropicClient:
    provider = "anthropic"
    model = ANTHROPIC_MODEL

    def __init__(
        self,
        api_key: str,
        *,
        transport: httpx2.BaseTransport | None = None,
    ) -> None:
        http_client = (
            anthropic.DefaultHttpxClient(transport=transport) if transport else None
        )
        self._client = anthropic.Anthropic(
            api_key=api_key.strip(),
            timeout=AI_TIMEOUT,
            max_retries=0,
            http_client=http_client,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "AnthropicClient":
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def complete(
        self, prompt: str, *, response_schema: dict[str, Any] | None = None
    ) -> AIResponse:
        request: dict[str, Any] = {
            "model": ANTHROPIC_MODEL,
            "max_tokens": 1024 if response_schema is None else 2048,
            "messages": [{"role": "user", "content": prompt}],
        }
        if response_schema is not None:
            request["output_config"] = {
                "format": {
                    "type": "json_schema",
                    "schema": anthropic.transform_schema(response_schema),
                }
            }
        try:
            response = self._client.messages.create(**request)
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as error:
            raise AIAuthenticationError(
                "Anthropic rejected access for the configured API key.",
                provider="anthropic",
                status_code=error.status_code,
            ) from error
        except anthropic.RateLimitError as error:
            raise AIQuotaError(
                "Anthropic rate limit or quota reached.",
                provider="anthropic",
                status_code=error.status_code,
            ) from error
        except anthropic.APITimeoutError as error:
            raise AITimeoutError(
                "Anthropic did not respond in time.", provider="anthropic"
            ) from error
        except anthropic.APIConnectionError as error:
            raise AIUnavailableError(
                "Anthropic could not be reached.", provider="anthropic"
            ) from error
        except anthropic.APIResponseValidationError as error:
            raise AIMalformedResponseError(
                "Anthropic returned an invalid response.", provider="anthropic"
            ) from error
        except anthropic.BadRequestError as error:
            if _is_spend_limit_error(error):
                raise AIQuotaError(
                    "Anthropic spend limit reached.",
                    provider="anthropic",
                    status_code=error.status_code,
                ) from error
            raise AIRequestError(
                "Anthropic rejected the request.",
                provider="anthropic",
                status_code=error.status_code,
            ) from error
        except anthropic.APIStatusError as error:
            if error.status_code == 402:
                raise AIQuotaError(
                    "Anthropic billing or quota is unavailable.",
                    provider="anthropic",
                    status_code=error.status_code,
                ) from error
            if error.status_code in (408, 409) or error.status_code >= 500:
                raise AIUnavailableError(
                    "Anthropic is temporarily unavailable.",
                    provider="anthropic",
                    status_code=error.status_code,
                ) from error
            raise AIRequestError(
                "Anthropic rejected the request.",
                provider="anthropic",
                status_code=error.status_code,
            ) from error

        content = "".join(
            block.text for block in response.content if block.type == "text"
        ).strip()
        if (
            not content
            or not response.model.strip()
            or not response.id.strip()
            or not response.stop_reason
        ):
            raise AIMalformedResponseError(
                "Anthropic returned an invalid response.", provider="anthropic"
            )

        input_tokens = response.usage.input_tokens
        output_tokens = response.usage.output_tokens
        return AIResponse(
            content=content,
            provider="anthropic",
            model=response.model,
            response_id=response.id,
            status=response.stop_reason,
            usage={
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": input_tokens + output_tokens,
            },
        )


def _is_spend_limit_error(error: anthropic.BadRequestError) -> bool:
    body = error.body
    if not isinstance(body, dict):
        return False
    detail = body.get("error")
    if not isinstance(detail, dict):
        return False
    message = detail.get("message")
    return isinstance(message, str) and "spend limit" in message.lower()
