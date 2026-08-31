# Project Management MVP implementation plan

## Plan status

- Part 1 is documentation and approval only.
- Parts 2-10 must be completed in order unless the user explicitly changes the sequence.
- Stop for user approval after every numbered part.
- Check an item only after the implementation and its relevant tests pass.

## Product decisions proposed for approval

These defaults turn the requirements into an implementable MVP while avoiding extra features:

- The board always has exactly five columns. Their order is fixed; their names are editable.
- A card has only `title`, `details` and `date of update`. A user can create, edit, delete, reorder, and move cards.
- The AI can create, edit, reorder, and move one or more cards. It cannot delete cards.
- AI board changes are validated and applied atomically as part of the chat request, without a separate confirmation screen. The response tells the user what changed.
- Chat messages are persisted per user. Only a bounded or summary recent history (decided by the AI so the product is fast and has the less latency time possible) is sent to the model so prompts cannot grow without limit.
- AI responses are non-streaming for the MVP because the complete Structured Output must be validated before any board mutation is committed.
- Authentication uses the fixed `user` / `password` credentials and a signed, HTTP-only, same-site session cookie. All board and chat APIs require the authenticated user.
- The application uses one same-origin FastAPI service: `/api/*` serves JSON and `/` serves the statically exported Next.js frontend. CORS is not needed.
- SQLite data lives outside the application image in a Docker volume so it survives container recreation.

## Scope boundaries

The MVP does not include registration, password reset, multiple boards per user, adding/removing/reordering columns, card fields beyond title/details, attachments, labels, due dates, assignments, archive, search, filters, collaboration, notifications, or AI-initiated deletion.

## Engineering and test policy

- Use current stable dependencies at implementation time and commit reproducible lockfiles (`package-lock.json` and `uv.lock`).
- Keep secrets out of source control, images, client bundles, test output, and application logs.
- Unit and integration tests must be deterministic and must not call external AI providers. A separate explicitly invoked live connectivity test may use real keys.
- Backend tests use a temporary SQLite database. Tests must never modify the developer database.
- Browser tests cover critical user journeys against the real FastAPI-served static build.
- Each part must leave all earlier automated checks passing.
- When a failure occurs, record or demonstrate the root cause before changing the implementation.

## Part 1: Plan

### Tasks

- [x] Review the root `AGENTS.md` and the original high-level plan.
- [x] Inspect the existing frontend structure, behavior, dependencies, and tests.
- [x] Expand Parts 2-10 into implementation checklists with tests and success criteria.
- [x] Add `frontend/AGENTS.md` describing the existing frontend and its constraints.
- [x] Document recommended MVP decisions and explicit out-of-scope items.
- [x] Obtain user approval for this plan and the proposed product decisions.

### Tests

- [x] Confirm every business requirement is assigned to an implementation part.
- [x] Confirm every implementation part includes tests and measurable success criteria.
- [x] Confirm the plan contains approval gates before implementation and database work.

### Success criteria

- [x] Another agent can implement each part without having to invent product behavior.
- [x] The existing frontend is accurately documented.
- [x] The user approves the plan.

## Part 2: Docker and backend scaffolding

### Tasks

- [x] Create a minimal Python project in `backend/` using `pyproject.toml`, `uv`, and a committed `uv.lock`.
- [x] Add a small FastAPI application with `GET /api/health` returning a stable JSON response.
- [x] Serve a temporary static HTML page at `/` that calls `/api/health` and renders the result.
- [x] Add backend configuration for host, port, database path, session secret, and AI provider keys without loading secrets into frontend code.
- [x] Add a multi-stage Dockerfile that builds frontend assets when needed and runs FastAPI as the final process.
- [x] Add `.dockerignore` entries for dependencies, build output, databases, logs, caches, tests, Git metadata, and `.env`.
- [x] Add Docker Compose configuration for the application, `.env`, port mapping, health check, and persistent `/data` volume.
- [x] Add `scripts/start.ps1` and `scripts/stop.ps1` for Windows.
- [x] Add `scripts/start.sh` and `scripts/stop.sh` for macOS/Linux.
- [x] Make every start script build/start the same Compose service and every stop script stop it without deleting persisted data.
- [x] Update `backend/AGENTS.md` and `scripts/AGENTS.md` to describe the resulting code.
- [x] Keep the root README limited to prerequisites, start/stop commands, URL, credentials, and test commands.

