"""Community acceptance against PostgreSQL; every database fixture rolls back."""
from pathlib import Path
import runpy

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from test_personal_records import account


ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("target,payload", [
    ("list", {"name": None}), ("list", {"name": "   "}),
    ("list", {"name": ""}), ("list", {}),
    ("item", {"position": None}), ("item", {"position": -1}),
    ("item", {"position": 1.5}), ("item", {}),
])
def test_list_invalid_updates_are_422_and_preserve_data(database, target, payload):
    db, works, _ = database
    headers = account(db)
    with TestClient(app, raise_server_exceptions=False) as client:
        created = client.post('/api/v1/lists', headers=headers, json={"name": "original"}).json()
        path = f"/api/v1/lists/{created['id']}"
        client.post(path + '/items', headers=headers, json={"work_id": works[0], "position": 2})
        update_path = path if target == 'list' else path + f'/items/{works[0]}'
        assert client.patch(update_path, headers=headers, json=payload).status_code == 422
        current = client.get(path, headers=headers).json()
        assert current['name'] == 'original' and current['items'][0]['position'] == 2


def test_duplicate_list_rename_returns_conflict_and_recovers(database):
    db, _, _ = database
    headers = account(db)
    with TestClient(app, raise_server_exceptions=False) as client:
        first = client.post('/api/v1/lists', headers=headers, json={"name": "first"}).json()['id']
        client.post('/api/v1/lists', headers=headers, json={"name": "second"})
        path = f'/api/v1/lists/{first}'
        assert client.patch(path, headers=headers, json={"name": "second"}).status_code == 409
        assert client.get(path, headers=headers).json()['name'] == 'first'
        result = client.patch(path, headers=headers, json={"description": "after conflict"})
        assert result.status_code == 200 and result.json()['description'] == 'after conflict'


def test_two_user_list_lifecycle_and_ownership(database):
    db, works, _ = database
    own, other = account(db), account(db)
    with TestClient(app) as client:
        owner = client.get('/api/v1/auth/me', headers=own).json()['id']
        created = client.post('/api/v1/lists', headers=own, json={"name": "collection", "description": "intro"})
        assert created.status_code == 201 and created.json()['created_at']
        path = f"/api/v1/lists/{created.json()['id']}"
        for work, position in zip(works, (2, 1)):
            assert client.post(path+'/items', headers=own, json={"work_id": work, "recommendation": "read", "position": position}).status_code == 201
        assert client.post(path+'/items', headers=own, json={"work_id": works[0]}).status_code == 409
        assert client.post(path+'/items', headers=own, json={"work_id": 999999}).status_code == 404
        for method, suffix, payload in (
            ('patch', '', {"name": "stolen"}), ('delete', '', None),
            ('post', '/items', {"work_id": works[0]}),
            ('patch', f'/items/{works[0]}', {"position": 0}),
            ('delete', f'/items/{works[0]}', None),
        ):
            response = client.request(method, path+suffix, headers=other, **({"json": payload} if payload is not None else {}))
            assert response.status_code == 404
        assert client.get('/api/v1/me/lists', headers=other).json() == []
        public = client.get(f'/api/v1/users/{owner}/lists')
        assert public.status_code == 200
        assert [item['work_id'] for item in public.json()[0]['items']] == works[::-1]
        changed = client.patch(path+f'/items/{works[0]}', headers=own, json={"position": 0, "recommendation": None})
        assert changed.status_code == 200 and changed.json()['recommendation'] is None
        assert client.patch(path, headers=own, json={"name": "renamed", "description": None}).status_code == 200
        assert client.delete(path+f'/items/{works[0]}', headers=own).status_code == 204
        assert client.delete(path+f'/items/{works[0]}', headers=own).status_code == 404
        assert client.delete(path, headers=own).status_code == 204
        assert client.get(f'/api/v1/users/{owner}/lists').json() == []
        assert db.execute(text('SELECT count(*) FROM list_items')).scalar_one() == 0


def test_like_state_survives_reopening_and_is_viewer_specific(database):
    db, works, _ = database
    author, viewer, stranger = account(db), account(db), account(db)
    with TestClient(app) as client:
        review = client.post(f'/api/v1/works/{works[0]}/reviews', headers=author, json={"content": "a review"}).json()['id']
        like = f'/api/v1/reviews/{review}/like'
        detail = f'/api/v1/works/{works[0]}'
        assert client.post(like).status_code == 401
        for _ in range(2):
            assert client.post(like, headers=viewer).json()['like_count'] == 1
        for _ in range(2):
            row = client.get(detail, headers=viewer).json()['reviews'][0]
            assert row['liked_by_me'] is True and row['likes_count'] == 1
        for headers in ({}, stranger, {"Authorization": "Bearer invalid"}):
            result = client.get(detail, headers=headers)
            assert result.status_code == 200 and result.json()['reviews'][0]['liked_by_me'] is False
        assert client.delete(like, headers=viewer).json()['like_count'] == 0
        assert client.get(detail, headers=viewer).json()['reviews'][0]['liked_by_me'] is False
        assert client.delete(like, headers=viewer).json()['like_count'] == 0


