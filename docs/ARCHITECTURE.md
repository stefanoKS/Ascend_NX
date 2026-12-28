# Architecture and decision record

**27 December 2026 · U21.** See [status](../STATUS.md), [command review](usability/U21-COMMANDS.html), [selection by input](usability/SELECTION-REVIEW.html) and [the handover](../HANDOVER.md). Operator acceptance and distribution review remain open.

## Inferred input and persistent geometry

- [Datum inference](../src/ui/parameters/plane_inference.py) collects explicit references. Choosing a method in the UI and evaluating a stored datum are separate responsibilities. Prefer a coincident model CSYS plane over its ABS overlay, while keeping the deliberate named choice available. Distinct coincident owners require disambiguation.
- [Sketch placement](../src/ui/sketch_tools/setup.py) precedes the drawing session. The placement host closes after OK. The drawing overlay and Sketch actions stay in the same Window. Suspend the calling feature, including partially collected sections. Its pending dimensions can be used without validating the unfinished section. Finish stages the result with its caller. Cancel returns control without committing the sketch.
- [Sketch inference](../src/sketching/inference.py) computes tentative contacts. The accepted relation and contact side belong to the sketch model. Automatic creation, an accepted suggestion and a free point have different edit and removal behavior. Test both sides after a radius edit.
- [Spline hits](../src/ui/commands/curves/spline_snap.py) use the projected pointer to find candidates. The [resolver](../src/modeling/curve/snap_points.py) evaluates exact 3D geometry. Save the curve owner, edge identity, point kind and any station needed for replay. Release freezes a coordinate. A changed or ambiguous parent must not transfer an attachment to a similar neighbor.
- A closed circular or elliptical point-on-curve link can include `conic_center_mm` alongside `station_mm`. Both store coordinates in the owner frame. Translate the previous radial vector to the new center before checking a seam change. A new current start equal to a former arc end does not prove reversal. Compare oriented conic normals. A changed length uses the stored fraction. Earlier links without the center replay when unambiguous. For equal-length conics with antipodal points and opposed tangents, an older link can require reselection. The [compatibility tests](../tests/curve_inputs/test_spline_snaps.py) include oblique motion, true reversal and malformed centers.
- The [point toolbar](../src/ui/commands/curves/spline_snap_bar.py) lets a reference row temporarily change the filter. When the operator returns to point input, restore the previous filter only if the temporary value is still active. Explicit user filter changes survive. This state is local to the open command.
- Drawing temporarily hides existing [sketch dimension editors](../src/ui/sketch_tools/callouts.py). Shift locks a sketch stroke and still removes a member in a collector. Snap, Infer, Shift and Alt update the stationary drawing cursor without moving the geometry. The [display scene](../src/ui/scene.py) caches projected wire segments to place datum captions away from visible strokes. The caption check does not alter hit testing or saved geometry.
- [Studio Spline](../src/modeling/curve/studio_spline.py) keeps the previous evaluation for records without the new fit flag. New unrestricted open through-point fits can elevate degree or use balanced interior knots. Guard the interpolation against loss of support, poor conditioning and unstable poles. The [numerical review](usability/U21-SPLINES.html) covers degree 5 chord-length interpolation and two By Poles cases.
- [Section collection](../src/ui/commands/extents/section_bar.py) distinguishes a suggested owner, a section and selected edges. A new Extrude can infer a connected open path inside a mixed sketch. It saves resolved membership and a concrete output. A fork or an invalid explicit solid cannot be resolved by silently changing the selected side or joining the ends.
- [Extrude offset controls](../src/ui/commands/extents/extent_tasks.py) distinguish the total width from an offset per side. Selecting a wall on a plain sheet temporarily requires Solid. Removing the offset restores the sheet during the edit. Reopening a legacy uncapped offset sheet leaves its saved body type intact. No project migration is needed.
- The [open-wall direction](../src/modeling/extents/limits_wall.py) uses the path tangent and the extrusion vector. New Single-Sided or Two-Sided Extrude records save `offset_follows_vector` when using this convention. The projected side follows the tangent crossed with the extrusion arrow. The offset stays in the section plane. Reversing the offset, the path or the arrow changes the side. Existing signed walls without this flag keep their saved side. Loops and Revolve retain their existing rules. Keep the [handle, preview and committed shape](../tests/extents/test_wall_side_ui.py) in agreement.
- Sketch and Studio Spline keep the fractional local position from the pointer event. Rounding a position for an integer screen API must not change the model point. In the [stationary comparison](usability/evidence/U21-fractional.json), the move, press and release pass through the same viewport at the same physical pixel. A new event at a different physical pixel is a separate case.
- [Visibility](../src/ui/viewport/visibility.py) evaluates model display, layers and transient overrides. A datum forced on in the presence of bodies belongs to the current view. A consumed sketch explicitly restored by the operator uses its native visibility state. A construction aid made temporarily pickable by the active command must not make the navigator report a permanent change.