### Tests

- [x] Unit test the health endpoint response and status code.
- [x] Integration test `/` and its call to `/api/health` through FastAPI.
- [x] Build the Docker image from a clean context.
- [x] Start the container, wait for its health check, verify `/` and `/api/health`, then stop it.
- [x] Exercise the PowerShell scripts on Windows and syntax-check the shell scripts; exercise shell scripts when a Unix shell is available.
- [x] Verify `.env` and AI provider keys are absent from the image history and served assets.

### Success criteria

- [x] One documented command starts the app locally in Docker on each supported platform.
- [x] `http://localhost:<port>/` displays the temporary page and a successful API result.
- [x] Stopping and starting the service is repeatable and does not delete the data volume.
- [x] The final container has one FastAPI runtime process and does not require Node.js at runtime.

## Part 3: Serve the existing frontend

### Tasks

- [x] Reproduce the existing Vitest hang, identify its root cause with evidence, and fix only that cause before extending the suite.
- [x] Configure Next.js with `output: "export"` so `next build` produces static assets.
- [x] Ensure all frontend behavior is compatible with a static export; do not add Next.js server routes or Server Actions.
- [x] Copy the exported frontend into the final Docker image and have FastAPI serve it at `/` after `/api/*` routes are registered.
- [x] Preserve the existing visual design, responsive horizontal board layout, five columns, dummy data, rename/add/delete/move behavior, and keyboard labels.
- [x] Replace floating `latest` dependency declarations with explicit, current stable versions while retaining the lockfile.
- [x] Keep API requests relative to the current origin so local Docker needs no CORS configuration.
- [x] Add a frontend integration-test setup for the production static build.

### Tests

- [x] Run frontend type checking, linting, unit tests, and production static export.
- [x] Unit test reducer behavior for renaming, adding, deleting, moving, and same-column ordering.
- [x] Component test rendering, form validation, rename, add, delete, and drag completion behavior.
- [x] Integration test that FastAPI serves `index.html`, Next.js assets, and `/api/health` from the same container.
- [x] Browser test the core board workflows at desktop and compact widths.
- [x] Verify there are no unexpected browser-console or hydration errors.

### Success criteria

- [x] The existing demo board is available at `/` from the Docker container.
- [x] Direct static asset requests succeed and unknown static paths return an appropriate 404.
- [x] The board remains usable on desktop and small screens.
- [x] All frontend and container checks pass from a clean checkout.

## Part 4: Fixed-credential sign-in

### Tasks

- [x] Add `POST /api/auth/login`, `POST /api/auth/logout`, and `GET /api/auth/session`.
- [x] Accept only the exact MVP credentials `user` and `password`.
- [x] Store authenticated identity in a signed, HTTP-only, same-site cookie; do not put credentials or the session secret in client storage.
- [x] Return generic login errors that do not reveal which credential was wrong.
- [x] Protect all non-health APIs with one reusable current-user dependency.
- [x] Add a polished login screen, loading state while session status is checked, invalid-credential feedback, and logout control.
- [x] Prevent the board from rendering until the session endpoint confirms authentication.
- [x] Return the user to login when an API request reports an expired or invalid session.

### Tests

- [x] Backend tests cover successful login, rejected username/password combinations, session lookup, logout, cookie attributes, and protected-route rejection.
- [x] Frontend tests cover initial session loading, login validation, error feedback, successful board display, logout, and session expiry.
- [x] Browser tests prove direct navigation shows login, invalid credentials fail, valid credentials reveal the board, refresh retains the session, and logout hides the board.
- [x] Verify no credential or secret appears in local storage, session storage, URLs, logs, or static assets.

### Success criteria

- [x] An unauthenticated visitor cannot read or mutate board data through the UI or APIs.
- [x] `user` / `password` can sign in and sign out reliably.
- [x] Authentication survives a page refresh while the cookie remains valid.

## Part 5: Database model proposal and approval

