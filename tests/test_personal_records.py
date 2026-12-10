import json
import runpy
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core.security import create_access_token
from app.main import app


ROOT = Path(__file__).resolve().parents[1]


def account(db):
    user_id = db.execute(text(
        "INSERT INTO users (username, nickname, password_hash) VALUES (:name, 'Audit', 'unused') RETURNING id"
    ), {"name": "audit_" + uuid4().hex[:20]}).scalar_one()
    db.commit()
    return {"Authorization": "Bearer " + create_access_token(user_id)}


@pytest.mark.parametrize("kind", ["statuses", "ratings", "reviews"])
def test_records_require_authentication(database, kind):
    with TestClient(app) as client:
        assert client.get(f"/api/v1/me/{kind}").status_code == 401


@pytest.mark.parametrize("kind", ["statuses", "ratings", "reviews"])
@pytest.mark.parametrize("query", ["limit=0", "limit=101", "offset=-1"])
def test_record_pagination_validation(database, kind, query):
    db, _, _ = database
    with TestClient(app) as client:
        assert client.get(f"/api/v1/me/{kind}?{query}", headers=account(db)).status_code == 422


def test_own_records_and_pagination(database):
    db, works, _ = database
    own, other = account(db), account(db)
    with TestClient(app) as client:
        for work_id in works:
            assert client.put(f"/api/v1/works/{work_id}/rating", headers=own, json={"score": 4}).status_code == 200
            assert client.post(f"/api/v1/works/{work_id}/reviews", headers=own, json={"content": "my record"}).status_code == 201
            assert client.put(f"/api/v1/works/{work_id}/status", headers=own, json={"status": "done"}).status_code == 200
        for kind in ("ratings", "reviews", "statuses"):
            rows = client.get(f"/api/v1/me/{kind}", headers=own).json()
            assert {row["work_id"] for row in rows} == set(works)
            assert all(row["title"].startswith("Record test") and row["kind"] == "movie" for row in rows)
            assert client.get(f"/api/v1/me/{kind}", headers=other).json() == []
            first = client.get(f"/api/v1/me/{kind}?limit=1", headers=own).json()
            second = client.get(f"/api/v1/me/{kind}?limit=1&offset=1", headers=own).json()
            assert len(first) == len(second) == 1
            assert first[0]["work_id"] != second[0]["work_id"]
            assert client.get(f"/api/v1/me/{kind}?offset=99", headers=own).json() == []


def test_record_edit_delete_and_owner_isolation(database):
    db, works, _ = database
    own, other = account(db), account(db)
    work = works[0]
    with TestClient(app) as client:
        assert client.put(f"/api/v1/works/{work}/rating", headers=own, json={"score": 5}).status_code == 200
        assert client.put(f"/api/v1/works/{work}/rating", headers=own, json={"score": 3}).status_code == 200
        assert client.get("/api/v1/me/ratings", headers=own).json()[0]["score"] == 3
        assert client.delete(f"/api/v1/works/{work}/rating", headers=other).status_code == 404
        review = client.post(f"/api/v1/works/{work}/reviews", headers=own, json={"content": "before"}).json()
        path = f"/api/v1/reviews/{review['id']}"
        assert client.patch(path, headers=other, json={"content": "intrusion"}).status_code == 404
        assert client.delete(path, headers=other).status_code == 404
        assert client.patch(path, headers=own, json={"content": "after"}).status_code == 200
        assert client.get("/api/v1/me/reviews", headers=own).json()[0]["content"] == "after"
        assert client.delete(path, headers=own).status_code == 204
        assert client.delete(f"/api/v1/works/{work}/rating", headers=own).status_code == 204
        assert client.get("/api/v1/me/reviews", headers=own).json() == []
        assert client.get("/api/v1/me/ratings", headers=own).json() == []
        assert client.put(f"/api/v1/works/{work}/status", headers=own, json={"status": "wish"}).status_code == 200
        assert client.delete(f"/api/v1/works/{work}/status", headers=own).status_code == 204
        assert client.get("/api/v1/me/statuses", headers=own).json() == []


