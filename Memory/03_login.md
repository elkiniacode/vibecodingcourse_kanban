# Fixed-Credential Login Implementation Memory

## Section outcome

Completed Part 4 of `docs/PLAN.md`: Flowboard now requires an authenticated session before the Kanban board is rendered. The exact MVP credentials are:

- Username: `user`
- Password: `password`

Authentication survives page refresh through a signed cookie. Users can sign out, and an expired or invalid session returns the interface to the login screen. Part 5 database design was not started.

## Backend authentication

Added these FastAPI endpoints:

- `POST /api/auth/login`
- `GET /api/auth/session`
- `POST /api/auth/logout`

The implementation is in `backend/app/auth.py` and provides:

- Exact matching of the fixed `user` / `password` credentials.
- One generic invalid-credential response so the API does not reveal whether the username or password was wrong.
- A reusable `CurrentUser` dependency for protecting authenticated APIs.
- HTTP `401` responses for missing, invalid, tampered, or expired sessions.
- Session clearing during both successful login and logout.
- Password handling through Pydantic `SecretStr` so password values are not exposed through model representations.

`backend/app/main.py` installs Starlette's `SessionMiddleware` before registering the authentication router. The session cookie:

- Is named `flowboard_session`.
- Contains only the authenticated identity.
- Is cryptographically signed with `SESSION_SECRET`.
- Is HTTP-only.
- Uses `SameSite=Lax`.
- Uses the root path `/`.
- Expires after seven days.
- Adds the `Secure` attribute when `SECURE_COOKIES=true`.

Added the exact `itsdangerous==2.2.0` dependency required for signed Starlette sessions and updated `backend/uv.lock`.

## Frontend authentication flow

Added `frontend/components/AuthenticatedApp.tsx` as the application-level authentication gate.

On startup it:

1. Displays an accessible session-checking state.
2. Requests `GET /api/auth/session` from the same origin.
3. Renders the board only after the endpoint confirms authentication.
4. Otherwise displays the login screen.

The login screen includes:

- Username and password inputs with appropriate autocomplete metadata.
- Empty-field validation.
- A pending `Signing in…` state that disables the inputs and submit button.
- Generic invalid-credential feedback.
- A controlled message when session verification is temporarily unavailable.
- A responsive two-panel desktop design and compact single-panel mobile design.
- The existing Flowboard colors, branding, focus states, and typography.

The board header now shows the signed-in username, user initials, and a `Sign out` control. Logging out clears the cookie on the backend and immediately hides the board.

## API client and session expiry

Added `frontend/lib/api.ts` with small same-origin helpers for session lookup, login, and logout.

All requests:

- Use relative `/api/*` URLs.
- Keep credentials in the browser-managed same-origin cookie.
- Do not use local storage or session storage.
- Parse consistent FastAPI error responses.

Authenticated requests that receive HTTP `401` dispatch the centralized `flowboard:auth-expired` event. `AuthenticatedApp` listens for that event, removes the board from view, clears the password field, and asks the user to sign in again. This mechanism is ready to be reused by the board APIs introduced in later parts.

## Security and privacy verification

The implementation was checked to ensure:

- The password and session secret are not stored in local storage or session storage.
- Credentials are not included in URLs.
- Credentials are not placed in the static frontend as default input values.
- The session secret and OpenRouter key are absent from exported frontend assets.
- Request bodies and credentials do not appear in Uvicorn container logs.
- The signed cookie does not contain the password.
- A modified cookie is rejected.
- Logout expires the cookie and prevents subsequent authenticated session access.

The username and password remain hardcoded only for this MVP. Part 6 will integrate authentication with the seeded SQLite user while preserving the same fixed credentials.

## Automated test coverage

### Backend

`backend/tests/test_app.py` now covers:

- Successful login.
- The signed session cookie and required cookie attributes.
- Session lookup after login.
- Rejection of wrong usernames, wrong passwords, and combinations where both are wrong.
- Identical generic errors for every invalid credential combination.
- Rejection of unauthenticated session and logout requests.
- Rejection of a tampered cookie.
- Successful logout and subsequent protected-route rejection.
- The optional secure-cookie attribute.
- Continued public access to `/api/health`.

Result: 11 backend tests passed.

