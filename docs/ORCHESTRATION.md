# Orchestrating implementation

**Current assignment, 26 December 2026.** The owner resumed the shared usability and modeling work after the [holiday handover](../HANDOVER.md). Keep the [prototype comparison](HANDOVER-FILES.md) separate from production verification. The [checkgates](usability/GATES.md) specify the order and reviews.

| Role | Scope |
| --- | --- |
| Agent Lead and integration | Own shared files, acceptance checks, reviews, permission requests and Git publication. |
| Agent Frontend and command dialogs | Command windows, interactive sketch controls, Through Curves, Through Curve Mesh and their tests. |
| Agent Backend and geometry selection | Selection rules, edge details, Swept, Sweep Along Guide and their tests. |
| Agent Icons and visual consistency | Tool imagery, ribbon checks, Thicken, pattern options and their tests. |

### Lead confirmation before escalation

Each specialist acknowledges this rule on assignment. Before asking for expanded permissions or triggering an approval prompt, give the lead the full proposed command with arguments, working directory, purpose, affected files, side effects, error and available alternatives. Wait for confirmation specific to that action. Do not ask the owner directly, retry a blocked action or treat an earlier unrelated approval as authorization. Continue independent tasks. If a prompt is already pending, report it to the lead immediately without repeating it.

The lead reviews the request, uses an ordinary local check when that suffices, and explains any remaining approval need to the owner. Mandatory owner approval still applies. Specialists do not stage, commit, push, change the local NX installation or distribute CAD files. Include outstanding requests and dispositions in each handoff.

On 26 December the front end, geometry and icons specialists each confirmed this sequence. The front-end request concerned a local evidence sheet. It required no repository push. All three returned their work without an outstanding approval request. Future packets carry the same precondition.

**Previous integration team** · The lead owns the shared work session, document, edit transactions, exchange, cross-module tests and release package. Three agents own curves and surfaces, parts and sketches, and assembly positioning respectively. Each records independent fixtures and failure cases in its assigned paths. Shared dispatch changes are coordinated with the lead. Use [the action log](ACTIONS.md) and [coverage limits](COVERAGE.md) when selecting further work. Verification snapshots are isolated from ongoing changes. Rerun discovery after integration on a stable tree.

**Original startup sequence** · Start with one lead and one subagent. One agent builds the datum tools while the other calculates the expected results independently. This catches sign, unit and coordinate-frame errors early. Four agents are useful only after the contracts are stable. Treat four as a peak including the lead. The application has many command families, but its shared document, geometry and selection contracts need few writers. Assign work by change boundary instead of assigning one agent per ribbon tab.

| Phase | Total active | Lead | Subagents and independent evidence |
| --- | ---: | --- | --- |
| Planning, complete | 1 | Documentation | None |
| F0 | 1 | Choose trial environment, ownership and document contract | None until the shared contract exists. |
| G1 to G4 | 2 | Own the reference engine, datum editing and integration | One verifier independently computes T00, tests invalid input, undo and reopen. No sketch work. |
| F1 to F4 | Up to 4 | Review datum consumers, integrate and choose the platform | One workspace specialist, one geometry specialist, one assembly and exchange specialist. They work on separate paths after G4. |
| V1 to V5 | 3 to 4 | Own the transaction and persistence rules | UI and geometry implement the first fixture. Add placement and exchange when the model contract is stable. |
| M2 | Up to 4 | Own shared feature and reference contracts | One handles curve and sweep math, one owns solids and regeneration, one tests interaction and numerical geometry. |
| M3 | Up to 4 | Integrate occurrence paths and review failures | One handles constraints, one handles product structure and STEP, one implements or verifies contextual editing. |
| M4 | 2 to 3 | Freeze scope and verify offline release | Independent QA plus a packaging specialist when needed. |
| Expansion and drafting | 2 to 4 | Assign each wave independently | Use domain specialists as required. Drafting work begins last. |

At G1 the verifier owns only tests and expected values. At M2 and M3 publish narrower path boundaries before dispatch. Do not let two specialists share write ownership of a directory by default. If two tasks need the same mutable contract, complete that change serially and then resume parallel work. A failing integration takes priority over opening additional feature rows.

