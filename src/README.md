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