from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .auth import router as auth_router
from .config import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings or Settings.from_env()
    app = FastAPI(title="Flowboard API")
    app.state.settings = app_settings
    app.add_middleware(
        SessionMiddleware,
        secret_key=app_settings.session_secret,
        session_cookie="flowboard_session",
        max_age=60 * 60 * 24 * 7,
        same_site="lax",
        https_only=app_settings.secure_cookies,
    )

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(auth_router)
    mount_frontend(app, app_settings.static_dir)
    return app


def mount_frontend(app: FastAPI, static_dir: Path) -> None:
    if static_dir.joinpath("index.html").is_file():
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="frontend")
        return


app = create_app()
