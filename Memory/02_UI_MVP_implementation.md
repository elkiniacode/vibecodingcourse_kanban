# UI MVP Implementation Memory

## Section outcome

Completed Part 3 of `docs/PLAN.md`: the existing Flowboard Next.js Kanban board is now a production static export served by FastAPI from the Docker container at `/`. The temporary Part 2 page is no longer used in Docker.

Part 4 authentication was not started. The board still uses in-memory dummy data and resets after a browser refresh.

## Product behavior preserved

- Exactly five fixed, horizontally arranged columns.
- Inline column renaming.
- Card creation with title and details.
- Empty card titles are rejected.
- Card deletion.
- Card reordering and cross-column movement with drag and drop.
- Live active-task count updates.
- Desktop and compact responsive layouts.
- Compact widths retain horizontal board scrolling.
- Existing labels, focus states, reduced-motion behavior, and required color scheme remain intact.

## Static frontend integration

- Enabled `output: "export"` in `frontend/next.config.ts`.
- `npm run build` now creates the deployable site in `frontend/out`.
- No Next.js server routes or Server Actions were added.
- FastAPI registers `/api/*` routes before mounting the static frontend at `/`.
- Added a Node 24 frontend-build stage to the root `Dockerfile`.
- The Docker build runs `npm ci`, creates the Next.js export, and copies only `frontend/out` into the final Python image.
- Node.js, frontend source, and frontend test tooling are absent from the runtime image.
- The final container runs one process: `python -m app`.
- Added `frontend/app/icon.svg` so the browser no longer requests a missing `/favicon.ico` and logs a console 404.
- Unknown static paths return HTTP `404` while `/api/health` continues to return `{"status":"ok"}`.

## Dependency policy

Replaced every floating `latest` declaration in `frontend/package.json` with an exact version and updated `package-lock.json`.

Main runtime versions:

- Next.js `16.3.3`
- React and React DOM `19.2.8`
- `@dnd-kit/core` `6.3.1`
- `@dnd-kit/sortable` `10.0.0`
- `@dnd-kit/utilities` `3.2.2`
- Lucide React `1.34.0`

Main test and development versions:

- TypeScript `6.0.3`
- ESLint `9.39.5`
- Vitest `4.1.11`
- jsdom `29.1.1`
- Playwright Test `1.62.1`

ESLint 10 and TypeScript 7 were available from npm but were not retained because Next.js `16.3.3` currently brings plugins whose peer ranges support ESLint through 9 and TypeScript below 6.1. The newest compatible releases were pinned instead of overriding broken peer constraints.

## Test implementation

### Vitest

- Limited Vitest to one worker in `frontend/vitest.config.ts`.
- Excluded `e2e/`, Next output, and Playwright output from Vitest discovery.
- Added empty-title form validation coverage.
- Added `frontend/components/KanbanBoard.drag.test.tsx`, which exercises the component drag-completion callback and verifies a cross-column move.
- Existing reducer tests continue to cover rename, add, delete, cross-column move, same-column reorder, and ID lookup.

### Static integration

Added `backend/tests/integration_static.py` and the command `npm run test:integration`.

The integration test builds the production export and proves that FastAPI serves:

- `/` and its generated `index.html`.
- A generated `/_next/static/*.js` asset.
- `/api/health` from the same origin.
- HTTP `404` for an unknown static path.

### Browser workflows

Added:

- `frontend/playwright.config.ts`
- `frontend/e2e/board.spec.ts`
- `npm run test:e2e`

The Playwright suite uses installed Chrome and runs against the real Docker/FastAPI application in two projects:

- Desktop: `1440 x 900`
- Compact: `390 x 844`

Both projects verify rendering, five columns, rename, create, validation-sensitive form use, delete, and task-count changes. Desktop additionally verifies pointer-based drag and drop. Compact verifies intentional horizontal overflow and access to an off-screen column. Both fail on browser console errors or page exceptions.

## Verification results

All Part 3 checks passed:

- Frontend TypeScript: passed.
- Frontend ESLint: passed.
- Vitest: 12 tests passed across 3 files.
- Next.js production export: passed and generated `/`, `/_not-found`, and `/icon.svg` as static routes.
- Static FastAPI integration: 1 test passed.
- Backend Part 2 regression suite: 3 tests passed.
- Playwright Chrome: 2 tests passed, desktop and compact.
- Docker clean build using `npm ci`: passed with zero npm audit vulnerabilities.
- Container health status: `healthy`.
- Root page: HTTP `200`.
- Generated Next.js JavaScript asset: HTTP `200`.
- `/api/health`: HTTP `200`, status `ok`.
- Unknown static path: HTTP `404`.
- Browser console and hydration errors: none.
- OpenRouter key: absent from image history, runtime application files, and served static assets.
- Runtime process: Python only; Node.js is not required in the final image.

The verified application was left running at `http://localhost:8000`.

## Root causes identified during implementation

### Vitest hang

The default Vitest pool attempted to use the machine's 12 available logical CPUs and stalled before executing tests in the constrained Windows environment. The complete suite consistently passed with one worker, so `maxWorkers: 1` was added as the narrow fix.

### npm peer conflicts

Trying the newest ESLint and TypeScript major versions produced explicit peer conflicts inside the current Next.js lint stack. Versions were changed to the newest compatible releases rather than suppressing the warnings.

### Locked Next compiler

A pre-existing Next development server had the Windows SWC binary open. `npm ci` could not unlink that binary. The owning process was identified as Next's `start-server.js`; it was not stopped. The installation was reconciled in place, while the authoritative clean-install check was performed successfully inside Docker.

### Browser drag automation

Playwright's high-level `dragTo` emits HTML drag events, but `dnd-kit` uses pointer sensors. The browser test was corrected to use mouse down, stepped pointer movement, and mouse up.

### Missing icon console error

The first otherwise-successful browser workflow reported a resource `404`. Container access logs proved the missing resource was `/favicon.ico`. Adding the exported SVG application icon removed the browser-console error.

### Test-runner overlap

Vitest initially discovered the Playwright `*.spec.ts` file. `e2e/**` was explicitly excluded from Vitest so each runner owns only its intended tests.

### In-app browser controller

The in-app browser integration could not initialize because its bundled runtime attempted to redefine a protected global `process` property. A repository-owned Playwright suite using installed Chrome was added as the repeatable fallback.

## Important files

- `frontend/next.config.ts`: static export configuration.
- `frontend/package.json`: exact versions and test commands.
- `frontend/package-lock.json`: reproducible frontend dependency graph.
- `frontend/vitest.config.ts`: one-worker unit-test configuration and E2E exclusion.
- `frontend/components/KanbanBoard.test.tsx`: rendering, create, rename, validation, and delete tests.
- `frontend/components/KanbanBoard.drag.test.tsx`: component drag-completion test.
- `frontend/playwright.config.ts`: desktop and compact Chrome projects.
- `frontend/e2e/board.spec.ts`: real-browser board workflows.
- `frontend/app/icon.svg`: exported application icon.
- `backend/tests/integration_static.py`: FastAPI/static-export integration test.
- `Dockerfile`: Next.js builder and Python-only runtime stages.
- `.dockerignore`: excludes dependencies, caches, tests, local output, databases, Git metadata, and secrets.
- `docs/PLAN.md`: completed Part 3 checklist.

## Commands for future verification

```bash
cd frontend
npm ci
npm run typecheck
npm run lint
npm test
npm run build
npm run test:integration
npm run test:e2e
```

The browser tests expect the Docker application to be running at `http://127.0.0.1:8000` unless `PLAYWRIGHT_BASE_URL` is set.