## Selection state and replay

The [U13–U20 examples](usability/SELECTION-GUIDE.md) separate four states. A suggestion does not bind an owner. A pending row owns the next pick. A valid preview can be inspected without modifying the document. Only a successful commit writes the feature and its references. Use the original work frame and selectable source geometry while displaying the result. Clear stale dimensions whenever a pending section would otherwise intercept the pointer. The active setting remains unchanged.

For [U18–U20](usability/index.html), distinguish the picked owner, a resolved edge or rail, the transient group and the ordered references that survive acceptance. Removing one edge may replace a collection with explicit members. The saved keys must still resolve uniquely after a parent edit. A new section index alone cannot identify a seam after a reorder. Review the [independent curve reopen](usability/check_rail.py) and [rail and seam comparison](usability/check_network.py) before changing these contracts.

QuickPick derives type hints from the actual geometry. Filtering only narrows the menu. Translated labels and search text cannot replace an object identifier. The selection bar and automatic distance label share a viewport with the command host. Verify actual click recipients after moving or redocking the host. A manually positioned label stays at the chosen location.

| Area | Recorded data and failure behavior |
| --- | --- |
| Section cells | Supported interior picks can carry `region_guards`. Check the saved side after parent edits. Rejection preserves the document and undo depth. Older records and manual coordinates may lack guards. Repick to add one. |
| Composite stations | The editor can represent a joined path as `section-path/2:`. The optional `station_sources` data records owner slots and the evidence needed to recover ordered geometry. Preserve direction and all dependencies. Ambiguity requires a new pick. |
| Law Extension | `base_collections` and `reverse_base` describe a base on one owner. Keep these separate from the vector, distance law and tool direction. |
| Chamfer and Edge Blend | `edge_intents` keeps mixed rule choices with their groups. If a saved reference no longer resolves uniquely, stop before changing the earlier result. |
| Native and neutral files | References and mates live in the native design. The [exchange contract](EXCHANGE.md) describes geometry and assembly transfer. Neutral output cannot reconstruct these operations. |

Keep an original native file before editing it with a newer build. Missing optional fields use the older path. Roll back by opening the untouched original in its matching build. The cycle did not qualify older applications for reading new selections.

The [source map](../src/README.md) connects the shared catalog, UI, document, modeling and assembly packages. The developer launcher loads `src` and the project root. An installed application loads its versioned `src` directory. [Package locations](../src/core/locations.py) keep private files and runtime profiles independent of panel depth.

**Decision state** · The [FreeCAD 26.3 M0 trial](M0.md) passed G4. [The F4 trial](guides/INTEGRATED.md) selected the same runtime with OCCT, the application-owned Qt interface and solvers, and a structured STEP adapter. The application owns command and view state. The native document stores versioned project inputs and datum links. See the [technology map](TECHNOLOGY.md) and [pinned runtime](../runtime/README.md).

## Selected implementation

Ascend NX runs as a modular Windows desktop application. The main process owns the interactive document. The private runtime provides Python, Qt, native documents and the OCCT geometry kernel. The application owns the ribbon, command stack, view, feature definitions, sketch and assembly behavior and validation. Display meshes in the software and VTK views are derived data. All tabs operate in the same workspace.

