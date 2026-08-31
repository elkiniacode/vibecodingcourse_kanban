# Learnings from the Kanban Project

## Executive summary

The central lesson from this project is that a small product scope does not automatically make the implementation trivial. The Kanban feature set was intentionally narrow, but delivering it well still required careful decisions about state modeling, interaction design, client rendering, accessibility, dependency behavior, testing, build reproducibility, and repository hygiene.

The best results came from keeping the product model simple while applying strong verification around it. Most changes during implementation did not add features. They removed ambiguity, eliminated false affordances, improved reliability, or aligned the technical design more closely with the stated MVP.

## Initial approximation

My initial approximation was:

1. Scaffold a standard Next.js application in `frontend`.
2. Represent the board as five columns containing arrays of cards.
3. Use a reducer for add, delete, rename, and move operations.
4. Use `@dnd-kit` for drag and drop.
5. Build a polished responsive interface using the supplied color palette.
6. Add reducer and component tests.
7. Run linting, type checking, tests, a production build, and browser verification.
8. Leave the development server running.

This was directionally correct. The core state model and component boundaries survived implementation with little change. The inaccurate part of the approximation was assuming that standard library setup and successful component tests would be enough to predict production and live-runtime behavior.

Several problems only appeared at later boundaries:

- The latest ESLint and Next.js versions expected a different configuration style than the initial compatibility-based setup.
- Remote fonts made an otherwise static production build dependent on network access.
- Drag-and-drop accessibility IDs produced a hydration mismatch in the live Next.js runtime.
- Test cleanup behavior differed from the initial assumption and allowed rendered boards to accumulate between test cases.
- Some visually familiar controls implied functionality that the MVP explicitly excluded.
- The in-app browser automation runtime failed independently of the application, requiring a clear distinction between application defects and tooling limitations.

## How the implementation changed

### 1. From a generic Next.js scaffold to an explicitly client-rendered board

Initial approach:

- Render the client component through the normal App Router page boundary.

Observed problem:

- The live development server reported a hydration mismatch in generated `@dnd-kit` accessibility IDs. The server-produced identifier did not match the identifier created on the client.

Change:

- The page was made client-side and the board was dynamically loaded with server-side rendering disabled.

Why:

- The business requirements explicitly requested a client-rendered application with no persistence or server-dependent behavior.
- Disabling server rendering for this interaction-heavy board was simpler and more correct than introducing workarounds for deterministic drag-and-drop IDs.

Learning:

- Rendering strategy should follow the product's actual needs. Server rendering is not automatically valuable for every Next.js screen.
- A technically available framework feature should not be kept when it creates complexity without providing product value.

### 2. From remote typography to a reliable native font stack

Initial approach:

- Use Google Fonts through `next/font` for a more distinctive visual identity.

Observed problem:

- The optimized production build failed because the restricted environment could not download the font assets.

Change:

- Replaced remote fonts with a carefully chosen native system font stack.

Why:

- A build should be reproducible without depending on an unrelated external service.
- The visual benefit of remote typography was smaller than the reliability cost for this MVP.

Learning:

- Build-time network dependencies are still production dependencies.
- Visual polish should not undermine reproducibility.
- Native fonts are often the correct choice for focused internal-style applications.

### 3. From legacy ESLint compatibility to native flat configuration

Initial approach:

- Use `FlatCompat` to load the familiar Next.js ESLint presets.

Observed problem:

- The current Next.js and ESLint packages already exposed native flat configurations. Wrapping them through the compatibility layer caused a circular-structure failure.

Change:

- Imported the Next.js core web vitals and TypeScript flat configurations directly.
- Removed the unnecessary compatibility dependency.

Why:

- The native configuration was both simpler and aligned with the installed versions.

Learning:

- “Latest dependencies” requires using the latest configuration idioms as well as the latest package versions.
- Compatibility layers should be removed once the underlying ecosystem supports the target model directly.
- When a configuration error is structural, simplify before adding overrides.

### 4. From assumed test isolation to explicit cleanup

Initial approach:

- Rely on Testing Library's usual automatic cleanup behavior.

Observed problem:

- Multiple board instances accumulated between tests, producing duplicate accessible names and misleading failures.

Change:

- Registered explicit cleanup after every Vitest test.
- Improved queries so tests targeted the relevant form rather than a globally duplicated button label.

Why:

- Tests should be isolated by construction, not by an implicit framework assumption.
- The interface correctly contains multiple Add task buttons, so tests need to express which column form they mean.

