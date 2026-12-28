# NX 2406 comparison · Curves and surfaces

**Update after the original audit.** The [current guide](SELECTION-GUIDE.md) and [U14](U14.html) now cover open sections joined from separate curve features, replacement and active inputs. [U15](U15.html) adds explicit wall sources, tangent growth, saved base collections and editable rim selection. [U19](U19.html) exercises wrapped rails and seams. [U20](U20.html) measures free-edge selection while the distance is visible. See the [U17 five-feature NX return](evidence/U17-surfaces.json). Historical gaps below describe the earlier build. These fixtures leave advanced laws, complex offsets and imported seams open.

**U21 follow-up.** See [the spline measurements](U21-SPLINES.html) and [open curves and wall offsets](U21-PATHS.html) for the later cases. The [next comparison](PARITY-PLAN.md) is queued for after the break. The original command matrix below remains a historical audit.
26 December 2026 · [Interaction checks](CURVE-INTERACTION.md) · [Selection intent](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/selecting_objects/xid1852418/uiu_selection_intent_ov.html) · [Search data](evidence/U7-curve-options.json)

**Scope.** The matrix contains 117 distinct Ascend command IDs, 47 under Curve and 70 under Surface including Trim Body. Shared construction, navigation and sketch-editor controls are reviewed separately. A row describes an action or recorded input, followed by a difference or a check still needed. It is not a pass count.

