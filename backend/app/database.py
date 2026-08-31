from __future__ import annotations

from base64 import b64decode, b64encode
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import scrypt
from hmac import compare_digest
from pathlib import Path
from secrets import token_bytes
from sqlite3 import Connection, IntegrityError, Row, connect
from typing import Any, Iterator, Sequence
from uuid import uuid4


SCHEMA_VERSION = 1
APPLICATION_TABLES = {"users", "boards", "board_columns", "cards", "chat_messages"}
EXPECTED_COLUMNS = {
    "users": {"id", "username", "password_hash", "created_at", "updated_at"},
    "boards": {"id", "user_id", "title", "created_at", "updated_at"},
    "board_columns": {"id", "board_id", "title", "position", "created_at", "updated_at"},
    "cards": {"id", "column_id", "title", "details", "position", "created_at", "updated_at"},
    "chat_messages": {"id", "user_id", "role", "content", "sequence", "created_at"},
}

SCHEMA_SQL = """
BEGIN IMMEDIATE;
CREATE TABLE users (
    id TEXT PRIMARY KEY CHECK (length(id) = 36),
    username TEXT NOT NULL CHECK (length(trim(username)) BETWEEN 1 AND 64),
    password_hash TEXT NOT NULL CHECK (length(password_hash) > 0),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CONSTRAINT uq_users_username UNIQUE (username)
);
CREATE TABLE boards (
    id TEXT PRIMARY KEY CHECK (length(id) = 36),
    user_id TEXT NOT NULL,
    title TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 120),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CONSTRAINT uq_boards_user_id UNIQUE (user_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON UPDATE RESTRICT ON DELETE CASCADE
);
CREATE TABLE board_columns (
    id TEXT PRIMARY KEY CHECK (length(id) = 36),
    board_id TEXT NOT NULL,
    title TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 28),
    position INTEGER NOT NULL CHECK (position BETWEEN 0 AND 4),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CONSTRAINT uq_board_columns_board_position UNIQUE (board_id, position),
    FOREIGN KEY (board_id) REFERENCES boards(id) ON UPDATE RESTRICT ON DELETE CASCADE
);
CREATE TABLE cards (
    id TEXT PRIMARY KEY CHECK (length(id) = 36),
    column_id TEXT NOT NULL,
    title TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 80),
    details TEXT NOT NULL DEFAULT '' CHECK (length(details) <= 280),
    position INTEGER NOT NULL CHECK (position >= 0),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CONSTRAINT uq_cards_column_position UNIQUE (column_id, position),
    FOREIGN KEY (column_id) REFERENCES board_columns(id) ON UPDATE RESTRICT ON DELETE CASCADE
);
CREATE TABLE chat_messages (
    id TEXT PRIMARY KEY CHECK (length(id) = 36),
    user_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL CHECK (length(trim(content)) BETWEEN 1 AND 8000),
    sequence INTEGER NOT NULL CHECK (sequence >= 0),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CONSTRAINT uq_chat_messages_user_sequence UNIQUE (user_id, sequence),
    FOREIGN KEY (user_id) REFERENCES users(id) ON UPDATE RESTRICT ON DELETE CASCADE
);
"""

SEED_COLUMNS = [
    (
        "Backlog",
        [
            ("Customer interview synthesis", "Pull recurring themes from the last six discovery calls."),
            ("Mobile navigation audit", "Review tap targets and information hierarchy on small screens."),
            ("Pricing page refresh", "Outline a clearer comparison of plans and included features."),
        ],
    ),
    (
        "Planned",
        [
            ("Onboarding checklist", "Design the first-run checklist for new workspaces."),
            ("Notification preferences", "Define the minimal controls for email and in-app updates."),
        ],
    ),
    (
        "In progress",
        [
            ("Analytics dashboard", "Build the first pass of activation and retention metrics."),
            ("Empty states", "Create friendly guidance for all core product surfaces."),
        ],
    ),
    (
        "In review",
        [("Workspace invitations", "QA invite links, validation, and confirmation messages.")],
    ),
    (
        "Complete",
        [
            ("Design token cleanup", "Consolidated type, spacing, and color primitives."),
            ("Quarterly roadmap", "Aligned the release sequence with product and support."),
        ],
    ),
]


@dataclass(frozen=True)
class User:
    id: str
    username: str


class RecordNotFound(Exception):
    def __init__(self, resource: str) -> None:
        self.resource = resource


class PositionConflict(Exception):
    pass


class DatabaseConflict(Exception):
    pass


