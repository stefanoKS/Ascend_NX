# Command verification index

See [individual command measurements](ACTIONS.md) for worked examples and recovery evidence. This table also includes checks that exercise several commands in the same operation.

The [last recorded discovery](evidence/regression.json) ran **1508 tests** in 955.109 seconds on 2026-12-23. Reproduce with `./run.cmd verify` in PowerShell on a stable tree. The report includes test names, source fingerprint, package versions and the test platform.

Each row comes from the [planning register](FEATURES.md). **G4** identifies the verified datum prerequisite. **Exercised** links to passing tests for the command or its surrounding workflow. **Limited** flags a narrower geometry class, approximation or remaining test. **Pending** covers both missing evidence and open implementation. **Review** flags specialist or ambiguous scope. **Deferred** covers drafting. Test counts and links alone cannot establish full command equivalence or close T16. See [six assembly returns](evidence/nx2406-output.json), [seven shape and curve returns](evidence/nx2406-shapes.json), [three mixed assemblies](evidence/nx2406-local.json), [three hole-series parts](evidence/nx2406-series.json), [three driven stages](evidence/nx2406-stage.json), [six moved groups](evidence/nx2406-moves.json), [six edited assemblies](evidence/nx2406-seat.json) and [NX-authored inputs](evidence/nx2406-schemas.json) for the tested STEP cases.

| Stage | G4 | Exercised | Limited | Pending | Review | Deferred | Total |
| --- |  ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M0 | 39 | 0 | 0 | 0 | 0 | 0 | 39 |
| M1 | 0 | 33 | 6 | 0 | 0 | 0 | 39 |
| M2 | 0 | 63 | 140 | 0 | 0 | 0 | 203 |
| M3 | 0 | 32 | 27 | 0 | 0 | 0 | 59 |
| M4 | 0 | 0 | 5 | 0 | 0 | 0 | 5 |
| Extended | 0 | 3 | 149 | 0 | 0 | 0 | 152 |
| Review | 0 | 0 | 34 | 0 | 2 | 0 | 36 |
| M5 | 0 | 0 | 0 | 0 | 0 | 23 | 23 |
| Total | 39 | 131 | 361 | 0 | 2 | 23 | 556 |

## Modeling

