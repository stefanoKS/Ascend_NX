# Architecture and decision record

The [source map](../src/README.md) connects the shared catalog, UI, document, modeling and assembly packages. The developer launcher loads `src` and the project root. An installed application loads its versioned `src` directory. [Package locations](../src/core/locations.py) keep private files and runtime profiles independent of panel depth.

**Decision state** · The [FreeCAD 26.3 M0 trial](M0.md) passed G4. [The F4 trial](guides/INTEGRATED.md) selected the same runtime with OCCT, the application-owned Qt interface and solvers, and a structured STEP adapter. The application owns command and view state. The native document stores versioned project inputs and datum links. See the [technology map](TECHNOLOGY.md) and [pinned runtime](../runtime/README.md).

## Selected implementation

Ascend NX runs as a modular Windows desktop application in one process. The private runtime provides Python, Qt, native documents and the OCCT geometry kernel. The application owns the ribbon, command stack, view, feature definitions, sketch and assembly behavior and validation. Display meshes in the software and VTK views are derived data. All tabs operate in the same workspace.

1. The [window](../src/ui/window.py) and [workspace](../src/ui/workspace.py) keep selection, displayed root, work occurrence and command context. A caller can suspend its preview to edit an internal section.
2. The [document](../src/core/model.py) reads the committed inputs, stages a candidate design, and evaluates the [product graph](../src/core/design.py) and [feature history](../src/core/history.py). Previews do not write native objects. Repeated occurrences resolve to shared definitions with separate poses.
3. Accepted edits enter one host transaction including parameter and reference changes. Undo and redo restore committed state. Native open reads the supported metadata subset and rebuilds the design from it. It does not execute arbitrary FreeCAD proxies.
4. STEP uses the [exchange contract](EXCHANGE.md). Native constraints and editable history remain in the native file. Geometry is checked after STEP translation. See the [workflow guide](guides/INTEGRATED.md) and [measured external returns](evidence/nx2406-local.json).

The next portability gate is running the offline archive on an independent Windows machine. Redistribution also requires review of all bundled dependency terms. These decisions leave the architecture alternatives below available for future evaluation.

## Implementation choices

