# Law Extension and signed wall controls

**U15 update.** The [base collector](SELECTION-REVIEW.html?rule=Loop#law_extension/target) supports explicit loop and outer perimeter picks on one owner. [Rim examples](U15.html) compare 12π mm² with 180 mm². Inspect the direction of the curve separately from the direction of extension.

Use **Surface → Base → Law Extension**. The [NX 2406 Law Extension page](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.modeling/create_freeform_fff_law_extens_dialog) and the locally installed NXOpen descriptions for LawExtensionBuilder provided the reference for the controls. The following observations are for Ascend NX on the pinned Windows runtime. No Siemens code runs during these tests.

## Try it

Draw a line 20 mm long on XY. Select the line and choose Law Extension. Use **Vector**, choose Z, leave the start at 3 mm and set the end to 8 mm. A straight one-sided extension has an area of 110 mm². On the model, click the end length and drag its arrow. Click the angle to change the same handle to a dial. Enter a unit or expression directly in the dimension. Return accepts a valid entry. Escape restores the previous entry. A linked name must be edited through its expression.

For a sheet, select an edge and use **Faces**. If an edge has two plausible supports, pick one explicitly with **Select Face**. Reverse the extension or the reference normal independently. Check the preview before joining to the original sheet.

### Place a station in the graphics window

Draw a 36 mm horizontal segment from X = 2 to X = 38. Choose the Y vector and **Multi-transition** for length. Leave the end lengths at 3 and 8 mm. Start the point picker in the station table and click one quarter of the way along the segment. The two linear intervals still form a 198 mm² sheet. A distant click leaves the table unchanged.

Enter `Station = 25` for the station percentage. In the dimension beside the new grip, enter `Rib = 1.2 cm` and adjust the length to 14 mm. The named input stays in centimetres. The two trapezoids have areas 76.5 and 297 mm². The [373.5 mm² example](evidence/b0-law_extension.png) was checked again after native reopen. Angle and opposite-side station handles have their own values. Moving a station in an ambiguous location is rejected.

## What the checks establish

| Control | Local behavior and measured evidence |
| --- | --- |
| Base and reference | One string of ordered edges or a curve. In Faces mode an edge on two nonparallel faces requests a specific support if none is established. A picked loop or perimeter face can already supply that support. A displaced curve fails without projection. Projecting onto the selected plane restores a planar extension. |
| Length, angle and other side | Constant, linear or cubic variation, a dimension-checked equation at normalized stations, a graph with baseline, or editable transition stations. Length must stay positive. A length law that returns degrees is rejected. Curves and support bodies remain parents of the result. |
| Direction and correction | For a face, the cross direction is determined from its normal and geometric exterior. For a free curve, a supplied vector gives the extension direction. Reversal and a 90° correction were measured against independent bounds. A vector parallel to the base fails. |
| Side | One-sided, symmetric or asymmetric. Doubling the straight 110 mm² example gives 220 mm². The independent opposite law in the reverse-direction test gives 150 mm². |
| Spine | Natural tangent, a reference vector or tangent along a selected curve. A degenerate frame is rejected. |
| Corners | On two adjacent straight edges with a 3 mm length, no miter gives 90 mm², a sharp corner gives 99 mm² and the blended case gives 97.5 mm². |
| Transition table | Start and end rows, intermediate percentages and individual transition choices. Tests cover free, blend, linear, constant and minimum or maximum behavior. Unordered stations fail without committing. |
| End locks | A closed radius 12 mm path with both lengths at 3 mm gives 72π mm². For a linear law, locking hides the second handle and preserves its old value when subsequently unlocked. Equation and table laws must agree at both ends when locked. |
| Fitting | Degree and segments, degree and tolerance, original parameterization, or bounded automatic fitting. Tests check spline degree and span count. Impossible tolerance and degree combinations are rejected. |
| Join and merge | Sew a one-sided extension to a sheet. The joined fixture has one shell and area 310 mm². Free-curve and two-sided joins are rejected. Merge uses compatible adjacent faces. |
| Handles | Directly select a start or end length, angle or reverse-side length. A 0.4 cm named input dragged to 5 mm becomes 0.5 cm with the name retained. Another test confirms that dragging an existing expression does not replace the link. |

The solver fits ruled NURBS patches with sampled geometric and angular checks. It uses a local construction for supported convex corners. Arbitrary self-intersecting strings, general concave miters, trimmed-face projection across singularities and exact equivalence to Siemens fitting are outside these tests. A successful fit does not establish the same pole layout in another kernel.

## Thicken

See [Thicken options](ICONS-OPTIONS.md) for field and geometry tests. The graphics window also shows the two independent offsets from an original support. Selecting either limit moves the arrow to that value. Symmetric mode edits total thickness. A 7 mm symmetric wall on a 30 × 20 mm sheet at Z = 10 mm reopens with bounds 6.5 and 13.5 mm and volume 4,200 mm³. Equal offsets disable OK. The live grip controls the main wall, while local piercing and offset overrides remain in their own rows.

## Repeat

```powershell
.\run.cmd test tests.surface_options.test_surface_handles tests.surface_options.test_law_options tests.surface_options.test_thicken_options
```

The first three-module run passed 29 checks in 14.634 seconds. After adding station grips, the lead ran the following four modules. All 31 checks passed in 12.356 seconds. The later 219-test combined run also included Thicken, Swept, the two Through tools, Shell and Draft.

```powershell
.\run.cmd test tests.surface_options.test_surface_handles tests.surface_options.test_law_options tests.surface_options.test_surface_ui tests.surface_options.test_surfaces
```

The [extension](../../src/modeling/surface/law_extension.py), [law evaluator](../../src/modeling/surface/extension_law.py), [fit](../../src/modeling/surface/extension_fit.py) and [view controls](../../src/ui/commands/surfaces/surface_handles.py) are separate from the native document transaction.

[Base review](B0.html) · [Surface handle tests](../../tests/surface_options/test_surface_handles.py) · [Geometry tests](../../tests/surface_options/test_law_options.py)
