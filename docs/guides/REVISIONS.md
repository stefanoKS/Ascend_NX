# Project Revisions

X018 covers a local way to review product history and structure without a server. [Siemens describes comparing revisions and bills of materials in Teamcenter](https://blogs.sw.siemens.com/teamcenter/teamcenter-2612/). The local command provides snapshots, branch notes, comparisons, restore and assembly reuse. It has no managed checkout, access control, approval workflow, automatic merging or external service connection.

## Capture a version

1. Open **Project Revisions** from File, Assembly or Tools. For a saved project the default is a folder under the current user's local application data, in `Ascend_NX/Revisions`. Ascend NX reuses an existing `GPT_NX/Revisions` folder for the same project key. The folder key is calculated from the project path. **Choose folder** selects a different local location. For an unsaved project, choose a dedicated folder explicitly.
2. Enter a distinct title and optional notes. Optionally select a previous revision and enable **Continue from selected revision** to record that parent. More than one snapshot can share the same parent.
3. Choose **Create snapshot**. This saves the entire current native product, including unsaved edits. The open file, dirty flag, undo stack and Work Part remain unchanged. Creating the snapshot is a separate file operation. Closing the panel does not remove it.

After moving or renaming a project, choose its previous revision folder to view that history. Copy the entire folder when archiving. Keep backups separately.

## Compare two states

Select a baseline in the history. Choose **Working project** or another revision and press **Compare**. Filter by category or search by name, path, ID or reported value. The table shows up to 5,000 matching rows. **Export all CSV** includes the unfiltered rows, identifiers and totals in a new file.

* Structure changes use occurrence paths. A component that changed parent is paired by ID only when it has exactly one use on both sides. Otherwise removed and added paths are listed separately. The bill of materials counts active occurrences by definition, including repeated nested instances. Hidden items count. Suppressed items leave the active structure, and suppression changes are also reported on the component.
* Placements use world coordinates in millimetres and rotation angles in degrees. Exact material differences use the installed part's local coordinates. A pure move changes the placement report without consuming or adding material. Cutting a hole at a new location can report both added and removed volume even when total volume is unchanged.
* Separate changes cover expressions, datums, features, constraints, pattern settings and part quantities. Sheet area and free curve length are compared where available. Construction geometry and facet references do not contribute to solid totals. The report sums occurrences and bodies, including any overlap between components. A failed Boolean difference is flagged for review.

## Restore or reuse

**Restore project** previews the complete snapshot. Choose **Restore as edit** to replace the open model inputs in one undoable transaction, then save the working file separately if desired. Cancel discards the preview. A different project location requires an explicit checkbox. If the old version lacks the current work branch, first make the root the Work Part. Project units must match.

**Insert as subassembly** embeds a separate copy in the current Work Part. Enter the X, Y and Z offsets in parent coordinates. The copy has new identities, retains internal sharing and mates, and does not require its source folder afterward.

## Files and limits

Each snapshot uses a generated `rev-…` directory with `Project.FCStd` and `revision.json`. The manifest stores the parent, UTC time, title, notes, project key, units, counts and file digest. The command verifies native data before publishing a staged directory. It checks the metadata and native file again before applying the preview. Digests can detect accidental changes. They provide no authorship or tamper-proof storage. Avoid editing the archived files directly.

The browser reads local manifests and file sizes first. Loading a selected version uses the existing native data reader. The command rejects network paths, path traversal, links and junctions. Limits are 1,000 snapshots per dedicated folder, 256 MiB per native file, 32 KiB per manifest, 80 characters for titles and 4,000 for notes. Use a single writer per folder.

## Verification

The [pinned runtime](../../runtime/README.md) used FreeCAD 26.3.0 build 20261203, Python 3.13.18, OCCT 8.0.2 and PySide6 6.11.3.

```powershell
.\run.cmd test tests.revisions.test_revisions tests.revisions.test_panel tests.packaging.test_package tests.packaging.test_insert tests.mirror_options.test_hands tests.integration.test_guide tests.display.test_display tests.integration.test_continuous
```

All 49 checks passed, including eight focused revision tests. For two uses of one plate, relocating the bore reported 16π mm³ added and removed on each occurrence. A separate placement changed by 12 mm and 90°. A sheet gained 48 mm². A suppressed use reduced quantity from two to one. The checks include branching, original-file preservation, stale file rejection, failed writes, native reopen, undo, redo, cancellation, embedded reuse and CSV output. A live Teamcenter or NX session was **not run**.

## Related work

For a repeatable creation sequence, use [command recording](../../src/automation_api/README.md#record-new-commands). To send the resulting geometry and component hierarchy to another CAD system, review the [STEP contract](../EXCHANGE.md).

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
