# Individual command checks

The [last verified build](evidence/regression.json) recorded a specific example for **306 of 306** M1–M4 commands. The earlier [39 M0 checks](M0.md) are tracked separately. [Download the measurements](evidence/actions.json) with full precision and test identifiers.

Each recorded result comes from a passing test. The action and recovery notes describe its scope. An entry may cover a limited input class. A non-applicable or missing check stays visible. Product qualification and independent compatibility are separate decisions. Run `./run.cmd verify` to reproduce the suite.

## M010 · Extrude

Extrude an internal 120 × 64 profile and a separate 124 mm open section at distinct limits on a displaced plane. [Test](../tests/accept_modeling/test_sections.py)

- **Expected** volume 76800, solid z [2, 12], sheet z [2, 16], sheet area 1736, sheet solids 0
- **Measured** volume 76800, solid z [2, 12], sheet z [2, 16], sheet area 1736, sheet solids 0
- **Recovery** A solid from the open line and a zero extent were both refused.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M011 · Revolve

Revolve a stepped pin through one turn, then a 12 mm generator at radius 4 mm through 120° as a sheet on the datum axis. [Test](../tests/accept_modeling/test_sections.py)

- **Expected** volume 1589.6459, extent [-10, 4], area 100.53096, solids 0
- **Measured** volume 1589.6459, extent [-10, 4], area 100.53096, solids 0
- **Recovery** Rejected zero sweep and a turn exceeding 360°.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M012 · Hole

Project the datum (12, 9, 18) into a 12 mm plate. Change a through bore to blind depths 3 and 7 mm without shifting its axis. [Test](../tests/accept_modeling/test_sections.py)

- **Expected** origin [12, 9, 12], cut 87.964594
- **Measured** origin [12, 9, 12], cut 87.964594
- **Recovery** A datum outside the plate failed. The original 7 mm deep hole remained.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M015 · Trim Body

Cut the Guide blank at Y = 30 using a 124 × 14 sheet. Check the 72,000 mm³ primary piece and keep the opposite strip. [Test](../tests/accept_modeling/test_sections.py)

- **Expected** volume 4800, center [0, 32, 5]
- **Measured** volume 4800, center [0, 32, 5]
- **Recovery** Moving the entire cutting sheet outside the stock kept the previous trim.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M023 · Mirror Feature

Mirror the removed material of one Ø10 bore across YZ. Change HalfSpacing from 35 to 40 mm. [Test](../tests/accept_modeling/test_sections.py)

- **Expected** x [-40, 40], remainder 70429.204
- **Measured** x [-40, 40], remainder 70429.204
- **Recovery** A 70 mm half spacing moved the input outside the stock. Both accepted bores stayed.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M032 · Update model

Change plate thickness from 10 to 14. Check new generations for stock and bore, an unchanged sphere generation and zero redundant rebuilds. [Test](../tests/accept_modeling/test_sections.py)

- **Expected** unchanged update 0, bore length 14, stock volume 39200, other volume 523.59878
- **Measured** unchanged update 0, bore length 14, stock volume 39200, other volume 523.59878
- **Recovery** Shortening the stock beyond its bore was rejected with the first failing feature name Pilot.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M143 · Plane from model geometry

Create an offset from a face, a 45° side plane, a tangent plane and a plane normal to a guide. Raise the plate from 8 to 12. [Test](../tests/accept_modeling/test_sections.py)

- **Expected** flat [10, 8, 14], incline [12, 0.70710678], tangent [0, 8, 5], normal [17, 0, 0], direction [1, 0, 0]
- **Measured** flat [10, 8, 14], incline [12, 0.70710678], tangent [4.8985872e-16, 8, 5], normal [17, 0, 0], direction [1, 0, 0]
- **Recovery** A missing planar support was rejected while the original named face kept working.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M144 · Axis from geometry

Derive an axis from the only cylindrical wall and another from the XY and YZ planes. Increase shaft height and diameter. [Test](../tests/accept_modeling/test_sections.py)

- **Expected** origin [8, -4, 12], axis [0, 0, 1], along y 1
- **Measured** origin [8, -4, 12], axis [0, 0, 1], along y 1
- **Recovery** Two identical planes failed to define an axis.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M145 · Point on geometry

Lengthen a path and check a circle center, end, crossing, quarter parameter and 6 mm station. [Test](../tests/accept_modeling/test_sections.py)

- **Expected** [[3, 0, 2], [30, 0, 0], [2, 0, 0], [0, 0, 0], [-4, 0, 0]]
- **Measured** [[3, 0, 2], [30, 0, 0], [2, 0, 0], [0, 0, 0], [-4, 0, 0]]
- **Recovery** Both the deleted crossing and the out-of-range station were rejected.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M006 · Point set

Lengthen the guide from 60 to 80 mm. Check four equal stations and linked holes, an independent copy and a 15 mm pitch set including the remainder. [Test](../tests/accept_modeling/test_point_sets.py)

- **Expected** equal [10, 36.666667, 63.333333, 90], incremental [10, 25, 40, 55, 70, 85, 90], fixed [10, 30, 50, 70], axes [10, 36.666667, 63.333333, 90], material removed 904.77868
- **Measured** equal [10, 36.666667, 63.333333, 90], incremental [10, 25, 40, 55, 70, 85, 90], fixed [10, 30, 50, 70], axes [10, 36.666667, 63.333333, 90], material removed 904.77868
- **Recovery** Zero pitch, a one-point equal division and overlapping bore positions failed atomically.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M146 · Counterbore and countersink

Cut Ø4 pilots through 16 mm stock with Ø10 seats, compare a 3 mm counterbore and a 90° countersink. [Test](../tests/accept_detail/test_machining.py)

- **Expected** diameter depth [[4, 13], [10, 3]], mouth pilot [10, 4], angle 90, depth 3
- **Measured** diameter depth [[4, 13], [10, 3]], mouth pilot [10, 4], angle 90, depth 3
- **Recovery** Rejected head_diameter edit without changing history or result. Untitled · hole 3 · Head diameter must exceed the hole diameter
- **Undo** Undo create hole, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M147 · Threaded hole

Set an M6×1 pilot with 0.1 mm radial clearance, depth 11 and 1 mm lead-in. [Test](../tests/accept_detail/test_machining.py)

- **Expected** pilot 5.2, depth 11, z [5, 15], length 163.6686, volume 11766.391
- **Measured** pilot 5.2, depth 11, z [5, 15], length 163.6686, volume 11766.391
- **Recovery** Rejected clearance edit without changing history or result. Untitled · threaded_hole 2 · Position 1 · The pilot plus clearance must be smaller than the nominal thread
- **Undo** Undo create threaded_hole, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.
- **Scope** Symbolic helix and actual pilot. Fit certification excluded.

## M148 · Feature limits

Extrude R2 symmetrically 8 mm, cut through 6 mm stock and finish 2 mm beyond a selected z=5 datum. [Test](../tests/accept_detail/test_machining.py)

- **Expected** symmetric [-4, 4], through volume 524.60178, stop 7, volume 87.964594
- **Measured** symmetric [-4, 4], through volume 524.60178, stop 7, volume 87.964594
- **Recovery** Rejected end_plane edit without changing history or result. Untitled · extrude 6 · The extrusion direction runs parallel to the stop
- **Undo** Undo create extrude, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M056 · Block

Make the same block by lengths, two points and reversed height, and diagonal point datums in a translated frame turned 90°. [Test](../tests/accept_modeling/test_primitives.py)

- **Expected** volume 480, center [-4, 11, 14], extents [8, 6, 10], intersection [480, 480]
- **Measured** volume 480, center [-4, 11, 14], extents [8, 6, 10], intersection [480, 480]
- **Recovery** Moving the far datum onto the first X plane was refused. No saved coordinates changed.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M057 · Cylinder

Use a reversed X axis and a circular arc. Increase its radius to 4 mm. Compare the linked body with a fully dimensioned cylinder and a frozen copy. [Test](../tests/accept_modeling/test_primitives.py)

- **Expected** origin [2, 4, 5], axis [-1, 0, 0], volume 251.32741, shared 251.32741, fixed 141.37167
- **Measured** origin [2, 4, 5], axis [-1, -0, 0], volume 251.32741, shared 251.32741, fixed 141.37167
- **Recovery** A negative height failed without modifying the existing bodies.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M058 · Cone

Compare five cone definitions at radii 8 and 2 mm over 6 mm. Regenerate apex forms with a zero diameter at either end. [Test](../tests/accept_modeling/test_primitives.py)

- **Expected** frustums [527.78757, 527.78757, 527.78757, 527.78757, 527.78757], extents [[16, 16, 6], [16, 16, 6], [16, 16, 6], [16, 16, 6], [16, 16, 6]], point up 226.19467, point down 226.19467
- **Measured** frustums [527.78757, 527.78757, 527.78757, 527.78757, 527.78757], extents [[16, 16, 6], [16, 16, 6], [16, 16, 6], [16, 16, 6], [16, 16, 6]], point up 226.19467, point down 226.19467
- **Recovery** Rejected displaced arcs, a right angle, equal ends and a negative inferred radius.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M059 · Sphere

Compare a one-inch sphere at a datum with a sphere defined by an arc of radius 12.7 mm. [Test](../tests/accept_modeling/test_primitives.py)

- **Expected** center [7, -3, 2], diameter 25.4, area 2026.8299, volume 8580.2466, common 8580.2466
- **Measured** center [7, -3, 2], diameter 25.4, area 2026.8299, volume 8580.2466, common 8580.2466
- **Recovery** Zero diameter and a body without an explicit edge selection were rejected.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M149 · Sweep Along Guide

Transport an L section on a tangent 20 mm lead and 90° R30 bend. Check mid-turn and all six exit corners. [Test](../tests/accept_detail/test_paths.py)

- **Expected** volume 1752.345, tip error 0, midway [True, False, True]
- **Measured** volume 1752.345, tip error 9.7396367e-15, midway [True, False, True]
- **Recovery** Rejected x edit without changing history or result. Untitled · sweep 6 · Guide segments 1 and 2 must be tangent
- **Undo** Undo create sweep, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M150 · Tube

Check Ø12/8 aperture and both wall bands around the R30 turn. Reject OD beyond the bend center. [Test](../tests/accept_detail/test_paths.py)

- **Expected** inlet [8, 12], length 67.12389, material [False, True, False, False, True, False], volume 4217.5184
- **Measured** inlet [8, 12], length 67.12389, material [False, True, False, False, True, False], volume 4217.5184
- **Recovery** Rejected diameter edit without changing history or result. Untitled · tube 4 · Tube radius reaches the bend center on guide segment 2
- **Undo** Undo create tube, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M013 · Unite

Unite on a 12 × 6 × 4 block with a 6 × 6 × 4 tool starting at X = 12. Check the tool setting. [Test](../tests/accept_modeling/test_sections.py)

- **Expected** volume 432, solids 1, tool visible False
- **Measured** volume 432, solids 1, tool visible False
- **Recovery** Substituting a disjoint tool was refused without changing the active outputs.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M014 · Subtract

Subtract on a 12 × 6 × 4 block with a 6 × 6 × 4 tool starting at X = 9. Check the tool setting. [Test](../tests/accept_modeling/test_sections.py)

- **Expected** volume 216, solids 1, tool visible True
- **Measured** volume 216, solids 1, tool visible True
- **Recovery** Substituting a disjoint tool was refused without changing the active outputs.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M016 · Intersect

Intersect on a 12 × 6 × 4 block with a 6 × 6 × 4 tool starting at X = 9. Check the tool setting. [Test](../tests/accept_modeling/test_sections.py)

- **Expected** volume 72, solids 1, tool visible False
- **Measured** volume 72, solids 1, tool visible False
- **Recovery** Substituting a disjoint tool was refused without changing the active outputs.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M081 · Split Body

Split 40×30×10 stock at z=3 and retain both closed solids. [Test](../tests/accept_detail/test_solids.py)

- **Expected** piece volumes [3600, 8400], total 12000, closed True
- **Measured** piece volumes [3600, 8400], total 12000, closed True
- **Recovery** Rejected plane edit without changing history or result. Untitled · split 3 · The sheet or plane must cut completely across the body
- **Undo** Undo create split, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M082 · Divide Face

Project R5 onto a 40×30 top and reconcile the two new areas and original volume. [Test](../tests/accept_detail/test_solids.py)

- **Expected** top [78.539816, 1121.4602], faces 7, volume 12000
- **Measured** top [78.539816, 1121.4602], faces 7, volume 12000
- **Recovery** Rejected x edit without changing history or result. Untitled · divide_face 3 · The boundary misses this face
- **Undo** Undo create divide_face, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M083 · Delete Body

Delete the drilled result and trace the deletion marker to its input while keeping another body. [Test](../tests/accept_modeling/test_timeline.py)

- **Expected** outputs [Spare], linked True, stock 6000
- **Measured** outputs [Spare], linked True, stock 6000
- **Recovery** Rejected deleting the already consumed stock. Its downstream bore stayed in history.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M086 · Offset body or face

Offset all walls of 40×30×10 stock by -1 and +2 mm, reject a 7 mm inward collapse. [Test](../tests/accept_detail/test_solids.py)

- **Expected** extents [[-19, 19, 1, 9], [-22, 22, -2, 12]], volumes [8512, 20944]
- **Measured** extents [[-19, 19, 1, 9], [-22, 22, -2, 12]], volumes [8512, 20944]
- **Recovery** Rejected distance edit without changing history or result. Untitled · offset_body 3 · Null shape
- **Undo** Undo create offset_body, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M087 · Scale Body

Scale stock by 1.5 around (20,15,10). Verify both diagonal corners and cubic volume ratio. [Test](../tests/accept_detail/test_solids.py)

- **Expected** ratio 3.375, fixed 0, opposite 0
- **Measured** ratio 3.375, fixed 0, opposite 0
- **Recovery** Rejected factor edit without changing history or result. Untitled · scale_body 3 · Choose a positive scale factor
- **Undo** Undo create scale_body, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M017 · Edge Blend

Round four corners R3, propagate an R0.5 rim and vary one edge from R1 to R4 between z=1 and 7. [Test](../tests/accept_detail/test_edges.py)

- **Expected** corner radii [3, 3, 3, 3], rim radii [0.5, 0.5, 0.5, 0.5], volume 5990.9867, stops [True, False, True], profile error 0
- **Measured** corner radii [3, 3, 3, 3], rim radii [0.5, 0.5, 0.5, 0.5], volume 5990.9867, stops [True, False, True], profile error 8.8817842e-16
- **Recovery** Rejected end_stop edit without changing history or result. Untitled · fillet 4 · Edge 1 · Stop distances must be nonnegative and leave part of the edge
- **Undo** Undo create fillet, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M018 · Face Blend

Roll R2 between top and right planes of a 30×20×10 block, compare the adjoining normals. [Test](../tests/accept_detail/test_edges.py)

- **Expected** radius 2, volume 5982.8319, dots [1, 1]
- **Measured** radius 2, volume 5982.8319, dots [1, 1]
- **Recovery** Rejected face edit without changing history or result. Untitled · face_blend 2 · The selected faces must meet at one common edge
- **Undo** Undo create face_blend, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M019 · Chamfer

Chamfer a 10 mm edge with 2×2, 2×4 and 2 mm at 30°, compare triangular prism volumes. [Test](../tests/accept_detail/test_edges.py)

- **Expected** removed [20, 40, 11.547005]
- **Measured** removed [20, 40, 11.547005]
- **Recovery** Rejected angle edit without changing history or result. Untitled · chamfer 4 · Edge 1 · Use an angle below the supplement of the corner angle
- **Undo** Undo create chamfer, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M020 · Draft faces

Draft the right wall inward 6° along +Z while holding x=20 on XY. [Test](../tests/accept_detail/test_solids.py)

- **Expected** volume 11842.344, wall gaps [0, 0, 0]
- **Measured** volume 11842.344, wall gaps [0, 0, 3.5527137e-15]
- **Recovery** Rejected face edit without changing history or result. Untitled · draft 2 · Select exterior polygonal walls parallel to the pull or complete cylinders on its axis
- **Undo** Undo create draft, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M064 · Draft Body

Draft the opposing sides of a 40×30×10 body +5° and -3° from the z=5 parting plane. [Test](../tests/accept_detail/test_solids.py)

- **Expected** widths [40.524078, 40, 39.125113], volume 11973.689
- **Measured** widths [40.524078, 40, 39.125113], volume 11973.689
- **Recovery** Rejected distance edit without changing history or result. Untitled · draft_body 3 · Each wall must meet the parting plane
- **Undo** Undo create draft_body, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M021 · Shell

Open the top and inspect 2 mm bottom and side walls of a 40×30×10 shell. [Test](../tests/accept_detail/test_solids.py)

- **Expected** volume 4512, bottom 0, side 0, material [True, False, False, True, False]
- **Measured** volume 4512, bottom 0, side 0, material [True, False, False, True, False]
- **Recovery** Rejected thickness edit without changing history or result. Untitled · shell 2 · The wall offsets intersect or collapse. Reduce thickness or change openings.
- **Undo** Undo create shell, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M065 · Rib

Project an open 20 mm section to the stock top and add a 2×6 rib. [Test](../tests/accept_detail/test_solids.py)

- **Expected** solids 1, added 240, z 16, material [True, True, False]
- **Measured** solids 1, added 240, z 16, material [True, True, False]
- **Recovery** Rejected height edit without changing history or result. Untitled · rib 3 · A rib must grow outward from the support
- **Undo** Undo create rib, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M066 · Contour Rib

Extend one arm of a mitered 10×8 rib to 12 mm, inspect the elbow and both connected arms. [Test](../tests/accept_detail/test_solids.py)

- **Expected** added 220, solids 1, material [True, True, True, False]
- **Measured** added 220, solids 1, material [True, True, True, False]
- **Recovery** Rejected y2, x edit without changing history or result. Untitled · composite 4 · Segment 2 has a 3 mm gap. Check order and direction
- **Undo** Undo edit y2, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.
- **Scope** Open, connected straight segments.