**Sources.** The [Siemens starting guide](https://www.siemens.com/en-us/products/designcenter/cad-software/new-user/) links to the [NX Modeling book](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.modeling/id1363307). The 112 distinct Siemens links in the matrix resolved to their named NX 2406 topics. The comparison also used the installed NX 2406 public managed API descriptions and Modeling ribbon registrations. The search data names 96 relevant public types and marks 21 cases where an exact class was not established. Related references are identified where the command differs. An API type alone does not establish gestures, licensing or visual equivalence.

**Ascend evidence.** The [current ribbon](../../src/ui/shell/ribbon.py), [catalog](../../src/ui/catalog.py), [previous panel inventory](evidence/B0.json) and command implementations establish the paths and input controls. Some controls appear only in particular modes. The [U7 gesture tests](CURVE-INTERACTION.md#reproduction) cover the interactions specified there. The earlier [five-surface benchmark](BASE-OPTIONS.md#five-surface-commands) covers additional geometry and failure cases. This audit did not run NX or remeasure the whole catalog. No vendor UI artwork or NX data files are included.

## Highest-value fixes

| Priority and command | NX reference and visible interaction | Ascend observation and next decision |
| --- | --- | --- |
| 1 · Studio Spline | [Continuity and movement](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/id653696/sspline_options_dialog.html). A through-point attachment can supply a tangent, curvature and flow. [Siemens’ tangency note](https://community.sw.siemens.com/s/article/How-NX-manages-spline-G1-tangency) explains why the attachment location matters. | Zero starter points. Two free picks preview an open curve. Right-click a numbered grip to inspect the end conditions. G3 matches the curvature derivative. The explicit G0 position choice is a requested Ascend addition. Next compare magnitude and radius input, attachment inference and moving poles on a constrained plane. |
| 1 · Composite Curve | [Selection and joining](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/id651976/ext_cur_op.html). The command distinguishes curve collection from fitting, joining and treatment of parents. | A single seed can grow an ordered chain. Two endpoint picks define Chain Between. Shift-click removes one member. The right-click menu exposes the current rules and review. Next compare exact intersection stops, closed-curve origins and the advanced fitting controls. |
| 2 · Swept | [Sections, guides and orientation](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651751/id653746/swept_options.html). Each station has a list entry and can have an origin. Up to three guide strings are supported. | Individual edge and feature rules preserve ordered inputs. Inspect the preview before changing a direction or origin. To combine several curves into one station, create a Composite Curve first. An inline chain collector would remove that extra step. |
| 2 · Through Curves | [End constraints and flow](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651691/id653801/fff_curve_options.html). Inspect first and last supports, the flow choice, alignment and rebuild. | Opposite edges of a single sketch yielded 240 mm² before and after row reordering. Verify point ends on complex rails and show the correspondence when the seam reverses. |
| 2 · Through Curve Mesh | [Primary and crossing rails](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651691/id653816/fff_mesh_options.html). The two lists define four end conditions, templates and intersection tolerances. | The fitted rectangle yielded 240 mm². Input review restores the active rails. A duplicate crossing edge is rejected. Add a direct visual pair between a crossing error and its two offending rows. |
| 3 · Law Extension | [Profile, vector or faces, laws and sides](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651686/id652861/fff_law_extens_dialog.html). Change station position and adjust end laws or their locks. | [Recorded examples](LAW-OPTIONS.md) cover draggable length and angle handles, fitting, projection and one-sided sewing. Next localize an unsatisfied corner or singular station directly on the profile. |
| 3 · Thicken | [Offsets, local treatments and failure data](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651701/id653776/fff_thick_sheet_op.html). Check the normal before assigning a second offset, pierced area or alternate thickness set. | [Recorded wall tests](ICONS-OPTIONS.md) demonstrate both limit handles, highlighted failures and repair thresholds. A region must stay inside one supporting face. Compare a region spanning a seam before offering that operation. |

## Selection and associativity

The [selection control checks](CURVE-INTERACTION.md#curve-selection-options) cover angle tolerance, single-feature chaining, unique tangential circular arcs and sheet boundaries. These choices expand the selected geometry. Connected sections and non-default tangent-angle results save their explicit references. They do not automatically enlist new neighbors on regeneration. Edge Blend and Chamfer preserve their original dynamic Tangent behavior at the default tolerance. Stop at Intersection still requires exact partial-edge references.

## Ribbon findings

- The installed Curve template starts with Construction, Base, Advanced, Derived, Edit and Non-associative. The Modeling profile adds Composite Curve to Derived. The current Ascend grouping follows this sequence, with additional sketch shortcuts. Arc and Circle have separate launchers in Ascend. The reference uses one shared action and a point drop-down. The NX Draw Shape overlay lacks a verified counterpart here.
- Surface starts with Construction, Base, Combine, Edit and Realize Shape. The first ten direct Base actions follow the registered sequence. Ascend also exposes Sweep Along Guide, Tube and Revolve directly. NX registers the first two in the sweep gallery. [N-Sided Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651691/id653021/n_sided_op_triang.html) and [Four Point Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651721/id652671/fff_4_pt_surf_op.html) need explicit coverage decisions. A generic fill or grid operation cannot establish either workflow.
- The group headings below describe the Ascend paths inspected in this pass. A third level generally sits under More. Role, screen width and customization can alter visible placement. Exact icon order on the owner's personal NX role, transient hover visuals and native menu timing are pending direct observation.

## Command matrix

Each row links to a Siemens topic. A request to verify something indicates incomplete evidence. The compact [JSON data](evidence/U7-curve-options.json) preserves the same observed action and follow-up with the corresponding public type where available.

### Curve › Base

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Point Set](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/id653211/point_set_op.html) `point_set` | Choose a curve, spline, face or intersection. Set stations, spacing or a UV grid. | Check point isolation and the live preview when switching the distribution. |
| [Line 3D](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/id652116/crv_assline_dialog.html) `curve_line` | Place endpoints or use references, tangency, an angle, an axis and endpoint limits. | Compare automatic start and end inference when users click without preselecting a mode. |
| [Arc 3D](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/id652056/crv_assarc_dialog.html) `curve_arc` | Pick three points, a center or a chord. Switch radius, diameter and arc side. | NX groups Arc and Circle. Ascend exposes two command entries. |
| [Circle 3D](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/id652056/crv_assarc_dialog.html) `curve_circle` | Set a center, size, contacts or three points. Optional trimming exposes arc limits. | Unify the Arc and Circle launcher while preserving both construction paths. |
| [Studio Spline](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/id653696/sspline_options_dialog.html) `studio_spline` | Start empty. Place or drag numbered points, choose either endpoint and inspect G badges and curvature comb. | NX also exposes magnitude, radius, inferred attachment and projection controls. Explicit G0 is an Ascend choice. |
| [Text on Path](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/id653761/crv_text_to_geom_options.html) `text_curve` | Enter text, height, spacing, plane and optional path. Change writing direction. | Verify placement directly on faces, kerning and face-relative vertical orientation. |
| [Ellipse 3D](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid1979918/xid1185628/points_curves_crv_elps.html) `ellipse` | Place the center or axis points, set radii and rotation, then choose trim limits. | The consulted NX ellipse topic is legacy. Verify its current launcher and constraints separately. |
| [Point on Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/xid1185289/com_tool_com_ptcon_d.html) `curve_point` | Choose a curve and a normalized parameter. Reverse the measuring direction. | Compare arc-length, parameter and endpoint inference in the NX point constructor. |

### Curve › Advanced

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Curve on Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/id642131/shp_curve_on_surf_dialog.html) `curve_on_surface` | Pick a face and stations. Use UV values, waypoints, radius and the seam option. | Verify on-face spline constraints and inferred directional attachments. |
| [Helix](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/id652731/crv_helix_op.html) `helix` | Choose an axis or guide. Adjust pitch, size, taper, direction, turns and path limits. | Compare variable law transitions and the first-turn orientation preview. |

### Curve › Advanced › Advanced

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Conic](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/xid379295/xid379287.html) `conic` | Specify the frame, defining points and weight. | NX offers coefficient and slope combinations. Add explicit construction choices and analytic checks. |
| [Law Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/id652851/crv_law.html) `law_curve` | Enter coordinate laws, parameter bounds, sampling intervals and tolerance in a frame. | Check law-curve references and direction feedback in addition to numeric equations. |
| [Spine Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/xid1284917/xid1104450.html) `spine_curve` | Choose sections and a method to locate their centers. | NX also exposes a start point, through-plane ordering and alternate solutions. |
| [Fit Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/xid300829/xid379398.html) `fit_curve` | Enter points in a reference frame and set a fitting tolerance. | Add explicit line, circle and ellipse targets with a preview of rejected points. |

### Curve › Derived

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Project Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/id653236/crv_proj_op.html) `project_curve` | Select a source, a plane or face and a projection direction. | Compare point, nearest-hit, equal-arc and gap-bridging choices before claiming the full dialog. |
| [Intersection Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/id652816/crv_intrsct_op.html) `intersection_curve` | Select two supports or substitute a plane. Inspect the resulting edges. | Test grouped face collections and how each set is retained during repeated picks. |
| [Shadow Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/xid1665260/xid1665263.html) `shadow_curve` | Select a body, plane and outline detail. Keep or consume the parent. | Verify point light, vector light and clipping masks on multiple bodies. |
| [Offset Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/id653036/crv_offset_op.html) `offset_curve` | Choose a planar path and enter the distance. | NX includes draft, law-driven and axial cases. Add mode-specific direction previews. |
| [Offset Curve in Face](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/id653061/crv_offset_inface_options.html) `offset_in_face` | Choose the source and supporting face, enter the distance and reverse the side. | Add per-section variable laws and an inspectable flow direction. |
| [Bridge Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/id651911/crv_bridg_dialog.html) `bridge` | Pick each support independently as one edge, a feature or a point. Edit endpoint orders and drag tangent handles. | Check surface-isoparametric directions, radius constraints, template curves and micropositioning. |
| [Composite Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/id651976/ext_cur_op.html) `composite` | Pick a rule, highlight an ordered chain, reverse rows, inspect joins and switch between inputs and result. | Add a closed-path origin picker. Cross-part parents, timestamp locking and self-intersection policy require separate work. |

