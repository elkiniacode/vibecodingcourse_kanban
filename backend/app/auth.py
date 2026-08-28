from hmac import compare_digest
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, SecretStr

from .database import Database, User


SESSION_USER_KEY = "username"
INVALID_CREDENTIALS = "The username or password is incorrect."
UNAUTHENTICATED = "Authentication is required."


class LoginRequest(BaseModel):
    username: str
    password: SecretStr


class SessionResponse(BaseModel):
    username: str


def get_database(request: Request) -> Database:
    return request.app.state.database


DatabaseDep = Annotated[Database, Depends(get_database)]


def get_current_user(request: Request, database: DatabaseDep) -> User:
    username = request.session.get(SESSION_USER_KEY)
    if username != "user" or (user := database.find_user(username)) is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=UNAUTHENTICATED)
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]

router = APIRouter(prefix="/api/auth", tags=["authentication"])


@router.post("/login", response_model=SessionResponse)
def login(
    credentials: LoginRequest, request: Request, database: DatabaseDep
) -> SessionResponse:
    password = credentials.password.get_secret_value()
    username_matches = compare_digest(credentials.username, "user")
    user = database.authenticate("user", password)
    if not username_matches or user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=INVALID_CREDENTIALS)

    request.session.clear()
    request.session[SESSION_USER_KEY] = user.username
    return SessionResponse(username=user.username)


@router.get("/session", response_model=SessionResponse)
def session(current_user: CurrentUser) -> SessionResponse:
    return SessionResponse(username=current_user.username)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, _current_user: CurrentUser) -> None:
    request.session.clear()