1. The [window](../src/ui/window.py) and [workspace](../src/ui/workspace.py) keep selection, displayed root, work occurrence and command context. A caller can suspend its preview to edit an internal section.
2. The [document](../src/core/model.py) reads the committed inputs, stages a candidate design, and evaluates the [product graph](../src/core/design.py) and [feature history](../src/core/history.py). Previews do not write native objects. Repeated occurrences resolve to shared definitions with separate poses.
3. Accepted edits enter one host transaction including parameter and reference changes. Undo and redo restore committed state. Native open reads the supported metadata subset and rebuilds the design from it. It does not execute arbitrary FreeCAD proxies.
4. STEP uses the [exchange contract](EXCHANGE.md). Small transfers run directly. Larger UI transfers use a disposable [worker process](../src/ui/transfer_worker.py) with its own temporary profile. The [parent](../src/ui/transfer_progress.py) owns cancellation and validates the staged result before replacing a project or publishing a file. Native constraints and editable history remain in the native file. See the [transfer boundaries](usability/STEP-WINDOWS.md) and [measured external returns](evidence/nx2406-local.json).

The [I0 installation](usability/I0.html) and [C0 relocation](usability/C0.html) have their own evidence. Independent clean-machine qualification and review of bundled dependency terms remain open. The architecture alternatives below are historical decisions and contingencies.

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

Use one writer for the active document. Queue model commits in revision order. Cache shared geometry by definition and revision. Send immutable snapshots to eligible analysis and [Render Studio](../src/ui/commands/review/render_studio.py) workers. The STEP helper handles a private copy. A failure, cancellation or stale result leaves the active document and previous export intact until the publication boundary.

## Interaction boundaries after C0

The [repository move](usability/evidence/C0.json) changed package locations. A command still shares the same work occurrence, camera, selection, preview and undo stack across tabs. Command IDs are independent of translated labels. The [operator gates](usability/GATES.md) distinguish implementation, automated checks and comparison in a licensed NX session.

| Interaction | Authoritative input and resulting behavior |
| --- | --- |
| U5 · Navigators | The [Part Navigator](../src/ui/shell/part_navigator.py) reads Work Part history. Assembly shows occurrences. [Constraint Navigator](../src/ui/shell/constraint_navigator.py) can list the same relation under either participant, with one mate ID. Changing the sidebar width, columns or grouping updates [local preferences](../src/ui/shell/navigator_options.py). Visibility, explicit suppression and making an earlier feature current are distinct operations. [Rollback](../src/core/organize.py) keeps prior suppression values so rolling forward restores them. |
| U6 · Direct sketch edit | [Sketch entry](../src/ui/sketch_entry.py) and [sketch tools](../src/ui/sketch_tools/) use the placed support, independent of the current camera. Double-click a saved sketch to edit in place. The grid and constraint controls belong to that session. A [dimension callout](../src/ui/sketch_tools/callouts.py) stages text until Enter. Escape or loss of focus drops unsubmitted text. [Continuity](../src/sketching/continuity.py) is solved on acceptance for supported open endpoints. A live sketch spline can still show its unconstrained interpolant. |
| U7 · Command selection | The [active row](../src/ui/parameters/reference_steps.py) owns the pick. [Selection Options](../src/ui/selection/pick_controls.py) stages compatible rules. A candidate must pass [type and scope filters](../src/ui/selection/filtering.py) and the collector’s geometry checks. [Composite Curve](../src/ui/commands/curves/composite_selection.py) stores ordered resolved references and directions. A new neighboring curve cannot silently join that saved list. Custom-angle edge expansion also stores explicit picks. Compare the [associativity limits](usability/CURVE-INTERACTION.md). |
| U7 · Spline construction | [Studio Spline](../src/ui/commands/curves/studio_spline.py) opens without samples. [Modeling geometry](../src/modeling/curve/studio_spline.py) evaluates the selected open endpoints and requested continuity through G3 where supported. Free, G0, G1, G2 and G3 have different derivative requirements. These controls and the planar sketch solver share terminology and have different support limits. |
| U8 · Comparison | The [command inventory](usability/evidence/U8-actions.json), [reference links](usability/evidence/U8-links.json) and [option comparisons](NX-SOURCES.md) support review. Command discovery, a matching NXOpen type or an icon alone cannot demonstrate a working setting. |
| U9 · History and visibility | The navigator's confirmed history position controls regeneration. Scrubbing previews a number until release. An edit or document change invalidates the pending jump. The [sketch display path](../src/ui/viewport/section_display.py) reads `show_consumed` for native visibility. Default omission preserves older files. Displaying a sketch cannot add a product shape or STEP occurrence. |
| U10 · Selection lifetime | [Shared pick rows](../src/ui/selection/field_rows.py) stage type, subtype and rule choices against the current command. [Section inputs](../src/ui/commands/extents/extent_sections.py), [sweep stations](../src/ui/commands/curves/sweep_inputs.py) and [edge operations](../src/ui/selection/explicit_edges.py) retain different reference semantics. A stale menu cannot retarget the current row. Unfinished chains cannot commit a fallback. |
| U10 · Intersection references | [Contact detection](../src/modeling/curve/section_intersections.py) groups actual B-rep contacts by cutting edge and orders them along each traversed edge before periodic copies. [Section intent](../src/modeling/curve/section_intent.py) stores a local owner slot, geometric edge witness, zero-based crossing rank and crossing count on each side. Validation compares the newly resolved contacts before commit. [Path tokens](../src/modeling/curve/path_token.py) reuse the same validation inside a single owner. A transient edge index cannot establish identity. A development record without these witnesses is rejected. |
| U11 · Visual identifiers | Stable IDs select [rule and filter drawings](../src/ui/selection/selection_art.py). Text can change locale independently. [Panel grouping](../src/ui/task.py) sizes checkboxes to the current caption rather than an enlarged row. |
| U12 · Verification | [Startup checks](../verification/selection_checks.py) and [alternate modes](usability/check_optional_inputs.py) share the same part fixture. Match source hash, then join by command, field and control class. The review generator can run offline with stored observations and artwork. |

