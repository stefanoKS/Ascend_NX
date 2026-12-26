# STEP transfer windows

## File commands

The [measured export](evidence/B1-step.json) and [NX return](evidence/B1-nx.json) include elapsed times by stage. The longest event timer gaps were 2.04 s during export and 8.24 s during import. These are observations on one large model. Cancellation can be delayed during a synchronous stage.

Use **File → Import STEP** or **File → Open** with a STEP file. The current model stays open while the file is read. Inspect the transfer report before accepting the imported model. The usual unsaved-changes check still runs. The accepted import has no native filename and requires Save As. STEP provides base geometry, occurrences and placements. It does not restore the originating feature history or constraints.

For **File → Export STEP**, choose Displayed assembly, Work part or Selection. The dialog still previews the product count and exclusions. Visible-only export uses the bodies visible in each occurrence when the dialog is accepted. The optional model curves setting, AP203/AP214/AP242 choice, mm/in setting and report sidecar apply to either transfer path. See the [exchange contract](../EXCHANGE.md) for exclusions, native authoring and translator limits.

| Transfer | When a worker is used | What the progress window shows |
| --- | --- | --- |
| Import | A file of at least 1 MiB | Reader startup, STEP translation and checks, preparation of the editable model, report and native project check |
| Export | At least 32 body and component records in the resolved graph, 200 faces, 800 edges, or 1 MiB of retained STEP geometry payload | Snapshot, native validation, STEP write and readback, report preparation and final checks |

These thresholds are local heuristics. A small, complex model may still take time. Smaller transfers use the direct path without launching Python. The progress bar is indeterminate. The stage and elapsed time update during translation. The kernel does not supply a reliable completion percentage.

## Cancellation and file safety

- **Cancel**, Escape or closing the progress window stops the disposable process. The parent waits for it to exit before cleaning up. Cancellation before publication skips the report sidecar and preserves the previous destination.
- Import uses `Document.from_step` in the worker. The parent opens the temporary native result with `Document.open`, which reads the project's supported data subset and validates it. Rejecting the review closes the temporary document. The old document is replaced only after review and the normal replacement check.
- Export uses `host.saveCopy` for the unsaved state. The copy, job options and worker profile stay in a temporary job folder. Only staged STEP output goes under the destination directory. The worker uses `Document.open`, restores the Work Part and unloaded occurrences, then passes the display root, selection, visibility pairs, curve setting, schema and units to `Document.export_step`. The worker receives a staging directory and never publishes the final filename.
- The normal writer verifies its staged export by reading it back. The UI requires a normal successful exit, a complete report, matching artifact size and matching options. It checks cancellation again, rejects a changed document or destination and publishes with one same-volume `os.replace`. The destination check compares file identity, size and modification time. It is a conflict check, not a lock against simultaneous writers. The optional JSON report is separate.
- The native snapshot and final native validation use synchronous host calls. A cancellation queued during either is handled at the next event boundary. The final rename and the display refresh after accepting an import cannot be interrupted. Very large snapshots must fit the [native reader](../../src/core/model.py) metadata limit of 256 MiB and available memory. The extra process and staging require temporary disk space.
- The supported Windows path is [run.cmd](../../run.cmd) with the pinned Python executable and project modules. The worker requires permission to start a local child process and create temporary files. Other embedded hosts and frozen executables are unverified. Direct command-line STEP startup, the separate robot picker and non-UI exchange calls are unchanged. No additional packages, NX installation or network are needed.

## Verification

The implementation is in [transfer.py](../../src/ui/transfer.py), [transfer_progress.py](../../src/ui/transfer_progress.py) and [transfer_worker.py](../../src/ui/transfer_worker.py). The [focused tests](../../tests/exchange/test_transfer_ui.py) supply small synthetic geometry and force the worker branch independently of the thresholds.

```powershell
.\run.cmd test tests.exchange.test_transfer_ui
```

The existing dialog regressions can also be run with the same launcher.

```powershell
.\run.cmd test tests.exchange.test_step_output.ProtocolOutput.test_export_dialog_protocol_units_report_cancel_and_undo_depth tests.exchange.test_curve_items.Curves.test_visible_option_enables_wire_only_export_and_cancel_leaves_project
```

| Check | Evidence or required result |
| --- | --- |
| Direct path, thresholds and dialog cancel | Small import calls the direct reader. A small export forwards Work part, AP203, inches and curves. Cancelling the options window skips the file chooser. |
| Progress controls | Offscreen QTest sends Escape and closes the progress window. Both set cancellation and preserve the session. |
| Session data | JSON transport restores the nested Work Part, unloaded sibling and occurrence-specific subsets. Two visible variants give 248 mm³ at X = 5 and 32 mm. The selected rail measures 11 mm. |
| Final replacement | Option mismatch, reported failure, simulated file lock and an intervening write preserve prior bytes. A successful same-directory replace moves the staged file. |
| Worker integration | The lead verified AP242 inch output and sidecar, Work Part volume 128 mm³, visible variants and import review, malformed input, worker errors, cancellation during launch and after verification, and competing destination writes. |

The isolated Windows test runtime uses FreeCAD 26.3.0 build 20261203, Python 3.13.18, Qt 6.11.3 and OCCT 8.0.2. Six independent checks passed at 150% scaling in 2.032 s. The specialist referred the temporary directory and child process restrictions to the lead. A host run exposed two issues. Escape pressed before activation could hide the progress dialog while the process continued. A test also tried to close the old document after accepting the import. The cancellation route and test cleanup were fixed. All 12 transfer tests then passed in 11.613 s.

The [UR10e check](../guides/UR10E.md#independent-nx-import-and-return) also exercised the real File commands with a 23-solid assembly. The native round-trip check caught a storage problem that the direct STEP geometry read alone missed. A limited precision adjustment is now shown in the transfer report. The progress dialog services events during translation. Preparing a native copy, loading the result and building the viewport still take synchronous time. An indeterminate progress bar cannot predict remaining seconds.
