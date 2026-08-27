# Learnings from the UI MVP Implementation

## Executive summary

The main lesson from this implementation is that “serve an existing frontend” is not merely a file-copying task. It is an integration contract across four independently behaving systems:

- Next.js must produce a truly static artifact.
- FastAPI must serve that artifact without intercepting `/api/*` routes.
- Docker must build the frontend reproducibly but keep Node.js out of the runtime image.
- Tests must exercise domain logic, rendered components, static assets, and real browser input without confusing one layer for another.

The initial architecture was mostly correct: enable static export, add a frontend build stage, copy `out/` into the Python image, and preserve the existing board. What changed was the level of verification and the meaning of “current dependencies.” The implementation showed that successful compilation was only one boundary. Worker behavior, dependency peer ranges, browser resource requests, pointer-event semantics, Windows file locking, and test-runner discovery all required evidence-driven adjustments.

The best outcome came from preserving the simple product model while strengthening the integration boundaries around it.

## Initial approximation

My initial approximation for Part 3 was:

1. Set `output: "export"` in `next.config.ts`.
2. Pin the dependency versions already resolved in `package-lock.json`.
3. Add a Node builder stage to the Dockerfile.
4. Run `npm ci` and `npm run build` in that stage.
5. Copy `frontend/out` into FastAPI's static directory.
6. Limit Vitest to one worker to fix the reproduced hang.
7. Extend the existing reducer and component tests.
8. Run type checking, linting, tests, the static build, Docker checks, and browser verification.

This approximation was directionally correct. The static-export design, route ownership, Docker stage separation, and existing UI architecture survived without major redesign.

The approximation was incomplete in five important ways:

- I initially treated “latest” as a version lookup problem, but it became a compatibility-graph problem.
- I assumed browser drag automation would map directly to `dnd-kit`, but its pointer sensor does not use HTML drag events.
- I assumed a successful page load meant a clean browser runtime, but a missing icon still produced a console error.
- I assumed adding a second test runner would be isolated by directory, but Vitest also discovered Playwright's `*.spec.ts` file.
- I assumed the available browser controller would provide the final visual verification path, but the controller itself could not initialize in the host runtime.

The resulting implementation did not need more product features. It needed more precise boundaries and more faithful verification.

## How and why the approach changed

### 1. From “pin the newest packages” to “pin the newest compatible package graph”

Initial approach:

- Query npm for current releases and pin the newest version of each direct dependency.

Observed evidence:

- ESLint 10 conflicted with the peer ranges of plugins supplied by the current Next.js ESLint configuration.
- TypeScript 7 conflicted with `typescript-eslint`, which required a version below 6.1.
- npm could install by overriding the peers, but the resulting graph was explicitly unsupported.

Change:

- Retained the current Next.js version.
- Pinned ESLint `9.39.5` and TypeScript `6.0.3`, the newest versions compatible with the current Next.js lint stack.
- Regenerated and verified `package-lock.json`.

Why:

- “Latest” is not a useful goal when the ecosystem around a package has not yet adopted its newest major version.
- A peer override hides incompatibility; it does not resolve it.
- Reproducibility requires a valid dependency graph, not merely exact numbers.

Learning:

- The correct target is the newest mutually supported graph.
- Major-version freshness should never outrank explicit compatibility evidence.
- Lockfiles are useful only when the manifest and peer constraints agree with them.

### 2. From “the lockfile is enough” to clean-install verification

Initial approach:

- Copy exact versions from the existing lockfile and assume local installation represented a clean checkout.

Observed evidence:

- The local `node_modules` directory contained packages from earlier attempts.
- A running Next development server held the SWC native binary open, preventing `npm ci` from replacing it on Windows.
- An in-place installation completed but could not prove a clean installation from scratch.

Change:

- Identified the exact process holding the binary: Next's `start-server.js`.
- Did not stop a potentially user-owned development server.
- Reconciled the local installation in place for local checks.
- Used Docker's isolated frontend stage and `npm ci` as the authoritative clean-install test.

