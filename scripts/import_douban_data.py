from __future__ import annotations

import hashlib
import json
import sys
from datetime import date
from pathlib import Path

from sqlalchemy import text


PROJECT_ROOT = Path(__file__).resolve().parents[1]
INPUT_FILE = PROJECT_ROOT / "data" / "processed" / "douban_movies.cleaned.json"
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.db.session import engine  # noqa: E402


def import_data() -> None:
    payload = json.loads(INPUT_FILE.read_text(encoding="utf-8"))
    records = payload.get("records", [])
    if not records:
        raise SystemExit("Cleaned JSON contains no records.")

    counts = {
        "works_created": 0,
        "works_updated": 0,
        "tags_linked": 0,
        "credits_added": 0,
        "reviews_added": 0,
    }

    with engine.begin() as connection:
        for record in records:
            release_date = record.get("release_date")
            if release_date:
                release_date = date.fromisoformat(release_date)

            work_values = {
                "kind": record["kind"],
                "title": record["title"],
                "original_title": record.get("original_title"),
                "release_date": release_date,
                "release_year": record.get("release_year"),
                "summary": record.get("summary"),
                "douban_url": record["douban_url"],
                "source_rating": record.get("source_rating"),
                "source_rating_count": record.get("source_rating_count"),
            }

            work_id = connection.execute(
                text("SELECT id FROM works WHERE douban_url = :url"),
                {"url": record["douban_url"]},
            ).scalar_one_or_none()

            if work_id is None:
                work_id = connection.execute(
                    text(
                        "INSERT INTO works ("
                        "kind, title, original_title, release_date, "
                        "release_year, summary, douban_url, source_rating, "
                        "source_rating_count"
                        ") VALUES ("
                        ":kind, :title, :original_title, :release_date, "
                        ":release_year, :summary, :douban_url, :source_rating, "
                        ":source_rating_count"
                        ") RETURNING id"
                    ),
                    work_values,
                ).scalar_one()
                counts["works_created"] += 1
            else:
                connection.execute(
                    text(
                        "UPDATE works SET "
                        "kind = :kind, title = :title, "
                        "original_title = :original_title, "
                        "release_date = :release_date, "
                        "release_year = :release_year, summary = :summary, "
                        "source_rating = :source_rating, "
                        "source_rating_count = :source_rating_count, "
                        "updated_at = now() "
                        "WHERE id = :work_id"
                    ),
                    {**work_values, "work_id": work_id},
                )
                counts["works_updated"] += 1

            for tag_name in record.get("tags", []):
                tag_id = connection.execute(
                    text("SELECT id FROM tags WHERE lower(name) = lower(:name)"),
                    {"name": tag_name},
                ).scalar_one_or_none()

                if tag_id is None:
                    tag_id = connection.execute(
                        text("INSERT INTO tags (name) VALUES (:name) RETURNING id"),
                        {"name": tag_name},
                    ).scalar_one()

                result = connection.execute(
                    text(
                        "INSERT INTO work_tags (work_id, tag_id) "
                        "VALUES (:work_id, :tag_id) "
                        "ON CONFLICT (work_id, tag_id) DO NOTHING"
                    ),
                    {"work_id": work_id, "tag_id": tag_id},
                )
                counts["tags_linked"] += result.rowcount

            for credit in record.get("credits", []):
                result = connection.execute(
                    text(
                        "INSERT INTO work_credits "
                        "(work_id, person_name, role) "
                        "VALUES (:work_id, :person_name, :role) "
                        "ON CONFLICT ON CONSTRAINT "
                        "uq_work_credits_person_role DO NOTHING"
                    ),
                    {
                        "work_id": work_id,
                        "person_name": credit["person_name"],
                        "role": credit["role"],
                    },
                )
                counts["credits_added"] += result.rowcount

            for review in record.get("sample_reviews", []):
                content = review["content"]
                source_key = hashlib.sha256(
                    f"{record['douban_id']}\x1f{content}".encode("utf-8")
                ).hexdigest()

                result = connection.execute(
                    text(
                        "INSERT INTO reviews "
                        "(user_id, work_id, content, source_name, "
                        "source_url, source_key) "
                        "VALUES (NULL, :work_id, :content, :source_name, "
                        ":source_url, :source_key) "
                        "ON CONFLICT (source_key) "
                        "WHERE source_key IS NOT NULL DO NOTHING"
                    ),
                    {
                        "work_id": work_id,
                        "content": content,
                        "source_name": "Douban public page",
                        "source_url": record["douban_url"],
                        "source_key": source_key,
                    },
                )
                counts["reviews_added"] += result.rowcount

    for name, value in counts.items():
        print(f"{name}: {value}")


if __name__ == "__main__":
    try:
        import_data()
    finally:
        engine.dispose()