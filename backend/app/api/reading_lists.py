from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.schemas.reading_list import (
    ListItemCreate,
    ListItemResponse,
    ListItemUpdate,
    ReadingListCreate,
    ReadingListResponse,
    ReadingListUpdate,
)


router = APIRouter(tags=["reading lists"])


def _load_list(
    db: Session,
    list_id: int,
    user_id: int,
) -> ReadingListResponse:
    reading_list = db.execute(
        text(
            """
            SELECT id, name, description, created_at, updated_at
            FROM lists
            WHERE id = :list_id AND user_id = :user_id
            """
        ),
        {"list_id": list_id, "user_id": user_id},
    ).mappings().first()

    if reading_list is None:
        raise HTTPException(status_code=404, detail="List not found")

    items = db.execute(
        text(
            """
            SELECT li.work_id, w.title, w.kind, li.recommendation,
                   li.position, li.added_at
            FROM list_items AS li
            JOIN works AS w ON w.id = li.work_id
            WHERE li.list_id = :list_id
            ORDER BY li.position, li.added_at, li.work_id
            """
        ),
        {"list_id": list_id},
    ).mappings().all()

    return ReadingListResponse(
        **dict(reading_list),
        items=[dict(item) for item in items],
    )


def _require_owned_list(db: Session, list_id: int, user_id: int) -> None:
    exists = db.execute(
        text(
            """
            SELECT 1
            FROM lists
            WHERE id = :list_id AND user_id = :user_id
            """
        ),
        {"list_id": list_id, "user_id": user_id},
    ).first()

    if exists is None:
        raise HTTPException(status_code=404, detail="List not found")


