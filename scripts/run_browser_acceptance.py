"""Run real-browser acceptance in a temporary PostgreSQL schema, then remove it."""
import argparse
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import threading
import time
from uuid import uuid4

import uvicorn
from sqlalchemy import create_engine
from sqlalchemy.orm import Session


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
os.environ['DEBUG'] = 'false'

from app.db.session import engine, get_db  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--playwright-module', help='Optional path to an existing playwright-core installation')
    args = parser.parse_args()
    # Resolve browser tooling before creating any database objects.
    subprocess.run(['node', '-e', "require(process.argv[1] || 'playwright-core')", args.playwright_module or ''], check=True)
    schema = 'browser_audit_' + uuid4().hex
    if not re.fullmatch(r'browser_audit_[0-9a-f]{32}', schema):
        raise RuntimeError('Invalid test schema')
    isolated = create_engine(get_settings().database_url, connect_args={'options': f'-csearch_path={schema}'})
    server = None
    thread = None
    sock = None
    created = False
    previous_override = app.dependency_overrides.get(get_db)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
        created = True
        with isolated.begin() as connection:
            ddl = (ROOT/'sql/schema.sql').read_text(encoding='utf-8').strip()
            connection.exec_driver_sql(ddl.removeprefix('BEGIN;').removesuffix('COMMIT;'))
            connection.exec_driver_sql("INSERT INTO works (kind, title, summary, source_rating, source_rating_count) VALUES ('movie', 'Browser Movie A', 'Browser test synopsis', 9.7, 100), ('movie', 'Browser Movie B', 'Another synopsis', 8.8, 50)")

        def browser_db():
            with Session(isolated) as session:
                yield session

        app.dependency_overrides[get_db] = browser_db
        sock = socket.socket()
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, log_level='warning'))
        thread = threading.Thread(target=server.run, kwargs={'sockets': [sock]}, daemon=True)
        thread.start()
        deadline = time.monotonic()+10
        while not server.started:
            if not thread.is_alive() or time.monotonic() > deadline:
                raise RuntimeError('Temporary API server failed to start')
            time.sleep(0.05)
        subprocess.run(['node', str(ROOT/'tests/browser-acceptance.cjs'), f'http://127.0.0.1:{port}', args.playwright_module or ''], check=True, timeout=120, cwd=ROOT)
    finally:
        if server:
            server.should_exit = True
        if thread:
            thread.join(timeout=10)
            if thread.is_alive():
                server.force_exit = True
                thread.join(timeout=5)
        if sock:
            sock.close()
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override
        isolated.dispose()
        if created:
            # Only the exact random schema created above is removed.
            with engine.begin() as connection:
                connection.exec_driver_sql(f'DROP SCHEMA "{schema}" CASCADE')
            print('Temporary browser schema removed; existing business data unchanged.')
        engine.dispose()


if __name__ == '__main__':
    main()
