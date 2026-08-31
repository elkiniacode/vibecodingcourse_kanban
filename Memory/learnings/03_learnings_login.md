# Learnings from the Fixed-Credential Login Implementation

## Executive summary

The central lesson from Part 4 is that authentication is not complete when a login form accepts the right credentials. Authentication is a cross-layer state contract involving the server, cookie policy, protected routes, frontend rendering, API failure handling, refresh behavior, logout behavior, browser storage, logs, static assets, and tests.

The initial architecture was directionally correct: use FastAPI session middleware, expose login/session/logout endpoints, protect APIs through a reusable dependency, and place an authentication gate in front of the existing board. That architecture remained intact. What changed during implementation was the precision of the contract and the verification strategy.

The implementation demonstrated several broader ideas:

- Authentication should be modeled as a small state machine, not as a boolean scattered across components.
- A cookie attribute is a security control that must be tested in the actual serialized response.
- Signed data is not encrypted data, so a session cookie should contain identity, never credentials or secrets.
- HTTP `401` is both a backend response and a frontend state transition.
- Expected authentication failures are still visible in browser tooling and must be distinguished from unexpected errors.
- Security claims need evidence from multiple surfaces: responses, cookies, browser state, URLs, logs, and compiled assets.
- Tool and environment failures must be separated from product failures before changing application code.

The product remained simple, but confidence increased because every authentication boundary became explicit and testable.

## Initial approximation

My initial approximation for Part 4 was:

1. Add Starlette `SessionMiddleware` to FastAPI.
2. Add `POST /api/auth/login`, `GET /api/auth/session`, and `POST /api/auth/logout`.
3. Accept only `user` and `password`.
4. Store the authenticated username in a signed, HTTP-only, same-site cookie.
5. Add a reusable `CurrentUser` dependency for protected APIs.
6. Add a frontend component that checks the session before rendering the board.
7. Add a login form, invalid-credential feedback, and logout button.
8. Return to login when an authenticated API request receives `401`.
9. Cover the flow with backend, component, integration, and browser tests.
10. Verify that credentials and secrets do not leak into client-controlled storage or build artifacts.

This approximation was structurally sound. The final implementation still uses these boundaries. The main underestimation was assuming that the work would be a direct translation of the endpoint list into code.

Several details only became clear through execution:

- Starlette session support required an explicit dependency that was not already installed.
- The host's default uv cache could not be initialized, so even correct dependency work could not be verified through the documented command.
- Cookie attributes were present but serialized with different casing than the first tests assumed.
- Next.js contributes its own accessible live-region elements, which affected browser-test selectors.
- Correct unauthenticated behavior naturally creates HTTP `401` messages in Chrome's console.
- A reusable session-expiry design required one central API signal rather than authentication logic embedded in every future feature.
- The available in-app browser controller failed before reaching the application, requiring a repository-owned Chrome suite as the dependable evidence path.

The architecture did not need to become larger. The contracts and tests needed to become more exact.

## How and why the implementation changed

### 1. From implicit session support to an explicit dependency

Initial approach:

- Import and configure Starlette's `SessionMiddleware`, assuming the existing FastAPI dependency graph already contained everything it needed.

Observed evidence:

- Importing `itsdangerous` in the backend environment failed with `ModuleNotFoundError`.
- Starlette's signed-session middleware depends on that package at runtime.

Change:

- Added exact dependency `itsdangerous==2.2.0` to `backend/pyproject.toml`.
- Regenerated `backend/uv.lock`.
- Confirmed the Docker runtime installs it through `uv sync --frozen --no-dev`.

Why:

- A transitive or optional dependency should not be assumed when the application directly relies on its capability.
- Declaring the dependency makes local, test, and Docker behavior reproducible.

Learning:

- Framework features can have optional runtime dependencies.
- Import success must be verified in the actual project environment.
- If the application depends on a capability, its required package belongs in the explicit dependency graph.

### 2. From “cookie session” as a vague idea to a precise cookie contract

Initial approach:

- Use a signed HTTP-only, same-site cookie for the username.

Implementation refinement:

- Named the cookie `flowboard_session`.
- Set `HttpOnly`, `SameSite=Lax`, `Path=/`, and a seven-day maximum age.
- Connected `Secure` to the existing `SECURE_COOKIES` setting so local HTTP remains usable while HTTPS deployments can require secure transport.
- Cleared previous session state before setting identity at login.
- Cleared session state during logout.

