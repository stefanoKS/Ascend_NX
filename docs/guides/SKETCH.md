# Sketch dimensions and expressions

Use **Sketch**, or choose **Sketch Section** inside a feature such as Extrude or Revolve. The current Work Part owns the sketch. **Finish Sketch** returns a nested section to its caller. Changes to a provisional section stay in the open task until the outer command commits.

## Reopen and constrain a sketch

Double-click the feature in the Part Navigator or one of its visible curves in the graphics view. This enters Sketch directly and faces the support. The grid, axes and strip at the bottom distinguish the session. Open **Sketch parameters** when you need the support or origin. **Finish Sketch** or **Ctrl+Q** returns to the calling feature or to Modeling. **Cancel** discards the pending sketch edits.

Open **Constraints** on the ribbon, the sketch strip or the right-click menu. For Parallel, pick two different lines. With automatic progression on, the second valid pick creates the relation. With it off, use each Pick control, then Add. **Sketch Navigator** lists geometry and relations and can suppress a relation. Assembly constraints belong to the [Constraint Navigator](../usability/NAVIGATOR-INTERACTION.md).

**Arc** offers three points, center and endpoints, and two endpoints with a radius. In the three-point method the default order is start, end, through. Cross a circular marker to change the second point to the through point. For a center-based arc, enter a radius or diameter and starting angle. Use F6 after the start to switch among end angle, sweep and end coordinates.

**Spline** and **Pole spline** wait for your input. Choose Free, G0 position, G1 tangent, G2 curvature or G3 curvature rate independently for supported endpoints. End an open path by double-clicking the last point, middle-clicking or choosing **End open**. See [examples and limits](../usability/SKETCH-INTERACTION.md) and the [U6 screenshots](../usability/U6.html). Keep a backup for older readers before saving new continuity or sweep constraints.

## Place a sketch

