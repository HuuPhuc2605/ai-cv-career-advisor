"""Opt-in local SQL + real Gemini smoke, synthetic questions only; no cloud DDL.

Requires isolated schema prepared by integration pytest, ADVISOR_TEST_DSN, service .env.
This measures TestClient + SQL + Gemini, excluding browser/Gateway/JWT network costs.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import time
import statistics
from urllib.parse import urlparse
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from app.main import create_app
from app.pipeline import GeminiClient


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--jobs', type=int, choices=range(1, 11), default=1)
    args = parser.parse_args()
    dsn = os.environ['ADVISOR_TEST_DSN']
    target = urlparse(dsn)
    if target.hostname not in ('127.0.0.1', 'localhost') or target.path != '/advisor_test':
        raise ValueError('Dedicated local advisor_test DB required')
    config = dotenv_values(Path(__file__).resolve().parents[1] / '.env')
    user = 'advisor-synthetic-' + uuid4().hex

    class SqlStore:
        def rpc(self, name, **kwargs):
            if name != 'advisor_operation':
                raise ValueError('Only local Advisor RPC allowed')
            with psycopg.connect(dsn, autocommit=True) as db:
                return db.execute('SELECT advisor_operation(%s,%s,%s)', (
                    kwargs['p_user_id'], kwargs['p_action'], Jsonb(kwargs['p_args']))).fetchone()[0]

    llm = GeminiClient(config['GEMINI_API_KEY'], config['ADVISOR_MODEL'])
    store = SqlStore()
    ids = []
    results = []
    with TestClient(create_app(store, llm, lambda: user)) as client:
        def run(index):
            sid = str(uuid4())
            ids.append(sid)
            client.post('/chat/sessions', json={'id': sid, 'title': 'Synthetic backend advice'}).raise_for_status()
            start = time.perf_counter()
            response = client.post(f'/chat/sessions/{sid}/messages', json={
                'requestId': str(uuid4()), 'language': 'vi' if index % 2 == 0 else 'en',
                'question': 'I am an IT student targeting backend internships. Suggest two concrete practice steps; do not invent my experience.'})
            return {'status': response.status_code, 'seconds': round(time.perf_counter() - start, 3),
                    'completed': response.status_code == 200 and response.json().get('state') == 'COMPLETED'}
        try:
            with ThreadPoolExecutor(max_workers=args.jobs) as pool:
                results = list(pool.map(run, range(args.jobs)))
        finally:
            for sid in ids:
                store.rpc('advisor_operation', p_user_id=user, p_action='delete', p_args={'sessionId': sid})
    times = sorted(row['seconds'] for row in results)
    report = {'scope': 'local SQL + FastAPI TestClient + real Gemini; excludes Gateway/JWT/browser',
              'jobs': args.jobs, 'success': sum(row['completed'] for row in results),
              'p50Seconds': round(statistics.median(times), 3), 'p95Seconds': times[min(len(times)-1, int(len(times)*.95))],
              'humanReviewed': False, 'results': results}
    root = Path(__file__).resolve().parents[3]
    output = root / '.local/advisor/local-live-verification.json'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
