# Ascend NX technology and libraries

**Windows x64 · 27 December 2026 · U21 application and NX 2406 reference comparisons**

The [U21 installation check](usability/evidence/U21-install.json) imported 629 application modules. The setup manifest contains 637 files including launch support and the public examples. [New Model tests](usability/check_new_model.py) use the same Qt and CAD libraries as the desktop app. The illustrated guides use local HTML, CSS, images and JavaScript. They require no hosted service.

Use [status](../STATUS.md) to identify the build. The [command comparison](usability/U21-COMMANDS.html), [selection browser](usability/SELECTION-REVIEW.html) and [U21 review](usability/U21.html) separate operator actions and geometry checks from the underlying libraries.

Ascend NX is a local Python desktop application. It runs inside a private FreeCAD distribution that supplies the Python interpreter, native documents, a geometric modeling kernel and graphical libraries. The project implements the command flow, modeling operations, feature history, constraints, assembly behavior and interface. Normal modeling and STEP exchange work offline without Siemens NX, a paid CAD seat or a license server.

For version provenance, use the [runtime and notices](../runtime/README.md) and [setup script](../runtime/setup.ps1). The [validation record](VALIDATION.md) explains when each snapshot was tested. The [U4 run](usability/evidence/U4.json) predates the installer, repository move and later interaction changes.

## Where the code lives after C0

The [C0 review](usability/C0.html) and [source map](../src/README.md) describe the move under `src`. The [developer entry point](../runtime/entry.py) adds the source directory and project root to the private interpreter’s search path. Imports still use package names such as `core.model`. The [installed launcher](../bat/Launch.pyw) loads its versioned source directory. [Verification](../verification/README.md), [tests](../tests/README.md), [example launchers](../examples/) and [setup](../bat/README.md) have separate homes. The tracked runtime scripts and the locally extracted `.runtime` data have different roles.

## Windows installation

The [single-file installer](../bat/Install.bat) uses Windows PowerShell 5.1 and the system curl client. It fetches a fixed Git revision over HTTPS. The [pin utility](../verification/installer_pin.py) calculates a SHA-256 digest over the sorted relative paths and SHA-256 hashes of every file. This tolerates a change in ZIP compression. The installer compares the manifest before extracting application files. Runtime setup verifies the complete 7z archive separately. Only first-party files and the installer are published in Git.

The [WPF welcome window](../bat/setup/Setup.xaml) and [PowerShell worker](../bat/setup/Install-Core.ps1) install for the current Windows user. The [staging code](../bat/setup/stage.py) copies allowed packages, examples and notices, checks the result and gives each distinct build its own folder. Windows Script Host saves the shortcuts after a successful Guide check. The [launcher](../bat/Launch.pyw) starts the embedded interpreter with a private profile. The [Qt symbol](../src/ui/branding.py) also supplies [ten Windows icon sizes](../verification/desktop_icon.py) and the [setup artwork](../bat/AscendNX.png). No additional Python package is required.

The [U20 installation record](usability/evidence/U20-install.json) lists library versions reported by the isolated interpreter. All 624 application modules from the 29 source packages imported from the staged directory. The eight other files are the launcher, two icon files, First steps, three STEP examples and runtime notes. The [installed Guide](usability/evidence/U20-installed-walkthrough.json) exercised 355 application modules. Actual command checks are reported separately. The [U8 installation](usability/evidence/U8-install.json) used 591 modules.

## U21 implementation

