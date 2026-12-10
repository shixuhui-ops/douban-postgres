import sys
from pathlib import Path

from sqlalchemy import text

project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root / "backend"))

from app.db.session import engine  # noqa: E402


with engine.connect() as connection:
    for table_name in ("works", "tags", "work_tags", "work_credits", "reviews"):
        count = connection.execute(
            text(f"SELECT count(*) FROM {table_name}")
        ).scalar_one()
        print(f"{table_name}: {count}")

    titles = connection.execute(
        text("SELECT title FROM works ORDER BY id")
    ).scalars().all()
    print("titles:", [ascii(title) for title in titles])