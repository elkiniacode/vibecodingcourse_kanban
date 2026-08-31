from argparse import ArgumentParser
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from dotenv import load_dotenv
from fastapi.testclient import TestClient

from .config import Settings
from .main import create_app


PROJECT_ENV = Path(__file__).parents[2] / ".env"
LIVE_CARD_TITLE = "Part 9 disposable live card"


def main() -> int:
    parser = ArgumentParser(
        description="Run two non-secret live structured chat checks on disposable data."
    )
    parser.add_argument(
        "provider",
        choices=("auto", "openai", "anthropic"),
        default="auto",
        nargs="?",
    )
    selected = parser.parse_args().provider

    load_dotenv(PROJECT_ENV, override=False)
    configured = Settings.from_env()
    provider_order = (
        configured.ai_provider_order if selected == "auto" else (selected,)
    )
    started = perf_counter()

    with TemporaryDirectory(prefix="flowboard-part9-") as directory:
        settings = replace(
            configured,
            database_path=Path(directory) / "flowboard.db",
            static_dir=Path(directory) / "missing-static",
            session_secret="disposable-live-contract-secret",
            ai_provider_order=provider_order,
        )
        try:
            with TestClient(create_app(settings)) as client:
                login = client.post(
                    "/api/auth/login",
                    json={"username": "user", "password": "password"},
                )
                if login.status_code != 200:
                    return fail("login", login.status_code)

                original = client.get("/api/board").json()
                text_only = client.post(
                    "/api/chat",
                    json={
                        "message": (
                            "Reply with a short acknowledgement. Do not change the board."
                        )
                    },
                )
                if text_only.status_code != 200:
                    return fail("text_only_http", text_only.status_code)
                text_body = text_only.json()
                if text_body["appliedOperations"] or text_body["board"] != original:
                    return fail("text_only_contract")

                backlog_count = len(original["columns"][0]["cards"])
                board_change = client.post(
                    "/api/chat",
                    json={
                        "message": (
                            f'Create exactly one card titled "{LIVE_CARD_TITLE}" with details '
                            '"Temporary contract verification" at the end of the Backlog '
                            "column. Do not make any other changes."
                        )
                    },
                )
                if board_change.status_code != 200:
                    return fail("board_change_http", board_change.status_code)
                change_body = board_change.json()
                cards = change_body["board"]["columns"][0]["cards"]
                if (
                    len(change_body["appliedOperations"]) != 1
                    or len(cards) != backlog_count + 1
                    or cards[-1]["title"] != LIVE_CARD_TITLE
                ):
                    return fail("board_change_contract")
        except Exception as error:
            return fail(type(error).__name__)

    duration_ms = round((perf_counter() - started) * 1000)
    providers = f'{text_body["provider"]},{change_body["provider"]}'
    models = f'{text_body["model"]},{change_body["model"]}'
    print(
        "PASS "
        f"providers={providers} models={models} "
        "text_only_operations=0 board_change_operations=1 "
        f"disposable_database_removed=true duration_ms={duration_ms}"
    )
    return 0


def fail(code: str, status_code: int | None = None) -> int:
    status = f" status_code={status_code}" if status_code is not None else ""
    print(f"FAIL code={code}{status}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