Why:

- “Use a secure cookie” is not testable until every relevant attribute and lifecycle operation is defined.
- Local Docker and future HTTPS environments have different transport needs.

Learning:

- Security requirements should become concrete response attributes.
- Cookie name, path, age, same-site mode, JavaScript access, transport security, creation, renewal, and deletion are all part of the session contract.
- Environment-specific security settings should be explicit without weakening the local development path accidentally.

### 3. From treating a signed cookie as opaque to recognizing that signing is not encryption

Initial assumption:

- A signed session cookie could safely carry authenticated identity.

Clarification during implementation:

- Starlette's session value is signed so tampering is detectable, but the payload is not secret merely because it is signed.

Change:

- Stored only the username in the session.
- Never stored the password, session secret, or OpenRouter key in the cookie.
- Added a test proving the cookie does not contain the password and another proving a modified cookie is rejected.

Why:

- The application only needs an identity claim; it does not need credentials after authentication.

Learning:

- Signing provides integrity and authenticity, not confidentiality.
- Session payloads should contain the minimum non-secret identity data needed by the server.
- Secrets should stay server-side even when a client value is cryptographically protected against modification.

### 4. From credential comparison to a controlled authentication boundary

Initial approach:

- Compare the supplied username and password to the two fixed values.

Change:

- Used exact comparisons for both fields.
- Used `compare_digest` for the comparisons.
- Modeled the password with Pydantic `SecretStr`.
- Returned the same generic message for every invalid username/password combination.
- Created the session only after both comparisons succeed.

Why:

- Even an MVP authentication boundary should avoid unnecessary credential exposure and username enumeration behavior.
- The future database-backed implementation should be able to preserve the API contract while changing credential storage internally.

Learning:

- Fixed credentials reduce data-model scope, not the need for careful request handling.
- Error responses should reveal the minimum information required by the user.
- Public authentication behavior should remain stable when the internal identity source changes later.

### 5. From route-specific checks to one reusable authorization dependency

Initial approach:

- Check the session inside each authentication-related endpoint.

Change:

- Added `get_current_user` and the typed `CurrentUser` dependency.
- Used it for session lookup and logout.
- Documented it as mandatory for future APIs except public health and login operations.

Why:

- Authentication rules duplicated inside endpoints will drift as board, database, and AI APIs are added.
- The backend needs one place to decide whether a session represents the current MVP user.

Learning:

- Authentication establishes identity; authorization dependencies enforce access.
- A login endpoint must be public, but every protected resource should derive identity through the same dependency.
- Never accept a client-provided user ID when identity is already available from the authenticated request.

### 6. From a simple conditional render to an explicit authentication state machine

Initial approach:

- Fetch the session on page load and render either login or board.

Change:

- Modeled three explicit frontend states:
  - `checking`
  - `anonymous`
  - `authenticated`
- Kept the board out of the DOM during the checking state.
- Attached the authenticated session to the authenticated state.
- Allowed the anonymous state to carry a user-facing message.

Why:

- A boolean cannot distinguish “not authenticated” from “authentication status has not been checked yet.”
- Rendering the board before session confirmation would briefly expose protected UI and create visible flicker.

Learning:

- Async authentication is naturally a state machine.
- Unknown, anonymous, and authenticated are different states and should not be collapsed.
- Protected UI should be absent, not merely disabled or hidden, until identity is confirmed.

### 7. From page-level board loading to page-level authenticated application loading

Initial approach:

- The page dynamically loaded `KanbanBoard` as a client-only component.

Change:

- The page now dynamically loads `AuthenticatedApp` with server rendering disabled.
- `AuthenticatedApp` owns session restoration and renders `KanbanBoard` only after success.

Why:

- Authentication became the true client-runtime boundary for the entire application, not just an extra control around the board.
- Keeping the whole authenticated shell client-only preserves the existing drag-and-drop hydration solution.

Learning:

- When a cross-cutting concern becomes a prerequisite for an entire screen, move the boundary outward rather than threading partial checks inward.
- Rendering boundaries should align with ownership of asynchronous state.

### 8. From future per-request handling to a centralized expired-session signal

