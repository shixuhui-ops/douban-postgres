import os
import sys
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ["DEBUG"] = "false"

from app.db.session import engine, get_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture
def database():
    # Each test builds the submitted schema in a private, rolled-back namespace.
    with engine.connect() as connection:
        transaction = connection.begin()
        schema = "audit_" + uuid4().hex
        connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
        connection.exec_driver_sql(f'SET LOCAL search_path TO "{schema}"')
        ddl = (ROOT / "sql/schema.sql").read_text(encoding="utf-8").strip()
        connection.exec_driver_sql(ddl.removeprefix("BEGIN;").removesuffix("COMMIT;"))
        db = Session(bind=connection, join_transaction_mode="create_savepoint")
        work_ids = [db.execute(text(
            "INSERT INTO works (kind, title, summary) VALUES ('movie', :title, 'test synopsis') RETURNING id"
        ), {"title": title}).scalar_one() for title in ("Record test A", "Record test B")]
        db.commit()

        def override_db():
            yield db

        app.dependency_overrides[get_db] = override_db
        try:
            yield db, work_ids, connection
        finally:
            app.dependency_overrides.pop(get_db, None)
            db.close()
            transaction.rollback()