### Display emphasis

The [See-Thru preferences](../src/ui/viewport/see_thru.py) belong to the view session. All, Preview and De-emphasized Objects can be toggled independently. A live preview keeps its geometry and active participants in focus. Delayed positioning leaves the committed display in place. Full occurrence paths prevent the same part under another parent from acquiring focus accidentally.

[Scene drawing](../src/ui/scene.py) derives temporary records after clipping. The canonical shapes, item opacities, selection filters and geometry used by Render Studio stay unchanged. A change in the dimmed set or style invalidates the affected drawing cache. Hover alone reuses the geometry batches.

The [VTK path](../src/ui/rendering/gpu.py) and [software fallback](../src/ui/rendering/software.py) depth-test a common shell across dimmed occurrences. Shell uses one tint. Original Color Shell preserves body colors. The Layers style blends multiple depths. The local limits are 30% shell opacity, 16% per layer and a budget of eight peeling passes. A more transparent saved appearance retains its lower opacity. Rendering deeply nested or intersecting translucent objects may differ by backend. See the [pixel and workflow cases](../tests/integration/test_see_thru.py). Direct visual comparison with NX remains open.

## Decision history and acceptance order

G4 and F4 are historical decisions. The [handover](../HANDOVER.md) describes the pause and the conditions for resuming. The following sequence explains how the platform was chosen.

1. **F0 to G4.** Start a clean trial host, create one native document and implement the datum-only path. Prove preview, failure, transaction rollback, stable child references and a clean restart. No solver, solid or translator feature work before G4.
2. **F1 to F3.** Reuse the accepted datum plane and persistent references. Test the embedded sketch return, linked sheet trim, rigid mate freedoms and STEP structure. Keep only one authoritative document and profile per test process.
3. **F4.** Select the host using the decision rules below. Score every mandatory check independently. A failing constraint adapter gets an isolated replacement trial. A forced workspace switch or two conflicting transaction owners requires reconsidering the shell. A paid runtime dependency disqualifies that configuration.
4. **V1 onward.** Harden the chosen path. Do not fund two parallel production backends. Preserve reference examples, expected results, migration and loss reports as repeatable tests.

## Datum representation