## Recommended model and reasoning effort

Use **GPT-6.3 Astra High** if one setting is shared. For independent settings, prioritize correctness on kernel and solver work.

| Role | Reasoning effort | When to adjust |
| --- | --- | --- |
| Lead and integrator | XHigh | Use for the initial architecture, transaction boundaries, cross-module defects and release review. High is sufficient for routine integration. |
| Workspace | High | Medium is reasonable for a bounded styling change or a test with specified expected values. Use High for nested commands and selection state. |
| Part modeling | XHigh | Use High on isolated routine changes. Reserve XHigh for topology changes, ambiguous references, regeneration failures and difficult surface intersections. |
| Assembly and exchange | XHigh | Use High for routine mappings. Reserve XHigh for solver conflicts, handedness errors, nested transforms or unexplained STEP losses. |
| Independent verifier | High | Use XHigh when a numeric failure could come from the fixture, kernel or solver. |

M0 used the lead and one independent GPT-6.3 Astra High verifier. See the [G4 report](M0.md). Future assignments depend on authorization. For a difficult defect, isolate a failing example and record expected measurements. Give that example to the specialist at higher effort and have the lead independently reproduce the fix.

**Starting the team.** The lead can create and supervise the three subagents in the same conversation. They inherit the lead's model and effort by default. To request specific settings, include them in the instruction to the lead. For example, “Start F0, then use one GPT-6.3 Astra High verifier for the datum foundation. Stop at G4 and report T00.” The lead supplies each agent with the current requirements, task, permitted paths and tests.

## Responsibilities and proposed paths

These are code ownership boundaries. All agents deliver one [continuous Modeling workflow](WORKFLOWS.md) through a shared command controller and the same fixture. No specialist creates a separate user workspace, selection system or undo history.

| Agent | Owns | Writes | Reviews |
| --- | --- | --- | --- |
| Lead and integrator | Delivery, contracts, persistence, builds, reference measurements, integration and release | Root files, docs, core, runtime, packaging, tests/integration, tests/fixtures | All cross-module changes and release evidence |
| Workspace | Single viewport, commands, selection, navigators, shortcuts, contextual edit state | ui, tests/ui | Interaction and failure messages in assembly workflows |
| Part modeling | Sketches, expressions, feature history, surfaces, direct edits, topology and mirrored geometry | modeling, tests/modeling | Shape validity and reference use in exchange and mates |
| Assembly and exchange | Occurrences, solver, movement, mirrored placement, patterns, STEP adapters and diagnostics | assembly, exchange, tests/assembly, tests/exchange | Context changes, occurrence-aware selection and placement math |

Paths are proposed directories relative to the project root. Create them when code is needed. The lead owns shared contracts. Specialists can propose a change with a short example and tests. No other agent edits a shared type or project-wide dependency list concurrently.

## Coordination loop

1. **Prepare.** The lead reads the status, selects a milestone and records its baseline, fixture revision, interfaces, permitted paths and expected demonstration. Start the runtime and test harness once before parallel development.
2. **Dispatch.** Issue one work packet per active specialist. During parallel work use separate Git worktrees or tightly separated write paths from the same starting revision. Use separate runtime profiles, scratch directories and logs. Only one agent controls the interactive desktop or licensed reference program at a time.
3. **Resolve interfaces.** An agent discovering an incompatible assumption sends the failing case, current behavior and smallest proposed correction to the lead. Continue independent tests. The lead publishes the contract change once and informs affected owners. Never let three agents implement separate IDs, units or transactions.
4. **Integrate.** Merge shared contracts first, then geometry, occurrences and exchange, then UI bindings. Run the relevant tests at each step and the complete workflow on the integrated build. Return a failure to the responsible owner with reproduction steps. Keep the last working revision available.
5. **Review and close.** A second person checks the risky path. The lead compares output with the independent fixture, not just screenshots or self-reported results. Record verified scope, failed tests and next work in [status](../STATUS.md). Use one build and one verdict per gate.