@router.post(
    "/api/v1/lists",
    response_model=ReadingListResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_list(
    payload: ReadingListCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReadingListResponse:
    try:
        row = db.execute(
            text(
                """
                INSERT INTO lists (user_id, name, description)
                VALUES (:user_id, :name, :description)
                RETURNING id
                """
            ),
            {
                "user_id": current_user["id"],
                "name": payload.name,
                "description": payload.description,
            },
        ).mappings().one()
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A list with this name already exists",
        ) from exc

    return _load_list(db, row["id"], current_user["id"])


@router.get(
    "/api/v1/me/lists",
    response_model=list[ReadingListResponse],
)
def get_my_lists(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ReadingListResponse]:
    rows = db.execute(
        text(
            """
            SELECT id
            FROM lists
            WHERE user_id = :user_id
            ORDER BY created_at DESC, id DESC
            """
        ),
        {"user_id": current_user["id"]},
    ).mappings().all()

    return [
        _load_list(db, row["id"], current_user["id"])
        for row in rows
    ]

@router.get(
    "/api/v1/users/{user_id}/lists",
    response_model=list[ReadingListResponse],
)
def get_user_lists(
    user_id: int,
    db: Session = Depends(get_db),
) -> list[ReadingListResponse]:
    user_exists = db.execute(
        text("SELECT 1 FROM users WHERE id = :user_id"),
        {"user_id": user_id},
    ).first()

    if user_exists is None:
        raise HTTPException(status_code=404, detail="User not found")

    rows = db.execute(
        text(
            """
            SELECT id
            FROM lists
            WHERE user_id = :user_id
            ORDER BY created_at DESC, id DESC
            """
        ),
        {"user_id": user_id},
    ).mappings().all()

    return [
        _load_list(db, row["id"], user_id)
        for row in rows
    ]

@router.get(
    "/api/v1/lists/{list_id}",
    response_model=ReadingListResponse,
)
def get_list(
    list_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReadingListResponse:
    return _load_list(db, list_id, current_user["id"])


@router.patch(
    "/api/v1/lists/{list_id}",
    response_model=ReadingListResponse,
)
def update_list(
    list_id: int,
    payload: ReadingListUpdate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReadingListResponse:
    _require_owned_list(db, list_id, current_user["id"])

    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="No fields to update")

    assignments = []
    parameters = {"list_id": list_id, "user_id": current_user["id"]}

    for field, value in changes.items():
        assignments.append(f"{field} = :{field}")
        parameters[field] = value

    assignments.append("updated_at = now()")

    try:
        db.execute(
            text(
                f"""
                UPDATE lists
                SET {", ".join(assignments)}
                WHERE id = :list_id AND user_id = :user_id
                """
            ),
            parameters,
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if exc.orig.diag.constraint_name == "uq_lists_user_name":
            raise HTTPException(status_code=409, detail="A list with this name already exists") from exc
        raise

    return _load_list(db, list_id, current_user["id"])


@router.delete(
    "/api/v1/lists/{list_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_list(
    list_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    result = db.execute(
        text(
            """
            DELETE FROM lists
            WHERE id = :list_id AND user_id = :user_id
            """
        ),
        {"list_id": list_id, "user_id": current_user["id"]},
    )

    if result.rowcount == 0:
        db.rollback()
        raise HTTPException(status_code=404, detail="List not found")

    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/api/v1/lists/{list_id}/items",
    response_model=ListItemResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_list_item(
    list_id: int,
    payload: ListItemCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ListItemResponse:
    _require_owned_list(db, list_id, current_user["id"])

    work_exists = db.execute(
        text("SELECT 1 FROM works WHERE id = :work_id"),
        {"work_id": payload.work_id},
    ).first()

    if work_exists is None:
        raise HTTPException(status_code=404, detail="Work not found")

    try:
        db.execute(
            text(
                """
                INSERT INTO list_items
                    (list_id, work_id, recommendation, position)
                VALUES
                    (:list_id, :work_id, :recommendation, :position)
                """
            ),
            {
                "list_id": list_id,
                "work_id": payload.work_id,
                "recommendation": payload.recommendation,
                "position": payload.position,
            },
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This work is already in the list",
        ) from exc

    row = db.execute(
        text(
            """
            SELECT li.work_id, w.title, w.kind, li.recommendation,
                   li.position, li.added_at
            FROM list_items AS li
            JOIN works AS w ON w.id = li.work_id
            WHERE li.list_id = :list_id AND li.work_id = :work_id
            """
        ),
        {"list_id": list_id, "work_id": payload.work_id},
    ).mappings().one()

    return ListItemResponse(**dict(row))


@router.patch(
    "/api/v1/lists/{list_id}/items/{work_id}",
    response_model=ListItemResponse,
)
def update_list_item(
    list_id: int,
    work_id: int,
    payload: ListItemUpdate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ListItemResponse:
    _require_owned_list(db, list_id, current_user["id"])

    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="No fields to update")

    assignments = []
    parameters = {"list_id": list_id, "work_id": work_id}

    for field, value in changes.items():
        assignments.append(f"{field} = :{field}")
        parameters[field] = value

    result = db.execute(
        text(
            f"""
            UPDATE list_items
            SET {", ".join(assignments)}
            WHERE list_id = :list_id AND work_id = :work_id
            """
        ),
        parameters,
    )

    if result.rowcount == 0:
        db.rollback()
        raise HTTPException(status_code=404, detail="List item not found")

    db.commit()

    row = db.execute(
        text(
            """
            SELECT li.work_id, w.title, w.kind, li.recommendation,
                   li.position, li.added_at
            FROM list_items AS li
            JOIN works AS w ON w.id = li.work_id
            WHERE li.list_id = :list_id AND li.work_id = :work_id
            """
        ),
        {"list_id": list_id, "work_id": work_id},
    ).mappings().one()

    return ListItemResponse(**dict(row))


@router.delete(
    "/api/v1/lists/{list_id}/items/{work_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_list_item(
    list_id: int,
    work_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    _require_owned_list(db, list_id, current_user["id"])

    result = db.execute(
        text(
            """
            DELETE FROM list_items
            WHERE list_id = :list_id AND work_id = :work_id
            """
        ),
        {"list_id": list_id, "work_id": work_id},
    )

    if result.rowcount == 0:
        db.rollback()
        raise HTTPException(status_code=404, detail="List item not found")

    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
