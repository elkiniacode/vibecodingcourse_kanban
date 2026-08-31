import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi.testclient import TestClient
from pytest import fixture, mark

from app.ai import AIResponse, AIUnavailableError
from app.ai_contract import AI_CHAT_OUTPUT_SCHEMA, MAX_AI_OPERATIONS
from app.chat import build_chat_prompt
from app.config import Settings
from app.database import Database, hash_password
from app.main import create_app


@dataclass
class FakeAIRouter:
    results: list[AIResponse | Exception]
    calls: list[tuple[str, dict[str, Any] | None]] = field(default_factory=list)

    def complete(
        self, prompt: str, *, response_schema: dict[str, Any] | None = None
    ) -> AIResponse:
        self.calls.append((prompt, response_schema))
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


def ai_response(payload: dict) -> AIResponse:
    return AIResponse(
        content=json.dumps(payload),
        provider="openai",
        model="gpt-4o-mini",
        response_id="response-id",
        status="completed",
        usage={},
    )


def make_payload(message: str = "Done.", operations: list[dict] | None = None) -> dict:
    return {"message": message, "operations": operations or []}


@fixture
def client(tmp_path: Path) -> TestClient:
    app = create_app(
        Settings(
            database_path=tmp_path / "flowboard.db",
            static_dir=Path("missing-static-directory"),
            session_secret="test-secret",
        )
    )
    app.state.ai_router = FakeAIRouter([ai_response(make_payload())])
    api_client = TestClient(app)
    assert api_client.post(
        "/api/auth/login", json={"username": "user", "password": "password"}
    ).status_code == 200
    return api_client


def board(client: TestClient) -> dict:
    return client.get("/api/board").json()


def messages(client: TestClient) -> list[dict]:
    database: Database = client.app.state.database
    user = database.find_user("user")
    assert user is not None
    return database.get_recent_chat_messages(user.id, 100)


def set_output(client: TestClient, payload: dict | str | Exception) -> FakeAIRouter:
    result = (
        payload
        if isinstance(payload, Exception)
        else AIResponse(
            content=payload if isinstance(payload, str) else json.dumps(payload),
            provider="openai",
            model="gpt-4o-mini",
            response_id="response-id",
            status="completed",
            usage={},
        )
    )
    fake = FakeAIRouter([result])
    client.app.state.ai_router = fake
    return fake


def test_chat_requires_authentication(tmp_path: Path) -> None:
    client = TestClient(
        create_app(Settings(database_path=tmp_path / "flowboard.db", session_secret="test"))
    )

    response = client.post("/api/chat", json={"message": "Hello"})

    assert response.status_code == 401
    assert response.json() == {"detail": "Authentication is required."}


def test_chat_history_requires_authentication(tmp_path: Path) -> None:
    client = TestClient(
        create_app(Settings(database_path=tmp_path / "flowboard.db", session_secret="test"))
    )

    response = client.get("/api/chat/history")

    assert response.status_code == 401
    assert response.json() == {"detail": "Authentication is required."}


def test_prompt_requires_a_clear_answer_for_unsupported_delete_requests() -> None:
    prompt = build_chat_prompt(
        {"id": "board", "columns": []},
        [],
        "Delete the notification preferences card",
    )

    assert "return no operations and clearly explain the limitation" in prompt
    assert "use the card's Delete button" in prompt
    assert "Do not say that no changes are needed" in prompt


@mark.parametrize("message", ["", " ", "x" * 2001])
def test_chat_message_is_bounded(client: TestClient, message: str) -> None:
    assert client.post("/api/chat", json={"message": message}).status_code == 422


def test_text_only_chat_persists_messages_and_leaves_board_unchanged(
    client: TestClient,
) -> None:
    original = board(client)
    fake = set_output(client, make_payload("Here is the answer."))

    response = client.post("/api/chat", json={"message": "What is in progress?"})

    assert response.status_code == 200
    assert response.json() == {
        "message": "Here is the answer.",
        "appliedOperations": [],
        "board": original,
        "provider": "openai",
        "model": "gpt-4o-mini",
    }
    assert [(item["role"], item["content"], item["sequence"]) for item in messages(client)] == [
        ("user", "What is in progress?", 0),
        ("assistant", "Here is the answer.", 1),
    ]
    prompt, schema = fake.calls[0]
    context = json.loads(prompt.split("APPLICATION_CONTEXT_JSON\n", 1)[1])
    database: Database = client.app.state.database
    user = database.find_user("user")
    assert user is not None
    assert context["board"] == database.get_board(user.id)
    assert context["recent_history"] == []
    assert context["user_message"] == "What is in progress?"
    assert schema == AI_CHAT_OUTPUT_SCHEMA

    assert client.get("/api/chat/history").json() == {
        "messages": [
            {"role": "user", "content": "What is in progress?", "sequence": 0},
            {"role": "assistant", "content": "Here is the answer.", "sequence": 1},
        ]
    }


