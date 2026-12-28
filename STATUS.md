# Ascend NX status

**U21 · Holiday pause · 28 December 2026 UTC.** The current Windows development build is ready to use. [Launch Ascend NX](Ascend%20NX.cmd) in a prepared checkout or [install it on another PC](bat/README.md). The owner will decide when to resume. No work is scheduled. M0 remains the only accepted milestone. M1–M4 and complete NX equivalence remain open.

[Brief handover](docs/usability/HANDOVER.html) · [Engineering handover](HANDOVER.md) · [Commands](docs/usability/U21-COMMANDS.html) · [Inputs](docs/usability/SELECTION-REVIEW.html) · [Tests](docs/usability/U21-CHECKS.html) · [Validation](docs/VALIDATION.md) · [Libraries](docs/TECHNOLOGY.md)

## U21 results

[All 2,670 tests](docs/usability/U21-CHECKS.html) passed without skips. The same 817 tests also passed at each of 150% and 200%. The [integrated record](docs/usability/evidence/U21.json) covers application `bf6ffd01b392`, setup pin `da19edc29d82` and source fingerprint `82aa30bc36da`. The [illustrated guide](docs/usability/U21-WALK.html) and [shorter exercise](docs/usability/U21-PATHS.html) work in English and Japanese.

[Installation from GitHub](docs/usability/evidence/U21-download.json) matched all 637 application files. The restored checkout and the downloaded installation both passed the short [sheet exercise](docs/usability/U21-PATHS.html) in English and Japanese. See the [quick start](HANDOVER.md#use-the-current-build) for the separate practice set.

The seven reports are covered by the [datum-to-sheet part walk](docs/usability/evidence/U21-part.json) and targeted tests. Inferred plane selection accepts a displayed datum. Sketch placement closes on OK. A saved tangent follows its circle. Finish restores the model view. Studio Spline acquires exact points from visible geometry and Extrude infers a sheet for an open profile. A trimmed spline on an imported sheet retained its direction under the tested parent edits.

[Two unsewn sheets](docs/usability/evidence/U21-exchange.json) returned through NX 2406.1700 with their areas and heights intact. The [spline comparison](docs/usability/U21-SPLINES.html) separates agreement at the supplied points from agreement between them. The [next check](HANDOVER.md#next-checkpoint) is U22. Physical interaction in the owner’s role still needs review.

The [two-leg exercise](docs/usability/U21-PATHS.html) gives the exact keystrokes for Profile and Polyline. At 5 mm travel both returned a 100 mm² two-face sheet. [Typed dimensions](docs/usability/evidence/U21-typed.json) produced the same flat-sheet area across seven window and scale configurations. In [pointer-only placements](docs/usability/evidence/U21-new-model.json) the size varies with the nearest screen pixel. Selecting a sheet displays the area and edge length separately.

The [wall comparison](docs/usability/U21-PATHS.html#wall) uses the same two lengths. A 1 mm total thickness creates a solid of 100 mm³ with 250 mm² area. The [saved sheet edit](tests/extents/test_wall_output.py) restores Sheet if the offset is removed before accepting. Previously saved uncapped offset sheets remain editable. The [language checks](tests/command_windows/test_wall_translation.py) cover offset settings, user-defined names and solid counts. A [numbered Polyline prompt](tests/sketch_workflow/test_numbered_prompts.py) now follows the language setting during point entry.

On the same sketch, **Offset → Two-Sided** with 0 and 1 mm gives 105 mm³ outside the bend. **Reverse offset direction** gives 95 mm³. [Twelve of 14 NXOpen cases](docs/usability/evidence/U21-offsets.json) matched. Explicit Solid on the open wire and Single-Sided differ. The [handover](HANDOVER.md#u21-results) gives the shared choices. [Installed input tests](docs/usability/evidence/U21-installed-picks.json) add 125% and 175% checks for tangent, spline and wall placement.

## Verified through U20

| Review | Verified action |
| --- | --- |
| [U13 · Regions and members](docs/usability/U13.html) | Pick an inside region from visible profiles. Keep the hole. Change a collection by right-clicking a member. Reject a parent edit that would silently move the saved point to a different side. |
| [U14 · Sections and guides](docs/usability/U14.html) | Join free-curve features in one ordered row, replace an existing section, keep the other rows and reopen with the four source features. |
| [U15 · Faces and edges](docs/usability/U15.html) | Inspect tangent face sets, distinguish an inner loop from the perimeter, mix edge rules, extend a free rim and reduce an extraction to a single face. |
| [U16 · Inputs, icons and history](docs/usability/U16.html) | Reopen 300 rule choices, inspect 671 gallery entries and compare tool pairs. Ctrl-click real timeline positions, show the consumed profile, reopen and double-click to edit. Preview dimensions release the pointer during pending section picks. |
| [U17 · Assembly and exchange](docs/usability/U17.html) | Constrain and mirror pins, change the active plate without hiding the assembly, verify four native mates and solve three robot targets. Six fresh Guide files and a five-body surface sample passed independent checks through NX 2406.1700. |
| [U18 · Curve members](docs/usability/U18.html) | Right-click the pointed segment to change the rule. Shift-click removes just that edge. A 20 mm chain kept 14 mm, reopened and followed a valid parent edit to 15 mm. |
| [U19 · Surface inputs](docs/usability/U19.html) | Choose a reversed or Connected origin rail on a wrapped mesh. Move a Swept section after reopening and keep its 25% seam attached. |
| [U20 · Accessible controls](docs/usability/U20.html) | Narrow overlapping choices by geometry. Keep the rule field and distance entry reachable alongside Extend Sheet. Try both languages and four window widths. |

**Integrated candidate `a3ec0e67a385`.** All [2,501 tests in 364 modules](docs/usability/U20-CHECKS.html) passed with no skips. The same 538 display tests passed separately at 150% and 200% on configured Qt screens. Five Guide runs passed from source and another five from the installed directory. [Measured setup](docs/usability/evidence/U20-install.json) covers 23 assertions, 632 staged files and eight launchers. All nine [selection and display comparisons](docs/usability/replay_selection.py) matched the recorded build. See the [validation notes](docs/VALIDATION.md) for limits.

## Earlier U12 results

| Change | Verified action | Review |
| --- | --- | --- |
| History and visibility | Move to a feature by clicking the timeline, the Now column or Ctrl-clicking its Time Stamp cell. Select several names with Ctrl. Recover sketches under solids. Show, hide, edit, undo and reopen. | [U9](docs/usability/U9.html) · [steps and limits](docs/usability/NAVIGATOR-INTERACTION.md) |
| Curve inputs | Configure the active collector in the command or graphics view. Use section rules, ordered chains and positional trims on supported consumers. Compare [five rules on one path](docs/usability/CURVE-INTERACTION.md#compare-six-commands-on-one-path) in six commands. Incomplete chains block submission. | [U10](docs/usability/U10.html) · [input guide](docs/usability/SELECTION-REVIEW.html#extrude) |
| Direct face selection | Move Face, Pull Face and Offset Region now wait for a real face when you choose a growth rule. Incompatible picks preserve the previous rule and selection. Click inside one bore and compare Coaxial Faces with Equal Radius. | [Six measured edits](docs/usability/evidence/U12-direct.json) · [interactive example](docs/usability/SELECTION-REVIEW.html?rule=Equal%20radius#move_face/face) |
| Artwork | Original diagrams for datum methods and command variants, rules, filters, shortcut actions and pick options. English and Japanese hit-area checks on resized panels. | [U11](docs/usability/U11.html) · [671 examples](docs/usability/U11.html#tools) · [artwork scope](docs/usability/ICONS-OPTIONS.md) |
| Integrated checks | 190 part commands. 441 selection rows opened on the starting fixture. Changing modes exposed 197 of the 199 remaining inputs. Two inactive rows remain. All [297 rule choices](docs/usability/evidence/U12-switches.json) survived OK and reopening the active options. Separate trials opened 172 construction and 77 constraint inputs. 83 immediate creations with undo, 189 native edit previews after reopen and one independent copy. Five complete Guide runs from source and five from an isolated installation. | [U12](docs/usability/U12.html) · [named tests](docs/usability/U12-CHECKS.html) · [comparison plan](docs/usability/PARITY-PLAN.md) |

All [2,302 tests in 340 modules](docs/usability/U12-CHECKS.html) passed with no skips. The same 364 tests passed again at each of two simulated scales, 150% and 200%. See [the source record](docs/usability/evidence/U12.json) for the run details. These counts overlap. A switch can be present before its effect on geometry has been tested.

## Previously verified through U8

| Area | What works on the reviewed examples | Evidence |
| --- | --- | --- |
| Windows and layout | One-file setup, verified runtime download, offline setup, desktop shortcut and original icon. Seven tracked root folders. All 29 application packages are under `src`. | [I0 installation](docs/usability/I0.html) · [C0 move](docs/usability/C0.html) · [source map](src/README.md) |
| Navigation | Resize the sidebar. Show columns through the header menu. Use the timeline, suppression and the Part, Assembly and Constraint navigators. Switch language and appearance. View commands and background, body, active command and sketch menus respond to context. | [U5](docs/usability/U5.html) · [click guide](docs/usability/NX-CLICK-AUDIT.md) |
| Sketch | Double-click to edit. A grid and sketch controls identify the session. Constraints, three arc construction families and editable spline end conditions are available. Type a dimension and press Enter to solve. | [U6](docs/usability/U6.html) · [instructions](docs/usability/SKETCH-INTERACTION.md) |
| Curves and datums | Studio Spline starts without points. Composite Curve offers eight selection rules. Curve-relative datums support points and measured stations, including distance from the end and tangent orientation. | [U7](docs/usability/U7.html) · [examples and limits](docs/usability/CURVE-INTERACTION.md) |
| Selection and assembly | Compact paired inputs, ellipsis options, targets and a searchable QuickPick list. Initial panel and section label placement protect the central pick area on narrow windows. Auto Align supports a drag or two picks. Cylindrical Joint has independent distance and angle drives and limits. | [U8](docs/usability/U8.html) · [assembly comparison](docs/usability/ASSEMBLY-OPTIONS.md) · [joint](docs/usability/CYLINDRICAL-JOINT.md) |

**Earlier U8 scope.** [2,192 tests](docs/usability/U8-CHECKS.html) passed with no skips. The 238 display cases passed again at each of 150% and 200% simulated scaling. The Guide ran five times from source and five times after installation. The [639 comparison entries](docs/usability/COMMAND-REVIEW.html) cover 476 catalog commands, 120 choices and 43 additional controls. The 476 Finder routes, 190 part panels, 83 immediate creates with undo, 189 native reopen previews and one independent copy measure different actions. These sets overlap. The [earlier B0 review](docs/usability/B0.html) counted 84 immediate creations because Studio Spline then supplied points on launch.

## Still open

- Check the operator’s NX role, mouse timing, selection feedback, dialog placement and physical display scaling. Japanese command titles and selected workflows work, with some English prompts and annotations remaining. Layer selection, rendering and some geometry filters still differ.
- Exercise imported seams, mixed owners, complex offsets, partial curves, closed-path orientation and advanced laws on representative parts. Use the [per-command audit](docs/usability/NX-SURFACE-AUDIT.md).
- The [UR10e](docs/usability/evidence/U21-robot.json) remained the second verification. Only its measurements are public in this checkout. Earlier U17 independent checks used the [Guide](docs/usability/evidence/U17-exchange.json) and [five features](docs/usability/evidence/U17-surfaces.json). The [earlier robot return](docs/guides/UR10E.md#independent-nx-import-and-return) has known label, face and storage differences.
- T14 still requires an independent clean offline Windows environment. Operator acceptance, distribution and dependency review, the isolated cross-part prototype and M1–M4 sign-off remain open. Drafting waits for M4.

## Which copy to use

| Copy | Evidence | Limit |
| --- | --- | --- |
| U21 | [Evidence](docs/usability/evidence/U21.json), [part](docs/usability/evidence/U21-part.json), [NX reference](docs/usability/evidence/U21-nx2406.json), [tests](docs/usability/U21-CHECKS.html) | Use the source and setup revisions in the [handover](HANDOVER.md). Checkpoint evidence applies to that source. |
| U18–U20 | [Results](docs/usability/evidence/U20.json), [rail](docs/usability/evidence/U18-composite.json), [network](docs/usability/evidence/U19-network.json), [pick targets](docs/usability/evidence/U20-feedback.json), [setup](docs/usability/evidence/U20-install.json) | Program `0ace87790f5c`, installer `6504ccc4e33d`, source `a3ec0e67a385`. |
| U16 and U17 | [Tested source](docs/usability/evidence/U16.json), [plate](docs/usability/evidence/U16-history.json), [inputs](docs/usability/SELECTION-REVIEW.html), [pins](docs/usability/evidence/U17-pins.json), [NX exchange](docs/usability/evidence/U17-exchange.json) and [setup](docs/usability/evidence/U16-install.json) | Earlier build. Program `4f7d6ff8c1c6`, installer `5d8f0b2102f3`, source `a642007c9c03`. |
| U12 integrated build | [Overview](docs/usability/evidence/U12.json), [selection](docs/usability/evidence/U12-picks.json), [Guide](docs/usability/evidence/U12-walkthrough.json), [installed Guide](docs/usability/evidence/U12-installed-walkthrough.json), [surface comparison](docs/usability/evidence/U12-surface.json) and [installation](docs/usability/evidence/U12-install.json) | Historical comparison. Source prefix `45a35a2acda5`. Operator and independent offline qualification remain open. |
| U8 holiday baseline | [Regression](docs/usability/U8-CHECKS.html), [five Guide runs](docs/usability/evidence/U8-walkthrough.json), [five installed runs](docs/usability/evidence/U8-installed-walkthrough.json), [interaction checks](docs/usability/evidence/U8-actions.json), [part checks](docs/usability/evidence/U8-base.json) and [installation](docs/usability/evidence/U8-install.json) | See the [U8 source record](docs/usability/evidence/U8.json), prefix `333f9100be3d`. Independent qualification remains open. |
| C0 reorganization | [2,038 tests on the reorganized source](docs/usability/evidence/C0.json), full module import and eight launchers | Predates U5–U8. |
| I0 regression | [2,038 distinct tests](docs/usability/evidence/I0-tests.json) passed in 1,544.023 s on source `40940a363306`. | 309 modules. No skips. |
| I0 installation | [Verified online and offline setup](docs/usability/evidence/I0.json), including the desktop shortcut and [five W0–W6 workflows on the installed build](docs/usability/evidence/I0-walkthrough.json). | Isolated installation on this PC. Clean Windows qualification is still open. |
| U4 and B0 source | [Integrated tests](docs/usability/evidence/U4.json), [W0–W6](docs/usability/evidence/U4-walkthrough.json) and [base measurements](docs/usability/evidence/B0.json) | Use the pinned runtime. The robot and independent NX measurements identify their own inputs. |
| U4 regression | [2,030 distinct tests passed](docs/usability/CHECKS.html) in 1,494.151 s on source `6d79615871d0`. No skips. | This run predates the installer. |
| Offline source checkout | [Eight hidden Windows launches and 28 focused tests](docs/usability/evidence/U4-offline.json) passed on repeat | Same PC. A first Guide check failed after reporting ready. The exact cause is unresolved. |
| Start of usability work | [1,521 pre-change passes](docs/usability/evidence/U0.json) on 25 December | Baseline only |
| U20 offline package | See the [local archive and receipt](HANDOVER.md#local-offline-handover) on the development PC. | Local only. The published installer downloads its own verified files. |
| Prior Windows offline ZIP | [Private launch and selected tests](docs/evidence/offline.json) from an isolated folder on the same PC | Older than the latest workspace, with no clean-machine sign-off |
| 23 December regression | [1,508 passes in 955.109 seconds](docs/evidence/regression.json), including on-model dimensions and pin seating | Earlier than the local extraction expansion |
| Workspace at the 23 December pause | [Local extraction](docs/guides/EXTRACTION.md), STEP trim checks, two focused runs of 46 and 29 tests and [three external sheet returns](docs/evidence/nx2406-extract.json) | The following full run was stopped on request after 868 successful test lines. It produced no final verdict. |
| Separate prototype | [Cross-part extraction handover](HANDOVER.md#cross-part-extraction) with six new and nine existing checks run separately | Stored in the ignored `.runtime/expand20` folder. It has not been merged into the application. |

**Local material.** Git excludes the runtime, local profiles, robot CAD, converted files, trial logs and separate prototype. Keep those private copies. The historical [file comparison](docs/HANDOVER-FILES.md) identifies the nine prototype files that differed on 23 December.

## Verified scope

The [planning register](docs/FEATURES.md) has 556 rows. The [historical command index](docs/COVERAGE.md) classifies 39 G4, 131 exercised, 361 limited, two under review and 23 deferred. There are [individual examples](docs/ACTIONS.md) for all 306 M1–M4 rows. These examples cover specified inputs. M1–M4 still require sign-off.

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
| M1 | Paused | F1–F4 platform selected, V5 continuous case exercised. All 39 M1 rows have worked examples. |
| M2 | Paused | Editable parts, imported edits, curves, sweeps, surface and regeneration tests |
| M3 | Paused | Nested, constrained, handed and linked design tests |
| M4 | Paused | Independent STEP checks passed on Guide. Clean-machine release checks remain open |
| Extended and Review | Paused | Kinematic joints, reusable modules, display contexts, representation management and advanced surfacing |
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

The proposed sequence is in [the handover](HANDOVER.md#next-checkpoint). Compare the first unexpected part command, then the relevant assembly behavior. Use one reproducible example and the [operator checks](docs/ACCEPTANCE.md#operator-review-checks). Keep any changes separate from the unmerged [cross-part experiment](HANDOVER.md#cross-part-extraction).
