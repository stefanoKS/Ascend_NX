# Point Set

A Point Set is one feature with individually addressable points. Select a curve, edge or face and use **Curve → Point Set**. Selecting a face starts a grid. For several paths use **More curves**. You can keep the same assembly, work part and view while creating holes from the result.

## A row of holes with a named pitch

1. Make a block measuring 100 × 40 × 10 mm at the origin. Create a line from (10, 20, 10) to (90, 20, 10) mm on the top face.
2. Select the line and choose **Point Set → Incremental length**. Enter `Pitch = 15 mm` in **Step**. Leave **Include remaining endpoint** off. The preview should contain six positions along 80 mm, with 5 mm left over.
3. Accept. Choose **Hole**, select the block and use the point set as the source of positions. Enter a diameter of 7 mm and verify the cutting side. The holes share the same feature.
4. Edit Pitch from Expressions or press F2 while editing the linked step. Check that the point count and the hole pattern regenerate. Undo restores the previous value and the original holes.

![Six positions at a named pitch on a plate](../evidence/point-positions.png)

## Distribution choices

| Method | What controls the positions |
| --- | --- |
| Equal arc length | Count and start and end percentages along the measured path. A closed full loop uses the seam once. |
| Equal parameters | Normalized parameter spacing within the constituent edges. Physical spacing may vary on a spline. |
| Geometric spacing | Successive gaps grow or shrink by a positive ratio. A ratio of one gives uniform gaps. |
| Incremental length | Step in length units. Optionally include a final point if the remaining distance is shorter than the step. |
| Chord tolerance | A maximum deviation from straight chords. Circular paths use the sagitta. Spline segments subdivide using the trimmed control hull. |
| Percentages | List the stations as percentages of path length. |
| Given lengths | List distances along the path, in part units or with explicit length units. |
| Projection points | Supply point references or XYZ rows and find nearest locations on the curve. |
| Spline defining points | Recover the input positions of a supported native spline. |
| Spline knots | Place points at distinct spline knot parameters. |
| Spline poles | Use the control polygon. Poles can lie off the curve. |
| Face grid | Enter U and V counts and percentage ranges, or set diagonal corners with point references. |
| Face U, V percentages | List parameter pairs. Trimmed regions outside the face can be omitted. |
| Surface poles | Extract control points from supported spline surfaces. |
| Intersections | Select two objects with isolated crossings. |
| Plane crossings | Intersect a curve with a reference plane. |

Use **Reverse path** to measure from the other end where available. Coincident points are consolidated. Crossings refer to the selected geometry within its limits. Overlapping intervals cannot define isolated intersections. The maximum is 10,000 points. Turning off **Associative points** saves fixed locations in the part. Keep a native project to retain the construction history.

The installed NX 2406 PointSetBuilder and the [public builder reference](https://docs.tech-plm.ru/documentation/external/PL20230425447184281/en-US/custom_api/nx_open_c_plus_plus_ref/a57577.html) informed this feature. Run `.\run.cmd test tests.accept_modeling.test_point_sets` for the [point set cases](../../tests/accept_modeling/test_point_sets.py).

## Related work

Use a [model curve](CURVE-INPUTS.md) to control spacing or drive multiple [hole positions](HOLE-OPTIONS.md). After changing the pitch, recheck point membership and downstream hole placement before accepting.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
