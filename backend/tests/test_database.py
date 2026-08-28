from pathlib import Path
from sqlite3 import IntegrityError, connect

from pytest import raises

from app.database import APPLICATION_TABLES, Database, verify_password


def test_empty_database_is_created_seeded_and_versioned(tmp_path: Path) -> None:
    database = Database(tmp_path / "nested" / "flowboard.db")

    database.initialize()

    assert database.path.is_file()
    with database.connection() as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 1
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        tables = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        user = connection.execute(
            "SELECT username, password_hash FROM users"
        ).fetchone()
        assert tables == APPLICATION_TABLES
        assert user["username"] == "user"
        assert user["password_hash"] != "password"
        assert verify_password("password", user["password_hash"])
        assert connection.execute("SELECT COUNT(*) FROM boards").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM board_columns").fetchone()[0] == 5
        assert connection.execute("SELECT COUNT(*) FROM cards").fetchone()[0] == 10


def test_repeated_initialization_preserves_existing_data(tmp_path: Path) -> None:
    database = Database(tmp_path / "flowboard.db")
    database.initialize()
    with database.transaction() as connection:
        connection.execute("UPDATE boards SET title = 'Preserved board'")
        connection.execute("DELETE FROM cards WHERE title = 'Quarterly roadmap'")
        connection.execute(
            "UPDATE cards SET position = position - 1 WHERE column_id = (SELECT id FROM board_columns WHERE position = 4) AND position > 0"
        )

    database.initialize()

    with database.connection() as connection:
        assert connection.execute("SELECT title FROM boards").fetchone()[0] == "Preserved board"
        assert connection.execute("SELECT COUNT(*) FROM cards").fetchone()[0] == 9


def test_foreign_keys_and_unique_constraints_are_enforced(tmp_path: Path) -> None:
    database = Database(tmp_path / "flowboard.db")
    database.initialize()
    with database.connection() as connection:
        board_id = connection.execute("SELECT id FROM boards").fetchone()[0]
        column_id = connection.execute(
            "SELECT id FROM board_columns WHERE board_id = ? ORDER BY position", (board_id,)
        ).fetchone()[0]
        user_id = connection.execute("SELECT id FROM users").fetchone()[0]

        with raises(IntegrityError):
            connection.execute(
                "INSERT INTO boards (id, user_id, title) VALUES (?, ?, ?)",
                ("00000000-0000-0000-0000-000000000001", "missing-user", "Invalid"),
            )
        with raises(IntegrityError):
            connection.execute(
                "INSERT INTO boards (id, user_id, title) VALUES (?, ?, ?)",
                ("00000000-0000-0000-0000-000000000004", user_id, "Duplicate"),
            )
        with raises(IntegrityError):
            connection.execute(
                "INSERT INTO board_columns (id, board_id, title, position) VALUES (?, ?, ?, ?)",
                ("00000000-0000-0000-0000-000000000002", board_id, "Duplicate", 0),
            )
        with raises(IntegrityError):
            connection.execute(
                "INSERT INTO cards (id, column_id, title, position) VALUES (?, ?, ?, ?)",
                ("00000000-0000-0000-0000-000000000003", column_id, "Duplicate", 0),
            )
        connection.execute(
            "INSERT INTO chat_messages (id, user_id, role, content, sequence) VALUES (?, ?, ?, ?, ?)",
            ("00000000-0000-0000-0000-000000000005", user_id, "user", "Hello", 0),
        )
        with raises(IntegrityError):
            connection.execute(
                "INSERT INTO chat_messages (id, user_id, role, content, sequence) VALUES (?, ?, ?, ?, ?)",
                ("00000000-0000-0000-0000-000000000006", user_id, "assistant", "Hi", 0),
            )


def test_unsupported_or_unversioned_existing_schema_fails_without_mutation(tmp_path: Path) -> None:
    unsupported_path = tmp_path / "unsupported.db"
    with connect(unsupported_path) as connection:
        connection.execute("PRAGMA user_version = 2")
    with raises(RuntimeError, match="Unsupported database schema version: 2"):
        Database(unsupported_path).initialize()

    unversioned_path = tmp_path / "unversioned.db"
    with connect(unversioned_path) as connection:
        connection.execute("CREATE TABLE users (id TEXT)")
    with raises(RuntimeError, match="application tables but no schema version"):
        Database(unversioned_path).initialize()
    with connect(unversioned_path) as connection:
        assert connection.execute("SELECT name FROM sqlite_master WHERE name = 'users'").fetchone()
