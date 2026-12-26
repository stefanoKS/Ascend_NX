# Instructions for agents working on Ascend NX

Read [STATUS.md](STATUS.md) and [PLAN.md](PLAN.md) first. Use the task ID to find your requirements in [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) and tests in [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md). Read the relevant workflow and architecture sections before editing. The lead also reads [docs/ORCHESTRATION.md](docs/ORCHESTRATION.md).

## Escalation review

Every specialist must obtain the lead’s confirmation **before** requesting expanded permissions or presenting any approval prompt to the owner. Send the exact proposed command, working directory, reason, affected files, side effects, failure and alternatives to Agent Lead and integration. Wait for a reply specific to that action. If the lead is unavailable, leave that action pending and continue independent work. Do not retry a blocked command through another route to evade approval.

The lead runs ordinary verification in the approved environment where possible and handles Git publication. Only the lead brings a necessary permission request to the owner, with context. A lead review never replaces a required owner approval. See [orchestration](docs/ORCHESTRATION.md).

## Current handoff

The owner added Windows installation (I0) and repository cleanup (C0) on 26 December. Preserve the [setup instructions](bat/README.md), [desktop icon](bat/AscendNX.ico), [single-file installer](bat/Install.bat) and working-copy shortcut. Only the lead refreshes the application revision for downloads, using the [two-commit procedure](HANDOVER.md#installation-and-updates). Installation checks must use disposable folders and desktop links. Keep local runtimes, settings, converted projects and vendor models out of Git.

The owner resumed usability, part commands and assembly verification on 25–26 December 2026. Use the [gate criteria](docs/usability/GATES.md) and [review](docs/usability/index.html). Check base commands first and the UR10e second. Read the [handover](HANDOVER.md), [file comparison](docs/HANDOVER-FILES.md) and [evidence notes](docs/VALIDATION.md) before touching the ignored prototype or starting a new test run. The separate cross-part prototype, distribution and drafting remain outside this assignment.

For a documentation-only request, check the written artifacts and links. Leave the program, runtime, tests, packages and recorded measurements alone. Keep [FEATURES.md](docs/FEATURES.md) stable because it contributes to the verification fingerprint. [ACTIONS.md](docs/ACTIONS.md) and [COVERAGE.md](docs/COVERAGE.md) describe the earlier generated register. See [current evidence](docs/usability/evidence/U4.json) and the [base command audit](docs/usability/BASE-COMMANDS.html) for this review.

## Repository layout

Start at the [source map](src/README.md). Application packages live under `src`. Keep existing top-level package imports, such as `from core.model import Document`. Use the [test guide](tests/README.md) and [verification guide](verification/README.md). Place example launchers in `examples`, user guides in `docs/guides` and published reports in `docs/reports`. Preserve the distinction between the tracked `runtime` scripts and the local `.runtime` data.

The installer code lives in `bat/setup`. The three Windows setup commands remain in `bat`. Use `runtime/entry.py` for source-tree commands and `bat/Launch.pyw` for the installed app. A new application package needs review in both `bat/setup/stage.py` and `verification/portable.py`.

## Product invariants

- M0 passed G4. For authorized implementation, run `./run.cmd test` and preserve the [datum evidence](docs/M0.md) before downstream changes. A passed gate does not authorize a new milestone.
- Follow the [ribbon design](docs/RIBBON.md) and [feature register](docs/FEATURES.md). Modeling, Curve, Surface and Assembly are ribbon tabs. Browsing them must preserve selections, caller, parameter values, preview, camera and undo history.

- Follow the [NX Modeling workflow](docs/WORKFLOWS.md). Keep the displayed assembly visible when the Work Part changes. Show the edit target and affected occurrences before a shared edit.
- Never turn agent assignments, backend workbenches or geometry types into separate user workflows. Expose shared commands through Home, dedicated tabs, search and selection menus. Never require a workspace switch, document handoff or geometry conversion.
- Support both section-first and feature-first input. Finish Sketch returns to the calling feature with its inputs intact, or to Modeling for a standalone sketch. Extrude and Revolve each handle solid and sheet output. Prove the uninterrupted W0 to W4 sequence on one fixture before accepting UI work.
- Match NX task flow using original code, artwork and wording. Use the local NX installation only as an optional, normally licensed reference. Do not change its settings, bundle its files or require it for build, test or execution.
- The application must work offline with no paid CAD license or server. Record exact dependency versions, provenance, notices and distribution terms. Do not add a commercial translator to meet a test.
- Preserve exact CAD geometry. A tessellated display mesh is never the saved model. Preserve shared definitions, occurrence paths and rigid transforms. Do not silently flatten an assembly.
- Keep edit history and mates in native projects. Use STEP for exchange. Never describe STEP import as restoration of the originating feature tree.
- Make preview disposable, Apply and OK atomic, Cancel lossless and undo predictable. Reject ambiguity instead of silently selecting a different face. Surface geometry and direct editing are required.
- Drafting is last. No drawing commands, sheet layouts, title blocks or drawing export before the M4 release gate. Sketch dimensions and model measurements belong to modeling.

## Working agreement

1. Check the actual workspace and existing changes. The Windows launcher is `run.cmd`. Use the [pinned runtime](runtime/README.md) and an isolated test profile.
2. Follow the current user request. A plan or a queued task alone does not start implementation. For implementation, pick the earliest dependency-complete item and state the acceptance test. For parallel work, use the agreed owners and task packets. Never start duplicate writers.
3. Preserve user work. Only touch assigned paths. Coordinate shared types and file formats with the lead first. Use small synthetic fixtures. Keep local installations, vendor binaries, private CAD files, credentials and user profiles outside versioned source.
4. Keep the model independent of UI labels and widget state. Use explicit units and coordinate frames. Follow [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/EXCHANGE.md](docs/EXCHANGE.md). Propose changes with a failing example and a migration or rollback path.
5. Verify the happy path, an invalid input, undo or cancellation, and save/reopen as relevant. Report exact commands, build versions and results. Mark unavailable checks **not run**. Passing an in-process round trip alone cannot establish NX compatibility.
6. Give the lead the handoff described in [docs/ORCHESTRATION.md](docs/ORCHESTRATION.md). The lead integrates, reruns cross-module tests, updates status and records decisions. Keep the project usable by a single agent working through the same queue.

## Evidence rule

An item is complete when the specified user action works and its evidence is reproducible. A visible button, mock display or successful file write alone cannot close a task. Never mark a phase passed because the plan describes it.
