"""OAuth2 bearer transport and role dependencies. Sessions are stateless."""

from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, Request, Response
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

import services
from db import get_db
from models import User
from problem import responses
from schemas import Registration, Token
from security import create_access_token, read_access_token
from services import ServiceError

SessionDep = Annotated[Session, Depends(get_db)]
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login", auto_error=False)
router = APIRouter(prefix="/auth", tags=["Authentication"])


def session_token(user: User, response: Response) -> Token:
    response.headers["Cache-Control"] = "no-store"
    return Token(access_token=create_access_token(user.id))


@router.post(
    "/register", response_model=Token, status_code=201, responses=responses(409, 422)
)
def register(data: Registration, db: SessionDep, response: Response):
    """Create a student account and return a short-lived access token."""
    return session_token(services.register(db, data), response)


@router.post("/login", response_model=Token, responses=responses(401, 422, 429))
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: SessionDep,
    request: Request,
    response: Response,
):
    """Enter an email address as the OAuth2 username."""
    email = form.username.strip().lower()
    request.state.actor = ascii(email[:254]) if "@" in email else "unknown"
    return session_token(services.authenticate(db, email, form.password), response)


def get_optional_user(
    request: Request,
    token: Annotated[str | None, Depends(oauth2_scheme)],
    db: SessionDep,
) -> User | None:
    if not token:
        return None
    try:
        user_id = read_access_token(token)
    except jwt.InvalidTokenError:
        raise ServiceError("UNAUTHORIZED", "Invalid or expired token") from None
    user = db.get(User, user_id)
    if user is None:
        raise ServiceError("UNAUTHORIZED", "Invalid or expired token")
    request.state.actor = user_id
    return user


OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def get_current_user(user: OptionalUser) -> User:
    if user is None:
        raise ServiceError("UNAUTHORIZED", "Please sign in to continue")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise ServiceError("FORBIDDEN", "Admin role required")
    return user


AdminUser = Annotated[User, Depends(require_admin)]
