from unittest.mock import patch
import requests
from app import create_app


def client():
    return create_app({'TESTING': True}).test_client()


def test_live_and_validation():
    c = client()
    assert c.get('/health/live').status_code == 200
    assert c.get('/api/search?q= ').status_code == 400
    assert c.post('/api/cards', json={'page_id': True, 'title': 'x'}).status_code == 400
    assert c.post('/api/cards', json={'page_id': 1, 'title': 'x', 'article_url': 'https://evil.example/'}).status_code == 400
    assert b'wiki_master_http_requests_total' in c.get('/metrics').data


def test_search_maps_mediawiki():
    class Response:
        def raise_for_status(self): pass
        def json(self):
            return {'query': {'pages': [{'pageid': 42, 'title': 'Python', 'description': 'langage', 'fullurl': 'https://fr.wikipedia.org/wiki/Python', 'index': 1}]}}
    with patch('app.requests.get', return_value=Response()) as get:
        result = client().get('/api/search?q=python')
    assert result.status_code == 200
    assert result.json[0]['page_id'] == 42
    assert get.call_args.kwargs['timeout'] == 8


def test_search_upstream_failure():
    with patch('app.requests.get', side_effect=requests.Timeout):
        assert client().get('/api/search?q=test').status_code == 502
