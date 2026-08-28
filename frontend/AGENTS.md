# Frontend guide

## Purpose and current state

`frontend/` is a client-rendered, statically exported Next.js App Router app named Flowboard. It authenticates against the FastAPI service before loading the signed-in user's persistent board from `/api/board`. All user-driven board changes are sent to the backend and reconciled with its canonical response.

The current UI implements:

- Exactly five horizontally arranged columns with fixed order.
- Inline column renaming.
- Cards with `title` and `details` only.
- Card creation, editing, and deletion.
- Pointer drag-and-drop within and between columns.
- Responsive horizontal scrolling on compact screens.
- Loading, empty, validation, session-expiry, and recoverable API error states.

## Structure

- `app/layout.tsx`: root metadata and global stylesheet import.
- `app/page.tsx`: client entry point; dynamically loads the board with server rendering disabled.
- `app/globals.css`: all global tokens, board/card styles, responsive rules, focus states, and reduced-motion handling.
- `components/KanbanBoard.tsx`: loads and owns canonical board state, serializes mutations, configures `dnd-kit`, and restores/refetches state when an optimistic move fails.
- `components/AuthenticatedApp.tsx`: checks/restores the cookie session, renders login and logout states, and gates the board.
- `components/BoardColumn.tsx`: renders a droppable column and owns temporary rename/add-form state.
- `components/TaskCard.tsx`: renders a sortable card with edit and delete actions.
- `components/EditCardDialog.tsx`: accessible modal for editing card title and details.
- `lib/board.ts`: board/card view types, test fixture data, reducer actions, ordering logic, and ID-to-column lookup.
- `lib/api.ts`: typed same-origin auth and board requests plus the centralized expired-session event.
- `test/boardFixture.ts`: frontend-only board API fixture used by component and drag tests.
- `lib/board.test.ts`: reducer and lookup unit tests.
- `components/KanbanBoard.test.tsx`: React Testing Library coverage for server loading and every board mutation, validation, retry, and error behavior.
- `components/KanbanBoard.drag.test.tsx`: optimistic move, canonical response, rollback, and refetch coverage.
- `e2e/board.spec.ts`: desktop and compact Chrome workflows against the FastAPI-served production export.
- `vitest.config.ts` and `vitest.setup.ts`: jsdom test configuration and DOM matchers.
- `next.config.ts`: enables `output: "export"`; `next build` writes the deployable site to `out/`.

## State and behavior

`KanbanBoard` is the only owner of `BoardState`. It loads the board with `GET /api/board`, sends rename/create/edit/delete operations through typed API helpers, and adopts each successful response as canonical state. One board write is allowed at a time. Drag completion uses `boardReducer` for an immediate visual move, then persists it; a failed move restores the previous state, reports the error, and refetches the board.

IDs are generated and preserved by the backend. `initialBoard` is not a runtime source; it remains only as reducer/test fixture data.

## Visual conventions

The UI uses CSS rather than a component framework. Preserve the variables in `app/globals.css`:

- Yellow `#ecad0a`
- Blue `#209dd7`
- Purple `#753991`
- Navy `#032147`
- Supporting gray `#888888`

The five-column desktop layout intentionally scrolls horizontally rather than collapsing columns. Compact layouts increase column width relative to the viewport and expose destructive controls that are otherwise shown on hover. Maintain visible focus states, labels, and reduced-motion support.

## Commands

Run commands from `frontend/`:

- `npm run dev`: local Next.js development server.
- `npm run build`: production build; this must become a static export for FastAPI.
- `npm run typecheck`: strict TypeScript check.
- `npm run lint`: ESLint.
- `npm test`: Vitest suite.
- `npm run test:watch`: interactive Vitest mode.
- `npm run test:integration`: build the static export and verify FastAPI serves its page, assets, health route, and 404s.
- `npm run test:e2e`: run the desktop and compact Chrome workflows against the FastAPI-served Docker build.

Use `npm ci` for reproducible installation from `package-lock.json`. Keep dependency versions and the lockfile synchronized.

Vitest is intentionally limited to one worker. Its default pool attempts to start workers based on all available logical CPUs and stalls in the constrained Windows test environment before executing this small jsdom suite.

## Change rules

- Follow the approved phase in `../docs/PLAN.md`; do not implement later phases early.
- Keep the frontend a static Next.js build. Runtime logic, authentication, persistence, and AI calls belong in FastAPI under `/api/*`.
- Use relative same-origin API URLs and never expose `OPENROUTER_API_KEY` or session secrets to frontend code.
- Keep exactly five columns and cards limited to title/details unless the root requirements change.
- Preserve the existing design language and responsive behavior while adding login, persistence, card editing, and chat.
- Add or update reducer, component, integration, and browser tests with each behavior change.
- Prefer small typed API helpers and existing React state patterns over introducing a state-management framework.
- Keep user-visible loading, validation, error, and expired-session states accessible.
