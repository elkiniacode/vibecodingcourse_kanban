import re
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_fastapi_serves_next_export_assets_and_api(tmp_path: Path) -> None:
    static_dir = Path(__file__).parents[2] / "frontend" / "out"
    assert static_dir.joinpath("index.html").is_file(), "Run the frontend production build first"
    client = TestClient(
        create_app(
            Settings(
                static_dir=static_dir,
                session_secret="test-secret",
                database_path=tmp_path / "flowboard.db",
            )
        )
    )

    page = client.get("/")
    script_path = re.search(r'src="(/_next/static/[^"]+\.js)"', page.text)

    assert page.status_code == 200
    assert "Flowboard" in page.text
    assert script_path is not None
    assert client.get(script_path.group(1)).status_code == 200
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/missing-static-path").status_code == 404
