# Mirroring features, solids and sheets in a part

Open **Modeling → Mirror Feature**. The command suggests **Features** for a selected body change and **Bodies** for new geometry. Search for **Mirror Body** to start in Bodies even when the selected item is a hole. The inputs belong to the work part. In an assembly the other occurrences stay visible and a shared definition edit updates all its occurrences.

## Mirror selected details

1. Start with an 80 × 40 × 10 mm block whose lower corner is at (−40, −20, 0). Add a boss to its top at (−12, 0), diameter 10 mm, height 5 mm. Give it a 4 mm bore with depth 7 mm measured from the boss top.
2. Choose the boss as **Seed** and **Features** as the method. Choose **ABS.YZ** as **Mirror plane**. The preview should have another boss at (12, 0) with the hole extending 2 mm into the plate. Both the raised wall and the removed material follow the seed.
3. To mirror more details, use **Pick more** on individual features or feature groups. Selecting a group expands its current members. The mirror stores the member identities. Later group membership edits do not rewrite the selection.
4. Choose **Receiving body**. **Use seed** applies the changes to the seed result. If the selected feature was consumed by later edits, choose the current body that includes those edits. The panel suggests the latest result when it finds one unambiguous chain. You can also pick a different active body that will receive the reflected material.
5. Pick a datum plane or a planar face with **Pick plane or face**. Enter a signed **Plane offset** along its normal. Try `Shift = 1 mm` in the model view. The example's second boss moves to X = 14 mm. Changes to the plane, expression or seed drive regeneration.
6. Review the net change, then click **OK**. Double-click the mirror in the navigator to adjust it. **Apply** commits one revision. Cancel discards only unapplied edits.

Each selected feature contributes its own before/after solid differences. Replay follows feature history, even if rows are reordered. Other intervening changes stay on the original side. A hole in a raised pad generally requires the pad on the opposite side too. Select both features when needed. **Compare before and after solids** instead takes one explicit input solid and a single seed result. This reproduces the combined change across a range of edits.

The receiving shape and each feature state must be one valid solid. Full transfer is the default. **Allow partial material changes** permits clipping additions or cuts that overlap existing geometry. A directly selected hole still needs its full volume. The operation rejects missing material, disconnected additions, complete misses, an unchanged result or a consumed receiver. Check the original plane if an upstream edit removes its support.

## Mirror whole bodies

Use **Bodies** for one or more solids or sheets. The result is one editable mirror feature. Use separate commands for independently editable copies.

| Join | Result |
| --- | --- |
| None | Retain all originals. Create the reflected copies together. Solid and sheet inputs can be mixed. |
| Unite | Combine solids into a connected solid. The operation must add material. |
| Sew | Join touching sheets into a connected shell within **Sew tolerance**. |

With Unite or Sew, leave **Receiving body** at **All originals** to join the originals and their reflected copies. Alternatively, select a separate receiving body to keep the original seeds active. A part that lies symmetrically across the plane can overlap its own reflected copy. Inspect the preview before accepting.

## References and limits

Mirrored hole axes retain their semantic names across feature reordering, undo and native reopen. Removing a mated seed requires repairing its dependent reference. The **Copy symbolic thread curves** option controls reflected thread graphics. Modeled threads reflect as geometry and change hand. The application has no thread-hand correction or NX reference substitution service. Grouped features accept up to 100 distinct seeds. Inputs must resolve to local geometry. For an assembly occurrence use Mirror Component.

Earlier mirror records retain their original evaluation until edited. New settings are stored in native history. STEP carries the resulting geometry. Symbolic curves, feature history and mate references stay in the native project.

The installed NX 2406 NX Open metadata and public [MirrorBuilder](https://nxopencsdocumentation.thescriptingengineer.com/NX2022_1/NXOpen.Features.MirrorBuilder.html) and [MirrorBodyBuilder](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Features.MirrorBodyBuilder.html) API references informed the feature and body collectors, plane association and thread settings. Material replay and join behavior above describe this implementation.

## Reproduce

Run `.\run.cmd test tests.patterns.test_part_mirror tests.patterns.test_part_mirror_ui tests.integration.test_continuous`. The tests include a perforated boss, a blind hole with STEP readback, dependent pins, group and plane picks, named dimensions, tab changes, undo and re-edit, stale references, rejected native edits and receiver changes during cached regeneration. They use synthetic parts. Live NX comparison was not run.

## Related work

Verify that the Work Part owns the selected feature and that the [datum plane](DATUM-SETTINGS.md) will follow the intended parent. Use [Mirror Component](MIRROR-OPTIONS.md) when a separate assembly occurrence is required.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