Why:

- Local environment state can conceal undeclared or stale dependencies.
- Native binaries behave differently on Windows when loaded by a running process.
- The clean build environment is stronger evidence than repairing an already-mutated dependency directory.

Learning:

- A lockfile plus `npm ci` in an isolated environment is the real reproducibility test.
- Do not kill an existing process until its ownership and relevance are known.
- When local state is contaminated, verify through a clean boundary rather than forcing cleanup around locked files.

### 3. From a generic multi-stage image to an explicit build/runtime contract

Initial approach:

- Add a Node stage, run the frontend build, and copy the output into the Python stage.

Observed evidence:

- This architecture worked, but only because Next.js emitted a self-contained `out/` directory.
- The final image did not need Node.js, source TypeScript, test files, npm caches, or `node_modules`.
- `.dockerignore` materially affected build-context size and cross-platform reliability.

Change:

- Made the frontend builder responsible only for dependency installation and static export.
- Copied only `/build/frontend/out` into `/app/backend/static`.
- Kept the final command as `python -m app`.
- Expanded `.dockerignore` to exclude npm/uv caches, test output, local builds, dependencies, databases, Git metadata, and secrets.

Why:

- A multi-stage build is most valuable when the stage boundary is treated as a security and deployment boundary.
- Static assets are the only required interface between the frontend build and backend runtime.

Learning:

- Design Docker stages around artifacts, not source trees.
- Copy the smallest meaningful artifact across the stage boundary.
- Verify the runtime process list; do not infer runtime simplicity from the Dockerfile alone.

### 4. From “mount static files” to explicit route ownership

Initial approach:

- Mount the Next.js export at `/` in FastAPI.

Risk discovered during implementation:

- A root static mount is broad enough to consume paths that would otherwise belong to API routes.
- The application depends on one same-origin service, so route ordering is part of the architecture.

Change:

- Kept `/api/health` and future API routers registered before the `/` static mount.
- Added integration checks for `/`, a real `/_next/static/*.js` asset, `/api/health`, and an unknown path.

Why:

- Serving a page successfully does not prove the API remains reachable.
- Serving an HTML file does not prove its referenced chunks resolve from the same origin.
- A 404 contract matters because silently returning `index.html` for every unknown path can hide broken asset URLs.

Learning:

- Route order is an ownership rule, not an implementation detail.
- Integration tests should verify the page, at least one referenced asset, the API namespace, and negative routing behavior.

### 5. From a broad Vitest pool to a deliberately small runner

Initial approach:

- Reproduce the existing Vitest hang and change only the cause.

Observed evidence:

- The machine reported 12 available logical CPUs.
- The default Vitest worker pool stalled before executing tests.
- The complete suite consistently ran when limited to one worker.
- The suite was small enough that parallelism did not provide useful throughput.

Change:

- Set `maxWorkers: 1` in `vitest.config.ts`.

Why:

- The problem was worker/process startup in the constrained Windows environment, not application logic.
- Increasing timeouts or rewriting tests would have treated symptoms rather than the cause.

Learning:

- More parallelism is not automatically faster or more reliable.
- Runner concurrency should match suite size and execution environment.
- When a suite hangs before test execution, investigate worker lifecycle before test code.

### 6. From one test namespace to explicit test-runner ownership

Initial approach:

- Put Playwright tests in `frontend/e2e` and expect Vitest to ignore them naturally.

Observed problem:

- Vitest's default discovery pattern also matched `board.spec.ts`.
- Running `npm test` attempted to execute Playwright's `test()` inside Vitest and failed.

Change:

- Explicitly excluded `e2e/**` and generated output directories from Vitest.

Why:

- Directory naming alone is not a contract unless the runner is configured to honor it.
- A repository with multiple runners must make test ownership unambiguous.

Learning:

- Every test file should have exactly one runner.
- Test discovery configuration is part of the test architecture.
- Always rerun the ordinary test command after introducing a second runner.

### 7. From reducer-only movement confidence to component and browser movement evidence

