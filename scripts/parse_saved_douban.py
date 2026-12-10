from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup


PROJECT_ROOT = Path(__file__).resolve().parents[1]
HTML_DIR = PROJECT_ROOT / "data" / "raw" / "html"
OUTPUT_FILE = PROJECT_ROOT / "data" / "raw" / "douban_movies.json"


def clean_text(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", value).strip()


def text_for(soup: BeautifulSoup, selector: str) -> str:
    element = soup.select_one(selector)
    return clean_text(element.get_text(" ", strip=True)) if element else ""


def parse_page(path: Path) -> dict:
    subject_id = path.stem
    url = f"https://movie.douban.com/subject/{subject_id}/"
    html = path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(html, "html.parser")

    title = text_for(soup, 'h1 span[property="v:itemreviewed"]')
    if not title:
        page_title = soup.title.get_text(" ", strip=True) if soup.title else ""
        raise ValueError(f"movie title not found; page title: {page_title!r}")

    release_text = text_for(soup, 'span[property="v:initialReleaseDate"]')
    year_text = text_for(soup, "h1 span.year") or release_text

    date_match = re.search(r"\d{4}-\d{2}-\d{2}", release_text)
    year_match = re.search(r"\d{4}", year_text)

    summary = text_for(soup, '#link-report span[property="v:summary"]')
    rating_text = text_for(soup, 'strong[property="v:average"]')
    votes_text = text_for(soup, 'span[property="v:votes"]')

    info = soup.select_one("#info")
    directors = []
    if info:
            directors = [
            clean_text(element.get_text(" ", strip=True))
            for element in info.select(
                '[rel="v:directedBy"], [property="v:directedBy"]'
            )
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
            for name in dict.fromkeys(directors)
            if name
        ],
        "sample_reviews": reviews,
        "source_file": path.name,
    }


def main() -> None:
    pages = sorted(HTML_DIR.glob("*.html"))
    if not pages:
        raise SystemExit(f"No saved HTML pages found in {HTML_DIR}")

    records = []
    for page in pages:
        try:
            record = parse_page(page)
            records.append(record)
            print(
                f"OK {record['douban_id']}: {record['title']} "
                f"(tags={len(record['tags'])}, "
                f"reviews={len(record['sample_reviews'])})"
            )
        except ValueError as exc:
            print(f"SKIP {page.name}: {exc}")

    if not records:
        raise SystemExit("No movie records could be parsed.")

    payload = {
        "source": "Douban public movie pages saved from a browser",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "record_count": len(records),
        "records": records,
    }

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Saved {len(records)} records to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()