## M067 · Thread

Compare a left-hand 1.5 mm pitch symbolic and modeled thread on Ø10, including 1.5 mm runout. [Test](../tests/accept_detail/test_machining.py)

- **Expected** symbol blank 785.39816, symbol quarter turn [5, 0, 0.375], runout [4.5, 6], outside [True, False, True, False, True, False], core [False, True, True]
- **Measured** symbol blank 785.39816, symbol quarter turn [5.0000002, -3.6455074e-07, 0.37499988], runout [4.5, 6], outside [True, False, True, False, True, False], core [False, True, True]
- **Recovery** Rejected runout edit without changing history or result. Untitled · thread 3 · Runout must be nonnegative and shorter than the thread
- **Undo** Undo create thread, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.
- **Scope** Custom profile, sampled material at quarter-turn stations.

## M068 · Groove

Cut a 3 mm deep, 5 mm wide groove starting at z=6 in a Ø20×20 shaft. [Test](../tests/accept_detail/test_solids.py)

- **Expected** radius 7, limits [6, 11], volume 5482.0792
- **Measured** radius 7, limits [6, 11], volume 5482.0792
- **Recovery** Rejected depth edit without changing history or result. Untitled · groove 3 · The root must cut into the chosen wall without reaching the axis
- **Undo** Undo create groove, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M069 · Emboss

Raise and recess an R4 loop by +3 and -2 mm on the selected top face. [Test](../tests/accept_detail/test_solids.py)

- **Expected** added 150.79645, removed 100.53096, cap errors [0, 0]
- **Measured** added 150.79645, removed 100.53096, cap errors [0, 0]
- **Recovery** Rejected distance edit without changing history or result. Untitled · emboss 4 · Enter a nonzero height
- **Undo** Undo create emboss, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M151 · Pocket, slot and boss

Branch 40×30×10 stock into a 20×10×4 pocket, 24×10 slot breaking out at x=20, and Ø12×5 boss. [Test](../tests/accept_detail/test_solids.py)

- **Expected** volumes [11200, 11741.46, 12565.487], floor errors [0, 0], cap 15, side open True
- **Measured** volumes [11200, 11741.46, 12565.487], floor errors [0, 0], cap 15, side open True
- **Recovery** Rejected diameter edit without changing history or result. Untitled · boss 4 · Enter a positive diameter
- **Undo** Undo create boss, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M152 · Thin wall extrusion

Extrude a 20 mm open line 5 mm high with a 2 mm wall on the left, center and right. [Test](../tests/accept_detail/test_solids.py)

- **Expected** y [[0, 2], [-1, 1], [-2, 0]], volumes [200, 200, 200]
- **Measured** y [[0, 2], [-1, 1], [-2, 0]], volumes [200, 200, 200]
- **Recovery** Rejected thickness edit without changing history or result. Untitled · thin_extrude 5 · Enter a positive thickness
- **Undo** Undo create thin_extrude, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M022 · Pattern Feature

Edit one Ø2 mm bore pattern from 6 to 7 mm pitch, to 90° circular, then to filled and pitched arc stations. [Test](../tests/accept_moves/test_reuse.py)

- **Expected** [[[10, 0], [16, 0], [22, 0]], [[10, 0], [17, 0], [31, 0]], [[-10, 0], [0, -10], [10, 0]], [[-10, 0], [0, 10], [10, 0]], [[-7.0710678, 7.0710678], [7.0710678, 7.0710678], [10, 0]]]
- **Measured** [[[10, 0], [16, 0], [22, 0]], [[10, 0], [17, 0], [31, 0]], [[-10, 0], [0, -10], [10, 0]], [[-10, -0], [0, 10], [10, 0]], [[-7.0710678, 7.0710678], [7.0710678, 7.0710678], [10, 0]]]
- **Recovery** The seed cannot be skipped and a pitch extending beyond the arc was rejected.
- **Undo** Undid creation and each layout change, then redid and measured the bore centers.
- **Reopen** Each edited layout regenerated three openings at the expected coordinates on reopen.

## M070 · Pattern Geometry

Repeat a solid and a 7 mm marker line along rotated Rack X, skipping station two. [Test](../tests/accept_moves/test_reuse.py)

- **Expected** [[[0, 16], [18, 16], [27, 16]], [[0, 4.5, 4], [18, 4.5, 4], [27, 4.5, 4]]]
- **Measured** [[[0, 16], [18, 16], [27, 16]], [[0, 4.5, 4], [18, 4.5, 4], [27, 4.5, 4]]]
- **Recovery** A duplicate seed was rejected before patterning.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## M072 · Pattern Body

Place three separate feet at 7 mm pitch, then explicitly unite them with a tie. [Test](../tests/accept_moves/test_reuse.py)

- **Expected** [[3, 72, [2, 9, 16]], 1, 84, 1]
- **Measured** [[3, 72, [2, 9, 16]], 1, 84, 1]
- **Recovery** Zero pitch was refused and the three distinct feet remained available.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## M073 · Move Object and copy

Transfer a locator between offset frames with a quarter turn. Change Copy to Move. [Test](../tests/accept_moves/test_reuse.py)

- **Expected** [[2, [5, 5, 2], [7, 15, 9], [4, 6, 2], 48], [1, [5, 5, 2], [7, 15, 9], [4, 6, 2], 48]]
- **Measured** [[2, [5, 5, 2], [7, 15, 9], [4, 6, 2], 48], [1, [5, 5, 2], [7, 15, 9], [4, 6, 2], 48]]
- **Recovery** An absent destination frame left both copy outputs intact.
- **Undo** Undo and redo checked the initial copy and the replacement move.
- **Reopen** Reopened both modes and compared output counts, centroids, extents and volume.

## M074 · Mirror Face

Mirror two selected hole walls across YZ and check the healed plate. [Test](../tests/accept_moves/test_reuse.py)

- **Expected** [1, 1, True, 12109.912, [False, False, True, False, False, True]]
- **Measured** [1, 1, True, 12109.912, [False, False, True, False, False, True]]
- **Recovery** A reflection outside the stock was refused, preserving both seed holes.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## M153 · Mirror Body

Mirror an off-center blind socket and probe inside and outside every boundary normal. [Test](../tests/accept_moves/test_reuse.py)

- **Expected** [2, 8, 1474.3009, -21, -3, [True, False], True, False]
- **Measured** [2, 8, 1474.3009, -21, -3, [True, False], True, False]
- **Recovery** A missing mirror plane left the original socket unchanged.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## M077 · Extract Geometry

Follow an extracted circular cap after changing its boss from Ø10×5 to Ø12×7. [Test](../tests/accept_detail/test_solids.py)

- **Expected** area 113.09734, z 17, preserved True
- **Measured** area 113.09734, z 17, preserved True
- **Recovery** Rejected face edit without changing history or result. Untitled · extract_geometry 3 · Missing or ambiguous face support. Reselect the face on this target
- **Undo** Undo edit diameter, height, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## M029 · Design group

Create a floating group from two features separated by another body. [Test](../tests/accept_modeling/test_timeline.py)

- **Expected** timeline [Base, Spare, Pilot], members [Base, Pilot]
- **Measured** timeline [Base, Spare, Pilot], members [Base, Pilot]
- **Recovery** A second group claiming the same member failed without reordering the timeline.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M030 · Edit feature dimensions

Edit the block height in its viewport label. Introduce Rise = 14 mm and measure the dependent through-hole. [Test](../tests/accept_modeling/test_timeline.py)

- **Expected** height 14, volume 8224.0708
- **Measured** height 14, volume 8224.0708
- **Recovery** Negative height turned off OK and left the document unchanged until corrected.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M031 · Replace feature

Replace a 10 mm plate with a 16 mm one under a top-face sketch. Recheck the dependent extrusion. [Test](../tests/accept_modeling/test_timeline.py)

- **Expected** swapped True, volume 105, z max 23
- **Measured** swapped True, volume 105, z max 23
- **Recovery** A sphere lacks the required top plane. The attempted replacement left the initial support intact.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M035 · Suppression by expression

Suppress the pilot below 1 cm and raise Depth from 5 to 16 mm. Confirm the drilled stock returns. [Test](../tests/accept_modeling/test_timeline.py)

- **Expected** outputs [Pilot], volume 5874.3363
- **Measured** outputs [Pilot], volume 5874.3363
- **Recovery** The expression remained authoritative after an invalid rule and a refused manual override.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M036 · Assign density

Assign a 2700 kg/m³ material to a 6000 mm³ block. Change its density from 2.7 to 5.4 g/cm³. [Test](../tests/accept_modeling/test_timeline.py)

- **Expected** density g cm3 5.4, mass g 32.4
- **Measured** density g cm3 5.4, mass g 32.4
- **Recovery** A material update to zero density was rejected. Its assigned value stayed at 5.4.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M037 · Remove parameters

Preview Stock among the inputs to detach. Freeze the hole as exact BRep and confirm its axis and volume remain. [Test](../tests/accept_modeling/test_timeline.py)

- **Expected** parents 0, diameter axis [10, 8, 14], volume 8224.0708
- **Measured** parents 0, diameter axis [10, 8, 14], volume 8224.0708
- **Recovery** Cancel on the first preview retained the editable pilot and the original stock parent.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M038 · Make sketch independent

Detach one of two extrusions from a shared rectangle and double the original driving width. [Test](../tests/accept_modeling/test_timeline.py)

- **Expected** volumes [72, 240], separate True
- **Measured** volumes [72, 240], separate True
- **Recovery** A sketch cannot consume itself. That failed selection left both original links intact.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M039 · Repair missing parents

Reseat a suspended sketch whose supporting feature was deleted. Measure perimeter, width, height and elevation on the new top face. [Test](../tests/accept_modeling/test_timeline.py)

- **Expected** [16, 5, 3, 15]
- **Measured** [16, 5, 3, 15]
- **Recovery** A Z axis was refused as a plane. The alternate planar face restored regeneration.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M040 · Make first feature current

Move the cursor with first feature in a base, through bore and independent block sequence. [Test](../tests/accept_modeling/test_timeline.py)

- **Expected** [Base]
- **Measured** [Base]
- **Recovery** A reorder while rolled back was refused without altering the history cursor.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M041 · Previous feature

Move the cursor with previous feature in a base, through bore and independent block sequence. [Test](../tests/accept_modeling/test_timeline.py)

- **Expected** [Base]
- **Measured** [Base]
- **Recovery** A reorder while rolled back was refused without altering the history cursor.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M043 · Restore latest state

Move the cursor with last feature in a base, through bore and independent block sequence. [Test](../tests/accept_modeling/test_timeline.py)

- **Expected** [Pilot, Spare]
- **Measured** [Pilot, Spare]
- **Recovery** No later Boolean existed. Seeking one preserved the last valid state.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M044 · Next feature

Move the cursor with next feature in a base, through bore and independent block sequence. [Test](../tests/accept_modeling/test_timeline.py)

- **Expected** [Pilot]
- **Measured** [Pilot]
- **Recovery** A reorder while rolled back was refused without altering the history cursor.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M092 · Feature appearance

Assign an RGB color to the stock and increase its height to 14. [Test](../tests/accept_modeling/test_timeline.py)

- **Expected** rgb [0.2, 0.45, 0.74], volume 8400
- **Measured** rgb [0.2, 0.45, 0.74], volume 8400
- **Recovery** Out-of-range green was rejected and the saved color retained.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M094 · Edge group

Use a circular edge rule and convert a straight bore to a counterbore. Resolve the new set of rim radii. [Test](../tests/accept_modeling/test_timeline.py)

- **Expected** [2, 2, 4, 4]
- **Measured** [2, 2, 4, 4]
- **Recovery** A circular rule with no matching edges on a plain box did not create a group.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M095 · Body group

Rename a grouped body while preserving its membership by persistent ID. [Test](../tests/accept_modeling/test_timeline.py)

- **Expected** [Manufactured, [Finished plate]]
- **Measured** [Manufactured, [Finished plate]]
- **Recovery** An absent body could not be added to a new collection.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M154 · Reorder features

Move a spare body between stock and bore without breaking the target reference. [Test](../tests/accept_modeling/test_timeline.py)

- **Expected** [Base, Spare, Pilot]
- **Measured** [Base, Spare, Pilot]
- **Recovery** Moving the hole ahead of its target failed and retained the valid order.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M155 · Suppress and resume

Preview the named children, suppress the plate and resume after a native round trip. The optional hole was already off. [Test](../tests/accept_modeling/test_timeline.py)

- **Expected** outputs [Pilot], optional False
- **Measured** outputs [Pilot], optional False
- **Recovery** Declining to include required children blocked OK. Cancel retained the original history.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M156 · Parent and child inspection

Trace a linked hole upstream through a points sketch to its plane and driving expression. Follow the reverse graph to the bore. [Test](../tests/accept_modeling/test_timeline.py)

- **Expected** expression 1, sketch 1, plane 2, bore in children True
- **Measured** expression 1, sketch 1, plane 2, bore in children True
- **Recovery** Looking up a missing object failed without changing any links.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M024 · Move Face

Rotate the top of a 40 by 24 block by 10° about its center. Check the preserved volume, normal and four extended wall heights. [Test](../tests/accept_direct/test_faces.py)

- **Expected** [9600, 0.17364818, [6.4734604, 6.4734604, 13.52654, 13.52654]]
- **Measured** [9600, 0.17364818, [6.4734604, 6.4734604, 13.52654, 13.52654]]
- **Recovery** Rejected rotation around the wall normal. The earlier transverse rotation survived.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M025 · Delete Face

Remove just the left bore of two. Check the healed volume, remaining wall and material at both axes. [Test](../tests/accept_direct/test_faces.py)

- **Expected** [True, 13614.602, 1, [True, False]]
- **Measured** [True, 13614.602, 1, [True, False]]
- **Recovery** Rejected deletion of the top wall and kept the healed bore.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M026 · Replace Face

Replace a planar cap by a cylindrical crown. Compare the volume with the circular-segment integral, radius and peak. [Test](../tests/accept_direct/test_faces.py)

- **Expected** [5652.8918, 20, 15]
- **Measured** [5652.8918, 20, 15]
- **Recovery** Rejected a support offset larger than the donor radius.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.
- **Scope** Straight cylinder parallel to the original wall.

## M027 · Offset Region

Reverse a 2 mm outward offset on a plate top and bore. Measure the reduced height and enlarged internal radius. [Test](../tests/accept_direct/test_faces.py)

- **Expected** [6448.4957, 8, 7]
- **Measured** [6448.4957, 8, 7]
- **Recovery** Reduced a positive offset that would close the bore.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M028 · Resize Blend

Review connected blends on a rounded plate and enter Lip = 3 mm. Inspect volume, radii, seam count and minimum normal dot product. [Test](../tests/accept_direct/test_chain.py)

- **Expected** [True, 9559.0254, [3, 3, 3, 3, 5, 5, 5, 5], [3, 3, 3, 3], 32, 1]
- **Measured** [True, 9559.0254, [3, 3, 3, 3, 5, 5, 5, 5], [3, 3, 3, 3], 32, 1]
- **Recovery** Changed a no-op radius, then canceled a zero radius on re-edit.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.
- **Scope** Equal exterior quarter-rounds between planar walls, joined by miters or toroidal corners. No variable-radius chains.

## M099 · Linear driving dimension

Import a STEP block and drive opposing faces to half an inch. Measure millimeters and volume. [Test](../tests/accept_direct/test_faces.py)

- **Expected** [12.7, 6502.4]
- **Measured** [12.7, 6502.4]
- **Recovery** Replaced a nonparallel reference with the bottom face.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.
- **Scope** Local STEP reader and writer both use OCCT.

## M100 · Angular driving dimension

Rotate the front around fixed Z by 15°. Check its unit normal, signed distance to the axis and wedge volume. [Test](../tests/accept_direct/test_faces.py)

- **Expected** [[0.25881905, -0.96592583, 0], 0, 1358.461]
- **Measured** [[0.25881905, -0.96592583, 0], 0, 1358.461]
- **Recovery** Replaced a zero rotation with a nonzero angle.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M101 · Radial driving dimension

Import an offset STEP cylinder and change R4 to R6. Inspect radius, axis and volume. [Test](../tests/accept_direct/test_faces.py)

- **Expected** [6, 8, 9, 1922.6547]
- **Measured** [6, 8, 9, 1922.6547]
- **Recovery** Corrected a negative radius.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.
- **Scope** One unsplit cylindrical support in a local STEP sample.

## M106 · Resize Hole

Resize a blind bore from diameter 10 to 12. Check depth, floor, volume and material either side of the floor. [Test](../tests/accept_direct/test_faces.py)

- **Expected** [12, 6, 4, 8921.416, [True, False]]
- **Measured** [12, 6, 4, 8921.416, [True, False]]
- **Recovery** Reduced a diameter that broke through a side wall.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M108 · Copy Face

Copy a blind bore by 26 mm. Check both axes, volume and both retained floor heights. [Test](../tests/accept_direct/test_relations.py)

- **Expected** [[[10, 12], [36, 12]], 13457.522, [4, 4]]
- **Measured** [[[10, 12], [36, 12]], 13457.522, [4, 4]]
- **Recovery** Rejected an overlapping position and kept the separated copy.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M111 · Pattern Face

Repitch four imported bores from 16 to 22 and check every axis plus the total volume. [Test](../tests/accept_direct/test_relations.py)

- **Expected** [[[10, 12], [32, 12], [54, 12], [76, 12]], 18458.407]
- **Measured** [[[10, 12], [32, 12], [54, 12], [76, 12]], 18458.407]
- **Recovery** Reduced a pitch that put the last instance beyond the carrier.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M113 · Make coplanar

Align the top to a donor tilted 7° and 14 mm from the origin. Check normal dot, distance, volume and donor area. [Test](../tests/accept_direct/test_relations.py)

- **Expected** [1, 14, 25389.248, 1800]
- **Measured** [1, 14, 25389.248, 1800]
- **Recovery** Rejected the same face as both moving and fixed support.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M114 · Make coaxial