class AIInvalidOperation(Exception):
    pass


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def hash_password(password: str) -> str:
    salt = token_bytes(16)
    digest = scrypt(password.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${b64encode(salt).decode()}${b64encode(digest).decode()}"


def verify_password(password: str, encoded_hash: str) -> bool:
    try:
        algorithm, n, r, p, salt, expected = encoded_hash.split("$")
        if algorithm != "scrypt":
            return False
        actual = scrypt(
            password.encode(),
            salt=b64decode(salt),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(b64decode(expected)),
        )
        return compare_digest(actual, b64decode(expected))
    except (ValueError, TypeError):
        return False


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            tables = self._application_tables(connection)
            if version == 0:
                if tables:
                    raise RuntimeError("Database has application tables but no schema version.")
                try:
                    connection.executescript(SCHEMA_SQL)
                    self._seed(connection)
                    connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
                    self._validate(connection)
                    connection.commit()
                except Exception:
                    connection.rollback()
                    raise
                return
            if version != SCHEMA_VERSION:
                raise RuntimeError(f"Unsupported database schema version: {version}.")
            self._validate(connection)

    @contextmanager
    def connection(self) -> Iterator[Connection]:
        connection = connect(self.path)
        connection.row_factory = Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
        finally:
            connection.close()

    @contextmanager
    def transaction(self) -> Iterator[Connection]:
        with self.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                yield connection
                connection.commit()
            except IntegrityError as error:
                connection.rollback()
                raise DatabaseConflict from error
            except Exception:
                connection.rollback()
                raise

    def find_user(self, username: str) -> User | None:
        with self.connection() as connection:
            row = connection.execute(
                "SELECT id, username FROM users WHERE username = ?", (username,)
            ).fetchone()
        return User(id=row["id"], username=row["username"]) if row else None

    def authenticate(self, username: str, password: str) -> User | None:
        with self.connection() as connection:
            row = connection.execute(
                "SELECT id, username, password_hash FROM users WHERE username = ?", (username,)
            ).fetchone()
        if row is None or not verify_password(password, row["password_hash"]):
            return None
        return User(id=row["id"], username=row["username"])

    def get_board(self, user_id: str) -> dict:
        with self.connection() as connection:
            board = connection.execute(
                "SELECT id, title FROM boards WHERE user_id = ?", (user_id,)
            ).fetchone()
            if board is None:
                raise RecordNotFound("Board")
            columns = connection.execute(
                """
                SELECT id, title, position
                FROM board_columns
                WHERE board_id = ?
                ORDER BY position
                """,
                (board["id"],),
            ).fetchall()
            cards = connection.execute(
                """
                SELECT cards.id, cards.column_id, cards.title, cards.details,
                       cards.position, cards.updated_at
                FROM cards
                JOIN board_columns ON board_columns.id = cards.column_id
                WHERE board_columns.board_id = ?
                ORDER BY board_columns.position, cards.position
                """,
                (board["id"],),
            ).fetchall()

        cards_by_column = {column["id"]: [] for column in columns}
        for card in cards:
            cards_by_column[card["column_id"]].append(
                {
                    "id": card["id"],
                    "title": card["title"],
                    "details": card["details"],
                    "position": card["position"],
                    "updated_at": card["updated_at"],
                }
            )
        return {
            "id": board["id"],
            "title": board["title"],
            "columns": [
                {
                    "id": column["id"],
                    "title": column["title"],
                    "position": column["position"],
                    "cards": cards_by_column[column["id"]],
                }
                for column in columns
            ],
        }

    def get_recent_chat_messages(self, user_id: str, limit: int) -> list[dict[str, Any]]:
        with self.connection() as connection:
            rows = connection.execute(
                """
                SELECT role, content, sequence
                FROM chat_messages
                WHERE user_id = ?
                ORDER BY sequence DESC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
        return [dict(row) for row in reversed(rows)]

    def apply_ai_response(
        self,
        user_id: str,
        operations: Sequence[Any],
        *,
        user_message: str,
        assistant_message: str,
    ) -> list[str]:
        summaries: list[str] = []
        with self.transaction() as connection:
            for index, operation in enumerate(operations):
                try:
                    if operation.type == "create_card":
                        card_id = self._create_card(
                            connection,
                            user_id,
                            operation.column_id,
                            operation.title,
                            operation.details,
                            operation.position,
                        )
                        column_title = self._column_title(connection, operation.column_id)
                        summaries.append(f'Created "{operation.title}" in "{column_title}".')
                    elif operation.type == "edit_card":
                        self._edit_card(
                            connection,
                            user_id,
                            operation.card_id,
                            title=operation.title,
                            details=operation.details,
                        )
                        title = connection.execute(
                            "SELECT title FROM cards WHERE id = ?", (operation.card_id,)
                        ).fetchone()["title"]
                        summaries.append(f'Updated "{title}".')
                    elif operation.type == "move_card":
                        self._move_card(
                            connection,
                            user_id,
                            operation.card_id,
                            operation.column_id,
                            operation.position,
                        )
                        row = connection.execute(
                            """
                            SELECT cards.title, board_columns.title AS column_title
                            FROM cards
                            JOIN board_columns ON board_columns.id = cards.column_id
                            WHERE cards.id = ?
                            """,
                            (operation.card_id,),
                        ).fetchone()
                        summaries.append(
                            f'Moved "{row["title"]}" to "{row["column_title"]}" '
                            f'at position {operation.position + 1}.'
                        )
                    else:
                        raise AIInvalidOperation("Unsupported AI operation.")
                except (RecordNotFound, PositionConflict) as error:
                    raise AIInvalidOperation(
                        f"AI operation {index + 1} does not match the current board."
                    ) from error

            sequence = connection.execute(
                """
                SELECT COALESCE(MAX(sequence), -1) + 1
                FROM chat_messages
                WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()[0]
            connection.executemany(
                """
                INSERT INTO chat_messages (id, user_id, role, content, sequence)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (str(uuid4()), user_id, "user", user_message, sequence),
                    (str(uuid4()), user_id, "assistant", assistant_message, sequence + 1),
                ],
            )
        return summaries

    def rename_column(self, user_id: str, column_id: str, title: str) -> None:
        with self.transaction() as connection:
            self._owned_column(connection, user_id, column_id)
            connection.execute(
                "UPDATE board_columns SET title = ?, updated_at = ? WHERE id = ?",
                (title, utc_now(), column_id),
            )

    def create_card(self, user_id: str, column_id: str, title: str, details: str) -> str:
        with self.transaction() as connection:
            position = connection.execute(
                "SELECT COUNT(*) FROM cards WHERE column_id = ?", (column_id,)
            ).fetchone()[0]
            return self._create_card(
                connection, user_id, column_id, title, details, position
            )

    def edit_card(
        self, user_id: str, card_id: str, *, title: str | None, details: str | None
    ) -> None:
        with self.transaction() as connection:
            self._edit_card(
                connection, user_id, card_id, title=title, details=details
            )

    def delete_card(self, user_id: str, card_id: str) -> None:
        with self.transaction() as connection:
            card = self._owned_card(connection, user_id, card_id)
            column_id = card["column_id"]
            connection.execute("DELETE FROM cards WHERE id = ?", (card_id,))
            remaining = self._card_ids(connection, column_id)
            self._write_order(connection, {column_id: remaining})

    def move_card(self, user_id: str, card_id: str, target_column_id: str, position: int) -> None:
        with self.transaction() as connection:
            self._move_card(connection, user_id, card_id, target_column_id, position)

    def _create_card(
        self,
        connection: Connection,
        user_id: str,
        column_id: str,
        title: str,
        details: str,
        position: int,
    ) -> str:
        self._owned_column(connection, user_id, column_id)
        card_ids = self._card_ids(connection, column_id)
        if position > len(card_ids):
            raise PositionConflict
        card_id = str(uuid4())
        connection.execute(
            "INSERT INTO cards (id, column_id, title, details, position) VALUES (?, ?, ?, ?, ?)",
            (card_id, column_id, title, details, len(card_ids)),
        )
        card_ids.insert(position, card_id)
        self._write_order(connection, {column_id: card_ids})
        return card_id

    def _edit_card(
        self,
        connection: Connection,
        user_id: str,
        card_id: str,
        *,
        title: str | None,
        details: str | None,
    ) -> None:
        self._owned_card(connection, user_id, card_id)
        assignments: list[str] = []
        values: list[str] = []
        if title is not None:
            assignments.append("title = ?")
            values.append(title)
        if details is not None:
            assignments.append("details = ?")
            values.append(details)
        assignments.append("updated_at = ?")
        values.extend([utc_now(), card_id])
        connection.execute(
            f"UPDATE cards SET {', '.join(assignments)} WHERE id = ?", values
        )

    def _move_card(
        self,
        connection: Connection,
        user_id: str,
        card_id: str,
        target_column_id: str,
        position: int,
    ) -> None:
        card = self._owned_card(connection, user_id, card_id)
        source_column_id = card["column_id"]
        source_board_id = card["board_id"]
        target = self._owned_column(connection, user_id, target_column_id)
        if target["board_id"] != source_board_id:
            raise RecordNotFound("Column")

        source_ids = self._card_ids(connection, source_column_id)
        source_ids.remove(card_id)
        if source_column_id == target_column_id:
            if position > len(source_ids):
                raise PositionConflict
            source_ids.insert(position, card_id)
            final_orders = {source_column_id: source_ids}
        else:
            target_ids = self._card_ids(connection, target_column_id)
            if position > len(target_ids):
                raise PositionConflict
            target_ids.insert(position, card_id)
            final_orders = {source_column_id: source_ids, target_column_id: target_ids}

        self._write_order(connection, final_orders)
        connection.execute(
            "UPDATE cards SET updated_at = ? WHERE id = ?", (utc_now(), card_id)
        )

    @staticmethod
    def _column_title(connection: Connection, column_id: str) -> str:
        return connection.execute(
            "SELECT title FROM board_columns WHERE id = ?", (column_id,)
        ).fetchone()["title"]

    def _seed(self, connection: Connection) -> None:
        user_id = str(uuid4())
        connection.execute(
            "INSERT INTO users (id, username, password_hash) VALUES (?, ?, ?)",
            (user_id, "user", hash_password("password")),
        )
        board_id = str(uuid4())
        connection.execute(
            "INSERT INTO boards (id, user_id, title) VALUES (?, ?, ?)",
            (board_id, user_id, "Product roadmap"),
        )
        for column_position, (column_title, cards) in enumerate(SEED_COLUMNS):
            column_id = str(uuid4())
            connection.execute(
                "INSERT INTO board_columns (id, board_id, title, position) VALUES (?, ?, ?, ?)",
                (column_id, board_id, column_title, column_position),
            )
            for card_position, (card_title, details) in enumerate(cards):
                connection.execute(
                    """
                    INSERT INTO cards (id, column_id, title, details, position)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (str(uuid4()), column_id, card_title, details, card_position),
                )

    def _validate(self, connection: Connection) -> None:
        tables = self._application_tables(connection)
        if tables != APPLICATION_TABLES:
            raise RuntimeError("Database schema does not contain the expected application tables.")
        for table, expected in EXPECTED_COLUMNS.items():
            actual = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}
            if actual != expected:
                raise RuntimeError(f"Database table {table} has an unsupported structure.")
        if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise RuntimeError("Database contains invalid foreign-key relationships.")
        invalid_users = connection.execute(
            """
            SELECT users.id
            FROM users LEFT JOIN boards ON boards.user_id = users.id
            GROUP BY users.id HAVING COUNT(boards.id) != 1
            """
        ).fetchone()
        invalid_columns = connection.execute(
            """
            SELECT boards.id
            FROM boards LEFT JOIN board_columns ON board_columns.board_id = boards.id
            GROUP BY boards.id
            HAVING COUNT(board_columns.id) != 5
                OR MIN(board_columns.position) != 0
                OR MAX(board_columns.position) != 4
            """
        ).fetchone()
        invalid_cards = connection.execute(
            """
            SELECT column_id FROM cards GROUP BY column_id
            HAVING MIN(position) != 0 OR MAX(position) != COUNT(*) - 1
            """
        ).fetchone()
        invalid_messages = connection.execute(
            """
            SELECT user_id FROM chat_messages GROUP BY user_id
            HAVING MIN(sequence) != 0 OR MAX(sequence) != COUNT(*) - 1
            """
        ).fetchone()
        if any((invalid_users, invalid_columns, invalid_cards, invalid_messages)):
            raise RuntimeError("Database violates an application ordering or ownership invariant.")

    @staticmethod
    def _application_tables(connection: Connection) -> set[str]:
        rows = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        return {row["name"] for row in rows}

    @staticmethod
    def _owned_column(connection: Connection, user_id: str, column_id: str) -> Row:
        row = connection.execute(
            """
            SELECT board_columns.id, board_columns.board_id
            FROM board_columns
            JOIN boards ON boards.id = board_columns.board_id
            WHERE board_columns.id = ? AND boards.user_id = ?
            """,
            (column_id, user_id),
        ).fetchone()
        if row is None:
            raise RecordNotFound("Column")
        return row

    @staticmethod
    def _owned_card(connection: Connection, user_id: str, card_id: str) -> Row:
        row = connection.execute(
            """
            SELECT cards.id, cards.column_id, board_columns.board_id
            FROM cards
            JOIN board_columns ON board_columns.id = cards.column_id
            JOIN boards ON boards.id = board_columns.board_id
            WHERE cards.id = ? AND boards.user_id = ?
            """,
            (card_id, user_id),
        ).fetchone()
        if row is None:
            raise RecordNotFound("Card")
        return row

    @staticmethod
    def _card_ids(connection: Connection, column_id: str) -> list[str]:
        rows = connection.execute(
            "SELECT id FROM cards WHERE column_id = ? ORDER BY position", (column_id,)
        ).fetchall()
        return [row["id"] for row in rows]

    @staticmethod
    def _write_order(connection: Connection, orders: dict[str, list[str]]) -> None:
        staged_count = sum(len(card_ids) for card_ids in orders.values())
        offset = staged_count + 1
        for column_id in orders:
            connection.execute(
                "UPDATE cards SET position = position + ? WHERE column_id = ?",
                (offset, column_id),
            )
        for column_id, card_ids in orders.items():
            for position, card_id in enumerate(card_ids):
                connection.execute(
                    "UPDATE cards SET column_id = ?, position = ? WHERE id = ?",
                    (column_id, position, card_id),
                )
