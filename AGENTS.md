# Instructions for agents working on Ascend NX

Read [STATUS.md](STATUS.md) and [PLAN.md](PLAN.md) first. Use the task ID to find your requirements in [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) and tests in [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md). Read the relevant workflow and architecture sections before editing. The lead also reads [docs/ORCHESTRATION.md](docs/ORCHESTRATION.md).

## Standing delegation

The owner authorizes the lead to use all three project specialists together for requested Ascend NX work. Start native Codex subagents for new assignments and verify their live status. The owner can work through the lead alone. The named ChatGPT Work conversations below contain prior assignments and handoffs. Check for active work there before assigning the same files. No fresh owner confirmation is needed for routine delegation within the requested scope.

| Specialist | First responsibility | Evidence to return |
| --- | --- | --- |
| Agent Backend and geometry selection | Resolve the selected edges, regions, faces and occurrence references. | A failing part, independently calculated measurements, a valid parent edit and an invalid edit with unchanged state. |
| Agent Frontend and command dialogs | Trace actual pointer and keyboard input from command entry to the preview and dialog result. | The first unexpected gesture, active field, highlight, undo depth, cancellation and native reopen. |
| Agent Icons and visual consistency | Check artwork, labels and feedback in the real command and viewport. | Captures at command size, language, theme, scale, click targets and a concrete comparison. |

