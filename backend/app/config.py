from dataclasses import dataclass
from os import environ
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    host: str = "0.0.0.0"
    port: int = 8000
    database_path: Path = Path("data/flowboard.db")
    session_secret: str = "local-development-secret-change-me"
    openrouter_api_key: str | None = None
    static_dir: Path = Path(__file__).parent.parent / "static"
    secure_cookies: bool = False

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            host=environ.get("HOST", cls.host),
            port=int(environ.get("PORT", cls.port)),
            database_path=Path(environ.get("DATABASE_PATH", str(cls.database_path))),
            session_secret=environ.get("SESSION_SECRET", cls.session_secret),
            openrouter_api_key=environ.get("OPENROUTER_API_KEY"),
            static_dir=Path(environ.get("STATIC_DIR", str(cls.static_dir))),
            secure_cookies=environ.get("SECURE_COOKIES", "false").lower() == "true",
        )
