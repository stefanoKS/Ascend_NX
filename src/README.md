# Source map

Start at [ui/main.py](ui/main.py) for a window, [core/model.py](core/model.py) for a document or [ui/catalog.py](ui/catalog.py) to find a command. The application presents one continuous modeling session. These folders describe code ownership and dependencies.

## Follow an operation

1. [Ribbon](ui/shell/ribbon.py) and search use the [command catalog](ui/catalog.py). The [window](ui/window.py) keeps the current selection, edit target and camera.
2. [Command window](ui/command_window.py), [editor](ui/editor.py) and [panels](ui/commands/) collect picks and parameters. Shared controls live in [selection](ui/selection/) and [parameters](ui/parameters/).
3. The [document](core/model.py) stages an edit. [Design evaluation](core/design.py) resolves the inputs and asks the relevant geometry or assembly package to compute the result. Keep UI labels and widget state out of persisted features.
4. [Scene](ui/scene.py) and [view](ui/view.py) display the proposal. Preserve the difference between transient preview and the committed native document.
5. Find or add a [test](../tests/README.md) that covers the edit, cancellation, undo and reopen. See [architecture](../docs/ARCHITECTURE.md) and [workflows](../docs/WORKFLOWS.md).

## Where to work

| Area | Files and folders |
| --- | --- |
| Shared document, units and reference geometry | [core](core/), [frames](core/frames.py), [feature definitions](core/features.py) |
| Sketch and curve construction | [sketching](sketching/), [curve tools](curve_tools/), [curve operations](modeling/curve/), [sketch UI](ui/sketch_tools/) |
| Solid modeling | [modeling](modeling/), [extents](modeling/extents/), [detail and patterns](modeling/detail/), [detailing](detailing/), [direct edits](direct/) |
| Surfaces | [surface operations](modeling/surface/), [sweeps](modeling/sweep/), [through curves](modeling/loft/), [command panels](ui/commands/surfaces/) |
| Assembly | [actions](assembly/actions.py), [components](assembly/components/), [constraints](assembly/constraints/), [kinematics](assembly/kinematics/), [solver](assembly/solver.py) |
| Files and integration | [STEP](exchange/), [neutral I/O](neutral_io/), [lightweight](lightweight/), [faceted](faceted/), [automation](automation_api/README.md) |
| Inspection and presentation | [analysis](analysis_tools/), [annotations](annotations3d/), [2D studies](studies2d/), [immersive](immersive/), [revisions](revisions/) |
| Manufacturing | [sheet metal](sheetmetal/), [forming](forming/), [machining](machining/), [CAM review](cam_review/), [additive](additive/), [tooling](tooling/) |
| Product applications | [modules](modules/), [structures](structures/), [composites](composites/), [routing](routing/), [PCB](pcb/) |
| Interface and rendering | [window and tabs](ui/shell/), [commands](ui/commands/), [view gestures](ui/viewport/), [rendering](ui/rendering/), [icons](ui/tool_icons.py) |

## Running from source

Run [run.cmd](../run.cmd) from the repository root. [The development entry point](../runtime/entry.py) adds `src` and the checkout root for the private interpreter. [The installed launcher](../bat/Launch.pyw) loads the installed `src`. Use package imports such as `from core.model import Document`. Editors can use `src` as their Python source root.

The user profile, desktop launchers, private CAD and examples stay outside this folder. [Setup](../bat/setup/stage.py) and [packaging](../verification/portable.py) use explicit package lists. Review both if adding a new application package.

## Follow a U5–U21 interaction

For [U21](../docs/usability/U21.html), begin at [inferred datum input](ui/parameters/plane_inference.py), [sketch setup](ui/sketch_tools/setup.py) and [tangent proposals](sketching/inference.py). [Snap identification](ui/commands/curves/spline_snap.py) and [point replay](modeling/curve/snap_points.py) lead to [Studio Spline](modeling/curve/studio_spline.py). The [Extrude rows](ui/commands/extents/extent_rows.py), [section rules](ui/commands/extents/section_bar.py) and [edge resolution](ui/commands/extents/extent_sections.py) keep the highlighted member aligned with the saved profile. Compare [dimension layout](ui/parameters/dimensions.py) and [visibility](ui/viewport/visibility.py) with the [single-part replay](../docs/usability/part_flow.py).

The [Extrude command](ui/commands/extents/extent_tasks.py) handles the temporary body type during an offset edit. The [wall geometry](modeling/extents/limits_wall.py) computes the cross-section. Japanese [numbered point prompts](ui/shell/sketch_ja.py) and [wall messages](ui/shell/language.py) keep the underlying field IDs and user names unchanged.

To trace the new path, start with [candidate types](ui/selection/quick_candidates.py), [Composite selection](ui/commands/curves/composite_selection.py) and [member edits](ui/commands/curves/composite_edit.py). Follow [mesh inputs](ui/commands/surfaces/through_tasks.py) or [Swept rows](ui/commands/surfaces/swept_rows.py) for the section identity. The active row owns each pick. Keep display labels, popup locations and translations outside native references.

For the latest work, trace `ui/commands/extents`, `ui/commands/surfaces`, `ui/selection` and `modeling` alongside the [native storage notes](../docs/ARCHITECTURE.md#selection-state-and-replay) and [operator examples](../docs/usability/SELECTION-GUIDE.md).

The [current handover](../HANDOVER.md) identifies the reviewed source. The following entry points share one modeling session.

| Topic | Start here |
| --- | --- |
| Consumed sketch and timeline | [Display path](ui/viewport/section_display.py), [history pointer tests](../tests/integration/test_history_pointer.py) and [operator steps](../docs/usability/NAVIGATOR-INTERACTION.md) |
| Section ordering and edge growth | [Extent collection](ui/commands/extents/extent_sections.py), [station inputs](ui/commands/curves/sweep_inputs.py), [explicit edge lists](ui/selection/explicit_edges.py) and [surface inputs](ui/commands/surfaces/surface_picks.py) |
| Command inputs and icons | [Pick rows](ui/selection/field_rows.py), [selection diagrams](ui/selection/selection_art.py), [input audit](../verification/selection_checks.py) and [alternate configurations](../docs/usability/check_optional_inputs.py) |
| Sidebar, Part and Constraint navigators | [Options](ui/shell/navigator_options.py), [history](ui/shell/part_navigator.py), [relations](ui/shell/constraint_navigator.py) |
| Appearance and language | [Appearance](ui/shell/appearance.py), [theme](ui/shell/theme.py), [language](ui/shell/language.py) |
| Clicks and selection | [Context menus](ui/shell/context_actions.py), [pick rows](ui/selection/pick_controls.py), [QuickPick](ui/selection/picking.py), [intent](ui/selection/intent_bar.py) |
| Floating panels and icons | [Command window](ui/command_window.py), [snap and favorite layouts](ui/shell/dialog_layouts.py), [method artwork](ui/parameters/method_art.py), [relation artwork](ui/parameters/relation_art.py) |
| Sketch and spline entry | [Sketch](ui/sketch.py), [sketch controls](ui/sketch_tools/), [Studio Spline](ui/commands/curves/studio_spline.py) |
| Datum and station placement | [Location controls](ui/parameters/curve_location.py), [station grip](ui/viewport/curve_grip.py) |
| Assembly selection | [Align](ui/commands/assembly/align_task.py), [other assembly tools](ui/commands/assembly/), [assembly model](assembly/) |

To find a recorded command or its selected test fixture, use the [offline comparison](../docs/usability/COMMAND-REVIEW.html). Keep staging and packaging lists aligned whenever a new top-level package is added.
