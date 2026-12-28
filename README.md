# Ascend NX | Mechanical CAD project

**Windows x64 · Offline modeling and assemblies · STEP AP203, AP214 and AP242 checked with NX 2406**

Ascend NX runs locally without a paid CAD seat or license server. Siemens NX 2406.1700 provided a workflow reference and a separate STEP translator for the interoperability checks. Only the optional reference trials use NX.

**U21 · Holiday build · 28 December 2026 UTC.** Development is paused. The Windows build is ready for the tested modeling workflows. [Open the design review](docs/usability/U21.html), [follow the 19 illustrated steps in English or Japanese](docs/usability/U21-WALK.html) or [read the one-page handover](docs/usability/HANDOVER.html). Compare [point and tangent snaps](docs/usability/U21-WALK.html#contacts) or [14 open-section results](docs/usability/U21-PATHS.html#nx-compare). Physical operator and independent clean-machine acceptance remain open.

## Install on a new PC

<img src="bat/AscendNX.png" alt="The Ascend NX icon, with a gold insert over a blue and teal socket" width="82" align="right">

1. Open **[Install.bat on GitHub](https://github.com/stefanoKS/Ascend_NX/blob/main/bat/Install.bat)** and choose **Download raw file**. You only need that file.
2. Double-click **Install.bat**. Keep **Create an Ascend NX desktop shortcut** checked and choose **Install**. Allow 3 GB of free space.
3. Choose **Open Ascend NX** or **Open Guide assembly**. Choose **First steps** in setup for the illustrated exercise.

Setup downloads and checks the app and FreeCAD 26.3 (361 MB) automatically. You can work offline after installation. Windows supplies the setup tools. You do not need to install Git or Python or run setup as administrator.

Already have a copy of the project? Open **[bat/Install.bat](bat/Install.bat)** to use its local files. For development, **[Create Desktop Shortcut.bat](bat/Create%20Desktop%20Shortcut.bat)** creates a link to that working copy. See [offline setup, updates and removal](bat/README.md), [first steps](bat/GettingStarted.html) and the [installation review](docs/usability/I0.html).

## Find your way around the project

Double-click [Ascend NX.cmd](Ascend%20NX.cmd) to open a millimeter **Model** with Datum CSYS. **New → Model** restores that starting setup. The separate **Blank** template omits the datum. Use [Open Guide.cmd](examples/Open%20Guide.cmd) to explore an assembly. The developer entry point is [run.cmd](run.cmd).

| Folder | What belongs here |
| --- | --- |
| [bat](bat/README.md) | Online and offline setup, the shortcut and the first-use guide |
| [src](src/README.md) | Application code, including the UI, geometry, assembly and STEP exchange |
| [examples](examples/README.md) | Seven example launchers and three STEP models |
| [runtime](runtime/README.md) | Runtime setup, source launcher and dependency notices |
| [tests](tests/README.md) | Automated tests for the CAD workflows and installer |
| [verification](verification/README.md) | Integration checks, benchmarks and offline package tools |
| [docs](docs/INDEX.md) | User guides, architecture, review pages and reports |

Keep local settings and downloaded binaries in `.runtime`, private example geometry in `local-models` and generated packages in `dist`. These locations are ignored by Git.

## Try the U21 workflow

Open the **[HTML review](docs/usability/index.html)** locally. Its 26 checkpoints describe what was measured, what comes next and where operator feedback would help. [Find a command](docs/usability/U21-COMMANDS.html) by name, ID or field, [inspect its selection rules](docs/usability/SELECTION-REVIEW.html) or follow the [selection guide](docs/usability/SELECTION-GUIDE.md). The review works offline. The linked Siemens topics require internet access.

For a short exercise, open `08 Extrude an open chain.FCStd` from the [separate practice set](HANDOVER.md#local-offline-handover) with **File → Open**. Click blank space, choose **Home → Extrude**, and click the first leg with **Infer Curves**. Both legs should highlight. Set the in-view **End** to 5 mm, press Enter and click OK. The resulting sheet measures **100 mm²**. [Start from a new Model instead](docs/usability/U21-PATHS.html) if you do not have the practice set.

| Try this | What to look for |
| --- | --- |
| [Create a sketch](docs/usability/U21-WALK.html#en-03) | Choose Home → Datum Plane → Inferred, click Datum CSYS → XY plane in the view, enter 5 mm and click OK. Start Sketch, choose Datum Plane 1 and press OK. The grid, constraints and Finish Sketch replace the setup window. |
| [Draw a tangent and a spline](docs/usability/SELECTION-REVIEW.html#studio_spline/points) | Approach a circle from either side for tangency. Hold Shift for a horizontal or vertical line, or Alt for a free point. Finish Sketch. Choose Studio Spline, hover over the center and then the circumference. Use the three dots for snap modes and type filters. |
| [Extrude an open profile](docs/usability/U21-PATHS.html) | Draw a 20 mm line or two legs of 12 and 8 mm. Leave [Infer Curves](docs/usability/SELECTION-REVIEW.html?rule=Infer#extrude/section) active. Type 5 mm in End. Select the sheet to check its area of 100 mm². |
| [Change a sheet to a solid wall](docs/usability/U21-PATHS.html#wall) | Edit the two-leg extrusion. Choose **Offset → Total thickness** and enter **1 mm**. Check for one solid with 100 mm³ volume and 250 mm² area. |
| [Restore a consumed sketch](docs/usability/U16.html) | Ctrl-click a timeline position or Time Stamp. Return to the latest feature. Right-click the extrusion, choose Show Sketch and double-click the profile. |
| [Edit part of a curve](docs/usability/U18.html) | Use the right-click rule menu on a picked segment. Shift-click an end segment to remove it. Pause before clicking to narrow an overlap in QuickPick. |
| [Set the start of a surface](docs/usability/U19.html) | Pick an existing Origin rail in Through Curve Mesh. In Swept, change Seam % and move that section to verify which start follows the move. |
| [Reach a crowded edge](docs/usability/U20.html) | Use Extend Sheet and change Distance in the view. The floating tools adjust around a moved panel. |
| [Choose a region](docs/usability/U13.html) | Hover in a divided sketch. Confirm the opening and the source before clicking. Use a member’s right-click menu to change just one set. |
| [Join separate curves](docs/usability/U14.html) | Select Chain Between. Pick two ends, inspect the section order, then replace one row. |
| [Select faces and rims](docs/usability/U15.html) | Compare Tangent Faces in Thicken and Loop versus Perimeter in Law Extension. |
| [Inspect symbols](docs/usability/ICON-REVIEW.html) | Compare command icons and active selections in both palettes. The [gallery](docs/usability/U21.html#tools) includes the nine Snap Point choices and accepts Japanese searches. |
| [Constrain and mirror](docs/usability/U17.html) | Seat a pin, map it to the opposite bore, edit the plate in the assembly and inspect the four mates. |

The [part benchmark](docs/usability/evidence/U21-base.json) opened 190 tools. It recorded 82 immediate creations with undo, 189 saved edit checks and one independent copy. The [input review](docs/usability/SELECTION-REVIEW.html) covers 894 input visits across part tools, 100 datum and WCS methods and 20 constraint types. Opening an input does not establish that every geometry case succeeds.

The [test index](docs/usability/U21-CHECKS.html) lists the individual cases. [Validation](docs/VALIDATION.md) separates automated CAD checks, simulated displays, independent STEP returns through NX and the private UR10e benchmark. Only the optional reference measurements require Siemens software. The example parts and replay tools run without it.

[Project handover](HANDOVER.md) · [Technology and libraries](docs/TECHNOLOGY.md) · [All guides](docs/INDEX.md) · [December 23 archive](docs/reports/GPT_NX-holiday-handover-2026-12-23.pdf)

After preparing the pinned runtime, run `python -IB -X utf8 docs/usability/check_part_flow.py` for the illustrated part and `python -IB -X utf8 docs/usability/replay_selection.py --display` for nine comparisons. Each run writes to a new folder under `.runtime/checks`.

## Start from a project folder

On Windows x64, open **[Ascend NX.cmd](Ascend%20NX.cmd)** for a new Model or **[Open Guide.cmd](examples/Open%20Guide.cmd)** for an assembly. First launch needs the [pinned FreeCAD archive or a one-time download](runtime/README.md). Double-click **Plate-1**, open **Expressions**, select **HalfSpacing** and type **40 mm** to move both pins. Use **Ctrl+Z** to undo. [Read the integrated guide](docs/guides/INTEGRATED.md) or open the [tested STEP sample](examples/Guide.step).

![Ascend NX with the Guide assembly in the shared work area](docs/usability/evidence/u4-guide.png)

**[Open UR10e.cmd](examples/Open%20UR10e.cmd)** opens a prepared private project when available. A new checkout opens an analytic training arm. To prepare the six joints from your own official model, use **Open UR10e → Open STEP or ZIP…**. The [robot guide](docs/guides/UR10E.md) lists the accepted input, target and test results. Vendor geometry and converted projects stay local. A CAD pose provides no collision check or robot control.

**[Open the STEP Guide](examples/Open%20STEP%20Guide.cmd)** to work from imported solids. Select **Plate-1**, press **Ctrl+K** and type **Seat pins**. [Create the four pin constraints](docs/guides/SEAT-COMPONENTS.md) and [type a new hole spacing on the model](docs/guides/DRIVING.md). Both pins follow the revised plate. [See six edited returns through NX](docs/evidence/nx2406-seat.json).

Try **Ctrl+Shift + middle click** in the assembly view, then choose **Move Component**. Use **F8** to look straight at a selected flat face. [Customize mouse and radial tools](docs/guides/NAVIGATION.md).

[Open the linear stage](examples/Open%20Linear%20Stage.cmd) and change **Turns** in **Expressions**. A quarter turn of the handwheel moves the saddle by 1.5 mm. Find **Play Motion** with **Ctrl+K** for a [12-second example](docs/evidence/play-stage.mp4). [Adjust the pitch or limits](docs/guides/LINEAR-STAGE.md) or [inspect the STEP assembly](examples/LinearStage.step).

Select a body, then use **Ctrl+K → Extract region** to create [an associative sheet](docs/guides/EXTRACTION.md). Pick the top and bottom as stopping faces to keep just the sides. Choose **Extract tangent faces** to follow a fillet.

[Open Indexed Plates](examples/Open%20Index%20Set.cmd) and double-click **Index set**. Change the copy count on the model. **Station** and **Twist** control the spacing and rotation. [Try the 12 motion methods](docs/guides/MOVE-OBJECT.md) or open the [mixed STEP file](examples/IndexSet.step).

[Open the four-bar linkage](examples/Open%20Four%20Bar.cmd) and choose **Expressions**. Select **InputAngle** and drag the slider. Release it to preview the closed linkage. Cancel or commit the motion, then try the shared arm length. [See the controls](docs/evidence/expressions.png).

Select a body and press **F2** to rename the feature. **Ctrl+G** groups selected features. In Block, set the height to `Wall = 24 mm` and width to `2 * Wall + 10 mm` directly on the model. [Edit named dimensions](docs/guides/INTEGRATED.md#edit-dimensions-and-formulas) or [resize a group together](docs/guides/INTEGRATED.md#edit-several-features-together). Use **Ctrl+K** to find a command. Pin favorites from the ribbon's right-click menu and assign shortcuts under **Tools → Customize Favorites**.

**File → Export STEP** supports solids, sheets and optional paths in mm or inches. Choose **Include model curves and sketch outlines** for paths. [See the measured NX results](docs/EXCHANGE.md#external-results) for shared components, twisted forms, multi-body parts and free curves. Keep an FCStd project for the editable feature history and assembly mates.

Use [F6 in Sketch](docs/guides/SKETCH.md) to change the input method while drawing. [Related Constraints](docs/guides/MATE-OPTIONS.md) traces the assembly relations on a selected component. [Move Face](docs/guides/FACE-OPTIONS.md) accepts local XYZ drags and named lengths on imported solids.

Try [Cone by half angle](docs/guides/PRIMITIVES.md), [Point Set and a row of holes](docs/guides/POINT-SETS.md), [multi-plate hole series](docs/guides/HOLE-OPTIONS.md), [Studio Spline and Bridge Curve](docs/guides/CURVE-INPUTS.md) or [batch rename and group suppression](docs/guides/GROUPS.md).

[See the individual checks for 306 commands](docs/ACTIONS.md), [the command verification index](docs/COVERAGE.md) and [the illustrated modeling and assembly guide](docs/guides/INTEGRATED.md). This is a private development build. Particular surfaces, freeform operations and assembly relations have documented input restrictions.

Launch [run.cmd](run.cmd) and choose **Home → Datum CSYS**. Drag the orange center, a colored arrow or a rotation grip. Click a grip to enter exact increments. [See the seven controls](docs/guides/DATUM-SETTINGS.md#automatic-placement) or [enter a named increment at the handle](docs/guides/INTEGRATED.md#position-a-coordinate-system).

**[Datum options and illustrated workflow](docs/guides/DATUM-SETTINGS.md)** · Select Top in the example and open Modeling. Use Offset plane for a spaced set, At angle for a new angled support or Rotate datum to change Top itself. The orange grip changes the active distance or angle. The [datum sweep](docs/guides/DATUM-SETTINGS.md#verification) exercised 62 methods and 12 WCS modes.

Double-click [Open example.cmd](examples/Open%20example.cmd) to explore the rotated CSYS, linked plane, mirrored point and axis. Use [run.cmd](run.cmd) for a new Model. Double-click Fixture A in the Part Navigator and change its first offset from 100 to 125. The dependent geometry updates in preview.

[Operator guide, controls and G4 results](docs/M0.md) · [Runtime setup](runtime/README.md) · [Current status](STATUS.md)

Run these examples from the project folder. `test` uses a temporary profile. A successful `verify` replaces the historical command and regression reports. Use a separate source copy for that operation. See [verification notes](docs/VALIDATION.md).

```powershell
.\run.cmd
.\run.cmd --example
.\run.cmd --guide
.\run.cmd --four-bar
.\run.cmd --stage
.\run.cmd --index-set
.\run.cmd --ur10e
.\run.cmd test
.\run.cmd check-ui .runtime\ui-report.json
.\run.cmd benchmark-base .runtime\base-report.json
.\run.cmd verify
```

Save native Ascend NX projects in FCStd to preserve history and assembly constraints. STEP transfers base geometry and structure. [Six NX round trips](docs/evidence/nx2406-output.json) preserved the Guide assembly, shared pins, positions and handed stops in both unit systems. [Independent NX inputs](docs/evidence/nx2406-schemas.json) cover separate blocks and exported assemblies. Names, colors, face numbering and measured properties can change on return. Drafting is excluded.

### Use the offline copy

Use `dist/Ascend_NX-Windows-x64-offline.zip` and its companion checksum for the private offline build when present. Extract it into a new writable folder. Run [Install Offline.bat](bat/Install%20Offline.bat) from its `bat` folder or open the supplied launchers. The portable copy includes the pinned runtime archive. A Git checkout needs a local archive or a first download. Keep the older `GPT_NX` archive separate. See [installation](bat/README.md) and [package checks](docs/VALIDATION.md#offline-package).

## Project plan

- [Filter the 556 items by stage and evidence](docs/reports/GPT_NX-feature-evidence-2026-12-23.xlsx) or [browse the planning register](docs/FEATURES.md).
- [Review the ribbon tabs and sweep family](docs/RIBBON.md) and [the Siemens documentation and local command survey](docs/NX-SOURCES.md).
- [Read the implementation sequence](PLAN.md), [architecture comparison](docs/ARCHITECTURE.md) and [stage-specific staffing](docs/ORCHESTRATION.md).

## What success looks like

**One NX-style Modeling workflow.** Open the fixture, make the plate the Work Part, select its named datum plane and start **Extrude**. Choose **Sketch Section**, draw on a plane and select **Finish Sketch**. The same Extrude dialog resumes with the section filled in. Set the depth and accept. You can also start with existing curves or a standalone sketch.

Use Extrude again with an open section to create a sheet. Pick that sheet to trim the plate. Add holes, seat a pin, move it, mirror it and change the hole spacing with the fixture still displayed. Both pins follow. Save the editable project and exchange the assembly through STEP.

The user chooses commands directly. Modeling, Curve, Surface and Assembly are ribbon tabs in one session. Browsing them preserves the active edit. A temporary sketch edit returns to its caller. The Work Part determines where geometry belongs. The Displayed Part determines what stays on screen. See the [continuous fixture walkthrough](docs/WORKFLOWS.md).

## Decisions at a glance

| Question | Plan |
| --- | --- |
| How close to NX? | Match the sequence of actions, selection, previews, edits and recovery. Benchmark representative tasks on the installed version before claiming parity. |
| How will we build it? | F4 selected the bundled FreeCAD and OCCT runtime with a custom PySide6 workspace and project-owned solvers. |
| How do we keep edits? | Use native project data for sketches, features, links, mates and undoable edits. Save as FCStd with versioned project metadata. |
| How do we exchange models? | Require STEP part and assembly import and export. Verify hierarchy, repeated instances, placements, geometry, units and handedness. No promise of recovering source CAD history or constraints from STEP. |
| What about Parasolid? | Revisit if a suitable no-fee implementation is verified. No Parasolid, NX installation or NX file reader is required to run the product. |
| Who works together? | One lead and a verifier for datum work. Grow to three specialists plus the lead only for independent tasks. |
| What comes last? | Drafting starts only after the complete modeling and assembly release passes. |

## Documents

| Start here | Use it for |
| --- | --- |
| [Handover](HANDOVER.md) | Current checks, source and package versions, work to preserve and the next checkpoint |
| [Technology and libraries](docs/TECHNOLOGY.md) | Architecture, direct imports, versions and runtime provenance |
| [Verification record](docs/VALIDATION.md) | Test snapshots, exchange counts and open release requirements |
| [Guide index](docs/INDEX.md) | Every operating guide and specialist reference |
| [Delivery plan](PLAN.md) | Milestones, dependencies, first work orders and stop conditions |
| [Product requirements](docs/REQUIREMENTS.md) | What the first 3D release must do |
| [Workflow specification](docs/WORKFLOWS.md) | NX-style operator sequences and comparison protocol |
| [Architecture decisions](docs/ARCHITECTURE.md) | Technology choice, operations, data ownership and failure handling |
| [File exchange](docs/EXCHANGE.md) | Native save, STEP, compatibility and data loss |
| [Acceptance tests](docs/ACCEPTANCE.md) | Reference fixture, test matrix and release evidence |
| [Fixture specification](docs/fixtures/guide-fixture.json) | Machine-readable dimensions, poses and expected measurements |
| [Agent instructions](AGENTS.md) | How to start and finish a work item |
| [Orchestration](docs/ORCHESTRATION.md) | Assignments, integration order, handoffs and reviews |
| [Project status](STATUS.md) | Current stage, pending work and next session |
| [Evidence and dependencies](docs/REFERENCES.md) | Local observations, official sources and unverified assumptions |

For the original planning baseline see the [project brief](docs/reports/CAD-project-plan.pdf) and [planning workbook](docs/reports/CAD-feature-register.xlsx). Read [AGENTS.md](AGENTS.md) and the [current status](STATUS.md) before resuming implementation.