### Tasks

- [x] Define the schema in `docs/database-schema.json` before writing database code.
- [x] Document the rationale and lifecycle in `docs/DATABASE.md`.
- [x] Model users so additional users can be added later while retaining exactly one board per user.
- [x] Model boards, five ordered columns, and ordered cards with stable IDs and foreign keys.
- [x] Model persisted, ordered chat messages owned by the authenticated user.
- [x] Include field types, nullability, defaults, uniqueness, indexes, foreign keys, delete behavior, and ordering constraints in the JSON.
- [x] Define idempotent startup behavior: create a missing database/schema and seed the MVP user, board, five columns, and dummy cards only when absent.
- [x] Define transaction rules for card moves and multi-operation AI updates.
- [x] Define the persistent database path and Docker volume behavior.
- [x] Define a simple schema-version mechanism; do not add a migration framework unless the approved design requires one.
- [x] Obtain explicit user approval of the schema before Part 6.

### Proposed logical model

- `users`: identity, unique username, password hash, timestamps.
- `boards`: one board per user via a unique `user_id`, title, timestamps.
- `columns`: board ownership, editable title, fixed unique position `0..4`.
- `cards`: column ownership, title, details, ordered position, timestamps.
- `chat_messages`: user ownership, role, content, creation order/time.

### Tests

- [x] Validate `database-schema.json` as JSON in an automated documentation check.
- [x] Review the schema against every API operation and AI mutation required later.
- [x] Walk through create, edit, delete, cross-column move, same-column reorder, and multi-card AI-update transactions on paper.
- [x] Confirm ownership can be enforced from authenticated user to every board, card, and message.

### Success criteria

- [x] The schema supports all MVP operations, stable ordering, and future users without supporting multiple boards per user.
- [x] Initialization cannot duplicate seed data.
- [x] The persistence and transaction behavior is unambiguous.
- [x] The user approves the database design.

## Part 6: Persistent backend API

### Tasks

- [x] Implement the approved SQLite model and connection lifecycle with foreign-key enforcement enabled.
- [x] Create the database and schema automatically when the configured file is missing.
- [x] Seed the MVP user and default board idempotently.
- [x] Integrate authentication with the seeded user record while preserving the fixed credentials.
- [x] Implement `GET /api/board` returning the authenticated user's ordered, nested board.
- [x] Implement column rename, card create, card edit, card delete, and card move/reorder endpoints.
- [x] Validate title/details length and reject empty titles consistently with the frontend.
- [x] Recalculate positions transactionally so every column has contiguous, deterministic card ordering.
- [x] Scope every read and mutation through the authenticated user; never trust a client-provided user ID.
- [x] Use consistent JSON errors and appropriate `401`, `404`, `409`, and `422` responses.

### Tests

- [x] Repository tests cover empty-database creation, idempotent seeding, foreign keys, uniqueness, and ordering.
- [x] API tests cover the successful board read and every mutation.
- [x] API tests cover invalid IDs, invalid fields, missing authentication, and attempts to access another user's records.
- [x] Transaction tests prove failed moves and failed multi-step writes leave the original board unchanged.
- [x] Restart integration test proves data survives application and container restart.
- [x] Run tests against isolated temporary database files.

### Success criteria

- [x] All required board operations are available through authenticated APIs.
- [x] Responses always return columns and cards in their persisted order.
- [x] Invalid or unauthorized requests cannot partially mutate the database.
- [x] A missing database is created and seeded; an existing database is preserved.

## Part 7: Connect the frontend to the backend

### Tasks

- [x] Replace `initialBoard` as the runtime source of truth with `GET /api/board`.
- [x] Retain dummy data only as backend seed data and reducer/test fixtures.
- [x] Add typed, minimal API helpers for board reads and mutations.
- [x] Connect column rename and card create, edit, delete, move, and reorder actions to their APIs.
- [x] Add a focused card-edit dialog for title and details.
- [x] Keep drag-and-drop visually immediate, persist the move, and restore/refetch canonical state if persistence fails.
- [x] Refetch or use the mutation response after successful writes so UI state matches the database.
- [x] Add accessible loading, empty, validation, and recoverable error states without changing the established visual language.
- [x] Disable or serialize conflicting writes while a mutation for the same item is pending.

