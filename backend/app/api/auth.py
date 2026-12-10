from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserPublic,
)


router = APIRouter(prefix="/api/v1/auth", tags=["authentication"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    existing_user = db.execute(
        text("SELECT 1 FROM users WHERE lower(username) = lower(:username)"),
        {"username": payload.username},
    ).first()

    if existing_user:
        raise HTTPException(status_code=409, detail="Username is already taken")

    try:
        user = db.execute(
            text(
                "INSERT INTO users (username, password_hash, nickname) "
                "VALUES (:username, :password_hash, :nickname) "
                "RETURNING id, username, nickname, created_at"
            ),
            {
                "username": payload.username,
                "password_hash": hash_password(payload.password),
                "nickname": payload.nickname,
            },
        ).mappings().one()
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Username is already taken",
        ) from exc

    user_data = dict(user)
    return TokenResponse(
        access_token=create_access_token(user_data["id"]),
        user=UserPublic(**user_data),
    )


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    user = db.execute(
        text(
            "SELECT id, username, nickname, created_at, password_hash "
            "FROM users WHERE lower(username) = lower(:username)"
        ),
        {"username": payload.username},
    ).mappings().first()

    if user is None or not verify_password(
        payload.password,
        user["password_hash"],
    ):
        raise HTTPException(
            status_code=401,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_data = {
        "id": user["id"],
        "username": user["username"],
        "nickname": user["nickname"],
        "created_at": user["created_at"],
    }

    return TokenResponse(
        access_token=create_access_token(user_data["id"]),
        user=UserPublic(**user_data),
    )


@router.get("/me", response_model=UserPublic)
def get_me(
    current_user: dict = Depends(get_current_user),
) -> UserPublic:
    return UserPublic(**current_user)