Keep the absolute frame per definition immutable. Treat the WCS as input and display state. A Datum CSYS is a persistent feature with a stable origin and named directions and support planes. A point can store resolved absolute coordinates, a deliberate snapshot or an associative parent reference. Display the chosen behavior before commit.

Use a right-handed orthonormal basis. Normalize the positive X direction, take the cross product with a nonparallel XY direction to obtain positive Z, then construct Y from Z and X. Reject coincident, nearly collinear or nonfinite inputs before changing the document. Distinguish distances, points, vectors and plane normals. Give each principal plane a deterministic in-plane axis pair. Report the coordinate frame alongside every position field.

A placed sketch uses a support reference, a horizontal reference, an origin and orientation sign. It must never depend on the current camera or on a subsequent WCS rotation. Preserve the same references for section placement, mirror planes, pattern directions, sweep frames and assembly constraints. Rebuild in dependency order and show explicitly where a parent becomes invalid.

The [curve station evaluator](../src/core/curve_station.py) resolves a trimmed edge and a distance, arc-length percentage, parameter, parameter percentage or point reference. Through point requires an on-curve point. Nearest point requires a unique projection. A signed point offset is measured along the edge. The [station grip](../src/ui/parameters/curve_location.py) converts back to the active units and leaves a named expression for deliberate field editing. A screen chord cannot stand in for arc length.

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

Use one authoritative document model with typed references. The [native document adapter](../src/core/model.py) stores the committed design in the Project object’s `DatumProject` string under `GPT_NX/Design/1` when the design graph differs from the empty graph. A datum-only project can use `GPT_NX/M0/2`. The reader also handles `GPT_NX/M0/1`. Datum objects retain `DatumInputs` and `DatumParents`. The UI reads evaluated projections of those inputs. Do not build a second independently mutable geometry or placement database.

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

These conceptual F0 contracts describe the required behavior at each boundary. The current code uses the modules linked above.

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

The [Cylindrical task](../src/ui/commands/assembly/cylindrical_task.py) resolves a vector and center for each participant. Its [coordinate equations](../src/assembly/constraints/cylindrical.py) keep travel and rotation independent. An unchecked coordinate remains available to Move Component or another constraint. A single stop still permits motion away from it. Equal limits lock a coordinate. Both the single-component and closed-group solvers use this distinction when reporting degrees of freedom. Opposite hands reverse angular sign and exchange angular limits when both reference frames are reflected. An ambiguous mapping with signed settings needs fresh placement choices. See [joint limits, arrangements and remaining gaps](usability/CYLINDRICAL-JOINT.md).

- A free rigid body starts with six degrees of freedom. Coaxial alignment leaves axial translation and spin. Seating on the perpendicular shoulder leaves spin. Rotation lock removes the final freedom. Measure residuals and remaining movement rather than subtracting the nominal number of equations.
- Preserve operator-level relationships even if a backend represents an aligned and seated pair with one revolute joint. Suppressing contact must restore sliding. A constrained drag is a temporary goal inside the permitted motion. Never overwrite a mate to satisfy a drag.
- **Mirror position with reuse** keeps one part definition. For a verified symmetry, combine the assembly-plane reflection with a local symmetry reflection to restore a proper rotation. Verify the resulting geometry. If the reuse is a positional approximation, label it as such.
- **Opposite hand** reflects actual model geometry into a derived definition. Repair orientation, validate volume and map feature references. Preserve an explicit dependency for an associative result. An independent copy breaks that dependency. A negative scale in the viewport is insufficient.
- Map mates by role and target geometry. Show unresolved or redundant pairs before acceptance. Choose a single placement driver per constrained direction. In the pin example the mirrored hole and contact mates drive the reused pin after placement. Do not add a second rigid mirror constraint over them.

## ADR 05 · Preserve work across sessions

The native FCStd container holds versioned project properties, stable identifiers and inputs for reconstructing modeling objects. Loaded geometry from a STEP file is stored as imported boundary data. Undo history and the current view remain local to the session. Verify custom extensions after process restart on another installation. Document migrations and reject future schemas without altering their files. Use the [file contract](EXCHANGE.md) for atomic writes, transfer and recovery.