Initial approach:

- Handle login, session, and logout failures directly in the authentication component.

Observed future requirement:

- Part 6 and later will add many board and chat API requests. Any one of them may discover that the cookie is expired or invalid.

Change:

- Added a small API client that dispatches `flowboard:auth-expired` when an authenticated request receives `401`.
- Made `AuthenticatedApp` listen for that event and transition back to anonymous.
- Suppressed that notification for the initial session check and login, where `401` has different expected meaning.

Why:

- Each API helper should not know how to manipulate top-level React authentication state.
- The top-level authentication owner should not need to wrap every future request manually.

Learning:

- HTTP status codes can represent application state transitions.
- Centralize cross-cutting transport behavior, but preserve endpoint-specific semantics.
- An initial unauthenticated session check, an invalid login, and an expired authenticated request may all return `401`, yet require different UI behavior.

### 9. From a functional form to a complete login experience

Initial approximation:

- Add username/password inputs, an error message, and a submit button.

Change:

- Added session-checking feedback, pending login behavior, disabled controls, empty-field validation, browser autocomplete metadata, network-error messaging, responsive layout, focus styling, and a visible signed-in/logout treatment.

Why:

- Authentication is the first screen every user sees and an asynchronous boundary where unexplained delay or failure damages trust.
- A polished interface is defined by state coverage, not decoration alone.

Learning:

- Every async form needs idle, validation, pending, success, and failure behavior.
- Authentication UI should avoid prefilled credentials and keep the password field controlled and clearable.
- Visual polish and security reinforce one another when feedback is precise and controls are honest.

### 10. From generic accessibility queries to context-aware browser locators

Initial approach:

- Locate invalid-login feedback using `getByRole("alert")`.

Observed problem:

- Next.js adds an empty route announcer with `role="alert"`, so the query matched two elements.

Change:

- Narrowed the Playwright assertion to the login error element.

Why:

- The application correctly used `role="alert"`; the test incorrectly assumed it was the only alert in the document.

Learning:

- Frameworks contribute accessibility elements that are part of the final DOM.
- Accessible-role queries should remain contextual when a role is not unique.
- A strict locator failure is useful evidence about the rendered document, not automatically evidence of a UI defect.

### 11. From “clean console means no errors” to classifying expected HTTP failures

Initial approach:

- Require an empty browser error collection after the full workflow.

Observed problem:

- Chrome logs failed-resource console messages for HTTP `401`.
- The test intentionally creates two `401` responses: unauthenticated session discovery and invalid credentials.

Change:

- Required exactly those two expected authentication messages.
- Continued to fail on every other console error and page exception.

Why:

- Removing correct `401` responses merely to make the console empty would weaken the API contract.
- Ignoring every `401` would hide unexpected authentication failures.

Learning:

- Clean verification does not always mean zero messages; it means zero unexplained messages.
- Expected errors should be asserted, not broadly suppressed.
- Error classification is stronger than either blanket failure or blanket filtering.

### 12. From exact string assertions to semantic protocol assertions

Initial approach:

- Assert that the cookie header contained title-case strings such as `HttpOnly` and `Secure`.

Observed problem:

- Starlette serialized those attribute names in lowercase.
- HTTP cookie attribute names are case-insensitive.

Change:

- Normalized the serialized header to lowercase before assertion.

Why:

- The product behavior was correct; the test encoded an irrelevant formatting assumption.

Learning:

- Test protocol semantics, not incidental serialization style.
- Normalize case where the underlying standard is case-insensitive.
- A failing assertion should be compared with the protocol contract before application code is changed.

### 13. From a documented command to an environment-resilient command

Initial approach:

- Run backend tests and static integration through the default uv cache.

Observed problem:

- uv could not initialize `C:\Users\elkin\AppData\Local\uv\cache` because of a host filesystem conflict.
- Application code had not yet run when the command failed.

Change:

- Used a repository-local `.uv-cache` for verification.
- Updated `npm run test:integration` to pass `uv --cache-dir ../.uv-cache`.

Why:

- The integration command should work in the actual supported Windows environment.
- Changing application behavior would not address a package-manager cache failure.

Learning:

- Identify the failing layer before choosing a fix.
- A reproducible project command may need to neutralize unstable host-global state.
- Local caches belong outside source control and should be safely disposable.

