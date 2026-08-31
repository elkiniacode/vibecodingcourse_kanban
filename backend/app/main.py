from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .auth import router as auth_router
from .board import router as board_router
from .chat import router as chat_router
from .ai import create_ai_router
from .config import Settings
from .database import Database, DatabaseConflict, PositionConflict, RecordNotFound


def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings or Settings.from_env()
    ai_router = create_ai_router(
        openai_api_key=app_settings.openai_api_key,
        anthropic_api_key=app_settings.anthropic_api_key,
        provider_order=app_settings.ai_provider_order,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        ai_router.close()

    app = FastAPI(title="Flowboard API", lifespan=lifespan)
    app.state.settings = app_settings
    app.state.database = Database(app_settings.database_path)
    app.state.database.initialize()
    app.state.ai_router = ai_router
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

    @app.exception_handler(RecordNotFound)
    async def record_not_found(_request: Request, error: RecordNotFound) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": f"{error.resource} not found."},
        )

    @app.exception_handler(PositionConflict)
    async def position_conflict(_request: Request, _error: PositionConflict) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": "The target position is no longer available."},
        )

    @app.exception_handler(DatabaseConflict)
    async def database_conflict(_request: Request, _error: DatabaseConflict) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": "The board changed; reload and try again."},
        )

    app.include_router(auth_router)
    app.include_router(board_router)
    app.include_router(chat_router)
    mount_frontend(app, app_settings.static_dir)
    return app


def mount_frontend(app: FastAPI, static_dir: Path) -> None:
    if static_dir.joinpath("index.html").is_file():
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="frontend")
        return
