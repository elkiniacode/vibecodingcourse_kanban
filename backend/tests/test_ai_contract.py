import json

from pydantic import ValidationError
from pytest import mark, raises

from app.ai_contract import AI_CHAT_OUTPUT_ADAPTER, AI_CHAT_OUTPUT_SCHEMA, MAX_AI_OPERATIONS


def test_schema_is_strict_and_bounds_operations() -> None:
    assert AI_CHAT_OUTPUT_SCHEMA["additionalProperties"] is False
    assert AI_CHAT_OUTPUT_SCHEMA["required"] == ["message", "operations"]
    assert AI_CHAT_OUTPUT_SCHEMA["properties"]["operations"]["maxItems"] == 20
    operation = AI_CHAT_OUTPUT_SCHEMA["$defs"]["BoardOperation"]
    assert operation["additionalProperties"] is False
    assert set(operation["required"]) == set(operation["properties"])
    assert "oneOf" not in json.dumps(AI_CHAT_OUTPUT_SCHEMA)


@mark.parametrize(
    "operation",
    [
        {
            "type": "create_card",
            "card_id": None,
            "column_id": "column-id",
            "title": "New card",
            "details": "Details",
            "position": 0,
        },
        {
            "type": "edit_card",
            "card_id": "card-id",
            "column_id": None,
            "title": "Updated",
            "details": None,
            "position": None,
        },
        {
            "type": "move_card",
            "card_id": "card-id",
            "column_id": "column-id",
            "title": None,
            "details": None,
            "position": 1,
        },
    ],
)
def test_each_approved_operation_shape_parses(operation: dict) -> None:
    parsed = AI_CHAT_OUTPUT_ADAPTER.validate_json(
        json.dumps({"message": "Done.", "operations": [operation]})
    )

    assert parsed.operations[0].type == operation["type"]


def test_text_only_response_parses() -> None:
    parsed = AI_CHAT_OUTPUT_ADAPTER.validate_json(
        '{"message":"No board change needed.","operations":[]}'
    )

    assert parsed.operations == []


@mark.parametrize(
    "payload",
    [
        {"message": "No", "operations": [], "extra": True},
        {
            "message": "No",
            "operations": [
                {
                    "type": "delete_card",
                    "card_id": "card-id",
                    "column_id": None,
                    "title": None,
                    "details": None,
                    "position": None,
                }
            ],
        },
        {
            "message": "No",
            "operations": [
                {
                    "type": "edit_card",
                    "card_id": "card-id",
                    "column_id": None,
                    "title": None,
                    "details": None,
                    "position": None,
                }
            ],
        },
        {
            "message": "Too many",
            "operations": [
                {
                    "type": "move_card",
                    "card_id": "card-id",
                    "column_id": "column-id",
                    "title": None,
                    "details": None,
                    "position": 0,
                }
            ]
            * (MAX_AI_OPERATIONS + 1),
        },
    ],
)
def test_unapproved_or_invalid_shapes_are_rejected(payload: dict) -> None:
    with raises(ValidationError):
        AI_CHAT_OUTPUT_ADAPTER.validate_json(json.dumps(payload))
