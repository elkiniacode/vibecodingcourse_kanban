from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from pytest import fixture, mark

from app.config import Settings
from app.database import Database, hash_password
from app.main import create_app


@fixture
def database_path(tmp_path: Path) -> Path:
    return tmp_path / "flowboard.db"


@fixture
def client(database_path: Path) -> TestClient:
    settings = Settings(
        static_dir=Path("missing-static-directory"),
        session_secret="test-secret",
        database_path=database_path,
    )
    api_client = TestClient(create_app(settings))
    assert api_client.post(
        "/api/auth/login", json={"username": "user", "password": "password"}
    ).status_code == 200
    return api_client


def board(client: TestClient) -> dict:
    response = client.get("/api/board")
    assert response.status_code == 200
    return response.json()


def assert_contiguous(current_board: dict) -> None:
    assert [column["position"] for column in current_board["columns"]] == list(range(5))
    for column in current_board["columns"]:
        assert [card["position"] for card in column["cards"]] == list(
            range(len(column["cards"]))
        )


def test_get_board_returns_ordered_nested_seed_data(client: TestClient) -> None:
    current = board(client)

    assert current["title"] == "Product roadmap"
    assert [column["title"] for column in current["columns"]] == [
        "Backlog",
        "Planned",
        "In progress",
        "In review",
        "Complete",
    ]
    assert sum(len(column["cards"]) for column in current["columns"]) == 10
    assert current["columns"][0]["cards"][0]["title"] == "Customer interview synthesis"
    assert current["columns"][0]["cards"][0]["updatedAt"].endswith("Z")
    assert_contiguous(current)


def test_rename_create_edit_and_delete_return_canonical_board(client: TestClient) -> None:
    current = board(client)
    column_id = current["columns"][0]["id"]

    renamed = client.patch(f"/api/columns/{column_id}", json={"title": " Ideas "})
    assert renamed.status_code == 200
    assert renamed.json()["columns"][0]["title"] == "Ideas"

    created = client.post(
        f"/api/columns/{column_id}/cards",
        json={"title": " New card ", "details": " Useful details "},
    )
    assert created.status_code == 201
    new_card = created.json()["columns"][0]["cards"][-1]
    assert (new_card["title"], new_card["details"], new_card["position"]) == (
        "New card",
        "Useful details",
        3,
    )

    edited = client.patch(
        f"/api/cards/{new_card['id']}", json={"title": "Edited", "details": "Changed"}
    )
    edited_card = edited.json()["columns"][0]["cards"][-1]
    assert (edited_card["title"], edited_card["details"]) == ("Edited", "Changed")

    deleted = client.delete(f"/api/cards/{new_card['id']}")
    assert deleted.status_code == 200
    assert all(
        card["id"] != new_card["id"]
        for column in deleted.json()["columns"]
        for card in column["cards"]
    )
    assert_contiguous(deleted.json())


def test_same_column_reorder_and_cross_column_move_are_contiguous(client: TestClient) -> None:
    current = board(client)
    source = current["columns"][0]
    target = current["columns"][1]
    moved_id = source["cards"][0]["id"]

    reordered = client.post(
        f"/api/cards/{moved_id}/move", json={"columnId": source["id"], "position": 2}
    )
    assert [card["id"] for card in reordered.json()["columns"][0]["cards"]] == [
        source["cards"][1]["id"],
        source["cards"][2]["id"],
        moved_id,
    ]

    moved = client.post(
        f"/api/cards/{moved_id}/move", json={"columnId": target["id"], "position": 1}
    )
    assert [card["id"] for card in moved.json()["columns"][1]["cards"]] == [
        target["cards"][0]["id"],
        moved_id,
        target["cards"][1]["id"],
    ]
    assert_contiguous(moved.json())


def test_delete_compacts_a_middle_position(client: TestClient) -> None:
    current = board(client)
    column = current["columns"][0]
    deleted_id = column["cards"][1]["id"]

    response = client.delete(f"/api/cards/{deleted_id}")

    assert response.status_code == 200
    remaining = response.json()["columns"][0]["cards"]
    assert [card["id"] for card in remaining] == [
        column["cards"][0]["id"],
        column["cards"][2]["id"],
    ]
    assert [card["position"] for card in remaining] == [0, 1]


@mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "/api/board", None),
        ("patch", "/api/columns/missing", {"title": "Name"}),
        ("post", "/api/columns/missing/cards", {"title": "Card"}),
        ("patch", "/api/cards/missing", {"title": "Card"}),
        ("delete", "/api/cards/missing", None),
        ("post", "/api/cards/missing/move", {"columnId": "missing", "position": 0}),
    ],
)
def test_all_board_routes_require_authentication(
    database_path: Path, method: str, path: str, body: dict | None
) -> None:
    unauthenticated = TestClient(
        create_app(Settings(database_path=database_path, session_secret="test-secret"))
    )

    response = unauthenticated.request(method, path, json=body)

    assert response.status_code == 401
    assert response.json() == {"detail": "Authentication is required."}


