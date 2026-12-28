# Extrude and Revolve · M010 and M011

Start **Extrude** or **Revolve** in Modeling. Select an earlier sketch or curve, use **Pick section face** on a planar face of the Work Part, or create a **Sketch Section** inside the command. **Finish Sketch** returns to the same feature and retains its limits. **Apply** or **OK** accepts a new internal sketch, the feature and newly declared expressions together. **Cancel** discards the preview.

**U21 quick check.** A new Extrude starts with **Infer Curves** and **Body type → Inferred**. For an unoffset open line, chain or spline this creates a sheet. A suitable closed planar section can produce a solid. The initial End is 25 mm or 1 inch. In the [two-leg example](../usability/U21-PATHS.html), clicking the first leg selects both. Change the in-view End to 5 mm and press Enter for a 100 mm² preview. OK commits it. A fork needs an explicit choice. Use the three dots on **Select Curve** to choose **Single Curve**. The active input then moves to **Select Section Edges**.

## Choose the section

**Pick section face** takes the outer and inner boundaries. A preselected planar face may instead start Sketch. To take its perimeter, cancel the nested sketch, choose **Planar Face Boundary** in the section rule and pick the face. A unique planar support must remain available after upstream changes. An ambiguous support requires another pick. The source face stays on its body unless a Boolean consumes it.

| Section region | How the profile is interpreted |
|---|---|
| All | Sweep the full section. For solids, nesting alternates between material and void. |
| Outer only | Keep the outermost closed loops and ignore their interiors. Loops must be separate or nested. |
| Inside point | Select **Region Boundary Curves**, then click inside the desired area. Edit Region X and Region Y in the local sketch or face frame. |
| Datum point | Choose a point reference. Its projection onto the profile controls the selected area as the design changes. |

A point selects one continuous area. For example, with two concentric circles pick between them for an annulus, or inside the smaller circle for a disk. With crossing circles, picking their overlap produces a lens. Geometry is divided at exact intersections on a temporary copy. The saved input remains a coordinate or point reference, so moving it to another area deliberately changes the result. Points on a boundary or outside the profile are invalid.

Point selection expects simple, closed, coplanar loops. Each picked region can use up to 32 loops and 512 edges for the planar split. Open branches and self-intersecting individual loops need editing first. For curves outside the default section plane, use a sketch, a matching face or a projected datum point.

## Control the wall

| Extrude → Offset | Result |
| --- | --- |
| None / Profile shift | Zero keeps the original shape. A signed nonzero shift resizes a supported closed profile. |
| Single-Sided | End offset sets the wall on one side in Ascend NX. For a shared open-path workflow with NX, choose Two-Sided with Start offset at 0. |
| Two-Sided | Enter Start offset and End offset. Tab moves to the next field. Enter inside the dialog can accept the extrusion. |
| Symmetric | Enter the distance on **each** side. A 0.5 mm value produces a 1 mm wall. |
| Total thickness | Enter the **whole** width. A 1 mm value gives 0.5 mm per side. |
| Two offsets (legacy) | Uses the earlier pair of signed distances. The second must exceed the first. Previously saved sides are preserved. |

