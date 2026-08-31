from argparse import ArgumentParser
from pathlib import Path
from time import perf_counter

from dotenv import load_dotenv

from .ai import AIError, AIProviderName, AIProvidersExhaustedError, create_ai_router
from .config import Settings


PROJECT_ENV = Path(__file__).parents[2] / ".env"


def main() -> int:
    parser = ArgumentParser(description="Run one non-secret live AI connectivity check.")
    parser.add_argument(
        "provider",
        choices=("auto", "openai", "anthropic"),
        default="auto",
        nargs="?",
    )
    selected = parser.parse_args().provider

    load_dotenv(PROJECT_ENV, override=False)
    settings = Settings.from_env()
    preferred: AIProviderName | None = None if selected == "auto" else selected
    started = perf_counter()
    try:
        with create_ai_router(
            openai_api_key=settings.openai_api_key,
            anthropic_api_key=settings.anthropic_api_key,
            provider_order=settings.ai_provider_order,
        ) as router:
            response = router.complete(
                "Return exactly the single digit answer to 2+2, with no other text.",
                preferred_provider=preferred,
                allow_fallback=selected == "auto",
            )
    except AIError as error:
        status = (
            f" status_code={error.status_code}"
            if error.status_code is not None
            else ""
        )
        provider = f" provider={error.provider}" if error.provider else ""
        attempts = ""
        if isinstance(error, AIProvidersExhaustedError):
            attempts = " attempts=" + ",".join(
                f"{name}:{code}" for name, code in error.attempts
            )
        print(f"FAIL code={error.code}{provider}{status}{attempts} detail={error}")
        return 1

    duration_ms = round((perf_counter() - started) * 1000)
    metadata = (
        f"provider={response.provider} model={response.model} "
        f"response_id_present={bool(response.response_id)} "
        f"status={response.status} duration_ms={duration_ms}"
    )
    if response.content.strip() != "4":
        print(f"FAIL code=incorrect_answer {metadata}")
        return 1

    print(f"PASS {metadata}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