No new application dependency is required. The [installer receipt](usability/evidence/U21-install.json) identifies the interpreter, installed files and pinned runtime used for this checkpoint. See the [architecture](ARCHITECTURE.md#inferred-input-and-persistent-geometry) for the paths behind each change.

| Function | Implementation |
| --- | --- |
| Sketch placement, selection, feedback and dimensions | PySide6 widgets, Qt event routing, vector artwork and model-space projection. QtTest verifies press and release at the visible recipient. |
| Datum plane, curve points, sections and sheets | FreeCAD Part and OCCT work on precise curves, surfaces, trimmed edges and B-reps. The scene projects those results for interaction. |
| Sketch constraints and spline fits | NumPy and SciPy provide numerical routines. The resulting spline is an OCCT curve. [Measured lengths, parameters and positions](usability/U21-SPLINES.html) are checked independently of its display tessellation. |
| External reference | The development PC used an authorized Siemens NX 2406.1700 session with synthetic parts. It supplied [builder observations](usability/evidence/U21-nx2406.json), [14 open-section measurements](usability/U21-PATHS.html#nx-compare) and a [STEP return](usability/evidence/U21-exchange.json). The program and local replay have no NX runtime requirement. |

## U13–U20 implementation

The existing pinned toolchain covers this cycle. The [installation record](usability/evidence/U20-install.json) reports FreeCAD 26.3.0, OCCT 8.0.2, Python 3.13.18, PySide6 and Qt 6.11.3, NumPy 2.5.3 and SciPy 1.18.1. The integrated build adds no runtime dependency. For the U17 return, Siemens NX 2406.1700 served as an independent STEP reader and writer on the development PC. It is never part of the program or installer.

- Python code in `src/modeling` and `src/ui/commands` resolves profile cells, saved source edges, multi-feature paths, wall faces and rim collections. [Architecture](ARCHITECTURE.md#selection-state-and-replay) identifies their native representation.
- Qt handles the command windows, pointer events, translation, original icon artwork and graphics overlays. The desktop uses a common model and camera across tools. [Input checks](usability/SELECTION-REVIEW.html) exercise dialogs separately from exact CAD operations.
- The [source](usability/evidence/U20-walkthrough.json) and [installed](usability/evidence/U20-installed-walkthrough.json) Guide checks use the same synthetic workflow. Offline HTML reads embedded data. Its feedback controls save locally.
- The [rail](usability/check_rail.py) reopens in a second CAD process. The [network](usability/check_network.py) compares the first patch center as well as volume. The [selection check](usability/check_pick_feedback.py) verifies actual Qt hit recipients. These checks use the existing runtime and synthetic parts.

## Technology behind U9–U12

The history controls, active selection rows, staged popup dialogs and command icons use the existing PySide6 and Qt toolkit. Original vector paths draw menu and filter diagrams. The CAD document retains model references, positions and sketch display choices. The section and edge calculations use existing exact geometry from FreeCAD and OCCT. A display overlay never changes exported product structure. No proprietary Siemens runtime, icon bundle, service or additional library was introduced.

The [selection review builder](usability/build_selection_review.py) combines the command, base, startup and conditional observations. Its optional artwork capture uses the pinned host. Normal builds use Python and stored local data. Browser filtering, reference links and screenshot controls run from the local HTML files. A network connection is needed to read linked Siemens articles. See [data boundaries](NX-SOURCES.md).

## Technology behind U5–U8

| Operator action | Implementation and retained state |
| --- | --- |
| Resize a navigator, change its columns, switch language or theme | Qt handles the [sidebar and columns](../src/ui/shell/navigator_options.py) and [English, Japanese, light and dark preferences](../src/ui/shell/appearance.py). Those preferences stay in the local profile. [Part history](../src/ui/shell/part_navigator.py) and [constraint review](../src/ui/shell/constraint_navigator.py) access the same document. Suppression and rollback change evaluated feature state. |
| Select a curve or face in a command | [Pick rows](../src/ui/parameters/reference_steps.py) open [Selection Options](../src/ui/selection/pick_controls.py). [Collectors](../src/ui/selection/collectors.py) and [rule evaluation](../src/core/selection_rules.py) restrict choices to the active input. Ordered picks can be retained explicitly. See [which rules remain associative](usability/CURVE-INTERACTION.md). |
| Locate a datum on a path | The [station evaluator](../src/core/curve_station.py) measures an exact trimmed edge. The [graphics control](../src/ui/parameters/curve_location.py) converts a dragged station back to the chosen unit or parameter and protects named expressions. [Method artwork](../src/ui/parameters/method_art.py) identifies the available constructions. |
| Re-enter a sketch and change a dimension | The [sketch session](../src/ui/sketch.py) manages the working plane, grid and caller. [Dimension callouts](../src/ui/sketch_tools/callouts.py) hold typing until Enter. [Planar continuity](../src/sketching/continuity.py) and [modeling Studio Spline](../src/modeling/curve/studio_spline.py) use separate geometry code for endpoint conditions. Both start from the operator’s inputs. |
| Constrain a shaft and inspect its motion | [Cylindrical Joint](usability/CYLINDRICAL-JOINT.md) combines two vector and point pairs with independent distance and angle drives or stops. [The joint equations](../src/assembly/constraints/cylindrical.py) use the existing solver and native mate records. The earlier hinge-based robot trial remains separate. |
| See an edit through surrounding bodies | [See-Thru](../src/ui/viewport/see_thru.py) shares session actions across menus. The [scene](../src/ui/scene.py) gives disposable appearance records to the two renderers. Picking, appearance filters, native objects and [Render Studio snapshots](../src/ui/commands/review/render_studio.py) retain their original data. |

## Command, translation and review services

- The Qt [command window](../src/ui/command_window.py) hosts the existing editor. The [selection controls](../src/ui/selection/intent_bar.py), [active selection](../src/ui/selection/active_selection.py) and [filters](../src/ui/selection/filtering.py) route picks in the displayed assembly and Work Part. [Ribbon settings](../src/ui/shell/ribbon_options.py) and the [view toolbar](../src/ui/shell/view_toolbar.py) share the command registry.
- Large [STEP transfers](../src/ui/transfer_worker.py) run in a separate process using the same interpreter and CAD libraries. [Progress and cancellation](../src/ui/transfer_progress.py) stay with the parent window. The [native storage check](../src/exchange/native_storage.py) verifies a narrowly bounded correction when serializing a newly imported body.
- The [robot adapter](../src/assembly/ur10e_step.py) reads the shared e-Series model. The [solver](../src/assembly/kinematics/tool_ik.py) computes bounded joint angles using the existing numerical stack. An [independent forward calculation](../verification/ur10e.py) checks the result. No robot controller or online service is required.
- The [review generator](usability/publish.py), [B0 catalog builder](usability/build_commands.py), [U8 comparison builder](usability/build_command_review.py) and [test index builder](usability/build_checks.py) produce local review pages. The [action inventory](usability/evidence/U20-actions.json) records routes and Command Finder labels. The [source map for comparisons](usability/evidence/U8-links.json) associates identifiers with reference articles. Rebuilding [the earlier topic guide](usability/build_options.py) used a separate CPython 3.10.6 installation with markdown-it-py 2.2.0 and mdurl 0.1.2. These MIT-licensed tools are for documentation only. The saved reviews open locally without Python or a server.

## What is in the stack

| Component | Pinned or reported version | How Ascend NX uses it |
| --- | --- | --- |
| Windows x64, Command Prompt and Windows PowerShell | Tested on Windows 11 AMD64 | [run.cmd](../run.cmd) selects the runtime, Qt plugins, isolated profile, UI and test entry points. [Setup](../runtime/setup.ps1) uses Windows tar and can use curl for a missing archive if online setup is allowed. |
| FreeCAD portable | 26.3.0, build 20261203, revision `bdfd04f951df2520c80ef7229a83e37b1d89d4a2` | Host document, transactions, undo and redo, native FCStd container, compiled geometry and exchange modules. |
| CPython | 3.13.18 in the portable build | Runs the application and tests. The source launcher uses `-IB`. The installed Windows shortcut uses `-I -B -X utf8` with `pythonw.exe`. Both use the private interpreter. |
| Open CASCADE Technology (OCCT) | 8.0.2, exposed through FreeCAD | Exact curves, surfaces and boundary representations, intersections, trimming, Booleans, topology, properties and shape checks. The STEP adapter uses product structure through XDE. |
| Qt, PySide6 and Shiboken6 | 6.11.3 | Desktop widgets, ribbon, native event loop, selection, dialogs, dimensions and QtTest. Shiboken supports the Python bindings. |
| NumPy | 2.5.3 | Arrays, vector and matrix operations, numerical checks, geometry analysis and display data. |
| SciPy | 1.18.1 | Least-squares solving, interpolation, optimization and spatial searches. Project code defines constraints, reference semantics and failure handling. |
| VTK | 9.7.0 | [Offscreen graphics](../src/ui/rendering/gpu.py), OpenGL drawing and conversion to a Qt image. A [software rendering path](../src/ui/rendering/software.py) also exists. |
| defusedxml | 0.7.1 | XML decoding within the [3MF reader](../src/neutral_io/three_mf.py). It is one component of a limited mesh exchange path. |
| osifont | Pinned by [font SHA-256](../runtime/README.md) | [Text as model curves](../src/curve_tools/kernel.py) uses the bundled font and `Part.makeWireString` to generate outlines. |

**Runtime provenance.** The portable archive is `FreeCAD_26.3-Windows-x86_64.7z`, 361,281,290 bytes. Its measured SHA-256 matches the setup pin, `097f7bb05e43770583599ed9f079ae3a70649be23a776fa7c426cb33c3413a5a`. The packaged list mentions Python 3.11.14 but the executable reported 3.13.18 in recorded runs. Use the recorded interpreter identity when reproducing this build. A different runtime needs its own compatibility and distribution review.

## How one edit travels through the application

1. **Select a target.** The [main entry](../src/ui/main.py), [window](../src/ui/window.py) and [workspace](../src/ui/workspace.py) keep the displayed root, Work Part, occurrence path, selection and active command. Modeling, Curve, Surface, Sketch and Assembly share that state.
2. **Enter dimensions.** [Dimension input](../src/ui/parameters/dimension_inputs.py), [expressions](../src/ui/parameters/expressions.py) and [unit handling](../src/core/units.py) interpret values and named formulas. [Frames](../src/core/frames.py) and [datum references](../src/core/geometry_datums.py) give positions meaning independently of the camera.
3. **Preview.** The [document adapter](../src/core/model.py) stages a candidate. [Design evaluation](../src/core/design.py) and [feature history](../src/core/history.py) rebuild dependencies. The user can inspect the edit and affected occurrences before committing. Cancel discards the proposal.
4. **Solve and build.** [Sketch constraints](../src/sketching/solve.py), [assembly positioning](../src/assembly/solver.py) and [closed loops](../src/assembly/kinematics/loops.py) use the project’s rules and numerical routines. OCCT builds the exact geometry. A definition can be reused at different occurrence poses.
5. **Display and commit.** The [viewport](../src/ui/view.py) draws derived display data. Accepted changes enter a native transaction. Undo restores committed inputs. The temporary display triangles do not replace exact native solid or sheet geometry.
6. **Save or exchange.** FCStd retains authoring data. The [STEP adapter](../src/exchange/step.py) maps geometry, units, product definitions and occurrences for interchange. [Scope](../src/exchange/scope.py), [audit](../src/exchange/audit.py) and [trim handling](../src/exchange/_trims.py) cover selection and verification.

For a concrete example, [Seat Components](guides/SEAT-COMPONENTS.md) starts from imported geometry. Project code identifies eligible pins and bores, previews candidate matches and creates four constraints in the native assembly. [Editing the bore spacing](guides/DRIVING.md) then updates the attached pins. STEP exports the new shape and placement. The receiving application gets no Ascend NX constraint history.

## Where to look in the source

| Responsibility | Main paths | Design boundary |
| --- | --- | --- |
| Identity and history | [core](../src/core/), [revisions](../src/revisions/), [modules](../src/modules/) | Expressions, datum parents, shared definitions, feature order, undo, reusable inputs and saved states. |
| Interaction | [ui](../src/ui/), [rendering](../src/ui/rendering/) | One command stack, navigator, search, handles, dimension callouts, preview and display. |
| Exact modeling | [sketching](../src/sketching/), [modeling](../src/modeling/), [curve_tools](../src/curve_tools/), [detailing](../src/detailing/), [direct](../src/direct/) | Sections, solids and sheets, curves, feature details and direct face changes. |
| Assembly | [assembly](../src/assembly/), [placement](../src/assembly/solver.py), [links](../src/assembly/links.py), [seat matching](../src/assembly/constraints/seating.py) | Product structure, motions, constraints, transformations and references between parts. The [extraction prototype](../HANDOVER.md#cross-part-extraction) lives separately. |
| IO and review | [exchange](../src/exchange/), [neutral_io](../src/neutral_io/), [faceted](../src/faceted/), [lightweight](../src/lightweight/), [analysis_tools](../src/analysis_tools/), [annotations3d](../src/annotations3d/), [immersive](../src/immersive/) | STEP and other transfer paths, mesh handling, measurements, model annotations and display review. |
| Specialist operations | [sheetmetal](../src/sheetmetal/), [forming](../src/forming/), [structures](../src/structures/), [routing](../src/routing/), [machining](../src/machining/), [tooling](../src/tooling/), [cam_review](../src/cam_review/), [additive](../src/additive/), [composites](../src/composites/), [pcb](../src/pcb/), [studies2d](../src/studies2d/) | Scope varies by feature. Inspect [limits by ID](COVERAGE.md) before relying on an operation. |
| Automation and checks | [automation API](../src/automation_api/README.md), [tests](../tests/), [verification](../verification/) | Trusted local callbacks, recorded commands, reproducible fixtures, measured reports and a portable package trial. |

The earlier static inventory counted **439 application Python files** and 346 additional Python files in tests and verification. Those 785 files describe the earlier snapshot. Use the [C0 layout record](usability/evidence/C0.json) for the relocation and the [file comparison](HANDOVER-FILES.md) for the separate prototype. File counts do not establish command coverage.

## Host modules and file boundaries

The earlier production import scan identified ten directly imported external module roots. The host supplies `FreeCAD` for document and placement services, `Part` for OCCT, `Import` for structured STEP transfer, `MeshPart` for [mesh conversion](../src/neutral_io/facets.py) and `TechDraw.projectEx` for the [model shadow curve](../src/curve_tools/kernel.py). Drawing sheets, title blocks and drawing export remain deferred. The other five were `PySide6`, `numpy`, `scipy`, `vtkmodules` and `defusedxml`. This scan describes direct imports at that checkpoint. A shipment still needs a complete dependency and notice inventory.

| File or service | Keep it for | Boundary |
| --- | --- | --- |
| Native FCStd | Editable project, datum references, features, groups, expressions, mates and instance paths | The [reader](../src/core/model.py) recognizes `GPT_NX/Design/1`, `GPT_NX/M0/2` and `GPT_NX/M0/1`. Undo and view state are session-local. A generic third-party FCStd document may lack the required project metadata. |
| STEP AP214, AP203 or AP242 | Precise supported geometry, hierarchy and solved transforms in mm or inches | See the [measured subset](VALIDATION.md#independent-step-checks). Metadata, surface parameterization and grouping can change. |
| GLB, 3MF and STL | Display or faceted geometry within the supported subset | [GLB](guides/LIGHTWEIGHT.md) is for visual review. Mesh inputs retain their faceted identity unless explicitly converted. |
| IGES and DXF | Limited part or model curve transfer | See [other exchange paths](EXCHANGE.md#other-exchange-paths). DXF model curves are separate from future drawing exports. |
| Siemens NX 2406.1700 | Optional, normally licensed comparison of workflow and externally translated STEP files | The application runs without an NX installation, vendor assets, a translator license or a license server. STEP is the supported exchange route. No NX part or Parasolid translator is bundled. |

## Tools and release limits

- The [Windows launcher](../run.cmd) uses `.runtime/profile` for normal local state and separate `.runtime/checks` directories for testing. The private runtime archive enables setup without downloading. Keep user profiles and private models outside release material.
- Python unittest and QtTest provide automated checks. [Snapshot verification](../verification/snapshot.py) tests a copied source set and publishes reports after successful completion. Ruff 0.14.10 was used during development for linting and formatting.
- Historical C++ and alternative-host options in [Architecture](ARCHITECTURE.md) explain contingency plans. The selected path uses the private Python runtime and compiled libraries supplied with it.
- The [notices register](../runtime/README.md) and [distribution checklist](REFERENCES.md#distribution-checks) identify remaining work. A complete inventory of shipped files and third-party notices, distribution review, clean-machine checks and release sign-off remain open. Documentation-generation tools are separate from application dependencies.

[Handover](../HANDOVER.md) · [Verification record](VALIDATION.md) · [Documentation index](INDEX.md)
