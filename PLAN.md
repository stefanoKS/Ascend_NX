# Ascend NX delivery plan

**U21 · Interaction review.** M0 passed G4. F4 selected the integrated desktop runtime. Track the [selection and feedback gates](docs/usability/GATES.md) per command, input and visible action. The target is the operator’s normal NX modeling sequence. Keep unmeasured options and physical acceptance open.

## Current checkpoint

**Holiday pause · 28 December 2026 UTC.** The [seven U21 reports](HANDOVER.md#u21-results) and the split STEP boundary have repeatable checks. Keep the verified application, installer and evidence together. Wait for the owner to resume. [U22](HANDOVER.md#next-checkpoint) is the proposed next comparison and has not started. It covers surface continuity and wall behavior at a seam. Preserve U21 as a regression during surface changes.

| Completed work | Next decision |
| --- | --- |
| [U0–U4](docs/usability/U4.html) introduced command windows, selection, artwork and the shared modeling sequence. [B0](docs/usability/B0.html) and [B1](docs/usability/B1.html) established the part-first and robot-second benchmarks. | Keep their measurements with the original builds. Recheck an affected example when a change touches that workflow. |
| [I0](docs/usability/I0.html) delivered Windows setup. [C0](docs/usability/C0.html) grouped application packages, tools, guides and examples. | Use an independent Windows x64 system for T14, under a standard account with no previous CAD software. Work offline, run W0–W5 and reopen the model. |
| [U5](docs/usability/U5.html) covers navigation, mouse menus and themes. [U6](docs/usability/U6.html) covers sketch entry, relations, arcs and dimension acceptance. | Record one repeatable difference from the intended NX role on the actual display. Preserve the caller, undo history and Work Part. |
| [U7](docs/usability/U7.html) covers path rules, spline input and datum stations. [U8](docs/usability/U8.html) covers pick windows, constraints and the [command comparison](docs/usability/COMMAND-REVIEW.html). | Check remaining settings for the chosen part command, including ambiguous and invalid input. Review assembly effects second. A menu entry alone does not close any requirement. |
| [U9](docs/usability/U9.html) and [U10](docs/usability/U10.html) add clickable model history, sketch redisplay, section rules and per-station curve selection. | Check the same gesture and its effect in the intended role. Keep command-specific limitations visible. |
| [U11](docs/usability/U11.html) and [U12](docs/usability/U12.html) document the artwork, input options and integrated results. | Run the [next comparison](docs/usability/PARITY-PLAN.md) on a real part with a branched profile, reused sketch and adjacent faces. Keep geometry, interaction and visual checks separate. |
| [U13](docs/usability/U13.html) and [U14](docs/usability/U14.html) verify a selected cell, individual collection changes, joined sections and station replacement. | Compare branches, periodic seams and imported split edges. Keep a reproducer for the first wrong highlight. |
| [U15](docs/usability/U15.html) covers faces, rims, mixed selections and regeneration. [U16](docs/usability/U16.html) covers control visibility, rule changes, history and display scale. | Compare operator recognition and placement in the target role. Check a physical display move in addition to simulated scaling. |
| [U17](docs/usability/U17.html) covers mirrored pins, current Work Part, the robot and independent NX returns. | Preserve the six STEP combinations and five surface examples. Track structure, appearance and metadata independently. |
| [U18](docs/usability/U18.html) covers sub-selection, QuickPick filters and exact Composite Curve edits. | Preserve the trimmed-edge and branching cases added at U21. Include a real mixed-owner part in operator review. |
| [U19](docs/usability/U19.html) covers origin rails and sweep seams. | Compare closed spline alignment, a split guide and more than one possible intersection. Keep unsupported wrapped rails explicit. |
| [U20](docs/usability/U20.html) covers floating controls, edge access and the combined checks. | Inspect real mixed-scale monitors, navigator occlusion and language switching while an input is active. Preserve the nine [replay comparisons](docs/usability/replay_selection.py). |
| [U21](docs/usability/U21.html) covers inferred plane selection, sketch placement, automatic tangency, visibility, spline snaps, open profiles and trimmed STEP edges. | Compare a periodic profile, guide direction, continuity and wall thickness in U22. Record the operator’s first differing action on the original part when available. |

### Verification order

1. Reconcile the [handover](HANDOVER.md), local changes and [U21 evidence](docs/usability/evidence/U21.json). Preserve the owner’s files, earlier results and unmerged prototype.
2. Reproduce the first user-visible discrepancy against official Siemens documentation and the intended role. Verify the actual mouse sequence and measured output. Use the [operator checks](docs/ACCEPTANCE.md#operator-review-checks).
3. On an authorized candidate, exercise valid and invalid picks, cancellation, undo, native reopen and the continuous session. Recheck affected STEP transfers independently. Avoid substituting a local export and import for external acceptance.
4. Record the first unresolved difference, update the HTML gate, and leave distribution and M1–M4 open until the [release criteria](docs/VALIDATION.md#acceptance-still-open) are met. Drafting is last.

## Earlier holiday recovery plan

This was the 23 December sequence. The current checkpoint above supersedes that priority order. Keep it for a separately authorized cross-part review.

The [verification record](docs/VALIDATION.md) separates the completed 1,508-test snapshot from the later local extraction and trim changes, the paused run and the unmerged prototype. The [feature workbook](docs/reports/GPT_NX-feature-evidence-2026-12-23.xlsx) compares the 556 planned rows with their recorded evidence. The [handover](HANDOVER.md) holds the recovery instructions.

| Earlier proposal | Work already available | Exit condition |
| --- | --- | --- |
| 1. Preserve the two source trees | Main workspace and nine differing prototype files | Verify the [file comparison](docs/HANDOVER-FILES.md). Keep a recoverable baseline before integration. |
| 2. Review M077 and A055–A058 | Local extraction and a separate cross-part trial | Preserve the displayed assembly, shared targets and placement semantics. Reproduce replacement, cycle rejection, undo and reopen. |
| 3. Qualify one integrated copy | Prior regression, operator examples and 37 external STEP returns | Finish discovery, the W0–W6 measurement, focused exchange checks and package validation against one source fingerprint. Explain every difference. |
| 4. Close release gaps | M1–M4 examples exist and restrictions remain | Check individual limitations against requirements. Complete clean-machine, operator and dependency reviews before a release decision. |

A stopped run leaves its gate open until a completed replacement is recorded. I0 now covers Windows setup. The separate extraction prototype remains on hold. Drafting stays last.

## Scope and milestones

The [feature register](docs/FEATURES.md) contains 556 planning rows. The first 3D release covers 345. The expansion adds 152. A further 36 require investigation, and 23 belong to final drafting. These are uneven work items, not equal effort units. The [source review](docs/NX-SOURCES.md) explains the four-tab NX 2406 comparison.

| Stage | Items | Demonstration and exit condition |
| --- | ---: | --- |
| M0 | 39 | Create a coordinate system and dependent datum geometry. Pass T00 before starting any sketch, feature, assembly or translator trial. |
| M1 | 39 | Build the plate and pins in context, switch ribbon tabs, move and mirror a pin, edit the spacing and reopen both formats. |
| M2 | 203 | Revise the fixture, repair imported geometry and build a curved guide, swept tube and sewn cover from the same datums. |
| M3 | 59 | Group, constrain, mirror, replace, compare and inspect the full nested fixture with associative links. |
| M4 | 5 | Certify the earlier work in a clean offline install and independent STEP exchange. All required 3D operations need evidence. |
| Extended | 152 | Extend the proven 3D release in E1 to E4. Use the same model, tabs and automated fixtures. |
| Review | 36 | Resolve ambiguous commands and evaluate specialist domains. Record a disposition before committing to a new product area. |
| M5 | 23 | Drafting is last. Create drawings only after R4 and the selected 3D expansion work. |

Review investigations can happen during earlier planning. They do not authorize product features or move drafting ahead of 3D work. Each stage delivers a reproducible demonstration. See [the ribbon specification](docs/RIBBON.md), [architecture comparison](docs/ARCHITECTURE.md) and [staffing plan](docs/ORCHESTRATION.md).

## M0 work orders in strict order

All five foundation steps were completed. The [original G4 results](docs/M0.md) and [expanded datum checks](docs/guides/DATUM-SETTINGS.md) describe their separate builds.

| ID | Owner | Output and exit condition |
| --- | --- | --- |
| F0 | Lead | Confirm an implementation request. Inspect the workspace. Set up version control if absent, pinned local tools and an isolated runtime profile. Define reference IDs, units, edit transactions and the numeric harness. No modeling tools yet. |
| G1 | Lead | Implement the fixed absolute basis, transforms, point versus vector math, units, WCS placement, readout and reset. Test forward and inverse transforms. |
| G2 | Lead | Implement associative Datum CSYS with persistent origin, plane and axis references. Include input validation, snapshot versus parent association and orientation preview. |
| G3 | Lead | Add datum points, axes, planes and selection in one navigator and viewport. Implement parameter edits, tab continuity, cancel, undo, redo and a safe native reopen. |
| G4 | Independent verifier, lead signs off | Run all M0 entries plus T00 in a clean profile. Record coordinates and failed inputs. Only a pass unblocks F1 to F3. |

The independent verifier can build numeric examples while the lead builds the foundation. Do not start three competing implementations of coordinate math. A platform that fails T00 must pass it after correction or replacement before proceeding.

## M1 platform trials

F1 to F4 are the historical platform decision. The [trial results](docs/guides/INTEGRATED.md#platform-trial-and-evidence) record the selected route. The [technology summary](docs/TECHNOLOGY.md) identifies the libraries in the current workspace.

F1, F2 and F3 used the accepted foundation. F4 evaluated the combined design session.

| ID | Owner | Output and go/no-go test |
| --- | --- | --- |
| F1 | Workspace | Start Extrude, create an internal sketch and return to the same inputs. Test cancel, preselection and the standalone sketch route. Keep the displayed root, view and selection consistent through a component move. |
| F2 | Part modeling | Use Extrude twice for the blank and trimming sheet. Trim the same plate, add through-holes, edit, undo and reopen. Check persistent references and deliberately break one to test diagnosis. |
| F3 | Assembly and exchange | Ground a plate, align a pin, seat it and demonstrate the remaining spin. Reuse its definition twice, create an asymmetric opposite hand, save natively and pass a nested transform through STEP. Record any shape, hierarchy, naming or unit loss. |
| F4 | Lead with specialists | Exercise the W0 to W4 core sequence on a single fixture in one process. Test cancellation, reopening, nested placements and a second reader. Record pass, failure or unavailable for each case and choose the platform using [the decision rules](docs/ARCHITECTURE.md). |

During F1 to F3 the lead prepares independent numeric checks and records the [workflow baseline](docs/WORKFLOWS.md). Access to a licensed reference session is optional for development. When unavailable, keep NX-specific timings and compatibility marked unverified.

**Stop conditions.** A mandatory workbench switch or a ribbon change that loses the active edit, corrupted geometry, silent mate loss, incorrect handedness, a flattened exchange file or a required paid module fails its trial. Isolate the failure and retest a focused alternative. A failing STEP adapter does not invalidate the sketch solver. Record the actual scope and cost of a platform change before committing to it.

## Work after the platform decision

| ID | Depends on | Lead owner | Acceptance scope |
| --- | --- | --- | --- |
| V1 | F4 | Lead | Native identity, history, transactions, version checks, recovery and deterministic test launcher. |
| V2 | V1 | Workspace | One viewport, navigators, work/display targeting, command finder, selection filters and command lifecycle. |
| V3 | V1 | Part modeling | Extrude with internal or existing sections, sheet trim on the plate, mirrored hole and revolved pin. |
| V4 | V1 | Assembly and exchange | Pin placement, Fix, axis alignment, Touch, Move, simple reuse mirror and initial STEP round trip. |
| V5 | V2, V3, V4 | Lead | Run W0 to W4 step 2 in sequence on the same plate and pins, omitting the W3 conflict trial. Perform a native reopen and STEP reimport in W5. The curved surface, conflict, handed stops and full exchange cases remain for M2 to M4. |
| P1 | V5 | Part modeling | Complete profile constraints, multiple bodies and solid operations. Add face-dependent and curve-dependent datum methods to the proven foundation. |
| P2 | V5 | Workspace with part modeling | Build ordered 3D curve chains, projection, bridge, spline and helix guides. Test Sweep Along Guide, Tube, Swept, Through Curves, mesh, trim, sew, thicken and continuity using T17. |
| P3 | V5 | Assembly and exchange with part modeling | Load reference solids and sheets. Support direct-edit features and report unsupported cases. Verify undo and regeneration. |
| P4 | P1, P2, P3 | Lead | Pass the M2 rows, W0 to W2, W6, T17 and edits in context. M2 ends here. |
| A1 | P4 | Assembly and exchange | Complete solver mapping, positioning, conflict reporting and movement with residual freedoms. |
| A2 | P4 | Part modeling | Associative opposite-hand geometry, shared updates, independent copies and repair of references. |
| A3 | P4 | Workspace | Nested navigator, replace, pattern, suppression, isolate, quantities and interference feedback. Coordinate the underlying operations with A1. |
| A4 | A1, A2, A3 | Lead | W3 and W4 with the full fixture, including opposite-hand generation, regrouping and reopen. All assembly tests must pass for M3. |
| R1 | A4 | Assembly and exchange | Verify STEP in both directions with an independent system, error reports and legacy input cases. |
| R2 | A4 | Workspace | Run the comparison scorecard, keyboard and mouse checks, display scaling and large-model interactions. |
| R3 | A4 | Lead and part modeling | Validate clean offline installation, persistence, robustness, notices and regressions. |
| R4 | R1, R2, R3 | Lead | Publish a local release candidate, evidence matrix and known limitations. Pass T00 to T17 and reconcile all M0 to M4 rows in [acceptance](docs/ACCEPTANCE.md). |
| E1 | R4 | Geometry | Advanced curve and surface quality, variational and styled sweeps, direct editing and complex detail. |
| E2 | R4 | Assembly | Advanced arrangements, representation, motion, couplers, clearance studies and large-model review. |
| E3 | R4 | Design tools | Sheet metal, 3D annotations, templates, automation, material display and supplemental exchange. |
| E4 | E1 | Geometry | Scan and mesh work, implicit shapes, lattices and reverse engineering. |
| D1 | R4 and selected E work | Lead | Begin drawing requirements and associative base, projected, section and detail views. |
| D2 | D1 | Team | Add dimensioning, notes, centerlines, parts lists, title blocks, PDF and DXF output. Test view updates, print scale and detached annotation warnings. |

## Estimating and reporting

Use measured operator workflows and unresolved failures when estimating further work. A test count cannot establish percentage completion or elapsed time to release. The [coverage limits](docs/COVERAGE.md) and [requirements](docs/REQUIREMENTS.md) determine the remaining acceptance work.

The lead owns [STATUS.md](STATUS.md). Each stage ends with a runnable example, exact reproduction steps, a result per test, any data-loss risks and a clear reason to proceed or rework. Keep drafting closed until R4 and the selected 3D expansion waves pass.
