from dataclasses import dataclass
from os import environ
from pathlib import Path

from .ai import AIProviderName


@dataclass(frozen=True)
class Settings:
    host: str = "0.0.0.0"
    port: int = 8000
    database_path: Path = Path("data/flowboard.db")
    session_secret: str = "local-development-secret-change-me"
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None
    ai_provider_order: tuple[AIProviderName, ...] = ("openai", "anthropic")
    static_dir: Path = Path(__file__).parent.parent / "static"
    secure_cookies: bool = False

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            host=environ.get("HOST", cls.host),
            port=int(environ.get("PORT", cls.port)),
            database_path=Path(environ.get("DATABASE_PATH", str(cls.database_path))),
            session_secret=environ.get("SESSION_SECRET", cls.session_secret),
            openai_api_key=environ.get("OPENAI_API_KEY"),
            anthropic_api_key=environ.get("ANTHROPIC_API_KEY"),
            ai_provider_order=tuple(
                provider.strip().lower()
                for provider in environ.get(
                    "AI_PROVIDER_ORDER", ",".join(cls.ai_provider_order)
                ).split(",")
                if provider.strip()
            ),
            static_dir=Path(environ.get("STATIC_DIR", str(cls.static_dir))),
            secure_cookies=environ.get("SECURE_COOKIES", "false").lower() == "true",
        )