Learning:

- A failing test may reveal a test-harness problem instead of an application defect.
- Good test queries mirror user context, not just visible text.
- Explicit lifecycle behavior is preferable when runner conventions are uncertain.

### 5. From familiar decorative controls to strict MVP affordances

Initial approach:

- Include common dashboard icons such as search, filters, and column options to make the header feel complete.

Observed problem:

- These controls suggested features that were explicitly out of scope and did not perform any action.

Change:

- Removed the nonfunctional search, filter, and column-option controls.

Why:

- A beautiful interface should also be honest.
- A control without behavior creates confusion and damages trust.
- The requirements prioritized simplicity and prohibited search and filtering.

Learning:

- Do not confuse visual familiarity with good UX.
- Every visible affordance creates a promise.
- Removing a misleading control is often a larger UX improvement than styling it.

### 6. From broad validation to layered validation

Initial approach:

- Run all validation after implementation and treat passing tests as the primary indicator of correctness.

Observed problem:

- Different defects appeared at different boundaries:
  - Reducer tests validated state transitions.
  - Component tests validated user-facing workflows.
  - The production build exposed remote font and configuration problems.
  - The live server exposed the hydration mismatch.
  - HTTP and runtime logs validated that the final server was healthy.

Change:

- Treated each validation layer as a distinct source of evidence.
- Re-ran the complete quality suite after material fixes.

Why:

- No single test layer represented the entire application lifecycle.

Learning:

- Confidence is cumulative and boundary-specific.
- A passing unit suite does not imply a successful build.
- A successful build does not imply clean hydration in development.
- Every material fix should be followed by proportional regression testing.

### 7. From “browser failure” to separating product and tooling evidence

Initial approach:

- Complete interaction and responsive verification through the in-app browser tool.

Observed problem:

- The browser tool failed during its own initialization because it attempted to redefine the global `process` property.

Change:

- Preserved the running application.
- Verified live HTTP responses and runtime logs.
- Relied on reducer and component workflow tests for functional evidence.
- Documented direct browser visual verification as incomplete instead of claiming it had passed.

Why:

- The browser initialization error was external to the Kanban code.
- Substituting unsupported tooling or hiding the limitation would weaken the reliability of the handoff.

Learning:

- Always distinguish an application failure from a verification-tool failure.
- Do not convert incomplete evidence into a success claim.
- When one validation path is blocked, collect the strongest remaining evidence and state the gap precisely.

### 8. From “commit everything” to intentional repository boundaries

Initial approach:

- Commit and push the completed project after validation.

Observed problem:

- Empty, unrelated files and directories appeared in the working tree after the implementation.

Change:

- Staged only the known Kanban project files.
- Inspected and excluded unrelated empty placeholders.
- Ran a staged whitespace check before committing.
- Repointed the template repository remote to the user's requested GitHub repository and pushed `main` normally without force.

Why:

- A repository commit should represent an intentional change set, not every file that happens to exist locally.

Learning:

- `git add .` is not a review strategy.
- Untracked files should be treated as potentially user-owned until their origin and relevance are known.
- Review the staged diff, not only the working-tree diff.
- Normal push semantics should be preferred over destructive history replacement.

## What worked well from the initial design

### The reducer-based state model

The board remained simple because all meaningful changes were represented by four explicit actions:

- Rename a column
- Add a card
- Delete a card
- Move a card

This model made the no-persistence requirement natural. It also made core behavior independently testable without rendering the interface.

### Fixed columns with variable cards

Representing the board as an ordered array of exactly five columns matched both rendering and business rules. The application never needed column creation, deletion, or reordering logic.

### Small component boundaries

The final component responsibilities were clear:

- `KanbanBoard` owns board state and drag orchestration.
- `BoardColumn` owns transient rename and add-card form state.
- `TaskCard` owns the sortable card presentation and delete control.
- `board.ts` owns domain types, initial data, and state transitions.

This was enough separation for readability and testing without introducing stores, service layers, contexts, or other unnecessary abstractions.

### Dummy data as design material

Realistic dummy tasks made it possible to judge density, hierarchy, wrapping, column balance, and card detail length from the beginning. Dummy data was not only content; it was part of UI validation.

## Rules and principles derived from the project

### Product-scope rules

1. Implement the requested product, not the category stereotype.
2. Treat “no more functionality” as a hard requirement.
3. Every visible control must perform a real, in-scope action.
4. Prefer removing misleading affordances over leaving decorative placeholders.
5. Fixed business constraints should become structural constraints in the data model.