For a single agent, run the same work packets in dependency order. Switch roles explicitly for review and reproduce the integrated test from a clean process. No additional agents or scheduled jobs are active just because this document exists.

## Next integration packet

For an authorized restart, assign the lead the cross-part extraction review. Use one writer for the shared assembly, history and command contracts. An independent verifier can check the analytical placements, source replacement, undo and persistence. Coordinate further parallel work only after the reviewed files have a shared baseline.

| Review | Primary evidence | Stop condition |
| --- | --- | --- |
| Identify copies | [Files and hashes](HANDOVER-FILES.md) and a read-only comparison of the two trees | A changed baseline or a missing file needs reconciliation before copying. |
| Geometry and links | M077 and A055–A058, A062, A064, local extraction and assembly link checks | A reference moves to the wrong occurrence, a loop commits or a snapshot follows later edits. |
| Interaction | [Shared Work Part](WORKFLOWS.md), source picker and confirmation when replacing a link | The displayed assembly disappears, the target changes silently or cancellation commits an edit. |
| Verification and package | [Recorded scope](VALIDATION.md) and [acceptance criteria](ACCEPTANCE.md) | A stopped run, mismatched fingerprints or an unchecked package leaves the checkpoint open. |

Do not edit the launcher while a batch invocation is active. The snapshot covers application inputs. Windows can still reread the outer batch file after its child process returns.

## Initial work packets

These packets document the original trial assignments. The [next checkpoint](../HANDOVER.md#next-checkpoint) supersedes them for the next implementation request.

These packets describe future implementation. They are not permission to launch agents.

### G1 to G4 · Independent verifier

> Read the datum contract and T00. Derive the expected point, vector, normal and mirrored positions independently of the geometry engine. Cover changes in WCS, associative parents, degenerate inputs, cancel, undo and process restart. Write only tests for reference geometry. Do not touch the implementation, sketch, feature, assembly or translator code. Return actual failures with a minimal reproduction.

### G4 · Lead

> Check all 39 M0 rows and the independent results. Record versions, test commands, reference IDs and any missing evidence. Hold the sketch boundary until every required datum test passes. Dispatch the next three packets together only when authorized and supported.

### F1 · Workspace

> Start Extrude from Home, create its section in place, then finish and cancel the sketch in separate trials. Check the original dialog, inputs, camera, selection and work target. Repeat with existing curves. Carry the same selection system into Trim Body and Move Component. Report every forced mode change or lost input. Write only the workspace paths.

### F2 · Part modeling

> Use the same Extrude operation to build the plate blank and its trimming sheet. Trim that plate, add the holes and test a driving dimension change. Undo and reload the model. Verify the supporting face and deliberately break a reference to test the repair diagnostic. Write only the part modeling paths.

### F3 · Assembly and exchange

> Reuse the agreed shapes or independent fixture primitives. Fix the plate, align and seat a pin, then verify the residual degrees of freedom. Place the second pin, reflect the keyed stop and test nested placements. Export and reopen STEP. Compare the occurrence graph, transforms and blind-hole side against the fixture, identifying any translator loss. Write only assembly and exchange paths.

### F4 · Lead

> Rebuild on a clean profile. Combine the trials in one fixture. Run the W0 to W4 core sequence in a single Modeling session before accepting the UI. Compare the results against non-UI calculations and a second reader. Verify preview cancellation, undo, work-part changes, native reopen and the STEP report. Record the runtime choice, rejected alternatives, evidence and next owner. Keep a failing gate open.

## Packet and return format

Use this short form in the coordination log or task message. Include only fields that apply.

```text
Task / owner / starting revision
User action and required outcome
Allowed paths / dependencies / shared interfaces
Fixture and test IDs / invalid case
Implementation summary / changed paths
Exact reproduction commands and versions
Expected versus observed values / evidence paths
Known gaps or tests not run / decisions needed / next owner
```

Escalate data loss, silent geometry changes and wrong assembly placement immediately. Treat them as release blockers. Resolve cosmetic differences after functional correctness. Do not trade away the shared workspace or STEP structure to close a milestone.