Align a diameter 10 bore to a diameter 8 pin. Measure axis skew, separation, both diameters and resulting center. [Test](../tests/accept_direct/test_relations.py)

- **Expected** [0, 0, 10, 8, [[28, 16]]]
- **Measured** [0, 0, 10, 8, [[28, 16]]]
- **Recovery** Selected the cylindrical pin after rejecting a planar support.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.
- **Scope** Parallel initial axes.

## M115 · Make tangent

Raise or lower a plane into finite contact with a horizontal cylinder. Measure height, gap and the normal dot at three stations. [Test](../tests/accept_direct/test_relations.py)

- **Expected** [9, 0, [-1, -1, -1]]
- **Measured** [9, 0, [-1, -1, -1]]
- **Recovery** Restored finite overlap after a translated cylinder missed the face.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M116 · Make symmetric

Move the symmetry datum from X = 1 to X = 3. Check the two wall offsets and the body midpoint. [Test](../tests/accept_direct/test_relations.py)

- **Expected** [15, 15, 3]
- **Measured** [15, 15, 3]
- **Recovery** Rejected a datum beyond the fixed wall.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M117 · Make parallel

Turn a cap parallel to the 7° donor, retaining its center height. Compare normal dot, offset, volume and donor area. [Test](../tests/accept_direct/test_relations.py)

- **Expected** [1, 9.9254615, 18000, 1800]
- **Measured** [1, 9.9254615, 18000, 1800]
- **Recovery** Rejected the same face as both moving and fixed support.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M118 · Make perpendicular

Turn the cap perpendicular to an inclined rear wall. Check the normal dot, offset, volume and donor area. [Test](../tests/accept_direct/test_relations.py)

- **Expected** [0, 9.9254615, 18000, 240]
- **Measured** [0, 9.9254615, 18000, 240]
- **Recovery** Rejected the same face as both moving and fixed support.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M119 · Relate by offset

Raise a reference top from 9 to 15. Compare regenerated wall heights and their signed distance. [Test](../tests/accept_direct/test_relations.py)

- **Expected** [18, 15, 3]
- **Measured** [18, 15, 3]
- **Recovery** Dropped a negative offset that would collapse the body.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M120 · Group related faces

Move two unequal bores by (25, −2) as a single detail set. Check old and new material and volume. [Test](../tests/accept_direct/test_relations.py)

- **Expected** [[[35, 10], [45, 27]], 22711.947, [True, True, False, False]]
- **Measured** [[[35, 10], [45, 27]], 22711.947, [True, True, False, False]]
- **Recovery** Reduced the travel after a placement outside the plate was refused.
- **Undo** One undo restored the saved input state. Redo repeated the measurement.
- **Reopen** Reopened a native copy and checked regenerated shapes, placements and the recorded values.

## M075 · Promote body

Promote the left shoe, machine a through bore, then restore and undo the restoration. [Test](../tests/accept_moves/test_assembly.py)

- **Expected** [True, True, True, True, True, False, 423.45133, 480]
- **Measured** [True, True, True, True, True, False, 423.45133, 480]
- **Recovery** A second promotion failed. Restore removed the drilled variant and brought back the master.
- **Undo** Promotion and machining were undone and redone separately. Undo of Restore recovered the bore.
- **Reopen** Reopened and checked the untouched source definition and material at the bore center.

## M085 · Assembly Cut

Cut Left only with a tool intersecting Left and Right. Keep Right and Reserve on their master. [Test](../tests/accept_moves/test_assembly.py)

- **Expected** [[368, 480, 480, False, True, True, True], [368, 480, 480]]
- **Measured** [[368, 480, 480, False, True, True, True], [368, 480, 480]]
- **Recovery** Selecting a missed target failed atomically. Restore remained blocked until the cut was removed.
- **Undo** Undo and redo checked the cut. Suppression restored 480 mm³ and undo restored the notch.
- **Reopen** Native reopen retained ownership and material. STEP readback measured three solid volumes.
- **Scope** STEP verified locally with the pinned translator.

## C010 · Associative line

Move a datum endpoint by (1,4,0) to make a 3-4-5 line. [Test](../tests/accept_curves/test_analytic.py)

- **Expected** length 5, direction [0.6, 0.8, 0]
- **Measured** length 5, direction [0.6, 0.8, 0]
- **Recovery** Rejected end_ref edit without changing history or result. Untitled · curve_line 3 · Line endpoints must be distinct
- **Undo** Undo edit xyz, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C011 · Associative arc and circle

Construct a quarter arc and circle with center (7,9,0) and radius 5. [Test](../tests/accept_curves/test_analytic.py)

- **Expected** radii [5, 5], center [7, 9, 0], arc ends [[7, 4, 0], [12, 9, 0]], length 31.415927
- **Measured** radii [5, 5], center [7, 9, 0], arc ends [[7, 4, 0], [12, 9, 0]], length 31.415927
- **Recovery** Rejected radius edit without changing history or result. Untitled · curve_circle 2 · Enter a positive radius
- **Undo** Undo create curve_circle, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C012 · Studio Spline

Move a through point to (5,2,3), keep X and Z end slopes, check curvature response. [Test](../tests/accept_curves/test_analytic.py)

- **Expected** max gap 0, directions [[1, 0, 0], [0, 0, 1]], curvature changed True
- **Measured** max gap 6.2803698e-16, directions [[1, 0, 0], [2.9514502e-16, 5.3662731e-17, 1]], curvature changed True
- **Recovery** Rejected points edit without changing history or result. Untitled · studio_spline 1 · Select distinct, ordered spline points
- **Undo** Undo edit points, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.
- **Scope** End directions constrained. Curvature is measured.

## C013 · Text on geometry

Increase circular path R32 to R40, then edit A to A-8 at height 4. [Test](../tests/accept_curves/test_analytic.py)

- **Expected** string A-8, track True, loops 6, closed True
- **Measured** string A-8, track True, loops 6, closed True
- **Recovery** Rejected height edit without changing history or result. Untitled · text_curve 2 · Text does not fit. Reduce height or change the start distance
- **Undo** Undo edit text, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C014 · Curve on Surface

Trace both projection and geodesic on R10 barrel over 18 mm rise and 108°. [Test](../tests/accept_curves/test_derived.py)

- **Expected** geodesic length 26.063495, distinct True, max radial error [0, 0]
- **Measured** geodesic length 26.063495, distinct True, max radial error [4.8462603e-09, 7.2515025e-09]
- **Recovery** Rejected face edit without changing history or result. Untitled · curve_on_surface 3 · Missing or ambiguous face support. Reselect the face on this target
- **Undo** Undo create curve_on_surface, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C015 · Helix

Wind 1.25 left turns about Z with 8 mm pitch, R8 and 5° taper. [Test](../tests/accept_curves/test_analytic.py)

- **Expected** [[8, 0, 0], [0, -8.8748866, 10]]
- **Measured** [[8, 0, 0], [-5.1653324e-15, -8.8748866, 10]]
- **Recovery** Rejected taper edit without changing history or result. Untitled · helix 1 · The helix must stay clear of its axis and have positive height
- **Undo** Undo create helix, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C016 · General conic

Set conic middle weight to cos(45°) for a unit quarter circle. [Test](../tests/accept_curves/test_analytic.py)

- **Expected** length 1.5707963, ends [[1, 0, 0], [0, 1, 0]], tangents [[0, 1, 0], [-1, 0, 0]]
- **Measured** length 1.5707963, ends [[1, 0, 0], [0, 1, 0]], tangents [[0, 1, 0], [-1, 0, 0]]
- **Recovery** Rejected weight edit without changing history or result. Untitled · conic 1 · Use a positive middle weight
- **Undo** Undo create conic, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C017 · Law Curve

Evaluate (20t, 5 sin(360° t), 15t²) at t = 0.25, 0.5, 0.75. [Test](../tests/accept_curves/test_analytic.py)

- **Expected** [[5, 5, 0.9375], [10, 0, 3.75], [15, -5, 8.4375]]
- **Measured** [[5, 5, 0.9375], [10, 6.1062266e-16, 3.75], [15, -5, 8.4375]]
- **Recovery** Rejected x_law edit without changing history or result. Untitled · law_curve 1 · X at t = 0.5 · float division by zero
- **Undo** Undo create law_curve, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C019 · Fit Curve

Fit four ordered spatial points with a maximum error of 0.01 mm. [Test](../tests/accept_curves/test_analytic.py)

- **Expected** max gap 0
- **Measured** max gap 5.4930802e-15
- **Recovery** Rejected tolerance edit without changing history or result. Untitled · fit_curve 1 · Enter a positive tolerance
- **Undo** Undo create fit_curve, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C042 · Parabola

Compare focus (4,0) and directrix x=-4 distances at five lateral stations. [Test](../tests/accept_curves/test_analytic.py)

- **Expected** max error 0, vertex [0, 0, 0]
- **Measured** max error 0, vertex [0, 0, 0]
- **Recovery** Rejected focal edit without changing history or result. Untitled · parabola 1 · Enter a positive focal
- **Undo** Undo create parabola, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C043 · Hyperbola

Reverse the 3×4 hyperbola and check the left branch with foci at ±5. [Test](../tests/accept_curves/test_analytic.py)

- **Expected** vertex [-3, 0, 0], signed differences [6, 6, 6, 6, 6]
- **Measured** vertex [-3, 0, 0], signed differences [6, 6, 6, 6, 6]
- **Recovery** Rejected end edit without changing history or result. Untitled · hyperbola 2 · The end must be greater than the start
- **Undo** Undo create hyperbola, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C049 · Ellipse

Translate the center then edit the semi-axes separately from 9×3 to 11×6. [Test](../tests/accept_curves/test_analytic.py)

- **Expected** [[7, -4, 0], 11, 6]
- **Measured** [[7, -4, 0], 11, 6]
- **Recovery** Rejected minor edit without changing history or result. Untitled · ellipse 1 · Minor radius must be positive and cannot exceed the major radius
- **Undo** Undo edit minor, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C050 · Composite Curve

Order an 8 mm tangent lead and R5 quarter arc. [Test](../tests/accept_curves/test_edits.py)

- **Expected** length 15.853982, vertices [[5, -8, 0], [5, 0, 0], [0, 5, 0]], joint dot 1
- **Measured** length 15.853982, vertices [[5, -8, 0], [5, 0, 0], [6.3922861e-16, 5, 0]], joint dot 1
- **Recovery** Rejected sections edit without changing history or result. Untitled · composite 3 · Segment 2 has a 13.9284 mm gap. Check order and direction
- **Undo** Undo create composite, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C051 · Extract edge curve

Resize a 12×8×5 block to 30×8×9 and follow the top/front common edge. [Test](../tests/accept_curves/test_analytic.py)

- **Expected** length 30, midpoint [15, 0, 9]
- **Measured** length 30, midpoint [15, 0, 9]
- **Recovery** Rejected face edit without changing history or result. Untitled · extract_edge 2 · The chosen supports must share exactly one edge
- **Undo** Undo edit length, height, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C052 · Point-driven 3D spline

Interpolate four noncoplanar points and sweep a Ø2 solid tube along the path. [Test](../tests/accept_curves/test_analytic.py)

- **Expected** max gap 0, solids 1, cap clearance [0, 0]
- **Measured** max gap 3.5803617e-15, solids 1, cap clearance [3.5098894e-15, 5.7943007e-14]
- **Recovery** Rejected points edit without changing history or result. Untitled · studio_spline 1 · Select distinct, ordered spline points
- **Undo** Undo create tube, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C020 · Project Curve

Project (15,3,z) onto R10 barrel along normal and X, compare branch centers. [Test](../tests/accept_curves/test_derived.py)

- **Expected** normal [9.8058068, 1.9611614, 5], vector [[-9.539392, 3, 5], [9.539392, 3, 5]]
- **Measured** normal [9.8058068, 1.9611614, 5], vector [[-9.539392, 3, 5], [9.539392, 3, 5]]
- **Recovery** Rejected direction edit without changing history or result. Untitled · project_curve 4 · No curve found on the selected support
- **Undo** Undo create project_curve, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C021 · Intersection Curve

Intersect the XY plane with a barrel resized from Ø20 to Ø10. [Test](../tests/accept_curves/test_derived.py)

- **Expected** circumference 31.415927, center [0, 0, 0]
- **Measured** circumference 31.415927, center [2.3714364e-14, 1.3322676e-16, 0]
- **Recovery** Rejected z edit without changing history or result. Untitled · intersection_curve 2 · No curve found on the selected support
- **Undo** Undo edit diameter, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C022 · Shadow Curve

Change viewing direction X to Z on a 14×10×4 prism with a Ø4 through hole. [Test](../tests/accept_curves/test_derived.py)

- **Expected** loops 2, total 60.566371
- **Measured** loops 2, total 60.566371
- **Recovery** Rejected plane edit without changing history or result. Untitled · shadow_curve 4 · Missing, suppressed or later reference · Missing. Reselect the input.
- **Undo** Undo edit plane, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C023 · Offset Curve

Offset a 14×10 rectangle by ±2 mm and check trimmed straight corners. [Test](../tests/accept_curves/test_derived.py)

- **Expected** sides [[6, 6, 10, 10], [14, 14, 18, 18]]
- **Measured** sides [[6, 6, 10, 10], [14, 14, 18, 18]]
- **Recovery** Rejected distance edit without changing history or result. Untitled · offset_curve 3 · Use a nonzero curve offset
- **Undo** Undo create offset_curve, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C024 · Offset Curve in Face

Reverse a 2 mm in-face offset and measure 4 mm separation in the developed cylinder. [Test](../tests/accept_curves/test_derived.py)

- **Expected** max radial error [0, 0], unrolled distance 4, length 26.063495
- **Measured** max radial error [4.1737493e-09, 4.1737476e-09], unrolled distance 4, length 26.063495
- **Recovery** Rejected distance edit without changing history or result. Untitled · offset_in_face 4 · The curve leaves the selected face or crosses an opening
- **Undo** Undo edit reverse, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C025 · Bridge Curve

Raise a bridge between R5 and R3 arcs from G0 through G1 to G2, measure both ends. [Test](../tests/accept_curves/test_derived.py)

- **Expected** ends [[5, 0, 0], [7, 10, 0]], tangents [[0, 1, 0], [0, 1, 0]], centers [[0, 0, 0], [4, 10, 0]]
- **Measured** ends [[5, -3.3306691e-16, 0], [7, 10, 0]], tangents [[0, 1, 0], [-2.0902334e-15, 1, 0]], centers [[8.8817842e-16, -3.3306691e-16, 0], [4, 10, 0]]
- **Recovery** Rejected continuity edit without changing history or result. Untitled · bridge 3 · Choose continuity from G0, G1, G2
- **Undo** Undo edit continuity, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C026 · Circular Blend Curve

Fillet the orthogonal legs 10×6 with radius 2. [Test](../tests/accept_curves/test_derived.py)

- **Expected** ends [[8, 0, 0], [10, 2, 0]], radius 2, tangents [[1, 0, 0], [0, 1, 0]]
- **Measured** ends [[8, -4.4408921e-16, 0], [10, 2, 0]], radius 2, tangents [[1, 0, -0], [-3.8285687e-16, 1, 0]]
- **Recovery** Rejected radius edit without changing history or result. Untitled · blend_curve 3 · Tangency lies outside a segment. Check radius and line directions
- **Undo** Undo create blend_curve, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C028 · Combined Projection

Combine plan (20,10) and elevation (20,30) by orthogonal projection. [Test](../tests/accept_curves/test_derived.py)

- **Expected** length 37.416574, mid [10, 5, 15]
- **Measured** length 37.416574, mid [10, 5, 15]
- **Recovery** Rejected axis2 edit without changing history or result. Untitled · combined_projection 3 · Projection directions must be independent
- **Undo** Undo create combined_projection, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C030 · Isoparametric curve

Extract U=0.5 from the bilinear spline with corner rise 8 mm. [Test](../tests/accept_curves/test_derived.py)

- **Expected** mid [10, 10, 2], length 20.396078, constant u 0.5
- **Measured** mid [10, 10, 2], length 20.396078, constant u 0.5
- **Recovery** Rejected parameter edit without changing history or result. Untitled · iso_curve 2 · Use a parameter from 0 to 1
- **Undo** Undo create iso_curve, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C032 · Section Curve

Section Ø10 at z=12 with -5 mm pitch and three stations. [Test](../tests/accept_curves/test_derived.py)

- **Expected** heights [2, 7, 12], total 94.24778
- **Measured** heights [2, 7, 12], total 94.24778
- **Recovery** Rejected pitch edit without changing history or result. Untitled · section_curve 4 · Section 3 does not cut a curve on the target
- **Undo** Undo create section_curve, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C035 · Mirror Curve

Extend x=[5,10] to x=[5,15] and compare centers across the YZ plane. [Test](../tests/accept_curves/test_derived.py)

- **Expected** pair [10, -10], length 10
- **Measured** pair [10, -10], length 10
- **Recovery** Rejected plane edit without changing history or result. Untitled · mirror_curve 4 · Missing, suppressed or later reference · Missing. Reselect the input.
- **Undo** Undo edit x2, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C036 · Offset 3D Curve

Compare -2 mm moving offsets with normalized Z × tangent at 11 spatial stations. [Test](../tests/accept_curves/test_derived.py)

- **Expected** max vector error 0
- **Measured** max vector error 8.9509042e-16
- **Recovery** Rejected distance edit without changing history or result. Untitled · offset_3d 2 · distance · Expected length, got angle
- **Undo** Undo create offset_3d, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C037 · Scale Curve

Double x=[5,10] about a datum centered at x=3. [Test](../tests/accept_curves/test_derived.py)

- **Expected** length 10, mid [12, 0, 0]
- **Measured** length 10, mid [12, 0, 0]
- **Recovery** Rejected factor edit without changing history or result. Untitled · scale_curve 3 · Use a positive scale factor that preserves the curve
- **Undo** Undo create scale_curve, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C038 · Trim and extend curves