Start **Home → Sketch**. With **Plane Method → Inferred**, use **Specify CSYS** to select a CSYS, datum plane or planar face. A whole CSYS supplies its XY plane. You can preselect the support. Use **Reference** for Horizontal or Vertical and **Origin Method** to set the origin. Click **OK**. The placement panel closes and the grid and sketch commands remain. To change placement during editing, open **Sketch parameters**. See [the illustrated placement](../usability/U21-WALK.html#en-03).

- **Use axis as vertical** aligns local Y with the projected direction. Otherwise the axis sets local X. A direction normal to the plane has no projection and must be replaced.
- **Reverse normal** changes the working side. **Reverse axis direction** flips the projected direction while keeping a right-handed sketch.
- **Shift X**, **Shift Y** and **Shift Z** move the origin in the aligned sketch frame. The three rotation fields then turn the axes about that new origin, first about the original X direction, then Y and then Z. **Look at plane** faces the result. Collapsing the settings keeps the values.

For example, in a nested Extrude with `Depth = 8 mm`, set Shift Z to `BaseZ = Depth / 2` and the X rotation to `Slope = 30 deg`. The section origin moves 4 mm along the initial normal. Extrude follows the tilted normal unless you explicitly set another direction. Edit Depth or Slope to update the section and extrusion together. Individual sketch points used for hole positions also follow the placement.

## Choose a circle contact

Turn on **Snap** and **Infer**. Draw a 20 mm diameter circle centered at the origin. Start **Line** near (20, 0). Move near (5, −8.66), then (5, 8.66), and choose the tangent cue on your preferred side. A point slightly inside the circle can show **On**. Move outward until **Tangent** appears to add tangency. Hold Alt for free placement. [Compare five actual picks](../usability/U21-WALK.html#contacts) and the relation each saved.

Finish returns to the original modeling view. After extrusion, click the dash under **Show** beside the sketch to restore its eye icon. Clear the selection and check that the geometry stays visible. This change supports undo and native save.

## Draw and edit a chain

Choose **Line** and check **Chain**. Place the start once. Each new endpoint completes one segment and starts the next at its solved end. Type a length or angle for each segment as needed. Adjacent endpoints stay coincident. **Infer** also keeps unambiguous snap relations. **End chain** leaves the sketch open for more geometry. Snap to the starting point or choose **Close loop** after at least two segments. Press Esc to release a live input and Esc again to end the chain. Changing tools keeps completed segments. The chain option is local to the active sketch task.

Click a placed curve to highlight its Sketch Navigator row. Use **Find relations** to review unambiguous matches at its current position. **Keep** adds the highlighted relation. **Ignore** dismisses the suggestion. A suppressed relation remains in the navigator and can be resumed there. This search checks current geometry and leaves nearly aligned entities unchanged.

## Change input mode at the cursor

Pick a starting point. Choose a mode on the bar above the sketch or press **F6** to cycle, **Shift+F6** to go back. The selected mode stays available for that tool during this sketch task. Move the mouse to read current sizes beside the cursor. The dot on a field means its value is locked. Click the field label to capture or release the value. Typing a value also locks it. **Tab** advances to the other field and **Enter** places the point. The unlocked coordinate still follows the cursor.

| Tool | Input choices |
|---|---|
| Line, Polyline, slot centerline | **Length ∠** uses length and direction from local +X. **End XY** measures the endpoint from the sketch origin. **ΔX ΔY** uses signed travel from the previous point. |
| Circle | Choose Diameter or Radius after picking the center. |
| Center-based arc | Choose Radius or Diameter with start direction, then choose the end angle, sweep or end coordinates. Changing the radial convention keeps the start angle. |

Switching modes keeps each mode's pending values for this pick. Only the displayed locks are added to the sketch when you place the point. An entered zero component takes precedence over an inferred horizontal or vertical relation on the same direction. This permits changing that component later.

With **Line** and **Chain** on, select **Repeat** to carry locked lengths, angles or signed steps to the next segment. Entering `Pitch = -12 mm` and `Rise = 5 mm` in **ΔX ΔY** creates a 13 mm segment. Each subsequent Enter adds another segment linked to Pitch and Rise. Unlock just the angle or one component to vary it with the cursor. Esc from the view clears the repeated locks. **End chain** keeps the completed segments. Repeat skips absolute endpoint coordinates.

## Type a name while drawing

1. In a millimetre part, start **Extrude** and enter `Depth = 8 mm` for the end distance.
2. Choose **Sketch Section**, start a rectangle and pick its first corner. Move the cursor toward the opposite corner.
3. Type `Width = Depth * 3`, press **Tab**, type `Height = Width / 2` and press **Enter**. The preview is 24 × 12 mm. Typing locks the corresponding size. Moving the mouse still chooses the quadrant.
4. Choose **Finish Sketch**. Extrude keeps its end limit. Its preview volume is 2,304 mm³.
5. Confirm Extrude and open **Expressions**. Change `Depth` to `10 mm`. The section becomes 30 × 15 mm and the volume becomes 4,500 mm³.

Canceling the nested edit restores the previous provisional section. Canceling the outer feature discards its new section and all pending names. One undo after confirmation removes the feature, section and declarations together. The native file stores each named formula in the expression table. Sketch inputs retain references such as `Width`.

## Edit a dimension

For an **existing sketch dimension**, double-click its callout. Typing changes only the pending text. Press **Enter** to solve and update the geometry. **Esc** or moving focus away before acceptance restores the prior value. Invalid input keeps the previous geometry. Finish Sketch commits the session. This behavior is separate from the live pointer preview when placing new geometry.

| Input | Result |
| --- | --- |
| `Reach = 1 in` | Creates a length named Reach and drives this dimension with it. |
| `Reach / 2` or `=Reach / 2` | Uses an existing name without adding another one. |
| `Tilt = 30 deg` | Creates an angular expression in an angle field. |
| `Sides = 6` | Creates a scalar in a polygon's side count. |
| `10 mm` | Enters a value in the selected field. |

Use a fresh identifier beginning with a letter. Names are case sensitive. Reserved units, keywords, duplicate definitions, circular formulas and incompatible units prevent confirmation. Type a name by itself to reuse it. Change a committed formula through **Expressions**. Replacing the name in an individual field changes that field's link.

- **Live picks** support position, lengths and angles according to the current geometry. The coordinate bar accepts expressions for each point. Click a field or press **Tab** before typing a name whose first letter is also a drawing shortcut. Tab cycles inputs and Enter places the point. Esc in a field releases that lock. Back restores the preceding point's inputs. Switching tools clears unfinished picks. Named inputs already placed on finished elements stay with the sketch.
- **Rapid Dimension** opens with **D** after placement. Pick geometry, or double-click a completed segment, circle or arc to open its dimension directly. Existing driving radii and diameters retain their convention. Type a value or declaration and pause to preview the shape. Press Enter to keep the edit or click in empty space to place its label. A second segment can specify an angle. Esc discards the trial. Reference measurements are read-only.
- **F6 in Rapid Dimension** cycles length and angle on a segment, radius and diameter on a circular edge, or direct distance, ΔX and ΔY for two points. Switching between radius and diameter edits the existing driver in place. If a name is still being declared in this sketch, entering the equivalent size preserves its original convention and updates its expression. A stored named value can instead be referenced through a factor of two. When a single inferred alignment restricts an angle, **Release R…** previews suppressing that relation. Enter applies suppression with the new angle. Esc keeps the original relation.
- **Callouts** accept the same expressions as the panel. Enter accepts a valid edit and Esc restores the text from focus entry. Drag a dimension label to reposition it. The sketch navigator locates dimensions by name, value or geometry reference. The Relations and dimensions panel can update, suppress or delete drivers.
- **Right-click** a numeric field or editable callout to insert a compatible name or start naming that dimension. Independent point lists use comma-separated X and Y entries on each line. Linked patterns and corners retain names for sizes, steps, counts and rotations. Independent transformations create fixed geometry and can use existing expressions as input.
- **Grips** move free geometry while preserving named coordinates and active driving dimensions. Reference measurements follow the resulting shape. A named three-point arc through coordinate is unsupported because that intermediate pick only determines the initial arc. Use a named endpoint, radius or center-based arc instead.

A standalone sketch can use **Apply** to commit and continue. Already committed declarations then appear as their names. A subsequent update creates another undo step. Cancel keeps earlier Apply results.

## Verification

```powershell
.\run.cmd test tests.sketch_workflow.test_profiles tests.sketch_workflow.test_names tests.sketch_workflow.test_live tests.test_sketch_ui tests.sketching.test_constraints tests.sketching.test_driving tests.sketching.test_modify tests.sketching.test_references tests.accept_sketch.test_edit tests.accept_sketch.test_geometry tests.accept_sketch.test_panel tests.accept_sketch.test_relations tests.extents.test_extent_ui tests.integration.test_continuous
```

The isolated fixtures cover keyboard and pointer entry, dragging, chain closure, placement, tool changes, cancellation, undo and redo, native reopen, nested extrusion and revolution, unit errors, cycles, forward references and linked patterns. The pinned build uses FreeCAD 26.3.0 build 20261203, OCCT 8.0.2, Python 3.13.18 and PySide 6.11.3.

The placement and inspection controls use the interaction goals described in Siemens' [June 2024 Core Design overview](https://blogs.sw.siemens.com/designcenter/whats-new-in-nx-june-2024-core-design/) and [Sketch Navigator guide](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-sketch-navigator/). These fixtures exercise the local application and native document format.

The [Siemens-hosted NX 12 for Engineering Design guide, page 43](https://www.plm.automation.siemens.com/media/global/zh/NX12%20For%20Engineering%20Design_tcm60-79256.pdf#page=43) illustrates coordinate and length/angle input. Siemens' [Sketch and Profile Creation guide](https://blogs.sw.siemens.com/designcenter/sketch-and-profile-creation/) describes repeating locked lengths and angles in a later release from July 2025. The F6 shortcut and signed-step controls are choices in this application.

## Related work

For a feature-first exercise, enter [Extrude or Revolve](EXTENTS.md), set limits and choose Sketch Section. After Finish Sketch, check the retained limits in the calling feature. The [Guide sequence](../WORKFLOWS.md) also covers section-first input.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