| Approach | Reuse | What we must own | Decision |
| --- | --- | --- | --- |
| Bundled FreeCAD runtime with product Qt interface | Native document transactions, recompute, OCCT and import services | Custom ribbon, actions, pick rules, edit stack, datum semantics, sketch and assembly solvers, quality checks, native metadata and packaging | Selected after F4. See deployment and distribution limits above. |
| Native C++20, Qt 6 Widgets and OCCT | Geometry, [AIS visualization](https://occt3d.com/dev/doc/overview/html/occt_user_guides__visualization.html), [OCAF document services](https://occt3d.com/dev/doc/overview/html/occt_user_guides__ocaf.html), XDE and STEP | Feature drivers, parametric rebuild, persistent references, sketch and 3D solver integration, migration and much more interaction code | Contingency if the host obstructs the required behavior. Re-estimate and run the same fixtures before accepting it. |
| Long-lived FreeCAD fork | Deep access to stock implementations | Upstream merge burden, installer, platform-specific patches and tests | Avoid by default. Consider a small upstreamable fix only after reproducing an API limitation. |
| New geometry kernel or remote modeling service | Little existing product behavior | Kernel robustness, file fidelity, offline deployment and the full solver stack | Outside this plan. The owner needs a local offline tool. |

Use the Python and Qt bindings provided by the selected runtime for commands and interaction. Keep geometry in compiled kernel operations. Use CMake and compiled C++ extensions only for measured bottlenecks or missing interfaces. Do not combine an arbitrary system Python or Qt build with the packaged host. If the native route wins, pin [Qt Widgets](https://doc.qt.io/qt-6/qtwidgets-index.html), OCCT and separately validated solvers together. Review licenses on the actual artifact.

## Boundaries and ownership

| Layer | One source of truth | Must never do |
| --- | --- | --- |
| UI and view | Active tool fields, camera, hover and selection model | Persist widget text as part identity, create a separate document per ribbon tab or mutate shapes during preview |
| Application commands | Action registry, transaction scope, Work Part, displayed root, nested command state | Let a second command commit an unfinished sketch or mix owning frames |
| Domain | Typed quantities, persistent datum and feature references, dependency graph and occurrence paths | Use a transient face index as the sole identity or confuse an occurrence with its definition |
| Platform adapters | Host operations for document transactions, kernel shapes, sketch and assembly solving | Keep a competing mutable copy of the native document |
| Persistence and exchange | Versioned native state and explicit mappings to STEP products, instances and metadata | Treat a rendered mesh as an authoritative solid or promise imported feature history |
| Verification | Independent dimensions, topology invariants, motion and exchange fixtures | Use the exporter as the sole judge of its output |

Use one local process and one writer for the active document. Queue model commits in revision order. Cache shared geometry by definition and revision. Use immutable snapshots for eligible analysis. Isolate translation in a helper process only if runtime incompatibility, stability or large transfers justify the boundary. The UI consumes progress and a validated result, never half-built objects.

## Decision history and acceptance order

G4 and F4 are historical decisions. The current work queue is in the [handover](../HANDOVER.md#next-checkpoint). The following sequence explains how the platform was chosen.

1. **F0 to G4.** Start a clean trial host, create one native document and implement the datum-only path. Prove preview, failure, transaction rollback, stable child references and a clean restart. No solver, solid or translator feature work before G4.
2. **F1 to F3.** Reuse the accepted datum plane and persistent references. Test the embedded sketch return, linked sheet trim, rigid mate freedoms and STEP structure. Keep only one authoritative document and profile per test process.
3. **F4.** Select the host using the decision rules below. Score every mandatory check independently. A failing constraint adapter gets an isolated replacement trial. A forced workspace switch or two conflicting transaction owners requires reconsidering the shell. A paid runtime dependency disqualifies that configuration.
4. **V1 onward.** Harden the chosen path. Do not fund two parallel production backends. Preserve reference examples, expected results, migration and loss reports as repeatable tests.

## Datum representation

Keep the absolute frame per definition immutable. Treat the WCS as input and display state. A Datum CSYS is a persistent feature with a stable origin and named directions and support planes. A point can store resolved absolute coordinates, a deliberate snapshot or an associative parent reference. Display the chosen behavior before commit.

Use a right-handed orthonormal basis. Normalize the positive X direction, take the cross product with a nonparallel XY direction to obtain positive Z, then construct Y from Z and X. Reject coincident, nearly collinear or nonfinite inputs before changing the document. Distinguish distances, points, vectors and plane normals. Give each principal plane a deterministic in-plane axis pair. Report the coordinate frame alongside every position field.

A placed sketch uses a support reference, a horizontal reference, an origin and orientation sign. It must never depend on the current camera or on a subsequent WCS rotation. Preserve the same references for section placement, mirror planes, pattern directions, sweep frames and assembly constraints. Rebuild in dependency order and show explicitly where a parent becomes invalid.

## ADR 01 · One independent desktop application

The custom workspace and launcher use a pinned, locally packaged FreeCAD runtime. They reuse its document infrastructure, solid and surface tools and Open CASCADE (OCCT) geometry. The project defines [sketch constraints](../src/sketching/solve.py), [assembly positioning](../src/assembly/solver.py) and [closed loops](../src/assembly/kinematics/loops.py). These use SciPy for numerical solves. Use the runtime's own Python and Qt bindings. Add compiled C++ adapters only when profiling or missing APIs justify them. A release must launch into the product's own workspace on a clean Windows x64 machine, without a separate manual FreeCAD install or settings changes.

The [F4 record](guides/INTEGRATED.md) reports the integrated workflow from W0 through W4 step 2 in one session. All commands share a scene, selection model, command controller and undo history. Future changes must preserve the embedded sketch return and the displayed assembly. The original selection criteria below remain useful for diagnosing regressions.

| Failure observed during trials | Local response | Escalation if unresolved |
| --- | --- | --- |
| A host tool forces a workbench, task panel or document change | Call its underlying modeling API from our command controller. Preserve the user context. | Compare a dedicated Qt shell with a native C++ OCCT backend against the same fixture. Include costs of replacing document, sketch and mate services. |
| Built-in joint semantics remove valid motion or lose mates | Map coherent sets of user constraints to tested solver joints. Verify residual motion numerically. | Evaluate another redistributable solver behind the same interface. Do not simulate solving by storing final matrices. |
| Host STEP export flattens instances or mishandles sheets | Inspect export settings and compare with a structured OCCT XDE adapter. | Build a separate version-pinned translator process if needed to avoid incompatible library versions. |
| A dependency introduces paid runtime access or incompatible packaging | Exclude the component and test a documented alternative. | Re-estimate the affected feature. No silent paid requirement or lost release criterion. |

F4 selected the current host and custom interface. The [technology summary](TECHNOLOGY.md) documents the selected versions, the [validation record](VALIDATION.md) gives the source fingerprints, and [distribution checks](REFERENCES.md#distribution-checks) remain open.

## ADR 02 · Model ownership

Use one authoritative document model with typed references. The [native document adapter](../src/core/model.py) stores the committed design in the Project object’s `DatumProject` string under `GPT_NX/Design/1`. Datum objects also retain `DatumInputs` and `DatumParents`. The reader handles the earlier `GPT_NX/M0/1` and `GPT_NX/M0/2` records. The UI reads evaluated projections of those inputs. Do not build a second independently mutable geometry or placement database.

| Object | Meaning and invariants |
| --- | --- |
| Project | Schema version, unit policy, root definition, project-local IDs and references. An embedded project is the first transport target. |
| Definition | A reusable part, assembly or mixed design. It may own parameters, sketches, curves, sheets, solids, features, child occurrences and assembly constraints together. |
| Occurrence | A reference to a definition with an ID, parent-relative rigid pose, display state and suppression. A path of occurrence IDs identifies one use in a nested tree. Reject cycles. |
| Feature | Stable ID, operation type, typed inputs, expressions, target bodies, dependency links, result references and status. Imported geometry starts as a base feature. |
| Shape reference | Owning definition, producing feature, persistent subshape identity and optional occurrence path. Track generation and modification history. Shape signatures may propose repairs. Never persist a face number as the sole identity. |
| Constraint | Owner assembly, selected references and frames, type, alignment sign, optional offset or angle, enabled state, residual and solve status. |
| Session | Displayed root, work occurrence path, camera, filter, active command, selection and document revision. View state cannot determine geometry ownership. |

A selection in the displayed assembly carries the occurrence path and local reference. A modeling command converts the pick into the work frame. An assembly move modifies the selected placement in its owning parent. A repeated subassembly may share child placements across occurrences. Explain the effect and offer Make Unique before changing a shared parent.

## ADR 03 · Operations and persistence

Register each operation once. Home, Command Finder, keyboard shortcuts and selection menus invoke the same controller. A selected object suggests valid operations without changing the Work Part. Extrude and Revolve each take a section and body type. Validate section topology, limits, direction and Boolean target together. Keep the resulting sheets and solids in the same feature history.

When a command requests an internal sketch, suspend its dialog state including the active field, values, target, references, occurrence path, view and revision. Finish Sketch restores the caller and fills that field. Cancel Sketch restores the prior field unchanged. Canceling the outer feature removes its provisional sketch. Committing both creates one undo record. An existing standalone sketch remains owned by the Work Part even if the consuming feature is canceled. Reject a stale or changed owner before committing.

The following are conceptual API contracts for F0. They specify behavior, not a programming language or an implemented interface.

| Boundary | Required input | Result |
| --- | --- | --- |
| Session | Display root, work path, revision, requested target | Valid context or a diagnostic identifying the unavailable path |
| Pick | Context, filter and visible hit candidates | Ordered occurrence-aware references with enough information to highlight and reselect |
| Evaluate | Context, typed command, references, quantities and expected revision | Disposable preview, affected IDs, warnings, changed bounds or a recoverable failure |
| Commit | Validated command and matching revision | One transaction, regenerated objects, new revision and undo record. Reject stale work. |
| Solve | Assembly graph, fixed items, proposed relation or drag goal | Poses, residual motion, conflicts and proposed corrections. No partial mutation on failure. |
| Exchange | Root or selected objects, options, units and file | Model or staged output with a structured change and loss report |

Use millimetres and radians internally at the adapter boundary, explicit units on persistence and user-configurable display units. Convert once on import and once on export. Use right-handed frames, column vectors and parent-to-world composition. For a point in a child, `p_world = T_world_parent × T_parent_child × p_child`. Rigid rotation determinants must be +1. Transform normals and orientations correctly when generating reflected geometry.

The lead owns command transaction boundaries. Validate input, evaluate affected features in dependency order, solve impacted components, check shapes and then commit. Discard a failed preview or stale result. Preserve the last valid state and identify the earliest failed dependency. Prevent feedback between a positioning constraint and geometry defined by that same placement. Offer an explicit fixed copy when association would form a cycle.

Keep document mutations and view updates on the host's supported thread. Use immutable inputs or separate processes for heavy work until thread behavior is proven. Cancel superseded previews and never publish stale results. Cache tessellation by definition and revision. Render repeated occurrences with transforms.

## ADR 04 · Assembly semantics

- A free rigid body starts with six degrees of freedom. Coaxial alignment leaves axial translation and spin. Seating on the perpendicular shoulder leaves spin. Rotation lock removes the final freedom. Measure residuals and remaining movement rather than subtracting the nominal number of equations.
- Preserve operator-level relationships even if a backend represents an aligned and seated pair with one revolute joint. Suppressing contact must restore sliding. A constrained drag is a temporary goal inside the permitted motion. Never overwrite a mate to satisfy a drag.
- **Mirror position with reuse** keeps one part definition. For a verified symmetry, combine the assembly-plane reflection with a local symmetry reflection to restore a proper rotation. Verify the resulting geometry. If the reuse is a positional approximation, label it as such.
- **Opposite hand** reflects actual model geometry into a derived definition. Repair orientation, validate volume and map feature references. Preserve an explicit dependency for an associative result. An independent copy breaks that dependency. A negative scale in the viewport is insufficient.
- Map mates by role and target geometry. Show unresolved or redundant pairs before acceptance. Choose a single placement driver per constrained direction. In the pin example the mirrored hole and contact mates drive the reused pin after placement. Do not add a second rigid mirror constraint over them.

## ADR 05 · Preserve work across sessions

The native FCStd container holds versioned project properties, stable identifiers and inputs for reconstructing modeling objects. Loaded geometry from a STEP file is stored as imported boundary data. Undo history and the current view remain local to the session. Verify custom extensions after process restart on another installation. Document migrations and reject future schemas without altering their files. Use the [file contract](EXCHANGE.md) for atomic writes, transfer and recovery.