### 14. From preferred browser verification to a repeatable fallback

Initial approach:

- Use the in-app browser controller for live visual and interaction verification.

Observed problem:

- Its runtime failed during initialization by attempting to redefine the protected global `process` property.
- The failure occurred before it connected to Flowboard.

Change:

- Used the repository's Playwright suite with installed Chrome.
- Ran it against the real Docker/FastAPI application at desktop and compact sizes.

Why:

- The project still needed browser evidence for sign-in, refresh, storage, board behavior, and logout.
- A committed automated journey is repeatable and remains valuable after the one-time implementation session.

Learning:

- Separate verification-tool failures from application failures.
- When the preferred tool is blocked, use the strongest in-scope independent evidence.
- Prefer a repeatable regression test over an undocumented manual workaround.

### 15. From “secret scan” as one search to multi-surface security evidence

Initial approach:

- Search the frontend output for secret values.

Refinement:

- Also verified browser local storage, session storage, the current URL, cookie content, tampered-cookie behavior, Uvicorn logs, and Docker-served assets.

Why:

- Authentication data can leak through several unrelated channels.
- The word `password` legitimately appears as an input type and JSON field name, so searching for that generic word cannot by itself prove or disprove credential leakage.

Learning:

- Search for actual secret values where possible, without printing them.
- Distinguish a field name from a secret value.
- Security verification should examine data flow, not only source text.
- Each claim should name the surface that was inspected.

## What remained correct from the initial design

### Signed cookie sessions fit the MVP

The application is local, same-origin, has one fixed user, and does not need a token exposed to JavaScript. A signed HTTP-only cookie is simpler and safer than introducing client-managed bearer tokens.

### A reusable FastAPI dependency is the right authorization seam

`CurrentUser` creates a clean boundary for later board and chat APIs. The database implementation can change how identity is validated without changing every endpoint signature.

### A top-level authentication gate is the right frontend owner

One component owns session restoration and the transition among checking, anonymous, and authenticated states. The board remains focused on board behavior.

### Relative same-origin requests remain the simplest network design

The browser sends the cookie automatically to `/api/*`. No CORS configuration, public API base URL, or client-side token injection is required.

### Layered tests remain necessary

Backend tests validated the protocol and cookie. Component tests validated rendering and state transitions. Static integration validated deployment. Playwright validated browser storage, refresh, and complete user journeys. Each layer produced different evidence.

## Rules, principles, and reusable concepts

### Authentication architecture rules

1. Treat authentication as a contract across server, browser, UI, and protected resources.
2. Separate authentication, session restoration, and authorization even in a small MVP.
3. Centralize current-user derivation in one reusable backend dependency.
4. Never trust a client-provided user identity when the session already supplies it.
5. Keep public endpoints explicit; protect every other API through the shared dependency.
6. Preserve the external authentication contract when internal credential storage changes.

### Session and cookie rules

7. Signed does not mean encrypted.
8. Store only minimal, non-secret identity data in a signed client-side session.
9. Never store passwords, API keys, or signing secrets in cookies.
10. Define cookie name, path, lifetime, same-site policy, HTTP-only policy, and secure-transport policy explicitly.
11. Clear stale session state before establishing a new identity.
12. Test cookie creation, tampering rejection, expiry behavior, and deletion.
13. Configure `Secure` for HTTPS environments without breaking intentional local HTTP development.

### Credential-handling rules

14. Compare the complete credential pair before creating a session.
15. Return one generic invalid-credential message for every mismatch combination.
16. Keep secret fields out of logs and diagnostic representations.
17. Do not prefill or persist credentials in the client.
18. Fixed MVP credentials simplify storage, not the security boundary around them.

### Frontend state rules

19. Model authentication as at least unknown, anonymous, and authenticated states.
20. Do not render protected content while session status is unknown.
21. Let one top-level component own authentication state transitions.
22. Clear sensitive form state after successful login, logout, or expiry when appropriate.
23. Give every asynchronous form explicit validation, pending, success, and failure behavior.
24. Keep the login experience usable at both desktop and compact widths.

### API client rules

