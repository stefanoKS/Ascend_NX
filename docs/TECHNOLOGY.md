# Ascend NX technology and libraries

**Windows x64 · 26 December 2026**

Ascend NX is a local Python desktop application. It runs inside a private FreeCAD distribution that supplies the Python interpreter, native documents, a geometric modeling kernel and graphical libraries. The project implements the command flow, modeling operations, feature history, constraints, assembly behavior and interface. Normal modeling and STEP exchange work offline without Siemens NX, a paid CAD seat or a license server.

For version provenance, use the [integrated test record](usability/evidence/U4.json), [runtime and notices](../runtime/README.md) and [setup script](../runtime/setup.ps1). The [validation record](VALIDATION.md) explains when each snapshot was tested.

## Windows installation

The [single-file installer](../bat/Install.bat) uses Windows PowerShell 5.1 and the system curl client. It fetches a fixed Git revision over HTTPS. The [pin utility](../verification/installer_pin.py) calculates a SHA-256 digest over the sorted relative paths and SHA-256 hashes of every file. This tolerates a change in ZIP compression. The installer compares the manifest before extracting application files. Runtime setup verifies the complete 7z archive separately. Only first-party files and the installer are published in Git.

The [WPF welcome window](../bat/setup/Setup.xaml) and [PowerShell worker](../bat/setup/Install-Core.ps1) install for the current Windows user. The [staging code](../bat/setup/stage.py) copies allowed packages, examples and notices, checks the result and gives each distinct build its own folder. Windows Script Host saves the shortcuts after a successful Guide check. The [launcher](../bat/Launch.pyw) starts the embedded interpreter with a private profile. The [Qt symbol](../src/ui/branding.py) also supplies [ten Windows icon sizes](../verification/desktop_icon.py) and the [setup artwork](../bat/AscendNX.png). No additional Python package is required.

## Usability and assembly changes

- The Qt [command window](../src/ui/command_window.py) hosts the existing editor. The [selection controls](../src/ui/selection/intent_bar.py), [active selection](../src/ui/selection/active_selection.py) and [filters](../src/ui/selection/filtering.py) route picks in the displayed assembly and Work Part. [Ribbon settings](../src/ui/shell/ribbon_options.py) and the [view toolbar](../src/ui/shell/view_toolbar.py) share the command registry.
- Large [STEP transfers](../src/ui/transfer_worker.py) run in a separate process using the same interpreter and CAD libraries. [Progress and cancellation](../src/ui/transfer_progress.py) stay with the parent window. The [native storage check](../src/exchange/native_storage.py) verifies a narrowly bounded correction when serializing a newly imported body.
- The [robot adapter](../src/assembly/ur10e_step.py) reads the shared e-Series model. The [solver](../src/assembly/kinematics/tool_ik.py) computes bounded joint angles using the existing numerical stack. An [independent forward calculation](../verification/ur10e.py) checks the result. No robot controller or online service is required.
- The [review generator](usability/publish.py) and [command browser builder](usability/build_commands.py) use the Python standard library. Rebuilding [the topic guide](usability/build_options.py) used a separate CPython 3.10.6 installation with markdown-it-py 2.2.0 and mdurl 0.1.2. These MIT-licensed tools are for documentation only. The saved reviews open locally without Python or a server.

## What is in the stack

| Component | Pinned or reported version | How Ascend NX uses it |
| --- | --- | --- |
| Windows x64, Command Prompt and Windows PowerShell | Tested on Windows 11 AMD64 | [run.cmd](../run.cmd) selects the runtime, Qt plugins, isolated profile, UI and test entry points. [Setup](../runtime/setup.ps1) uses Windows tar and can use curl for a missing archive if online setup is allowed. |
| FreeCAD portable | 26.3.0, build 20261203, revision `bdfd04f951df2520c80ef7229a83e37b1d89d4a2` | Host document, transactions, undo and redo, native FCStd container, compiled geometry and exchange modules. |
| CPython | 3.13.18 in the portable build | Runs the application and tests. The launcher uses the private interpreter with `-Es`. The computer’s system Python is outside this runtime. |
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

A static inventory counted **439 Python files across 29 application packages** and 346 additional Python files in tests and verification. The total is 785 files in the main tree. The [file comparison](HANDOVER-FILES.md) treats the separate prototype independently.

## Host modules and file boundaries

The production import scan identified ten directly imported external module roots. Five come from the FreeCAD host. `FreeCAD` supplies document and placement services, `Part` exposes OCCT, `Import` supplies structured STEP transfer, `MeshPart` tessellates shapes in [mesh conversion](../src/neutral_io/facets.py) and `TechDraw.projectEx` supplies hidden-line projection for a [model shadow curve](../src/curve_tools/kernel.py). Drawing sheets, title blocks and drawing export remain deferred. The other five are `PySide6`, `numpy`, `scipy`, `vtkmodules` and `defusedxml`. Direct imports are only one layer of the dependency inventory.

| File or service | Keep it for | Boundary |
| --- | --- | --- |
| Native FCStd | Editable project, datum references, features, groups, expressions, mates and instance paths | The [reader](../src/core/model.py) recognizes `GPT_NX/Design/1`, `GPT_NX/M0/2` and `GPT_NX/M0/1`. Undo and view state are session-local. A generic third-party FCStd document may lack the required project metadata. |
| STEP AP214, AP203 or AP242 | Precise supported geometry, hierarchy and solved transforms in mm or inches | See the [measured subset](VALIDATION.md#independent-step-checks). Metadata, surface parameterization and grouping can change. |
| GLB, 3MF and STL | Display or faceted geometry within the supported subset | [GLB](guides/LIGHTWEIGHT.md) is for visual review. Mesh inputs retain their faceted identity unless explicitly converted. |
| IGES and DXF | Limited part or model curve transfer | See [other exchange paths](EXCHANGE.md#other-exchange-paths). DXF model curves are separate from future drawing exports. |
| Siemens NX 2406.1700 | Optional, normally licensed comparison of workflow and externally translated STEP files | No NX installation, vendor asset, translator license or license server is needed by the application. Native NX part and Parasolid translators remain under review. |

## Tools and release limits

- The [Windows launcher](../run.cmd) uses `.runtime/profile` for normal local state and separate `.runtime/checks` directories for testing. The private runtime archive enables setup without downloading. Keep user profiles and private models outside release material.
- Python unittest and QtTest provide automated checks. [Snapshot verification](../verification/snapshot.py) tests a copied source set and publishes reports after successful completion. Ruff 0.14.10 was used during development for linting and formatting.
- Historical C++ and alternative-host options in [Architecture](ARCHITECTURE.md) explain contingency plans. The selected path uses the private Python runtime and compiled libraries supplied with it.
- The [notices register](../runtime/README.md) and [distribution checklist](REFERENCES.md#distribution-checks) identify remaining work. A complete inventory of shipped files and third-party notices, distribution review, clean-machine checks and release sign-off remain open. Documentation-generation tools are separate from application dependencies.

[Handover](../HANDOVER.md) · [Verification record](VALIDATION.md) · [Documentation index](INDEX.md)
