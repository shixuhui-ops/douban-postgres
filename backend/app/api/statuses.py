from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.schemas.status import (
    MyWorkStatus,
    WorkStatusRequest,
    WorkStatusResponse,
)


router = APIRouter(tags=["work status"])


@router.put(
    "/api/v1/works/{work_id}/status",
    response_model=WorkStatusResponse,
)
def set_work_status(
    work_id: int,
    payload: WorkStatusRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkStatusResponse:
    work_exists = db.execute(
        text("SELECT 1 FROM works WHERE id = :work_id"),
        {"work_id": work_id},
    ).first()

    if work_exists is None:
        raise HTTPException(status_code=404, detail="Work not found")

    row = db.execute(
        text(
            """
            INSERT INTO work_statuses (user_id, work_id, status)
            VALUES (:user_id, :work_id, :status)
            ON CONFLICT (user_id, work_id)
            DO UPDATE SET status = EXCLUDED.status, updated_at = now()
            RETURNING work_id, status, updated_at
            """
        ),
        {
            "user_id": current_user["id"],
            "work_id": work_id,
            "status": payload.status,
        },
    ).mappings().one()

    db.commit()
    return WorkStatusResponse(**dict(row))


@router.delete(
    "/api/v1/works/{work_id}/status",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_work_status(
    work_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    result = db.execute(
        text(
            "DELETE FROM work_statuses "
            "WHERE user_id = :user_id AND work_id = :work_id"
        ),
        {"user_id": current_user["id"], "work_id": work_id},
    )

    if result.rowcount == 0:
        db.rollback()
        raise HTTPException(status_code=404, detail="Work status not found")

    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/api/v1/me/statuses", response_model=list[MyWorkStatus])
def list_my_work_statuses(
    limit: int = 100,
    offset: int = 0,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MyWorkStatus]:
    if not 1 <= limit <= 100 or offset < 0:
        raise HTTPException(status_code=422, detail="Invalid pagination values")

    rows = db.execute(
        text(
            """
            SELECT
                w.id AS work_id,
                w.title,
                w.kind,
                ws.status,
                ws.updated_at
            FROM work_statuses AS ws
            JOIN works AS w ON w.id = ws.work_id
            WHERE ws.user_id = :user_id
            ORDER BY ws.updated_at DESC, ws.work_id
            LIMIT :limit OFFSET :offset
            """
        ),
        {
            "user_id": current_user["id"],
            "limit": limit,
            "offset": offset,
        },
    ).mappings().all()

    return [MyWorkStatus(**dict(row)) for row in rows]