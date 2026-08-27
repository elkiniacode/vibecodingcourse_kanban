# Flowboard

## Prerequisites

Docker Desktop or Docker Engine with Compose.

## Run

- Windows: `scripts\start.ps1` and `scripts\stop.ps1`
- macOS/Linux: `./scripts/start.sh` and `./scripts/stop.sh`

Open http://localhost:8000. Sign-in credentials will be enabled in Part 4: `user` / `password`.

## Tests

- Backend: `cd backend && uv run pytest`
- Frontend: `cd frontend && npm test && npm run typecheck && npm run lint && npm run build`
- Static integration: `cd frontend && npm run test:integration`
- Browser, with Docker running: `cd frontend && npm run test:e2e`
