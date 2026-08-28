from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from pytest import fixture, mark

from app.config import Settings
from app.main import create_app


def make_client(static_dir: Path, database_path: Path) -> TestClient:
    settings = Settings(
        static_dir=static_dir, session_secret="test-secret", database_path=database_path
    )
    return TestClient(create_app(settings))


@fixture
def client(tmp_path: Path) -> TestClient:
    return make_client(Path("missing-static-directory"), tmp_path / "flowboard.db")


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_login_sets_signed_session_cookie_and_session_can_be_read(client: TestClient) -> None:
    response = client.post("/api/auth/login", json={"username": "user", "password": "password"})

    assert response.status_code == 200
    assert response.json() == {"username": "user"}
    cookie = response.headers["set-cookie"]
    cookie_attributes = cookie.lower()
    assert "flowboard_session=" in cookie
    assert "httponly" in cookie_attributes
    assert "samesite=lax" in cookie_attributes
    assert "path=/" in cookie_attributes
    assert "password" not in cookie
    assert client.get("/api/auth/session").json() == {"username": "user"}


@mark.parametrize(
    ("username", "password"),
    [("someone", "password"), ("user", "wrong"), ("someone", "wrong")],
)
def test_login_rejects_every_invalid_credential_combination(
    username: str, password: str, tmp_path: Path
) -> None:
    client = make_client(Path("missing-static-directory"), tmp_path / "flowboard.db")
    response = client.post(
        "/api/auth/login", json={"username": username, "password": password}
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "The username or password is incorrect."}
    assert "set-cookie" not in response.headers


def test_session_and_logout_require_authentication(client: TestClient) -> None:
    for path, method in [("/api/auth/session", client.get), ("/api/auth/logout", client.post)]:
        response = method(path)
        assert response.status_code == 401
        assert response.json() == {"detail": "Authentication is required."}


def test_invalid_signed_cookie_is_rejected(client: TestClient) -> None:
    client.cookies.set("flowboard_session", "tampered")

    assert client.get("/api/auth/session").status_code == 401


def test_logout_clears_session_and_prevents_future_access(client: TestClient) -> None:
    client.post("/api/auth/login", json={"username": "user", "password": "password"})

    response = client.post("/api/auth/logout")

    assert response.status_code == 204
    assert "flowboard_session=null" in response.headers["set-cookie"]
    assert client.get("/api/auth/session").status_code == 401


def test_secure_cookie_setting_adds_secure_attribute(tmp_path: Path) -> None:
    settings = Settings(
        static_dir=Path("missing-static-directory"),
        session_secret="test-secret",
        secure_cookies=True,
        database_path=tmp_path / "flowboard.db",
    )

    response = TestClient(create_app(settings)).post(
        "/api/auth/login", json={"username": "user", "password": "password"}
    )

    assert "secure" in response.headers["set-cookie"].lower()


def test_temporary_frontend_calls_health_endpoint(tmp_path: Path) -> None:
    static_dir = Path(__file__).parent.parent / "static"
    response = make_client(static_dir, tmp_path / "flowboard.db").get("/")

    assert response.status_code == 200
    assert 'fetch("/api/health")' in response.text
    assert "Flowboard" in response.text


def test_static_frontend_and_assets_are_served() -> None:
    with TemporaryDirectory(dir=Path(__file__).parent) as directory:
        test_root = Path(directory)
        static_dir = test_root / "static"
        static_dir.mkdir()
        static_dir.joinpath("index.html").write_text("<h1>Static Flowboard</h1>", encoding="utf-8")
        static_dir.joinpath("asset.txt").write_text("asset", encoding="utf-8")
        client = make_client(static_dir, test_root / "flowboard.db")

        assert client.get("/").text == "<h1>Static Flowboard</h1>"
        assert client.get("/asset.txt").text == "asset"
        assert client.get("/flowboard.db").status_code == 404
        assert client.get("/missing").status_code == 404
