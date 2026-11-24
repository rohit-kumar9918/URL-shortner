# URL Shortener (Flask + SQLite)

    python -m venv venv
    source venv/bin/activate        # Windows: venv\Scripts\activate
    pip install -r requirements.txt
    python run.py                   # http://127.0.0.1:5000
    pytest -v                       # run the tests

API
- POST /api/shorten   {"url": "...", "alias": "optional", "expires_in_days": 7}
- GET  /<code>        302 redirect to the original URL
- GET  /api/stats/<code>
- GET  /health
