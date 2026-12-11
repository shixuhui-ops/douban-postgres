from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.api.deps import get_optional_current_user
from app.schemas.work import WorkDetail, WorkReview, WorkSummary


router = APIRouter(prefix="/api/v1/works", tags=["works"])


@router.get("", response_model=list[WorkSummary])
def list_works(
    q: str | None = Query(default=None, min_length=1, max_length=100),
    tag: str | None = Query(default=None, min_length=1, max_length=64),
    kind: Literal["movie", "book"] | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[WorkSummary]:
    filters = []
    params: dict[str, object] = {"limit": limit, "offset": offset}

    if q:
        filters.append(
            "("
            "position(lower(:keyword) in lower(w.title)) > 0 "
            "OR position(lower(:keyword) in lower(coalesce(w.original_title, ''))) > 0"
            ")"
        )
        params["keyword"] = q.strip()

    if tag:
        filters.append(
            "EXISTS ("
            "SELECT 1 FROM work_tags wt_filter "
            "JOIN tags t_filter ON t_filter.id = wt_filter.tag_id "
            "WHERE wt_filter.work_id = w.id "
            "AND lower(t_filter.name) = lower(:tag)"
            ")"
        )
        params["tag"] = tag.strip()

    if kind:
        filters.append("w.kind = :kind")
        params["kind"] = kind

    where_clause = " AND ".join(filters) if filters else "TRUE"

    statement = text(
        f"""
        SELECT
            w.id,
            w.kind,
            w.title,
            w.original_title,
            w.release_year,
            w.cover_url,
            w.source_rating,
            w.source_rating_count,
            s.average_score,
            COALESCE(s.rating_count, 0)::BIGINT AS rating_count,
            COALESCE(s.score_1_count, 0)::BIGINT AS score_1_count,
            COALESCE(s.score_2_count, 0)::BIGINT AS score_2_count,
            COALESCE(s.score_3_count, 0)::BIGINT AS score_3_count,
            COALESCE(s.score_4_count, 0)::BIGINT AS score_4_count,
            COALESCE(s.score_5_count, 0)::BIGINT AS score_5_count,
            COALESCE(
                array_agg(DISTINCT t.name ORDER BY t.name)
                    FILTER (WHERE t.id IS NOT NULL),
                ARRAY[]::VARCHAR[]
            ) AS tags
        FROM works AS w
        LEFT JOIN work_rating_stats AS s ON s.work_id = w.id
        LEFT JOIN work_tags AS wt ON wt.work_id = w.id
        LEFT JOIN tags AS t ON t.id = wt.tag_id
        WHERE {where_clause}
        GROUP BY
            w.id,
            s.average_score,
            s.rating_count,
            s.score_1_count,
            s.score_2_count,
            s.score_3_count,
            s.score_4_count,
            s.score_5_count
        ORDER BY lower(w.title), w.id
        LIMIT :limit OFFSET :offset
        """
    )

    rows = db.execute(statement, params).mappings().all()
    return [WorkSummary(**dict(row)) for row in rows]

@router.get("/rankings/top-rated", response_model=list[WorkSummary])
def get_top_rated_works(
    limit: int = Query(default=10, ge=1, le=100),
    min_ratings: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
) -> list[WorkSummary]:
    rows = db.execute(
        text(
            """
            SELECT
                w.id,
                w.kind,
                w.title,
                w.original_title,
                w.release_year,
                w.cover_url,
                w.source_rating,
                w.source_rating_count,
                s.average_score,
                COALESCE(s.rating_count, 0)::BIGINT AS rating_count,
                COALESCE(s.score_1_count, 0)::BIGINT AS score_1_count,
                COALESCE(s.score_2_count, 0)::BIGINT AS score_2_count,
                COALESCE(s.score_3_count, 0)::BIGINT AS score_3_count,
                COALESCE(s.score_4_count, 0)::BIGINT AS score_4_count,
                COALESCE(s.score_5_count, 0)::BIGINT AS score_5_count,
                COALESCE(
                    array_agg(DISTINCT t.name ORDER BY t.name)
                        FILTER (WHERE t.id IS NOT NULL),
                    ARRAY[]::VARCHAR[]
                ) AS tags
            FROM works AS w
            JOIN work_rating_stats AS s ON s.work_id = w.id
            LEFT JOIN work_tags AS wt ON wt.work_id = w.id
            LEFT JOIN tags AS t ON t.id = wt.tag_id
            WHERE s.rating_count >= :min_ratings
            GROUP BY
                w.id,
                s.average_score,
                s.rating_count,
                s.score_1_count,
                s.score_2_count,
                s.score_3_count,
                s.score_4_count,
                s.score_5_count
            ORDER BY s.average_score DESC, s.rating_count DESC, lower(w.title)
            LIMIT :limit
            """
        ),
        {"limit": limit, "min_ratings": min_ratings},
    ).mappings().all()

    return [WorkSummary(**dict(row)) for row in rows]

@router.get("/{work_id}", response_model=WorkDetail)
def get_work_detail(
    work_id: int,
    current_user: dict | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> WorkDetail:
    work = db.execute(
        text(
            """
            SELECT
                w.id,
                w.kind,
                w.title,
                w.original_title,
                w.release_date,
                w.release_year,
                w.summary,
                w.cover_url,
                w.douban_url,
                w.source_rating,
                w.source_rating_count,
                s.average_score,
                COALESCE(s.rating_count, 0)::BIGINT AS rating_count,
                COALESCE(s.score_1_count, 0)::BIGINT AS score_1_count,
                COALESCE(s.score_2_count, 0)::BIGINT AS score_2_count,
                COALESCE(s.score_3_count, 0)::BIGINT AS score_3_count,
                COALESCE(s.score_4_count, 0)::BIGINT AS score_4_count,
                COALESCE(s.score_5_count, 0)::BIGINT AS score_5_count
            FROM works AS w
            LEFT JOIN work_rating_stats AS s ON s.work_id = w.id
            WHERE w.id = :work_id
            """
        ),
        {"work_id": work_id},
    ).mappings().first()

    if work is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="Work not found")

    tags = db.execute(
        text(
            """
            SELECT t.name
            FROM tags AS t
            JOIN work_tags AS wt ON wt.tag_id = t.id
            WHERE wt.work_id = :work_id
            ORDER BY lower(t.name)
            """
        ),
        {"work_id": work_id},
    ).scalars().all()

    credits = db.execute(
        text(
            """
            SELECT person_name, role
            FROM work_credits
            WHERE work_id = :work_id
            ORDER BY role, sort_order, person_name
            """
        ),
        {"work_id": work_id},
    ).mappings().all()

    review_rows = db.execute(
        text(
            """
            SELECT
                r.id,
                r.content,
                r.created_at,
                COALESCE(u.nickname, r.source_name) AS author_name,
                user_rating.score AS user_score,
                COALESCE(like_counts.likes_count, 0)::BIGINT AS likes_count,
                (r.user_id IS NULL) AS is_source,
                r.source_url,
                EXISTS (
                    SELECT 1 FROM review_likes AS own_like
                    WHERE own_like.review_id = r.id AND own_like.user_id = :viewer_id
                ) AS liked_by_me
            FROM reviews AS r
            LEFT JOIN users AS u ON u.id = r.user_id
            LEFT JOIN ratings AS user_rating
                ON user_rating.user_id = r.user_id
                AND user_rating.work_id = r.work_id
            LEFT JOIN (
                SELECT review_id, COUNT(*)::BIGINT AS likes_count
                FROM review_likes
                GROUP BY review_id
            ) AS like_counts ON like_counts.review_id = r.id
            WHERE r.work_id = :work_id
            ORDER BY r.created_at DESC, r.id DESC
            """
        ),
        {"work_id": work_id, "viewer_id": current_user["id"] if current_user else None},
    ).mappings().all()

    result = dict(work)
    result["tags"] = list(tags)
    result["credits"] = [dict(row) for row in credits]
    result["reviews"] = [
        WorkReview(**dict(row)) for row in review_rows
    ]
    return WorkDetail(**result)
