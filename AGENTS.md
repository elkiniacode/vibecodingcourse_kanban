# The Project Management MVP web app

## Business Requirements

This project is building a Project Management App. Key features:
- A user can sign in
- When signed in, the user sees a Kanban board representing their project
- The Kanban board has fixed columns that can be renamed
- The cards on the Kanban board can be moved with drag and drop, and edited
- There is an AI chat feature in a sidebar; the AI is able to create / edit / move one or more cards

## Limitations

For the MVP, there will only be a user sign in (hardcoded to 'user' and 'password') but the database will support multiple users for future.

For the MVP, there will only be 1 Kanban board per signed in user.

For the MVP, this will run locally (in a docker container)

## Technical Decisions

- NextJS frontend
- Python FastAPI backend, including serving the static NextJS site at /
- Everything packaged into a Docker container
- Use "uv" as the package manager for python in the Docker container
- Use OpenRouter for the AI calls. An OPENROUTER_API_KEY is in .env in the project root
- Use `openai/gpt-oss-120b` as the model
- Use SQLLite local database for the database, creating a new db if it doesn't exist
- Start and Stop server scripts for Mac, PC, Linux in scripts/

## Starting Point

A working MVP of the frontend has been built and is already in frontend. This is not yet designed for the Docker setup. It's a pure frontend-only demo.

## Color Scheme

- Accent Yellow: `#ecad0a` - accent lines, highlights
- Blue Primary: `#209dd7` - links, key sections
- Purple Secondary: `#753991` - submit buttons, important actions
- Dark Navy: `#032147` - main headings
- Gray Text: `#888888` - supporting text, labels

## Coding standards

1. Use latest versions of libraries and idiomatic approaches as of today
2. Keep it simple - NEVER over-engineer, ALWAYS simplify, NO unnecessary defensive programming. No extra features - focus on simplicity.
3. Be concise. Keep README minimal. IMPORTANT: no emojis ever
4. When hitting issues, always identify root cause before trying a fix. Do not guess. Prove with evidence, then fix the root cause.

## Learnings for past implementations

1. **Keep scope, architecture, and UI promises aligned.** Translate requirements into explicit behaviors and invariants, implement only the state and abstractions they require, and remove controls or infrastructure that imply unsupported features. Describe each milestone by what the user can see and do, and stop at its approval boundary.
2. **Diagnose with evidence before changing code.** Reproduce failures and determine whether the root cause belongs to application logic, tests, dependencies, protocols, the operating system, or verification tooling. Test semantic contracts rather than incidental formatting, apply the narrowest root-cause fix, and never change product behavior to conceal an environment or test-harness problem.
3. **Verify every boundary with the most faithful layer.** Use domain tests for invariants, component tests for UI state and wiring, integration tests for route and artifact contracts, production builds for packaging, and real browser/container checks for input, refresh, responsive behavior, logs, and runtime errors. Match automation to the application's actual event model, assert expected failures precisely, rerun dependent layers after material changes, and mark work complete only when the relevant evidence exists.
4. **Make delivery reproducible, minimal, and secure.** Choose the newest mutually compatible dependency graph, pin direct dependencies and lockfiles, prove clean installation in isolation, and pass only required artifacts across build/runtime boundaries. Minimize identity and secret flow, verify sensitive values are absent from cookies, storage, URLs, logs, images, and static assets as applicable, and preserve user-owned processes, files, data, and unrelated working-tree changes.

## Working documentation

All documents for planning and executing this project will be in the docs/ directory.
Please review the docs/PLAN.md document before proceeding.
