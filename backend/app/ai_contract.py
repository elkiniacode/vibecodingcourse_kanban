from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, TypeAdapter, model_validator


MAX_AI_OPERATIONS = 20

CardTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
CardDetails = Annotated[str, StringConstraints(strip_whitespace=True, max_length=280)]
AssistantMessage = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BoardOperation(StrictModel):
    type: Literal["create_card", "edit_card", "move_card"]
    card_id: str | None
    column_id: str | None
    title: CardTitle | None
    details: CardDetails | None
    position: int | None = Field(ge=0, le=1000, strict=True)

    @model_validator(mode="after")
    def require_fields_for_operation_type(self) -> "BoardOperation":
        supplied = {
            "card_id": self.card_id is not None,
            "column_id": self.column_id is not None,
            "title": self.title is not None,
            "details": self.details is not None,
            "position": self.position is not None,
        }
        if self.type == "create_card" and supplied != {
            "card_id": False,
            "column_id": True,
            "title": True,
            "details": True,
            "position": True,
        }:
            raise ValueError("A create_card operation has invalid fields.")
        if self.type == "edit_card" and (
            not supplied["card_id"]
            or supplied["column_id"]
            or supplied["position"]
            or not (supplied["title"] or supplied["details"])
        ):
            raise ValueError("An edit_card operation has invalid fields.")
        if self.type == "move_card" and supplied != {
            "card_id": True,
            "column_id": True,
            "title": False,
            "details": False,
            "position": True,
        }:
            raise ValueError("A move_card operation has invalid fields.")
        return self


class AIChatOutput(StrictModel):
    message: AssistantMessage
    operations: list[BoardOperation] = Field(max_length=MAX_AI_OPERATIONS)


AI_CHAT_OUTPUT_ADAPTER = TypeAdapter(AIChatOutput)
AI_CHAT_OUTPUT_SCHEMA = AIChatOutput.model_json_schema()