### Curve › Derived › Blend

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Curve Fillet](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/id651956/circ_blend_crv_op.html) `blend_curve` | Choose two curves, a radius and independent direction reversals. | The circular-blend reference also offers cylinder and direction controls. Verify the geometric correspondence. |
| [Blend Curve on Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/xid2291077/xid2291080.html) `surface_fillet_curve` | Select a face and two curves, set radius and trim behavior. | Check locking the radius, selecting a complementary arc and locating a solution by point. |

### Curve › Derived › From Curve

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Combined Projection](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/id651966/combined_proj_op.html) `combined_projection` | Pick two sources and a projection axis for each. Choose whether to keep inputs. | Compare independently inferred normals, origins and fitting tolerances. |
| [Wrap / Unwrap Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/id654051/wrap_unwrap_curve_op.html) `wrap_curve` | Choose wrap or unwrap, a source path, face, plane, seam and station. | Confirm cut-line behavior across seams and support for projected point inputs. |

### Curve › Derived › From Body

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Isoparametric Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/id1325697/id1325702.html) `iso_curve` | Choose a face, direction and parameter. | NX offers both directions and multiple placements. Add spacing and through-point controls. |
| [Isocline Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/xid1118881/xid1118901.html) `isocline_curve` | Choose the face, axis and a single angle or a range with intervals. | Check curve optimization and angle-deviation previews on trimmed faces. |
| [Section Curves](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/id653426/crv_ection_curve_op.html) `section_curve` | Set a starting plane, count and pitch to section a target. | Compare radial planes and stations normal to a selected path. |
| [Virtual Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/id801992/extract_virtual_curve_dialog_box.html) `virtual_curve` | Choose a target face and virtual-curve type. | Verify revolved, blend, tube and intersection cases independently. |
| [Revolved Outline](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/xid2021300/xid2021301.html) `revolve_outline` | Identify the target, axis and plane. Reverse the side and set the fit tolerance. | Verify exclusion-face selection and multiple target bodies. |
| [Extract Edge](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651511/id652536/feat_xtrct_op.html) `extract_edge` | Pick edges or a face on the target. Inspect the extracted curves. | Extract Geometry is a related command family. A dedicated NX edge builder was not established. |