def test_live_rating_statistics(database):
    db, works, _ = database
    first, second = account(db), account(db)
    work = works[0]
    with TestClient(app) as client:
        for user, score in ((first, 5), (second, 3)):
            assert client.put(f"/api/v1/works/{work}/rating", headers=user, json={"score": score}).status_code == 200
        detail = client.get(f"/api/v1/works/{work}").json()
        assert (detail["average_score"], detail["rating_count"], detail["score_5_count"], detail["score_3_count"]) == (4, 2, 1, 1)
        client.put(f"/api/v1/works/{work}/rating", headers=first, json={"score": 1})
        detail = client.get(f"/api/v1/works/{work}").json()
        assert (detail["average_score"], detail["rating_count"], detail["score_1_count"], detail["score_5_count"]) == (2, 2, 1, 0)
        client.delete(f"/api/v1/works/{work}/rating", headers=first)
        client.delete(f"/api/v1/works/{work}/rating", headers=second)
        detail = client.get(f"/api/v1/works/{work}").json()
        assert detail["average_score"] is None and detail["rating_count"] == 0
        assert sum(detail[f"score_{i}_count"] for i in range(1, 6)) == 0


@pytest.mark.parametrize("source_key", [None, "bad", "A" * 64])
def test_source_review_requires_valid_key(database, source_key):
    db, works, _ = database
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.execute(text(
                "INSERT INTO reviews (work_id, content, source_name, source_url, source_key) "
                "VALUES (:work, 'source text', 'source', 'https://example.invalid/', :key)"
            ), {"work": works[0], "key": source_key})


def test_source_reviews_excluded_from_personal_records(database):
    db, works, _ = database
    db.execute(text(
        "INSERT INTO reviews (work_id, content, source_name, source_url, source_key) "
        "VALUES (:work, 'source text', 'source', 'https://example.invalid/', :key)"
    ), {"work": works[0], "key": "a" * 64})
    db.commit()
    with TestClient(app) as client:
        assert client.get("/api/v1/me/reviews", headers=account(db)).json() == []
        assert client.get(f"/api/v1/works/{works[0]}").json()["reviews"][0]["is_source"] is True


def test_registration_login_and_logout_token_requirement(database):
    name = "auth_" + uuid4().hex[:20]
    payload = {"username": name, "nickname": "Audit", "password": "TemporaryAuditPassword!"}
    with TestClient(app) as client:
        result = client.post("/api/v1/auth/register", json=payload)
        assert result.status_code == 201
        assert client.post("/api/v1/auth/register", json={**payload, "username": name.upper()}).status_code == 409
        login = client.post("/api/v1/auth/login", json={"username": name, "password": payload["password"]})
        assert login.status_code == 200
        headers = {"Authorization": "Bearer " + login.json()["access_token"]}
        assert client.get("/api/v1/auth/me", headers=headers).json()["username"] == name
        assert client.get("/api/v1/me/ratings").status_code == 401


