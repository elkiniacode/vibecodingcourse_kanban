import uvicorn

from .config import Settings


settings = Settings.from_env()
uvicorn.run("app.main:app", host=settings.host, port=settings.port)