Cross R5 twice and retain the interval containing (8,0,0). [Test](../tests/accept_curves/test_edits.py)

- **Expected** length 5, x [5, 10], linked True
- **Measured** length 5, x [5, 10], linked True
- **Recovery** Rejected keep_point edit without changing history or result. Untitled · trim_curve 3 · Pick away from a boundary intersection
- **Undo** Undo create trim_curve, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C039 · Edit arc length

Hold the terminal point (10,2,0) while lengthening R2 to a semicircle. [Test](../tests/accept_curves/test_derived.py)

- **Expected** length 6.2831853, ends [[10, 2, 0], [6, 2, 0]]
- **Measured** length 6.2831853, ends [[10, 2, 0], [6, 2, 0]]
- **Recovery** Rejected length edit without changing history or result. Untitled · arc_length 4 · Arc length exceeds the circumference
- **Undo** Undo create arc_length, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C040 · Edit curve parameters

Edit the trim boundary from R5 to R6 without changing the picked branch or parents. [Test](../tests/accept_curves/test_edits.py)

- **Expected** length 4, x [6, 10], linked True
- **Measured** length 4, x [6, 10], linked True
- **Recovery** Rejected radius edit without changing history or result. Untitled · trim_curve 3 · The boundary does not divide this curve into distinct branches
- **Undo** Undo edit radius, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C041 · Smooth curve chain

Smooth a 20×15 elbow within 1 mm and check both joins. [Test](../tests/accept_curves/test_edits.py)

- **Expected** dots [1, 1], within 1mm True
- **Measured** dots [1, 1], within 1mm True
- **Recovery** Rejected tolerance edit without changing history or result. Untitled · smooth_chain 4 · Enter a positive tolerance
- **Undo** Undo create smooth_chain, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C044 · Divide Curve

Divide an 18 mm line into six equal intervals. [Test](../tests/accept_curves/test_edits.py)

- **Expected** lengths [3, 3, 3, 3, 3, 3], total 18
- **Measured** lengths [3, 3, 3, 3, 3, 3], total 18
- **Recovery** Rejected count edit without changing history or result. Untitled · divide_curve 2 · Enter an integer count from 2 to 10000
- **Undo** Undo create divide_curve, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C046 · Smooth Spline

Smooth a seven-point spline at strength 0.7 and compare 151 curvature samples. [Test](../tests/accept_curves/test_edits.py)

- **Expected** peak reduced True, within 1mm True, end gaps [0, 0], dots [1, 1]
- **Measured** peak reduced True, within 1mm True, end gaps [0, 0], dots [1, 1]
- **Recovery** Rejected strength edit without changing history or result. Untitled · smooth_spline 2 · Smoothing strength must be greater than zero and at most one
- **Undo** Undo create smooth_spline, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C047 · Simplify Curve

Simplify six collinear segments with a 0.01 mm deviation budget. [Test](../tests/accept_curves/test_edits.py)

- **Expected** segments 1, length 18, gap 0
- **Measured** segments 1, length 18, gap 0
- **Recovery** Rejected tolerance edit without changing history or result. Untitled · simplify_curve 3 · Enter a positive tolerance
- **Undo** Undo create simplify_curve, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C053 · Join curves

Join a 5×4 elbow with a 0.00000005 mm gap and reject a 1 mm break. [Test](../tests/accept_curves/test_edits.py)

- **Expected** vertices 3, length 9, shared True
- **Measured** vertices 3, length 9, shared True
- **Recovery** Rejected x edit without changing history or result. Untitled · composite 3 · Segment 2 has a 1 mm gap. Check order and direction
- **Undo** Undo create composite, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.
- **Scope** Within 1e-7 mm chain tolerance.

## C054 · Reverse direction

Sweep the first 25% of a reversed 80 mm line with a 10×4 profile. [Test](../tests/accept_curves/test_edits.py)

- **Expected** volume 800, z bounds [60, 80]
- **Measured** volume 800, z bounds [60, 80]
- **Recovery** Rejected source edit without changing history or result. Untitled · reverse_curve 3 · Missing, suppressed or later reference · reverse_curve 3. Reselect the input.
- **Undo** Undo create sweep, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C055 · Extend by tangent or curvature

Continue an R4 arc by π mm with matched curvature. [Test](../tests/accept_curves/test_edits.py)

- **Expected** length 9.424778, gap 0, dot 1, curvatures [0.25, 0.25]
- **Measured** length 9.424778, gap 8.8817842e-16, dot 1, curvatures [0.25, 0.25]
- **Recovery** Rejected distance edit without changing history or result. Untitled · extend_curve 2 · A curvature extension must be shorter than one full turn
- **Undo** Undo create extend_curve, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## C056 · Rebuild spline

Refit a spatial spline with 10 poles and degree 4 at 0.005 mm tolerance. [Test](../tests/accept_curves/test_edits.py)

- **Expected** degree 4, poles 10, max sample error 0, report True
- **Measured** degree 4, poles 10, max sample error 2.342406e-05, report True
- **Recovery** Rejected degree, pole_count, tolerance edit without changing history or result. Untitled · rebuild_spline 2 · Sampled error 0.303998 mm exceeds 1e-05 mm. Adjust the fit or tolerance
- **Undo** Undo create rebuild_spline, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.
- **Scope** Bidirectional error sampled at 25 locations on each edge.

## C057 · Curve length and parameter

Read a quarter station from the end of a 10+6 mm path and finite-difference its tangent. [Test](../tests/accept_curves/test_edits.py)

- **Expected** station [10, 2, 0], distance 4, tangent [0, -1, 0], length 16
- **Measured** station [10, 2, 0], distance 4, tangent [0, -1, 0], length 16
- **Recovery** Rejected parameter edit without changing history or result. Untitled · curve_point 6 · Use a parameter from 0 to 1
- **Undo** Undo create curve_point, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.
- **Scope** Tangent verified from two neighboring point-on-curve stations.

## S011 · Swept

Sweep a line into an R10 semicircle between parallel guides. Check both sections and both untwisted sides. [Test](../tests/accept_surfaces/test_s_build.py)

- **Expected** max rail error 0, faces 1, boundary 4
- **Measured** max rail error 3.7514369e-14, faces 1, boundary 4
- **Recovery** Rejected y2 edit without changing history or result. Untitled · swept 5 · Section 2 and guide 2 must intersect exactly once
- **Undo** Undo create swept, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S031 · Sweep Along Guide

Sweep 10×4 and open 10 mm sections on the same 80 mm datum guide. [Test](../tests/accept_surfaces/test_s_build.py)

- **Expected** solid volume 3200, sheet area 800, sheet solids 0
- **Measured** solid volume 3200, sheet area 800, sheet solids 0
- **Recovery** Rejected output edit without changing history or result. Untitled · sweep 7 · Close section 1 for a solid or choose Sheet
- **Undo** Undo create sweep, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S034 · Tube from path

Replace an 80 mm centerline by a 20 mm lead and R30 elbow in a Ø12/8 tube. [Test](../tests/accept_surfaces/test_s_build.py)

- **Expected** straight volume 5026.5482, elbow volume 4217.5184, wall [False, True, False]
- **Measured** straight volume 5026.5482, elbow volume 4217.5184, wall [False, True, False]
- **Recovery** Rejected diameter edit without changing history or result. Untitled · tube 5 · Tube radius reaches the bend center on guide segment 2
- **Undo** Undo edit guide, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S012 · Through Curves

Loft coaxial R2, R4 and R5 profiles at z=0,10,20 with aligned +X seams. [Test](../tests/accept_surfaces/test_s_build.py)

- **Expected** volume 932.00582, profile error 0, seam points 0
- **Measured** volume 932.00582, profile error 1.6011864e-15, seam points 0
- **Recovery** Rejected sections edit without changing history or result. Untitled · through_curves 4 · Select at least two sections in order
- **Undo** Undo create through_curves, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S013 · Through Curve Mesh

Cross two families of three spatial splines. Inspect 13 points on each of six rails. [Test](../tests/accept_surfaces/test_s_build.py)

- **Expected** patches 4, free 8, max guide error 0
- **Measured** patches 4, free 8, max guide error 1.4321447e-14
- **Recovery** Rejected points edit without changing history or result. Untitled · curve_mesh 7 · Section 2 and guide 2 must intersect exactly once
- **Undo** Undo create curve_mesh, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S036 · Ruled Surface

Connect centered 10 and 20 mm lines 30 mm apart with linear generators. [Test](../tests/accept_surfaces/test_s_build.py)

- **Expected** area 450, max generator gap 0
- **Measured** area 450, max generator gap 0
- **Recovery** Rejected second edit without changing history or result. Untitled · ruled 3 · Check the result for intersecting or folded faces
- **Undo** Undo create ruled, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S037 · N-sided Surface

Fill a nonplanar pentagon and inspect all five seams at nine stations each. [Test](../tests/accept_surfaces/test_s_build.py)

- **Expected** sides 5, gaps [0, 0, 0, 0, 0], closed True
- **Measured** sides 5, gaps [0, 2.2247786e-16, 2.5123013e-15, 1.776411e-15, 6.9388939e-18], closed True
- **Recovery** Rejected sections edit without changing history or result. Untitled · fill 6 · Join all boundary endpoints before making a patch
- **Undo** Undo create fill, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.
- **Scope** Shallow rise 0.2 mm. OCCT rejected a 2 mm rise with this profile.

## S043 · Through Points

Interpolate the nine samples of z=xy/20 on a 3×3 grid. [Test](../tests/accept_surfaces/test_s_continuity.py)

- **Expected** max gap 0, corners 4
- **Measured** max gap 1.7763568e-15, corners 4
- **Recovery** Rejected columns edit without changing history or result. Untitled · through_points 1 · Enter a rectangular grid with at least two rows and columns
- **Undo** Undo create through_points, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S044 · From Poles

Raise the center pole of a biquadratic patch 8 mm. Compare six Bernstein weights. [Test](../tests/accept_surfaces/test_s_continuity.py)

- **Expected** heights [0, 0, 1.5, 2, 0, 0]
- **Measured** heights [0, 0, 1.5, 2, 0, 0]
- **Recovery** Rejected points edit without changing history or result. Untitled · through_points 1 · Enter a rectangular grid with at least two rows and columns
- **Undo** Undo edit points, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S045 · Fill Hole

Fill the open top on a 10×10×6 box and restore a watertight solid. [Test](../tests/accept_surfaces/test_s_topology.py)

- **Expected** free [4, 0], volume 600
- **Measured** free [4, 0], volume 600
- **Recovery** Rejected edges edit without changing history or result. Untitled · patch_openings 3 · Choose one free edge on each opening
- **Undo** Undo create patch_openings, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S046 · Bounded Plane

Bound a plane by a 10×10 loop with a central R2 opening. [Test](../tests/accept_surfaces/test_s_build.py)

- **Expected** area 87.433629, loops 2, void 2
- **Measured** area 87.433629, loops 2, void 2
- **Recovery** Rejected z edit without changing history or result. Untitled · bounded_plane 3 · FreeCAD exception thrown (Wires are not coplanar)
- **Undo** Undo create bounded_plane, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S047 · Patch Openings

Repair only the first of two R2 openings in a 20×10 sheet. [Test](../tests/accept_surfaces/test_s_topology.py)

- **Expected** area 187.43363, free 5, clearance [0, 2]
- **Measured** area 187.43363, free 5, clearance [0, 2]
- **Recovery** Rejected edges edit without changing history or result. Untitled · patch_openings 2 · Choose one free edge on each opening
- **Undo** Undo create patch_openings, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S048 · Four-point surface

Form a bilinear sheet on four corners with one raised 6 mm and inspect edge directions. [Test](../tests/accept_surfaces/test_s_continuity.py)

- **Expected** gaps [0, 0, 0, 0], top direction [0, 0.8, 0.6], bottom direction [1, 0, 0]
- **Measured** gaps [0, 0, 0, 0], top direction [0, 0.8, 0.6], bottom direction [1, 0, 0]
- **Recovery** Rejected points edit without changing history or result. Untitled · through_points 1 · Enter a rectangular grid with at least two rows and columns
- **Undo** Undo create through_points, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S049 · Sheet from faces

Follow top and right faces as a 20×10 block grows from 4 to 6 mm high. [Test](../tests/accept_surfaces/test_s_build.py)

- **Expected** area 260, faces 2, edges 7, shared 1
- **Measured** area 260, faces 2, edges 7, shared 1
- **Recovery** Rejected face edit without changing history or result. Untitled · sheet_faces 2 · Missing or ambiguous face support. Reselect the face on this target
- **Undo** Undo edit height, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S086 · Extruded sheet

Extrude an open 12 mm segment and a closed R3 circle 7 mm as sheets. [Test](../tests/accept_surfaces/test_s_build.py)

- **Expected** areas [84, 131.94689], solids [0, 0]
- **Measured** areas [84, 131.94689], solids [0, 0]
- **Recovery** Rejected end edit without changing history or result. Untitled · extrude 4 · Extrude limits must be distinct
- **Undo** Undo create extrude, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S087 · Revolved sheet

Revolve an 8 mm axial line at x=5 through 360° about Z, locate the seam. [Test](../tests/accept_surfaces/test_s_build.py)

- **Expected** area 251.32741, solids 0, seam [[5, 0, 4]]
- **Measured** area 251.32741, solids 0, seam [[5, 0, 4]]
- **Recovery** Rejected end edit without changing history or result. Untitled · revolve 2 · Revolve needs a nonzero sweep of at most one turn
- **Undo** Undo create revolve, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S040 · Bridge Surface

Halve G1 bridge influence between two curved sheets, inspect both boundaries. [Test](../tests/accept_surfaces/test_s_continuity.py)

- **Expected** adjusted True, gap 0, angle 0
- **Measured** adjusted True, gap 1.7763568e-15, angle 2.0673605e-14
- **Recovery** Rejected influence edit without changing history or result. Untitled · bridge_surface 3 · Separate the boundaries and use positive tangent influence
- **Undo** Undo edit influence, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S041 · Blend Corner

Join three perpendicular R2 rounds at the origin of a 20 mm cube. [Test](../tests/accept_surfaces/test_s_continuity.py)

- **Expected** closed True, seams 0, rolls [2, 2, 2], caps [2]
- **Measured** closed True, seams 0, rolls [2, 2, 2], caps [2]
- **Recovery** Rejected edges edit without changing history or result. Untitled · blend_corner 2 · The three edges must share one isolated corner
- **Undo** Undo create blend_corner, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S088 · Continuity constraints

Raise to G2, measure gap, normal angle and transverse normal curvature at nine stations per side. [Test](../tests/accept_surfaces/test_s_continuity.py)

- **Expected** [gap mm 0, normal deg 0, curvature per mm 0, gap mm 0, normal deg 0, curvature per mm 0]
- **Measured** [gap mm 1.7763568e-15, normal deg 5.4442327e-14, curvature per mm 1.8665625e-15, gap mm 3.6620534e-15, normal deg 1.2019899e-14, curvature per mm 5.9674488e-16]
- **Recovery** Rejected reverse_second edit without changing history or result. Untitled · bridge_surface 3 · The surface would fold. Check boundary orientation or reduce influence
- **Undo** Undo edit continuity, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.
- **Scope** Differential samples along both matched spline boundaries.

## S016 · Offset Surface

Offset an R5 barrel 2 mm inward with both normal directions. Reject collapse at and past the axis. [Test](../tests/accept_surfaces/test_s_topology.py)

- **Expected** radii [3, 3], areas [150.79645, 150.79645]
- **Measured** radii [3, 3], areas [150.79645, 150.79645]
- **Recovery** Rejected distance edit without changing history or result. Untitled · offset_surface 3 · Offset would fold face 1 at the cylinder axis (radius 5 mm). Reduce the inward offset
- **Undo** Undo create offset_surface, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.
- **Scope** Explicit analytic foldover check on cylinders.

## S017 · Thicken

Give a 10×8 sheet 2 mm thickness first on one side and then centered. [Test](../tests/accept_surfaces/test_s_topology.py)

- **Expected** volumes [160, 160], heights [[0, 2], [-1, 1]]
- **Measured** volumes [160, 160], heights [[0, 2], [-1, 1]]
- **Recovery** Rejected distance edit without changing history or result. Untitled · thicken 3 · Enter a nonzero face offset
- **Undo** Undo create thicken, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S055 · Extend Surface

Extend the U maximum edge 2.5 mm by natural and tangent rules, compare midspan deflection. [Test](../tests/accept_surfaces/test_s_continuity.py)

- **Expected** lengths [2.5, 2.5], dots [1, 1], unbent 0, bent True
- **Measured** lengths [2.5, 2.5], dots [1, 1], unbent 5.5511151e-16, bent True
- **Recovery** Rejected edges edit without changing history or result. Untitled · extend_surface 3 · Missing or ambiguous surface side. Reselect the boundary
- **Undo** Undo create extend_surface, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S021 · Trim Sheet

Project an R2 loop from z=3, switch retained region from disc to surrounding sheet. [Test](../tests/accept_surfaces/test_s_topology.py)

- **Expected** area 87.433629, void 2, free 5
- **Measured** area 87.433629, void 2, free 5
- **Recovery** Rejected keep_point edit without changing history or result. Untitled · trim_sheet 3 · Region point 1 must land inside exactly one region
- **Undo** Undo edit keep_point, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S022 · Extend Sheet

Extend the right side of a 10×10 sheet to the YZ datum at x=17. [Test](../tests/accept_surfaces/test_s_topology.py)

- **Expected** area 170, x 17, faces 2
- **Measured** area 170, x 17, faces 2
- **Recovery** Rejected end_plane edit without changing history or result. Untitled · extend_sheet 3 · Boundary extension runs parallel to the end plane
- **Undo** Undo create extend_sheet, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S023 · Trim and Extend

Trim horizontal overhang by 2 mm and extend the vertical sheet by 2 mm to match. [Test](../tests/accept_surfaces/test_s_topology.py)