def test_chat_history_survives_database_reinitialization(client: TestClient) -> None:
    set_output(client, make_payload("Persisted response."))
    assert client.post("/api/chat", json={"message": "Persist this"}).status_code == 200
    original_database: Database = client.app.state.database

    restarted_database = Database(original_database.path)
    restarted_database.initialize()
    user = restarted_database.find_user("user")

    assert user is not None
    assert [
        (message["role"], message["content"])
        for message in restarted_database.get_recent_chat_messages(user.id, 20)
    ] == [
        ("user", "Persist this"),
        ("assistant", "Persisted response."),
    ]


def test_prompt_uses_only_the_20_most_recent_messages(client: TestClient) -> None:
    database: Database = client.app.state.database
    user = database.find_user("user")
    assert user is not None
    for index in range(11):
        database.apply_ai_response(
            user.id,
            [],
            user_message=f"user-{index}",
            assistant_message=f"assistant-{index}",
        )
    fake = set_output(client, make_payload("Bounded."))

    assert client.post("/api/chat", json={"message": "latest"}).status_code == 200

    prompt = fake.calls[0][0]
    context = json.loads(prompt.split("APPLICATION_CONTEXT_JSON\n", 1)[1])
    assert len(context["recent_history"]) == 20
    assert context["recent_history"][0]["content"] == "user-1"
    assert context["recent_history"][-1]["content"] == "assistant-10"

    history = client.get("/api/chat/history").json()["messages"]
    assert len(history) == 20
    assert history[0]["content"] == "user-2"
    assert history[-1]["content"] == "Bounded."


def test_create_card_at_exact_position_returns_canonical_board(client: TestClient) -> None:
    original = board(client)
    column = original["columns"][0]
    set_output(
        client,
        make_payload(
            operations=[
                {
                    "type": "create_card",
                    "card_id": None,
                    "column_id": column["id"],
                    "title": "AI card",
                    "details": "Created by chat",
                    "position": 1,
                }
            ]
        ),
    )

    response = client.post("/api/chat", json={"message": "Add a card second."})

    assert response.status_code == 200
    body = response.json()
    cards = body["board"]["columns"][0]["cards"]
    assert [card["position"] for card in cards] == list(range(len(cards)))
    assert (cards[1]["title"], cards[1]["details"]) == ("AI card", "Created by chat")
    assert body["appliedOperations"] == ['Created "AI card" in "Backlog".']


def test_multiple_edits_and_same_then_cross_column_moves_apply_in_order(
    client: TestClient,
) -> None:
    original = board(client)
    source = original["columns"][0]
    target = original["columns"][1]
    card = source["cards"][0]
    set_output(
        client,
        make_payload(
            operations=[
                {
                    "type": "edit_card",
                    "card_id": card["id"],
                    "column_id": None,
                    "title": "AI updated",
                    "details": None,
                    "position": None,
                },
                {
                    "type": "move_card",
                    "card_id": card["id"],
                    "column_id": source["id"],
                    "title": None,
                    "details": None,
                    "position": 2,
                },
                {
                    "type": "move_card",
                    "card_id": card["id"],
                    "column_id": target["id"],
                    "title": None,
                    "details": None,
                    "position": 1,
                },
            ]
        ),
    )

    response = client.post("/api/chat", json={"message": "Update and move the card."})

    assert response.status_code == 200
    updated = response.json()["board"]
    assert [item["id"] for item in updated["columns"][1]["cards"]][1] == card["id"]
    assert updated["columns"][1]["cards"][1]["title"] == "AI updated"
    for column in updated["columns"]:
        assert [item["position"] for item in column["cards"]] == list(
            range(len(column["cards"]))
        )


@mark.parametrize(
    "payload",
    [
        "not-json",
        {
            "message": "Bad",
            "operations": [
                {
                    "type": "delete_card",
                    "card_id": "x",
                    "column_id": None,
                    "title": None,
                    "details": None,
                    "position": None,
                }
            ],
        },
        {
            "message": "Bad",
            "operations": [
                {
                    "type": "create_card",
                    "card_id": None,
                    "column_id": "x",
                    "title": "x" * 81,
                    "details": "",
                    "position": 0,
                }
            ],
        },
        {
            "message": "Bad",
            "operations": [
                {
                    "type": "move_card",
                    "card_id": "x",
                    "column_id": "y",
                    "title": None,
                    "details": None,
                    "position": 0,
                }
            ]
            * (MAX_AI_OPERATIONS + 1),
        },
    ],
)
def test_malformed_schema_invalid_fields_and_disallowed_operations_change_nothing(
    client: TestClient, payload: dict | str
) -> None:
    original = board(client)
    set_output(client, payload)

    response = client.post("/api/chat", json={"message": "Unsafe request"})

    assert response.status_code == 502
    assert response.json() == {"detail": "The AI returned an invalid board response."}
    assert board(client) == original
    assert messages(client) == []


