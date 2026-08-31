# Flowboard

## Prerequisites

Docker Desktop or Docker Engine with Compose.

## Run

- Windows: `scripts\start.ps1` and `scripts\stop.ps1`
- macOS/Linux: `./scripts/start.sh` and `./scripts/stop.sh`

Open http://localhost:8000 and sign in with `user` / `password`.
Use **Ask AI** to open the board assistant. It can create, edit, move, and reorder cards; it cannot delete them.

## Tests

- Backend: `cd backend && uv run pytest`
- AI live check with configured fallback (uses the root `.env` and incurs one model call): `cd backend && uv run python -m app.check_ai`
- One-provider checks: append `openai` or `anthropic` to the live-check command.
- Structured chat live check on a disposable database (two model calls): `cd backend && uv run python -m app.check_chat`; append `openai` or `anthropic` to test one provider without fallback.
- Frontend: `cd frontend && npm test && npm run typecheck && npm run lint && npm run build`
- Static integration: `cd frontend && npm run test:integration`
- Browser, with Docker running: `cd frontend && npm run test:e2e`

For chat failures, check `docker compose logs -f app`. Provider errors are sanitized; keys and message content are not logged.
