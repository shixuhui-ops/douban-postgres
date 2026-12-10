from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.schemas.review import ReviewCreate, ReviewResponse, ReviewUpdate


router = APIRouter(tags=["reviews"])


@router.post(
    "/api/v1/works/{work_id}/reviews",
    response_model=ReviewResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_review(
    work_id: int,
    payload: ReviewCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReviewResponse:
    work_exists = db.execute(
        text("SELECT 1 FROM works WHERE id = :work_id"),
        {"work_id": work_id},
    ).first()

    if work_exists is None:
        raise HTTPException(status_code=404, detail="Work not found")

    try:
        row = db.execute(
            text(
                """
                INSERT INTO reviews (user_id, work_id, content)
                VALUES (:user_id, :work_id, :content)
                RETURNING id, work_id, content, created_at, updated_at
                """
            ),
            {
                "user_id": current_user["id"],
                "work_id": work_id,
                "content": payload.content,
            },
        ).mappings().one()
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="You already reviewed this work; update your existing review",
        ) from exc

    return ReviewResponse(**dict(row))


@router.patch(
    "/api/v1/reviews/{review_id}",
    response_model=ReviewResponse,
)
def update_review(
    review_id: int,
    payload: ReviewUpdate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReviewResponse:
    row = db.execute(
        text(
            """
            UPDATE reviews
            SET content = :content, updated_at = now()
            WHERE id = :review_id
              AND user_id = :user_id
              AND source_name IS NULL
            RETURNING id, work_id, content, created_at, updated_at
            """
        ),
        {
            "review_id": review_id,
            "user_id": current_user["id"],
            "content": payload.content,
        },
    ).mappings().first()

    if row is None:
        db.rollback()
        raise HTTPException(status_code=404, detail="Review not found")

    db.commit()
    return ReviewResponse(**dict(row))


@router.delete(
    "/api/v1/reviews/{review_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_review(
    review_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    result = db.execute(
        text(
            """
            DELETE FROM reviews
            WHERE id = :review_id
              AND user_id = :user_id
              AND source_name IS NULL
            """
        ),
        {
            "review_id": review_id,
            "user_id": current_user["id"],
        },
    )

    if result.rowcount == 0:
        db.rollback()
        raise HTTPException(status_code=404, detail="Review not found")

    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)