### Curve › Derived › Copy

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Mirror Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/id652956/mirror_curve_op.html) `mirror_curve` | Choose a source and mirror plane. | Check inline creation of a new plane and source-retention choices. |

### Curve › Derived › Offset

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Offset in Space](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/xid610079/xid610088.html) `offset_3d` | Set frame displacements or use an along-path distance. | Check the reference-view direction, reverse-side toggle and advanced curve fitting. |
| [Scale Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/xid1206245/xid1206247.html) `scale_curve` | Choose a source, coordinate system and scale factor. | Add nonuniform XYZ factors, a reference point and point input where supported. |

### Curve › Edit

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Trim Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651556/id653916/trim_curve_op.html) `trim_curve` | Choose the source and a boundary or limits. Pick the branch to keep. | Compare multiple boundary sets, extended intersections and a dashed-original preview. |
| [Set Arc Length](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651556/id652101/edtcrv_curve_length_op.html) `arc_length` | Select a curve, enter a length and reverse the measuring end. | Verify incremental versus total length and symmetrical extension from both ends. |
| [Extend Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651556/id653916/trim_extend_rt.html) `extend_curve` | Choose an end, continuation rule and distance. | Compare the NX extension methods on splines with trimmed endpoints. |
| [Reverse Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/id654176/feat_sel_intent_toolbr.html) `reverse_curve` | Select a curve to reverse its orientation. | The selection reference addresses direction. A separate NX ribbon counterpart was not verified. |
| [Rebuild Spline](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/xid300829/xid379398.html) `rebuild_spline` | Adjust degree, pole count and tolerance, optionally preserving end tangents. | Fit Curve is related. Verify the exact NX rebuild command and curvature diagnostics. |

### Curve › Edit › Smooth

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Smooth Chain](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651556/xid638536/xid638540.html) `smooth_chain` | Select an existing path and set a smoothing tolerance. | Expose protected segments, desired continuity and optional transition fillets. |

### Curve › Non-associative

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Parabola](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/xid1185629/points_curves_crv_parab.html) `parabola` | Set the plane, origin, focal distance and trim interval. | Compare orientation and endpoint prompts. Ascend still retains its native feature history. |
| [Hyperbola](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/xid1185630/points_curves_crv_hyperb.html) `hyperbola` | Set the plane, center, two size values, interval and direction. | Verify branch selection and asymptote display before claiming visual parity. |
| [Divide Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651556/id652301/divide_curve_op.html) `divide_curve` | Pick a single edge or whole path, then choose spacing, percentages, objects, points, knots or corners. Markers locate cuts. | Check explicit two-point and point-with-vector boundary construction. Ascend keeps editable inputs. |

### Curve › Non-associative › Shape

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Shape by Template](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651556/id642281/shp_shape_by_template_dialog.html) `shape_template` | Select the target and template. Adjust influence, twist and maximum deviation. | Check how refitting and editing a copy affect the source and its dependents. |