### Frontend

`frontend/components/AuthenticatedApp.test.tsx` covers:

- Initial session loading without rendering the board.
- Empty login-field validation.
- Invalid-credential feedback.
- Successful login and board display.
- Restoration of an existing session.
- Logout and board removal.
- Returning to login after session expiry.

`frontend/lib/api.test.ts` proves an authenticated HTTP `401` announces session expiry.

Result: 18 frontend tests passed across 5 files. TypeScript type checking and ESLint also passed.

### Static and browser integration

The production Next.js export and FastAPI static integration passed. The integration command was updated to use a workspace-local uv cache so it runs reliably on this Windows environment.

The Playwright suite runs against the real Docker/FastAPI service at desktop and compact viewport sizes. Both projects verify:

- Direct unauthenticated navigation displays login and hides the board.
- Invalid credentials fail with generic feedback.
- Valid credentials reveal the board.
- A page refresh restores the authenticated session.
- Local storage and session storage remain empty.
- The URL does not contain the password.
- Existing board workflows still work after authentication.
- Logout returns to login and hides the board.
- No unexpected browser console errors or page exceptions occur.

Result: 2 Playwright projects passed.

## Root causes identified during verification

### uv cache path

The machine-level uv cache path could not be initialized because of an existing Windows filesystem conflict. Verification used a repository-local `.uv-cache`, and `npm run test:integration` now supplies `uv --cache-dir ../.uv-cache` so the documented command works consistently.

### Cookie assertion casing

Starlette serializes cookie attribute names in lowercase. The first tests incorrectly expected title-case attribute text. The tests were corrected to compare cookie attributes case-insensitively; the required attributes were present throughout.

### Playwright alert locator

Next.js adds an empty route announcer with `role="alert"`. The original generic browser-test locator therefore matched both the login error and the Next.js announcer. The assertion was narrowed to the visible login error element.

### Expected browser 401 messages

Chrome logs failed resource messages for HTTP `401`. Two such responses are intentional in the browser journey: initial unauthenticated session discovery and the deliberate invalid login. The suite now explicitly requires those two expected messages while continuing to fail on every other console error or page exception.

### In-app browser controller

The in-app browser controller could not initialize because its Windows runtime attempted to redefine the protected global `process` property. The repository-owned Playwright suite using installed Chrome completed both desktop and compact acceptance journeys instead.

## Important files

- `backend/app/auth.py`: authentication models, endpoints, and reusable `CurrentUser` dependency.
- `backend/app/main.py`: signed-session middleware and authentication-router registration.
- `backend/pyproject.toml`: signed-session dependency declaration.
- `backend/uv.lock`: reproducible backend dependency lock.
- `backend/tests/test_app.py`: backend authentication coverage.
- `frontend/components/AuthenticatedApp.tsx`: session gate and login/logout interface.
- `frontend/components/AuthenticatedApp.test.tsx`: authentication component tests.
- `frontend/lib/api.ts`: typed same-origin authentication helpers and expiry event.
- `frontend/lib/api.test.ts`: expired-session event test.
- `frontend/components/KanbanBoard.tsx`: signed-in user and logout control.
- `frontend/app/page.tsx`: client-only authenticated application entry point.
- `frontend/app/globals.css`: login, loading, user, and logout styling.
- `frontend/e2e/board.spec.ts`: complete authenticated browser journey.
- `frontend/package.json`: reliable static-integration command.
- `backend/AGENTS.md` and `frontend/AGENTS.md`: updated implementation guidance.
- `docs/PLAN.md`: completed Part 4 checklist.

## Verification commands

```powershell
cd backend
$env:UV_CACHE_DIR = "..\.uv-cache"
uv run pytest

cd ..\frontend
npm run typecheck
npm run lint
npm test
npm run test:integration

cd ..
docker compose up --build --detach
cd frontend
npm run test:e2e
cd ..
docker compose stop
```

## Application access

Start the application on Windows with:

```powershell
.\scripts\start.ps1
```

Open `http://localhost:8000` and sign in with `user` / `password`.

Stop it without deleting persisted Docker data with:

```powershell
.\scripts\stop.ps1
```

The Docker service was stopped after final verification, and its persistent volume was preserved.
