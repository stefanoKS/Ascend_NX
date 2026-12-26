# Ascend NX | Mechanical CAD project

**Windows x64 · Offline modeling and assemblies · STEP AP203, AP214 and AP242 checked with NX 2406**

Ascend NX runs locally without a paid CAD seat or license server. Siemens NX 2406.1700 provided a workflow reference and a separate STEP translator for the interoperability checks. Only the optional reference trials use NX.

## Install on a new PC

<img src="bat/AscendNX.png" alt="The Ascend NX icon, with a gold insert over a blue and teal socket" width="82" align="right">

1. Open **[Install.bat on GitHub](https://github.com/stefanoKS/Ascend_NX/blob/main/bat/Install.bat)** and choose **Download raw file**. You only need that file.
2. Double-click **Install.bat**. Keep **Create an Ascend NX desktop shortcut** checked and choose **Install**. Allow 3 GB of free space.
3. Choose **Open Ascend NX** or **Open Guide assembly**. Use **First steps** for an illustrated exercise.

Setup downloads and checks the app and FreeCAD 26.3 (361 MB) automatically. You can work offline after installation. Windows supplies the setup tools. You do not need to install Git or Python or run setup as administrator.

Already have a copy of the project? Open **[bat/Install.bat](bat/Install.bat)** to use its local files. For development, **[Create Desktop Shortcut.bat](bat/Create%20Desktop%20Shortcut.bat)** launches that working copy directly. See [offline setup, updates and removal](bat/README.md), [first steps](bat/GettingStarted.html) and the [installation review](docs/usability/I0.html).

## Review the 26 December build

Open the **[design review](docs/usability/index.html)** in a browser from a local copy. Each of the eight reviews shows the current implementation, the next check and the feedback requested. Start with [five surface commands](docs/usability/BASE-COMMANDS.html#five), [search all 472 commands](docs/usability/BASE-COMMANDS.html), or [check specific options](docs/usability/OPTIONS.html). These offline pages include screenshots and the measured limits. Full Siemens NX equivalence remains unverified.

The [U4 test browser](docs/usability/CHECKS.html) covers the 2,030 cases in the integrated usability run before setup was added. Search a case name and open its source to check the exact inputs. The [installation checks](docs/usability/evidence/I0.json) and [verification record](docs/VALIDATION.md) explain the newer results and remaining physical checks.

The application keeps sketch, solid, sheet and assembly work together. Try the new [command windows](docs/usability/U1.html), [selection rules](docs/usability/U2.html), [ribbon customization and view tools](docs/usability/U3.html) and [continuous workflow](docs/usability/U4.html). The [robot review](docs/usability/B1.html) covers a separate assembly and inverse kinematics trial.

[Handover](HANDOVER.md) · [Technology and libraries](docs/TECHNOLOGY.md) · [All guides](docs/INDEX.md) · [Verification record](docs/VALIDATION.md) · [Printable handover](output/pdf/GPT_NX-holiday-handover-2026-12-23.pdf)

## Start from a project folder

On Windows x64, open **[Ascend NX.cmd](Ascend%20NX.cmd)** for a blank design or **[Open Guide.cmd](Open%20Guide.cmd)** for an assembly. First launch needs the [pinned FreeCAD archive or a one-time download](runtime/README.md). Double-click **Plate-1**, open **Expressions**, select **HalfSpacing** and type **40 mm** to move both pins. Use **Ctrl+Z** to undo. [Read the integrated guide](docs/INTEGRATED.md) or open the [tested STEP sample](examples/Guide.step).

![Ascend NX with the Guide assembly in the shared work area](docs/usability/evidence/u4-guide.png)

**[Open UR10e.cmd](Open%20UR10e.cmd)** opens a prepared private project when available. A new checkout opens an analytic training arm. To prepare the six joints from your own official model, use **Open UR10e → Open STEP or ZIP…**. The [robot guide](docs/UR10E.md) lists the accepted input, target and test results. Vendor geometry and converted projects stay local. A CAD pose provides no collision check or robot control.

**[Open the STEP Guide](Open%20STEP%20Guide.cmd)** to work from imported solids. Select **Plate-1**, press **Ctrl+K** and type **Seat pins**. [Create the four pin constraints](docs/SEAT-COMPONENTS.md) and [type a new hole spacing on the model](docs/DRIVING.md). Both pins follow the revised plate. [See six edited returns through NX](docs/evidence/nx2406-seat.json).

Try **Ctrl+Shift + middle click** in the assembly view, then choose **Move Component**. Use **F8** to look straight at a selected flat face. [Customize mouse and radial tools](docs/NAVIGATION.md).

[Open the linear stage](Open%20Linear%20Stage.cmd) and change **Turns** in **Expressions**. A quarter turn of the handwheel moves the saddle by 1.5 mm. Find **Play Motion** with **Ctrl+K** for a [12-second example](docs/evidence/play-stage.mp4). [Adjust the pitch or limits](docs/LINEAR-STAGE.md) or [inspect the STEP assembly](examples/LinearStage.step).

Select a body, then use **Ctrl+K → Extract region** to create [an associative sheet](docs/EXTRACTION.md). Pick the top and bottom as stopping faces to keep just the sides. Choose **Extract tangent faces** to follow a fillet.

[Open Indexed Plates](Open%20Index%20Set.cmd) and double-click **Index set**. Change the copy count on the model. **Station** and **Twist** control the spacing and rotation. [Try the 12 motion methods](docs/MOVE-OBJECT.md) or open the [mixed STEP file](examples/IndexSet.step).

[Open the four-bar linkage](Open%20Four%20Bar.cmd) and choose **Expressions**. Select **InputAngle** and drag the slider. Release it to preview the closed linkage. Cancel or commit the motion, then try the shared arm length. [See the controls](docs/evidence/expressions.png).

Select a body and press **F2** to rename the feature. **Ctrl+G** groups selected features. In Block, set the height to `Wall = 24 mm` and width to `2 * Wall + 10 mm` directly on the model. [Edit named dimensions](docs/INTEGRATED.md#edit-dimensions-and-formulas) or [resize a group together](docs/INTEGRATED.md#edit-several-features-together). Use **Ctrl+K** to find a command. Pin favorites from the ribbon's right-click menu and assign shortcuts under **Tools → Customize Favorites**.

**File → Export STEP** supports solids, sheets and optional paths in mm or inches. Choose **Include model curves and sketch outlines** for paths. [See the measured NX results](docs/EXCHANGE.md#external-results) for shared components, twisted forms, multi-body parts and free curves. Keep an FCStd project for the editable feature history and assembly mates.

Use [F6 in Sketch](docs/SKETCH.md) to change the input method while drawing. [Related Constraints](docs/MATE-OPTIONS.md) traces the assembly relations on a selected component. [Move Face](docs/FACE-OPTIONS.md) accepts local XYZ drags and named lengths on imported solids.

Try [Cone by half angle](docs/PRIMITIVES.md), [Point Set and a row of holes](docs/POINT-SETS.md), [multi-plate hole series](docs/HOLE-OPTIONS.md), [Studio Spline and Bridge Curve](docs/CURVE-INPUTS.md) or [batch rename and group suppression](docs/GROUPS.md).

[See the individual checks for 306 commands](docs/ACTIONS.md), [the command verification index](docs/COVERAGE.md) and [the illustrated modeling and assembly guide](docs/INTEGRATED.md). This is a private development build. Particular surfaces, freeform operations and assembly relations have documented input restrictions.

Launch [run.cmd](run.cmd) and choose **Home → Datum CSYS**. Drag the orange center, a colored arrow or a rotation grip. Click a grip to enter exact increments. [See the seven controls](docs/DATUM-SETTINGS.md#automatic-placement) or [enter a named increment at the handle](docs/INTEGRATED.md#position-a-coordinate-system).

**[Datum options and illustrated workflow](docs/DATUM-SETTINGS.md)** · Select Top in the example and open Modeling. Use Offset plane for a spaced set, At angle for a new angled support or Rotate datum to change Top itself. The orange grip changes the active distance or angle. The [datum sweep](docs/DATUM-SETTINGS.md#verification) exercised 62 methods and 12 WCS modes.

Double-click [Open example.cmd](Open%20example.cmd) to explore the rotated CSYS, linked plane, mirrored point and axis. Use [run.cmd](run.cmd) for a blank part. Double-click Fixture A in the Part Navigator and change its first offset from 100 to 125. The dependent geometry updates in preview.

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
.\run.cmd benchmark-base .runtime\base-report.json
.\run.cmd verify
```

Save native Ascend NX projects in FCStd to preserve history and assembly constraints. STEP transfers base geometry and structure. [Six NX round trips](docs/evidence/nx2406-output.json) preserved the Guide assembly, shared pins, positions and handed stops in both unit systems. [Independent NX inputs](docs/evidence/nx2406-schemas.json) cover separate blocks and exported assemblies. Names, colors, face numbering and measured properties can change on return. Drafting is excluded.

### Use the offline copy

The existing `dist/GPT_NX-Windows-x64-offline.zip` is an earlier private build. Extract it into a new writable folder and keep that copy separate from the workspace. Use **Open Guide.cmd**, **Open Four Bar.cmd** or **Open Linear Stage.cmd** there. The **Open STEP Guide.cmd** and **Open Index Set.cmd** shortcuts belong to the newer workspace. The archive includes the pinned runtime for offline setup. See [runtime and package details](runtime/README.md).

## Project plan

- [Filter the 556 items by stage and evidence](outputs/01a2a268-b884-78b0-a337-09d3d9ed0a68/GPT_NX-feature-evidence-2026-12-23.xlsx) or [browse the planning register](docs/FEATURES.md).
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

For the original planning baseline see the [project brief](output/pdf/CAD-project-plan.pdf) and [planning workbook](outputs/01a2a268-b884-78b0-a337-09d3d9ed0a68/CAD-feature-register.xlsx). Read [AGENTS.md](AGENTS.md) and the [current status](STATUS.md) before resuming implementation.
