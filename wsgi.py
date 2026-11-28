"""WSGI entry point for production servers (gunicorn, uWSGI, Render, Fly).

The Flask development server is fine locally via ``python app.py``; hosting
platforms should point at ``wsgi:app`` instead.
"""

from __future__ import annotations

from app import app

# Gunicorn looks for a callable named ``app``; ``application`` is the
# conventional alias for other WSGI servers.
application = app

if __name__ == "__main__":  # pragma: no cover - manual smoke check
    app.run(host="0.0.0.0", port=8000, debug=False)