- **Expected** x end 10, z start 0, areas [100, 100], free 6
- **Measured** x end 10, z start 0, areas [100, 100], free 6
- **Recovery** Rejected max_extension edit without changing history or result. Untitled · trim_extend 3 · The required trim or extension exceeds the maximum travel
- **Undo** Undo create trim_extend, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S024 · Sew

Sew six independent 10 mm squares into a cube. Omit one to check the four-edge warning. [Test](../tests/accept_surfaces/test_s_topology.py)

- **Expected** solids 1, volume 1000, free 0
- **Measured** solids 1, volume 1000, free 0
- **Recovery** Rejected tools edit without changing history or result. Untitled · sew 8 · Open shell with 4 free edges. Close the gaps or choose Sheet
- **Undo** Undo create sew, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S065 · Untrim

Untrim an 18×10 planar patch with an R2 interior cut, preserve outer bounds. [Test](../tests/accept_surfaces/test_s_topology.py)

- **Expected** area 180, restored 12.566371, free 4
- **Measured** area 180, restored 12.566371, free 4
- **Recovery** Rejected target edit without changing history or result. Untitled · untrim 2 · Missing, suppressed or later reference · Missing. Reselect the input.
- **Undo** Undo create untrim, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S066 · Delete Edge

Merge redundant coplanar seams on a closed 10×10×10 shell assembled from two halves. [Test](../tests/accept_surfaces/test_s_topology.py)

- **Expected** faces [10, 6], closed True, free 0, area 600
- **Measured** faces [10, 6], closed True, free 0, area 600
- **Recovery** Rejected target edit without changing history or result. Untitled · delete_edge 12 · No redundant sheet edges were found
- **Undo** Undo create delete_edge, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S068 · Patch

Replace both missing caps on an imported Ø8×10 cylinder and inspect each shared circular seam. [Test](../tests/accept_surfaces/test_s_topology.py)

- **Expected** rings [2, 2], volume 502.65482, free 0
- **Measured** rings [2, 2], volume 502.65482, free 0
- **Recovery** Rejected edges edit without changing history or result. Untitled · patch_openings 2 · Select a point on exactly one edge, away from its endpoints
- **Undo** Undo create patch_openings, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.
- **Scope** Patch Openings reconnects closed boundaries on a valid incomplete sheet.

## S069 · Unsew

Unsew a cube, extract top and bottom separately and offset only the top by 2 mm. [Test](../tests/accept_surfaces/test_s_topology.py)

- **Expected** edges 24, faces 6, solids 0, z [0, 10, 12]
- **Measured** edges 24, faces 6, solids 0, z [0, 10, 12]
- **Recovery** Rejected target edit without changing history or result. Untitled · unsew 9 · Select a shell or solid with faces
- **Undo** Undo create offset_surface, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.
- **Scope** Unsew separates the entire body. Extract Face selects sheets for individual edits.

## S025 · Edit surface poles

Edit pole (2,2) by +2 mm on a 3×4 net, undo, inspect the restored pole and redo. [Test](../tests/accept_surfaces/test_s_continuity.py)

- **Expected** before [10, 10, 2], after [10, 10, 4], center rise 0.375
- **Measured** before [10, 10, 2], after [10, 10, 4], center rise 0.375
- **Recovery** Rejected row edit without changing history or result. Untitled · surface_pole 2 · Enter an integer row from 1 to 3
- **Undo** Undo create surface_pole, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S027 · Match Edge

Match one U boundary to its neighbor at 0.7 influence and hold the far side. [Test](../tests/accept_surfaces/test_s_continuity.py)

- **Expected** gap mm 0, normal deg 0, curvature per mm 0, held 0
- **Measured** gap mm 5.0242959e-15, normal deg 7.9331335e-14, curvature per mm 8.6736174e-16, held 4.4408921e-16
- **Recovery** Rejected influence edit without changing history or result. Untitled · match_edge 3 · Use a positive support influence
- **Undo** Undo create match_edge, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S074 · Heal Surface

Heal a 0.005 mm gap within a 0.01 mm budget and inspect invalid-edge diagnostics. [Test](../tests/accept_surfaces/test_s_topology.py)

- **Expected** free [8, 6], area 200.05, tolerance ok True, invalid 0, diagnostic True
- **Measured** free [8, 6], area 200.05, tolerance ok True, invalid 0, diagnostic True
- **Recovery** Rejected tolerance edit without changing history or result. Untitled · heal_surface 2 · The selected patches do not form one connected shell
- **Undo** Undo create heal_surface, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S075 · Reverse Normal

Reverse a planar normal and compare +3 mm offsets of both sheets. [Test](../tests/accept_surfaces/test_s_topology.py)

- **Expected** z [3, -3], normal dot -1
- **Measured** z [3, -3], normal dot -1
- **Recovery** Rejected target edit without changing history or result. Untitled · reverse_surface 3 · Missing, suppressed or later reference · Missing. Reselect the input.
- **Undo** Undo create offset_surface, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## S076 · Change UV direction

Swap U and V on a 3×4 patch and measure coincident locations and normals. [Test](../tests/accept_surfaces/test_s_continuity.py)

- **Expected** area change 0, point error 0, normal dot 1, poles [4, 3]
- **Measured** area change 0, point error 0, normal dot 1, poles [4, 3]
- **Recovery** Rejected uv_action edit without changing history or result. Untitled · change_uv 3 · Choose uv_action from Swap, Reverse U, Reverse V
- **Undo** Undo create change_uv, compare prior state and redo measurement.
- **Reopen** FCStd reopen checked history, geometry and same measurement.

## A000 · Create assembly

Add an 8 × 6 × 4 mm block to a parent already containing a 600 mm³ plate. [Test](../tests/accept_assembly/test_product.py)

- **Expected** parent mm3 192, child mm3 600, children 1
- **Measured** parent mm3 192, child mm3 600, children 1
- **Recovery** Zero-length stock was rejected with the plate still present.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A002 · Add Component

Insert a saved rail twice at 18 mm pitch and move just the first rail. [Test](../tests/accept_assembly/test_product.py)

- **Expected** [[18, 0, 0], [1, [4, 2, 0], [18, 0, 0], 30, 30]]
- **Measured** [[18, 0, 0], [1, [4, 2, 0], [18, 0, 0], 30, 30]]
- **Recovery** A zero-pitch row failed before insertion.
- **Undo** Undid and redid both insertion and the independent move.
- **Reopen** Deleted the temporary source file and reopened the embedded pair with shared ownership.

## A003 · New component in place

Create Plate in place in an empty Guide assembly. [Test](../tests/accept_assembly/test_product.py)

- **Expected** [Guide, Plate, 1, 1]
- **Measured** [Guide, Plate, 1, 1]
- **Recovery** A blank component name left Guide empty.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A042 · Work on displayed assembly

Return from the rotated jaw to Work Root while retaining the world camera. [Test](../tests/accept_assembly/test_display.py)

- **Expected** [True, True, [[15, 4, 6], [1, 0, 0], [0, 1, 0], 2.5, 8, -12], 4]
- **Measured** [True, True, [[15, 4, 6], [1, 0, 0], [0, 1, 0], 2.5, 8, -12], 4]
- **Recovery** The target switch was held until the open view task was canceled.
- **Undo** The Work Root command left project data and undo depth unchanged.
- **Reopen** The work target is session state. The full assembly was remeasured after reopen.

## A096 · Make Work Part

Make Far jaw the Work Part and add an 84 mm³ stop to both shared jaws. [Test](../tests/accept_assembly/test_display.py)

- **Expected** [True, 564, 564, 4]
- **Measured** [True, 564, 564, 4]
- **Recovery** A negative-height stop failed with both jaws still displayed.
- **Undo** The target switch took no transaction. Undo and redo checked the shared edit.
- **Reopen** Reopened both original placements and measured both displayed uses.

## A006 · Fix and unfix

Fix a plate at (3, 5, 7) mm, then release its placement. [Test](../tests/accept_assembly/test_mates.py)

- **Expected** [0, 6, [3, 5, 7]]
- **Measured** [0, 6, [3, 5, 7]]
- **Recovery** A translation of the grounded plate failed.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A008 · Touch

Seat the spindle shoulder on the 8 mm plate while retaining spin. [Test](../tests/accept_assembly/test_mates.py)

- **Expected** [[-24, 0, 8], 1]
- **Measured** [[-24, 0, 8], 1]
- **Recovery** A lateral move off the bore axis was rejected.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A009 · Align

Align the XY planes and reverse the reference orientation. [Test](../tests/accept_assembly/test_mates.py)

- **Expected** [[0, 0, 1], [0, 0, -1], [3, 4, 0]]
- **Measured** [[0, 0, 1], [0, 0, -1], [3, 4, 0]]
- **Recovery** Adding the opposite orientation alongside the first constraint conflicted. Editing it succeeded.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A012 · Concentric or coaxial

Locate the spindle axis in the bore at X = −24 mm while retaining axial travel and spin. [Test](../tests/accept_assembly/test_mates.py)

- **Expected** [[-24, 0, 14], 2]
- **Measured** [[-24, 0, 14], 2]
- **Recovery** An unavailable bore axis was rejected before solving.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A013 · Rotation lock

Lock the seated spindle rotation and unlock it again. [Test](../tests/accept_assembly/test_mates.py)

- **Expected** [0, 1]
- **Measured** [0, 1]
- **Recovery** The locked spindle refused a 90° turn.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A019 · Move Component

Drag 40 × 16 pixels at 8 px/mm, cancel, move (8, −2, 0) mm and pivot 90° around (8, 4, 0). [Test](../tests/accept_assembly/test_interactive.py)

- **Expected** [[9, 8, 0], [12, 4, 0], [[8, 8, 0], [0, 1, 0], 3]]
- **Measured** [[9, 8, 0], [12, 4, 0], [[8, 8, 0], [6.123234e-17, 1, 0], 3]]
- **Recovery** Cancel discarded the drag. Track blocked a 2 mm normal translation.
- **Undo** Undid and redid both the vector and the offset pivot rotation.
- **Reopen** Reopened and rechecked the final origin, X direction and three planar freedoms.

## A025 · Show degrees of freedom

Read Spindle in the DOF dialog before constraints, after coaxial, seated and locked. [Test](../tests/accept_assembly/test_interactive.py)

- **Expected** [6, 2, 1, 0]
- **Measured** [6, 2, 1, 0]
- **Recovery** An attempted move of the locked pin was rejected.
- **Undo** Each constraint was undone and redone. The dialog left history untouched.
- **Reopen** The reopened report confirmed zero spindle freedoms and both named constraints.

## A031 · Mirror Assembly

Reuse the symmetric spindle across YZ, matching the opposite bore axis and original top face. [Test](../tests/accept_assembly/test_mates.py)

- **Expected** [[24, 0, 8], 1, 2, True]
- **Measured** [[24, 0, 8], 1, 2, True]
- **Recovery** The unresolved centerline blocked the mirror until a second bore was selected.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A004 · New parent

Group two shoes under a parent translated to (8, 5, 2) mm and rotated 90°. [Test](../tests/accept_assembly/test_product.py)

- **Expected** [[3, 5, 2], [23, 5, 2], [0, 5, 0]]
- **Measured** [[3, 5, 2], [23, 5, 2], [-3.061617e-16, 5, 0]]
- **Recovery** An empty selection left both siblings in the original parent.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A097 · Make Displayed Part

Display just the far jaw, change zoom and return to the complete assembly. [Test](../tests/accept_assembly/test_display.py)

- **Expected** [True, True, True, 4, [[15, 4, 6], [1, 0, 0], [0, 1, 0], 2.5, 8, -12]]
- **Measured** [True, True, True, 4, [[15, 4, 6], [1, 0, 0], [0, 1, 0], 2.5, 8, -12]]
- **Recovery** The other jaw was inaccessible during isolated display and a second Back was refused.
- **Undo** Display changes left project data and undo depth unchanged.
- **Reopen** The display stack is temporary. Both full-project placements were checked on native reopen.

## A098 · Remove occurrence

Remove one of three shared 480 mm³ shoes and explicitly release its bond. [Test](../tests/accept_assembly/test_product.py)

- **Expected** [2, 2, 960, 0]
- **Measured** [2, 2, 960, 0]
- **Recovery** A removal without permission to release Keeper was rejected.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A099 · Reparent between assemblies

Move the bonded shoe into Housing and explicitly match its reference to the second mount. [Test](../tests/accept_assembly/test_product.py)

- **Expected** [[23, 5, 2], [13, 5, 0], True, 1]
- **Measured** [[23, 5, 2], [13, 5, 0], True, 1]
- **Recovery** Leaving Keeper unresolved blocked transfer and retained both original poses.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A007 · Auto Align

Infer a planar constraint from opposed normals and flip the proposal. [Test](../tests/accept_assembly/test_mates.py)

- **Expected** [Align, True, [0, 0, 1]]
- **Measured** [Align, True, [0, 0, 1]]
- **Recovery** Mixing a plane and axis failed. Matching two planes offered reversible alignment.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A010 · Parallel

Keep a shoe normal parallel to X while translating it to (21, 7, −9) mm. [Test](../tests/accept_assembly/test_mates.py)

- **Expected** [[1, 0, 0], [21, 7, -9], 4]
- **Measured** [[1, -1.4782795e-16, 6.123234e-17], [21, 7, -9], 4]
- **Recovery** Turning the normal back to Z was blocked by the parallel relation.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A011 · Perpendicular

Change the parallel relation to 90° between the local Z and parent X axes. [Test](../tests/accept_assembly/test_mates.py)

- **Expected** [0, 5]
- **Measured** [1.2246468e-16, 5]
- **Recovery** An additional right-angle constraint contradicted the existing parallel relation.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A014 · Distance

Change an XY spacing from +3 to −7 mm. [Test](../tests/accept_assembly/test_mates.py)

- **Expected** [-7, 3]
- **Measured** [-7, 3]
- **Recovery** A second, contrary spacing failed without moving the shoe.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A015 · Angle

Rotate local X about Z through the 180° boundary, from 179° to 181°. [Test](../tests/accept_assembly/test_mates.py)

- **Expected** [[-0.9998477, 0.017452406, 0], [-0.9998477, -0.017452406, 0]]
- **Measured** [[-0.9998477, 0.017452406, 0], [-0.9998477, -0.017452406, 0]]
- **Recovery** A reference parallel to the turn axis has no usable projection and was rejected.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A016 · Bond

Translate the bonded lead to (15, 0, 0) mm and rotate 90° about Z. [Test](../tests/accept_assembly/test_mates.py)

- **Expected** [[15, 20, 0], [0, 1, 0]]
- **Measured** [[15, 20, 0], [6.123234e-17, 1, 0]]
- **Recovery** The follower could not move independently.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A017 · Center

Center the 12 mm shoe in a span growing from 80 to 100 mm. [Test](../tests/accept_assembly/test_mates.py)

- **Expected** [34, 44]
- **Measured** [34, 44]
- **Recovery** Nonparallel rail boundaries were rejected.
- **Undo** Undid and redid the Center constraint and subsequent width change.
- **Reopen** The shoe origin reopened at 44 mm.

## A021 · Edit assembly constraints

Edit the offset to 8 mm, suppress, resume and delete it. [Test](../tests/accept_assembly/test_mates.py)

- **Expected** [[3, 6, 3, 6], 8, 0]
- **Measured** [[3, 6, 3, 6], 8, 0]
- **Recovery** An angular input for a length was rejected before the edit.
- **Undo** Undid and redid each of the four relation transactions.
- **Reopen** The unconstrained pose reopened with six free motions and no stale relation.

## A026 · Show related constraints

Filter Related Constraints to Spindle and inspect both bore and shoulder markers. [Test](../tests/accept_assembly/test_interactive.py)

- **Expected** [[Concentric, Seat], [[Spindle, [-24, 0]], [Carrier, [-24, 0]]]]
- **Measured** [[Concentric, Seat], [[Spindle, [-24, 0]], [Carrier, [-24, 0]]]]
- **Recovery** The Spare filter showed only Rack. Returning to Spindle restored both colored references.
- **Undo** Closing the overlay cleared markers without a transaction.
- **Reopen** Native reopen confirmed the same related names for Spindle and Spare.

## A027 · Remember constraints

Reuse the two-sided centering relation on another instance of the shoe. [Test](../tests/accept_assembly/test_mates.py)

- **Expected** [44, 2, True]
- **Measured** [44, 2, True]
- **Recovery** A missing second rail face blocked reuse until the original matching pair was retained.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A100 · Constraint diagnostics

Diagnose a conflicting lift and identify a redundant duplicate of Stop. [Test](../tests/accept_assembly/test_mates.py)

- **Expected** [-7, [Redundant relation Duplicate]]
- **Measured** [-7, [Redundant relation Duplicate]]
- **Recovery** The conflict named both Stop and Lift. The last solved height was retained.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A101 · Move by points or CSYS

Match a local grip at (2, 1, 0) mm to a quarter-turn mounting frame inside a rotated parent. [Test](../tests/accept_assembly/test_mates.py)

- **Expected** [[2, 1, 0], [9, 3, -1], [22, 14, 1], [-1, 0, 0]]
- **Measured** [[2, 1, 0], [9, 3, -1], [22, 14, 1], [-1, 1.2246468e-16, 0]]
- **Recovery** Matching the part to itself was rejected.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A102 · Move or copy a group

Copy the bonded group to (0, 18, 0) mm and move the copied lead independently. [Test](../tests/accept_assembly/test_mates.py)

- **Expected** [[20, 18, 0], [31, 18, 2], [15, 20, 0], 4]
- **Measured** [[20, 18, 0], [31, 18, 2], [15, 20, 0], 4]
- **Recovery** The copied follower remained constrained to its own lead.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A024 · Arrangements

Restore Working and preview Service from its stored placement and suppression settings. [Test](../tests/accept_assembly/test_variants.py)

- **Expected** [[3, 23], [53, 5, 2], False]
- **Measured** [[3, 23], [53, 5, 2], False]
- **Recovery** A missing arrangement left the Service position unchanged.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A030 · Component Pattern

