import json
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app


def test_vercel_rewrite_matches_local_api():
    root = Path(__file__).resolve().parents[1]
    config = json.loads((root/'static/vercel.json').read_text())
    assert config['rewrites'][0]['source'] == '/api/:path*'
    assert config['rewrites'][0]['destination'].startswith('https://')
    assert config['rewrites'][0]['destination'].endswith('/api/:path*')
    assert 'index.html' in [p.name for p in (root/'static').iterdir()]


def test_api_is_not_cacheable():
    client = TestClient(app)
    for route, status in [('/api/health', 200), ('/api/me', 401)]:
        response = client.get(route)
        assert response.status_code == status
        assert response.headers['cache-control'] == 'private, no-store'