### Curve › Non-associative › Smooth

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Smooth Spline](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651556/id653601/edtcrv_smooth_spline_dialog.html) `smooth_spline` | Select a spline, set strength and tolerance and optionally preserve the tangents. | Compare curvature variation, limited parameter ranges and separate start and end locks. |
| [Simplify Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/crv_simplify.html) `simplify_curve` | Select the source and a simplification tolerance. | Verify segment recognition, residual errors and retention of the original curve. |
| [Optimize Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/xid875445/xid875450.html) `optimize_curve` | Control degree, pole budget, angle and distance tolerances and tangent preservation. | The 2D optimization reference includes a destination CSYS and sketch creation. Verify that workflow separately. |

### Surface › Base

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Extrude](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651611/id652566/feat_extrude_dialog.html) `extrude` | Select a sketch, planar face or bounded region. Edit limits, direction and output without leaving the part. | Verify nested section editing and in-view direction controls when several regions share edges. |
| [Swept](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651751/id653746/swept_options.html) `swept` | Collect ordered sections and up to three guides. Adjust spine, orientation, laws and rebuild. Review the proposed sheet or solid. | Add a multi-segment station collector and compare explicit Add New Section and Add New Guide actions. |
| [Through Curves](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651691/id653801/fff_curve_options.html) `through_curves` | Pick individual rails or whole features in order. Reorder, reverse, choose seams, end conditions, flow, rebuild and output. | Verify a mixed curve-and-point station, precise flow glyphs and construction-specific continuity conflicts. |
| [Through Curve Mesh](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651691/id653816/fff_mesh_options.html) `curve_mesh` | Build primary and crossing lists. Review intersection errors, four boundary conditions, emphasis and directional rebuilds. | An ambiguous crossing is rejected. Compare origin handles, per-rail visibility and boundary continuity on complex curved supports. |
| [Edge Blend](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651631/id652356/feat_edgeblend_dia.html) `fillet` | Pick target edges and a rule, enter radius controls and review the blend. | Verify the NX cross-section, corner treatment and continuity matrix on branching selections. |
| [Face Blend](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651631/id652586/faceblend_op.html) `face_blend` | Select support faces, blend type, radius stations and stops. | Verify two-face, three-face and feature-intersection collectors individually. |
| [Offset Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651701/id653106/offset_surf_op.html) `offset_surface` | Choose a sheet or face target and signed distance. | NX provides several offset sets and result grouping. Verify local sets and partial failure controls. |
| [Thicken](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651701/id653776/fff_thick_sheet_op.html) `thicken` | Select sheets or faces, edit two signed offsets, assign pierce and variable regions, review failed faces and set Boolean output. | Local closed boundaries must fit one face. Verify shared-edge regions and complex gap repair separately. |
| [Studio Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651691/id642321/shp_studio_surf_options.html) `studio_surface` | Choose sections, boundary edges, continuity, direction and influence. | Compare independent primary and guide collections, origin handles and guide rebuilds. Restrict equivalence claims to tested configurations. |
| [Law Extension](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651686/id652861/fff_law_extens_dialog.html) `law_extension` | Choose a curve and vector or face supports. Place stations, drag length or angle handles, control side, fit and miter. | General concave corners and singular supports remain restricted. Two-sided sewing and complex self-crossing strings require additional work. |
| [Sweep Along Guide](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651751/id653736/sweep_along_guide_op.html) `sweep` | Collect a section and guide. Continue connected inputs, set offsets, tolerances, Boolean mode and output. | Compare section flow, point attachment and stopping behavior at an intersection. |
| [Tube](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651751/id653931/feat_tube_op.html) `tube` | Pick a guide, then set bore, diameter or wall thickness, limits and output. | Check tolerance placement and preview of a hollow section at bends. |
| [Revolve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651611/id653366/revolve_options.html) `revolve` | Choose a section or region and axis, then edit angles, limits and solid or sheet output. | Check axis inference and region updates after changing the active section. |

