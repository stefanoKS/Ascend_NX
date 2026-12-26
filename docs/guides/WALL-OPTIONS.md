# Draft Faces and Shell

These two Modeling commands change one solid in the Work Part. Search for **Draft Faces** or **Shell**, or edit an existing feature in the Part Navigator. The panel shows affected occurrences when the part is shared.

**Pick wall**, **Pick opening** and **Pick local wall** briefly show the input solid, even when you edit a feature that consumed it. Pick a face, choose a result in Quick pick when needed, or press the same button again to resume the preview. Use **Clear** to replace the initial face selection. The plus control next to a list adds the face chosen in its menu. Changing the target clears the old face sets and local values.

Enter a dimension in its panel field or directly in the view. For example, enter `Wall = 2 mm` in **Thickness** and `Rim = 1.5 * Wall` in a local thickness. Right-click a dimension for the expression menu. Existing names are links. Change their formulas in Expressions. **Apply** commits one change and keeps the same feature open for editing. **OK** commits and closes. **Cancel** discards changes since the last commit, including uncommitted expressions.

## Draft Faces · M020

1. Choose the walls that should taper. **All qualifying walls** rebuilds the set from the input geometry and pull direction each time. This can include bores. For an individual angle, use **Pick local wall**. This also adds a wall to an explicit selection.
2. Choose a stationary **Plane** from a datum or planar support. By default its normal supplies the pull direction. You can instead use an axis or **Pick normal** on another planar face. **Edge** uses the plane through a straight edge or circular rim perpendicular to the specified pull. Pick the axis or a face normal explicitly in this case.
3. **Reverse pull** reverses the direction. **Plane offset** moves the stationary section along the resulting direction. The section must meet each selected wall. A positive draft narrows an outside wall and enlarges a bore in the pull direction. A negative angle reverses the taper.
4. Leave **Draft both sides of the plane** off for a continuous taper across the section. Turn it on to draft away from the parting plane on each side. Clear **Equal angles** to specify the other side separately. The first local angle applies along the pull and the second applies opposite it. Zero can leave one side straight.
5. Check the section and volume. On a 40 × 30 × 10 mm block at the origin, choose Right, the absolute XY plane, a 5 mm offset and 5° draft. A continuous taper keeps the volume at 12,000 mm³. Equal drafting on both sides gives about 11,934.38 mm³.

The supported planar walls are exterior polygonal faces parallel to the pull, without inner loops. An inclined stationary plane preserves its intersection with each selected wall. The pull must cross that plane. Round walls must be complete cylinders or bores with two circular rims, with the pull parallel to the cylinder axis and perpendicular to the stationary plane. A successful result has one valid closed solid. Intersecting tapers, lost neighbors, interrupted cylinders and ambiguous references can require a smaller angle or a different selection.

Angles are constant within each face and side. Tangent propagation, angle laws along a wall, nonplanar parting surfaces and automatic angle recommendations are outside this implementation.

## Shell · M021

1. Pick one or more planar openings. Adjacent openings can form a cutaway. Opposite openings can form a tube. **Closed cavity** keeps the outside enclosed and ignores the opening list.
2. Set a positive default thickness. The default inward offset retains the outside dimensions. **Build outward** retains the inside dimensions. **Center on original walls** places half the thickness on either side.
3. Choose **Intersection** for intersected wall supports. **Round** uses the kernel's rounded offset joins on applicable corners with uniform thickness. An inward offset on a convex box can still have sharp intersections.
4. Use **Pick local wall** on a retained plane or cylinder to override its thickness. Use × to return to the default. Local thicknesses require **Intersection**. A face cannot be both an opening and a retained wall.
5. Try the same 40 × 30 × 10 mm block with Top open and a 2 mm default. The inward shell has 4,512 mm³ of material. Setting the Right wall to 3 mm leaves an internal width of 35 mm and 4,720 mm³ of material.

Local offsets rebuild the inner and outer envelopes and check planar locations, cylinder radii and cavity volume. Reduce the thickness if walls collapse, meet a hole, form a disconnected result or leave no cavity. Complex blends and freeform offsets depend on the geometry kernel. There is no automatic repair of self-intersections or surface approximation option.

## Associations and checks

The project stores support identities and expressions. The face and edge numbers in menus identify the current view only. Principal faces, unambiguous cylindrical supports and an edge between two identifiable faces can survive upstream edits. Some other edges require the original geometric witness to remain on the edge. Reselect a missing or ambiguous support. Existing single-face projects remain readable. Each feature accepts up to 64 local rows. The panel edits every row and the view shows up to five local rows alongside the applicable common dimensions.

Run the focused checks from the project root.

~~~powershell
.\run.cmd test tests.wall_options.test_kernel tests.wall_options.test_window tests.detailing.test_kernel
~~~

The tests measure solid volumes, wall positions and taper angles, pick geometry in the Qt window, exercise named dimensions, check rejection and cancellation, undo and redo, resize upstream features and reopen native files. The STEP read-back checks the resulting solids and their volumes. Keep the native project to edit feature history. These local checks do not establish interoperability with an independent NX reader.

## Option references

Siemens describes choosing the draw direction and drafted faces in [Automatic draft calculation in NX](https://blogs.sw.siemens.com/designcenter/auto-draft-calculation-nx-jan-2024/). Its [introduction to synchronous technology](https://blogs.sw.siemens.com/news/Basics-of-Synchronous-Technology-in-NX/) discusses preserving wall thickness during later edits. The history-based Shell command here remains separate from Adaptive Shell.

The public NX 2406 managed API reference in `NXBIN/managed/NXOpen.xml` documents `NXOpen.Features.DraftBuilder` options for stationary and parting references, direction, face sets and two-sided angles. Its `ShellBuilder` documents removed-face selection, default thickness and reversal, local face thicknesses, tolerances and surface approximation. The supported subset and additional local controls are described above. No NX installation is required to build or use these features.

## Related work

Recheck selected openings after an upstream [edge treatment](EDGE-DETAILS.md) changes. For a sheet representing the middle of a wall, see [Mid Surface](SURFACE-OPTIONS.md#mid-surface). Draft Faces changes solid geometry. Drawing production remains deferred.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
