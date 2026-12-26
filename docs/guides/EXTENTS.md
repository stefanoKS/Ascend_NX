# Extrude and Revolve · M010 and M011

Start **Extrude** or **Revolve** in Modeling. Select an earlier sketch or curve, use **Pick section face** on a planar face of the Work Part, or create a **Sketch Section** inside the command. **Finish Sketch** returns to the same feature and retains its limits. **Apply** or **OK** accepts a new internal sketch, the feature and newly declared expressions together. **Cancel** discards the preview.

## Choose the section

A face pick uses its outer and inner boundaries. A unique planar support must remain available after upstream changes. An ambiguous support requires another pick. The source face remains on its original body unless that body is consumed by a Boolean operation.

| Section region | How the profile is interpreted |
|---|---|
| All | Sweep the full section. For solids, nesting alternates between material and void. |
| Outer only | Keep the outermost closed loops and ignore their interiors. Loops must be separate or nested. |
| Inside point | Select **Pick region in view**, then click inside the desired area. Edit Region X and Region Y in the local sketch or face frame. |
| Datum point | Choose a point reference. Its projection onto the profile controls the selected area as the design changes. |

A point selects one continuous area. For example, with two concentric circles pick between them for an annulus, or inside the smaller circle for a disk. With crossing circles, picking their overlap produces a lens. Geometry is divided at exact intersections on a temporary copy. The saved input remains a coordinate or point reference, so moving it to another area deliberately changes the result. Points on a boundary or outside the profile are invalid.

Point selection expects simple, closed, coplanar loops. Each picked region can use up to 32 loops and 512 edges for the planar split. Open branches and self-intersecting individual loops need editing first. For curves outside the default section plane, use a sketch, a matching face or a projected datum point.

## Control the wall

| Profile offsets | Result |
|---|---|
| Single | Zero keeps the original shape. A signed nonzero value resizes a single closed profile. |
| Symmetric | Enter the **total** wall thickness. Half lies on either side of the path. |
| Two offsets | Enter two signed distances. The second must exceed the first. For a one-sided wall set one distance to zero. |

Positive offsets go outward around a closed loop. They go left along an open path as viewed from the positive normal of the section. A straight chain uses mitered corners. An open line, straight chain or individual circular arc uses square ends. Keep **Open profile** at **As drawn** to follow an open path. Choosing a closure method first also creates a wall along the added edges. The two half-plane cut modes are incompatible with wall offsets.

For a solid, closed loops produce separate bands. Sheet output sweeps their rails, including the returns at open ends. Thickness is measured in the plane of the section. Wall collapse, touching bands, overlapping material and a revolved profile crossing its axis are rejected. Thin sections support up to 128 independent paths. Closed offsets must preserve one valid loop per rail.

**Example** — On ZX, draw a line from (0, 5) to (4, 5). Revolve it about the absolute Z axis through 180° with **Two offsets** set to 0 mm and 2 mm. The result is a 4 mm long half-tube with 5 mm and 7 mm radii. The section line remains editable.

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