For a new signed open wall, view the section from the tip of the extrusion arrow. A positive offset is on the right as you follow the path. **Reverse offset direction** changes the side without reversing travel. Reversing either the path or the extrusion also swaps the side. Reversing both restores it. Positive distances on a closed loop normally go outward. [Compare the 14 cases](../usability/U21-PATHS.html#nx-compare) for the supported open L.

Straight chains have mitered corners. An open line, straight chain or individual circular arc has square ends. Keep **Open profile** at **As drawn** to follow an open path. Choosing a closure method first can create a wall along the added edges. Half-plane cuts cannot be combined with wall offsets.

New Extrude walls use Solid. Choosing a wall while editing a plain sheet changes the preview to Solid. Removing the offset before accepting restores Sheet. A saved uncapped offset sheet retains its original geometry. Without a wall or closure, use Inferred or Sheet on an open profile. Explicit Solid blocks OK. See [the two differing NXOpen results](../usability/evidence/U21-offsets.json).

Thickness is measured in the section plane. Wall collapse, touching bands, overlapping material and a revolved profile crossing its axis are rejected. Thin sections support up to 128 independent paths. Closed offsets must preserve a valid loop per rail.

**Revolve example.** On ZX, draw a line from (0, 5) to (4, 5). Revolve it about the absolute Z axis through 180° with **Two offsets (legacy)** set to 0 mm and 2 mm. The result is a 4 mm long half-tube with 5 mm and 7 mm radii. The section line stays editable.

## Set the travel

**Value** uses signed distances for Extrude and angles for Revolve. **From Start** measures end travel from the start. **Symmetric** centers the total travel about the section. Reverse changes the positive direction while preserving expressions. For Revolve, a selected radial plane must contain the axis. The angular span cannot exceed one turn.

Extrude supports **Through All** and **Until Next** with selected target bodies. Next looks for a complete planar crossing and rejects partial or stepped contacts. Choose both through limits to extend past the targets on both sides.

**Until Selected** accepts a datum plane or a planar face. A bounded face must cover the terminating profile. **Until Extended** uses the underlying plane beyond the face boundary. Offsets are measured along the extrusion direction. For an inclined stop the actual end varies across the section. Both limits can be inclined. **From Start** follows an inclined start at a constant travel. Stops must remain ordered across the entire section. Use a section normal to travel and leave both draft angles at zero for inclined stops.

## Taper extrusion walls

Draft is a modeling option within Extrude. Positive expansion adds material at the outside and narrows openings. Circles make analytic conical walls and straight-sided convex polygons make planar walls. Closed inner loops and disjoint regions are supported. Curved blends, concave polygons, isolated open walls and individual edge-angle assignments are outside this method.

| Draft method | Reference and angle |
|---|---|
| Section | Keep the source profile unchanged at zero. Positive draft expands in the direction of travel and contracts in the reverse direction. |
| Start or End | Keep the chosen limit unchanged. The angle acts toward the opposite end. |
| Symmetric | Apply the same angle away from the section on each side. |
| Matched ends | The front angle sets the displacement at the positive limit. Use the same displacement at the negative limit so the two end profiles match. |
| Independent | Set the front and back angles separately. Either may be zero. |

The last three options with nonzero draft require travel on both sides of the section. Use limits other than **Until Next** with draft. Each angle must be strictly between −90° and +90° and must preserve valid material throughout the sweep.

Type a value such as `Web = 2 mm` in a field or callout, then use `3 * Web` for End. With independent draft, try `Front = 3 deg` and `Front / 2` for Back angle. Enter accepts the current callout, Escape restores it and Tab cycles visible inputs. Editing a named value updates dependent geometry.

## Reference and checks

[Siemens, Creating a sketch](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-creating-sketch/) describes using sketch profiles for extrusion and revolution. The installed NX 2406 public API reference in `NXBIN/managed/NXOpen.xml` documents section, limit, offset and Boolean controls on `Features.ExtrudeBuilder` and `Features.RevolveBuilder`. Extrude also exposes draft. The reviewed entries include `GeometricUtilities.FeatureOffset`, `Type`, `SimpleDraft.SimpleDraftType` and `MultiDraft`. These controls informed the options. The sign rules, total thickness, supported geometry and validation limits above describe this implementation.

Run the following in the project root.

```powershell
.\run.cmd test tests.extents.test_options tests.extents.test_extents tests.extents.test_extent_ui tests.integration.test_part_workflow tests.integration.test_continuous tests.accept_modeling.test_sections
```

The fixtures check calculated volumes and areas, exact region boundaries, selected face coverage, parameter edits, invalid previews, internal sketches, undo, native replay and STEP read-back. STEP transfers geometry. Native projects retain the feature history. These checks use the pinned FreeCAD and OCCT runtime. Independent NX return testing for these added options was not run here.

## Related work

For a section created inside the feature, follow [Finish Sketch](SKETCH.md) back into the same command. For a section traveling along a path, see [Sweep Along Guide](SWEEP-OPTIONS.md). Both workflows stay in the active Work Part.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
