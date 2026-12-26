# Ascend NX documentation

**26 December 2026 · Installation, usability and command review**

Open [the offline design review](usability/index.html) in a browser. The owner resumed part and assembly work after the holiday handover. Check [which copy to use](../STATUS.md#which-copy-to-use) before comparing results with the older Windows ZIP.

| I want to | Start here | Supporting material |
| --- | --- | --- |
| Set up a Windows PC | [Get Install.bat](https://github.com/stefanoKS/Ascend_NX/blob/main/bat/Install.bat) · [First steps](../bat/GettingStarted.html) | [Install, repair and work offline](../bat/README.md) · [Installation review](usability/I0.html) |
| Compare command windows and selection | [Windows](usability/U1.html) · [Picking rules](usability/U2.html) | [Original baseline](usability/U0.html) · [Siemens and NXOpen references](usability/NX-REFERENCE.md) |
| Find a tool or show a hidden command | [Ribbon and view controls](usability/U3.html) | [Icon gallery](usability/U3.html#tools) · [Ribbon locations](RIBBON.md) |
| Try a complete modeling session | [Guide workflow](usability/U4.html) | [Measurements](usability/evidence/U4-walkthrough.json) · [Test summary](usability/evidence/U4.json) |
| Check an individual test | [Search verified test cases](usability/CHECKS.html) | [Case inventory](usability/evidence/U4-tests.json) · [Offline launches](usability/evidence/U4-offline.json) |
| Review base features | [Part review](usability/B0.html) · [Search commands](usability/BASE-COMMANDS.html) | [Five surface commands](usability/BASE-COMMANDS.html#five) · [Option checks](usability/OPTIONS.html) |
| Position a tool by its tip | [UR10e review](usability/B1.html) | [Prepare the assembly and solve](UR10E.md) · [NX return](usability/evidence/B1-nx.json) |
| Pick up the project | [Handover](../HANDOVER.md) | [File comparison and checksums](HANDOVER-FILES.md) · [Printable handover](../output/pdf/GPT_NX-holiday-handover-2026-12-23.pdf) |
| Understand the software | [Technology and libraries](TECHNOLOGY.md) | [Architecture decisions](ARCHITECTURE.md) · [Windows runtime and notices](../runtime/README.md) |
| Use an example | [Start the application](../README.md) | [Operating guide](INTEGRATED.md) · [Mouse controls](NAVIGATION.md) |
| Review progress | [Status](../STATUS.md) | [Validation](VALIDATION.md) · [Filterable workbook](../outputs/01a2a268-b884-78b0-a337-09d3d9ed0a68/GPT_NX-feature-evidence-2026-12-23.xlsx) |
| Review a planned command | [Feature register](FEATURES.md) | [Command ratings](COVERAGE.md) · [Individual examples](ACTIONS.md) |
| Prepare a future work order | [Plan](../PLAN.md) · [Agent instructions](../AGENTS.md) | [Orchestration](ORCHESTRATION.md) · [Acceptance tests](ACCEPTANCE.md) |

## Follow an example

The ribbon tabs are ways to find commands. Changing tabs leaves the work target, displayed assembly and command context in the same window. See the [workflow sequence](WORKFLOWS.md) and [ribbon map](RIBBON.md).

| Starting file or launcher | Try this | Expected observation |
| --- | --- | --- |
| [Datum example](../Open%20example.cmd) | [M0 exercise](M0.md) and [automatic CSYS](DATUM-SETTINGS.md) | Moving the WCS leaves an existing fixed datum in place. |
| [Native Guide](../Open%20Guide.cmd) | [Work Part changes](INTEGRATED.md#try-a-shared-edit), [group and rename](GROUPS.md) | The displayed assembly stays visible while editing a definition. |
| [STEP Guide](../Open%20STEP%20Guide.cmd) · [STEP file](../examples/Guide.step) | [Seat both pins](SEAT-COMPONENTS.md) then [change the spacing](DRIVING.md) | Four new constraints position the pins. FCStd retains them. |
| [Four Bar](../Open%20Four%20Bar.cmd) | Change `InputAngle` in Expressions and inspect [constraints and motion](MATE-OPTIONS.md) | The four-bar linkage moves while the parent assembly stays displayed. |
| [Linear Stage](../Open%20Linear%20Stage.cmd) · [STEP file](../examples/LinearStage.step) | [Change Turns](LINEAR-STAGE.md) · [Play Motion video](evidence/play-stage.mp4) | 4.25 turns at 6 mm per turn give 25.5 mm of travel. |
| [Indexed Plates](../Open%20Index%20Set.cmd) · [STEP file](../examples/IndexSet.step) | [Edit a copy set](MOVE-OBJECT.md) | The export has three solids and three sheets, plus three arcs when included. |
| [Empty part](../run.cmd) | [Create a block](PRIMITIVES.md) and [extract four side faces](EXTRACTION.md) | A length change from 30 to 36 mm increases the area from 1,000 to 1,120 mm². |

The earlier offline ZIP has no STEP Guide or Indexed Plates launchers. The [offline record](VALIDATION.md#offline-package) lists what that package actually exercised.

## Find an operation

| Task | Guides |
| --- | --- |
| Create sections and shapes | [Sketch and dimensions](SKETCH.md) · [Extrude and Revolve](EXTENTS.md) · [Primitive solids](PRIMITIVES.md) |
| Define paths and surfaces | [Curve inputs](CURVE-INPUTS.md) · [Point sets](POINT-SETS.md) · [Sweep and Through Curves](SWEEP-OPTIONS.md) · [Sheet edits and Mid Surface](SURFACE-OPTIONS.md) |
| Add detail | [Holes and threads](HOLE-OPTIONS.md) · [Cuts, groove and boss](CUT-OPTIONS.md) · [Blend and chamfer](EDGE-DETAILS.md) · [Draft Faces and Shell](WALL-OPTIONS.md) |
| Edit existing geometry | [Face edits](FACE-OPTIONS.md) · [Direct dimensions](DRIVING.md) · [Extract Geometry](EXTRACTION.md) · [Move and copy](MOVE-OBJECT.md) |
| Reuse part geometry | [Feature and body mirrors](PART-MIRROR.md) · [Face patterns and renewal](RENEW.md) · [Groups](GROUPS.md) |
| Position components | [Component edits](ASSEMBLY-EDITS.md) · [Assembly constraints](MATE-OPTIONS.md) · [Pin seating](SEAT-COMPONENTS.md) · [Linear stage](LINEAR-STAGE.md) |
| Change product structure | [Component arrays](COMPONENT-ARRAYS.md) · [Mirrored assemblies](MIRROR-OPTIONS.md) · [Remove, replace and reparent](RESTRUCTURE.md) |
| Save or share | [File and STEP contract](EXCHANGE.md) · [Lightweight GLB](LIGHTWEIGHT.md) · [Project Revisions](REVISIONS.md) · [Command recording and Python](../automation_api/README.md) |
| Review specialist examples | [Stock](STOCK.md) · [Tooling](TOOLING.md) · [Additive](ADDITIVE.md) · [Structures](STRUCTURES.md) · [Composites](COMPOSITES.md) · [PCB](PCB.md) · [2D studies](STUDIES2D.md) · [Stereo review](IMMERSIVE.md) |

## Interpret the records

- [Product requirements](REQUIREMENTS.md) and the [acceptance plan](ACCEPTANCE.md) describe the target. A guide explains a supported path. A passing example covers the conditions it tested.
- [NX source scope](NX-SOURCES.md) explains the 329 matches from four tabs. [References](REFERENCES.md) records the comparison environment and source material. The scope is mechanical design. Drafting remains last.
- [FEATURES.md](FEATURES.md) participates in the program fingerprint. [COVERAGE.md](COVERAGE.md) and [ACTIONS.md](ACTIONS.md) belong to the completed run. These three files and the raw evidence are preserved. [Validation](VALIDATION.md) records later evidence separately.
- The [original plan PDF](../output/pdf/CAD-project-plan.pdf) and [planning workbook](../outputs/01a2a268-b884-78b0-a337-09d3d9ed0a68/CAD-feature-register.xlsx) remain available for historical comparisons. Use the handover and evidence workbook above for the holiday snapshot.
