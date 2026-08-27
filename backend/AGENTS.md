# Backend guide

`app/main.py` creates the FastAPI application, exposes the health route, registers authentication, and mounts static files after API routes. `app/auth.py` implements the fixed MVP credentials and exposes the reusable `CurrentUser` dependency. Identity is stored in a signed `flowboard_session` cookie configured as HTTP-only and same-site. `app/config.py` reads runtime configuration from environment variables. Docker copies the exported Next.js site into `backend/static` in the final image; the checked-in `static/index.html` remains only a local fallback when no export is supplied.

Run tests from this directory with `uv run pytest`. Run locally with `uv run python -m app`. Static files are read from `STATIC_DIR`, which defaults to `backend/static`; Docker populates that directory from the Next.js export.

Keep all API routes under `/api/*`, derive authenticated identity with `CurrentUser`, and register API routers before the root static mount. Apart from health and login, API endpoints must require `CurrentUser`. Never return or log secrets.