### Surface › Base › Sweep

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Styled Sweep](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651751/id642361/shp_sweep_options.html) `styled_sweep` | Choose a guide and supporting edges. Set continuity, influence and reversal. | Verify one-guide touch and orientation modes, a second guide and inserted sections. |
| [Variational Sweep](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651751/id654011/vsweep_op.html) `variational_sweep` | Use a guide and three diameter values with orientation, range and tolerance controls. | NX can use a sketch section. The current varying diameter is a narrower construction. |
| [Section Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651751/id653441/fff_sect_common_op.html) `section_surface` | Set two sections, an axis, height and orientation. | Compare conic, circular, cubic and linear construction families and their separate controls. |
| [Swept Volume](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651751/xid1168693/xid1168698.html) `swept_volume` | Choose a moving body and path to create an envelope. | Compare explicit tool reference points, orientation lock and Boolean targets. |

### Surface › Base › Mesh

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Ruled Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651691/id653406/fff_ruled_options.html) `ruled` | Pick two sections. Reverse the second to change correspondence. | Check point ends, closed origins, alignment and preserve-shape choices. |

### Surface › Base › Blend

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Advanced Face Blend](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651631/id791092/id791147.html) `advanced_face_blend` | Choose supporting geometry, endpoint heights and influences, continuity and direction. | Aesthetic Face Blend is a comparison target. Validate rolling-ball and spine-based orientation separately. |
| [Styled Blend](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651631/id642336/shp_blend_options.html) `styled_blend` | Select the supporting edges and choose shoulder, height, influence and continuity. | Compare law, curve and profile controls with independent face-chain directions. |
| [Bridge Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651631/id651896/xid2056965.html) `bridge_surface` | Bridge two edge selections with a continuity and shape influence. | Check separate continuity at each edge, partial ranges and tangent-magnitude laws. |
| [Blend Corner](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651631/xid727958/xid727965.html) `blend_corner` | Select the target and edges and enter a radius. | Compare explicitly picked limit curves, intersection planes and center controls. |
| [Styled Corner](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651631/id642351/shp_corner_options.html) `styled_corner` | Choose the corner side, perimeter lock, height and continuity. | Validate three separately selected blends and the trim curves for their base faces. |

### Surface › Base › Fill

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Through Points](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651721/id653831/fff_pts.html) `through_points` | Enter an ordered point grid and columns. Select point interpolation or pole definition. | Verify row direction indicators, duplicate stations and pole-grid editing. |
| [Fill Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651721/xid727915/xid727774.html) `fill` | Choose boundary sections and preview a filling sheet. | Compare per-edge G0 to G2 constraints, shape controls and interior guide influences. |
| [Bounded Plane](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651721/id651886/fff_bound_op.html) `bounded_plane` | Choose planar boundaries and inspect the resulting sheet. | Test disjoint outlines and nested loops with explicit region feedback. |
| [Patch Openings](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651721/id653171/patch_opg_op.html) `patch_openings` | Identify opening edges on a target and choose the output. | Compare mesh, quilt, N-sided, edge removal and notch-specific patch choices. |
| [Ribbon Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651721/id653386/ribbon_builder_op.html) `ribbon_surface` | Select a guide, reference axis and width. | Check angle, offset-view inference and independent direction reversals. |

### Surface › Base › Fit

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Point Cloud](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/xid1170628/xid1170627.html) `point_cloud` | Load samples and inspect the point count and coordinate bounds. | Check deferred loading, named clipping boxes and visibility during part reopen. |
| [Rapid Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid617292/xid1336594/id642261/shp_rapid_surfacing_options.html) `rapid_surface` | Choose sampled geometry and inspect fit diagnostics in the faceted task. | The NX workflow draws network curves on a facet body. Verify comparable interactive tools before claiming parity. |
| [Fit Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid617292/xid1336594/xid434058/xid384624.html) `fit_surface` | Enter a point grid, pole counts, frame and tolerance. | Compare analytical targets such as plane, cylinder, sphere and cone, including deviation feedback. |
| [Reverse Engineering](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid617292/xid1371156/xid1340401.html) `reverse_engineering` | Choose sample geometry and inspect fitted normals, radii and point-distance diagnostics. | Reverse Engineering in NX spans multiple commands. Avoid equating one fitting panel with the whole workflow. |