@pytest.mark.parametrize("case, constraint", [
    ("score_low", "ck_ratings_score"),
    ("score_high", "ck_ratings_score"),
    ("duplicate_rating", "uq_ratings_user_work"),
    ("missing_work", "ratings_work_id_fkey"),
    ("username_case", "uq_users_username_lower"),
    ("duplicate_like", "review_likes_pkey"),
    ("duplicate_follow", "user_follows_pkey"),
    ("self_follow", "ck_user_follows_not_self"),
    ("duplicate_item", "list_items_pkey"),
    ("mixed_review_owner", "ck_reviews_owner_or_source"),
])
def test_database_constraints(database, case, constraint):
    db, works, _ = database
    account(db)
    account(db)
    users = db.execute(text("SELECT id FROM users ORDER BY id")).scalars().all()
    values = {"user": users[0], "other": users[1], "work": works[0], "second": works[1]}
    db.execute(text("INSERT INTO ratings (user_id, work_id, score) VALUES (:user, :work, 4)"), values)
    values["review"] = db.execute(text("INSERT INTO reviews (user_id, work_id, content) VALUES (:user, :work, 'test') RETURNING id"), values).scalar_one()
    values["list"] = db.execute(text("INSERT INTO lists (user_id, name) VALUES (:user, 'test list') RETURNING id"), values).scalar_one()
    db.execute(text("INSERT INTO list_items (list_id, work_id) VALUES (:list, :work)"), values)
    db.execute(text("INSERT INTO review_likes (user_id, review_id) VALUES (:other, :review)"), values)
    db.execute(text("INSERT INTO user_follows (follower_id, followed_id) VALUES (:user, :other)"), values)
    values["username"] = db.execute(text("SELECT upper(username) FROM users WHERE id=:user"), values).scalar_one()
    db.commit()
    statements = {
        "score_low": "INSERT INTO ratings (user_id, work_id, score) VALUES (:other, :second, 0)",
        "score_high": "INSERT INTO ratings (user_id, work_id, score) VALUES (:other, :second, 6)",
        "duplicate_rating": "INSERT INTO ratings (user_id, work_id, score) VALUES (:user, :work, 3)",
        "missing_work": "INSERT INTO ratings (user_id, work_id, score) VALUES (:other, 999999, 3)",
        "username_case": "INSERT INTO users (username, nickname, password_hash) VALUES (:username, 'x', 'unused')",
        "duplicate_like": "INSERT INTO review_likes (user_id, review_id) VALUES (:other, :review)",
        "duplicate_follow": "INSERT INTO user_follows (follower_id, followed_id) VALUES (:user, :other)",
        "self_follow": "INSERT INTO user_follows (follower_id, followed_id) VALUES (:other, :other)",
        "duplicate_item": "INSERT INTO list_items (list_id, work_id) VALUES (:list, :work)",
        "mixed_review_owner": "INSERT INTO reviews (user_id, work_id, content, source_name) VALUES (:other, :second, 'bad', 'source')",
    }
    with pytest.raises(IntegrityError) as error:
        with db.begin_nested():
            db.execute(text(statements[case]), values)
    assert error.value.orig.diag.constraint_name == constraint


def test_list_item_cascade(database):
    db, works, _ = database
    account(db)
    user = db.execute(text("SELECT id FROM users")).scalar_one()
    list_id = db.execute(text("INSERT INTO lists (user_id, name) VALUES (:user, 'cascade') RETURNING id"), {"user": user}).scalar_one()
    db.execute(text("INSERT INTO list_items (list_id, work_id) VALUES (:list, :work)"), {"list": list_id, "work": works[0]})
    db.execute(text("DELETE FROM lists WHERE id=:list"), {"list": list_id})
    assert db.execute(text("SELECT count(*) FROM list_items WHERE list_id=:list"), {"list": list_id}).scalar_one() == 0


def test_import_idempotency_and_complete_synopses(database):
    db, _, connection = database
    module = runpy.run_path(str(ROOT / "scripts/import_douban_data.py"))

    class TransactionBridge:
        @contextmanager
        def begin(self):
            yield connection

    importer = module["import_data"]
    importer.__globals__["engine"] = TransactionBridge()
    importer()
    importer()
    records = json.loads((ROOT / "data/processed/douban_movies.cleaned.json").read_text(encoding="utf-8"))["records"]
    assert len(records) == 5 and all(len(row["summary"] or "") > 150 for row in records)
    assert db.execute(text("SELECT count(*) FROM works WHERE douban_url IS NOT NULL")).scalar_one() == 5
    assert db.execute(text("SELECT count(*) FROM reviews WHERE user_id IS NULL")).scalar_one() == 15
    assert db.execute(text("SELECT count(*) FROM tags")).scalar_one() == 7
    assert db.execute(text("SELECT count(*) FROM work_tags")).scalar_one() == 12
    for row in records:
        summary = db.execute(text("SELECT summary FROM works WHERE douban_url = :url"), {"url": row["douban_url"]}).scalar_one()
        assert summary == row["summary"]