Change a four-post quarter-turn pattern to five positions at 60° and omit station 3. [Test](../tests/accept_assembly/test_variants.py)

- **Expected** [[0, -12, 1], 4, [3], [-12, -6, 6, 12]]
- **Measured** [[-2.2043642e-15, -12, 1], 4, [3], [-12, -6, 6, 12]]
- **Recovery** A complete turn as the pitch would repeat the seed and was refused.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A032 · Make Unique

Make the right shoe unique and increase its height from 8 to 13 mm. [Test](../tests/accept_assembly/test_product.py)

- **Expected** [480, 780, 2, True]
- **Measured** [480, 780, 2, True]
- **Recovery** An empty unique-part name preserved the shared definition.
- **Undo** Undid and redid separation and the height edit independently.
- **Reopen** Both different volumes and definition identities survived reopen.

## A034 · Replace Component

Replace the supporting block by matching its top face by name, then repair a renamed face. [Test](../tests/accept_assembly/test_product.py)

- **Expected** [8, 14, 18, True]
- **Measured** [8, 14, 18, True]
- **Recovery** No matching top name blocked replacement until the new face was explicitly chosen.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A036 · Component array

Create a two-row, four-column grid of one shoe, omitting station 3. [Test](../tests/accept_assembly/test_variants.py)

- **Expected** [7, 1, 7, [60, 16, 0]]
- **Measured** [7, 1, 7, [60, 16, 0]]
- **Recovery** A 1,600-position request exceeded the station limit and allocated no occurrences.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A037 · Edit array properties

Adjust grid pitches from 20 and 16 mm to 24 and 19 mm, retaining the excluded ID. [Test](../tests/accept_assembly/test_variants.py)

- **Expected** [[72, 19, 0], True, True]
- **Measured** [[72, 19, 0], True, True]
- **Recovery** Excluding the seed was rejected. The omitted station remained recoverable.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A038 · Reflect component

Reflect a stop with a 3 mm blind bore across the assembly YZ plane. [Test](../tests/accept_assembly/test_variants.py)

- **Expected** [47, 16, 15, 18, 1]
- **Measured** [47, 16, 15, 18, 1]
- **Recovery** An axis selected as the mirror plane was rejected.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.
- **Scope** Values are bore X and Y, lower and upper Z in mm and rotation determinant.

## A039 · Edit suppression rule

Lower the length threshold to 10 mm and drive Span from 9 to 12 mm. [Test](../tests/accept_assembly/test_variants.py)

- **Expected** [2, 1, True]
- **Measured** [2, 1, True]
- **Recovery** A length-to-angle comparison was refused.
- **Undo** Undid and redid the predicate edit and dimension change.
- **Reopen** Reopened the rule with the right shoe inactive.

## A040 · Suppress component

Suppress the moving shoe and read back the default STEP assembly. [Test](../tests/accept_assembly/test_variants.py)

- **Expected** [False, True, 1, 480]
- **Measured** [False, True, 1, 480]
- **Recovery** A suppressed reference would break Tie, so only the follower could be suppressed.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.
- **Scope** The STEP readback used the integrated reader.

## A041 · Unsuppress component

Resume the follower after moving its reference and recover the bonded 20 mm offset. [Test](../tests/accept_assembly/test_variants.py)

- **Expected** [[32, 8, 4], 0, 2]
- **Measured** [[32, 8, 4], 0, 2]
- **Recovery** Restoration first failed with the reference suppressed. Restoring it allowed reseating.
- **Undo** Undo removed the follower again. Redo restored the solved pair.
- **Reopen** Reopened the pair and checked the recovered follower placement.

## A103 · Linked and independent hands

Move the original bore from local X = 5 to 7 mm and compare the two reflected definitions. [Test](../tests/accept_assembly/test_variants.py)

- **Expected** [-45, 45, 47]
- **Measured** [-45, 45, 47]
- **Recovery** Moving the bore outside the stock was rejected.
- **Undo** Undid and redid both the independent mirror and the original hole edit.
- **Reopen** Remeasured original, linked and independent bore X coordinates after reopen.

## A104 · Mirror subassembly

Mirror a nested bonded unit and explicitly remap its 4 mm seat to the parent plane. [Test](../tests/accept_assembly/test_variants.py)

- **Expected** [[[-23, 5, 6], [-3, 5, 6]], 1, True]
- **Measured** [[[-23, 5, 6], [-3, 5, 6]], 1, True]
- **Recovery** The missing Seat mapping blocked the nested mirror.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A043 · Manage reference sets

Save Keeper only as a reference set on the two-use slide definition. [Test](../tests/accept_assembly/test_display.py)

- **Expected** [2, 2, True, 2]
- **Measured** [2, 2, True, 2]
- **Recovery** Using a sibling occurrence as a local body was rejected.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A045 · Isolate components

Isolate Right in Service and restore the prior two-slide scene. [Test](../tests/accept_assembly/test_display.py)

- **Expected** [[Left, Right], [Right], [Left, Right]]
- **Measured** [[Left, Right], [Right], [Left, Right]]
- **Recovery** End isolate restored Left while Third remained hidden.
- **Undo** Temporary isolation left the native project and undo depth unchanged.
- **Reopen** Only the saved Service mask persists. It was checked on reopen.

## A046 · Assign reference set

Display only Keeper on Left, keeping Right and both exact shapes complete. [Test](../tests/accept_assembly/test_display.py)

- **Expected** [[True], 2, 4, 540, 540]
- **Measured** [[True], 2, 4, 540, 540]
- **Recovery** A missing reference set left both representations intact.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A047 · Find component

Find repeated inserts by name and red finish, then pick South/Insert by path. [Test](../tests/accept_assembly/test_display.py)

- **Expected** [[North / Insert, South / Insert], [North / Insert, South / Insert], [South / Insert]]
- **Measured** [[North / Insert, South / Insert], [North / Insert, South / Insert], [South / Insert]]
- **Recovery** An empty result for green recovered by correcting the finish.
- **Undo** Selecting a result and closing Find left state and history unchanged.
- **Reopen** All three searches were repeated after native reopen.

## A048 · Hide in view

Hide Third in Service and leave Front and the current scene intact. [Test](../tests/accept_assembly/test_display.py)

- **Expected** [0, True]
- **Measured** [0, True]
- **Recovery** An unavailable named view was rejected.
- **Undo** Undo restored both named views and redo restored the Service override.
- **Reopen** Reopened both saved views and checked their independent visibility lists.

## A049 · Show in view

Show Third in the current view without overwriting the saved Service view. [Test](../tests/accept_assembly/test_display.py)

- **Expected** [[Left, Right, Third], [Left, Right], [Left, Right, Third]]
- **Measured** [[Left, Right, Third], [Left, Right], [Left, Right, Third]]
- **Recovery** Cancel returned the preview to two visible slides.
- **Undo** The current view override did not enter project history.
- **Reopen** Native reopen retained the saved Service mask and the unaltered Front view.

## A105 · Load and unload components

Unload both pins, query full solids, make one pin current and reload the other. [Test](../tests/accept_assembly/test_display.py)

- **Expected** [True, True, 3, 5, True, 4]
- **Measured** [True, True, 3, 5, True, 4]
- **Recovery** The current Work Part refused unloading.
- **Undo** Load changes left the feature tree and undo depth intact.
- **Reopen** Native reopen resolved all five bodies despite the previous unload.
- **Scope** Visible-only transfer flags the omission. Full analyses resolve packed bodies on demand.

## A106 · Parts list and quantities

Read the full Guide parts list including both independent handed stops. [Test](../tests/accept_assembly/test_display.py)

- **Expected** Plate [Part, 1], Pin [Part, 2], StopL [Part, 1], StopR [Part, 1], Stops [Assembly, 1]
- **Measured** Plate [Part, 1], Pin [Part, 2], Stops [Assembly, 1], StopL [Part, 1], StopR [Part, 1]
- **Recovery** Closed the parts list and repeated the query from the reopened model.
- **Undo** Read-only report left project data and undo depth unchanged.
- **Reopen** Rebuilt and recounted the five definition rows on native reopen.

## A055 · Geometry linker

Link the 10 × 6 × 4 mm plate into Pocket at (20, 5, 0) mm, rotated 90°. [Test](../tests/accept_assembly/test_links.py)

- **Expected** [[-2, 15, 2], 240, 6, 10]
- **Measured** [[-2, 15, 2], 240, 6, 10]
- **Recovery** A self-reference to Pocket was rejected without a history entry.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A056 · Association manager

Inspect the suspended envelope and its missing parent in Associations. [Test](../tests/accept_assembly/test_links.py)

- **Expected** [1, Suppressed, True, True]
- **Measured** [1, Suppressed, True, True]
- **Recovery** Deleting an active source failed. The suspended link cannot resume with the parent missing.
- **Undo** Canceling the proposed repair preserved state and depth.
- **Reopen** Reopened the suspended link and verified its source and destination paths.
- **Scope** The manager labels this inactive link Suppressed. The missing feature is detected on resume.

## A057 · Interface linker

Build a shoe at the published mounting plane in a die translated 15 mm along Z. [Test](../tests/accept_assembly/test_links.py)

- **Expected** [-11, -7, 80]
- **Measured** [-11, -7, 80]
- **Recovery** A raw body ID was rejected as a publication.
- **Undo** Undid and redid the linked plane, linked thickness and resulting shoe separately.
- **Reopen** Reopened the die and measured local Z limits and volume.

## A058 · Product interface

Publish the Support datum and Web dimension for the Die part. [Test](../tests/accept_assembly/test_links.py)

- **Expected** [[Mounting plane, plane, True], [Stock thickness, expression, True]]
- **Measured** [[Mounting plane, plane, True], [Stock thickness, expression, True]]
- **Recovery** Duplicate publication name rejected. Both publications are consumed in the die.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A062 · Relink

Confirm the replacement plate then restore the envelope with the same link ID. [Test](../tests/accept_assembly/test_links.py)

- **Expected** [True, True, [32, 4, 1.5], 336]
- **Measured** [True, True, [32, 4, 1.5], 336]
- **Recovery** The task blocked OK until explicit confirmation and Cancel preserved the suspended link.
- **Undo** Undo restored the old parent reference. Redo retained the verified one.
- **Reopen** The replacement source ID, local center and volume survived native reopen.

## A064 · Synchronize links

Change Web from 4 to 7 mm and synchronize the plate, pocket and die. [Test](../tests/accept_assembly/test_links.py)

- **Expected** [420, 420, [-8, -1, 140]]
- **Measured** [420, 420, [-8, -1, 140]]
- **Recovery** Removing the used mounting plane publication was blocked.
- **Undo** The update took one undo step. Synchronize added no redundant transaction.
- **Reopen** All three volumes and both shoe elevations regenerated on reopen.

## A069 · New clearance study

Select four slides, excluding the outermost pair, with a 4 mm tolerance. [Test](../tests/accept_assembly/test_clearance.py)

- **Expected** [True, True, 4 mm, Not run]
- **Measured** [True, True, 4 mm, Not run]
- **Recovery** A self-pair was rejected before creating the study.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A070 · Manage clearance studies

Rename Slide travel to Stroke without losing the measured pairs. [Test](../tests/accept_assembly/test_clearance.py)

- **Expected** [True, Stroke, Current, A + B [Contact, 0, 0, False], A + C [Clearance, 9, 0, False], A + Rack / D [Excluded], B + C [Penetration, 0, 120, False], B + Rack / D [Clearance, 12, 0, False], C + Rack / D [Clearance, 3, 0, True]]
- **Measured** [True, Stroke, Current, A + B [Contact, 0, 0, False], A + C [Clearance, 9, 0, False], A + Rack / D [Excluded], B + C [Penetration, 0, 120, False], B + Rack / D [Clearance, 12, 0, False], C + Rack / D [Clearance, 3, 0, True]]
- **Recovery** A case-insensitive duplicate study name was rejected.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A071 · Interference and clearance

Measure slides covering X = [0,12], [12,24], [21,33], [36,48] mm. [Test](../tests/accept_assembly/test_clearance.py)

- **Expected** A + B [Contact, 0, 0, False], A + C [Clearance, 9, 0, False], A + Rack / D [Excluded], B + C [Penetration, 0, 120, False], B + Rack / D [Clearance, 12, 0, False], C + Rack / D [Clearance, 3, 0, True]
- **Measured** A + B [Contact, 0, 0, False], A + C [Clearance, 9, 0, False], A + Rack / D [Excluded], B + C [Penetration, 0, 120, False], B + Rack / D [Clearance, 12, 0, False], C + Rack / D [Clearance, 3, 0, True]
- **Recovery** Cancel at the fourth pair discarded the partial result.
- **Undo** Undo restored all preceding inputs. Redo reproduced the measurement.
- **Reopen** Reopened the native copy and repeated the measurement, topology and placement checks.

## A072 · Report interference pairs

Read both occurrence paths, witness separations and overlaps for a nested rack. [Test](../tests/accept_assembly/test_clearance.py)

- **Expected** A + B [Contact, 0, 0, False], A + C [Clearance, 9, 0, False], A + Rack / D [Excluded], B + C [Penetration, 0, 120, False], B + Rack / D [Clearance, 12, 0, False], C + Rack / D [Clearance, 3, 0, True]
- **Measured** A + B [Contact, 0, 0, False], A + C [Clearance, 9, 0, False], A + Rack / D [Excluded], B + C [Penetration, 0, 120, False], B + Rack / D [Clearance, 12, 0, False], C + Rack / D [Clearance, 3, 0, True]
- **Recovery** Cancel kept the previous result. Moving the rack marked it stale.
- **Undo** Report and export left history unchanged. Undoing the rack move restored Current status.
- **Reopen** Repeated all six pair checks and parsed the regenerated CSV after native reopen.

## A076 · Export clearance report

Parse the CSV and match path IDs, units, excluded pair and 4 mm tolerance. [Test](../tests/accept_assembly/test_clearance.py)

- **Expected** A + B [Contact, 0, 0, False], A + C [Clearance, 9, 0, False], A + Rack / D [Excluded], B + C [Penetration, 0, 120, False], B + Rack / D [Clearance, 12, 0, False], C + Rack / D [Clearance, 3, 0, True]
- **Measured** A + B [Contact, 0, 0, False], A + C [Clearance, 9, 0, False], A + Rack / D [Excluded], B + C [Penetration, 0, 120, False], B + Rack / D [Clearance, 12, 0, False], C + Rack / D [Clearance, 3, 0, True]
- **Recovery** Stale export was rejected without overwriting the previous CSV.
- **Undo** Report and export left history unchanged. Undoing the rack move restored Current status.
- **Reopen** Repeated all six pair checks and parsed the regenerated CSV after native reopen.

## A078 · Study summary

Reconcile all six unordered pairs against the tested and excluded counts. [Test](../tests/accept_assembly/test_clearance.py)

- **Expected** total 6, tested 5, excluded 1, contact 1, penetration 1, clearance 3, below 1
- **Measured** total 6, excluded 1, tested 5, penetration 1, contact 1, clearance 3, below 1
- **Recovery** Cancel kept the previous result. Moving the rack marked it stale.
- **Undo** Report and export left history unchanged. Undoing the rack move restored Current status.
- **Reopen** Repeated all six pair checks and parsed the regenerated CSV after native reopen.

## H009 · Selection rules

Sum selected curve lengths for single, tangent, connected and feature rules from a 3 mm seed. [Test](../tests/accept_analysis/test_reuse.py)

- **Expected** [3, 7, 12, 14]
- **Measured** [3, 7, 12, 14]
- **Recovery** Replaced a rejected face seed with an edge.
- **Undo** Selection left state and undo depth unchanged.
- **Reopen** Reapplied all rules to the reopened sketch.

## H010 · Assembly Navigator

Click a nested occurrence, make it the Work Part and check the bold leaf, ordinary parent and displayed root. [Test](../tests/accept_analysis/test_view.py)

- **Expected** [True, True, True, False, True]
- **Measured** [True, True, True, False, True]
- **Recovery** An open command prevented switching. Canceled it before switching.
- **Undo** Selection and Work Part changes left history untouched.
- **Reopen** The complete occurrence path survived native reopen.

## H011 · Context shortcuts

Start Extrude with the assigned keyboard shortcut on a preselected radius 5 mm circle and extrude 8 mm. [Test](../tests/accept_analysis/test_view.py)

- **Expected** [True, 628.31853]
- **Measured** [True, 628.31853]
- **Recovery** Canceled the missing-section command and relaunched it with the circle selected.
- **Undo** Undid and redid the extrusion.
- **Reopen** Reopened the native parent link and solid.

## H012 · Favorites and customization

Save two favorites and restore their order and keyboard assignment in a fresh window. [Test](../tests/accept_analysis/test_view.py)

- **Expected** [[extrude, Ctrl+Alt+E], [block, ]]
- **Measured** [[extrude, Ctrl+Alt+E], [block, ]]
- **Recovery** Rejected a reserved shortcut and verified the prior file was unchanged.
- **Undo** Favorites left the model and undo depth unchanged.
- **Reopen** Reopened with the same isolated user profile.

## H013 · Feature properties

Assign a Boolean property, rename and hide a block, then look up its original identity. [Test](../tests/accept_analysis/test_reuse.py)

- **Expected** [True, Housing block, True, True, False]
- **Measured** [True, Housing block, True, True, False]
- **Recovery** Corrected a rejected empty name.
- **Undo** Undid and redid the last accepted edit.
- **Reopen** Reopened the native project and repeated the check.

## K001 · Create Sketch

Attach a segment to a datum at Z = 3, move the datum to Z = 7 and measure both ends. [Test](../tests/accept_sketch/test_geometry.py)

- **Expected** [[0, 0, 7], [8, 6, 7]]
- **Measured** [[0, 0, 7], [8, 6, 7]]
- **Recovery** Used the offset datum after rejecting a missing support.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K002 · Section inside a feature

