import json
from pathlib import Path


SCHEMA_PATH = Path(__file__).parents[2] / "docs" / "database-schema.json"


def load_schema() -> dict:
    with SCHEMA_PATH.open(encoding="utf-8") as schema_file:
        return json.load(schema_file)


def test_database_schema_document_is_valid_json_with_expected_tables() -> None:
    schema = load_schema()
    tables = {table["name"]: table for table in schema["tables"]}

    assert schema["schema_version"] == {
        "mechanism": "PRAGMA user_version",
        "current": 1,
        "on_zero": "Create schema and seed data in one transaction only when no application tables exist.",
        "on_current": "Open the existing schema without reseeding an existing board.",
        "on_other": "Fail startup without modifying the database.",
    }
    assert set(tables) == {"users", "boards", "board_columns", "cards", "chat_messages"}


def test_every_field_and_relationship_has_an_explicit_contract() -> None:
    schema = load_schema()

    for table in schema["tables"]:
        assert table["purpose"]
        assert table["columns"]
        assert "unique_constraints" in table
        assert "indexes" in table
        assert "foreign_keys" in table
        for column in table["columns"]:
            assert set(column) == {
                "name",
                "type",
                "nullable",
                "default",
                "primary_key",
                "check",
            }
        for foreign_key in table["foreign_keys"]:
            assert foreign_key["on_update"] in {"RESTRICT", "CASCADE"}
            assert foreign_key["on_delete"] in {"RESTRICT", "CASCADE"}


def test_schema_encodes_one_board_five_columns_ordering_and_ownership() -> None:
    tables = {table["name"]: table for table in load_schema()["tables"]}

    assert {tuple(item["columns"]) for item in tables["boards"]["unique_constraints"]} == {
        ("user_id",)
    }
    assert {tuple(item["columns"]) for item in tables["board_columns"]["unique_constraints"]} == {
        ("board_id", "position")
    }
    assert {tuple(item["columns"]) for item in tables["cards"]["unique_constraints"]} == {
        ("column_id", "position")
    }
    assert {tuple(item["columns"]) for item in tables["chat_messages"]["unique_constraints"]} == {
        ("user_id", "sequence")
    }

    column_fields = {field["name"]: field for field in tables["board_columns"]["columns"]}
    assert column_fields["position"]["check"] == "position BETWEEN 0 AND 4"

    references = {
        (table["name"], foreign_key["references"]["table"])
        for table in tables.values()
        for foreign_key in table["foreign_keys"]
    }
    assert references == {
        ("boards", "users"),
        ("board_columns", "boards"),
        ("cards", "board_columns"),
        ("chat_messages", "users"),
    }