### Surface › Base › Offset

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Variable Offset Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651701/id654001/id1457446.html) `variable_offset_surface` | Set start, middle and end distances along the selected parameter direction. | Compare independently editable corner offsets and keeping the original parameterization. |
| [Variable Offset Face](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651701/xid1286421/xid1104290.html) `variable_offset_face` | Pick a face and vary offset along U or V with a middle distance. | Verify panel and pad modes, boundary regions and transitions to adjacent faces. |

### Surface › Base › Flange

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Extend Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651686/id652521/id1456277.html) `extend_surface` | Pick edges, an extension mode, a distance and output behavior. | Check corner picks, percentage extension and the effect on surface parameterization. |
| [Surface Flange](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651686/id642296/shp_sflange_options.html) `surface_flange` | Choose the target edges and enter a distance and angle. | Silhouette Flange offers gap and law controls. A constant flange is a limited comparison. |

### Surface › Base › Midsurface

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Mid Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651721/fff_midsurf_ov.html) `mid_surface` | Select two faces or supports, set ratio, reverse orientation or specify thickness. | Compare automatic pairing, search distance and stitched output on mixed wall thicknesses. |
| [Bisector Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651721/fff_midsurf_ov.html) `bisector_surface` | Choose two supports and reverse the bisector when needed. | The installed ribbon registers a bisector. The linked midsurface topic only supplies related context. |

### Surface › Combine

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Combine Sheets](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651521/xid1303156/xid1303267.html) `combine_sheets` | Select sheets and regions, choose the operation, merge behavior and tolerance. | Compare connected-only filtering, volume discovery and interactive region highlighting. |
| [Trim Sheet](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651761/id653861/fff_trmsht_op.html) `trim_sheet` | Choose a target and trimming tools. Set projection, retained regions and a witness point. | Verify projection on both sides and use of target edges as boundary tools. |
| [Extend Sheet](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651761/xid842039/xid847275.html) `extend_sheet` | Pick edges and enter a distance or limiting plane with offset. Review merging and output. | Check extension shape, side-edge treatment and nonplanar limits. |
| [Trim and Extend](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651761/id653881/fff_trimextend_dia.html) `trim_extend` | Select target geometry and a tool, then choose trim or extension limits and combination. | Compare make-corner behavior and independent preview arrows on target and tool. |
| [Sew](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651521/id653506/feat_sew_op.html) `sew` | Choose sheets and tolerance, inspect gap repair and choose sheet or solid output. | Verify common-face search, tangency checks and independent retention of target and tool. |

### Surface › Combine › Trim

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Snip Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651736/id642311/shp_snip_surf_dia.html) `snip_surface` | Select the surface and cutting guide, then choose which side to keep. | Compare surface, plane and isoparametric tools plus two-sided projection. |
| [Untrim](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651761/id653966/untrim_op.html) `untrim` | Select the target and inspect its recovered support. | Compare per-face selection, associativity and original visibility. |
| [Delete Edge](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651761/id1245428.html) `delete_edge` | The panel exposes a target selector. | Verify individual edge picking and simplification feedback on a sheet with several boundaries. |
| [Trim Body](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651761/id653896/trim_body_op.html) `trim` | Select the target and tool and choose the retained side. Preview the retained volume. | Compare inline plane construction, inferred limits and curved tool selection. |

### Surface › Combine › Combine

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Unsew](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651521/id653956/unsew_op.html) `unsew` | Select a target to separate its sheet geometry. | Check selected-face versus selected-edge tools, original retention and connected-face grouping. |
| [Quilt](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651521/id653281/edit_quilt.html) `quilt` | Choose sheets, a gap policy and tolerance. | The NX reference includes driver and projection choices. Compare mesh-driven and self-refit behavior. |
| [Extract Face](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651511/id652536/feat_xtrct_op.html) `sheet_faces` | Select target faces using the current face rule to produce a sheet. | Compare source layer, parent display, body extraction and cross-part associativity. |

