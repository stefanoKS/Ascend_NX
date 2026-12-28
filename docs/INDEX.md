# Ascend NX documentation

**28 December 2026 · U21 holiday handover**

Start with the [one-page overview](usability/HANDOVER.html), [technical handover](../HANDOVER.md), [current status](../STATUS.md) and [offline HTML review](usability/index.html). The original reports, test lists and 23 December inventory refer to their own snapshots. Review the [build comparison](../STATUS.md#which-copy-to-use) before drawing conclusions from them.

| I want to | Start here | Supporting material |
| --- | --- | --- |
| Follow the seven owner reports | [Datum to sheet](usability/U21.html) · [Operator steps](usability/U21-WALK.html) · [日本語](usability/U21-WALK.html#ja-01) | [Part walk](usability/evidence/U21-part.json) · [Independent STEP return](usability/evidence/U21-exchange.json) |
| Distinguish On and Tangent | [Compare hover with the accepted contact](usability/U21-WALK.html#contacts) | [Five fixed pixels](usability/evidence/U21-contacts.json) · [Installed checks](usability/evidence/U21-installed-picks.json) |
| Type an open profile | [Profile and Polyline](usability/U21-PATHS.html) · [日本語](usability/U21-PATHS.html#ja-profile-01) | [Check 12 + 8 mm paths](usability/evidence/U21-paths.json) · [Seven typed trials](usability/evidence/U21-typed.json) · [Pointer comparison](usability/evidence/U21-new-model.json) |
| Add a wall to an open section | [Sheet, wall and result](usability/U21-PATHS.html#wall) | [Offset measurements](usability/evidence/U21-wall.json) · [Saved sheet edits](../tests/extents/test_wall_output.py) |
| Choose the wall direction | [14 NX comparisons](usability/U21-PATHS.html#nx-compare) | [NXOpen inputs](usability/evidence/U21-nx-offsets.json) · [Ascend results](usability/evidence/U21-offsets.json) |
| Check two returned sheets | [Export and reimport](EXCHANGE.md#u21--a-pair-of-open-sheets) | [Comparison script](usability/check_sheet_exchange.py) · [NX return measurements](usability/evidence/U21-exchange.json) |
| Inspect Studio Spline | [Compare 324 curves](usability/U21-SPLINES.html) | [NX measurements](usability/evidence/U21-nx2406.json) · [Ascend results](usability/evidence/U21-splines.json) |
| Review the current command list | [Search 642 entries](usability/U21-COMMANDS.html) · [U21](usability/U21.html) | [476 command routes](usability/evidence/U21-actions.json) · [190 part panels](usability/evidence/U21-base.json) |
| Edit picked members | [U18](usability/U18.html) · [Composite Curve](usability/CURVE-INTERACTION.md) | [Fresh-process rail check](usability/check_rail.py) · [QuickPick](usability/evidence/U20-feedback.json) |
| Choose a mesh or sweep start | [U19](usability/U19.html) | [Measured network](usability/evidence/U19-network.json) |
| Keep the next click clear | [U20](usability/U20.html) | [Extend Sheet](usability/evidence/U21-extend.json) · [Repeat the checks](usability/replay_selection.py) |
| Move in history or show a sketch | [U9](usability/U9.html) · [Navigation steps](usability/NAVIGATOR-INTERACTION.md) | [Click tests](../tests/integration/test_history_pointer.py) · [Plate measurements](usability/evidence/U9-plate.json) |
| Inspect a pick window or a symbol | [Selection by command](usability/SELECTION-REVIEW.html) · [U10](usability/U10.html) · [U11](usability/U11.html) | [Icon scope](usability/ICONS-OPTIONS.md) · [Alternate modes](usability/evidence/U21-optional.json) |
| Check the selected interval | [Three-cutter illustration](usability/evidence/U10-cut-selection.png) · [Curve guide](usability/CURVE-INTERACTION.md) | [Reopen results](usability/evidence/U10-span.json) · [Spline regression](../tests/extents/test_section_intent.py) |
| Find or compare icons | [Search 683 entries](usability/U21.html#tools) · [Try 12 pairs](usability/ICON-REVIEW.html) | [Rendering checks](usability/evidence/U11-art.json) |
| Compare a workflow with NX | [Comparison plan](usability/PARITY-PLAN.md) · [Reference key](NX-SOURCES.md) | [Gate criteria](usability/GATES.md) · [Review feedback](usability/U21.html#feedback-title) |
| Pick objects or change view | [U5 navigators](usability/U5.html) · [Mouse and view comparison](usability/NX-CLICK-AUDIT.md) | [History and suppression](usability/NAVIGATOR-INTERACTION.md) · [Display controls](usability/evidence/U8-display-options.json) |
| Edit sketches | [U6](usability/U6.html) · [Reentry, arcs and constraints](usability/SKETCH-INTERACTION.md) | [Dimension entry](guides/SKETCH.md) · [Sketch options](usability/evidence/U6-sketch-options.json) |
| Select curves or position a datum | [U7](usability/U7.html) · [Path and station guide](usability/CURVE-INTERACTION.md) | [Datum methods](usability/evidence/U8-methods-options.json) · [Surface comparison](usability/NX-SURFACE-AUDIT.md) |
| Check assembly positioning | [Assembly options](usability/ASSEMBLY-OPTIONS.md) · [Cylindrical Joint](usability/CYLINDRICAL-JOINT.md) | [Constraints](guides/MATE-OPTIONS.md) · [Occurrence selection](usability/NAVIGATOR-INTERACTION.md) |
| Review detailed command gaps | [Modeling](usability/NX-MODELING-AUDIT.md) · [Editing](usability/NX-EDIT-AUDIT.md) | [Analysis](usability/NX-ANALYSIS-AUDIT.md) · [Tools](usability/NX-TOOLS-AUDIT.md) |
| Verify a current case | [U21 tests](usability/U21-CHECKS.html) · [Case list](usability/evidence/U21-tests.json) | [Source and verdict](usability/evidence/U21.json) · [Guide runs](usability/evidence/U21-guide.json) · [Installation](usability/evidence/U21-install.json) |
| Find or change code | [Source map](../src/README.md) · [Application entry](../src/ui/main.py) | [Tests](../tests/README.md) · [Verification tools](../verification/README.md) |
| Run a sample model | [Examples and launchers](../examples/README.md) | [Integrated workflow](guides/INTEGRATED.md) · [Robot assembly](guides/UR10E.md) |
| Set up a Windows PC | [Get Install.bat](https://github.com/stefanoKS/Ascend_NX/blob/main/bat/Install.bat) · [First steps](../bat/GettingStarted.html) | [Install, repair and work offline](../bat/README.md) · [Installation review](usability/I0.html) |
| Compare command windows and selection | [Windows](usability/U1.html) · [Picking rules](usability/U2.html) | [Original baseline](usability/U0.html) · [Siemens and NXOpen references](usability/NX-REFERENCE.md) |
| Find a tool or show a hidden command | [Ribbon and view controls](usability/U3.html) | [Icon gallery](usability/U3.html#tools) · [Ribbon locations](RIBBON.md) |
| Review the earlier U4 session | [Guide workflow](usability/U4.html) | [Measurements](usability/evidence/U4-walkthrough.json) · [Test summary](usability/evidence/U4.json) |
| Review U4 tests | [Search verified test cases](usability/CHECKS.html) | [Case inventory](usability/evidence/U4-tests.json) · [Offline launches](usability/evidence/U4-offline.json) |
| Review the earlier B0 trial | [Part review](usability/B0.html) · [Search commands](usability/BASE-COMMANDS.html) | [Five surface commands](usability/BASE-COMMANDS.html#five) · [Option checks](usability/OPTIONS.html) |
| Position a tool by its tip | [UR10e review](usability/B1.html) | [Prepare the assembly and solve](guides/UR10E.md) · [NX return](usability/evidence/B1-nx.json) |
| Pick up the project | [Handover](../HANDOVER.md) | [23 December source comparison](HANDOVER-FILES.md) · [Archived 23 December handover](reports/GPT_NX-holiday-handover-2026-12-23.pdf) |
| Understand the software | [Technology and libraries](TECHNOLOGY.md) | [Architecture decisions](ARCHITECTURE.md) · [Windows runtime and notices](../runtime/README.md) |
| Use an example | [Start the application](../README.md) | [Operating guide](guides/INTEGRATED.md) · [Mouse controls](guides/NAVIGATION.md) |
| Review progress | [Status](../STATUS.md) | [Validation](VALIDATION.md) · [Filterable workbook](reports/GPT_NX-feature-evidence-2026-12-23.xlsx) |
| Review a planned command | [Feature register](FEATURES.md) | [Command ratings](COVERAGE.md) · [Individual examples](ACTIONS.md) |
| Prepare a future work order | [Plan](../PLAN.md) · [Agent instructions](../AGENTS.md) | [Orchestration](ORCHESTRATION.md) · [Acceptance tests](ACCEPTANCE.md) |

## Current modeling checks

[Selection steps](usability/SELECTION-GUIDE.md) · [U13 Inside picks](usability/U13.html) · [U14 Sections](usability/U14.html) · [U15 Faces and edges](usability/U15.html) · [U16 Integrated review](usability/U16.html) · [U17 Assembly and STEP](usability/U17.html) · [U18 Curve edits](usability/U18.html) · [U19 Surface picks](usability/U19.html) · [U20 Layout](usability/U20.html) · [U21 Datum to sheet](usability/U21.html)

## Follow an example

The ribbon tabs are ways to find commands. Changing tabs leaves the work target, displayed assembly and command context in the same window. See the [workflow sequence](WORKFLOWS.md) and [ribbon map](RIBBON.md).

| Starting file or launcher | Try this | Expected observation |
| --- | --- | --- |
| [Datum example](../examples/Open%20example.cmd) | [M0 exercise](M0.md) and [automatic CSYS](guides/DATUM-SETTINGS.md) | Moving the WCS leaves an existing fixed datum in place. |
| [Native Guide](../examples/Open%20Guide.cmd) | [Work Part changes](guides/INTEGRATED.md#try-a-shared-edit), [group and rename](guides/GROUPS.md) | The displayed assembly stays visible while editing a definition. |
| [STEP Guide](../examples/Open%20STEP%20Guide.cmd) · [STEP file](../examples/Guide.step) | [Seat both pins](guides/SEAT-COMPONENTS.md) then [change the spacing](guides/DRIVING.md) | Four new constraints position the pins. FCStd retains them. |
| [Four Bar](../examples/Open%20Four%20Bar.cmd) | Change `InputAngle` in Expressions and inspect [constraints and motion](guides/MATE-OPTIONS.md) | The four-bar linkage moves while the parent assembly stays displayed. |
| [Linear Stage](../examples/Open%20Linear%20Stage.cmd) · [STEP file](../examples/LinearStage.step) | [Change Turns](guides/LINEAR-STAGE.md) · [Play Motion video](evidence/play-stage.mp4) | 4.25 turns at 6 mm per turn give 25.5 mm of travel. |
| [Indexed Plates](../examples/Open%20Index%20Set.cmd) · [STEP file](../examples/IndexSet.step) | [Edit a copy set](guides/MOVE-OBJECT.md) | The export has three solids and three sheets, plus three arcs when included. |
| [Empty part](../run.cmd) | [Create a block](guides/PRIMITIVES.md) and [extract four side faces](guides/EXTRACTION.md) | A length change from 30 to 36 mm increases the area from 1,000 to 1,120 mm². |

The earlier offline ZIP has no STEP Guide or Indexed Plates launchers. The [offline record](VALIDATION.md#offline-package) lists what that package actually exercised.

## Find an operation

| Task | Guides |
| --- | --- |
| Create sections and shapes | [Sketch and dimensions](guides/SKETCH.md) · [Extrude and Revolve](guides/EXTENTS.md) · [Primitive solids](guides/PRIMITIVES.md) |
| Define paths and surfaces | [Curve inputs](guides/CURVE-INPUTS.md) · [Point sets](guides/POINT-SETS.md) · [Sweep and Through Curves](guides/SWEEP-OPTIONS.md) · [Sheet edits and Mid Surface](guides/SURFACE-OPTIONS.md) |
| Add detail | [Holes and threads](guides/HOLE-OPTIONS.md) · [Cuts, groove and boss](guides/CUT-OPTIONS.md) · [Blend and chamfer](guides/EDGE-DETAILS.md) · [Draft Faces and Shell](guides/WALL-OPTIONS.md) |
| Edit existing geometry | [Face edits](guides/FACE-OPTIONS.md) · [Direct dimensions](guides/DRIVING.md) · [Extract Geometry](guides/EXTRACTION.md) · [Move and copy](guides/MOVE-OBJECT.md) |
| Reuse part geometry | [Feature and body mirrors](guides/PART-MIRROR.md) · [Face patterns and renewal](guides/RENEW.md) · [Groups](guides/GROUPS.md) |
| Position components | [Component edits](guides/ASSEMBLY-EDITS.md) · [Assembly constraints](guides/MATE-OPTIONS.md) · [Pin seating](guides/SEAT-COMPONENTS.md) · [Linear stage](guides/LINEAR-STAGE.md) |
| Change product structure | [Component arrays](guides/COMPONENT-ARRAYS.md) · [Mirrored assemblies](guides/MIRROR-OPTIONS.md) · [Remove, replace and reparent](guides/RESTRUCTURE.md) |
| Save or share | [File and STEP contract](EXCHANGE.md) · [Lightweight GLB](guides/LIGHTWEIGHT.md) · [Project Revisions](guides/REVISIONS.md) · [Command recording and Python](../src/automation_api/README.md) |
| Review specialist examples | [Stock](guides/STOCK.md) · [Tooling](guides/TOOLING.md) · [Additive](guides/ADDITIVE.md) · [Structures](guides/STRUCTURES.md) · [Composites](guides/COMPOSITES.md) · [PCB](guides/PCB.md) · [2D studies](guides/STUDIES2D.md) · [Stereo review](guides/IMMERSIVE.md) |

## Interpret the records

- [Product requirements](REQUIREMENTS.md) and the [acceptance plan](ACCEPTANCE.md) describe the target. A guide explains a supported path. A passing example covers the conditions it tested.
- [NX source scope](NX-SOURCES.md) explains the 329 matches from four tabs. [References](REFERENCES.md) records the comparison environment and source material. The scope is mechanical design. Drafting remains last.
- [FEATURES.md](FEATURES.md) participates in the program fingerprint. [COVERAGE.md](COVERAGE.md) and [ACTIONS.md](ACTIONS.md) belong to the earlier discovery run. These three files and the raw evidence are preserved. [Validation](VALIDATION.md) records later evidence separately.
- The [original plan PDF](reports/CAD-project-plan.pdf) and [planning workbook](reports/CAD-feature-register.xlsx) remain available for historical comparisons. The dated handover PDF and evidence workbook refer to 23 December. The [26 December handover](../HANDOVER.md) and [U8](usability/U8.html) describe the current pause.