Sketch 40 by 20 inside a 13 mm extrusion. Return, cancel a bad re-edit and measure the single-transaction result. [Test](../tests/accept_sketch/test_panel.py)

- **Expected** [13 mm, 2, 10400]
- **Measured** [13 mm, 2, 10400]
- **Recovery** Canceled a negative height and accepted the original provisional section.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K003 · Sketch orientation

Turn local X onto Y, project (20, 5, 30) onto XY and flip the normal. Locate the origin and local (10, 5). [Test](../tests/accept_sketch/test_geometry.py)

- **Expected** [[20, 5, 0], [25, 15, 0]]
- **Measured** [[20, 5, 0], [25, 15, 0]]
- **Recovery** Selected the rotated X axis after the perpendicular Z direction failed.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K004 · Finish or cancel

Cancel a standalone circle and finish a 24 mm segment. Count surviving shapes and sketches and measure its length. [Test](../tests/accept_sketch/test_panel.py)

- **Expected** [1, 1, 24]
- **Measured** [1, 1, 24]
- **Recovery** Confirmed cancel removed the overlay without changing history and opened a fresh sketch.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K008 · Profile and line

Place three consecutive lines with Infer and snap the last to the first. Count inferred joins and inspect the closed triangle. [Test](../tests/accept_sketch/test_panel.py)

- **Expected** [3, True, 400]
- **Measured** [3, True, 400]
- **Recovery** Picked a distinct endpoint after an attempted zero-length line.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K009 · Rectangle

Pick opposite corners, center and corner, then three points at 45°. Compare rectangle centroids and areas. [Test](../tests/accept_sketch/test_panel.py)

- **Expected** [[-42.5, 4, 120], [0, 0, 140], [30, 10, 200]]
- **Measured** [[-42.5, 4, 120], [-5.8980598e-17, -9.5161974e-17, 140], [30, 10, 200]]
- **Recovery** Picked a nonzero height after a flat rectangle was refused.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K010 · Circle

Change a 6 mm diameter to a driven 7 mm radius and check the fixed center. [Test](../tests/accept_sketch/test_geometry.py)

- **Expected** [[8, -2, 0], 7]
- **Measured** [[8, -2, 0], 7]
- **Recovery** Corrected a negative radius.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K011 · Arc

Pick a semicircle through three points, a centered quarter arc and a tangent continuation. Measure radii and lengths. [Test](../tests/accept_sketch/test_panel.py)

- **Expected** [[6, 9.424778], [8, 12.566371], [10, 31.415927]]
- **Measured** [[6, 9.424778], [8, 12.566371], [10, 31.415927]]
- **Recovery** Replaced a collinear third pick without losing the first two.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K014 · Point and construction geometry

Move a point along a construction line. Check the output edge count, bore location and material removed through 5 mm. [Test](../tests/accept_sketch/test_geometry.py)

- **Expected** [0, [24, 8, 5], 62.831853]
- **Measured** [0, [24, 8, 5], 62.831853]
- **Recovery** Restored the referenced point identity after replacing it was refused.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K024 · Coincident and point on curve

Drag a shared endpoint toward (8, 7) while constraining it to the construction line Y = 3. [Test](../tests/accept_sketch/test_relations.py)

- **Expected** [8, 3, 8, 3, 2]
- **Measured** [8, 3, 8, 3, 2]
- **Recovery** Rejected a whole-line drag and dragged its endpoint.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K025 · Horizontal and vertical

Align two skewed segments on a plane tilted 30° and turned 25°. Check maximum tangent projections onto its axes. [Test](../tests/accept_sketch/test_relations.py)

- **Expected** [1, 1, 0]
- **Measured** [1, 1, 6.7817298e-17]
- **Recovery** Dropped the contradictory horizontal constraint from the vertical line.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K031 · Fix and release

Read line freedom before fixing, while fixed and after suppressing Fix, then inspect movable rows. [Test](../tests/accept_sketch/test_relations.py)

- **Expected** [4, 0, 4, [1]]
- **Measured** [4, 0, 4, [1]]
- **Recovery** Selected the existing row after an absent Fix reference was refused.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K032 · Driving dimensions

Drive X and Y distances, 10 mm length, 30° angle, diameter 6 and radius 5. Check endpoints and diameters. [Test](../tests/accept_sketch/test_relations.py)

- **Expected** [-3, 2, 5.660254, 7, 6, 10]
- **Measured** [-3, 2, 5.660254, 7, 6, 10]
- **Recovery** Removed a contradictory angle before committing.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K005 · Reattach Sketch

Reattach the 8 by 6 segment to YZ with horizontal Y. Measure both ends and its driven length. [Test](../tests/accept_sketch/test_geometry.py)

- **Expected** [[[0, 0, 0], [0, 8, 6]], 10]
- **Measured** [[[0, 0, 0], [0, 8, 6]], 10]
- **Recovery** Replaced a normal reference with an in-plane horizontal axis.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K006 · Project geometry

Project the same upper edge twice. Lengthen its block from 18 to 31 and inspect the link, copy and dependencies. [Test](../tests/accept_sketch/test_geometry.py)

- **Expected** [[31, True], [18, False]]
- **Measured** [[31, True], [18, False]]
- **Recovery** Kept the supporting block active after suppression was refused.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K007 · Intersection geometry

Intersect a block at Z = 1, double its width to 16 and measure the 12 by 16 perimeter and 4 mm extrusion. [Test](../tests/accept_sketch/test_geometry.py)

- **Expected** [56, 768]
- **Measured** [56, 768]
- **Recovery** Rejected a section above the body and retained the intersecting plane.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K012 · Ellipse and conic

Resize an ellipse to radii 6 and 4 and weight a rational quadratic as a unit quarter circle. Measure its length. [Test](../tests/accept_sketch/test_geometry.py)

- **Expected** [6, 4, 1.5707963]
- **Measured** [6, 4, 1.5707963]
- **Recovery** Corrected reversed radii and a negative conic weight.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K013 · Sketch spline

Raise the middle spline pole to Y = 12 between fixed horizontal lines. Measure both endpoint unit tangents. [Test](../tests/accept_sketch/test_geometry.py)

- **Expected** [[17, 12, 0], [1, 0, 0], [1, 0, 0]]
- **Measured** [[17, 12, 0], [1, 4.9883289e-23, 0], [1, 0, 0]]
- **Recovery** Kept smoothness on the endpoints after an interior pole was refused.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K015 · Slot

Double the slot width to 8. Inspect both end radii, four tangent dot products and perimeter. [Test](../tests/accept_sketch/test_geometry.py)

- **Expected** [[4, 4], [1, 1, 1, 1], 65.132741]
- **Measured** [[4, 4], [1, 1, 1, 1], 65.132741]
- **Recovery** Corrected a zero width.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K016 · Polygon

Turn a pentagon into a hexagon at radius 10 and 15° rotation. Check every side length and circumradius. [Test](../tests/accept_sketch/test_geometry.py)

- **Expected** [[10, 10, 10, 10, 10, 10], [10, 10, 10, 10, 10, 10]]
- **Measured** [[10, 10, 10, 10, 10, 10], [10, 10, 10, 10, 10, 10]]
- **Recovery** Changed an invalid two-sided request to six sides.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K017 · Sketch fillet and chamfer

Double a right-angle setback from 2 to 4. Measure both trimmed profiles and their original driving legs. [Test](../tests/accept_sketch/test_edit.py)

- **Expected** [[22.283185, 12, 12], [21.656854, 12, 12]]
- **Measured** [[22.283185, 12, 12], [21.656854, 12, 12]]
- **Recovery** Reduced a corner size that would consume the entire line.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.
- **Scope** Two straight parent lines with a common endpoint.

## K018 · Quick Trim

Trim a 20 mm line at a construction crossing. Check remaining freedom, reference length, edge length and preserved rules. [Test](../tests/accept_sketch/test_panel.py)

- **Expected** [5, 11, 11, [fix, horizontal]]
- **Measured** [5, 11, 11, [fix, horizontal]]
- **Recovery** Extended a missed construction boundary across the segment and reapplied Trim.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K019 · Extend and split

Extend an 8 mm line to X = 20 and split at one quarter. Check both lengths and all vertices. [Test](../tests/accept_sketch/test_edit.py)

- **Expected** [[5, 15], [0, 5, 20]]
- **Measured** [[5, 15], [0, 5, 20]]
- **Recovery** Replaced a missed boundary and an endpoint split with an intersecting line and interior split.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.
- **Scope** Line extension to a line segment and split by fraction.

## K020 · Offset profile

Offset a 12 by 6 rectangle outward by 2. Verify closure, area and each new corner. [Test](../tests/accept_sketch/test_edit.py)

- **Expected** [True, 160, [[0, 3], [0, 13], [16, 3], [16, 13]]]
- **Measured** [True, 160, [[0, 3], [0, 13], [16, 3], [16, 13]]]
- **Recovery** Changed a collapsing inward distance to an outward offset.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.
- **Scope** Numeric offset of a single closed sketch object.

## K021 · Mirror sketch geometry

Move and resize a circle mirrored about Y. Locate both centers and radii. [Test](../tests/accept_sketch/test_edit.py)

- **Expected** [[-13, 6, 3], [13, 6, 3]]
- **Measured** [[-13, 6, 3], [13, 6, 3]]
- **Recovery** Selected the in-plane Y axis after Z was rejected.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K022 · Pattern sketch geometry

Edit a row from one copy at pitch 9 to three at pitch 11. Check all centers and radii. [Test](../tests/accept_sketch/test_edit.py)

- **Expected** [[13, 6, 3], [24, 6, 3], [35, 6, 3], [46, 6, 3]]
- **Measured** [[13, 6, 3], [24, 6, 3], [35, 6, 3], [46, 6, 3]]
- **Recovery** Replaced a fractional copy count with an integer.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K023 · Move, rotate and copy

Move by (2, 4), rotate 90° around the origin and copy 10 mm in X. Check all four endpoints and free coordinates. [Test](../tests/accept_sketch/test_edit.py)

- **Expected** [[[-4, 3], [-4, 9], [6, 3], [6, 9]], 8]
- **Measured** [[[-4, 3], [-4, 9], [6, 3], [6, 9]], 8]
- **Recovery** Changed a zero displacement to 10 mm.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K026 · Parallel and perpendicular

Turn a driver to 30°. Measure its Y component and the parallel cross and perpendicular dot residuals. [Test](../tests/accept_sketch/test_relations.py)

- **Expected** [0.5, 0, 0]
- **Measured** [0.5, 5.5511151e-17, 5.5511151e-17]
- **Recovery** Replaced a length used as an angle with degrees.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K027 · Concentric and collinear

Drag the concentric center to (9, 12) and pull a collinear end toward (16, 2) off its Y = −2 axis. [Test](../tests/accept_sketch/test_relations.py)

- **Expected** [9, 12, 10, 9, 12, 4, 7, -2, 16, -2]
- **Measured** [9, 12, 10, 9, 12, 4, 7, -2, 16, -2]
- **Recovery** Selected a valid center after an unknown point was refused.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K028 · Equal length and radius

Use one 12 mm parameter for equal lines and equal circle diameters. Check both edge lengths and radii. [Test](../tests/accept_sketch/test_relations.py)

- **Expected** [[12, 12], [6, 6]]
- **Measured** [[12, 12], [6, 6]]
- **Recovery** Reverted an invalid angle declaration and edited the length parameter.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K029 · Tangent and smooth

Double the radius at a line-to-arc join. Measure the endpoint gap and tangent dot product. [Test](../tests/accept_sketch/test_geometry.py)

- **Expected** [8, 0, 1]
- **Measured** [8, 1.7763568e-15, 1]
- **Recovery** Dropped a self-referential smooth constraint and retained the tangent join.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.
- **Scope** Geometric tangent continuity. The separate spline test exercises Smooth at both ends.

## K030 · Symmetry and midpoint

Drive one symmetric circle center to (−12, 4) and inspect the opposite center and the construction-line midpoint. [Test](../tests/accept_sketch/test_relations.py)

- **Expected** [[-12, 4], [12, 4], [0, 2]]
- **Measured** [[-12, 4], [12, 4], [0, 2]]
- **Recovery** Removed a conflicting fixed point at the old midpoint seed.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K033 · Reference dimensions

Add a reference distance across the line. Compare freedom before and after, measured length and redundant equations. [Test](../tests/accept_sketch/test_relations.py)

- **Expected** [4, 4, 10, []]
- **Measured** [4, 4, 10, []]
- **Recovery** Replaced a missing reference point with the line end.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K034 · Inferred relations

Ignore a horizontal suggestion, then keep an inferred midpoint. Check saved relation types and remaining freedom. [Test](../tests/accept_sketch/test_panel.py)

- **Expected** [horizontal, [[midpoint, True]], 6]
- **Measured** [horizontal, [[midpoint, True]], 6]
- **Recovery** Verified Ignore left no constraints before accepting a different suggestion.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K035 · Sketch Navigator

Inspect a linked reference, movable line, relation and measured distance. Find conflicting lengths in Sketch Navigator. [Test](../tests/accept_sketch/test_panel.py)

- **Expected** [[Movable, Active, Ref  10 mm], [Issues, Conflict, [1]], 10, True, True]
- **Measured** [[Movable, Active, Ref  10 mm], [Issues, Conflict, [1]], 10, True, True]
- **Recovery** Selected and suppressed the conflicting dimension in the navigator before finishing.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K036 · Degrees of freedom

Anchor and level a segment, then remove its last freedom by setting length 14. [Test](../tests/accept_sketch/test_relations.py)

- **Expected** [1, 0, defined, [], 14]
- **Measured** [1, 0, defined, [], 14]
- **Recovery** Replaced an angular entry with a length.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K037 · Conflict diagnosis

Duplicate a 9 mm length and then set its copy to 13 mm. Check the redundant row and both conflict labels. [Test](../tests/accept_sketch/test_relations.py)

- **Expected** [[D2], True, [], 9]
- **Measured** [[D2], True, [], 9]
- **Recovery** Suppressed the conflicting copy and verified the original length.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## K038 · Profile validation

Locate owners and endpoints of a gap, overlap, collapsed line and bow tie. Close the open section and check its area. [Test](../tests/accept_sketch/test_edit.py)

- **Expected** [[[gap, [1], [[0, 0], [10, 0]]], [overlap, [1, 2], [[3, 0], [7, 0]]], [zero, [1], [[3, 4]]], [crossing, [1], [[5, 5]]]], [], 80]
- **Measured** [[[gap, [1], [[0, 0], [10, 0]]], [overlap, [1, 2], [[3, 0], [7, 0]]], [zero, [1], [[3, 4]]], [crossing, [1], [[5, 5]]]], [], 80]
- **Recovery** Replaced the rejected open extrusion profile with a valid rectangle.
- **Undo** Undid and redid the accepted change.
- **Reopen** Remeasured regenerated geometry or constraints after native reopen.

## N003 · Length, radius and diameter

Measure the Guide shaft face and a vertical plate edge in mm. [Test](../tests/accept_analysis/test_measures.py)

- **Expected** radius 5, diameter 10, depth 10
- **Measured** radius 5, diameter 10, depth 10
- **Recovery** Rejected a missing edge and selected a vertical edge.
- **Undo** Inspection left history and model unchanged.
- **Reopen** Reopened the native source and repeated the measurement.

## N004 · Minimum distance

Measure a 3, 4, 12 mm corner separation and both nearest points. [Test](../tests/accept_analysis/test_measures.py)

- **Expected** [13, [20, 40, 30], [23, 44, 42]]
- **Measured** [13, [20, 40, 30], [23, 44, 42]]
- **Recovery** Rejected a repeated selection and picked the other body.
- **Undo** Inspection left history and model unchanged.
- **Reopen** Reopened the native source and repeated the measurement.

## N005 · Area and volume

Check the 120 × 60 × 10 mm trimmed plate with two diameter 10 through-holes. [Test](../tests/accept_analysis/test_measures.py)

- **Expected** area mm2 18314.159, volume mm3 70429.204
- **Measured** area mm2 18314.159, volume mm3 70429.204
- **Recovery** Rejected a missing face and measured the complete plate.
- **Undo** Inspection left history and model unchanged.
- **Reopen** Reopened the native source and repeated the measurement.

## N006 · Mass and density

Double trial density from 2.5 to 5 g/cm³ for a 24 cm³ block. Measure grams. [Test](../tests/accept_analysis/test_measures.py)

- **Expected** [60, 120]
- **Measured** [60, 120]
- **Recovery** Rejected negative density and repeated with positive values.
- **Undo** Inspection left history and model unchanged.
- **Reopen** Reopened the native source and repeated the measurement.

## N007 · Center of gravity and inertia

Measure the centroid in mm and inertia rows in g·mm² of a 60 g rectangular block. [Test](../tests/accept_analysis/test_measures.py)

- **Expected** [[10, 20, 15], [12500, 0, 0], [0, 6500, 0], [0, 0, 10000]]
- **Measured** [[10, 20, 15], [12500, 0, 0], [0, 6500, 0], [0, 0, 10000]]
- **Recovery** Switched from an unsupported face to the solid.
- **Undo** Inspection left history and model unchanged.
- **Reopen** Reopened the native source and repeated the measurement.

## N009 · Examine geometry

Check invalid edges, open shells, free boundaries, opposed face ordering and repaired edges. [Test](../tests/accept_analysis/test_measures.py)

- **Expected** [1, 1, 4, 1, 0]
- **Measured** [1, 1, 4, 1, 0]
- **Recovery** Refused to store a line with an off-curve endpoint. Replaced it with a valid line.
- **Undo** Examination preserved model and undo depth.
- **Reopen** Reopened the shell, adjacent faces and corrected edge.
- **Scope** The deliberately invalid edge was examined in memory before native validation.

## N010 · Curve comb

Double the rise to obtain y = x²/2 on [−2,2]. Check endpoint and peak curvature and path count. [Test](../tests/accept_analysis/test_measures.py)

