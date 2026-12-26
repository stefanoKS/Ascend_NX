# Local CAD automation

Use the project's pinned FreeCAD Python runtime and its isolated profile. The
[Windows launcher](../../run.cmd) configures both for tests. Run the focused
examples from the repository root with
`./run.cmd test tests.automation_api.test_commands tests.automation_api.test_panel`.

## Choosing a workflow

For a shared edit, check the Work Part and affected occurrences in the [workspace](../../docs/guides/INTEGRATED.md) first. Use [Project Revisions](../../docs/guides/REVISIONS.md) to compare saved design states. A command recipe covers only the creation sequence described below. The [technology map](../../docs/TECHNOLOGY.md) explains the host transaction and file boundaries.

## Trusted Python

Run only Python code you trust. A callback has the privileges of its Python
process. The API stages edits to a disposable copy of the active project. Only
the returned design proposal goes through the live document's commit and undo
machinery. Network calls, file writes or other side effects in a callback are
outside that transaction.

```python
from automation_api import plan
from core.model import Document

def build_plate(stage):
    stage.parameter("Span", "length", "80 mm")
    blank = stage.create("block", "Stock", length="Span", width="40 mm", height="8 mm")
    return stage.create(
        "hole", "Bore", target=blank, plane=blank + ".Top",
        x="Span / 2", y="20 mm", diameter="6 mm", through=True,
    )

doc = Document()
try:
    change = plan(doc, build_plate)
    result = change.model.parts[doc.target].shapes[change.uid]
    if result.isValid() and len(result.Solids) == 1:
        doc.commit(change)
        print(result.Volume)
        doc.undo()
finally:
    doc.close()
```

The callback may return a result ID or `None`. `run(doc, build_plate)` combines
planning and commit. A failed callback leaves the document alone. The caller
owns the original document and chooses whether and where to save it.

## Record new commands

Choose **Start Recording**. Create local datums and modeling features, then
choose **Finish Recording** and save to a new JSON file. Undo and revise the
new features while recording if needed. The file contains the final accepted
branch, including referenced expressions. Finish or discard before replacing
the document. Closing the review panel continues recording.

Record in one Work Part at the end of its history. A sequence can include
up to 128 new datum and feature records. The supported operations are listed
in `automation_api.recipes.OPERATIONS`. They include primitives, ordinary
sketches, extrusions, revolutions, holes, selected curves and sweeps.
Assembly changes, edits to earlier features, linked sketches, imported
geometry, suppressed features and module instances are outside this format.

In another project choose **Replay Commands**. Select an explicit work
reference for each external input. Absolute references default to their own
basis. Blank parameter fields retain the recorded formulas. Enter a receiving
parameter name to link to it, or edit an individual dimension in the table.
Recorded lengths carry their original units. Bare override values use the
receiving project's units. Preview the shared occurrences before confirming.
The sequence commits in one undo step.

```python
from automation_api.recipes import load, replay

data = load("plate.json")
print(data["references"])
proposal = replay(doc, data, prefix="Plate", values={"Span": "100 mm"})
doc.commit(proposal)
```

The JSON format accepts CAD inputs and arithmetic through the project's
quantity parser. There is no script loader. The recording stores typed
reference keys and generates fresh IDs for copied features and datums.

## Review without changing files

**Replay History** steps through evaluated geometry in the Work Part at the
current parameter values. It retains the solved assembly positions and stops
at the active rollback boundary. It cannot restore historic revisions from
outside the current model.

**Validate Folder** reads native Ascend NX projects and STEP files. The panel
processes one file per timer event. Stop takes effect between files. Use
**Copy JSON report** to retain the findings. The Python equivalent is
`list(automation_api.batch.validate_folder(folder, recursive=True))` after
importing `automation_api.batch`. The checks leave the input files untouched.
STEP checks cover the imported geometry and product structure. Native
feature history remains a property of the native project.