Initial approach:

- Rely on reducer tests for cross-column and same-column movement and add a component drag-completion test.

Observed limitation:

- Pure reducer tests prove state transitions but not that the component translates a drag result into the correct reducer action.
- A mocked component event proves callback wiring but not real pointer behavior.

Change:

- Kept reducer tests for deterministic movement rules.
- Added a component test that invokes drag completion and checks the rendered destination column.
- Added a desktop Chrome test using physical pointer movement.

Why:

- Each layer answers a different question:
  - Reducer: Is the state transition correct?
  - Component: Does drag completion dispatch the right transition?
  - Browser: Does the actual pointer interaction trigger drag completion?

Learning:

- Do not ask one test layer to prove behavior owned by another layer.
- Complex interactions deserve a verification ladder from pure logic to real input.

### 8. From HTML drag automation to pointer-sensor automation

Initial approach:

- Use Playwright's `locator.dragTo()` for the browser drag workflow.

Observed problem:

- The locator was first ambiguous because a card and its delete button both contained related accessible labels.
- After fixing the locator, `dragTo()` still did not move the card.
- `dnd-kit` was configured with `PointerSensor`, while `dragTo()` uses browser HTML drag behavior.

Change:

- Selected the exact sortable card by role and exact accessible name.
- Used mouse move, mouse down, an activation movement beyond the configured threshold, stepped travel to the target, and mouse up.

Why:

- Automated input must match the event model the application actually consumes.
- A syntactically plausible automation API may exercise the wrong browser mechanism.

Learning:

- Understand the interaction library's sensor model before choosing an automation primitive.
- “Drag and drop” is a product phrase, not a single DOM event model.
- Use exact accessible locators when nested controls share related names.

### 9. From “the page loaded” to a clean browser-runtime standard

Initial approach:

- Consider the browser check successful when the board rendered and workflows completed.

Observed problem:

- Both desktop and compact workflows completed, but the console reported a resource 404.
- Container access logs proved the missing resource was `/favicon.ico`.

Change:

- Added `frontend/app/icon.svg` using the Next.js App Router icon convention.
- Rebuilt the static export and container.
- Re-ran both Chrome projects with console and page-error collection.

Why:

- A missing secondary resource is still a deployment defect.
- Browser-console errors are often the earliest evidence of an incomplete static export.
- The correct response was to identify the resource, not to ignore generic 404 messages.

Learning:

- A successful visual render is not equivalent to a clean runtime.
- Collect console errors, page exceptions, and server 4xx logs during browser tests.
- Trace the exact failing URL before deciding whether an error is harmless.

### 10. From “responsive means it fits” to preserving the workspace model

Initial approach:

- Verify desktop and compact layouts with the same workflow.

Observed constraint:

- Five fixed Kanban columns are intentionally wider than a compact viewport.
- Squeezing all columns into the viewport would damage readability and violate the established design.
- A drag target in another column can be intentionally off-screen on compact layouts.

Change:

- Kept horizontal scrolling as the compact interaction model.
- Ran create, rename, delete, and task-count checks at compact width.
- Verified that the board's scroll width exceeds its client width and that an off-screen column can be brought into view.
- Kept pointer drag verification on the desktop project, where both source and target are simultaneously visible.

Why:

- Responsive design should preserve usability, not force every layout into the viewport.
- The correct mobile behavior for a multi-column workspace may be intentional overflow.

Learning:

- Responsiveness means the interaction remains understandable and operable.
- Horizontal scrolling is a valid product decision for fixed-column boards.
- Browser assertions should reflect the intended layout model instead of imposing a generic responsive pattern.

### 11. From one-off browser verification to a repository-owned regression test

Initial approach:

- Use the available in-app browser controller for visual and interaction checks.

Observed problem:

- The controller failed before reaching the application because its bundled runtime tried to redefine a protected global `process` property.
- The failure was repeatable and external to the project.

Change:

- Added Playwright Test as an exact development dependency.
- Used installed Chrome rather than downloading another browser.
- Added repeatable desktop and compact projects to the repository.

