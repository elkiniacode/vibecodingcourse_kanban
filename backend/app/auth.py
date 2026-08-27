from hmac import compare_digest
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, SecretStr


SESSION_USER_KEY = "username"
INVALID_CREDENTIALS = "The username or password is incorrect."
UNAUTHENTICATED = "Authentication is required."


class LoginRequest(BaseModel):
    username: str
    password: SecretStr


class SessionResponse(BaseModel):
    username: str


def get_current_user(request: Request) -> str:
    username = request.session.get(SESSION_USER_KEY)
    if username != "user":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=UNAUTHENTICATED)
    return username


CurrentUser = Annotated[str, Depends(get_current_user)]

router = APIRouter(prefix="/api/auth", tags=["authentication"])


@router.post("/login", response_model=SessionResponse)
def login(credentials: LoginRequest, request: Request) -> SessionResponse:
    password = credentials.password.get_secret_value()
    username_matches = compare_digest(credentials.username, "user")
    password_matches = compare_digest(password, "password")
    if not username_matches or not password_matches:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=INVALID_CREDENTIALS)

    request.session.clear()
    request.session[SESSION_USER_KEY] = "user"
    return SessionResponse(username="user")


@router.get("/session", response_model=SessionResponse)
def session(current_user: CurrentUser) -> SessionResponse:
    return SessionResponse(username=current_user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, _current_user: CurrentUser) -> None:
    request.session.clear()
