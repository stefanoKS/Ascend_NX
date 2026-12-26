# Ascend NX status

**26 December 2026 UTC · Windows installation.** The [HTML review](docs/usability/index.html) has eight gates. Each includes the current implementation, next test and requested operator input. Full NX equivalence, distribution and M1–M4 release approval remain open. Drafting stays last.

- **First use.** [Install.bat](https://github.com/stefanoKS/Ascend_NX/blob/main/bat/Install.bat) downloads the application and runtime for a new PC. A complete project supports [offline installation and direct links to a working copy](bat/README.md). Try the [illustrated first steps](bat/GettingStarted.html) and [I0 review](docs/usability/I0.html).

- **Start with the part.** Use the [five surface commands](docs/usability/BASE-COMMANDS.html#five), [option notes](docs/usability/OPTIONS.html) and [searchable catalog](docs/usability/BASE-COMMANDS.html). Of 472 commands, the audit opened 190 part editors, committed and undid 84 operations and checked 189 native edit previews after reopen. The counts overlap. One independent extraction has no editable source link.
- **Check the interface.** Review [command windows](docs/usability/U1.html), [selection and region intent](docs/usability/U2.html), [customization, icons and view tools](docs/usability/U3.html) and the [shared Guide session](docs/usability/U4.html). The five recorded W0–W6 runs passed. A physical operator comparison remains open.
- **Then check the assembly.** The [UR10e trial](docs/usability/B1.html) measured seven components, six driven hinges and three tool-position trials. NX 2406.1700 loaded the solved AP242 file. Review the [AP214 return](docs/guides/UR10E.md#independent-nx-import-and-return) for volume differences, changed labels and one reported correction for native storage.

[Handover](HANDOVER.md) · [Verification record](docs/VALIDATION.md) · [Technology](docs/TECHNOLOGY.md) · [All guides](docs/INDEX.md) · [Feature workbook](docs/reports/GPT_NX-feature-evidence-2026-12-23.xlsx)

## Which copy to use

| Copy | Evidence | Limit |
| --- | --- | --- |
| I0 regression | [2,038 distinct tests](docs/usability/evidence/I0-tests.json) passed in 1,544.023 s on source `40940a363306`. | 309 modules. No skips. |
| I0 installation | [Verified online and offline setup](docs/usability/evidence/I0.json), including the desktop shortcut and [five W0–W6 workflows on the installed build](docs/usability/evidence/I0-walkthrough.json). | Isolated installation on this PC. Clean Windows qualification is still open. |
| Ascend NX source | [Integrated tests](docs/usability/evidence/U4.json), [W0–W6](docs/usability/evidence/U4-walkthrough.json) and [base measurements](docs/usability/evidence/B0.json) | Use the pinned runtime. The robot and independent NX measurements identify their own inputs. |
| U4 regression | [2,030 distinct tests passed](docs/usability/CHECKS.html) in 1,494.151 s on source `6d79615871d0`. No skips. | This run predates the installer. |
| Offline source checkout | [Eight hidden Windows launches and 28 focused tests](docs/usability/evidence/U4-offline.json) passed on repeat | Same PC. A first Guide check failed after reporting ready. The exact cause is unresolved. |
| Start of usability work | [1,521 pre-change passes](docs/usability/evidence/U0.json) on 25 December | Baseline only |
| Prior Windows offline ZIP | [Private launch and selected tests](docs/evidence/offline.json) from an isolated folder on the same PC | Older than the latest workspace, with no clean-machine sign-off |
| 23 December regression | [1,508 passes in 955.109 seconds](docs/evidence/regression.json), including on-model dimensions and pin seating | Earlier than the local extraction expansion |
| Workspace at the pause | [Local extraction](docs/guides/EXTRACTION.md), STEP trim checks, two focused runs of 46 and 29 tests and [three external sheet returns](docs/evidence/nx2406-extract.json) | The following full run was stopped on request after 868 successful test lines. It produced no final verdict. |
| Separate prototype | [Cross-part extraction handover](HANDOVER.md#cross-part-extraction) with six new and nine existing checks run separately | Stored in the ignored `.runtime/expand20` folder. It has not been merged into the application. |

**Local material.** Git excludes the runtime, local profiles, robot CAD, converted files, trial logs and separate prototype. Keep those private copies. The historical [file comparison](docs/HANDOVER-FILES.md) identifies the nine prototype files that differed at the holiday pause.

## Verified scope

The [planning register](docs/FEATURES.md) has 556 rows. The [published command index](docs/COVERAGE.md) classifies 39 G4, 131 exercised, 361 limited, two under review and 23 deferred. There are [individual examples](docs/ACTIONS.md) for all 306 M1–M4 rows. These examples cover specified inputs. M1–M4 still require sign-off.

The [23 December STEP evidence](docs/VALIDATION.md#independent-step-checks) comprises 37 returns in eight report families and nine separate NX-authored inputs. The six edited returns reuse the first six Guide returns. See the [five surface results](docs/usability/evidence/B0-nx.json) and [robot comparison](docs/usability/evidence/B1-nx.json) for the additional independent checks. Some labels, display colors and surface parameterizations changed. Save an FCStd project for authoring and a STEP copy for exchange.

[Open Guide](examples/Open%20Guide.cmd) · [Open STEP Guide](examples/Open%20STEP%20Guide.cmd) · [Open Four Bar](examples/Open%20Four%20Bar.cmd) · [Open Linear Stage](examples/Open%20Linear%20Stage.cmd) · [Open Indexed Plates](examples/Open%20Index%20Set.cmd) · [Operating guide](docs/guides/INTEGRATED.md) · [NX transfer measurements](docs/evidence/nx2406-output.json).

## Available in the workspace

- [Datum and CSYS controls](docs/guides/DATUM-SETTINGS.md) passed the original datum prerequisite. Automatic placement supports direct movement, rotation and typed increments. Subsequent operations can reference faces and curves.
- [Seat Components](docs/guides/SEAT-COMPONENTS.md) creates new native constraints from imported pins and bores. [Direct dimensions](docs/guides/DRIVING.md) keep eligible attachments aligned through subsequent edits. [Local extraction](docs/guides/EXTRACTION.md) supports a selected region, smooth transitions and independent copies.
- [Move Object](docs/guides/MOVE-OBJECT.md) offers 12 motions, multiple selections and copies, named increments and a center trace. Separate Bodies captures independent snapshots. [XYZ face grips](docs/guides/FACE-OPTIONS.md#drag-or-type-xyz) move or copy supported faces along a selected frame.
- [Play Motion](docs/guides/LINEAR-STAGE.md#play-motion) previews a named expression or joint and can trace a local point, check overlaps at displayed steps and retain a solved value. [Video](docs/evidence/play-stage.mp4) shows the real application.
- [Screw Coupler](docs/guides/LINEAR-STAGE.md) drives an axial slide from a hinge using full turns and pitch or tabulated displacement. The new assembly exercises [holes and threads](docs/guides/HOLE-OPTIONS.md), reusable supports, rotation, travel limits and editing through expressions.
- [Primitive solids](docs/guides/PRIMITIVES.md), [point sets](docs/guides/POINT-SETS.md) and [interactive curves](docs/guides/CURVE-INPUTS.md) cover alternate input methods and retained references. [Assembly controls](docs/guides/ASSEMBLY-EDITS.md) include rotation centers, pose checks and transferred reference sets.
- [Nested groups and batch rename](docs/guides/GROUPS.md) retain shared definitions and check timeline dependencies. [Named dimensions](docs/guides/INTEGRATED.md) can be created directly in common feature fields and in-view callouts. F2 inside the dimension field edits a linked formula with an impact preview. The expression table stages several changes in one undo step. [Try the linkage slider](docs/evidence/expressions.png).
- The shared session supports [independent limits and wall sections](docs/guides/EXTENTS.md), [multi-feature and body mirroring](docs/guides/PART-MIRROR.md), independent sweep limits, hole groups, surface and curve operations, feature patterns, [edge details](docs/guides/EDGE-DETAILS.md), closed-linkage solving, component patterns and product packages. Drafting remains deferred.
- [The 500-cycle test](docs/evidence/endurance-extended.json) used two fixtures with geometry checks, undo, redo and reopen. [Navigation and edit timings](docs/evidence/performance.json) apply to the named hardware and source snapshot.
- [The local offline ZIP trial](docs/evidence/offline.json) ran from a new directory with isolated settings. A separate clean Windows machine and operator comparisons are outstanding.

## Milestones

The [delivery plan](PLAN.md) records the order and dependencies. Working examples in later areas do not close earlier gates.

| Stage | State | Exit evidence |
| --- | --- | --- |
| Planning | Updated | [556 planning rows](docs/FEATURES.md), [source scope](docs/NX-SOURCES.md), [ribbon](docs/RIBBON.md) and implementation decisions |
| M0 | Passed | F0 and G1 to G4 complete. All 39 rows and T00 passed. |
| M1 | In progress | F1–F4 platform selected, V5 continuous case exercised. All 39 M1 rows have worked examples. |
| M2 | In progress | Editable parts, imported edits, curves, sweeps, surface and regeneration tests |
| M3 | Assembly core active | Nested, constrained, handed and linked design tests |
| M4 | Exchange verification active | Independent STEP checks passed on Guide. Clean-machine release checks remain open |
| Extended and Review | Selected families active | Kinematic joints, reusable modules, display contexts, representation management and advanced surfacing |
| M5 | Last | Associative drafting and output tests |

## Decisions to carry forward

- Datums and coordinate systems precede sketches and all downstream feature work. Ribbon tabs organize commands in one shared modeling session.
- Windows x64 and open-source dependencies are the starting assumptions. No paid CAD license or server. Use native authoring data and STEP for neutral exchange.
- M0 uses a [private FreeCAD runtime](runtime/README.md) with custom Qt controls. F4 selected this runtime with the project-owned user interface and solvers. Distribution review remains open.
- The original M0 trial used one lead and one verifier. The settings expansion used three subagents with separate assignments. See [orchestration](docs/ORCHESTRATION.md).

## Original M0 evidence

FreeCAD 26.3, Python 3.13.18 and PySide6 6.11.3. The independent run and the lead's clean final run both passed 35 tests. The [test record](docs/evidence/m0.json) includes observed coordinates, depths and IDs. Windows hidden-window launches passed for empty, example and saved documents. Tests exercised native reader compatibility, locked save, failed writes, live editing and fresh-process reopen.

The earlier inspection identified NX 2406.1700 from metadata. The 329 command matches describe the four-tab sample. The original planning workbook and PDF are historical snapshots. No NX session was launched during M0. Subsequent NX batch trials cover file exchange. Physical operator evaluation and the clean-machine trial remain open.

## Next checkpoint

Record the first unexpected action in the [part review](docs/usability/B0.html), then check the [tool target](docs/usability/B1.html). Compare command placement, pick feedback and window position against the intended NX role on a physical display. Capture hard geometry cases separately. The older [prototype sequence](HANDOVER.md#next-checkpoint), new offline archive, clean-machine installation and distribution review await separate work.