def test_followers_feed_and_unfollow_full_cycle(database):
    db, works, _ = database
    viewer, author = account(db), account(db)
    with TestClient(app) as client:
        viewer_id = client.get('/api/v1/auth/me', headers=viewer).json()['id']
        author_id = client.get('/api/v1/auth/me', headers=author).json()['id']
        assert client.post(f'/api/v1/users/{viewer_id}/follow', headers=viewer).status_code == 400
        assert client.post('/api/v1/users/999999/follow', headers=viewer).status_code == 404
        follow = f'/api/v1/users/{author_id}/follow'
        assert client.post(follow).status_code == 401
        for _ in range(2):
            assert client.post(follow, headers=viewer).json()['follower_count'] == 1
        assert client.get('/api/v1/me/following', headers=viewer).json()[0]['id'] == author_id
        assert client.get(f'/api/v1/users/{author_id}/followers', headers=author).json()[0]['id'] == viewer_id
        client.put(f'/api/v1/works/{works[0]}/rating', headers=author, json={"score": 5})
        client.post(f'/api/v1/works/{works[1]}/reviews', headers=author, json={"content": "feed text"})
        feed = client.get('/api/v1/me/feed', headers=viewer).json()['items']
        assert {item['activity_type'] for item in feed} == {'review', 'rating'}
        assert all(item['user_id'] == author_id for item in feed)
        assert client.get('/api/v1/me/feed', headers=author).json()['items'] == []
        first = client.get('/api/v1/me/feed?limit=1', headers=viewer).json()['items']
        second = client.get('/api/v1/me/feed?limit=1&offset=1', headers=viewer).json()['items']
        assert len(first) == len(second) == 1 and first != second
        assert client.delete(follow, headers=viewer).json()['follower_count'] == 0
        assert client.get('/api/v1/me/feed', headers=viewer).json()['items'] == []
        assert client.get(f'/api/v1/users/{author_id}/followers', headers=author).json() == []


def test_search_tags_and_multi_work_rankings(database):
    db, works, _ = database
    first, second = account(db), account(db)
    tag = db.execute(text("INSERT INTO tags (name) VALUES ('Drama') RETURNING id")).scalar_one()
    db.execute(text('INSERT INTO work_tags (work_id, tag_id) VALUES (:work, :tag)'), {"work": works[0], "tag": tag})
    db.execute(text('UPDATE works SET source_rating = 9.7 WHERE id=:work'), {"work": works[0]})
    db.commit()
    with TestClient(app) as client:
        assert [row['id'] for row in client.get('/api/v1/works?q=test A&tag=drama').json()] == works[:1]
        assert client.get('/api/v1/works?tag=unknown').json() == []
        for headers, work, score in ((first, works[0], 3), (first, works[1], 5), (second, works[1], 3)):
            assert client.put(f'/api/v1/works/{work}/rating', headers=headers, json={"score": score}).status_code == 200
        ranking = '/api/v1/works/rankings/top-rated'
        rows = client.get(ranking).json()
        assert [row['id'] for row in rows] == works[::-1]
        assert [row['average_score'] for row in rows] == [4, 3]
        assert client.get(ranking+'?min_ratings=2').json()[0]['id'] == works[1]
        assert len(client.get(ranking+'?min_ratings=2').json()) == 1
        client.put(f'/api/v1/works/{works[0]}/rating', headers=first, json={"score": 5})
        assert client.get(ranking).json()[0]['id'] == works[0]
        client.delete(f'/api/v1/works/{works[0]}/rating', headers=first)
        assert [row['id'] for row in client.get(ranking).json()] == works[1:]
        detail = client.get(f'/api/v1/works/{works[0]}').json()
        assert detail['source_rating'] == 9.7 and detail['average_score'] is None


@pytest.mark.parametrize('attribute', ['rel', 'property'])
def test_online_and_saved_parsers_agree_on_directors(tmp_path, attribute):
    scraper = runpy.run_path(str(ROOT/'scripts/scrape_douban.py'))
    saved = runpy.run_path(str(ROOT/'scripts/parse_saved_douban.py'))
    html = f'''<h1><span property="v:itemreviewed">Sample Movie</span><span class="year">(1994)</span></h1>
    <div id="info"><a {attribute}="v:directedBy">Director One</a><a {attribute}="v:directedBy">Director Two</a></div>
    <span property="v:initialReleaseDate">1994-09-10</span><span property="v:genre">Drama</span>
    <div property="v:summary">Synopsis</div><strong property="v:average">9.7</strong>
    <span property="v:votes">100</span><div class="comment-item"><span class="short">Review</span></div>'''
    page = tmp_path/'1292052.html'
    page.write_text(html, encoding='utf-8')
    with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, text=html))) as client:
        online = scraper['scrape_subject'](client, '1292052')
    local = saved['parse_page'](page)
    assert [item['person_name'] for item in online['credits']] == ['Director One', 'Director Two']
    assert online == {key: value for key, value in local.items() if key != 'source_file'}