### Tests

- [x] Frontend unit tests cover API success, validation failures, network failures, rollback, and expired sessions.
- [x] Backend/frontend integration tests cover every user-driven mutation and response shape.
- [x] Browser tests create, edit, delete, move, reorder, and rename; reload after each class of operation to prove persistence.
- [x] Browser tests confirm a failed API call reports an error and does not leave a false UI state.
- [x] Run the full frontend, backend, static-serving, and Docker suites.

### Success criteria

- [x] Every board change is persisted and remains after browser and container restart.
- [x] The UI never silently diverges from the server after a failed request.
- [x] Card editing satisfies the root business requirement.
- [x] The existing board remains responsive and accessible.

## Part 8: Multi-provider AI connectivity

The user revised the approved provider contract on 2026-08-29 from OpenRouter to direct provider APIs. OpenAI uses `gpt-4o-mini`; Anthropic uses `claude-haiku-4-5-20251001`. The application may prefer either provider per request and falls back through a configurable order when a key, quota, billing, timeout, connection, or provider-availability failure prevents completion. Invalid requests and malformed responses do not silently fall back.

### Tasks

- [x] Add direct OpenAI Responses and Anthropic Messages clients with fixed low-cost models.
- [x] Add one provider-neutral response/error contract and a router supporting configured order, per-request preference, and optional fallback.
- [x] Keep both API keys exclusively on the server and skip an unconfigured provider without making a network call.
- [x] Fall back for missing credentials, authentication, quota/billing, timeout, connection, and transient provider failures.
- [x] Do not fall back for invalid requests or malformed responses, so application and protocol defects remain visible.
- [x] Configure explicit timeouts, disable hidden SDK retries, and return concise sanitized errors.
- [x] Add an explicit live connectivity command that asks `2+2` using automatic routing or one named provider.
- [x] Keep live checks separate from the default deterministic suite and avoid printing request headers, keys, or response content.

### Tests

- [x] Unit test both provider request shapes and mapped errors using mocked HTTP transports.
- [x] Test configured ordering, explicit preference, allowed fallback, forbidden fallback, exhaustion, and missing keys without network calls.
- [x] Run the explicit `2+2` live test with automatic routing and each configured provider; record only pass/fail, provider, model, and non-secret metadata.
- [x] Verify both keys are absent from browser traffic, static assets, container image, and logs.

### Success criteria

- [x] The backend receives a valid answer from at least one configured direct provider.
- [x] The application can prefer either provider and automatically use the other for eligible failures.
- [x] Ordinary tests are fast, deterministic, offline, and free of model charges.
- [x] Provider failures produce controlled application errors and never mutate the board.

Live verification on 2026-08-29 passed automatic OpenAI routing with `gpt-4o-mini-2024-07-18` and the named Anthropic check with `claude-haiku-4-5-20251001`. No keys or response content were recorded.

## Part 9: Structured AI board operations

### Tasks

- [x] Add an authenticated `POST /api/chat` endpoint.
- [x] Load the authenticated user's current board on the server and include its JSON plus the user message and bounded recent conversation history in the prompt.
- [x] Define one strict Structured Output schema containing an assistant `message` and zero or more typed board operations.
- [x] Support only the approved AI operations: create card, edit card, move/reorder card, including multiple operations in one response.
- [x] Identify existing records by stable IDs supplied in the board context, not by title matching.
- [x] Request strict JSON Schema output and require providers that support the requested parameters.
- [x] Parse the response into backend models and validate record ownership, IDs, field constraints, target columns, positions, and operation count.
- [x] Apply all valid operations in one database transaction; apply none if any operation is invalid.
- [x] Persist the user and assistant messages in order after a successful response.
- [x] Return the assistant message, applied-operation summary, and canonical updated board.
- [x] Bound message length, history count, and operation count to control latency, cost, and accidental large mutations.
- [x] Treat model output as untrusted data and never expose a generic SQL/update mechanism to it.

### Tests

