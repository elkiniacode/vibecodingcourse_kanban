from typing import Any

import httpx2
import openai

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


OPENAI_MODEL = "gpt-4o-mini"


class OpenAIClient:
    provider = "openai"
    model = OPENAI_MODEL

    def __init__(
        self,
        api_key: str,
        *,
        transport: httpx2.BaseTransport | None = None,
    ) -> None:
        http_client = httpx2.Client(transport=transport) if transport else None
        self._client = openai.OpenAI(
            api_key=api_key.strip(),
            timeout=AI_TIMEOUT,
            max_retries=0,
            http_client=http_client,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "OpenAIClient":
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def complete(
        self, prompt: str, *, response_schema: dict[str, Any] | None = None
    ) -> AIResponse:
        request: dict[str, Any] = {
            "model": OPENAI_MODEL,
            "input": prompt,
            "store": False,
        }
        if response_schema is not None:
            request["max_output_tokens"] = 2048
            request["text"] = {
                "format": {
                    "type": "json_schema",
                    "name": "flowboard_chat_response",
                    "strict": True,
                    "schema": response_schema,
                }
            }
        try:
            response = self._client.responses.create(**request)
        except (openai.AuthenticationError, openai.PermissionDeniedError) as error:
            raise AIAuthenticationError(
                "OpenAI rejected access for the configured API key.",
                provider="openai",
                status_code=error.status_code,
            ) from error
        except openai.RateLimitError as error:
            raise AIQuotaError(
                "OpenAI rate limit or quota reached.",
                provider="openai",
                status_code=error.status_code,
            ) from error
        except openai.APITimeoutError as error:
            raise AITimeoutError(
                "OpenAI did not respond in time.", provider="openai"
            ) from error
        except openai.APIConnectionError as error:
            raise AIUnavailableError(
                "OpenAI could not be reached.", provider="openai"
            ) from error
        except openai.APIResponseValidationError as error:
            raise AIMalformedResponseError(
                "OpenAI returned an invalid response.", provider="openai"
            ) from error
        except openai.APIStatusError as error:
            if error.status_code == 402:
                raise AIQuotaError(
                    "OpenAI billing or quota is unavailable.",
                    provider="openai",
                    status_code=error.status_code,
                ) from error
            if error.status_code in (408, 409) or error.status_code >= 500:
                raise AIUnavailableError(
                    "OpenAI is temporarily unavailable.",
                    provider="openai",
                    status_code=error.status_code,
                ) from error
            raise AIRequestError(
                "OpenAI rejected the request.",
                provider="openai",
                status_code=error.status_code,
            ) from error

        if (
            response.status != "completed"
            or not response.output_text.strip()
            or not response.model.strip()
            or not response.id.strip()
        ):
            raise AIMalformedResponseError(
                "OpenAI returned an invalid response.", provider="openai"
            )

        usage = {}
        if response.usage is not None:
            usage = {
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens,
                "total_tokens": response.usage.total_tokens,
            }
        return AIResponse(
            content=response.output_text,
            provider="openai",
            model=response.model,
            response_id=response.id,
            status=response.status,
            usage=usage,
        )
