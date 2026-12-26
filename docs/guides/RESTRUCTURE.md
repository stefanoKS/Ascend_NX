# Removing, moving and replacing components

The Assembly tab covers A098 and A099 in the [feature register](../FEATURES.md). These operations preserve part definitions and keep the displayed assembly in place. Preview the proposed products and relationships before pressing **OK**. Cancel discards the preview. Undo and Redo operate on the complete accepted change.

## Remove a use of a part

Select a component in the Assembly Navigator. Choose **Remove Component** or **Delete**. A nested selection opens its actual parent, so removing a pin inside a cartridge leaves the cartridge in the assembly. Check the selected parent and members. An edit to a shared parent requires confirmation of its affected uses.

| Action | Result |
| --- | --- |
| Remove occurrences | Remove the selected placements. The definitions remain available to Add Component, even after removing the last use. |
| Suppress instead | Keep the placement records. The panel offers suppression for affected active constraints. Restore the components and constraints when needed. |
| Exclude from pattern | Omit selected driven members. Use **Edit Pattern** to restore their station identities. Keep the seed and at least one copy. |
| Remove seed and pattern | Remove a seed and its generated occurrences. A pattern that depends on that selection also needs an explicit decision. |
| Remove seed, keep copies | Release the surviving active copies from the array at their solved poses. They still share the same part definition. Retired pattern stations are discarded. |

The preview identifies affected mates by name and pair. Select the individual releases you intend to make. Saved arrangements, exploded steps and dependent joint drives require separate decisions. Updating an arrangement removes only the deleted occurrence and released mate records. Updating exploded views removes affected steps, adjusts the active sequence position and removes a view if no steps remain.

Linked geometry, a linked opposite hand or an assembly cut can still require repair in its owning feature. A saved display, annotation or study may refer to a removed occurrence. Those references remain available for inspection and repair. Deleting a component never substitutes a different part for a missing path.

## Move or copy between parents

1. Select one or more active children of the source assembly. **Change Parent** shows the selected source. A nested selection can be made directly from the root.
2. Pick the destination. Select **Copy with internal constraints** to leave the originals in place. The copy receives new occurrence, mate and pattern identities. Repeated components retain shared part definitions, including their exact geometry.
3. Review the affected patterns, arrangements and shared uses. Selecting a pattern seed includes its generated members and reserved stations. Include the reference carrier when moving a [feature-driven array](COMPONENT-ARRAYS.md).
4. Internal mates travel with the selection. A relation to the new parent becomes a parent reference. Moving back up restores the former parent as a sibling reference. For another crossing relation, choose a replacement occurrence of the same definition on the appropriate side of the boundary. Alternatively release that relation explicitly, or omit it from the copy.
5. Review the world placement before confirming. A remapped Bond stores the relative transform at the current location. A geometric mate must solve at the retained placement. A different result blocks the move and identifies the affected component.

This workflow addresses the practical use case in Siemens’ [assembly constraint copy and paste example](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-cut-copy-paste-constraints-within-assemblies/). The local implementation preserves internal joint drive references and requires both coupled joints to travel together when their relationship would otherwise cross a boundary.

**Group Components** creates a new subassembly in the Work Part. It also carries internal mates, saved component poses and unambiguous geometry links. Resolve external mates before grouping. For a transfer with per-relation repair, create the destination first and use Change Parent.

Arrangement transfer converts selected entries into the destination's current coordinate frame. Entries merge into arrangements of the same name. Other members retain their existing entries. Restore each parent’s arrangement separately. A copy can omit the snapshots while leaving the source intact. Placement rules and affected explosion sequences require resolution before moving their components.

Single-path moves update interpart contexts, nested reference-pattern paths, appearance assignments, saved view selections and study inputs. Previous study results become stale after their inputs change. Ambiguous links across repeated source branches require explicit relinking. World placement is verified for the selected source and destination occurrences. Other uses of a shared destination inherit the new local placement. Make the parent unique first if that scope is too broad.

## Replace a part

Select an occurrence, then **Replace Component**. A separate checkbox includes every matching sibling. The task shows the affected placements and requests confirmation for a shared parent. Pick the seed to change a pattern's shared definition. This includes generated members and their saved exclusions.

Exact existing references and unique matching named roles can carry over. For unresolved references, choose a compatible datum or feature role. A new reference plate may require a named pattern axis. Missing or incompatible roles block confirmation. Check the preview for dependent movement caused by changed part dimensions. The previous definition remains in the project.

## Reproduction and limits

The tests use the [pinned runtime](../../runtime/README.md) with FreeCAD 26.3.0 build 20261203, Python 3.13.18, OCCT 8.0.2 and PySide6 6.11.3.

```powershell
.\run.cmd test tests.restructure.test_removal tests.restructure.test_transfer tests.restructure.test_replace tests.integration.test_structure tests.integration.test_links tests.integration.test_mates tests.integration.test_guide tests.test_assembly_ui
.\run.cmd test tests.component_arrays.test_reference tests.component_arrays.test_layouts tests.component_arrays.test_panel tests.configuration.test_configuration tests.display.test_display tests.motion.test_motion tests.parts.test_library tests.assembly_review.test_panel
```

Both runs passed, with 48 and 50 tests respectively, including 17 focused restructuring checks. A removed pin leaves one 288 mm³ solid at (17, 6, 3) mm after native reopen and STEP reimport. A rotated carriage retains one plate and three shared bolts at X = 0, 42 and 63 mm after a 21 mm pitch edit. Other checks cover shared edits, ambiguity, canceled previews, stale proposals, undo, redo, rekeyed joints and preservation of named constraints.

The operations use the existing native project records. Keep the native file for editable constraints and arrangements. STEP carries the solved exact geometry and product structure. An independent external STEP reader and live NX were **not run** for these cases.

## Related work

Check the target path and remaining [constraints](MATE-OPTIONS.md) after moving a child to another parent. Use [Project Revisions](REVISIONS.md) to compare structure and placement across saved versions.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
