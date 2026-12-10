from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.schemas.record import MyRating, MyReview


router = APIRouter(prefix="/api/v1/me", tags=["personal records"])


@router.get("/ratings", response_model=list[MyRating])
def get_my_ratings(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MyRating]:
    rows = db.execute(
        text(
            """
            SELECT r.work_id, w.title, w.kind, r.score,
                   r.created_at, r.updated_at
            FROM ratings AS r
            JOIN works AS w ON w.id = r.work_id
            WHERE r.user_id = :user_id
            ORDER BY r.updated_at DESC, r.id DESC
            LIMIT :limit OFFSET :offset
            """
        ),
        {"user_id": current_user["id"], "limit": limit, "offset": offset},
    ).mappings().all()
    return [MyRating(**dict(row)) for row in rows]


@router.get("/reviews", response_model=list[MyReview])
def get_my_reviews(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MyReview]:
    rows = db.execute(
        text(
            """
            SELECT r.id, r.work_id, w.title, w.kind, r.content,
                   r.created_at, r.updated_at
            FROM reviews AS r
            JOIN works AS w ON w.id = r.work_id
            WHERE r.user_id = :user_id
            ORDER BY r.created_at DESC, r.id DESC
            LIMIT :limit OFFSET :offset
            """
        ),
        {"user_id": current_user["id"], "limit": limit, "offset": offset},
    ).mappings().all()
    return [MyReview(**dict(row)) for row in rows]