Why:

- The plan required browser evidence against the real FastAPI-served build.
- A repository-owned test is stronger long-term evidence than a one-time tool interaction.
- The fallback stayed within scope and did not require modifying application behavior.

Learning:

- Separate verification-tool failures from application failures.
- A blocked interactive tool can justify a repeatable automated fallback when the product still needs browser evidence.
- Prefer leaving behind a regression check over performing an undocumented manual pass.

### 12. From technical phase completion to user-visible milestone clarity

Initial approach:

- Follow the plan literally: Part 2 serves a temporary page, and Part 3 integrates the completed frontend.

Observed user expectation:

- The user reasonably expected the already-built frontend to appear once Docker was running.
- The temporary page was technically correct for Part 2 but visually looked like an incomplete result without plan context.

Change:

- Explained that `/api/health` only proves FastAPI responsiveness and that the temporary page was the Part 2 milestone.
- Continued with Part 3 only after explicit approval.
- Left the completed board running at the same URL for direct inspection.

Why:

- Internal phase boundaries are not self-explanatory to someone viewing the product.
- A milestone handoff should say what the user will see, not only what infrastructure exists.

Learning:

- Define every phase in both technical and visible terms.
- A correct implementation can still create confusion if the expected screen is not stated.
- Approval gates work best when verification locations and expected outcomes are explicit.

## What remained correct from the initial design

### Static export was the right frontend boundary

The board has no Next.js server-only behavior. A static export keeps all runtime APIs in FastAPI, avoids a second server, preserves same-origin requests, and makes the final image simpler.

### The existing component architecture did not need redesign

The integration did not require a new state framework or data layer. `KanbanBoard`, `BoardColumn`, `TaskCard`, and the reducer remained appropriate for the in-memory Part 3 scope.

### The product surface remained intentionally unchanged

Part 3 was infrastructure and verification work, not a redesign. Preserving the UI proved that integration phases should avoid incidental product changes.

### Multi-stage Docker was the right packaging model

The Node builder and Python runtime cleanly express the build/runtime separation. The final process evidence confirmed that the architectural intent matched the actual image.

### Layered tests produced complementary evidence

Reducer, component, integration, HTTP, Docker, and Chrome checks each found or prevented a different class of defect. No single layer was redundant.

## Rules, principles, and reusable concepts

### Product and milestone rules

1. Describe a milestone by what the user can see and do, not only by its internal architecture.
2. Keep approval gates aligned with numbered deliverables and stop before later-phase behavior.
3. Preserve the existing product surface during integration work unless a defect requires a visible change.
4. Do not use infrastructure completion as a substitute for product completion.
5. State temporary behavior explicitly so it is not mistaken for the final UI.

### Static application rules

6. Treat the static export directory as a versioned deployment artifact.
7. Do not add framework server features to a frontend whose runtime server is FastAPI.
8. Verify that exported HTML references assets that the runtime server can actually serve.
9. Test an unknown path so broken routing is not hidden by a blanket HTML fallback.
10. Keep runtime API URLs relative when frontend and backend share one origin.

### Route ownership rules

11. Register narrow API routes before a broad root static mount.
12. Test positive routes and negative routes at the same boundary.
13. Treat route order as part of the public application contract.
14. A successful root page does not prove API or asset routing is correct.

### Dependency rules

15. “Latest” means newest compatible graph, not highest individual version numbers.
16. Read peer ranges before adopting a new major release.
17. Never call a peer override a compatibility fix.
18. Pin direct dependencies and commit the regenerated lockfile together.
19. Prove reproducibility with a clean `npm ci`, preferably in an isolated environment.
20. Use registry evidence and actual installation output rather than memory about package compatibility.

### Docker rules

21. Build with Node.js; run with Python only.
22. Copy artifacts across stages, not entire build environments.
23. Keep secrets, caches, tests, dependencies, and local output outside the Docker context.
24. Verify the final process list and image contents instead of inferring them.
25. Rebuild from the lockfile after any manifest change.
26. A smaller build context improves speed, reliability, and secret hygiene.