25. Use relative same-origin URLs when frontend and backend share a server.
26. Let the browser manage HTTP-only session cookies; do not mirror them into JavaScript storage.
27. Treat an authenticated `401` as a top-level session transition.
28. Distinguish the meaning of `401` by request context: session discovery, invalid login, or expired authenticated request.
29. Centralize cross-cutting transport behavior without coupling API helpers to React components.
30. Keep API helpers small enough that later board operations can reuse their behavior predictably.

### Security-verification rules

31. Verify secrets across static assets, cookies, URLs, browser storage, network behavior, and logs.
32. Search for actual secret values without emitting them into output.
33. Distinguish secret values from ordinary schema keys such as `password`.
34. Prove that tampering is rejected instead of assuming signing middleware works.
35. Prove that logout prevents subsequent protected access.
36. Confirm that unauthenticated users cannot reach protected APIs independently of the UI.

### Testing rules

37. Test every valid and invalid credential combination relevant to the contract.
38. Assert that invalid cases return the same generic error.
39. Test serialized cookie attributes case-insensitively when the protocol defines them that way.
40. Test loading behavior to prove protected UI is absent before session confirmation.
41. Test session restoration through a real browser refresh.
42. Test expired-session behavior at both the API-helper and application-shell levels.
43. Use contextual locators when frameworks add elements with the same accessible role.
44. Assert expected errors precisely and reject every unexplained error.
45. Run existing board workflows after login so authentication does not hide regressions in the protected feature.

### Environment and dependency rules

46. Verify optional framework dependencies in the actual runtime environment.
47. Declare direct capability dependencies explicitly and lock them reproducibly.
48. Diagnose package-manager, filesystem, Docker, browser-tool, and application failures as separate layers.
49. Use a project-local cache when unstable host-global cache state prevents reproducible commands.
50. Do not change application logic to compensate for a test-environment failure.

### Evidence and reporting rules

51. A successful login response, valid cookie, restored refresh, and protected API rejection are separate pieces of evidence.
52. Mark authentication complete only after success, failure, refresh, expiry, and logout paths are verified.
53. Do not call a browser console clean until expected authentication failures are classified.
54. When a preferred verification tool fails before reaching the product, document it as a tool limitation.
55. Replace blocked verification with the strongest repeatable alternative available.
56. Stop at the approved phase boundary; authentication completion does not authorize database implementation.

## Compact implementation framework for future authentication work

Use this sequence for a similar same-origin MVP:

1. Define public endpoints, protected endpoints, identity representation, and session lifetime.
2. Decide what the session must contain and remove everything secret or unnecessary.
3. Configure cookie attributes explicitly for local and deployed environments.
4. Implement one current-user dependency and route all protected access through it.
5. Implement generic credential failure behavior before styling the login screen.
6. Model frontend authentication as checking, anonymous, and authenticated states.
7. Keep protected content out of the DOM until session restoration succeeds.
8. Create one small API layer for same-origin requests and authenticated `401` handling.
9. Build complete login, pending, error, expiry, and logout experiences.
10. Unit test credential combinations, cookies, tampering, protection, and logout.
11. Component test every authentication state transition.
12. Build the production static artifact and test it through the actual backend.
13. Browser test direct navigation, invalid login, valid login, refresh, storage, existing protected workflows, and logout.
14. Inspect logs and compiled assets for actual secret values.
15. Classify expected browser errors rather than suppressing them broadly.
16. Re-run all affected layers from the final exact dependency lock and container image.
17. Document the completed contract and stop before the next approved phase.

## Final perspective

The login implementation became stronger mainly by making implicit assumptions explicit:

- “Session cookie” became a named, timed, signed, HTTP-only, same-site contract.
- “Authenticated” became a three-state frontend lifecycle.
- “Protected API” became a reusable current-user dependency.
- “Handle expiry” became a centralized transport event and top-level state transition.
- “No secret leakage” became evidence across cookies, storage, URLs, assets, and logs.
- “Clean browser run” became zero unexplained errors rather than zero messages.
- “Tests pass” became separate protocol, component, static-integration, Docker, and Chrome evidence.

The broad principle is that authentication quality comes from minimizing where secrets and identity can flow while maximizing how clearly every state transition is defined and verified. A small authentication system can remain simple without being casual. Simplicity comes from one session mechanism, one current-user dependency, one frontend owner, and one consistent failure path; reliability comes from testing every boundary where those pieces meet.