- [x] Schema tests cover a text-only response and each allowed operation shape.
- [x] Prompt tests prove the current authenticated board and bounded history are included.
- [x] Mocked endpoint tests cover no-op chat, one operation, multiple operations, and same/cross-column moves.
- [x] Rejection tests cover malformed JSON, schema violations, hallucinated IDs, foreign-user IDs, invalid fields, excessive operations, and disallowed deletes.
- [x] Atomicity tests prove one invalid operation rolls back the complete operation set and chat write.
- [x] Provider-error tests prove the existing board and chat history remain consistent.
- [x] Run a small explicit live contract test for both a text-only request and a board-changing request against disposable test data.

### Success criteria

- [x] Every AI response conforms to the strict application schema before use.
- [x] The AI can create, edit, move, and reorder multiple cards in one request.
- [x] The AI cannot access another user's data or perform an unapproved mutation.
- [x] Board changes and chat persistence are atomic and the endpoint returns canonical state.

Live structured contract verification on 2026-08-29 passed text-only (`0` operations) and board-changing (`1` create operation) requests on disposable databases for both `gpt-4o-mini-2024-07-18` and `claude-haiku-4-5-20251001`. Each disposable database was removed after its check.

## Part 10: AI chat sidebar and final verification

### Tasks

- [x] Add a visually integrated, responsive chat sidebar using the approved color scheme.
- [x] Show persisted conversation history, distinguish user/assistant messages, and keep the latest message visible.
- [x] Add an accessible composer with send, pending, validation, and retryable error states.
- [x] Prevent duplicate submissions while a request is pending.
- [x] Send messages to `/api/chat` and replace board state with the canonical board returned by a successful response.
- [x] Clearly summarize AI-applied changes in the conversation without adding a separate confirmation workflow.
- [x] Keep the board usable when the sidebar is open on desktop and provide a simple open/close treatment on compact screens.
- [x] Preserve conversation and board state across refresh and sign-in session restoration.
- [x] Update minimal README instructions and all directory `AGENTS.md` files to match the final code.
- [x] Complete a clean Docker build and final acceptance pass.

### Tests

- [x] Component tests cover sidebar open/close, history, sending, pending state, text-only response, updated-board response, error, and retry.
- [x] Accessibility tests cover labels, focus movement, keyboard submission, focus return, and readable status announcements.
- [x] Browser tests cover natural-language create, edit, move, and multi-card requests, with page reload proving persistence.
- [x] Browser tests prove text-only chat leaves the board unchanged and provider failure preserves the current board.
- [x] Browser tests cover desktop and compact layouts with no unexpected console errors.
- [x] Run type checking, linting, all unit/integration/browser tests, production builds, Docker health checks, and secret scans with locked dependencies and a clean production build context while preserving unrelated working-tree changes.

### Success criteria

- [x] A signed-in user can manage the complete board manually or through chat.
- [x] AI board updates appear automatically and accurately without a page reload.
- [x] Board and chat history persist across refresh and container restart.
- [x] The app starts with the documented scripts and is ready for local use.
- [x] Every automated quality gate passes and the final UI is visually verified.

Final verification on 2026-08-30 passed 129 backend tests, 31 frontend tests, type checking, linting, static integration, a production Next.js export, a clean Docker image build, container health and secret-boundary checks, and all 8 applicable desktop/compact browser tests (4 additional project-specific cases were intentionally skipped). Desktop and compact screenshots were visually reviewed. Browser chat operations use deterministic response routing; the real OpenAI and Anthropic Structured Output boundary was separately verified live in Part 9.

## Requirements traceability

- Sign in and logout: Part 4; persistence integration in Part 6.
- One board per user: Parts 5-7.
- Five fixed, renameable columns: Parts 3, 5-7.
- Create, edit, delete, move, and reorder cards: Parts 3 and 6-7.
- Dockerized local FastAPI + static Next.js app: Parts 2-3.
- SQLite creation and persistence: Parts 5-7.
- Direct OpenAI/Anthropic selection and fallback with `gpt-4o-mini` and Claude Haiku 4.5: Part 8.
- Board-aware Structured Outputs and conversation history: Part 9.
- AI chat sidebar and automatic board refresh: Part 10.