### Surface › Edit

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Interactive Forming](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651736/id911207/id911213.html) `interactive_form` | Choose a target and set the direction, center, influence radii and height. | Compare face-finder input, curve shaping and control handles with NX I-Form. |
| [Match Edge](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651736/id642226/shp_match_edge_dialog.html) `match_edge` | Select boundaries, set continuity and influence, then limit movement or extension. | Compare pole management and independent edge-range editing on curved supports. |
| [Edge Symmetry](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651736/id720551/edge_symmetry_options.html) `edge_symmetry` | Choose a target and plane, then set alignment and tolerance. | Check offset, degree, patches and endpoint locks on a single picked edge. |
| [Move Pole](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651736/id642406/shp_x_form_dialog.html) `surface_pole` | Select a surface pole by row and column and change its XYZ displacement. | X-Form includes a broader graphical control net. Verify multi-pole selection and proportional motion. |

### Surface › Edit › Shape

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Overcrown](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651736/id652691/create_freeform_fff_global_shaping_function/fff_global_shapingfnc_pt_crv_ht.html) `overcrown` | Set a target, direction, height and continuity. | Compare a boundary section and control surface with the current height-driven shape. |
| [Global Deformation](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651736/id1007137/id1007144.html) `global_deform` | Adjust direction, displacement, fixed side and easing on a target. | NX also uses formability results and point data. Verify deformation transfer independently. |
| [Flatten and Form](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651736/xid1119985/xid1119991.html) `flatten_form` | Set form action, curvature radius, direction and original retention. | Compare fixed elements, cuts, reuse and a distortion map on non-developable sheets. |
| [Heal Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651736/xid2019665/xid2015996.html) `heal_surface` | Select a sheet, apply a tolerance and inspect the repaired result. | Check explicit gash versus internal-edge treatment and locked faces. |

### Surface › Edit › Direction

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Reverse Normal](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651736/edtfre_reverse_norm.html) `reverse_surface` | Choose the target and reverse its normal. | Compare direction markers on multi-face sheets before and after reversal. |
| [Change UV](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651736/xid608938/xid615813.html) `change_uv` | Select a target and choose which parameter to reverse or exchange. | Verify on-screen U and V markers and downstream trim preservation. |

### Surface › Edit › Boundary

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Enlarge Surface](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651736/id652511/fff_enlarge_options.html) `enlarge_surface` | Set start and end extensions independently in U and V. | Check coordinated resizing, reset and direction feedback on a trimmed face. |
| [Untrim and Extend](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651761/id653966/untrim_op.html) `untrim_extend` | Recover the underlying surface and extend its four parameter limits. | Untrim is a related article. Verify the combined command and its extension order independently. |
| [Edit Boundary](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651736/id652456/edtfre_sheet_error.html) `edit_boundary` | Choose a boundary side or edges and set the affected fraction. | Replace Edge is related. Check curve projection, edit-copy and face-selection behavior. |
| [Change Edge](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651736/id651931/edtfre_edge.html) `change_edge` | Choose boundary edges and a guide. Set direction and continuity. | Compare trim validity and endpoint behavior on a multi-edge boundary. |
| [Split Patches](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651736/xid603752/xid603756.html) `split_patches` | Choose U or V and a parameter to split the surface. | NX exposes patch removal and original visibility. Check whether the same patch decomposition is available. |

### Surface › Edit › Smooth

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Regularize Poles](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651736/id653591/edtfre_polereg_dialog.html) `regularize_poles` | Adjust regularization strength and allowed deviation. | Compare selected-pole-only smoothing, boundary constraints and a movement vector. |
| [Refit Face](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651736/id653306/refit_face_op.html) `refit_face` | Fit the target using U and V pole counts and tolerance. | Check fit-to-target, constrained edges and independent result copies. |
| [Change Degree](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651736/edtfre_deg.html) `change_degree` | Set U and V degrees and a geometric tolerance. | Check degree reduction, visual error feedback and continuity at neighboring faces. |
| [Change Stiffness](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651736/edtfre_stiff.html) `change_stiffness` | Choose a pole index and adjust its stiffness. | Verify how neighboring poles respond and whether a boundary can be locked. |

### Surface › Realize Shape

| Ascend command and reference | Inputs and feedback | Difference or pending check |
| --- | --- | --- |
| [Subdivision Shape](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid1564455/xid1663233/xid1663237/xid1663264/xid1663267.html) `subdivision_shape` | The faceted task exposes a cage result with face and volume diagnostics. | NX Realize Shape is a larger environment. Compare cage subdivision, extrusion, joining and deformation separately. |
