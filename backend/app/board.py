from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from .auth import CurrentUser, DatabaseDep


def to_camel(value: str) -> str:
    first, *rest = value.split("_")
    return first + "".join(part.capitalize() for part in rest)


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


ColumnTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=28)]
CardTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
CardDetails = Annotated[str, StringConstraints(strip_whitespace=True, max_length=280)]


class CardResponse(ApiModel):
    id: str
    title: str
    details: str
    position: int
    updated_at: str


class ColumnResponse(ApiModel):
    id: str
    title: str
    position: int
    cards: list[CardResponse]


class BoardResponse(ApiModel):
    id: str
    title: str
    columns: list[ColumnResponse]


class RenameColumnRequest(ApiModel):
    title: ColumnTitle


class CreateCardRequest(ApiModel):
    title: CardTitle
    details: CardDetails = ""


class EditCardRequest(ApiModel):
    title: CardTitle | None = None
    details: CardDetails | None = None

    @model_validator(mode="after")
    def require_supplied_values(self) -> "EditCardRequest":
        if not self.model_fields_set or any(
            field in self.model_fields_set and getattr(self, field) is None
            for field in ("title", "details")
        ):
            raise ValueError("Supply at least one non-null card field.")
        return self


class MoveCardRequest(ApiModel):
    column_id: str
    position: int = Field(ge=0, strict=True)


router = APIRouter(prefix="/api", tags=["board"])


def canonical_board(database: DatabaseDep, user_id: str) -> BoardResponse:
    return BoardResponse.model_validate(database.get_board(user_id))


@router.get("/board", response_model=BoardResponse)
def get_board(current_user: CurrentUser, database: DatabaseDep) -> BoardResponse:
    return canonical_board(database, current_user.id)


@router.patch("/columns/{column_id}", response_model=BoardResponse)
def rename_column(
    column_id: str,
    body: RenameColumnRequest,
    current_user: CurrentUser,
    database: DatabaseDep,
) -> BoardResponse:
    database.rename_column(current_user.id, column_id, body.title)
    return canonical_board(database, current_user.id)


@router.post("/columns/{column_id}/cards", response_model=BoardResponse, status_code=201)
def create_card(
    column_id: str,
    body: CreateCardRequest,
    current_user: CurrentUser,
    database: DatabaseDep,
) -> BoardResponse:
    database.create_card(current_user.id, column_id, body.title, body.details)
    return canonical_board(database, current_user.id)


@router.patch("/cards/{card_id}", response_model=BoardResponse)
def edit_card(
    card_id: str,
    body: EditCardRequest,
    current_user: CurrentUser,
    database: DatabaseDep,
) -> BoardResponse:
    database.edit_card(current_user.id, card_id, title=body.title, details=body.details)
    return canonical_board(database, current_user.id)


@router.delete("/cards/{card_id}", response_model=BoardResponse)
def delete_card(
    card_id: str, current_user: CurrentUser, database: DatabaseDep
) -> BoardResponse:
    database.delete_card(current_user.id, card_id)
    return canonical_board(database, current_user.id)


@router.post("/cards/{card_id}/move", response_model=BoardResponse)
def move_card(
    card_id: str,
    body: MoveCardRequest,
    current_user: CurrentUser,
    database: DatabaseDep,
) -> BoardResponse:
    database.move_card(current_user.id, card_id, body.column_id, body.position)
    return canonical_board(database, current_user.id)