### Testing rules

27. Give every test file exactly one runner.
28. Configure discovery explicitly when Vitest and Playwright coexist.
29. Match test concurrency to the suite and environment rather than CPU count alone.
30. Distinguish state-transition tests, component-wiring tests, integration tests, and real-input tests.
31. Re-run the ordinary default test command after adding specialized test tooling.
32. Test validation failures as well as successful form submissions.
33. Test both cross-column moves and same-column reorder behavior.
34. Verify a real generated asset, not only `index.html`.
35. Treat production build execution as part of the test suite.

### Browser automation rules

36. Choose automation primitives that match the application's event model.
37. HTML drag events and pointer-sensor drags are not interchangeable.
38. Use exact accessible roles and names when nested controls have related labels.
39. Collect console errors and page exceptions during successful workflows.
40. Correlate browser errors with server access logs to identify exact missing resources.
41. Run browser tests at representative layout widths, not only one desktop viewport.
42. Test the intended compact interaction model, including deliberate horizontal overflow.

### Environment and tooling rules

43. Identify which process owns a locked file before stopping anything.
44. Treat running processes and untracked files as potentially user-owned.
45. Separate application defects, operating-system constraints, and verification-tool defects.
46. When local state is unreliable, verify in an isolated container instead of forcing destructive cleanup.
47. When an interactive verification tool is blocked, leave behind the strongest repeatable alternative.
48. Document verification limitations and their replacements precisely.

### Security and hygiene rules

49. Search for the actual secret value without printing it.
50. Distinguish a secret value from the source code's environment-variable name.
51. Verify secrets are absent from image history, runtime files, and served assets.
52. Keep the API key server-side even before the AI feature is implemented.
53. Ensure browser test artifacts and traces are ignored by Git and Docker.

### Evidence rules

54. A page render, an HTTP 200, and a clean console are different pieces of evidence.
55. A test failure should be localized to application code, test code, runner configuration, or environment before fixing it.
56. Record the root cause before changing implementation behavior.
57. Re-run the affected layer and all dependent layers after each material fix.
58. Mark a plan item complete only when its relevant evidence exists.

## Compact implementation framework for future UI integration phases

Use this sequence when integrating an existing frontend into a backend runtime:

1. Define the artifact boundary and runtime route ownership.
2. Reproduce existing test failures before modifying the suite.
3. Pin the newest compatible dependency graph and regenerate the lockfile.
4. Run a clean dependency installation in isolation.
5. Produce the static artifact locally.
6. Test the artifact directly through the backend application factory.
7. Build the multi-stage image and inspect the final runtime process.
8. Verify root HTML, a referenced asset, an API route, and a missing route.
9. Run domain and component tests separately from browser tests.
10. Exercise real browser workflows using the interaction library's actual event model.
11. Check both desktop and compact layout behavior.
12. Fail browser tests on console errors and page exceptions.
13. Correlate failures with backend access logs before changing code.
14. Scan the final image and assets for secrets.
15. Re-run all relevant gates from the final exact state.
16. Document what changed, what remained intentionally unchanged, and what the user should inspect.
17. Stop at the approved phase boundary.

## Final perspective

The implementation became stronger without making the product more complicated. The board still has the same five columns, in-memory state, and focused interactions. The improvements were around certainty:

- certainty that dependencies form a supported graph;
- certainty that a clean checkout builds;
- certainty that FastAPI owns APIs while serving Next.js assets;
- certainty that Docker runs only the required process;
- certainty that drag and drop works through real pointer input;
- certainty that compact layouts remain usable;
- certainty that the browser console is clean;
- certainty that secrets do not cross into the client or image;
- certainty that each plan checkbox corresponds to evidence.

The broad principle is that integration quality comes from making boundaries explicit and then testing each boundary with the most faithful available evidence. Simplicity is preserved by keeping product behavior narrow; reliability is earned by being rigorous everywhere that narrow product touches another system.