The lead defines one shared fixture, a baseline and a distinct set of paths per writer. Keep independent verification read-only against a frozen candidate. Reuse a specialist for verification only after their writing assignment ends. If a role is unavailable, the lead covers that work or assigns an equivalent available verifier. Never duplicate a running assignment. Follow [the team procedure](docs/ORCHESTRATION.md#running-a-shared-review) for handoffs and publication.

Current owner instructions govern work limits and pauses. Keep changing account balances, temporary permissions, private thread identifiers and local project data out of version control. The lead retains responsibility for scope, integration and verification.

## Escalation review

Every specialist must obtain the lead’s confirmation **before** requesting expanded permissions or presenting any approval prompt to the owner. Send the exact proposed command, working directory, reason, affected files, side effects, failure and alternatives to Agent Lead and integration. Wait for a reply specific to that action. If the lead is unavailable, leave that action pending and continue independent work. Do not retry a blocked command through another route to evade approval.

The lead runs ordinary verification in the approved environment where possible and handles Git publication. Only the lead brings a necessary permission request to the owner, with context. A lead review never replaces a required owner approval. See [orchestration](docs/ORCHESTRATION.md).

## Current handoff

**Holiday pause after U21 · 28 December 2026 UTC.** Wait for the owner to request more work. There is no scheduled restart. When work resumes, start with [the seven cases and the STEP boundary](HANDOVER.md#u21-results). The proposed next comparison is [U22](HANDOVER.md#next-checkpoint). Preserve the [U13–U21 checklists](docs/usability/GATES.md) for navigation, selection and integration. Keep a newly reported part failure ahead of planned surface, visual and assembly follow-ups.

1. Read the [current handover](HANDOVER.md), [status](STATUS.md), [plan](PLAN.md), [evidence limits](docs/VALIDATION.md) and [checkpoints](docs/usability/GATES.md). The [23 December comparison](docs/HANDOVER-FILES.md) is a historical record of different paths. Keep the ignored cross-part prototype separate.
2. Reconcile `main`, upstream and working changes with the [U21 record](docs/usability/evidence/U21.json), [named tests](docs/usability/U21-CHECKS.html) and [installer receipt](docs/usability/evidence/U21-install.json). The normalized source fingerprint covers the installer pin. The application commit, pin commit and later evidence commits have distinct purposes. Run `python -IB -X utf8 docs/usability/audit_u21.py --git-archive` on the recorded checkout before changes. Keep the U20 baseline and downloads with their original revision. Never copy stale trial files over a working checkout.
3. Check the requested command in the [comparison](docs/usability/U21-COMMANDS.html), [input inventory](docs/usability/SELECTION-REVIEW.html), [next comparison plan](docs/usability/PARITY-PLAN.md), [operator checks](docs/ACCEPTANCE.md#operator-review-checks) and its source. Start with a reproducible part workflow. The UR10e is a second verification. Leave drafting, the prototype and distribution on hold unless explicitly authorized and eligible.
4. Claim one bounded set of files. The lead owns shared contracts and the final integration. For parallel work, agree on paths, fixture, baseline, acceptance case and escalation procedure before editing. No extra agent or scheduled restart is required.
5. For documentation-only requests, verify the edited pages, links, examples and attributions. Leave program, runtime, tests, packages and recorded measurements unchanged. Keep [FEATURES.md](docs/FEATURES.md) stable because it is a verification input. [ACTIONS.md](docs/ACTIONS.md) and [COVERAGE.md](docs/COVERAGE.md) are dated discovery records. Regenerate current review pages from [their sources](docs/usability/GATES.md#review-package).

Use the [U21 results by role](docs/ORCHESTRATION.md#u21-assignments-and-follow-up) to find the last working case for each specialist. Carry forward the first unresolved difference and explain any failed checks in the handover.

Run `python -IB -X utf8 docs/usability/check_new_model.py` both with its default pointer inputs and with `--typed`. Use `--chain` for the separate [two-leg profile](docs/usability/U21-PATHS.html). Preserve the default camera and the hidden Absolute CSYS in these runs. The illustrated part deliberately exposes both frames. Check label clearance at the origin, Shift-click and Shift+Enter in a drawing, and Shift removal in a collector. Reopen a spline after translating a circle by its diameter and retrimming an arc across the old endpoint. Keep the ambiguous legacy reference blocked until the operator chooses the intended point.

For an open Extrude, distinguish the unoffset sheet from a [solid wall](docs/usability/U21-PATHS.html#wall). Use the same two legs, 5 mm travel and 1 mm total thickness. Check the 100 mm² sheet, 100 mm³ solid and 250 mm² solid surface area in the correct units. Test offset removal in the same edit and preserve a pre-existing uncapped wall. Keep the [negative and edit tests](tests/extents/test_wall_output.py) and switch between English and Japanese while an angle, offset or invalid thickness is active. Report the first inconsistent control or unexpected shape.

For selection changes, check **real input** at both ends. Press and release across the active row, actual view or navigator. Confirm highlighted topology, geometry, saved references, correct undo depth, the effect of an invalid next pick, **Cancel**, a stale menu, the next command and native reopen. Preserve Ctrl multi-select on names and keep the history and visibility controls separate. Use `.\run.cmd check-picks` with a fresh output path, then verify the affected behavior with a real feature. Never accept a field solely because its options window opens. For Stop at Intersection, preserve the selected side, the cutting edge and the crossing on that edge. Include the [three-cutter case](docs/usability/evidence/U10-span.json) and the equal-length spline regression in [section tests](tests/extents/test_section_intent.py).

Preserve [setup](bat/README.md), the [icon](bat/AscendNX.ico), [single-file installer](bat/Install.bat) and the development shortcut. Only the lead refreshes downloads, using the [two-commit procedure](HANDOVER.md#installation-and-updates). Use disposable profiles, installations and desktop links. Keep vendor binaries and CAD, user settings, converted projects and raw local logs outside Git.

For [U13–U21](docs/usability/index.html), start with the [selection guide](docs/usability/SELECTION-GUIDE.md). Distinguish a suggested owner from an accepted pick. Verify the saved region, source order and per-seed rules where supported on native reopen. For explicit extraction, verify the individual face or edge references. Compare the active row with the highlighted geometry. A preview or a dimension editor must never intercept an input that is still waiting for its pick.

For the retained U18–U20 scenarios, run `python -IB -X utf8 docs/usability/replay_selection.py --display` after preparing the pinned runtime. It writes a fresh isolated directory and compares nine reports. Include the delayed and immediate picks, Shift removal, right-click rule change, native reopen, lost edge rejection, origin rail, moved seam, Qt pointer recipients and active language. Do not infer rule persistence from an explicit list of saved edges. Keep the selection strip, floating host and shared menus under one writer.

Run `python -IB -X utf8 docs/usability/check_part_flow.py` for U21. Keep the controls, paths and measurements aligned in the [operator guide](docs/usability/SELECTION-GUIDE.md). Verify the hover, actual press recipient, support, tangent side, curve points and flat and curved sheets. After the second Extrude, compare Show, Ctrl-click Now and native reopen. Preserve a pending selection on a canceled internal sketch. Recheck the [spline reference](docs/usability/U21-SPLINES.html) with `python -IB -X utf8 docs/usability/check_spline_reference.py` after a curve change. The reference inputs are synthetic. No Siemens installation is required for replay.

Use `python -IB -X utf8 docs/usability/check_new_model.py --contacts` to verify the [five saved contacts](docs/usability/U21-WALK.html#contacts). Preserve the [fixed-pixel comparison](docs/usability/evidence/U21-fractional.json). Check the actual fractional position from the view at 125% and 175%. Record whether move, press and release reached the same pixel and control. Use the [installed input check](docs/usability/check_installed_picks.py) on the staged application folder. For signed offsets, use [the 14-case replay](docs/usability/check_offset_reference.py). Verify both side and volume. Reversing one direction must change the wall. Reversing both must restore it. Keep the two NXOpen differences visible and preserve existing projects.

For the next comparison, see U22 in [the plan](docs/usability/PARITY-PLAN.md). A native Codex subagent has an explicit assignment and a returned result. A discussion with the same display name does not establish that work is running or complete. Avoid duplicate writers and keep account, session and chat identifiers private.

Run the two [configured display checks](verification/README.md#repeat-the-display-checks) before signing off a gesture change. Merely increasing the scale on Qt's tiny default virtual screen can place the projected cursor outside the display. Capture the logical size and verify the actual event recipient. Keep failed runs distinct from corrected evidence. Rebuild any affected reports on the same frozen source as the installer.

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
6. Give the lead the handoff described in [docs/ORCHESTRATION.md](docs/ORCHESTRATION.md). The lead integrates authorized changes, reruns cross-module tests, updates status and records decisions. Keep the project usable by a single agent working through the same queue.

## Evidence rule

In reports, distinguish Finder and menu routes, open and cancel checks, create and undo, saved edit previews, parameter changes, independent STEP returns and physical operator acceptance. Preserve measured scope and identifiers. Record failures against their original build and link the replacement result. Each HTML checkpoint must state current behavior, the next check and any user input needed.

An item is complete when the specified user action works and its evidence is reproducible. A visible button, mock display or successful file write alone cannot close a task. Never mark a phase passed because the plan describes it.