### Architecture rules

6. Choose the simplest state model that directly expresses the domain operations.
7. Keep persistent and server architecture out of a product that explicitly requires neither.
8. Give each component one clear level of responsibility.
9. Do not add abstractions before repeated complexity demonstrates a need for them.
10. Align rendering strategy with the screen's actual behavior, not framework fashion.
11. When a component is inherently client-only, declare that boundary explicitly.

### Dependency and configuration rules

12. Installing the newest version also means adopting its current conventions.
13. Prefer native configuration over compatibility adapters.
14. Remove dependencies that become unnecessary after simplification.
15. Treat build-time network access as an operational dependency.
16. A reliable native alternative is often better than a fragile aesthetic dependency.
17. Keep the lockfile so “latest at creation time” becomes reproducible later.

### UX rules

18. Polish comes from hierarchy, spacing, feedback, and restraint more than feature count.
19. A small interface can still require careful empty, hover, focus, drag, and responsive states.
20. Accessibility labels improve both usability and testability.
21. Repeated labels are normal in contextual interfaces; tests and automation must use surrounding context.
22. Responsive Kanban boards often work better as intentional horizontal workspaces than squeezed five-column grids.
23. Motion should communicate state and respect reduced-motion preferences.
24. Destructive actions should be discoverable without dominating the primary workflow.

### State-management rules

25. Make state transitions pure whenever possible.
26. Normalize user-entered names before committing them to state.
27. Make movement logic remove before insert so a card cannot be duplicated.
28. Test movement both across containers and within the same container.
29. Preserve fixed structural invariants through every reducer action.

### Testing rules

30. Test domain logic separately from rendered workflows.
31. Make test cleanup explicit when runner behavior is uncertain.
32. Query the interface the way a user identifies the target: by accessible name and context.
33. A test failure is evidence to investigate, not proof that application logic is wrong.
34. Run lint, types, tests, build, and live-runtime checks because they catch different classes of defects.
35. Re-run the entire relevant suite after fixing a cross-cutting issue.
36. Record exactly what was and was not verified.

### Build and runtime rules

37. The production build is a test, not merely a packaging command.
38. Development runtime logs can expose hydration defects that component tests cannot.
39. A successful HTTP response is useful evidence, but it does not replace interaction testing.
40. Eliminate avoidable external dependencies from the critical build path.
41. Leave the requested development environment in a verifiably usable state.

### Tooling and evidence rules

42. Separate product failures, environment failures, and tool failures in reports.
43. Never claim a verification step passed when the tool never reached the application.
44. When blocked, gather independent evidence from the remaining layers.
45. Document limitations in terms of their impact, not only their error message.

### Source-control rules

46. Inspect untracked files before staging them.
47. Stage an intentional file set instead of assuming the whole working tree belongs to the task.
48. Run staged diff and whitespace checks before committing.
49. Use a commit message that describes the delivered outcome.
50. Change remotes deliberately and verify branch tracking after pushing.
51. Avoid force pushes unless history replacement is explicitly required and authorized.

## Compact decision framework for future MVPs

When implementing a similar project, use this sequence:

1. Translate each requirement into a visible behavior or invariant.
2. Identify the explicitly excluded features and remove their affordances.
3. Model only the state transitions required by those behaviors.
4. Choose component boundaries that follow state ownership.
5. Build realistic dummy data early enough to influence the design.
6. Add unit tests for invariants and component tests for user workflows.
7. Validate configuration against the installed library versions.
8. Remove build-time network dependencies unless they are truly necessary.
9. Run the optimized build before calling the implementation complete.
10. Run the application and inspect runtime errors separately from build output.
11. Re-test after fixes instead of assuming a local change is isolated.
12. Review the exact Git change set before committing and pushing.
13. Report unresolved verification gaps with precision.

## Final perspective

The final Kanban app became better mainly through subtraction and alignment:

- Subtracting unsupported features and false controls
- Subtracting a legacy configuration adapter
- Subtracting a remote font dependency
- Subtracting unnecessary server rendering
- Aligning state operations with the fixed MVP rules
- Aligning tests with accessible user context
- Aligning claims with the evidence actually collected

The broader principle is that professional simplicity is achieved, not assumed. A small application feels polished when its product boundaries, code structure, interface promises, tests, build process, and handoff evidence all agree with one another.