def test_hallucinated_id_rolls_back_earlier_operation_and_chat(client: TestClient) -> None:
    original = board(client)
    column_id = original["columns"][0]["id"]
    set_output(
        client,
        make_payload(
            operations=[
                {
                    "type": "create_card",
                    "card_id": None,
                    "column_id": column_id,
                    "title": "Must roll back",
                    "details": "",
                    "position": 0,
                },
                {
                    "type": "move_card",
                    "card_id": str(uuid4()),
                    "column_id": column_id,
                    "title": None,
                    "details": None,
                    "position": 0,
                },
            ]
        ),
    )

    response = client.post("/api/chat", json={"message": "Make two changes."})

    assert response.status_code == 502
    assert board(client) == original
    assert messages(client) == []


def test_foreign_user_ids_are_rejected_without_revealing_or_mutating_them(
    client: TestClient,
) -> None:
    database: Database = client.app.state.database
    other_user_id, other_board_id, other_card_id = (str(uuid4()) for _ in range(3))
    other_columns = [str(uuid4()) for _ in range(5)]
    with database.transaction() as connection:
        connection.execute(
            "INSERT INTO users (id, username, password_hash) VALUES (?, 'other', ?)",
            (other_user_id, hash_password("other")),
        )
        connection.execute(
            "INSERT INTO boards (id, user_id, title) VALUES (?, ?, 'Other')",
            (other_board_id, other_user_id),
        )
        for position, column_id in enumerate(other_columns):
            connection.execute(
                "INSERT INTO board_columns (id, board_id, title, position) VALUES (?, ?, ?, ?)",
                (column_id, other_board_id, f"Other {position}", position),
            )
        connection.execute(
            "INSERT INTO cards (id, column_id, title, position) VALUES (?, ?, 'Private', 0)",
            (other_card_id, other_columns[0]),
        )
    original = board(client)
    set_output(
        client,
        make_payload(
            operations=[
                {
                    "type": "edit_card",
                    "card_id": other_card_id,
                    "column_id": None,
                    "title": "Stolen",
                    "details": None,
                    "position": None,
                }
            ]
        ),
    )

    response = client.post("/api/chat", json={"message": "Edit private data."})

    assert response.status_code == 502
    assert board(client) == original
    with database.connection() as connection:
        assert connection.execute(
            "SELECT title FROM cards WHERE id = ?", (other_card_id,)
        ).fetchone()["title"] == "Private"
    assert messages(client) == []


def test_invalid_target_position_rolls_back_complete_operation_set(client: TestClient) -> None:
    original = board(client)
    card = original["columns"][0]["cards"][0]
    set_output(
        client,
        make_payload(
            operations=[
                {
                    "type": "edit_card",
                    "card_id": card["id"],
                    "column_id": None,
                    "title": "Must roll back",
                    "details": None,
                    "position": None,
                },
                {
                    "type": "move_card",
                    "card_id": card["id"],
                    "column_id": original["columns"][1]["id"],
                    "title": None,
                    "details": None,
                    "position": 999,
                },
            ]
        ),
    )

    assert client.post("/api/chat", json={"message": "Invalid move."}).status_code == 502
    assert board(client) == original
    assert messages(client) == []


def test_failed_assistant_message_write_rolls_back_board_and_both_messages(
    client: TestClient,
) -> None:
    original = board(client)
    column_id = original["columns"][0]["id"]
    database: Database = client.app.state.database
    with database.connection() as connection:
        connection.execute(
            """
            CREATE TRIGGER reject_test_assistant_message
            BEFORE INSERT ON chat_messages
            WHEN NEW.role = 'assistant'
            BEGIN
                SELECT RAISE(ABORT, 'forced test failure');
            END
            """
        )
        connection.commit()
    set_output(
        client,
        make_payload(
            operations=[
                {
                    "type": "create_card",
                    "card_id": None,
                    "column_id": column_id,
                    "title": "Must roll back",
                    "details": "",
                    "position": 0,
                }
            ]
        ),
    )

    response = client.post("/api/chat", json={"message": "Create a card."})

    assert response.status_code == 409
    assert board(client) == original
    assert messages(client) == []


def test_provider_error_preserves_board_and_chat(client: TestClient, caplog) -> None:
    original = board(client)
    set_output(
        client,
        AIUnavailableError("provider detail", provider="openai", status_code=503),
    )

    response = client.post("/api/chat", json={"message": "Try a change."})

    assert response.status_code == 503
    assert response.json() == {"detail": "The AI service is unavailable. Try again."}
    assert board(client) == original
    assert messages(client) == []
    assert "code=unavailable provider=openai status_code=503" in caplog.text
    assert "provider detail" not in caplog.text
