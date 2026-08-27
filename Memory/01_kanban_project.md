# Kanban Project Memory

## Project outcome

Built a complete MVP of a single-board Kanban project-management web application. The application is implemented as a modern, client-rendered Next.js app inside `frontend` and opens with populated dummy data.

## Business scope implemented

- One Kanban board named **Product roadmap**.
- Exactly five fixed columns: Backlog, Planned, In progress, In review, and Complete.
- Column names can be edited by selecting their headings.
- Cards contain only a title and details.
- New cards can be added to any column.
- Existing cards can be deleted.
- Cards can be reordered and moved between columns using drag and drop.
- The total task count updates after cards are added or deleted.
- No persistence, authentication, user management, archive, search, filtering, or other out-of-scope functionality was added.

## User interface

- Created a responsive, professional board interface using the required colors:
  - Accent yellow: `#ecad0a`
  - Primary blue: `#209dd7`
  - Secondary purple: `#753991`
  - Dark navy: `#032147`
  - Gray text: `#888888`
- Added a compact Flowboard brand header, board context, task count, colored column accents, card hover states, drag feedback, and focused form states.
- Added horizontally scrollable columns for compact and mobile viewports.
- Added keyboard focus styling and reduced-motion support.
- Used native system fonts so production builds do not depend on Google Fonts or another external font service.

## Technical implementation

- Next.js `16.3.3`
- React `19.2.8`
- TypeScript `6.0.3`
- `@dnd-kit` for drag-and-drop behavior
- Lucide React for interface icons
- Vitest, jsdom, and Testing Library for automated tests
- ESLint with the current Next.js flat configuration
- No backend or database is required for this MVP.

Important implementation files:

- `frontend/app/page.tsx`: client-only board entry point
- `frontend/app/layout.tsx`: metadata and root layout
- `frontend/app/globals.css`: full visual design and responsive behavior
- `frontend/components/KanbanBoard.tsx`: board state and drag-and-drop orchestration
- `frontend/components/BoardColumn.tsx`: column renaming and card creation
- `frontend/components/TaskCard.tsx`: sortable card and deletion behavior
- `frontend/lib/board.ts`: data types, dummy data, reducer, and column lookup logic
- `frontend/lib/board.test.ts`: reducer unit tests
- `frontend/components/KanbanBoard.test.tsx`: user-facing component tests
- `PLAN.md`: phased plan and success criteria
- `.gitignore`: excludes dependencies, Next.js output, coverage, logs, environment files, and TypeScript build information

## Automated validation

All automated project checks passed:

- ESLint: passed
- TypeScript type checking: passed
- Vitest: 10 of 10 tests passed across two test files
- Next.js optimized production build: passed
- Dependency audit during installation: zero vulnerabilities reported
- Live development server HTTP check: returned status `200`
- Final live runtime error log: clean

The tests cover:

- Preserving the fixed five-column structure
- Renaming columns
- Rejecting empty column names
- Adding cards
- Deleting cards
- Moving cards between columns
- Reordering cards within a column without duplication
- Resolving columns from card and column IDs
- Rendering the populated board
- Updating the visible total task count

## Defects found and fixed

- Fixed test isolation so rendered boards are cleaned up between component tests.
- Updated tests to target the correct task form when multiple Add task buttons are present.
- Replaced the legacy ESLint compatibility adapter with the native Next.js flat configuration.
- Removed remote Google Font loading after it caused offline production-build failures.
- Fixed a live Next.js hydration mismatch caused by generated drag-and-drop accessibility IDs by rendering the board explicitly on the client.
- Removed nonfunctional search, filter, and column-option controls to keep the interface within the requested MVP scope.
- Disabled Next.js automatic agent-rule file generation inside `frontend`.

## Development server

The development server was started with:

```bash
cd frontend
npm run dev -- --hostname 127.0.0.1 --port 3000
```

The app was available at `http://127.0.0.1:3000` at handoff time.

## Source control and GitHub

- Commit: `382e445c7940ece92049e5d93726701c8555de4c`
- Commit message: `Build Kanban board MVP`
- Branch: `main`
- Remote repository: `https://github.com/elkiniacode/vibecodingcourse_kanban`
- The branch was pushed successfully and configured to track `origin/main`.

The unrelated empty files `2.AGENTS.md`, `backend/AGENTS.md`, and `docs/PLAN.md` were deliberately not included in the Kanban MVP commit.

## Known verification limitation

The in-app Browser skill could not initialize because its runtime attempted to redefine the global `process` property. Direct desktop and mobile visual inspection and a browser-controlled drag-and-drop pass were therefore not completed. Component-level workflow tests, the production build, live HTTP responses, and live runtime logs were used for verification instead.

## Commands for future work

```bash
cd frontend
npm install
npm run dev
npm run lint
npm run typecheck
npm test
npm run build
```
