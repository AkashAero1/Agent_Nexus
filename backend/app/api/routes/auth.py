"""Authentication routes: register, login, refresh, current user."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.dependencies import get_current_user, get_db
from backend.app.config import get_settings
from backend.app.database.models import User
from backend.app.schemas.auth import Token, UserCreate, UserLogin, UserResponse
from backend.app.security.auth import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from backend.app.security.demo import DEFAULT_DEMO_USERNAME, DEMO_ACCOUNTS, DEMO_BY_USERNAME

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
settings = get_settings()


class RefreshRequest(BaseModel):
    refresh_token: str


def _tokens(user: User) -> dict[str, Any]:
    return {
        "access_token": create_access_token(user.id, user.username, user.role),
        "refresh_token": create_refresh_token(user.id),
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


async def _authenticate(db: AsyncSession, login: str, password: str) -> User:
    user = (await db.execute(
        select(User).where(or_(User.email == login, User.username == login))
    )).scalar_one_or_none()
    if user is None or not verify_password(password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials",
                            headers={"WWW-Authenticate": "Bearer"})
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "User account is deactivated")
    return user


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, db: Annotated[AsyncSession, Depends(get_db)]) -> User:
    """Create an account. New accounts always get the 'user' role."""
    if not settings.ALLOW_REGISTRATION:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Sign-up is disabled on this server")
    exists = (await db.execute(
        select(User.id).where(or_(User.email == payload.email, User.username == payload.username))
    )).first()
    if exists:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "A user with this email or username already exists")
    user = User(email=payload.email, username=payload.username, full_name=payload.full_name,
                hashed_password=hash_password(payload.password), role="user")
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


@router.post("/login", response_model=Token)
async def login(payload: UserLogin, db: Annotated[AsyncSession, Depends(get_db)]) -> dict:
    return _tokens(await _authenticate(db, payload.username_or_email, payload.password))


@router.post("/token", response_model=Token, include_in_schema=False)
async def token(form: Annotated[OAuth2PasswordRequestForm, Depends()],
                db: Annotated[AsyncSession, Depends(get_db)]) -> dict:
    """OAuth2 form login, used by the Swagger UI's Authorize button."""
    return _tokens(await _authenticate(db, form.username, form.password))


@router.post("/refresh", response_model=Token)
async def refresh(payload: RefreshRequest, db: Annotated[AsyncSession, Depends(get_db)]) -> dict:
    user_id = decode_token(payload.refresh_token, "refresh")
    user = await db.get(User, user_id) if user_id else None
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid refresh token")
    return _tokens(user)


@router.get("/me", response_model=UserResponse)
async def me(user: Annotated[User, Depends(get_current_user)]) -> User:
    return user


@router.get("/demo")
async def demo_accounts() -> dict[str, Any]:
    """Whether one-click demo sign-in is on, and which accounts it offers."""
    if not settings.DEMO_MODE:
        return {"enabled": False, "default": None, "accounts": [],
                "registration": settings.ALLOW_REGISTRATION}
    return {
        "enabled": True,
        "default": DEFAULT_DEMO_USERNAME,
        "registration": settings.ALLOW_REGISTRATION,
        "accounts": [
            {"username": a.username, "role": a.role, "full_name": a.full_name,
             "title": a.title, "blurb": a.blurb}
            for a in DEMO_ACCOUNTS
        ],
    }


@router.post("/demo/{username}", response_model=Token)
async def demo_login(username: str, db: Annotated[AsyncSession, Depends(get_db)]) -> dict:
    """Sign in as a seeded demo account without a password. Only when DEMO_MODE is on,
    and only for the demo accounts: every other account still needs its password."""
    if not settings.DEMO_MODE or username not in DEMO_BY_USERNAME:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Demo sign-in is not available")
    user = (await db.execute(select(User).where(User.username == username))).scalar_one_or_none()
    if user is None or not user.is_active or user.role != DEMO_BY_USERNAME[username].role:
        raise HTTPException(status.HTTP_404_NOT_FOUND,
                            "Demo account not found. Run: python -m scripts.seed")
    return _tokens(user)
