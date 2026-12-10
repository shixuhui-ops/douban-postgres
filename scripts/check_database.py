import sys
from pathlib import Path

from sqlalchemy import text

project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root / "backend"))

from app.db.session import engine  # noqa: E402


with engine.connect() as connection:
    database_name = connection.execute(
        text("SELECT current_database()")
    ).scalar_one()

    table_count = connection.execute(
        text(
            "SELECT count(*) "
            "FROM pg_tables "
            "WHERE schemaname = :schema"
        ),
        {"schema": "public"},
    ).scalar_one()

    stats_view = connection.execute(
        text("SELECT to_regclass(:view_name)"),
        {"view_name": "public.work_rating_stats"},
    ).scalar_one()

print(f"database: {database_name}")
print(f"schema tables: {table_count}")
print(f"stats view: {stats_view}")