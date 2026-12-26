# Mirrored assemblies and axial arrays

These examples cover A031, A038, A103, A104 and the axial component layout. The [Siemens assembly introduction](https://blogs.sw.siemens.com/designcenter/nx-how-to-series-building-an-assembly-for-the-first-time/) gives the assembly context. For the choice of derived direction, the local NX 2406 managed API reference lists the three coordinate-system options on `LinkedMirrorPartBuilder.MirrorCsysOption`. The implementation uses the project's own frames, constraints and exact geometry. It runs offline.

## Choose what to mirror

See [Moving, copying and machining components](ASSEMBLY-EDITS.md) for copying reference sets and display overrides on nested paths.

Make the common parent the Work Part. Choose **Assembly → Mirror Component**, select the source, then select the mirror plane. For multiple siblings, enable **Include other components**, select a sibling and its method, and choose **Add or update**. Use **Remove from set** to drop a row. The entire selection previews and commits in one transaction.

| Method | Behaviour |
| --- | --- |
| Reuse | Places a second use of the same definition. Check symmetry in the preview. A reused asymmetric part retains its original handedness. |
| Existing hand | Uses another definition already in the project. Choose a part, then match the source and opposite frames. This applies to the primary component. |
| Linked hand | Creates reflected bodies. A mirrored subassembly follows its source's solved member placements, new members, pattern changes, exclusions and replacements. Edit the original to reposition its members. |
| Independent hand | Copies reflected boundary geometry and internal mate references. Internal joint drivers and their parameters are separate. Pattern occurrences are fixed snapshots of their current poses. |

With **Reuse** or **Existing hand**, the opposite frame's origin goes to the reflected source frame's origin. **Derive direction** selects the axis to reverse after reflection, keeping the rotation right-handed. For example, deriving X reflects Y and Z and determines X by their cross product. Choose an offset datum on each definition to align matching mounting faces even if the two part origins differ. Check origin, direction and actual geometry before accepting. The task does not certify symmetry or verify that a selected existing part is the exact opposite.

## Choose the placement driver

* To position a pin by the opposite hole, leave **Follow source position** off, enable **Map constraints to new references**, and select the bore axis and seat. Internal relations between selected members can follow their new references. External axes and ambiguous boundaries require an explicit choice. An unresolved mapping or one that displaces the mirrored origin blocks acceptance. With mapping off the task lists which source constraints stay on the originals.
* To keep the result tied to its source position, enable **Follow source position**. This position driver is separate from the association between linked bodies. Select its result and open **Mirror Component** again to adjust the plane, method or alignment. Clear the checkbox and confirm to release the placement. The result keeps the previewed pose. Release the driver before moving, fixing, replacing or mating that occurrence separately.
* Install an existing hand by its alignment references. Apply its mates after placement. For a generated hand with a Fit relation, connect the new walls explicitly. A deformable installed member needs a separate part before generating reflected geometry.

The native project stores optional `mirror_rule` on an occurrence and `hand_source` on the generated linked definitions. Existing mirrors without these fields retain their original behaviour. A shared original produces one shared opposite definition in the same mirror set. When the original gains a downstream cut, the linked body follows that output. Removed or excluded child instances can remain suppressed so that restored stations keep their identities. An absent linked definition or incompatible reference blocks regeneration. Make Unique, native insertion and project packages preserve or rekey the applicable references. Keep the native project for later editing.

## Axial component pattern

Use **Component Pattern → Axial**. Choose the axis, instances per ring, number of rings and axial pitch. Use an angular pitch, a span or a complete turn. Stagger shifts alternate rings by half a step. Symmetry requires an odd ring count. The radial change at height *h* is *h* × tan(taper). Choose an off-axis seed for taper and keep all radii positive. Station exclusions and adjustments track their ring and column as counts change. The current limit is 1,000 stations including the seed.

## Verification

The [pinned runtime](../../runtime/README.md) used FreeCAD 26.3.0 build 20261203, Python 3.13.18, OCCT 8.0.2 and PySide6 6.11.3.

```powershell
.\run.cmd test tests.mirror_options.test_hands tests.mirror_options.test_panel tests.test_assembly_ui tests.integration.test_continuous tests.integration.test_structure tests.component_arrays.test_layouts tests.component_arrays.test_reference tests.component_arrays.test_panel
.\run.cmd test tests.integration.test_guide tests.motion.test_motion tests.configuration.test_configuration tests.packaging.test_insert tests.packaging.test_package tests.restructure.test_replace tests.mate_options.test_group tests.restructure.test_transfer
```

Both runs passed, with 39 and 54 checks including 11 mirror and axial checks. The nested bolt fixture grew from four stations to six on both sides. A new hole appeared in each linked lug and a replacement produced a cylinder of volume 480π mm³. A separate driven mechanism retained its copied input at 36° when the source changed to 55°. Native and package insertion kept the follower placement and shared definitions. STEP reimport of a nested mirror returned six leaf occurrences sharing two solid definitions. A live NX session and independent external STEP reader were **not run** for these examples.

## Related work

Choose [part mirroring](PART-MIRROR.md) to reflect features or bodies inside a definition. When the design calls for repeated component positions, inspect [component arrays](COMPONENT-ARRAYS.md) and verify occurrence identity after a shared edit.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
