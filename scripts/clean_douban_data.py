from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlparse


PROJECT_ROOT = Path(__file__).resolve().parents[1]
INPUT_FILE = PROJECT_ROOT / "data" / "raw" / "douban_movies.json"
OUTPUT_FILE = PROJECT_ROOT / "data" / "processed" / "douban_movies.cleaned.json"


def normalize_text(value: object) -> str:
    if not isinstance(value, str):
        return ""
    value = unicodedata.normalize("NFC", value)
    return re.sub(r"\s+", " ", value).strip()


def split_title(value: object) -> tuple[str, str | None]:
    title_text = normalize_text(value)
    parts = title_text.split(maxsplit=1)
    if len(parts) == 2:
        return parts[0], parts[1]
    return title_text, None


def clean_record(record: dict) -> dict:
    subject_id = normalize_text(record.get("douban_id"))
    url = normalize_text(record.get("douban_url"))
    parsed_url = urlparse(url)

    if not subject_id.isdigit():
        raise ValueError("invalid Douban subject id")
    if parsed_url.hostname != "movie.douban.com":
        raise ValueError("unexpected source URL")
    if f"/subject/{subject_id}/" not in parsed_url.path:
        raise ValueError("subject id does not match source URL")

    title, original_title = split_title(record.get("title"))
    if not title:
        raise ValueError("empty title")

    tags = []
    seen_tags = set()
    for value in record.get("tags", []):
        tag = normalize_text(value)
        key = tag.casefold()
        if tag and key not in seen_tags:
            tags.append(tag)
            seen_tags.add(key)

    credits = []
    seen_credits = set()
    for credit in record.get("credits", []):
        name = normalize_text(credit.get("person_name"))
        role = normalize_text(credit.get("role"))
        key = (name.casefold(), role)
        if name and role and key not in seen_credits:
            credits.append({"person_name": name, "role": role})
            seen_credits.add(key)

    reviews = []
    seen_reviews = set()
    for review in record.get("sample_reviews", []):
        content = normalize_text(review.get("content"))
        if content and content not in seen_reviews:
            reviews.append({"content": content})
            seen_reviews.add(content)
        if len(reviews) == 3:
            break

    rating = record.get("source_rating")
    if rating is not None:
        rating = float(rating)
        if not 0 <= rating <= 10:
            raise ValueError("source rating is outside 0..10")

    rating_count = record.get("source_rating_count")
    if rating_count is not None:
        rating_count = int(rating_count)
        if rating_count < 0:
            raise ValueError("source rating count cannot be negative")

    release_year = record.get("release_year")
    if release_year is not None:
        release_year = int(release_year)
        if not 1800 <= release_year <= 2200:
            raise ValueError("release year is outside 1800..2200")

    return {
        "douban_id": subject_id,
        "douban_url": url,
        "kind": "movie",
        "title": title,
        "original_title": original_title,
        "release_date": record.get("release_date"),
        "release_year": release_year,
        "summary": normalize_text(record.get("summary")) or None,
        "source_rating": rating,
        "source_rating_count": rating_count,
        "tags": tags,
        "credits": credits,
        "sample_reviews": reviews,
        "source_file": normalize_text(record.get("source_file")),
    }


def main() -> None:
    source = json.loads(INPUT_FILE.read_text(encoding="utf-8"))
    records = source.get("records", [])
    if not records:
        raise SystemExit("Input JSON contains no records.")

    cleaned = []
    seen_ids = set()

    for record in records:
        item = clean_record(record)
        if item["douban_id"] in seen_ids:
            raise SystemExit(f"Duplicate Douban id: {item['douban_id']}")
        seen_ids.add(item["douban_id"])
        cleaned.append(item)

    payload = {
        "source": source.get("source", "Douban public movie pages"),
        "cleaned_at": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc
        ).isoformat(),
        "record_count": len(cleaned),
        "records": cleaned,
    }

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    review_count = sum(len(item["sample_reviews"]) for item in cleaned)
    print(
        f"Cleaned {len(cleaned)} movies and {review_count} sample reviews."
    )
    print(f"Saved to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()