- **Expected** [0.089442719, 1, 10]
- **Measured** [0.089442719, 1, 10]
- **Recovery** Rejected one sample and restored nine.
- **Undo** Undid and redid the pole change. Inspection left history and model unchanged.
- **Reopen** Reopened the native source and repeated the measurement.
- **Scope** Nine samples include the symmetric vertex.

## N011 · Surface curvature

Classify the inner and outer cylinder faces and a bilinear saddle on a 4 × 4 grid. [Test](../tests/accept_analysis/test_measures.py)

- **Expected** [16, 16, 16]
- **Measured** [16, 16, 16]
- **Recovery** Corrected an excessive sample count to four per axis.
- **Undo** Inspection left history and model unchanged.
- **Reopen** Reopened the native source and repeated the measurement.

## N012 · Reflection lines

Check the reflection break across a single 40° crease and its rose highlight. [Test](../tests/accept_analysis/test_measures.py)

- **Expected** [1, 40, 1]
- **Measured** [1, 40, 1]
- **Recovery** Rejected one band and recomputed with six.
- **Undo** Inspection left history and model unchanged.
- **Reopen** Reopened the native source and repeated the measurement.
- **Scope** One planar patch pair.

## N013 · Deviation analysis

Check peak and mean distances from a circle to its parallel rational spline representation, 1.25 mm above. [Test](../tests/accept_analysis/test_measures.py)

- **Expected** [1.25, 1.25]
- **Measured** [1.25, 1.25]
- **Recovery** Selected the distinct spline after a repeated edge was refused.
- **Undo** Inspection left history and model unchanged.
- **Reopen** Reopened the native source and repeated the measurement.
- **Scope** Eleven samples each way.

## N014 · Face continuity

Measure the separated planar seam in mm, angle in degrees and principal curvature jump. [Test](../tests/accept_analysis/test_measures.py)

- **Expected** [0.25, 40, 0]
- **Measured** [0.25, 40, 0]
- **Recovery** Added the required second patch.
- **Undo** Inspection left history and model unchanged.
- **Reopen** Reopened the native source and repeated the measurement.
- **Scope** Nine corresponding boundary samples.

## N015 · Draft analysis

Check a plane tilted 30° from XY against both Z pull directions. [Test](../tests/accept_analysis/test_measures.py)

- **Expected** [60, -60]
- **Measured** [60, -60]
- **Recovery** Replaced a missing pull axis with absolute Z.
- **Undo** Inspection left history and model unchanged.
- **Reopen** Reopened the native source and repeated the measurement.

## N016 · Wall thickness

Locate a 1.2 mm shell wall below a 1.3 mm threshold. Verify the measured ray and warning marker. [Test](../tests/accept_analysis/test_measures.py)

- **Expected** [1.2, 1.2, True, True]
- **Measured** [1.2, 1.2, True, True]
- **Recovery** Replaced a zero threshold with 1.3 mm.
- **Undo** Inspection left history and model unchanged.
- **Reopen** Reopened the native source and repeated the measurement.
- **Scope** Sampled along inward normals.

## N008 · Assembly mass roll-up

Roll up two shared 1 cm³ blocks at 3 g/cm³, suppress one and restore it. [Test](../tests/accept_analysis/test_measures.py)

- **Expected** [6, 3, 6]
- **Measured** [6, 3, 6]
- **Recovery** Restored the suppressed occurrence and remeasured.
- **Undo** Undid and redid suppression.
- **Reopen** Both native configurations retained their mass in grams.

## N017 · Compare bodies

Reverse a stock-to-shell comparison to verify removed and added volumes in mm³ and both outlines. [Test](../tests/accept_analysis/test_measures.py)

- **Expected** [4070.528, 4070.528, True, True]
- **Measured** [4070.528, 4070.528, True, True]
- **Recovery** Replaced the duplicate selection with the shell.
- **Undo** Inspection left history and model unchanged.
- **Reopen** Reopened the native source and repeated the measurement.

## N018 · Section analysis

Slice the perforated Guide plate at Z = 5 mm and check area, perimeter and center. [Test](../tests/accept_analysis/test_measures.py)

- **Expected** [7042.9204, 422.83185, [0, 0, 5]]
- **Measured** [7042.9204, 422.83185, [2.5827204e-15, -6.0241236e-15, 5]]
- **Recovery** Moved a section that missed the plate back into its interior.
- **Undo** Inspection left history and model unchanged.
- **Reopen** Reopened the native source and repeated the measurement.

## V006 · Display styles

Render a block in wireframe, shaded and shaded with edges. Compare the three images and restore wireframe. [Test](../tests/accept_analysis/test_view.py)

- **Expected** [True, True, True, True]
- **Measured** [True, True, True, True]
- **Recovery** Switched back to the first style and recovered its image.
- **Undo** Display changes left state and undo depth unchanged.
- **Reopen** Temporary style switches do not create a saved view.

## V007 · Clipping section

Drag a section grip, enter a quarter inch, flip and remove the clip. Check offset in mm and uncut volume. [Test](../tests/accept_analysis/test_view.py)

- **Expected** [True, 6.35, True, True, 9600]
- **Measured** [True, 6.35, True, True, 9600]
- **Recovery** Corrected the rejected angle to a length and disabled clipping.
- **Undo** The clip did not change undo depth or model state.
- **Reopen** Reopened the unchanged solid. Clipping is transient.

## V008 · Named views

Recall perspective, focus, pan, scale and layer visibility from a named view. [Test](../tests/accept_analysis/test_view.py)

- **Expected** [True, [14, 8, 3], [13, -11], 5.5, [13]]
- **Measured** [True, [14, 8, 3], [13, -11], 5.5, [13]]
- **Recovery** Canceled the first recall and recovered the previous orthographic camera.
- **Undo** Undid and redid the named view save.
- **Reopen** Verified projection and hidden layers on native reopen.

## V009 · Layers and categories

Set work layer 13, add a fixture, group the layer, hide it, show it and recall the hidden state. [Test](../tests/accept_analysis/test_view.py)

- **Expected** [13, True, True, [13], True]
- **Measured** [13, True, True, [13], True]
- **Recovery** Corrected out-of-range layer 303 to 13.
- **Undo** Undid and redid the work-layer change.
- **Reopen** Verified the fixture layer and saved visibility after reopen.

## V010 · Color and transparency

Set a blue 25% transparent override on just one of two shared pins. Check RGB, both opacities and selection owner. [Test](../tests/accept_analysis/test_view.py)

- **Expected** [[0.2, 0.4, 0.8], 0.75, 1, True]
- **Measured** [[0.2, 0.40000001, 0.80000001], 0.75, 1, True]
- **Recovery** Corrected 110% transparency to 25%.
- **Undo** Undid and redid the override.
- **Reopen** Verified the selected occurrence opacity on native reopen.

## V011 · Perspective and parallel projection

Toggle projection about an off-center focus. Check target drift and restored off-plane point error in pixels. [Test](../tests/accept_analysis/test_view.py)

- **Expected** [0, True, 0, True]
- **Measured** [0, True, 0, True]
- **Recovery** An active solid edit refused perspective. Canceled the edit.
- **Undo** Projection and canceled edit did not change history.
- **Reopen** Projection switching alone is transient.

## V012 · Scene capture

Render annotated and plain PNG files and inspect dimensions and the caption background. [Test](../tests/accept_analysis/test_view.py)

- **Expected** [900, 600, #19374b, True, True, True]
- **Measured** [900, 600, #19374b, True, True, True]
- **Recovery** Refused a zero-width capture without replacing the first PNG.
- **Undo** Capture preserved state, camera and undo depth.
- **Reopen** Reloaded both PNG files and compared pixels.

## F005 · Native part and assembly

Reopen Guide natively, change HalfSpacing to 40 mm and measure both constrained pin origins after a second native save. [Test](../tests/accept_exchange/test_projects.py)

- **Expected** mates 4, plate features 7, floating groups 2, axis spacing [-40, 40]
- **Measured** mates 4, plate features 7, floating groups 2, axis spacing [-40, 40]
- **Recovery** An out-of-stock half spacing failed without moving the accepted pins.
- **Undo** Undo restored the loaded model and redo reinstated the edit.
- **Reopen** Two verified native copies retained the feature timeline, groups and solved placements.

## F009 · STEP import

Read one AP214 inch product with a solid and a separate open sheet. Add a Ø4 through hole to the imported stock. [Test](../tests/accept_exchange/test_transfer.py)

- **Expected** info [AP214, in, 1, 0, 1, 1], scale 25.4, sheet area 180, volume 5659.469
- **Measured** info [AP214, in, 1, 0, 1, 1], scale 25.4, sheet area 180, volume 5659.469
- **Recovery** A truncated STEP failed while the native rework remained open.
- **Undo** Undid and redid the new cut without losing either imported shape.
- **Reopen** The native copy regenerated the new hole on the imported body.
- **Scope** Exact base geometry and new edits. Source feature history is unavailable.

## F010 · STEP export

Write the AP214 Guide assembly. Reload the products and compare absolute origins and the rotated parent X axis. [Test](../tests/accept_exchange/test_transfer.py)

- **Expected** transfer [AP214, mm, 6, 6, 5, 0], volume 79677.097, placements plate [0, 0, 0], pins [[-35, 0, 10], [35, 0, 10]], parent [0, 12, 10], rotated x [0, 1, 0], hands [[-52, 12, 10], [52, 12, 10]], shared True
- **Measured** transfer [AP214, mm, 6, 6, 5, 0], volume 79677.097, placements plate [0, 0, 0], pins [[-35, 0, 10], [35, 0, 10]], parent [0, 12, 10], rotated x [2.220446e-16, 1, 0], hands [[-52, 12, 10], [52, 12, 10]], shared True
- **Recovery** An invalid selection left the existing STEP file byte-identical.
- **Undo** Export is read-only. Checked unchanged document state and undo depth.
- **Reopen** Reopened the STEP result and then a native copy containing its exact geometry.

## F006 · Package dependent parts

Move an exported folder to a new location, open its complete project and place the embedded assembly at (4, 6, 8). [Test](../tests/accept_exchange/test_projects.py)

- **Expected** issues 0, mates 1, die position [4, 6, 18]
- **Measured** issues 0, mates 1, die position [4, 6, 18]
- **Recovery** An interrupted package left no partial folder. The source remained unchanged.
- **Undo** Undo removed the placed assembly, then redo restored it.
- **Reopen** Reopened both the portable native project and the document containing the moved part.

## F007 · Resolve missing references

Relocate a missing definition outside the package. Confirm its exact identity and place the repaired assembly. [Test](../tests/accept_exchange/test_projects.py)

- **Expected** issues 0, identical True, position [50, 0, 0], source missing True
- **Measured** issues 0, identical True, position [50, 0, 0], source missing True
- **Recovery** Refused the wrong definition and the unconfirmed path. The original folder was left untouched.
- **Undo** The inserted repaired assembly was undone and redone.
- **Reopen** After saving, a reopened native document contained the repaired definition without referring to the moved file.
- **Scope** Definition files in a GPT_NX package. The separate assembly link manager handles associative updates.

## F011 · STEP assembly transfer

Verify shared pin identity, nested axes and the actual mirrored blind sockets. Each socket row holds center XYZ, radius and depth. [Test](../tests/accept_exchange/test_transfer.py)

- **Expected** shared uses 2, rotated x [0, 1, 0], sockets [[-47, 16, 18, 2, 3], [47, 16, 18, 2, 3]], difference 0
- **Measured** shared uses 2, rotated x [2.220446e-16, 1, 0], sockets [[-47, 16, 18, 2, 3], [47, 16, 18, 2, 3]], difference 0
- **Recovery** Moving the two bores by 5 mm triggered a geometry mismatch on the plate.
- **Undo** Reversed the reference shift. Also undid and redid an imported shared-body rename.
- **Reopen** The native re-save retained both sockets and the two pin occurrences.

## F008 · Recovery and migration

Interrupt replacement of a saved CSYS, recover a changed copy and migrate a version 1 datum fixture. [Test](../tests/accept_exchange/test_projects.py)

- **Expected** recovered [12, 5, 6], original [4, 5, 6], legacy intact True
- **Measured** recovered [12, 5, 6], original [4, 5, 6], legacy intact True
- **Recovery** A future schema was rejected and the prior file remained byte-identical after interruption.
- **Undo** Undo and redo of the changed offset ran before recovery.
- **Reopen** Recovered the unsaved movement from a native copy. The legacy source was preserved across Save As.

## F012 · Independent STEP validation

Recheck the archived NX 2406 measurements from six Guide returns and nine NX-authored imports. Compare a fresh Guide export using the same geometry criteria. [Test](../tests/accept_exchange/test_transfer.py)

- **Expected** returns 6, nx inputs 9, placed bodies 45, worst center mm 0, worst difference mm3 0, fresh solids 5
- **Measured** returns 6, nx inputs 9, placed bodies 45, worst center mm 1.3803404e-11, worst difference mm3 0, fresh solids 5
- **Recovery** The same validator rejected a mismatched protocol declaration.
- **Undo** Reading the reports and comparing the new export did not change the design or its undo history.
- **Reopen** Reopened the fresh AP214 and checked the archived return geometry against analytic volume.
- **Scope** The offline suite checks archived independent trials. Only the separate NX comparison runs invoke a different translator.

## F013 · Transfer and loss report

Export in inches. Check the saved JSON report against the reopened product and name the construction sheet omitted from Guide. [Test](../tests/accept_exchange/test_transfer.py)

- **Expected** transfer [AP214, in, 6, 6, 5, 0], repairs 0, failures 0, omissions Construction features 1, history notice True
- **Measured** transfer [AP214, in, 6, 6, 5, 0], repairs 0, failures 0, omissions Construction features 1, history notice True
- **Recovery** A simulated interruption during report replacement left the original JSON intact.
- **Undo** No project change or new undo entry was made.
- **Reopen** Read the report and the actual AP214 file independently after the write.

## F014 · AP203 and AP242 trials

Write and reopen AP203 and AP242 in millimetres and inches. Include the measured mixed-product returns for both protocols. [Test](../tests/accept_exchange/test_transfer.py)

- **Expected** guide solids [5, 5, 5, 5], returned [[9, 2], [9, 2]], nx input editions 3
- **Measured** guide solids [5, 5, 5, 5], returned [[9, 2], [9, 2]], nx input editions 3
- **Recovery** An unsupported protocol preserved the prior valid output.
- **Undo** Protocol comparisons and loss reports left both model and undo history unchanged.
- **Reopen** Each new file was read back, with a symmetric difference test on all five located solids.
- **Scope** Configuration-control AP203 omits colors. AP242 exchanges geometry and structure. Semantic PMI, parametric history, assembly constraints and label fidelity are excluded.

## F021 · Offline installation

Launch isolated Windows child processes with empty local settings and only runtime and system paths. Read the supplied STEP assembly and a new local project. [Test](../tests/accept_exchange/test_projects.py)

- **Expected** missing False, guide True, native True
- **Measured** missing False, guide True, native True
- **Recovery** Opening a nonexistent project did not produce a ready signal. A subsequent valid launch succeeded.
- **Undo** A local CSYS creation was undone and redone before saving.
- **Reopen** A fresh process opened the newly saved native copy.
- **Scope** Partial. Offscreen processes use the existing private runtime. Separate ZIP verification extracts it and uses the Windows platform plugin. A clean offline machine without preinstalled CAD remains untested.

## T002 · Attribute editor

Search a text attribute on the part and an integer quantity on its occurrence. [Test](../tests/accept_analysis/test_reuse.py)

- **Expected** [True, Housing, True, 4]
- **Measured** [True, Housing, True, 4]
- **Recovery** Refused a fractional quantity and entered four.
- **Undo** Undid and redid the last accepted edit.
- **Reopen** Reopened the native project and repeated the check.

## T003 · Material library

Assign 3250 kg/m³ to a 4 cm³ block. Check density in g/cm³ and mass in grams. [Test](../tests/accept_analysis/test_reuse.py)

- **Expected** [Test batch, 3.25, 13]
- **Measured** [Test batch, 3.25, 13]
- **Recovery** Corrected a rejected negative density.
- **Undo** Undid and redid the last accepted edit.
- **Reopen** Reopened the native project and repeated the check.

## T004 · Dependency browser

Change the bore to 6 mm, trace its stock and expression, then check both downstream depths and doubled-body volume. [Test](../tests/accept_analysis/test_reuse.py)

- **Expected** [True, True, 1, 2, 22869.027]
- **Measured** [True, True, 1, 2, 22869.027]
- **Recovery** Rejected an unknown node and traced the actual hole.
- **Undo** Undid and redid the last accepted edit.
- **Reopen** Reopened the native project and repeated the check.

## T005 · Selection sets

Delete one of two members, create a same-named replacement and verify explicit repair. [Test](../tests/accept_analysis/test_reuse.py)

- **Expected** [1, 1, True, 0, 0]
- **Measured** [1, 1, True, 0, 0]
- **Recovery** A missing ID remained stale until the replacement was selected.
- **Undo** Undid and redid the repaired selection set.
- **Reopen** Recalled the repaired two-member set after reopening.

## T006 · Model validation

Run geometry, duplicate-name and missing-reference checks on selected features. [Test](../tests/accept_analysis/test_reuse.py)

- **Expected** [Name, Reference, 0]
- **Measured** [Name, Reference, 0]
- **Recovery** Renamed the duplicate and restored the suppressed boss support.
- **Undo** Undid and redid the repair.
- **Reopen** No findings on the reopened model.
- **Scope** The selected solid was valid. Invalid-edge inspection is covered separately in N009.

## T007 · Parts library

Place the library hex bolt twice, 40 mm apart. Verify shared identity, use count and head plus shaft volume. [Test](../tests/accept_analysis/test_reuse.py)

- **Expected** [True, 2, 40, 1097.7403]
- **Measured** [True, 2, 40, 1097.7403]
- **Recovery** Rejected a zero diameter and inserted the valid preset.
- **Undo** Undid and redid the last accepted edit.
- **Reopen** Reopened the native project and repeated the check.

