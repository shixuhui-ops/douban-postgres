from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.schemas.rating import RatingRequest, RatingResponse


router = APIRouter(prefix="/api/v1/works", tags=["ratings"])


@router.put("/{work_id}/rating", response_model=RatingResponse)
def upsert_rating(
    work_id: int,
    payload: RatingRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RatingResponse:
    work_exists = db.execute(
        text("SELECT 1 FROM works WHERE id = :work_id"),
        {"work_id": work_id},
    ).first()

    if work_exists is None:
        raise HTTPException(status_code=404, detail="Work not found")

    row = db.execute(
        text(
            """
            INSERT INTO ratings (user_id, work_id, score)
            VALUES (:user_id, :work_id, :score)
            ON CONFLICT (user_id, work_id)
            DO UPDATE SET score = EXCLUDED.score, updated_at = now()
            RETURNING work_id, score, created_at, updated_at
            """
        ),
        {
            "user_id": current_user["id"],
            "work_id": work_id,
            "score": payload.score,
        },
    ).mappings().one()

    db.commit()
    return RatingResponse(**dict(row))


@router.delete(
    "/{work_id}/rating",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_rating(
    work_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    result = db.execute(
        text(
            "DELETE FROM ratings "
            "WHERE user_id = :user_id AND work_id = :work_id"
        ),
        {"user_id": current_user["id"], "work_id": work_id},
    )

    if result.rowcount == 0:
        db.rollback()
        raise HTTPException(status_code=404, detail="Rating not found")

    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)