# Sheet regions, midwalls and joint controls

For control-by-control limits, use the [surface comparison](../usability/NX-SURFACE-AUDIT.md) and [command search](../usability/COMMAND-REVIEW.html). The [earlier five examples](../usability/BASE-COMMANDS.html#five) include Law Extension and Thicken. They measure specific input geometry and do not establish every law or offset case.

[Siemens' freeform modeling walkthrough](https://blogs.sw.siemens.com/designcenter/freeform-modeling-walk-through/) demonstrates building a surface from several patches, sewing it and thickening the resulting sheet. These controls work in the same modeling session as the surrounding part. Geometry comes from OCCT. The links below to public NX Open API references explain the choice of settings. The implemented limits are specific to Ascend NX.

## Combine Sheets and Trim Sheet

The [CombineSheetsBuilder API](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Features.CombineSheetsBuilder.html) connects a sheet collection with Boolean region selection. **Combine Sheets** covers S020. Select two or more sheets and choose a region action.

- **Keep** retains the clicked pieces. **Discard** retains the other pieces. Use **Pick region** once for each region, away from its edges. Entering a row of three coordinates in part units has the same effect.
- **All** joins compatible patches and removes duplicated overlap from coplanar inputs. **Merge compatible faces** removes redundant seams where the area is preserved.
- **Keep input bodies** leaves the sources visible. All selections remain associative in the project. The points refer to locations in the work part. If a surface moves away from a saved point, edit the feature and repick.

For a corner made by intersecting sheets, retain one side of each sheet. Four regions meeting at a single edge are nonmanifold and rejected. The result must be connected, with contributions from every selected sheet.

**Trim Sheet** accepts one target, a cutting sheet or curve, and optional extra cutters. Use **Normal**, **Along axis**, or **On sheet** for cutting curves. The first two project curves onto a single target face. Multi-face targets require existing on-sheet curves or intersecting sheets. **Allow separate regions** retains disconnected pieces in one feature. **Keep cutting tools** leaves cutters visible. This follows the region, projection and tool concepts in the [TrimSheetBuilder API](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Features.TrimSheetBuilder.html).

## Mid Surface

Search **Legacy mid surface** to reach **Mid Surface**. S059 uses a shared feature with three ways to define a wall. The [MidSurfaceBuilder API](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Features.MidSurfaceBuilder.html) identifies face pairing as a core input.

| Method | Supported geometry |
| --- | --- |
| Pair | Pick parallel planar faces or uninterrupted coaxial cylindrical walls. The sheet is restricted to their common footprint or axial span. |
| Automatic | Select one wall of a single solid. Exactly one opposing support with overlapping bounds must qualify. Use Pair for stepped or ambiguous walls. |
| From face | Offset one oriented plane or cylinder by a fraction of a specified thickness. Reverse switches the offset direction. |

**From first (%)** defaults to 50. On an 8 mm plate, 25 places the surface 2 mm inward from the selected face. Use a named scalar such as `Bias = 25` to adjust several features together. Existing project records without the method or percentage use Pair and 50. Proprietary legacy NX feature migration remains unverified.

## Extend, match and sew

S062 uses the **Trim and Extend** panel. Both the earlier [TrimExtendBuilder](https://www.ugapi.com/doc/nxopen/a03446.html) and the newer [TrimAndExtendBuilder](https://nxopencsdocumentation.thescriptingengineer.com/SC2212/NXOpen.Features.TrimAndExtendBuilder.html) describe alternative trim, extent or combination settings. The implemented choices are as follows.

| Command | Control and limits |
| --- | --- |
| Trim and Extend | **Corner** moves two free, straight planar sides to one seam. Clear **Combine at corner** to keep two faces in a compound. **Target only** uses the tool's supporting plane, with optional signed allowance. **By distance** trims a single selected edge for negative travel and advances it for positive travel. |
| Extend Sheet | Type a length or choose an end plane and offset along its normal. Keep the original seam or merge compatible faces. |
| Extend Surface | Choose a natural or tangent extension on a supported rectangular side. Both extension commands can return **Strip only** and retain the original body. |
| Match Edge | Choose the moving side, continuity G0 through G2 and influence. Optional gap screening samples each source edge at 33 positions. The resulting gap and tangent diagnostics use 17 positions. These are sample checks. Sew the matched result to the reference when appropriate. |
| Sew | **Automatic** produces a solid from a closed shell and a sheet from open patches. **Solid** rejects openings. Review the free-edge count. **Repair gaps within tolerance** permits a boundary adjustment when regular sewing fails. Ambiguous joins or excess movement are rejected. See also [SewBuilder](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Features.SewBuilder.html). |

## Verification

```powershell
.\run.cmd test tests.surface_options.test_surfaces tests.surface_options.test_surface_ui tests.modeling.test_surfaces tests.modeling.test_advanced tests.modeling.test_transitions tests.modeling.test_derived tests.integration.test_part_workflow tests.integration.test_continuous
```

70 tests passed on FreeCAD 26.3.0, OCCT 8.0.2, Python 3.13.18 and PySide6 6.11.3. The 15 new checks include actual Qt mouse picks, in-view edits, invalid changes, cancel, undo, native reopen, and STEP readback of a 140 mm² joined sheet. Six 10 mm square faces sew into a 1,000 mm³ solid. Five leave four free edges. The gap fixture repairs 0.005 mm at 0.01 mm tolerance and rejects it at 0.001 mm. STEP readback used the project adapter. Independent NX testing of these surface fixtures was not run.

## Related work

For boundaries made from an existing body, see [Extract Geometry](EXTRACTION.md). For sections carried through space, see [Sweep and Through Curves](SWEEP-OPTIONS.md). The [external sheet checks](../EXCHANGE.md#extracted-sheets) document the narrow trim recovery case.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
