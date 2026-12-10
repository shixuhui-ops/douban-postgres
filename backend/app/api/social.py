from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db


router = APIRouter(tags=["social"])


def _user_exists(db: Session, user_id: int) -> bool:
    return (
        db.execute(
            text("SELECT 1 FROM users WHERE id = :user_id"),
            {"user_id": user_id},
        ).first()
        is not None
    )


@router.post("/api/v1/reviews/{review_id}/like")
def like_review(
    review_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    review_exists = db.execute(
        text("SELECT 1 FROM reviews WHERE id = :review_id"),
        {"review_id": review_id},
    ).first()

    if review_exists is None:
        raise HTTPException(status_code=404, detail="Review not found")

    db.execute(
        text(
            """
            INSERT INTO review_likes (user_id, review_id)
            VALUES (:user_id, :review_id)
            ON CONFLICT (user_id, review_id) DO NOTHING
            """
        ),
        {"user_id": current_user["id"], "review_id": review_id},
    )
    db.commit()

    like_count = db.execute(
        text(
            "SELECT count(*) FROM review_likes WHERE review_id = :review_id"
        ),
        {"review_id": review_id},
    ).scalar_one()

    return {
        "review_id": review_id,
        "liked": True,
        "like_count": like_count,
    }


@router.delete("/api/v1/reviews/{review_id}/like")
def unlike_review(
    review_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    review_exists = db.execute(
        text("SELECT 1 FROM reviews WHERE id = :review_id"),
        {"review_id": review_id},
    ).first()

    if review_exists is None:
        raise HTTPException(status_code=404, detail="Review not found")

    db.execute(
        text(
            """
            DELETE FROM review_likes
            WHERE user_id = :user_id AND review_id = :review_id
            """
        ),
        {"user_id": current_user["id"], "review_id": review_id},
    )
    db.commit()

    like_count = db.execute(
        text(
            "SELECT count(*) FROM review_likes WHERE review_id = :review_id"
        ),
        {"review_id": review_id},
    ).scalar_one()

    return {
        "review_id": review_id,
        "liked": False,
        "like_count": like_count,
    }


@router.post("/api/v1/users/{user_id}/follow")
def follow_user(
    user_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if user_id == current_user["id"]:
        raise HTTPException(status_code=400, detail="You cannot follow yourself")

    if not _user_exists(db, user_id):
        raise HTTPException(status_code=404, detail="User not found")

    db.execute(
        text(
            """
            INSERT INTO user_follows (follower_id, followed_id)
            VALUES (:follower_id, :followed_id)
            ON CONFLICT (follower_id, followed_id) DO NOTHING
            """
        ),
        {
            "follower_id": current_user["id"],
            "followed_id": user_id,
        },
    )
    db.commit()

    follower_count = db.execute(
        text(
            "SELECT count(*) FROM user_follows WHERE followed_id = :user_id"
        ),
        {"user_id": user_id},
    ).scalar_one()

    return {
        "user_id": user_id,
        "following": True,
        "follower_count": follower_count,
    }


@router.delete("/api/v1/users/{user_id}/follow")
def unfollow_user(
    user_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if not _user_exists(db, user_id):
        raise HTTPException(status_code=404, detail="User not found")

    db.execute(
        text(
            """
            DELETE FROM user_follows
            WHERE follower_id = :follower_id AND followed_id = :followed_id
            """
        ),
        {
            "follower_id": current_user["id"],
            "followed_id": user_id,
        },
    )
    db.commit()

    follower_count = db.execute(
        text(
            "SELECT count(*) FROM user_follows WHERE followed_id = :user_id"
        ),
        {"user_id": user_id},
    ).scalar_one()

    return {
        "user_id": user_id,
        "following": False,
        "follower_count": follower_count,
    }


@router.get("/api/v1/me/following")
def get_following(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.execute(
        text(
            """
            SELECT u.id, u.username, u.nickname, f.created_at AS followed_at
            FROM user_follows AS f
            JOIN users AS u ON u.id = f.followed_id
            WHERE f.follower_id = :user_id
            ORDER BY f.created_at DESC, u.id
            """
        ),
        {"user_id": current_user["id"]},
    ).mappings().all()

    return [dict(row) for row in rows]


@router.get("/api/v1/users/{user_id}/followers")
def get_followers(
    user_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    if not _user_exists(db, user_id):
        raise HTTPException(status_code=404, detail="User not found")

    rows = db.execute(
        text(
            """
            SELECT u.id, u.username, u.nickname, f.created_at AS followed_at
            FROM user_follows AS f
            JOIN users AS u ON u.id = f.follower_id
            WHERE f.followed_id = :user_id
            ORDER BY f.created_at DESC, u.id
            """
        ),
        {"user_id": user_id},
    ).mappings().all()

    return [dict(row) for row in rows]


@router.get("/api/v1/me/feed")
def get_activity_feed(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    rows = db.execute(
        text(
            """
            WITH activities AS (
                SELECT
                    'review'::VARCHAR AS activity_type,
                    u.id AS user_id,
                    u.username,
                    u.nickname,
                    r.id AS review_id,
                    r.work_id,
                    w.title,
                    w.kind,
                    r.content,
                    NULL::SMALLINT AS score,
                    r.created_at,
                    (
                        SELECT count(*)
                        FROM review_likes AS rl
                        WHERE rl.review_id = r.id
                    )::BIGINT AS like_count
                FROM user_follows AS f
                JOIN users AS u ON u.id = f.followed_id
                JOIN reviews AS r ON r.user_id = u.id
                JOIN works AS w ON w.id = r.work_id
                WHERE f.follower_id = :user_id

                UNION ALL

                SELECT
                    'rating'::VARCHAR AS activity_type,
                    u.id AS user_id,
                    u.username,
                    u.nickname,
                    NULL::BIGINT AS review_id,
                    rating.work_id,
                    w.title,
                    w.kind,
                    NULL::VARCHAR AS content,
                    rating.score,
                    rating.updated_at AS created_at,
                    0::BIGINT AS like_count
                FROM user_follows AS f
                JOIN users AS u ON u.id = f.followed_id
                JOIN ratings AS rating ON rating.user_id = u.id
                JOIN works AS w ON w.id = rating.work_id
                WHERE f.follower_id = :user_id
            )
            SELECT
                activity_type,
                user_id,
                username,
                nickname,
                review_id,
                work_id,
                title,
                kind,
                content,
                score,
                created_at,
                like_count
            FROM activities
            ORDER BY created_at DESC, activity_type, work_id
            LIMIT :limit OFFSET :offset
            """
        ),
        {
            "user_id": current_user["id"],
            "limit": limit,
            "offset": offset,
        },
    ).mappings().all()

    return {
        "items": [dict(row) for row in rows],
        "limit": limit,
        "offset": offset,
    }