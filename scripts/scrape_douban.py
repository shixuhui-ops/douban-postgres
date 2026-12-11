from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from bs4 import BeautifulSoup


PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_FILE = PROJECT_ROOT / "data" / "raw" / "douban_movies.json"

SUBJECT_IDS = (
    "1292052",
    "1291546",
    "1291561",
    "1292720",
    "1292001",
    "1291560",
    "1292063",
    "1292213",
)


def clean_text(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", value).strip()


def first_text(soup: BeautifulSoup, selector: str) -> str:
    element = soup.select_one(selector)
    return clean_text(element.get_text(" ", strip=True)) if element else ""


def scrape_subject(client: httpx.Client, subject_id: str) -> dict:
    url = f"https://movie.douban.com/subject/{subject_id}/"
    response = client.get(url)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    title = first_text(soup, 'h1 span[property="v:itemreviewed"]')
    if not title:
        raise ValueError("movie title was not found")

    release_text = first_text(soup, 'span[property="v:initialReleaseDate"]')
    date_match = re.search(r"\d{4}-\d{2}-\d{2}", release_text)
    year_match = re.search(r"\d{4}", release_text)

    summary = first_text(
        soup,
        '[property="v:summary"]',
    )

    rating_text = first_text(soup, 'strong[property="v:average"]')
    votes_text = first_text(soup, 'span[property="v:votes"]')

    info = soup.select_one("#info")
    directors = []
    if info:
        directors = [
            clean_text(element.get_text(" ", strip=True))
            for element in info.select('[rel="v:directedBy"], [property="v:directedBy"]')
            if clean_text(element.get_text(" ", strip=True))
        ]

    tags = [
        clean_text(element.get_text(" ", strip=True))
        for element in soup.select('span[property="v:genre"]')
    ]
    tags = list(dict.fromkeys(tag for tag in tags if tag))

    reviews = []
    for element in soup.select("div.comment-item span.short")[:3]:
        content = clean_text(element.get_text(" ", strip=True))
        if content:
            reviews.append({"content": content})

    try:
        source_rating = float(rating_text) if rating_text else None
    except ValueError:
        source_rating = None

    try:
        source_rating_count = int(votes_text.replace(",", "")) if votes_text else None
    except ValueError:
        source_rating_count = None

    return {
        "douban_id": subject_id,
        "douban_url": url,
        "kind": "movie",
        "title": title,
        "release_date": date_match.group(0) if date_match else None,
        "release_year": int(year_match.group(0)) if year_match else None,
        "summary": summary or None,
        "source_rating": source_rating,
        "source_rating_count": source_rating_count,
        "tags": tags,
        "credits": [
            {"person_name": name, "role": "director"}
            for name in directors
        ],
        "sample_reviews": reviews,
    }


def main() -> None:
    records = []
    headers = {
        "User-Agent": (
            "ECNU-PJ2-educational-project/1.0 "
            "(public metadata; low-rate requests)"
        ),
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.5",
    }

    with httpx.Client(
        headers=headers,
        follow_redirects=True,
        timeout=20.0,
    ) as client:
        for index, subject_id in enumerate(SUBJECT_IDS):
            if index:
                time.sleep(3)

            try:
                record = scrape_subject(client, subject_id)
                records.append(record)
                print(f"OK {subject_id}: {record['title']}")
            except (httpx.HTTPError, ValueError) as exc:
                print(f"SKIP {subject_id}: {type(exc).__name__}: {exc}")

    if not records:
        raise SystemExit(
            "No records were collected. The site may have blocked the "
            "request; try again later or check network access."
        )

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "source": "Douban public movie subject pages",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "record_count": len(records),
        "records": records,
    }
    OUTPUT_FILE.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"Saved {len(records)} records to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