@mark.parametrize(
    ("method", "path_template", "body"),
    [
        ("patch", "/api/columns/{id}", {"title": "Name"}),
        ("post", "/api/columns/{id}/cards", {"title": "Card"}),
        ("patch", "/api/cards/{id}", {"title": "Card"}),
        ("delete", "/api/cards/{id}", None),
        ("post", "/api/cards/{id}/move", {"columnId": "missing", "position": 0}),
    ],
)
def test_unknown_records_return_not_found(
    client: TestClient, method: str, path_template: str, body: dict | None
) -> None:
    response = client.request(method, path_template.format(id=str(uuid4())), json=body)
    assert response.status_code == 404
    assert response.json()["detail"] in {"Column not found.", "Card not found."}


def test_unknown_move_target_returns_not_found(client: TestClient) -> None:
    card_id = board(client)["columns"][0]["cards"][0]["id"]

    response = client.post(
        f"/api/cards/{card_id}/move", json={"columnId": str(uuid4()), "position": 0}
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Column not found."}


@mark.parametrize(
    ("path", "body"),
    [
        ("/api/columns/{column_id}", {"title": " "}),
        ("/api/columns/{column_id}/cards", {"title": ""}),
        ("/api/columns/{column_id}/cards", {"title": "x" * 81}),
        ("/api/columns/{column_id}/cards", {"title": "Card", "details": "x" * 281}),
        ("/api/cards/{card_id}", {}),
        ("/api/cards/{card_id}", {"title": None, "details": "Valid"}),
        ("/api/cards/{card_id}/move", {"columnId": "target", "position": -1}),
    ],
)
def test_invalid_fields_return_422(client: TestClient, path: str, body: dict) -> None:
    current = board(client)
    column = current["columns"][0]
    path = path.format(column_id=column["id"], card_id=column["cards"][0]["id"])
    if body.get("columnId") == "target":
        body["columnId"] = current["columns"][1]["id"]

    response = client.request("post" if path.endswith("/move") or "/columns/" in path and path.endswith("/cards") else "patch", path, json=body)

    assert response.status_code == 422
    assert "detail" in response.json()


def test_stale_target_position_returns_409_without_mutation(client: TestClient) -> None:
    original = board(client)
    card_id = original["columns"][0]["cards"][0]["id"]
    target_id = original["columns"][1]["id"]

    response = client.post(
        f"/api/cards/{card_id}/move", json={"columnId": target_id, "position": 99}
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "The target position is no longer available."}
    assert board(client) == original


def test_foreign_user_records_are_hidden(client: TestClient) -> None:
    database: Database = client.app.state.database
    user_id, board_id, column_id, card_id = (str(uuid4()) for _ in range(4))
    with database.transaction() as connection:
        connection.execute(
            "INSERT INTO users (id, username, password_hash) VALUES (?, ?, ?)",
            (user_id, "other", hash_password("other-password")),
        )
        connection.execute(
            "INSERT INTO boards (id, user_id, title) VALUES (?, ?, 'Other board')",
            (board_id, user_id),
        )
        for position in range(5):
            next_column_id = column_id if position == 0 else str(uuid4())
            connection.execute(
                "INSERT INTO board_columns (id, board_id, title, position) VALUES (?, ?, ?, ?)",
                (next_column_id, board_id, f"Other {position}", position),
            )
        connection.execute(
            "INSERT INTO cards (id, column_id, title, position) VALUES (?, ?, 'Private', 0)",
            (card_id, column_id),
        )

    assert client.patch(f"/api/columns/{column_id}", json={"title": "Stolen"}).status_code == 404
    assert client.post(f"/api/columns/{column_id}/cards", json={"title": "Stolen"}).status_code == 404
    assert client.patch(f"/api/cards/{card_id}", json={"title": "Stolen"}).status_code == 404
    assert client.delete(f"/api/cards/{card_id}").status_code == 404
    own_card = board(client)["columns"][0]["cards"][0]["id"]
    assert client.post(
        f"/api/cards/{own_card}/move", json={"columnId": column_id, "position": 0}
    ).status_code == 404


def test_database_failure_rolls_back_staged_cross_column_move(client: TestClient) -> None:
    original = board(client)
    card_id = original["columns"][0]["cards"][0]["id"]
    target_id = original["columns"][1]["id"]
    database: Database = client.app.state.database
    with database.connection() as connection:
        connection.execute(
            f"""
            CREATE TRIGGER reject_test_move
            BEFORE UPDATE OF column_id ON cards
            WHEN NEW.column_id = '{target_id}'
            BEGIN
                SELECT RAISE(ABORT, 'forced test failure');
            END
            """
        )
        connection.commit()

    response = client.post(
        f"/api/cards/{card_id}/move", json={"columnId": target_id, "position": 1}
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "The board changed; reload and try again."}
    assert board(client) == original


def test_changes_survive_application_restart(database_path: Path) -> None:
    settings = Settings(database_path=database_path, session_secret="test-secret")
    first_client = TestClient(create_app(settings))
    first_client.post("/api/auth/login", json={"username": "user", "password": "password"})
    column_id = board(first_client)["columns"][0]["id"]
    assert first_client.patch(
        f"/api/columns/{column_id}", json={"title": "Persisted"}
    ).status_code == 200

    second_client = TestClient(create_app(settings))
    second_client.post("/api/auth/login", json={"username": "user", "password": "password"})

    assert board(second_client)["columns"][0]["title"] == "Persisted"