| ID | Stage | Command | Evidence | Scope and checks |
| --- | --- | --- | --- | --- |
| M130 | M0 | Absolute coordinates | G4 | [Datum prerequisite and T00](M0.md) |
| M131 | M0 | Work coordinate system | G4 | [Datum prerequisite and T00](M0.md) |
| M132 | M0 | Move and rotate WCS | G4 | [Datum prerequisite and T00](M0.md) |
| M133 | M0 | Align and reset WCS | G4 | [Datum prerequisite and T00](M0.md) |
| M002 | M0 | Datum CSYS | G4 | [Datum prerequisite and T00](M0.md) · [On-screen numeric handles and named dimensions](../tests/integration/test_grip_values.py) |
| M134 | M0 | CSYS by three points | G4 | [Datum prerequisite and T00](M0.md) |
| M135 | M0 | CSYS by offset and angles | G4 | [Datum prerequisite and T00](M0.md) · [On-screen numeric handles and named dimensions](../tests/integration/test_grip_values.py) |
| M136 | M0 | CSYS by two directions | G4 | [Datum prerequisite and T00](M0.md) |
| M137 | M0 | CSYS from WCS | G4 | [Datum prerequisite and T00](M0.md) |
| M138 | M0 | Coordinate conversion | G4 | [Datum prerequisite and T00](M0.md) |
| M005 | M0 | Datum point | G4 | [Datum prerequisite and T00](M0.md) |
| M001 | M0 | Datum axis | G4 | [Datum prerequisite and T00](M0.md) |
| M000 | M0 | Datum plane | G4 | [Datum prerequisite and T00](M0.md) |
| M003 | M0 | Resize datum plane | G4 | [Datum prerequisite and T00](M0.md) |
| M008 | M0 | Datum plane grid | G4 | [Datum prerequisite and T00](M0.md) |
| M139 | M0 | Reverse plane normal | G4 | [Datum prerequisite and T00](M0.md) |
| M140 | M0 | Datum dependencies | G4 | [Datum prerequisite and T00](M0.md) |
| M141 | M0 | Datum visibility and selection | G4 | [Datum prerequisite and T00](M0.md) |
| M142 | M0 | Datum edit and persistence | G4 | [Datum prerequisite and T00](M0.md) |
| M010 | M1 | Extrude | Exercised | Shared fixture, [section limits and thin walls](guides/EXTENTS.md), grouped holes and [mirrors](guides/PART-MIRROR.md) · [kernel](../tests/modeling/test_kernel.py), [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [holes](../tests/holes), [hole options](../tests/hole_options), [extents](../tests/extents), [patterns](../tests/patterns) |
| M011 | M1 | Revolve | Exercised | Shared fixture, [section limits and thin walls](guides/EXTENTS.md), grouped holes and [mirrors](guides/PART-MIRROR.md) · [kernel](../tests/modeling/test_kernel.py), [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [holes](../tests/holes), [hole options](../tests/hole_options), [extents](../tests/extents), [patterns](../tests/patterns) |
| M012 | M1 | Hole | Exercised | Shared fixture, [section limits and thin walls](guides/EXTENTS.md), grouped holes and [mirrors](guides/PART-MIRROR.md) · [kernel](../tests/modeling/test_kernel.py), [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [holes](../tests/holes), [hole options](../tests/hole_options), [extents](../tests/extents), [patterns](../tests/patterns) |
| M015 | M1 | Trim Body | Exercised | Shared fixture, [section limits and thin walls](guides/EXTENTS.md), grouped holes and [mirrors](guides/PART-MIRROR.md) · [kernel](../tests/modeling/test_kernel.py), [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [holes](../tests/holes), [hole options](../tests/hole_options), [extents](../tests/extents), [patterns](../tests/patterns) |
| M023 | M1 | Mirror Feature | Exercised | Shared fixture, [section limits and thin walls](guides/EXTENTS.md), grouped holes and [mirrors](guides/PART-MIRROR.md) · [kernel](../tests/modeling/test_kernel.py), [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [holes](../tests/holes), [hole options](../tests/hole_options), [extents](../tests/extents), [patterns](../tests/patterns) |
| M032 | M1 | Update model | Exercised | Suppression with a preview of affected features, rollback, replacement, user groups and recovery · [history edits](../tests/history_edits), [timeline](../tests/accept_modeling/test_timeline.py) |
| M143 | M2 | Plane from model geometry | Limited | Stable edge or face support, regeneration and editable offsets · [references](../tests/integration/test_references.py) |
| M144 | M2 | Axis from geometry | Limited | Stable edge or face support, regeneration and editable offsets · [references](../tests/integration/test_references.py) |
| M145 | M2 | Point on geometry | Limited | Stable edge or face support, regeneration and editable offsets · [references](../tests/integration/test_references.py) |
| M006 | M2 | Point set | Limited | [Point Set](guides/POINT-SETS.md) on curves, splines, UV grids, isolated intersections and linked hole groups · [curves](../tests/modeling/test_curves.py), [point sets](../tests/accept_modeling/test_point_sets.py) |
| M146 | M2 | Counterbore and countersink | Exercised | Booleans, [hole options](guides/HOLE-OPTIONS.md) and patterns · [kernel](../tests/modeling/test_kernel.py), [hole options](../tests/hole_options) |
| M147 | M2 | Threaded hole | Limited | Selected analytic supports. Threads use symbolic or generic modeled V profiles · [machining](../tests/machining), [holes](../tests/holes), [hole options](../tests/hole_options) |
| M148 | M2 | Feature limits | Limited | Separate starts and ends, through, next full planar crossing, plane limits, draft and bounded automatic closure · [part workflow](../tests/integration/test_part_workflow.py), [extents](../tests/extents) |
| M056 | M2 | Block | Exercised | [Primitive options](guides/PRIMITIVES.md) covering local corners, diameters, half angles, coaxial arcs, Boolean targets and associative input control · [primitives](../tests/accept_modeling/test_primitives.py), [kernel](../tests/modeling/test_kernel.py) |
| M057 | M2 | Cylinder | Exercised | [Primitive options](guides/PRIMITIVES.md) covering local corners, diameters, half angles, coaxial arcs, Boolean targets and associative input control · [primitives](../tests/accept_modeling/test_primitives.py), [kernel](../tests/modeling/test_kernel.py) |
| M058 | M2 | Cone | Exercised | [Primitive options](guides/PRIMITIVES.md) covering local corners, diameters, half angles, coaxial arcs, Boolean targets and associative input control · [primitives](../tests/accept_modeling/test_primitives.py), [kernel](../tests/modeling/test_kernel.py) |
| M059 | M2 | Sphere | Exercised | [Primitive options](guides/PRIMITIVES.md) covering local corners, diameters, half angles, coaxial arcs, Boolean targets and associative input control · [primitives](../tests/accept_modeling/test_primitives.py), [kernel](../tests/modeling/test_kernel.py) |
| M149 | M2 | Sweep Along Guide | Exercised | Sweeps with profile laws, path limits, bent guide, tube wall and rejected tight radius · [surfaces](../tests/modeling/test_surfaces.py), [part workflow](../tests/integration/test_part_workflow.py), [sweep options](../tests/sweep_options) |
| M150 | M2 | Tube | Exercised | Sweeps with profile laws, path limits, bent guide, tube wall and rejected tight radius · [surfaces](../tests/modeling/test_surfaces.py), [part workflow](../tests/integration/test_part_workflow.py), [sweep options](../tests/sweep_options) |
| M013 | M2 | Unite | Exercised | Booleans, [hole options](guides/HOLE-OPTIONS.md) and patterns · [kernel](../tests/modeling/test_kernel.py), [hole options](../tests/hole_options) |
| M014 | M2 | Subtract | Exercised | Booleans, [hole options](guides/HOLE-OPTIONS.md) and patterns · [kernel](../tests/modeling/test_kernel.py), [hole options](../tests/hole_options) |
| M016 | M2 | Intersect | Exercised | Booleans, [hole options](guides/HOLE-OPTIONS.md) and patterns · [kernel](../tests/modeling/test_kernel.py), [hole options](../tests/hole_options) |
| M081 | M2 | Split Body | Limited | Planar and supported analytic geometry. Individual operation limits apply · [kernel](../tests/detailing/test_kernel.py) |
| M082 | M2 | Divide Face | Limited | Planar and supported analytic geometry. Individual operation limits apply · [kernel](../tests/detailing/test_kernel.py) |
| M083 | M2 | Delete Body | Exercised | Suppression with a preview of affected features, rollback, replacement, user groups and recovery · [history edits](../tests/history_edits), [timeline](../tests/accept_modeling/test_timeline.py) |
| M086 | M2 | Offset body or face | Limited | Planar and supported analytic geometry. Individual operation limits apply · [kernel](../tests/detailing/test_kernel.py) |
| M087 | M2 | Scale Body | Limited | Planar and supported analytic geometry. Individual operation limits apply · [kernel](../tests/detailing/test_kernel.py) |
| M017 | M2 | Edge Blend | Limited | Straight variable-radius blends, stops and asymmetric chamfers for supported planar and circular edges · [edge details](../tests/edge_details), [machining](../tests/machining), [kernel](../tests/modeling/test_kernel.py) |
| M018 | M2 | Face Blend | Limited | Straight variable-radius blends, stops and asymmetric chamfers for supported planar and circular edges · [edge details](../tests/edge_details), [machining](../tests/machining), [kernel](../tests/modeling/test_kernel.py) |
| M019 | M2 | Chamfer | Limited | Straight variable-radius blends, stops and asymmetric chamfers for supported planar and circular edges · [edge details](../tests/edge_details), [machining](../tests/machining), [kernel](../tests/modeling/test_kernel.py) |
| M020 | M2 | Draft faces | Limited | Multiple faces, tapers, opposite sides and local wall thickness. Supported planes, cylinders and uniform rounds · [kernel](../tests/detailing/test_kernel.py), [wall options](../tests/wall_options) |
| M064 | M2 | Draft Body | Limited | Selected analytic supports. Threads use symbolic or generic modeled V profiles · [machining](../tests/machining), [holes](../tests/holes), [hole options](../tests/hole_options) |
| M021 | M2 | Shell | Limited | Multiple faces, tapers, opposite sides and local wall thickness. Supported planes, cylinders and uniform rounds · [kernel](../tests/detailing/test_kernel.py), [wall options](../tests/wall_options) |
| M065 | M2 | Rib | Limited | Planar and supported analytic geometry. Individual operation limits apply · [kernel](../tests/detailing/test_kernel.py) |
| M066 | M2 | Contour Rib | Limited | Planar and supported analytic geometry. Individual operation limits apply · [kernel](../tests/detailing/test_kernel.py) |
| M067 | M2 | Thread | Limited | Selected analytic supports. Threads use symbolic or generic modeled V profiles · [machining](../tests/machining), [holes](../tests/holes), [hole options](../tests/hole_options) |
| M068 | M2 | Groove | Limited | [Grooves, bosses, slots and pockets](guides/CUT-OPTIONS.md) with editable placement, signed side references and blends. Path and taper limits apply · [detail inputs](../tests/detail_inputs), [kernel](../tests/detailing/test_kernel.py) |
| M069 | M2 | Emboss | Limited | Planar and supported analytic geometry. Individual operation limits apply · [kernel](../tests/detailing/test_kernel.py) |
| M151 | M2 | Pocket, slot and boss | Limited | [Grooves, bosses, slots and pockets](guides/CUT-OPTIONS.md) with editable placement, signed side references and blends. Path and taper limits apply · [detail inputs](../tests/detail_inputs), [kernel](../tests/detailing/test_kernel.py) |
| M152 | M2 | Thin wall extrusion | Limited | Planar and supported analytic geometry. Individual operation limits apply · [kernel](../tests/detailing/test_kernel.py) |
| M022 | M2 | Pattern Feature | Exercised | Grid, angular, axial, path, polygon, spiral and helical patterns. Skips and member overrides · [patterns](../tests/patterns) |
| M070 | M2 | Pattern Geometry | Exercised | Grid, angular, axial, path, polygon, spiral and helical patterns. Skips and member overrides · [patterns](../tests/patterns) |
| M072 | M2 | Pattern Body | Exercised | Grid, angular, axial, path, polygon, spiral and helical patterns. Skips and member overrides · [patterns](../tests/patterns) |
| M073 | M2 | Move Object and copy | Limited | [Move and copy](guides/MOVE-OBJECT.md) on exact solids, sheets and curves. Analytic placements and mixed STEP checks · [move object](../tests/detailing/test_move_object.py), [move ui](../tests/detailing/test_move_ui.py), [separate](../tests/detailing/test_separate.py), [machine](../tests/accept_exchange/test_machine.py) |
| M074 | M2 | Mirror Face | Limited | Selected bores, slots or bosses, preservation of carrier faces · [reuse](../tests/direct/test_reuse.py), [patterns](../tests/patterns), [translation](../tests/face_options/test_translation.py) |
| M153 | M2 | Mirror Body | Exercised | Booleans, [hole options](guides/HOLE-OPTIONS.md) and patterns · [kernel](../tests/modeling/test_kernel.py), [hole options](../tests/hole_options) |
| M077 | M2 | Extract Geometry | Limited | Planar and supported analytic geometry. Individual operation limits apply · [kernel](../tests/detailing/test_kernel.py) |
| M029 | M2 | Design group | Exercised | [Groups and naming](guides/GROUPS.md), editable dimensions, shared formulas, dependency order and suppression state · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [expressions](../tests/integration/test_expressions.py), [callout values](../tests/integration/test_callout_values.py), [groups](../tests/history_edits/test_groups.py), [group panel](../tests/history_edits/test_group_panel.py), [references](../tests/integration/test_references.py) |
| M030 | M2 | Edit feature dimensions | Exercised | [Groups and naming](guides/GROUPS.md), editable dimensions, shared formulas, dependency order and suppression state · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [expressions](../tests/integration/test_expressions.py), [callout values](../tests/integration/test_callout_values.py), [groups](../tests/history_edits/test_groups.py), [group panel](../tests/history_edits/test_group_panel.py), [references](../tests/integration/test_references.py) |
| M031 | M2 | Replace feature | Exercised | Reference replacement with child regeneration · [history edits](../tests/history_edits) |
| M035 | M2 | Suppression by expression | Exercised | Suppression with a preview of affected features, rollback, replacement, user groups and recovery · [history edits](../tests/history_edits), [timeline](../tests/accept_modeling/test_timeline.py) |
| M036 | M2 | Assign density | Exercised | Density assignment and dependency tracing · [library](../tests/library) |
| M037 | M2 | Remove parameters | Exercised | Suppression with a preview of affected features, rollback, replacement, user groups and recovery · [history edits](../tests/history_edits), [timeline](../tests/accept_modeling/test_timeline.py) |
| M038 | M2 | Make sketch independent | Exercised | Suppression with a preview of affected features, rollback, replacement, user groups and recovery · [history edits](../tests/history_edits), [timeline](../tests/accept_modeling/test_timeline.py) |
| M039 | M2 | Repair missing parents | Exercised | Suppression with a preview of affected features, rollback, replacement, user groups and recovery · [history edits](../tests/history_edits), [timeline](../tests/accept_modeling/test_timeline.py) |
| M040 | M2 | Make first feature current | Exercised | Suppression with a preview of affected features, rollback, replacement, user groups and recovery · [history edits](../tests/history_edits), [timeline](../tests/accept_modeling/test_timeline.py) |
| M041 | M2 | Previous feature | Exercised | Suppression with a preview of affected features, rollback, replacement, user groups and recovery · [history edits](../tests/history_edits), [timeline](../tests/accept_modeling/test_timeline.py) |
| M043 | M2 | Restore latest state | Exercised | Suppression with a preview of affected features, rollback, replacement, user groups and recovery · [history edits](../tests/history_edits), [timeline](../tests/accept_modeling/test_timeline.py) |
| M044 | M2 | Next feature | Exercised | Suppression with a preview of affected features, rollback, replacement, user groups and recovery · [history edits](../tests/history_edits), [timeline](../tests/accept_modeling/test_timeline.py) |
| M092 | M2 | Feature appearance | Exercised | Color, transparency and per-occurrence display overrides · [display](../tests/display) |
| M094 | M2 | Edge group | Exercised | Suppression with a preview of affected features, rollback, replacement, user groups and recovery · [history edits](../tests/history_edits), [timeline](../tests/accept_modeling/test_timeline.py) |
| M095 | M2 | Body group | Exercised | Suppression with a preview of affected features, rollback, replacement, user groups and recovery · [history edits](../tests/history_edits), [timeline](../tests/accept_modeling/test_timeline.py) |
| M154 | M2 | Reorder features | Exercised | [Groups and naming](guides/GROUPS.md), editable dimensions, shared formulas, dependency order and suppression state · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [expressions](../tests/integration/test_expressions.py), [callout values](../tests/integration/test_callout_values.py), [groups](../tests/history_edits/test_groups.py), [group panel](../tests/history_edits/test_group_panel.py), [references](../tests/integration/test_references.py) |
| M155 | M2 | Suppress and resume | Exercised | [Groups and naming](guides/GROUPS.md), editable dimensions, shared formulas, dependency order and suppression state · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [expressions](../tests/integration/test_expressions.py), [callout values](../tests/integration/test_callout_values.py), [groups](../tests/history_edits/test_groups.py), [group panel](../tests/history_edits/test_group_panel.py), [references](../tests/integration/test_references.py) |
| M156 | M2 | Parent and child inspection | Exercised | Density assignment and dependency tracing · [library](../tests/library) |
| M024 | M2 | Move Face | Limited | Imported geometry, supported analytic faces and openings, resizing connected quarter-rounds · [edits](../tests/direct/test_edits.py), [face options](../tests/face_options), [accept direct](../tests/accept_direct) |
| M025 | M2 | Delete Face | Limited | Imported geometry, supported analytic faces and openings, resizing connected quarter-rounds · [edits](../tests/direct/test_edits.py), [face options](../tests/face_options), [accept direct](../tests/accept_direct) |
| M026 | M2 | Replace Face | Limited | Imported geometry, supported analytic faces and openings, resizing connected quarter-rounds · [edits](../tests/direct/test_edits.py), [face options](../tests/face_options), [accept direct](../tests/accept_direct) |
| M027 | M2 | Offset Region | Limited | Imported geometry, supported analytic faces and openings, resizing connected quarter-rounds · [edits](../tests/direct/test_edits.py), [face options](../tests/face_options), [accept direct](../tests/accept_direct) |
| M028 | M2 | Resize Blend | Limited | Imported geometry, supported analytic faces and openings, resizing connected quarter-rounds · [edits](../tests/direct/test_edits.py), [face options](../tests/face_options), [accept direct](../tests/accept_direct) |
| M099 | M2 | Linear driving dimension | Limited | [Drive dimensions](guides/DRIVING.md) on planes, full cylindrical faces and supported hole and boss groups · [relations](../tests/direct/test_relations.py), [driving](../tests/face_options/test_driving.py), [drive ui](../tests/face_options/test_drive_ui.py), [faces](../tests/accept_direct/test_faces.py) |
| M100 | M2 | Angular driving dimension | Limited | [Drive dimensions](guides/DRIVING.md) on planes, full cylindrical faces and supported hole and boss groups · [relations](../tests/direct/test_relations.py), [driving](../tests/face_options/test_driving.py), [drive ui](../tests/face_options/test_drive_ui.py), [faces](../tests/accept_direct/test_faces.py) |
| M101 | M2 | Radial driving dimension | Limited | [Drive dimensions](guides/DRIVING.md) on planes, full cylindrical faces and supported hole and boss groups · [relations](../tests/direct/test_relations.py), [driving](../tests/face_options/test_driving.py), [drive ui](../tests/face_options/test_drive_ui.py), [faces](../tests/accept_direct/test_faces.py) |
| M106 | M2 | Resize Hole | Limited | Imported geometry, supported analytic faces and openings, resizing connected quarter-rounds · [edits](../tests/direct/test_edits.py), [face options](../tests/face_options), [accept direct](../tests/accept_direct) |
| M108 | M2 | Copy Face | Limited | Selected bores, slots or bosses, preservation of carrier faces · [reuse](../tests/direct/test_reuse.py), [patterns](../tests/patterns), [translation](../tests/face_options/test_translation.py) |
| M111 | M2 | Pattern Face | Limited | Selected bores, slots or bosses, preservation of carrier faces · [reuse](../tests/direct/test_reuse.py), [patterns](../tests/patterns), [translation](../tests/face_options/test_translation.py) |
| M113 | M2 | Make coplanar | Limited | Driven dimensions and relations between supported surfaces · [relations](../tests/direct/test_relations.py) |
| M114 | M2 | Make coaxial | Limited | Driven dimensions and relations between supported surfaces · [relations](../tests/direct/test_relations.py) |
| M115 | M2 | Make tangent | Limited | Driven dimensions and relations between supported surfaces · [relations](../tests/direct/test_relations.py) |
| M116 | M2 | Make symmetric | Limited | Driven dimensions and relations between supported surfaces · [relations](../tests/direct/test_relations.py) |
| M117 | M2 | Make parallel | Limited | Driven dimensions and relations between supported surfaces · [relations](../tests/direct/test_relations.py) |
| M118 | M2 | Make perpendicular | Limited | Driven dimensions and relations between supported surfaces · [relations](../tests/direct/test_relations.py) |
| M119 | M2 | Relate by offset | Limited | Driven dimensions and relations between supported surfaces · [relations](../tests/direct/test_relations.py) |
| M120 | M2 | Group related faces | Limited | Selected bores, slots or bosses, preservation of carrier faces · [reuse](../tests/direct/test_reuse.py), [patterns](../tests/patterns), [translation](../tests/face_options/test_translation.py) |
| M075 | M3 | Promote body | Exercised | Explicit occurrence cut, linked master, promotion and restoration · [operations](../tests/integration/test_operations.py) |
| M085 | M3 | Assembly Cut | Exercised | Explicit occurrence cut, linked master, promotion and restoration · [operations](../tests/integration/test_operations.py) |
| M007 | Extended | Point cloud display | Limited | Bounded scans, surface fitting and mesh sampling. Repair checks closure before conversion. One rectangular cage and square-strut lattice · [faceted](../tests/faceted) |
| M063 | Extended | Offset Emboss | Limited | Selected analytic supports, clearances and geometric examples. No industrial qualification · [imprint](../tests/detailing/test_imprint.py), [panels](../tests/detailing/test_panels.py) |
| M084 | Extended | Emboss Body | Limited | Selected analytic supports, clearances and geometric examples. No industrial qualification · [imprint](../tests/detailing/test_imprint.py), [panels](../tests/detailing/test_panels.py) |
| M076 | Extended | Isolate geometry | Limited | Selected analytic supports, clearances and geometric examples. No industrial qualification · [imprint](../tests/detailing/test_imprint.py), [panels](../tests/detailing/test_panels.py) |
| M088 | Extended | User-defined feature | Limited | Bounded numeric templates and linked modules. Algorithmic example builds a drilled rail · [modules](../tests/modules) |
| M089 | Extended | Wrap Geometry | Limited | Cylindrical curve wrap only · [on surface](../tests/integration/test_on_surface.py) |
| M090 | Extended | Tooling Box | Limited | Selected analytic supports, clearances and geometric examples. No industrial qualification · [imprint](../tests/detailing/test_imprint.py), [panels](../tests/detailing/test_panels.py) |
| M033 | Extended | Tolerance browser | Limited | Timeline and tolerance inspection. Individual release examples pending · [history edits](../tests/history_edits) |
| M042 | Extended | Next Boolean in history | Limited | Timeline and tolerance inspection. Individual release examples pending · [history edits](../tests/history_edits) |
| M045 | Extended | Replay history | Limited | Trusted local callbacks, data-driven model replay, folder reporting and history playback · [automation api](../tests/automation_api) |
| M091 | Extended | Immediate feature color | Exercised | Color, transparency and per-occurrence display overrides · [display](../tests/display) |
| M096 | Extended | Edit cross section | Limited | Analytic face and edge edits with restricted support requirements · [advanced](../tests/direct/test_advanced.py), [advanced ui](../tests/direct/test_advanced_ui.py) |
| M097 | Extended | Radiate Face | Limited | Analytic face and edge edits with restricted support requirements · [advanced](../tests/direct/test_advanced.py), [advanced ui](../tests/direct/test_advanced_ui.py) |
| M098 | Extended | Pull Face | Limited | Analytic face and edge edits with restricted support requirements · [advanced](../tests/direct/test_advanced.py), [advanced ui](../tests/direct/test_advanced_ui.py) |
| M102 | Extended | Recognize notch blends | Limited | Analytic face and edge edits with restricted support requirements · [advanced](../tests/direct/test_advanced.py), [advanced ui](../tests/direct/test_advanced_ui.py) |
| M103 | Extended | Reorder blends | Limited | Analytic face and edge edits with restricted support requirements · [advanced](../tests/direct/test_advanced.py), [advanced ui](../tests/direct/test_advanced_ui.py) |
| M104 | Extended | Resize chamfer | Limited | Analytic face and edge edits with restricted support requirements · [advanced](../tests/direct/test_advanced.py), [advanced ui](../tests/direct/test_advanced_ui.py) |
| M105 | Extended | Recognize chamfers | Limited | Analytic face and edge edits with restricted support requirements · [advanced](../tests/direct/test_advanced.py), [advanced ui](../tests/direct/test_advanced_ui.py) |
| M107 | Extended | Resize pattern | Limited | Analytic face and edge edits with restricted support requirements · [advanced](../tests/direct/test_advanced.py), [advanced ui](../tests/direct/test_advanced_ui.py) |
| M109 | Extended | Cut Face | Limited | Analytic face and edge edits with restricted support requirements · [advanced](../tests/direct/test_advanced.py), [advanced ui](../tests/direct/test_advanced_ui.py) |
| M110 | Extended | Paste Face | Limited | Analytic face and edge edits with restricted support requirements · [advanced](../tests/direct/test_advanced.py), [advanced ui](../tests/direct/test_advanced_ui.py) |
| M121 | Extended | Optimize Face | Limited | Analytic face and edge edits with restricted support requirements · [advanced](../tests/direct/test_advanced.py), [advanced ui](../tests/direct/test_advanced_ui.py) |
| M122 | Extended | Replace Blend | Limited | Analytic face and edge edits with restricted support requirements · [advanced](../tests/direct/test_advanced.py), [advanced ui](../tests/direct/test_advanced_ui.py) |
| M123 | Extended | Move Edge | Limited | Analytic face and edge edits with restricted support requirements · [advanced](../tests/direct/test_advanced.py), [advanced ui](../tests/direct/test_advanced_ui.py) |
| M124 | Extended | Offset Edge | Limited | Analytic face and edge edits with restricted support requirements · [advanced](../tests/direct/test_advanced.py), [advanced ui](../tests/direct/test_advanced_ui.py) |
| M125 | Extended | Adaptive shell | Limited | Analytic face and edge edits with restricted support requirements · [advanced](../tests/direct/test_advanced.py), [advanced ui](../tests/direct/test_advanced_ui.py) |
| M126 | Extended | Shell selected faces | Limited | Analytic face and edge edits with restricted support requirements · [advanced](../tests/direct/test_advanced.py), [advanced ui](../tests/direct/test_advanced_ui.py) |
| M004 | Review | Print coordinate system | Limited | [Print CSYS, tray and supports](guides/ADDITIVE.md) for supported planes, orientation and volume checks · [additive](../tests/additive) |
| M071 | Review | Alternate face pattern entry | Limited | [Renewal](guides/RENEW.md) for supported native features, two paths to the current operation and compact face patterns · [renew](../tests/patterns/test_renew.py), [axial](../tests/patterns/test_axial.py) |
| M034 | Review | Renew feature | Limited | [Renewal](guides/RENEW.md) for supported native features, two paths to the current operation and compact face patterns · [renew](../tests/patterns/test_renew.py), [axial](../tests/patterns/test_axial.py) |
| M112 | Review | Legacy face pattern | Limited | [Renewal](guides/RENEW.md) for supported native features, two paths to the current operation and compact face patterns · [renew](../tests/patterns/test_renew.py), [axial](../tests/patterns/test_axial.py) |

## Curve

| ID | Stage | Command | Evidence | Scope and checks |
| --- | --- | --- | --- | --- |
| C010 | M2 | Associative line | Limited | [Construction methods](guides/CURVE-INPUTS.md) for analytic curves and splines · [curves](../tests/modeling/test_curves.py), [curve inputs](../tests/curve_inputs) |
| C011 | M2 | Associative arc and circle | Limited | [Construction methods](guides/CURVE-INPUTS.md) for analytic curves and splines · [curves](../tests/modeling/test_curves.py), [curve inputs](../tests/curve_inputs) |
| C012 | M2 | Studio Spline | Limited | [Construction methods](guides/CURVE-INPUTS.md) for analytic curves and splines · [curves](../tests/modeling/test_curves.py), [curve inputs](../tests/curve_inputs) |
| C013 | M2 | Text on geometry | Limited | Open font outlines, sampled law error, section centroids and geometric projection · [laws](../tests/integration/test_laws.py) |
| C014 | M2 | Curve on Surface | Limited | One support face. Cylindrical wrap and development. Sampled freeform paths · [on surface](../tests/integration/test_on_surface.py) |
| C015 | M2 | Helix | Exercised | Editable basic curves, helix options, projection and fitted or joined sections · [curves](../tests/modeling/test_curves.py), [helix](../tests/curve_inputs/test_helix.py) |
| C016 | M2 | General conic | Limited | Selected conics, extracted edges, station placement and offsets · [derived](../tests/modeling/test_derived.py) |
| C017 | M2 | Law Curve | Limited | Open font outlines, sampled law error, section centroids and geometric projection · [laws](../tests/integration/test_laws.py) |
| C019 | M2 | Fit Curve | Exercised | Editable basic curves, helix options, projection and fitted or joined sections · [curves](../tests/modeling/test_curves.py), [helix](../tests/curve_inputs/test_helix.py) |
| C042 | M2 | Parabola | Limited | Selected conics, extracted edges, station placement and offsets · [derived](../tests/modeling/test_derived.py) |
| C043 | M2 | Hyperbola | Limited | Selected conics, extracted edges, station placement and offsets · [derived](../tests/modeling/test_derived.py) |
| C049 | M2 | Ellipse | Exercised | Editable basic curves, helix options, projection and fitted or joined sections · [curves](../tests/modeling/test_curves.py), [helix](../tests/curve_inputs/test_helix.py) |
| C050 | M2 | Composite Curve | Limited | Connected chains, division and supported continuations · [curves](../tests/modeling/test_curves.py), [derived](../tests/modeling/test_derived.py), [composite](../tests/curve_inputs/test_composite.py), [division](../tests/curve_inputs/test_division.py) |
| C051 | M2 | Extract edge curve | Limited | Selected conics, extracted edges, station placement and offsets · [derived](../tests/modeling/test_derived.py) |
| C052 | M2 | Point-driven 3D spline | Exercised | Editable basic curves, helix options, projection and fitted or joined sections · [curves](../tests/modeling/test_curves.py), [helix](../tests/curve_inputs/test_helix.py) |
| C020 | M2 | Project Curve | Exercised | Editable basic curves, helix options, projection and fitted or joined sections · [curves](../tests/modeling/test_curves.py), [helix](../tests/curve_inputs/test_helix.py) |
| C021 | M2 | Intersection Curve | Exercised | Editable basic curves, helix options, projection and fitted or joined sections · [curves](../tests/modeling/test_curves.py), [helix](../tests/curve_inputs/test_helix.py) |
| C022 | M2 | Shadow Curve | Limited | Open font outlines, sampled law error, section centroids and geometric projection · [laws](../tests/integration/test_laws.py) |
| C023 | M2 | Offset Curve | Limited | Connected chains, division and supported continuations · [curves](../tests/modeling/test_curves.py), [derived](../tests/modeling/test_derived.py), [composite](../tests/curve_inputs/test_composite.py), [division](../tests/curve_inputs/test_division.py) |
| C024 | M2 | Offset Curve in Face | Limited | One support face. Cylindrical wrap and development. Sampled freeform paths · [on surface](../tests/integration/test_on_surface.py) |
| C025 | M2 | Bridge Curve | Limited | [Bridge Curve](guides/CURVE-INPUTS.md) with individual endpoint matching, tangent handles and point references. Sampled radius display · [bridge](../tests/curve_inputs/test_bridge.py), [bridge ui](../tests/curve_inputs/test_bridge_ui.py) |
| C026 | M2 | Circular Blend Curve | Limited | Selected conics, extracted edges, station placement and offsets · [derived](../tests/modeling/test_derived.py) |
| C028 | M2 | Combined Projection | Limited | Open font outlines, sampled law error, section centroids and geometric projection · [laws](../tests/integration/test_laws.py) |
| C030 | M2 | Isoparametric curve | Limited | Selected conics, extracted edges, station placement and offsets · [derived](../tests/modeling/test_derived.py) |
| C032 | M2 | Section Curve | Limited | Selected conics, extracted edges, station placement and offsets · [derived](../tests/modeling/test_derived.py) |
| C035 | M2 | Mirror Curve | Limited | Selected conics, extracted edges, station placement and offsets · [derived](../tests/modeling/test_derived.py) |
| C036 | M2 | Offset 3D Curve | Limited | Selected conics, extracted edges, station placement and offsets · [derived](../tests/modeling/test_derived.py) |
| C037 | M2 | Scale Curve | Limited | Selected conics, extracted edges, station placement and offsets · [derived](../tests/modeling/test_derived.py) |
| C038 | M2 | Trim and extend curves | Limited | Unique retained branch and tangent or local curvature extension · [curve limits](../tests/modeling/test_curve_limits.py) |
| C039 | M2 | Edit arc length | Limited | Selected conics, extracted edges, station placement and offsets · [derived](../tests/modeling/test_derived.py) |
| C040 | M2 | Edit curve parameters | Exercised | Editable parameters through the original feature panel · [part workflow](../tests/integration/test_part_workflow.py) |
| C041 | M2 | Smooth curve chain | Limited | Retained endpoints and sampled deviation after spline repair · [refine](../tests/modeling/test_refine.py) |
| C044 | M2 | Divide Curve | Limited | Connected chains, division and supported continuations · [curves](../tests/modeling/test_curves.py), [derived](../tests/modeling/test_derived.py), [composite](../tests/curve_inputs/test_composite.py), [division](../tests/curve_inputs/test_division.py) |
| C046 | M2 | Smooth Spline | Limited | Retained endpoints and sampled deviation after spline repair · [refine](../tests/modeling/test_refine.py) |
| C047 | M2 | Simplify Curve | Limited | Connected chains, division and supported continuations · [curves](../tests/modeling/test_curves.py), [derived](../tests/modeling/test_derived.py), [composite](../tests/curve_inputs/test_composite.py), [division](../tests/curve_inputs/test_division.py) |
| C053 | M2 | Join curves | Limited | Connected chains, division and supported continuations · [curves](../tests/modeling/test_curves.py), [derived](../tests/modeling/test_derived.py), [composite](../tests/curve_inputs/test_composite.py), [division](../tests/curve_inputs/test_division.py) |
| C054 | M2 | Reverse direction | Limited | Connected chains, division and supported continuations · [curves](../tests/modeling/test_curves.py), [derived](../tests/modeling/test_derived.py), [composite](../tests/curve_inputs/test_composite.py), [division](../tests/curve_inputs/test_division.py) |
| C055 | M2 | Extend by tangent or curvature | Limited | Unique retained branch and tangent or local curvature extension · [curve limits](../tests/modeling/test_curve_limits.py) |
| C056 | M2 | Rebuild spline | Limited | Retained endpoints and sampled deviation after spline repair · [refine](../tests/modeling/test_refine.py) |
| C057 | M2 | Curve length and parameter | Limited | Selected conics, extracted edges, station placement and offsets · [derived](../tests/modeling/test_derived.py) |
| C018 | Extended | Spine Curve | Limited | Open font outlines, sampled law error, section centroids and geometric projection · [laws](../tests/integration/test_laws.py) |
| C027 | Extended | Blend Curve on Surface | Limited | Developed fillet, virtual sharp and centerline, slope levels, radial envelope and open-chain template or reduction. Sampled limits apply · [curve extensions](../tests/integration/test_curve_extensions.py) |
| C029 | Extended | Wrap and unwrap curve | Limited | One support face. Cylindrical wrap and development. Sampled freeform paths · [on surface](../tests/integration/test_on_surface.py) |
| C031 | Extended | Isocline curve | Limited | Developed fillet, virtual sharp and centerline, slope levels, radial envelope and open-chain template or reduction. Sampled limits apply · [curve extensions](../tests/integration/test_curve_extensions.py) |
| C034 | Extended | Revolved outline | Limited | Developed fillet, virtual sharp and centerline, slope levels, radial envelope and open-chain template or reduction. Sampled limits apply · [curve extensions](../tests/integration/test_curve_extensions.py) |
| C045 | Extended | Shape by template | Limited | Developed fillet, virtual sharp and centerline, slope levels, radial envelope and open-chain template or reduction. Sampled limits apply · [curve extensions](../tests/integration/test_curve_extensions.py) |
| C048 | Extended | Optimize Curve | Limited | Developed fillet, virtual sharp and centerline, slope levels, radial envelope and open-chain template or reduction. Sampled limits apply · [curve extensions](../tests/integration/test_curve_extensions.py) |
| C033 | Review | Virtual curve | Limited | Developed fillet, virtual sharp and centerline, slope levels, radial envelope and open-chain template or reduction. Sampled limits apply · [curve extensions](../tests/integration/test_curve_extensions.py) |

## Surface

| ID | Stage | Command | Evidence | Scope and checks |
| --- | --- | --- | --- | --- |
| S011 | M2 | Swept | Limited | [Ordered sections and guides](guides/SWEEP-OPTIONS.md) with seam alignment, limits, mesh and T17 workflows. Crossing restrictions apply · [surfaces](../tests/modeling/test_surfaces.py), [sweep options](../tests/sweep_options) |
| S031 | M2 | Sweep Along Guide | Exercised | Sweeps with profile laws, path limits, bent guide, tube wall and rejected tight radius · [surfaces](../tests/modeling/test_surfaces.py), [part workflow](../tests/integration/test_part_workflow.py), [sweep options](../tests/sweep_options) |
| S034 | M2 | Tube from path | Exercised | Sweeps with profile laws, path limits, bent guide, tube wall and rejected tight radius · [surfaces](../tests/modeling/test_surfaces.py), [part workflow](../tests/integration/test_part_workflow.py), [sweep options](../tests/sweep_options) |
| S012 | M2 | Through Curves | Limited | [Ordered sections and guides](guides/SWEEP-OPTIONS.md) with seam alignment, limits, mesh and T17 workflows. Crossing restrictions apply · [surfaces](../tests/modeling/test_surfaces.py), [sweep options](../tests/sweep_options) |
| S013 | M2 | Through Curve Mesh | Limited | [Ordered sections and guides](guides/SWEEP-OPTIONS.md) with seam alignment, limits, mesh and T17 workflows. Crossing restrictions apply · [surfaces](../tests/modeling/test_surfaces.py), [sweep options](../tests/sweep_options) |
| S036 | M2 | Ruled Surface | Limited | Crossings, lofts, polylines and patch grids. Guide and continuity restrictions apply · [surfaces](../tests/modeling/test_surfaces.py) |
| S037 | M2 | N-sided Surface | Limited | Crossings, lofts, polylines and patch grids. Guide and continuity restrictions apply · [surfaces](../tests/modeling/test_surfaces.py) |
| S043 | M2 | Through Points | Limited | Crossings, lofts, polylines and patch grids. Guide and continuity restrictions apply · [surfaces](../tests/modeling/test_surfaces.py) |
| S044 | M2 | From Poles | Limited | Crossings, lofts, polylines and patch grids. Guide and continuity restrictions apply · [surfaces](../tests/modeling/test_surfaces.py) |
| S045 | M2 | Fill Hole | Limited | Crossings, lofts, polylines and patch grids. Guide and continuity restrictions apply · [surfaces](../tests/modeling/test_surfaces.py) |
| S046 | M2 | Bounded Plane | Limited | Crossings, lofts, polylines and patch grids. Guide and continuity restrictions apply · [surfaces](../tests/modeling/test_surfaces.py) |
| S047 | M2 | Patch Openings | Limited | Selected sheet boundaries and pole edits · [derived](../tests/modeling/test_derived.py) |
| S048 | M2 | Four-point surface | Limited | Crossings, lofts, polylines and patch grids. Guide and continuity restrictions apply · [surfaces](../tests/modeling/test_surfaces.py) |
| S049 | M2 | Sheet from faces | Limited | Selected sheet boundaries and pole edits · [derived](../tests/modeling/test_derived.py) |
| S086 | M2 | Extruded sheet | Exercised | Same feature invocation with a sheet result · [kernel](../tests/modeling/test_kernel.py), [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py) |
| S087 | M2 | Revolved sheet | Exercised | Same feature invocation with a sheet result · [kernel](../tests/modeling/test_kernel.py), [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py) |
| S040 | M2 | Bridge Surface | Limited | Compatible boundary sides, selected continuity and degree changes · [transitions](../tests/modeling/test_transitions.py) |
| S041 | M2 | Blend Corner | Limited | Compatible boundary sides, selected continuity and degree changes · [transitions](../tests/modeling/test_transitions.py) |
| S088 | M2 | Continuity constraints | Limited | Compatible boundary sides, selected continuity and degree changes · [transitions](../tests/modeling/test_transitions.py) |
| S016 | M2 | Offset Surface | Limited | Crossings, lofts, polylines and patch grids. Guide and continuity restrictions apply · [surfaces](../tests/modeling/test_surfaces.py) |
| S017 | M2 | Thicken | Limited | Crossings, lofts, polylines and patch grids. Guide and continuity restrictions apply · [surfaces](../tests/modeling/test_surfaces.py) |
| S055 | M2 | Extend Surface | Limited | Compatible boundary sides, selected continuity and degree changes · [transitions](../tests/modeling/test_transitions.py) |
| S021 | M2 | Trim Sheet | Limited | Crossings, lofts, polylines and patch grids. Guide and continuity restrictions apply · [surfaces](../tests/modeling/test_surfaces.py) |
| S022 | M2 | Extend Sheet | Limited | Selected sheet boundaries and pole edits · [derived](../tests/modeling/test_derived.py) |
| S023 | M2 | Trim and Extend | Limited | Compatible boundary sides, selected continuity and degree changes · [transitions](../tests/modeling/test_transitions.py) |
| S024 | M2 | Sew | Limited | Crossings, lofts, polylines and patch grids. Guide and continuity restrictions apply · [surfaces](../tests/modeling/test_surfaces.py) |
| S065 | M2 | Untrim | Limited | Selected sheet boundaries and pole edits · [derived](../tests/modeling/test_derived.py) |
| S066 | M2 | Delete Edge | Limited | Selected sheet boundaries and pole edits · [derived](../tests/modeling/test_derived.py) |
| S068 | M2 | Patch | Limited | Selected sheet boundaries and pole edits · [derived](../tests/modeling/test_derived.py) |
| S069 | M2 | Unsew | Limited | Crossings, lofts, polylines and patch grids. Guide and continuity restrictions apply · [surfaces](../tests/modeling/test_surfaces.py) |
| S025 | M2 | Edit surface poles | Limited | Selected sheet boundaries and pole edits · [derived](../tests/modeling/test_derived.py) |
| S027 | M2 | Match Edge | Limited | Compatible boundary sides, selected continuity and degree changes · [transitions](../tests/modeling/test_transitions.py) |
| S074 | M2 | Heal Surface | Limited | Compatible boundary sides, selected continuity and degree changes · [transitions](../tests/modeling/test_transitions.py) |
| S075 | M2 | Reverse Normal | Limited | Crossings, lofts, polylines and patch grids. Guide and continuity restrictions apply · [surfaces](../tests/modeling/test_surfaces.py) |
| S076 | M2 | Change UV direction | Limited | Selected sheet boundaries and pole edits · [derived](../tests/modeling/test_derived.py) |
| S030 | Extended | Styled Sweep | Limited | Selected sweep shapes, translated envelopes, compatible face pairs, regular patches and sampled fitting · [advanced](../tests/modeling/test_advanced.py), [sweep options](../tests/sweep_options) |
| S032 | Extended | Variational Sweep | Limited | Selected sweep shapes, translated envelopes, compatible face pairs, regular patches and sampled fitting · [advanced](../tests/modeling/test_advanced.py), [sweep options](../tests/sweep_options) |
| S033 | Extended | Section Surface | Limited | Selected sweep shapes, translated envelopes, compatible face pairs, regular patches and sampled fitting · [advanced](../tests/modeling/test_advanced.py), [sweep options](../tests/sweep_options) |
| S035 | Extended | Swept Volume | Limited | Selected sweep shapes, translated envelopes, compatible face pairs, regular patches and sampled fitting · [advanced](../tests/modeling/test_advanced.py), [sweep options](../tests/sweep_options) |
| S018 | Extended | Studio Surface | Limited | Single-edge sections, supported boundary continuity, controlled local and global form. Sampled development strain · [forming](../tests/forming) |
| S050 | Extended | Ribbon Surface | Limited | Compatible boundary sides, selected continuity and degree changes · [transitions](../tests/modeling/test_transitions.py) |
| S051 | Extended | Rapid surfacing | Limited | Bounded scans, surface fitting and mesh sampling. Repair checks closure before conversion. One rectangular cage and square-strut lattice · [faceted](../tests/faceted) |
| S052 | Extended | Fit Surface | Limited | Selected sweep shapes, translated envelopes, compatible face pairs, regular patches and sampled fitting · [advanced](../tests/modeling/test_advanced.py), [sweep options](../tests/sweep_options) |
| S038 | Extended | Advanced face blend | Limited | Single-edge sections, supported boundary continuity, controlled local and global form. Sampled development strain · [forming](../tests/forming) |
| S039 | Extended | Styled Blend | Limited | Single-edge sections, supported boundary continuity, controlled local and global form. Sampled development strain · [forming](../tests/forming) |
| S042 | Extended | Styled Corner | Limited | Single-edge sections, supported boundary continuity, controlled local and global form. Sampled development strain · [forming](../tests/forming) |
| S019 | Extended | Law Extension | Limited | Compatible boundary sides, selected continuity and degree changes · [transitions](../tests/modeling/test_transitions.py) |
| S053 | Extended | Variable offset surface | Limited | Selected sweep shapes, translated envelopes, compatible face pairs, regular patches and sampled fitting · [advanced](../tests/modeling/test_advanced.py), [sweep options](../tests/sweep_options) |
| S054 | Extended | Variable offset face | Limited | Selected sweep shapes, translated envelopes, compatible face pairs, regular patches and sampled fitting · [advanced](../tests/modeling/test_advanced.py), [sweep options](../tests/sweep_options) |
| S056 | Extended | Surface flange | Limited | Compatible boundary sides, selected continuity and degree changes · [transitions](../tests/modeling/test_transitions.py) |
| S057 | Extended | Mid Surface | Limited | Selected sweep shapes, translated envelopes, compatible face pairs, regular patches and sampled fitting · [advanced](../tests/modeling/test_advanced.py), [sweep options](../tests/sweep_options) |
| S058 | Extended | User-defined mid surface | Limited | Selected sweep shapes, translated envelopes, compatible face pairs, regular patches and sampled fitting · [advanced](../tests/modeling/test_advanced.py), [sweep options](../tests/sweep_options) |
| S060 | Extended | Bisector Surface | Limited | Selected sweep shapes, translated envelopes, compatible face pairs, regular patches and sampled fitting · [advanced](../tests/modeling/test_advanced.py), [sweep options](../tests/sweep_options) |
| S064 | Extended | Snip Surface | Limited | Single-edge sections, supported boundary continuity, controlled local and global form. Sampled development strain · [forming](../tests/forming) |
| S070 | Extended | Quilt | Limited | Single-edge sections, supported boundary continuity, controlled local and global form. Sampled development strain · [forming](../tests/forming) |
| S026 | Extended | Interactive forming | Limited | Single-edge sections, supported boundary continuity, controlled local and global form. Sampled development strain · [forming](../tests/forming) |
| S028 | Extended | Edge Symmetry | Limited | Single-edge sections, supported boundary continuity, controlled local and global form. Sampled development strain · [forming](../tests/forming) |
| S029 | Extended | Subdivision shape | Limited | Bounded scans, surface fitting and mesh sampling. Repair checks closure before conversion. One rectangular cage and square-strut lattice · [faceted](../tests/faceted) |
| S071 | Extended | Overcrown | Limited | Single-edge sections, supported boundary continuity, controlled local and global form. Sampled development strain · [forming](../tests/forming) |
| S072 | Extended | Global deformation | Limited | Single-edge sections, supported boundary continuity, controlled local and global form. Sampled development strain · [forming](../tests/forming) |
| S073 | Extended | Flattening and forming | Limited | Single-edge sections, supported boundary continuity, controlled local and global form. Sampled development strain · [forming](../tests/forming) |
| S077 | Extended | Enlarge Surface | Limited | Selected sweep shapes, translated envelopes, compatible face pairs, regular patches and sampled fitting · [advanced](../tests/modeling/test_advanced.py), [sweep options](../tests/sweep_options) |
| S078 | Extended | Untrim and extend | Limited | Selected sweep shapes, translated envelopes, compatible face pairs, regular patches and sampled fitting · [advanced](../tests/modeling/test_advanced.py), [sweep options](../tests/sweep_options) |
| S079 | Extended | Edit boundary | Limited | Single-edge sections, supported boundary continuity, controlled local and global form. Sampled development strain · [forming](../tests/forming) |
| S080 | Extended | Change edge | Limited | Single-edge sections, supported boundary continuity, controlled local and global form. Sampled development strain · [forming](../tests/forming) |
| S081 | Extended | Split into patches | Limited | Compatible boundary sides, selected continuity and degree changes · [transitions](../tests/modeling/test_transitions.py) |
| S082 | Extended | Regularize poles | Limited | Selected sweep shapes, translated envelopes, compatible face pairs, regular patches and sampled fitting · [advanced](../tests/modeling/test_advanced.py), [sweep options](../tests/sweep_options) |
| S083 | Extended | Refit Face | Limited | Selected sweep shapes, translated envelopes, compatible face pairs, regular patches and sampled fitting · [advanced](../tests/modeling/test_advanced.py), [sweep options](../tests/sweep_options) |
| S084 | Extended | Change degree | Limited | Compatible boundary sides, selected continuity and degree changes · [transitions](../tests/modeling/test_transitions.py) |
| S085 | Extended | Change stiffness | Limited | Selected sweep shapes, translated envelopes, compatible face pairs, regular patches and sampled fitting · [advanced](../tests/modeling/test_advanced.py), [sweep options](../tests/sweep_options) |
| S059 | Review | Legacy mid surface | Limited | [Combine sheets, Mid Surface and Trim and Extend](guides/SURFACE-OPTIONS.md). Legacy entry points share supported constructions. No legacy file conversion · [surface options](../tests/surface_options) |
| S020 | Review | Combine surfaces | Limited | [Combine sheets, Mid Surface and Trim and Extend](guides/SURFACE-OPTIONS.md). Legacy entry points share supported constructions. No legacy file conversion · [surface options](../tests/surface_options) |
| S062 | Review | Alternate trim and extend | Limited | [Combine sheets, Mid Surface and Trim and Extend](guides/SURFACE-OPTIONS.md). Legacy entry points share supported constructions. No legacy file conversion · [surface options](../tests/surface_options) |

## Assembly

| ID | Stage | Command | Evidence | Scope and checks |
| --- | --- | --- | --- | --- |
| A000 | M1 | Create assembly | Exercised | Shared work target, inserted designs and embedded products · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [part workflow](../tests/integration/test_part_workflow.py) |
| A002 | M1 | Add Component | Exercised | Shared work target, inserted designs and embedded products · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [part workflow](../tests/integration/test_part_workflow.py) |
| A003 | M1 | New component in place | Exercised | Shared work target, inserted designs and embedded products · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [part workflow](../tests/integration/test_part_workflow.py) |
| A042 | M1 | Work on displayed assembly | Exercised | Shared work target, inserted designs and embedded products · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [part workflow](../tests/integration/test_part_workflow.py) |
| A096 | M1 | Make Work Part | Exercised | Shared work target, inserted designs and embedded products · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [part workflow](../tests/integration/test_part_workflow.py) |
| A006 | M1 | Fix and unfix | Exercised | [Move about a pivot](guides/ASSEMBLY-EDITS.md), [seat shafts from STEP](guides/SEAT-COMPONENTS.md), constrained movement, residual freedom and invalid requests · [assembly ui](../tests/test_assembly_ui.py), [guide](../tests/integration/test_guide.py), [mate options](../tests/mate_options), [pivot](../tests/accept_moves/test_pivot.py), [path ui](../tests/accept_moves/test_path_ui.py), [travel](../tests/accept_moves/test_travel.py) |
| A008 | M1 | Touch | Exercised | [Move about a pivot](guides/ASSEMBLY-EDITS.md), [seat shafts from STEP](guides/SEAT-COMPONENTS.md), constrained movement, residual freedom and invalid requests · [assembly ui](../tests/test_assembly_ui.py), [guide](../tests/integration/test_guide.py), [mate options](../tests/mate_options), [pivot](../tests/accept_moves/test_pivot.py), [path ui](../tests/accept_moves/test_path_ui.py), [travel](../tests/accept_moves/test_travel.py) |
| A009 | M1 | Align | Exercised | [Move about a pivot](guides/ASSEMBLY-EDITS.md), [seat shafts from STEP](guides/SEAT-COMPONENTS.md), constrained movement, residual freedom and invalid requests · [assembly ui](../tests/test_assembly_ui.py), [guide](../tests/integration/test_guide.py), [mate options](../tests/mate_options), [pivot](../tests/accept_moves/test_pivot.py), [path ui](../tests/accept_moves/test_path_ui.py), [travel](../tests/accept_moves/test_travel.py) |
| A012 | M1 | Concentric or coaxial | Exercised | [Move about a pivot](guides/ASSEMBLY-EDITS.md), [seat shafts from STEP](guides/SEAT-COMPONENTS.md), constrained movement, residual freedom and invalid requests · [assembly ui](../tests/test_assembly_ui.py), [guide](../tests/integration/test_guide.py), [mate options](../tests/mate_options), [pivot](../tests/accept_moves/test_pivot.py), [path ui](../tests/accept_moves/test_path_ui.py), [travel](../tests/accept_moves/test_travel.py) |
| A013 | M1 | Rotation lock | Exercised | [Move about a pivot](guides/ASSEMBLY-EDITS.md), [seat shafts from STEP](guides/SEAT-COMPONENTS.md), constrained movement, residual freedom and invalid requests · [assembly ui](../tests/test_assembly_ui.py), [guide](../tests/integration/test_guide.py), [mate options](../tests/mate_options), [pivot](../tests/accept_moves/test_pivot.py), [path ui](../tests/accept_moves/test_path_ui.py), [travel](../tests/accept_moves/test_travel.py) |
| A019 | M1 | Move Component | Exercised | [Move about a pivot](guides/ASSEMBLY-EDITS.md), [seat shafts from STEP](guides/SEAT-COMPONENTS.md), constrained movement, residual freedom and invalid requests · [assembly ui](../tests/test_assembly_ui.py), [guide](../tests/integration/test_guide.py), [mate options](../tests/mate_options), [pivot](../tests/accept_moves/test_pivot.py), [path ui](../tests/accept_moves/test_path_ui.py), [travel](../tests/accept_moves/test_travel.py) |
| A025 | M1 | Show degrees of freedom | Exercised | [Move about a pivot](guides/ASSEMBLY-EDITS.md), [seat shafts from STEP](guides/SEAT-COMPONENTS.md), constrained movement, residual freedom and invalid requests · [assembly ui](../tests/test_assembly_ui.py), [guide](../tests/integration/test_guide.py), [mate options](../tests/mate_options), [pivot](../tests/accept_moves/test_pivot.py), [path ui](../tests/accept_moves/test_path_ui.py), [travel](../tests/accept_moves/test_travel.py) |
| A031 | M1 | Mirror Assembly | Exercised | Shared, linked and independent opposite hands, including a nested product · [structure](../tests/integration/test_structure.py), [guide](../tests/integration/test_guide.py), [mirror options](../tests/mirror_options) |
| A004 | M3 | New parent | Limited | Displayed context, grouping and reparenting. External references can prevent a move · [structure](../tests/integration/test_structure.py), [restructure](../tests/restructure) |
| A097 | M3 | Make Displayed Part | Limited | Displayed context, grouping and reparenting. External references can prevent a move · [structure](../tests/integration/test_structure.py), [restructure](../tests/restructure) |
| A098 | M3 | Remove occurrence | Exercised | Nested removal with explicit shared-parent and constraint decisions. Undo restores the graph · [assembly ui](../tests/test_assembly_ui.py), [guide](../tests/integration/test_guide.py), [restructure](../tests/restructure) |
| A099 | M3 | Reparent between assemblies | Limited | Displayed context, grouping and reparenting. External references can prevent a move · [structure](../tests/integration/test_structure.py), [restructure](../tests/restructure) |
| A007 | M3 | Auto Align | Exercised | Center, bond, align, constraint reuse, support matching and point or CSYS placement · [mates](../tests/integration/test_mates.py), [mate options](../tests/mate_options) |
| A010 | M3 | Parallel | Limited | Directed solve with seeded numerical closure of cyclic mate groups. Local solutions depend on the starting pose · [assembly ui](../tests/test_assembly_ui.py), [guide](../tests/integration/test_guide.py), [mates](../tests/integration/test_mates.py), [loops](../tests/loops), [mate options](../tests/mate_options) |
| A011 | M3 | Perpendicular | Limited | Directed solve with seeded numerical closure of cyclic mate groups. Local solutions depend on the starting pose · [assembly ui](../tests/test_assembly_ui.py), [guide](../tests/integration/test_guide.py), [mates](../tests/integration/test_mates.py), [loops](../tests/loops), [mate options](../tests/mate_options) |
| A014 | M3 | Distance | Limited | Directed solve with seeded numerical closure of cyclic mate groups. Local solutions depend on the starting pose · [assembly ui](../tests/test_assembly_ui.py), [guide](../tests/integration/test_guide.py), [mates](../tests/integration/test_mates.py), [loops](../tests/loops), [mate options](../tests/mate_options) |
| A015 | M3 | Angle | Limited | Directed solve with seeded numerical closure of cyclic mate groups. Local solutions depend on the starting pose · [assembly ui](../tests/test_assembly_ui.py), [guide](../tests/integration/test_guide.py), [mates](../tests/integration/test_mates.py), [loops](../tests/loops), [mate options](../tests/mate_options) |
| A016 | M3 | Bond | Exercised | Center, bond, align, constraint reuse, support matching and point or CSYS placement · [mates](../tests/integration/test_mates.py), [mate options](../tests/mate_options) |
| A017 | M3 | Center | Exercised | Center, bond, align, constraint reuse, support matching and point or CSYS placement · [mates](../tests/integration/test_mates.py), [mate options](../tests/mate_options) |
| A021 | M3 | Edit assembly constraints | Limited | Directed solve with seeded numerical closure of cyclic mate groups. Local solutions depend on the starting pose · [assembly ui](../tests/test_assembly_ui.py), [guide](../tests/integration/test_guide.py), [mates](../tests/integration/test_mates.py), [loops](../tests/loops), [mate options](../tests/mate_options) |
| A026 | M3 | Show related constraints | Exercised | Center, bond, align, constraint reuse, support matching and point or CSYS placement · [mates](../tests/integration/test_mates.py), [mate options](../tests/mate_options) |
| A027 | M3 | Remember constraints | Exercised | Center, bond, align, constraint reuse, support matching and point or CSYS placement · [mates](../tests/integration/test_mates.py), [mate options](../tests/mate_options) |
| A100 | M3 | Constraint diagnostics | Limited | Directed solve with seeded numerical closure of cyclic mate groups. Local solutions depend on the starting pose · [assembly ui](../tests/test_assembly_ui.py), [guide](../tests/integration/test_guide.py), [mates](../tests/integration/test_mates.py), [loops](../tests/loops), [mate options](../tests/mate_options) |
| A101 | M3 | Move by points or CSYS | Exercised | Center, bond, align, constraint reuse, support matching and point or CSYS placement · [mates](../tests/integration/test_mates.py), [mate options](../tests/mate_options) |
| A102 | M3 | Move or copy a group | Limited | Displayed context, grouping and reparenting. External references can prevent a move · [structure](../tests/integration/test_structure.py), [restructure](../tests/restructure) |
| A024 | M3 | Arrangements | Exercised | Feature-driven hole layouts, stable component identities, [arrangements and suppression](guides/ASSEMBLY-EDITS.md) · [configuration](../tests/configuration), [component arrays](../tests/component_arrays), [arrangement values](../tests/accept_moves/test_arrangement_values.py) |
| A030 | M3 | Component Pattern | Exercised | Feature-driven hole layouts, stable component identities, [arrangements and suppression](guides/ASSEMBLY-EDITS.md) · [configuration](../tests/configuration), [component arrays](../tests/component_arrays), [arrangement values](../tests/accept_moves/test_arrangement_values.py) |
| A032 | M3 | Make Unique | Exercised | Independent definition, expressions and rekeyed references · [guide](../tests/integration/test_guide.py), [configuration](../tests/configuration) |
| A034 | M3 | Replace Component | Limited | [Replace with reference review](guides/ASSEMBLY-EDITS.md), individual constraint handling, approved pose changes and named sets · [replace](../tests/accept_moves/test_replace.py), [external](../tests/accept_moves/test_external.py), [mates](../tests/integration/test_mates.py) |
| A036 | M3 | Component array | Exercised | Feature-driven hole layouts, stable component identities, [arrangements and suppression](guides/ASSEMBLY-EDITS.md) · [configuration](../tests/configuration), [component arrays](../tests/component_arrays), [arrangement values](../tests/accept_moves/test_arrangement_values.py) |
| A037 | M3 | Edit array properties | Exercised | Feature-driven hole layouts, stable component identities, [arrangements and suppression](guides/ASSEMBLY-EDITS.md) · [configuration](../tests/configuration), [component arrays](../tests/component_arrays), [arrangement values](../tests/accept_moves/test_arrangement_values.py) |
| A038 | M3 | Reflect component | Exercised | Shared, linked and independent opposite hands, including a nested product · [structure](../tests/integration/test_structure.py), [guide](../tests/integration/test_guide.py), [mirror options](../tests/mirror_options) |
| A039 | M3 | Edit suppression rule | Exercised | Feature-driven hole layouts, stable component identities, [arrangements and suppression](guides/ASSEMBLY-EDITS.md) · [configuration](../tests/configuration), [component arrays](../tests/component_arrays), [arrangement values](../tests/accept_moves/test_arrangement_values.py) |
| A040 | M3 | Suppress component | Exercised | Feature-driven hole layouts, stable component identities, [arrangements and suppression](guides/ASSEMBLY-EDITS.md) · [configuration](../tests/configuration), [component arrays](../tests/component_arrays), [arrangement values](../tests/accept_moves/test_arrangement_values.py) |
| A041 | M3 | Unsuppress component | Exercised | Feature-driven hole layouts, stable component identities, [arrangements and suppression](guides/ASSEMBLY-EDITS.md) · [configuration](../tests/configuration), [component arrays](../tests/component_arrays), [arrangement values](../tests/accept_moves/test_arrangement_values.py) |
| A103 | M3 | Linked and independent hands | Exercised | Shared, linked and independent opposite hands, including a nested product · [structure](../tests/integration/test_structure.py), [guide](../tests/integration/test_guide.py), [mirror options](../tests/mirror_options) |
| A104 | M3 | Mirror subassembly | Exercised | Shared, linked and independent opposite hands, including a nested product · [structure](../tests/integration/test_structure.py), [guide](../tests/integration/test_guide.py), [mirror options](../tests/mirror_options) |
| A043 | M3 | Manage reference sets | Exercised | Reference sets, layers, occurrence visibility and comparison · [display](../tests/display) |
| A045 | M3 | Isolate components | Exercised | Reference sets, layers, occurrence visibility and comparison · [display](../tests/display) |
| A046 | M3 | Assign reference set | Exercised | Reference sets, layers, occurrence visibility and comparison · [display](../tests/display) |
| A047 | M3 | Find component | Exercised | Reference sets, layers, occurrence visibility and comparison · [display](../tests/display) |
| A048 | M3 | Hide in view | Exercised | Reference sets, layers, occurrence visibility and comparison · [display](../tests/display) |
| A049 | M3 | Show in view | Exercised | Reference sets, layers, occurrence visibility and comparison · [display](../tests/display) |
| A105 | M3 | Load and unload components | Limited | Session unload releases unshared bodies and resolves exact data on demand · [loading](../tests/integration/test_loading.py) |
| A106 | M3 | Parts list and quantities | Exercised | Nested shared product quantities · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py) |
| A055 | M3 | Geometry linker | Limited | Explicit source paths, named interfaces, relinking and loop rejection · [links](../tests/integration/test_links.py), [insert](../tests/packaging/test_insert.py) |
| A056 | M3 | Association manager | Limited | Explicit source paths, named interfaces, relinking and loop rejection · [links](../tests/integration/test_links.py), [insert](../tests/packaging/test_insert.py) |
| A057 | M3 | Interface linker | Limited | Explicit source paths, named interfaces, relinking and loop rejection · [links](../tests/integration/test_links.py), [insert](../tests/packaging/test_insert.py) |
| A058 | M3 | Product interface | Limited | Explicit source paths, named interfaces, relinking and loop rejection · [links](../tests/integration/test_links.py), [insert](../tests/packaging/test_insert.py) |
| A062 | M3 | Relink | Limited | Explicit source paths, named interfaces, relinking and loop rejection · [links](../tests/integration/test_links.py), [insert](../tests/packaging/test_insert.py) |
| A064 | M3 | Synchronize links | Limited | Explicit source paths, named interfaces, relinking and loop rejection · [links](../tests/integration/test_links.py), [insert](../tests/packaging/test_insert.py) |
| A069 | M3 | New clearance study | Limited | Static interference, minimum gap, exclusions, CSV and saved review selections · [studies](../tests/studies) |
| A070 | M3 | Manage clearance studies | Limited | Static interference, minimum gap, exclusions, CSV and saved review selections · [studies](../tests/studies) |
| A071 | M3 | Interference and clearance | Limited | Static interference, minimum gap, exclusions, CSV and saved review selections · [studies](../tests/studies) |
| A072 | M3 | Report interference pairs | Limited | Static interference, minimum gap, exclusions, CSV and saved review selections · [studies](../tests/studies) |
| A076 | M3 | Export clearance report | Limited | Static interference, minimum gap, exclusions, CSV and saved review selections · [studies](../tests/studies) |
| A078 | M3 | Study summary | Limited | Static interference, minimum gap, exclusions, CSV and saved review selections · [studies](../tests/studies) |
| A001 | Extended | Insert product | Limited | Embedded products, synthetic library parts and guarded family edits · [parts](../tests/parts) |
| A028 | Extended | Shape component | Limited | Embedded products, synthetic library parts and guarded family edits · [parts](../tests/parts) |
| A029 | Extended | Placeholder component | Limited | Embedded products, synthetic library parts and guarded family edits · [parts](../tests/parts) |
| A018 | Extended | Fit constraint | Limited | Fit checks supported coaxial cylinders and cones. Search settings filter potential pairs · [fit](../tests/deformable/test_fit.py), [panel](../tests/deformable/test_panel.py), [mate options](../tests/mate_options) |
| A023 | Extended | Relation search settings | Limited | Fit checks supported coaxial cylinders and cones. Search settings filter potential pairs · [fit](../tests/deformable/test_fit.py), [panel](../tests/deformable/test_panel.py), [mate options](../tests/mate_options) |
| A033 | Extended | Part family update | Limited | Embedded products, synthetic library parts and guarded family edits · [parts](../tests/parts) |
| A035 | Extended | Deformable component | Limited | Nominal definition with occurrence-specific installed geometry. Equal variants share STEP products · [deform](../tests/deformable/test_deform.py) |
| A044 | Extended | Compare assembly trees | Exercised | Reference sets, layers, occurrence visibility and comparison · [display](../tests/display) |
| A050 | Extended | Add context | Limited | View-only envelopes and exterior skins. Exact underlying geometry remains available · [representations](../tests/representations) |
| A051 | Extended | Isolate in another view | Limited | View-only envelopes and exterior skins. Exact underlying geometry remains available · [representations](../tests/representations) |
| A052 | Extended | Save context | Limited | View-only envelopes and exterior skins. Exact underlying geometry remains available · [representations](../tests/representations) |
| A053 | Extended | Restore context | Limited | View-only envelopes and exterior skins. Exact underlying geometry remains available · [representations](../tests/representations) |
| A059 | Extended | Interpart navigator | Limited | Explicit source paths, named interfaces, relinking and loop rejection · [links](../tests/integration/test_links.py), [insert](../tests/packaging/test_insert.py) |
| A060 | Extended | Dependency graph | Limited | Explicit source paths, named interfaces, relinking and loop rejection · [links](../tests/integration/test_links.py), [insert](../tests/packaging/test_insert.py) |
| A061 | Extended | Load link data | Limited | Session unload releases unshared bodies and resolves exact data on demand · [loading](../tests/integration/test_loading.py) |
| A063 | Extended | Link 3D annotations | Limited | Model-space annotations, datum references, dimension checks and view filters. No drawing or conformance claim · [annotations3d](../tests/annotations3d) |
| A065 | Extended | Simplify assembly | Limited | View-only envelopes and exterior skins. Exact underlying geometry remains available · [representations](../tests/representations) |
| A066 | Extended | Wrapped envelope | Limited | View-only envelopes and exterior skins. Exact underlying geometry remains available · [representations](../tests/representations) |
| A067 | Extended | Exterior representation | Limited | View-only envelopes and exterior skins. Exact underlying geometry remains available · [representations](../tests/representations) |
| A068 | Extended | Manage representations | Limited | View-only envelopes and exterior skins. Exact underlying geometry remains available · [representations](../tests/representations) |
| A073 | Extended | Clearance connection lines | Limited | Static interference, minimum gap, exclusions, CSV and saved review selections · [studies](../tests/studies) |
| A074 | Extended | Store review context | Limited | Static interference, minimum gap, exclusions, CSV and saved review selections · [studies](../tests/studies) |
| A075 | Extended | Restore review context | Limited | Static interference, minimum gap, exclusions, CSV and saved review selections · [studies](../tests/studies) |
| A077 | Extended | Bookmark a clash | Limited | Static interference, minimum gap, exclusions, CSV and saved review selections · [studies](../tests/studies) |
| A091 | Extended | Select clearance study | Limited | Static interference, minimum gap, exclusions, CSV and saved review selections · [studies](../tests/studies) |
| A092 | Extended | Study properties | Limited | Static interference, minimum gap, exclusions, CSV and saved review selections · [studies](../tests/studies) |
| A093 | Extended | Batch clearance | Limited | Static interference, minimum gap, exclusions, CSV and saved review selections · [studies](../tests/studies) |
| A094 | Extended | Delete clearance study | Limited | Static interference, minimum gap, exclusions, CSV and saved review selections · [studies](../tests/studies) |
| A095 | Extended | Duplicate clearance study | Limited | Static interference, minimum gap, exclusions, CSV and saved review selections · [studies](../tests/studies) |
| A081 | Extended | Exploded views | Limited | Exploded sequences, [Play Motion](guides/LINEAR-STAGE.md#play-motion), [linear stage](guides/LINEAR-STAGE.md), scalar joint and coupler drives · [motion](../tests/motion), [loops](../tests/loops) |
| A082 | Extended | Assembly sequence | Limited | Exploded sequences, [Play Motion](guides/LINEAR-STAGE.md#play-motion), [linear stage](guides/LINEAR-STAGE.md), scalar joint and coupler drives · [motion](../tests/motion), [loops](../tests/loops) |
| A083 | Extended | Rule-based assembly | Limited | Exploded sequences, [Play Motion](guides/LINEAR-STAGE.md#play-motion), [linear stage](guides/LINEAR-STAGE.md), scalar joint and coupler drives · [motion](../tests/motion), [loops](../tests/loops) |
| A084 | Extended | Hinge joint | Limited | Exploded sequences, [Play Motion](guides/LINEAR-STAGE.md#play-motion), [linear stage](guides/LINEAR-STAGE.md), scalar joint and coupler drives · [motion](../tests/motion), [loops](../tests/loops) |
| A085 | Extended | Slider joint | Limited | Exploded sequences, [Play Motion](guides/LINEAR-STAGE.md#play-motion), [linear stage](guides/LINEAR-STAGE.md), scalar joint and coupler drives · [motion](../tests/motion), [loops](../tests/loops) |
| A086 | Extended | Cylindrical joint | Limited | Exploded sequences, [Play Motion](guides/LINEAR-STAGE.md#play-motion), [linear stage](guides/LINEAR-STAGE.md), scalar joint and coupler drives · [motion](../tests/motion), [loops](../tests/loops) |
| A087 | Extended | Ball joint | Limited | Exploded sequences, [Play Motion](guides/LINEAR-STAGE.md#play-motion), [linear stage](guides/LINEAR-STAGE.md), scalar joint and coupler drives · [motion](../tests/motion), [loops](../tests/loops) |
| A088 | Extended | Gear coupler | Limited | Exploded sequences, [Play Motion](guides/LINEAR-STAGE.md#play-motion), [linear stage](guides/LINEAR-STAGE.md), scalar joint and coupler drives · [motion](../tests/motion), [loops](../tests/loops) |
| A089 | Extended | Rack and pinion | Limited | Exploded sequences, [Play Motion](guides/LINEAR-STAGE.md#play-motion), [linear stage](guides/LINEAR-STAGE.md), scalar joint and coupler drives · [motion](../tests/motion), [loops](../tests/loops) |
| A090 | Extended | Cable coupler | Limited | Exploded sequences, [Play Motion](guides/LINEAR-STAGE.md#play-motion), [linear stage](guides/LINEAR-STAGE.md), scalar joint and coupler drives · [motion](../tests/motion), [loops](../tests/loops) |
| A005 | Review | Digital mock-up workset | Limited | Work contexts, transient labels, constrained drag and review state. Sampled obstruction checks can miss contact between samples · [assembly review](../tests/assembly_review), [studies](../tests/studies), [travel](../tests/accept_moves/test_travel.py) |
| A020 | Review | Alternate motion tool | Limited | Work contexts, transient labels, constrained drag and review state. Sampled obstruction checks can miss contact between samples · [assembly review](../tests/assembly_review), [studies](../tests/studies), [travel](../tests/accept_moves/test_travel.py) |
| A022 | Review | Component labeling | Limited | Work contexts, transient labels, constrained drag and review state. Sampled obstruction checks can miss contact between samples · [assembly review](../tests/assembly_review), [studies](../tests/studies), [travel](../tests/accept_moves/test_travel.py) |
| A054 | Review | Component outline | Limited | View-only envelopes and exterior skins. Exact underlying geometry remains available · [representations](../tests/representations) |
| A079 | Review | Refresh review graphics | Limited | Work contexts, transient labels, constrained drag and review state. Sampled obstruction checks can miss contact between samples · [assembly review](../tests/assembly_review), [studies](../tests/studies), [travel](../tests/accept_moves/test_travel.py) |
| A080 | Review | Reset study review flags | Limited | Work contexts, transient labels, constrained drag and review state. Sampled obstruction checks can miss contact between samples · [assembly review](../tests/assembly_review), [studies](../tests/studies), [travel](../tests/accept_moves/test_travel.py) |

## Workspace

| ID | Stage | Command | Evidence | Scope and checks |
| --- | --- | --- | --- | --- |
| H001 | M0 | Command Finder | G4 | [Datum prerequisite and T00](M0.md) |
| H002 | M0 | Part Navigator | G4 | [Datum prerequisite and T00](M0.md) |
| H003 | M0 | Intent selection | G4 | [Datum prerequisite and T00](M0.md) |
| H004 | M0 | Quick pick | G4 | [Datum prerequisite and T00](M0.md) |
| H005 | M0 | Preview and confirmation | G4 | [Datum prerequisite and T00](M0.md) |
| H006 | M0 | Undo and redo | G4 | [Datum prerequisite and T00](M0.md) |
| H007 | M0 | Ribbon continuity | G4 | [Datum prerequisite and T00](M0.md) |
| H008 | M0 | Units and expressions | G4 | [Datum prerequisite and T00](M0.md) |
| H009 | M1 | Selection rules | Limited | Picking and navigator operations across tabs · [part workflow](../tests/integration/test_part_workflow.py), [workspace](../tests/test_workspace.py), [ribbon](../tests/integration/test_ribbon.py), [commands](../tests/integration/test_commands.py), [navigation](../tests/integration/test_navigation.py) |
| H010 | M1 | Assembly Navigator | Limited | Picking and navigator operations across tabs · [part workflow](../tests/integration/test_part_workflow.py), [workspace](../tests/test_workspace.py), [ribbon](../tests/integration/test_ribbon.py), [commands](../tests/integration/test_commands.py), [navigation](../tests/integration/test_navigation.py) |
| H011 | M2 | Context shortcuts | Limited | Picking and navigator operations across tabs · [part workflow](../tests/integration/test_part_workflow.py), [workspace](../tests/test_workspace.py), [ribbon](../tests/integration/test_ribbon.py), [commands](../tests/integration/test_commands.py), [navigation](../tests/integration/test_navigation.py) |
| H012 | M2 | Favorites and customization | Exercised | Profile-local shortcut persistence and conflict handling · [favorites](../tests/integration/test_favorites.py) |
| H013 | M2 | Feature properties | Exercised | Properties and editable metadata · [library](../tests/library), [history edits](../tests/history_edits) |

## Sketch

| ID | Stage | Command | Evidence | Scope and checks |
| --- | --- | --- | --- | --- |
| K001 | M1 | Create Sketch | Exercised | Standalone and nested input, orientation and cancellation · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [sketch ui](../tests/test_sketch_ui.py) |
| K002 | M1 | Section inside a feature | Exercised | Standalone and nested input, orientation and cancellation · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [sketch ui](../tests/test_sketch_ui.py) |
| K003 | M1 | Sketch orientation | Exercised | Standalone and nested input, orientation and cancellation · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [sketch ui](../tests/test_sketch_ui.py) |
| K004 | M1 | Finish or cancel | Exercised | Standalone and nested input, orientation and cancellation · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [sketch ui](../tests/test_sketch_ui.py) |
| K008 | M1 | Profile and line | Exercised | Standalone and nested input, orientation and cancellation · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [sketch ui](../tests/test_sketch_ui.py) |
| K009 | M1 | Rectangle | Exercised | Standalone and nested input, orientation and cancellation · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [sketch ui](../tests/test_sketch_ui.py) |
| K010 | M1 | Circle | Exercised | Standalone and nested input, orientation and cancellation · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [sketch ui](../tests/test_sketch_ui.py) |
| K011 | M1 | Arc | Exercised | Standalone and nested input, orientation and cancellation · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [sketch ui](../tests/test_sketch_ui.py) |
| K014 | M1 | Point and construction geometry | Exercised | Standalone and nested input, orientation and cancellation · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py), [sketch ui](../tests/test_sketch_ui.py) |
| K024 | M1 | Coincident and point on curve | Limited | Numerical solution and local rank. Constraint support depends on the element class · [constraints](../tests/sketching/test_constraints.py), [sketch ui](../tests/test_sketch_ui.py), [sketch workflow](../tests/sketch_workflow) |
| K025 | M1 | Horizontal and vertical | Limited | Numerical solution and local rank. Constraint support depends on the element class · [constraints](../tests/sketching/test_constraints.py), [sketch ui](../tests/test_sketch_ui.py), [sketch workflow](../tests/sketch_workflow) |
| K031 | M1 | Fix and release | Limited | Numerical solution and local rank. Constraint support depends on the element class · [constraints](../tests/sketching/test_constraints.py), [sketch ui](../tests/test_sketch_ui.py), [sketch workflow](../tests/sketch_workflow) |
| K032 | M1 | Driving dimensions | Limited | Numerical solution and local rank. Constraint support depends on the element class · [constraints](../tests/sketching/test_constraints.py), [sketch ui](../tests/test_sketch_ui.py), [sketch workflow](../tests/sketch_workflow) |
| K005 | M2 | Reattach Sketch | Limited | Associative edges, patterns, intersections and supported profile checks · [references](../tests/sketching/test_references.py), [sketch ui](../tests/test_sketch_ui.py) |
| K006 | M2 | Project geometry | Limited | Associative edges, patterns, intersections and supported profile checks · [references](../tests/sketching/test_references.py), [sketch ui](../tests/test_sketch_ui.py) |
| K007 | M2 | Intersection geometry | Limited | Associative edges, patterns, intersections and supported profile checks · [references](../tests/sketching/test_references.py), [sketch ui](../tests/test_sketch_ui.py) |
| K012 | M2 | Ellipse and conic | Limited | Associative edges, patterns, intersections and supported profile checks · [references](../tests/sketching/test_references.py), [sketch ui](../tests/test_sketch_ui.py) |
| K013 | M2 | Sketch spline | Exercised | Numeric geometry and spline control · [sketch ui](../tests/test_sketch_ui.py), [kernel](../tests/modeling/test_kernel.py) |
| K015 | M2 | Slot | Exercised | Numeric geometry and spline control · [sketch ui](../tests/test_sketch_ui.py), [kernel](../tests/modeling/test_kernel.py) |
| K016 | M2 | Polygon | Exercised | Numeric geometry and spline control · [sketch ui](../tests/test_sketch_ui.py), [kernel](../tests/modeling/test_kernel.py) |
| K017 | M2 | Sketch fillet and chamfer | Limited | Associative edges, patterns, intersections and supported profile checks · [references](../tests/sketching/test_references.py), [sketch ui](../tests/test_sketch_ui.py) |
| K018 | M2 | Quick Trim | Limited | Applicable line, arc and profile operations · [modify](../tests/sketching/test_modify.py), [sketch ui](../tests/test_sketch_ui.py) |
| K019 | M2 | Extend and split | Limited | Applicable line, arc and profile operations · [modify](../tests/sketching/test_modify.py), [sketch ui](../tests/test_sketch_ui.py) |
| K020 | M2 | Offset profile | Limited | Applicable line, arc and profile operations · [modify](../tests/sketching/test_modify.py), [sketch ui](../tests/test_sketch_ui.py) |
| K021 | M2 | Mirror sketch geometry | Limited | Associative edges, patterns, intersections and supported profile checks · [references](../tests/sketching/test_references.py), [sketch ui](../tests/test_sketch_ui.py) |
| K022 | M2 | Pattern sketch geometry | Limited | Associative edges, patterns, intersections and supported profile checks · [references](../tests/sketching/test_references.py), [sketch ui](../tests/test_sketch_ui.py) |
| K023 | M2 | Move, rotate and copy | Limited | Applicable line, arc and profile operations · [modify](../tests/sketching/test_modify.py), [sketch ui](../tests/test_sketch_ui.py) |
| K026 | M2 | Parallel and perpendicular | Limited | Numerical solution and local rank. Constraint support depends on the element class · [constraints](../tests/sketching/test_constraints.py), [sketch ui](../tests/test_sketch_ui.py), [sketch workflow](../tests/sketch_workflow) |
| K027 | M2 | Concentric and collinear | Limited | Numerical solution and local rank. Constraint support depends on the element class · [constraints](../tests/sketching/test_constraints.py), [sketch ui](../tests/test_sketch_ui.py), [sketch workflow](../tests/sketch_workflow) |
| K028 | M2 | Equal length and radius | Limited | Numerical solution and local rank. Constraint support depends on the element class · [constraints](../tests/sketching/test_constraints.py), [sketch ui](../tests/test_sketch_ui.py), [sketch workflow](../tests/sketch_workflow) |
| K029 | M2 | Tangent and smooth | Limited | Numerical solution and local rank. Constraint support depends on the element class · [constraints](../tests/sketching/test_constraints.py), [sketch ui](../tests/test_sketch_ui.py), [sketch workflow](../tests/sketch_workflow) |
| K030 | M2 | Symmetry and midpoint | Limited | Numerical solution and local rank. Constraint support depends on the element class · [constraints](../tests/sketching/test_constraints.py), [sketch ui](../tests/test_sketch_ui.py), [sketch workflow](../tests/sketch_workflow) |
| K033 | M2 | Reference dimensions | Limited | Numerical solution and local rank. Constraint support depends on the element class · [constraints](../tests/sketching/test_constraints.py), [sketch ui](../tests/test_sketch_ui.py), [sketch workflow](../tests/sketch_workflow) |
| K034 | M2 | Inferred relations | Limited | Inferred relations, navigator and in-context editing of the active sketch · [sketch ui](../tests/test_sketch_ui.py), [sketch workflow](../tests/sketch_workflow) |
| K035 | M2 | Sketch Navigator | Limited | Inferred relations, navigator and in-context editing of the active sketch · [sketch ui](../tests/test_sketch_ui.py), [sketch workflow](../tests/sketch_workflow) |
| K036 | M2 | Degrees of freedom | Limited | Numerical solution and local rank. Constraint support depends on the element class · [constraints](../tests/sketching/test_constraints.py), [sketch ui](../tests/test_sketch_ui.py), [sketch workflow](../tests/sketch_workflow) |
| K037 | M2 | Conflict diagnosis | Limited | Numerical solution and local rank. Constraint support depends on the element class · [constraints](../tests/sketching/test_constraints.py), [sketch ui](../tests/test_sketch_ui.py), [sketch workflow](../tests/sketch_workflow) |
| K038 | M2 | Profile validation | Limited | Associative edges, patterns, intersections and supported profile checks · [references](../tests/sketching/test_references.py), [sketch ui](../tests/test_sketch_ui.py) |

## Analysis

| ID | Stage | Command | Evidence | Scope and checks |
| --- | --- | --- | --- | --- |
| N001 | M0 | Point coordinates | G4 | [Datum prerequisite and T00](M0.md) |
| N002 | M0 | Angle and distance | G4 | [Datum prerequisite and T00](M0.md) |
| N003 | M1 | Length, radius and diameter | Exercised | Geometry, physical properties, transformed parts, section and body comparison · [properties](../tests/analysis_tools/test_properties.py) |
| N004 | M2 | Minimum distance | Exercised | Geometry, physical properties, transformed parts, section and body comparison · [properties](../tests/analysis_tools/test_properties.py) |
| N005 | M2 | Area and volume | Exercised | Geometry, physical properties, transformed parts, section and body comparison · [properties](../tests/analysis_tools/test_properties.py) |
| N006 | M2 | Mass and density | Exercised | Geometry, physical properties, transformed parts, section and body comparison · [properties](../tests/analysis_tools/test_properties.py) |
| N007 | M2 | Center of gravity and inertia | Exercised | Geometry, physical properties, transformed parts, section and body comparison · [properties](../tests/analysis_tools/test_properties.py) |
| N009 | M2 | Examine geometry | Limited | Exact checks complemented by sampled quality measures · [sampling](../tests/analysis_tools/test_sampling.py) |
| N010 | M2 | Curve comb | Limited | Exact checks complemented by sampled quality measures · [sampling](../tests/analysis_tools/test_sampling.py) |
| N011 | M2 | Surface curvature | Limited | Exact checks complemented by sampled quality measures · [sampling](../tests/analysis_tools/test_sampling.py) |
| N012 | M2 | Reflection lines | Limited | View-dependent reflections and sampled first-exit thickness. Thin areas may be missed · [quality](../tests/analysis_tools/test_quality.py) |
| N013 | M2 | Deviation analysis | Limited | Exact checks complemented by sampled quality measures · [sampling](../tests/analysis_tools/test_sampling.py) |
| N014 | M2 | Face continuity | Limited | Exact checks complemented by sampled quality measures · [sampling](../tests/analysis_tools/test_sampling.py) |
| N015 | M2 | Draft analysis | Limited | Exact checks complemented by sampled quality measures · [sampling](../tests/analysis_tools/test_sampling.py) |
| N016 | M2 | Wall thickness | Limited | View-dependent reflections and sampled first-exit thickness. Thin areas may be missed · [quality](../tests/analysis_tools/test_quality.py) |
| N008 | M3 | Assembly mass roll-up | Exercised | Geometry, physical properties, transformed parts, section and body comparison · [properties](../tests/analysis_tools/test_properties.py) |
| N017 | M3 | Compare bodies | Exercised | Geometry, physical properties, transformed parts, section and body comparison · [properties](../tests/analysis_tools/test_properties.py) |
| N018 | M3 | Section analysis | Exercised | Geometry, physical properties, transformed parts, section and body comparison · [properties](../tests/analysis_tools/test_properties.py) |

## Display

| ID | Stage | Command | Evidence | Scope and checks |
| --- | --- | --- | --- | --- |
| V001 | M0 | Fit and standard views | G4 | [Datum prerequisite and T00](M0.md) · [Pointer and orientation checks](../tests/integration/test_navigation.py) |
| V002 | M0 | Orbit, pan and zoom | G4 | [Datum prerequisite and T00](M0.md) · [Pointer and orientation checks](../tests/integration/test_navigation.py) |
| V003 | M0 | Orient to CSYS or plane | G4 | [Datum prerequisite and T00](M0.md) · [Pointer and orientation checks](../tests/integration/test_navigation.py) |
| V004 | M0 | Show, hide and isolate | G4 | [Datum prerequisite and T00](M0.md) |
| V005 | M0 | Datum and WCS display | G4 | [Datum prerequisite and T00](M0.md) |
| V006 | M1 | Display styles | Exercised | Display mode, perspective and temporary clipping · [rendering](../tests/rendering) |
| V007 | M2 | Clipping section | Exercised | Display mode, perspective and temporary clipping · [rendering](../tests/rendering) |
| V008 | M2 | Named views | Exercised | Named views, layers, opacity and image capture · [display](../tests/display) |
| V009 | M2 | Layers and categories | Exercised | Named views, layers, opacity and image capture · [display](../tests/display) |
| V010 | M2 | Color and transparency | Exercised | Named views, layers, opacity and image capture · [display](../tests/display) |
| V011 | M2 | Perspective and parallel projection | Exercised | Display mode, perspective and temporary clipping · [rendering](../tests/rendering) |
| V012 | M3 | Scene capture | Exercised | Named views, layers, opacity and image capture · [display](../tests/display) |
| V013 | Extended | Material and lighting preview | Exercised | View-only finishes, exposure and picking checked with both renderers · [lighting](../tests/rendering/test_lighting.py) |

## Files and transfer

| ID | Stage | Command | Evidence | Scope and checks |
| --- | --- | --- | --- | --- |
| F001 | M0 | New part | G4 | [Datum prerequisite and T00](M0.md) |
| F002 | M0 | Save and open reference geometry | G4 | [Datum prerequisite and T00](M0.md) |
| F003 | M0 | Save As | G4 | [Datum prerequisite and T00](M0.md) |
| F004 | M0 | Safe save and cancel | G4 | [Datum prerequisite and T00](M0.md) |
| F005 | M1 | Native part and assembly | Exercised | Native part history, nested occurrences and mates · [guide](../tests/integration/test_guide.py), [continuous](../tests/integration/test_continuous.py) |
| F009 | M1 | STEP import | Exercised | STEP AP203, AP214 and AP242 assemblies, sheet bodies, explicit inch and metric output · [exchange](../tests/exchange), [operations](../tests/integration/test_operations.py), [transfer](../tests/accept_exchange/test_transfer.py), [machine](../tests/accept_exchange/test_machine.py) |
| F010 | M1 | STEP export | Exercised | STEP AP203, AP214 and AP242 assemblies, sheet bodies, explicit inch and metric output · [exchange](../tests/exchange), [operations](../tests/integration/test_operations.py), [transfer](../tests/accept_exchange/test_transfer.py), [machine](../tests/accept_exchange/test_machine.py) |
| F006 | M3 | Package dependent parts | Limited | Portable manifest, explicit verified replacement and repeated linked products. Embedded fallback · [part workflow](../tests/integration/test_part_workflow.py), [mates](../tests/integration/test_mates.py), [packaging](../tests/packaging) |
| F007 | M3 | Resolve missing references | Limited | Portable manifest, explicit verified replacement and repeated linked products. Embedded fallback · [part workflow](../tests/integration/test_part_workflow.py), [mates](../tests/integration/test_mates.py), [packaging](../tests/packaging) |
| F011 | M3 | STEP assembly transfer | Exercised | STEP AP203, AP214 and AP242 assemblies, sheet bodies, explicit inch and metric output · [exchange](../tests/exchange), [operations](../tests/integration/test_operations.py), [transfer](../tests/accept_exchange/test_transfer.py), [machine](../tests/accept_exchange/test_machine.py) |
| F008 | M4 | Recovery and migration | Limited | Recovery and old datum schema. Full release migration gate remains open · [native](../tests/test_native.py), [workspace](../tests/test_workspace.py) |
| F012 | M4 | Independent STEP validation | Limited | [NX comparisons](evidence/nx2406-output.json). Names and colors can change on return · [exchange](../tests/exchange), [transfer](../tests/accept_exchange/test_transfer.py), [machine](../tests/accept_exchange/test_machine.py) |
| F013 | M4 | Transfer and loss report | Limited | [NX comparisons](evidence/nx2406-output.json). Names and colors can change on return · [exchange](../tests/exchange), [transfer](../tests/accept_exchange/test_transfer.py), [machine](../tests/accept_exchange/test_machine.py) |
| F014 | M4 | AP203 and AP242 trials | Limited | [NX inputs](evidence/nx2406-schemas.json), [assemblies](evidence/nx2406-output.json) and [mixed bodies, paths and sweeps](evidence/nx2406-shapes.json), [moved groups](evidence/nx2406-moves.json), [edited imports](evidence/nx2406-seat.json). Labels and colors can change · [schemas](../tests/exchange/test_schemas.py), [step output](../tests/exchange/test_step_output.py), [multi item](../tests/exchange/test_multi_item.py), [curve items](../tests/exchange/test_curve_items.py), [local products](../tests/exchange/test_local_products.py), [machine](../tests/accept_exchange/test_machine.py), [seat evidence](../tests/mate_options/test_seat_evidence.py) |
| F021 | M4 | Offline installation | Limited | [Same-host offline package trial](evidence/offline.json). Clean VM pending · [t00](../tests/independent/test_t00.py), [continuous](../tests/integration/test_continuous.py), [step](../tests/exchange/test_step.py), [projects](../tests/accept_exchange/test_projects.py) |
| F015 | Extended | IGES | Limited | Single-part IGES, explicit-unit STL, rigid 3MF and ASCII DXF modeling curves. Supported subsets · [neutral io](../tests/neutral_io) |
| F016 | Extended | STL and 3MF | Limited | Single-part IGES, explicit-unit STL, rigid 3MF and ASCII DXF modeling curves. Supported subsets · [neutral io](../tests/neutral_io) |
| F017 | Extended | DXF curve exchange | Limited | Single-part IGES, explicit-unit STL, rigid 3MF and ASCII DXF modeling curves. Supported subsets · [neutral io](../tests/neutral_io) |
| F018 | Review | Parasolid XT | Review | Feasibility or entry-point equivalence to check |
| F019 | Review | Native NX parts | Review | Feasibility or entry-point equivalence to check |
| F020 | Review | JT and lightweight formats | Limited | [GLB review exchange](guides/LIGHTWEIGHT.md) with reusable mesh instances and rigid placement. No JT or design history · [lightweight](../tests/lightweight) |

## Tools and templates

| ID | Stage | Command | Evidence | Scope and checks |
| --- | --- | --- | --- | --- |
| T001 | M0 | Expressions | G4 | [Datum prerequisite and T00](M0.md) · [Atomic editing of multiple features and datums](../tests/history_edits/test_dimensions.py) · [Multi-row formula editing and named dimensions](../tests/integration/test_expressions.py) |
| T002 | M2 | Attribute editor | Exercised | Attributes, material, selection sets and consistency checks · [library](../tests/library) |
| T003 | M2 | Material library | Exercised | Attributes, material, selection sets and consistency checks · [library](../tests/library) |
| T004 | M2 | Dependency browser | Exercised | Attributes, material, selection sets and consistency checks · [library](../tests/library) |
| T005 | M2 | Selection sets | Exercised | Attributes, material, selection sets and consistency checks · [library](../tests/library) |
| T006 | M2 | Model validation | Exercised | Attributes, material, selection sets and consistency checks · [library](../tests/library) |
| T007 | M3 | Parts library | Limited | Embedded products, synthetic library parts and guarded family edits · [parts](../tests/parts) |
| T008 | Extended | Part families | Limited | Embedded products, synthetic library parts and guarded family edits · [parts](../tests/parts) |
| T009 | Extended | Feature templates | Limited | Bounded numeric templates and linked modules. Algorithmic example builds a drilled rail · [modules](../tests/modules) |
| T010 | Extended | Part modules | Limited | Bounded numeric templates and linked modules. Algorithmic example builds a drilled rail · [modules](../tests/modules) |
| T011 | Extended | Module inputs | Limited | Bounded numeric templates and linked modules. Algorithmic example builds a drilled rail · [modules](../tests/modules) |
| T012 | Extended | Module outputs | Limited | Bounded numeric templates and linked modules. Algorithmic example builds a drilled rail · [modules](../tests/modules) |
| T013 | Extended | Update modules | Limited | Bounded numeric templates and linked modules. Algorithmic example builds a drilled rail · [modules](../tests/modules) |
| T014 | Extended | Algorithmic modeling | Limited | Bounded numeric templates and linked modules. Algorithmic example builds a drilled rail · [modules](../tests/modules) |
| T015 | Extended | Local scripting API | Limited | Trusted local callbacks, data-driven model replay, folder reporting and history playback · [automation api](../tests/automation_api) |
| T016 | Extended | Record and replay commands | Limited | Trusted local callbacks, data-driven model replay, folder reporting and history playback · [automation api](../tests/automation_api) |
| T017 | Extended | Batch validation | Limited | Trusted local callbacks, data-driven model replay, folder reporting and history playback · [automation api](../tests/automation_api) |

## Sheet metal

| ID | Stage | Command | Evidence | Scope and checks |
| --- | --- | --- | --- | --- |
| B001 | Extended | Sheet preferences | Limited | Tab bends, relief, repeated forms and flat calculations. Adjacent matching walls allow miter or 90° overlap. Open bend throat · [sheetmetal](../tests/sheetmetal), [sheet fabrication](../tests/sheet_fabrication) |
| B002 | Extended | Tab | Limited | Tab bends, relief, repeated forms and flat calculations. Adjacent matching walls allow miter or 90° overlap. Open bend throat · [sheetmetal](../tests/sheetmetal), [sheet fabrication](../tests/sheet_fabrication) |
| B003 | Extended | Contour flange | Limited | Tab bends, relief, repeated forms and flat calculations. Adjacent matching walls allow miter or 90° overlap. Open bend throat · [sheetmetal](../tests/sheetmetal), [sheet fabrication](../tests/sheet_fabrication) |
| B004 | Extended | Flange and miter | Limited | Tab bends, relief, repeated forms and flat calculations. Adjacent matching walls allow miter or 90° overlap. Open bend throat · [sheetmetal](../tests/sheetmetal), [sheet fabrication](../tests/sheet_fabrication) |
| B005 | Extended | Bend and jog | Limited | Tab bends, relief, repeated forms and flat calculations. Adjacent matching walls allow miter or 90° overlap. Open bend throat · [sheetmetal](../tests/sheetmetal), [sheet fabrication](../tests/sheet_fabrication) |
| B006 | Extended | Hem | Limited | Tab bends, relief, repeated forms and flat calculations. Adjacent matching walls allow miter or 90° overlap. Open bend throat · [sheetmetal](../tests/sheetmetal), [sheet fabrication](../tests/sheet_fabrication) |
| B007 | Extended | Bend and corner relief | Limited | Tab bends, relief, repeated forms and flat calculations. Adjacent matching walls allow miter or 90° overlap. Open bend throat · [sheetmetal](../tests/sheetmetal), [sheet fabrication](../tests/sheet_fabrication) |
| B008 | Extended | Normal cutout | Limited | Tab bends, relief, repeated forms and flat calculations. Adjacent matching walls allow miter or 90° overlap. Open bend throat · [sheetmetal](../tests/sheetmetal), [sheet fabrication](../tests/sheet_fabrication) |
| B009 | Extended | Bead, dimple and louver | Limited | Tab bends, relief, repeated forms and flat calculations. Adjacent matching walls allow miter or 90° overlap. Open bend throat · [sheetmetal](../tests/sheetmetal), [sheet fabrication](../tests/sheet_fabrication) |
| B010 | Extended | Rip and closed corner | Limited | Tab bends, relief, repeated forms and flat calculations. Adjacent matching walls allow miter or 90° overlap. Open bend throat · [sheetmetal](../tests/sheetmetal), [sheet fabrication](../tests/sheet_fabrication) |
| B011 | Extended | Unbend and rebend | Limited | Tab bends, relief, repeated forms and flat calculations. Adjacent matching walls allow miter or 90° overlap. Open bend throat · [sheetmetal](../tests/sheetmetal), [sheet fabrication](../tests/sheet_fabrication) |
| B012 | Extended | Flat pattern | Limited | Tab bends, relief, repeated forms and flat calculations. Adjacent matching walls allow miter or 90° overlap. Open bend throat · [sheetmetal](../tests/sheetmetal), [sheet fabrication](../tests/sheet_fabrication) |
| B013 | Extended | Convert solid to sheet | Limited | Tab bends, relief, repeated forms and flat calculations. Adjacent matching walls allow miter or 90° overlap. Open bend throat · [sheetmetal](../tests/sheetmetal), [sheet fabrication](../tests/sheet_fabrication) |
| B014 | Extended | Variable flange | Limited | Tab bends, relief, repeated forms and flat calculations. Adjacent matching walls allow miter or 90° overlap. Open bend throat · [sheetmetal](../tests/sheetmetal), [sheet fabrication](../tests/sheet_fabrication) |
| B015 | Extended | Bend allowance table | Limited | Tab bends, relief, repeated forms and flat calculations. Adjacent matching walls allow miter or 90° overlap. Open bend throat · [sheetmetal](../tests/sheetmetal), [sheet fabrication](../tests/sheet_fabrication) |

## 3D annotations

| ID | Stage | Command | Evidence | Scope and checks |
| --- | --- | --- | --- | --- |
| P001 | Extended | Model views | Limited | Model-space annotations, datum references, dimension checks and view filters. No drawing or conformance claim · [annotations3d](../tests/annotations3d) |
| P002 | Extended | 3D dimensions | Limited | Model-space annotations, datum references, dimension checks and view filters. No drawing or conformance claim · [annotations3d](../tests/annotations3d) |
| P003 | Extended | Datum feature symbols | Limited | Model-space annotations, datum references, dimension checks and view filters. No drawing or conformance claim · [annotations3d](../tests/annotations3d) |
| P004 | Extended | Feature control frames | Limited | Model-space annotations, datum references, dimension checks and view filters. No drawing or conformance claim · [annotations3d](../tests/annotations3d) |
| P005 | Extended | Tolerances and fits | Limited | Model-space annotations, datum references, dimension checks and view filters. No drawing or conformance claim · [annotations3d](../tests/annotations3d) |
| P006 | Extended | Surface finish and notes | Limited | Model-space annotations, datum references, dimension checks and view filters. No drawing or conformance claim · [annotations3d](../tests/annotations3d) |
| P007 | Extended | Annotation planes | Limited | Model-space annotations, datum references, dimension checks and view filters. No drawing or conformance claim · [annotations3d](../tests/annotations3d) |
| P008 | Extended | Assembly annotations | Limited | Model-space annotations, datum references, dimension checks and view filters. No drawing or conformance claim · [annotations3d](../tests/annotations3d) |
| P009 | Extended | Semantic annotation checks | Limited | Model-space annotations, datum references, dimension checks and view filters. No drawing or conformance claim · [annotations3d](../tests/annotations3d) |
| P010 | Extended | Annotation rules | Limited | Model-space annotations, datum references, dimension checks and view filters. No drawing or conformance claim · [annotations3d](../tests/annotations3d) |

## Specialist applications

| ID | Stage | Command | Evidence | Scope and checks |
| --- | --- | --- | --- | --- |
| X006 | Extended | Implicit geometry | Limited | Bounded scans, surface fitting and mesh sampling. Repair checks closure before conversion. One rectangular cage and square-strut lattice · [faceted](../tests/faceted) |
| X007 | Extended | Facet body from equation | Limited | Bounded scans, surface fitting and mesh sampling. Repair checks closure before conversion. One rectangular cage and square-strut lattice · [faceted](../tests/faceted) |
| X008 | Extended | Lattice construction | Limited | Bounded scans, surface fitting and mesh sampling. Repair checks closure before conversion. One rectangular cage and square-strut lattice · [faceted](../tests/faceted) |
| X009 | Extended | Mesh repair and conversion | Limited | Bounded scans, surface fitting and mesh sampling. Repair checks closure before conversion. One rectangular cage and square-strut lattice · [faceted](../tests/faceted) |
| X010 | Extended | Reverse engineering | Limited | Bounded scans, surface fitting and mesh sampling. Repair checks closure before conversion. One rectangular cage and square-strut lattice · [faceted](../tests/faceted) |
| X001 | Review | Aerospace flange | Limited | Selected analytic supports, clearances and geometric examples. No industrial qualification · [imprint](../tests/detailing/test_imprint.py), [panels](../tests/detailing/test_panels.py) |
| X002 | Review | Aerospace rib | Limited | Selected analytic supports, clearances and geometric examples. No industrial qualification · [imprint](../tests/detailing/test_imprint.py), [panels](../tests/detailing/test_panels.py) |
| X003 | Review | Aerospace shelf | Limited | Selected analytic supports, clearances and geometric examples. No industrial qualification · [imprint](../tests/detailing/test_imprint.py), [panels](../tests/detailing/test_panels.py) |
| X004 | Review | Aerospace step | Limited | Selected analytic supports, clearances and geometric examples. No industrial qualification · [imprint](../tests/detailing/test_imprint.py), [panels](../tests/detailing/test_panels.py) |
| X005 | Review | Blended pocket | Limited | Selected analytic supports, clearances and geometric examples. No industrial qualification · [imprint](../tests/detailing/test_imprint.py), [panels](../tests/detailing/test_panels.py) |
| X011 | Review | Topology optimization | Limited | [Planar engineering studies](guides/STUDIES2D.md) on bounded mesh and load cases. No safety or certification assessment · [studies2d](../tests/studies2d) |
| X012 | Review | Tooling and mold design | Limited | [Mold core and cavity and strip layout](guides/TOOLING.md) with planar parting and flat strip restrictions · [tooling](../tests/tooling) |
| X013 | Review | Die and progressive tooling | Limited | [Mold core and cavity and strip layout](guides/TOOLING.md) with planar parting and flat strip restrictions · [tooling](../tests/tooling) |
| X014 | Review | Welds and structures | Limited | Synthetic structural profiles, cutbacks, miter and weld geometry. No code or strength verification · [structures](../tests/structures) |
| X015 | Review | Composites | Limited | [Laminates](guides/COMPOSITES.md) on trimmed planes and simple cylindrical faces. No physical draping or strength calculation · [composites](../tests/composites) |
| X016 | Review | Manufacturing and CAM | Limited | [Stock removal review](guides/STOCK.md) with ordered tool sweeps and exact remaining stock. No control program · [cam review](../tests/cam_review) |
| X017 | Review | CAE and motion simulation | Limited | [Planar engineering studies](guides/STUDIES2D.md) on bounded mesh and load cases. No safety or certification assessment · [studies2d](../tests/studies2d) |
| X018 | Review | Product lifecycle integration | Limited | [Local revisions](guides/REVISIONS.md), restore, compare and insert. No server-based change workflow · [revisions](../tests/revisions) |
| X019 | Review | Additive manufacturing | Limited | [Print CSYS, tray and supports](guides/ADDITIVE.md) for supported planes, orientation and volume checks · [additive](../tests/additive) |
| X020 | Review | Electrical and PCB integration | Limited | [PCB geometry and IDF](guides/PCB.md) on supported board outlines, keep-outs and mechanical envelopes · [pcb](../tests/pcb) |
| X021 | Review | Immersive design review | Limited | [Stereo Review](guides/IMMERSIVE.md) with two eye views and red/cyan. Desktop only, no headset validation · [immersive](../tests/immersive) |
| X022 | Review | Custom development compatibility | Limited | Trusted local callbacks, data-driven model replay, folder reporting and history playback · [automation api](../tests/automation_api) |
| X023 | Review | Mechanical routing | Limited | Editable tube and harness runs, linked ports, bend limits, lengths, twist and cut list. No connector library · [routing](../tests/routing) |
| X024 | Review | Electrical harness routing | Limited | Editable tube and harness runs, linked ports, bend limits, lengths, twist and cut list. No connector library · [routing](../tests/routing) |

## Drafting

| ID | Stage | Command | Evidence | Scope and checks |
| --- | --- | --- | --- | --- |
| D001 | M5 | Drawing from model | Deferred | Drafting excluded |
| D002 | M5 | Sheet and template | Deferred | Drafting excluded |
| D003 | M5 | Title block and revision | Deferred | Drafting excluded |
| D004 | M5 | Multiple sheets | Deferred | Drafting excluded |
| D005 | M5 | Base view | Deferred | Drafting excluded |
| D006 | M5 | Projected views | Deferred | Drafting excluded |
| D007 | M5 | Section view | Deferred | Drafting excluded |
| D008 | M5 | Detail view | Deferred | Drafting excluded |
| D009 | M5 | Auxiliary view | Deferred | Drafting excluded |
| D010 | M5 | Broken and breakout views | Deferred | Drafting excluded |
| D011 | M5 | Exploded assembly view | Deferred | Drafting excluded |
| D012 | M5 | Hidden lines and view styles | Deferred | Drafting excluded |
| D013 | M5 | Associative dimensions | Deferred | Drafting excluded |
| D014 | M5 | Centerlines and center marks | Deferred | Drafting excluded |
| D015 | M5 | Notes, leaders and symbols | Deferred | Drafting excluded |
| D016 | M5 | Tolerances and GD&T | Deferred | Drafting excluded |
| D017 | M5 | Hole callouts and tables | Deferred | Drafting excluded |
| D018 | M5 | Hatching and boundaries | Deferred | Drafting excluded |
| D019 | M5 | Parts list and balloons | Deferred | Drafting excluded |
| D020 | M5 | Transfer 3D annotations | Deferred | Drafting excluded |
| D021 | M5 | Update and repair | Deferred | Drafting excluded |
| D022 | M5 | Print and PDF | Deferred | Drafting excluded |
| D023 | M5 | DXF drawing export | Deferred | Drafting excluded |
