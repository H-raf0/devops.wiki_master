import os
import time
from urllib.parse import quote

import psycopg
import requests
from flask import Flask, jsonify, request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from psycopg.rows import dict_row

REQUESTS = Counter('wiki_master_http_requests_total', 'HTTP requests', ['method', 'endpoint', 'status'])
LATENCY = Histogram('wiki_master_http_request_duration_seconds', 'HTTP request duration', ['method', 'endpoint'])


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(DATABASE_URL=os.environ.get('DATABASE_URL', ''), WIKIPEDIA_API=os.environ.get('WIKIPEDIA_API', 'https://fr.wikipedia.org/w/api.php'))
    if config:
        app.config.update(config)

    def connect():
        return psycopg.connect(app.config['DATABASE_URL'], connect_timeout=3, row_factory=dict_row)

    def initialize():
        with connect() as conn:
            conn.execute('CREATE TABLE IF NOT EXISTS cards (page_id BIGINT PRIMARY KEY, title TEXT NOT NULL, description TEXT NOT NULL DEFAULT \'\', image_url TEXT, article_url TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW())')

    @app.before_request
    def start_timer():
        request.started_at = time.monotonic()

    @app.after_request
    def record(response):
        endpoint = request.url_rule.rule if request.url_rule else 'unmatched'
        REQUESTS.labels(request.method, endpoint, response.status_code).inc()
        LATENCY.labels(request.method, endpoint).observe(time.monotonic() - request.started_at)
        return response

    @app.errorhandler(psycopg.Error)
    def database_error(error):
        app.logger.exception('Database error')
        return jsonify(error='Base de données indisponible'), 503

    @app.get('/health/live')
    def live():
        return jsonify(status='live')

    @app.get('/health/ready')
    def ready():
        try:
            initialize()
            with connect() as conn:
                conn.execute('SELECT 1')
        except psycopg.Error:
            return jsonify(status='not ready'), 503
        return jsonify(status='ready')

    @app.get('/metrics')
    def metrics():
        return Response(generate_latest(), content_type=CONTENT_TYPE_LATEST)

    @app.get('/api/search')
    def search():
        query = request.args.get('q', '').strip()
        if not query or len(query) > 200:
            return jsonify(error='La recherche doit contenir entre 1 et 200 caractères'), 400
        try:
            response = requests.get(app.config['WIKIPEDIA_API'], params={'action': 'query', 'generator': 'search', 'gsrsearch': query, 'gsrlimit': 12, 'prop': 'pageimages|description|info', 'inprop': 'url', 'piprop': 'thumbnail', 'pithumbsize': 400, 'format': 'json', 'formatversion': 2}, headers={'User-Agent': 'WikiMasterMVP/1.0 (educational project; contact: local deployment)'}, timeout=8)
            response.raise_for_status()
            data = response.json()
            if 'error' in data:
                raise ValueError('MediaWiki API error')
            pages = data.get('query', {}).get('pages', [])
            cards = [{'page_id': p['pageid'], 'title': p['title'], 'description': p.get('description', ''), 'image_url': p.get('thumbnail', {}).get('source'), 'article_url': p.get('fullurl', 'https://fr.wikipedia.org/wiki/' + quote(p['title'].replace(' ', '_')))} for p in sorted(pages, key=lambda p: p.get('index', 0))]
            return jsonify(cards)
        except (requests.RequestException, ValueError, KeyError):
            app.logger.exception('MediaWiki search failed')
            return jsonify(error='Recherche Wikipédia indisponible'), 502

    @app.get('/api/cards')
    def list_cards():
        initialize()
        with connect() as conn:
            return jsonify(conn.execute('SELECT page_id, title, description, image_url, article_url FROM cards ORDER BY created_at DESC, page_id DESC').fetchall())

    @app.post('/api/cards')
    def add_card():
        card = request.get_json(silent=True)
        if not isinstance(card, dict) or type(card.get('page_id')) is not int or not 0 < card['page_id'] <= 9223372036854775807 or not isinstance(card.get('title'), str) or not 0 < len(card['title'].strip()) <= 500:
            return jsonify(error='Carte invalide'), 400
        if not isinstance(card.get('description', ''), str) or len(card.get('description', '')) > 2000 or not isinstance(card.get('article_url'), str) or not card['article_url'].startswith('https://fr.wikipedia.org/wiki/') or (card.get('image_url') is not None and (not isinstance(card['image_url'], str) or not card['image_url'].startswith(('https://upload.wikimedia.org/', 'https://thumb.wikimedia.org/')))):
            return jsonify(error='Carte invalide'), 400
        initialize()
        with connect() as conn:
            result = conn.execute('INSERT INTO cards (page_id, title, description, image_url, article_url) VALUES (%s, %s, %s, %s, %s) ON CONFLICT (page_id) DO NOTHING RETURNING page_id', (card['page_id'], card['title'].strip(), card.get('description', ''), card.get('image_url'), card['article_url'])).fetchone()
        return jsonify(added=bool(result)), 201 if result else 200

    @app.delete('/api/cards/<int:page_id>')
    def delete_card(page_id):
        initialize()
        with connect() as conn:
            deleted = conn.execute('DELETE FROM cards WHERE page_id = %s RETURNING page_id', (page_id,)).fetchone()
        return (jsonify(deleted=True), 200) if deleted else (jsonify(error='Carte introuvable'), 404)

    return app


app = create_app()
