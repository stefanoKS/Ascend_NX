# Face patterns and feature renewal

[Back to Modeling](INTEGRATED.md) · [Pattern examples](../../tests/patterns/test_axial.py) · [Renewal checks](../../tests/patterns/test_renew.py)

## Repeat a local detail

Select the inside wall of a through hole. **Modeling → Pattern Face** and **Direct Edit → Pattern Face** open the same task. Both work on supported analytic details of solid bodies, including imported geometry. The pattern repeats the selected detail and retains its carrier. The available choices depend on the support and on whether the library can reconstruct the local material change. A copy that misses the carrier, collides with another detail or has an ambiguous face fails the preview.

**Pattern Face (Classic)** provides a compact input form. Use **Rectangular** for columns and optional rows, **Circular** for angular pitch around a selected axis or **Mirror** for a selected plane. The seed counts as the first station. Select a station number to suppress or restore that copy, or select **Restore omitted stations**. A mirror has one reflected copy. The original remains in the solid. Reopening a compact feature keeps the compact controls until the feature is renewed.

In the current pattern editor, choose **Axial** to repeat stations in rings. The count applies to each ring. **Fill** divides one turn, **Span** includes the last position and **Pitch** uses the entered increment. **Axial pitch** advances along the axis. **Stagger** rotates alternate rings by half the angular pitch. **Symmetric rows** needs an odd ring count and alternates above and below the first ring. The **Cone half-angle** changes radius by the axial displacement multiplied by the tangent of the entered angle. An off-axis reference is required for a changing radius. The operation rejects a ring that reaches the axis, a zero axial pitch with several rings or an angle at or outside ±90°. The maximum is 1,000 stations. Other limits depend on the copied detail.

For an example, make a block 4 × 2 × 2 mm starting at (8, −1, −1) mm. Start **Pattern Body**, select absolute Z and set **Axial**, **Fill**, count 4 and two rings. Enter `Gap = 0.5 in` and `Conicity = 5 deg` beside the model. The second ring is 12.7 mm above the first. Suppressing station 6 leaves seven solids. Restore the station or undo.

## Renew supported native features

1. Select a feature and choose **Modeling → Renew Feature** or the feature's context menu. Sort eligible items by history, feature type or name. The dialog lists which inputs will change.
2. Review the regenerated output. Compact native sketches, extrusions, revolutions, constant blends, symmetric chamfers and older face repeat records have migration rules. A classic pattern becomes editable in the current pattern dialog.
3. Optionally enable **Make renewed feature current**. The full model must regenerate successfully before later features are temporarily suppressed. Choose **Roll Forward** to return to the complete history with the prior suppression states.
4. **Apply** renews the selected record and advances to another eligible feature. **OK** accepts and closes. Cancel affects changes since the last Apply. Undo reverses one accepted renewal.

Renewal compares active feature IDs, occurrence paths, poses, result validity, counts, bounding boxes, lengths, areas and volumes. Both boundaries are checked at vertices and five samples per nondegenerate edge, including a point-to-boundary distance test for changed parameterization. A shifted hole with the same volume and outside dimensions fails. Sampling alone cannot certify shape identity. Existing frames, formulas and IDs are preserved by the supported transformations. Current records and suppressed features are omitted from the list. STEP contains no native feature history to renew. This command does not migrate NX part files.

## References

The installed NX 2406 public NX Open metadata distinguishes PatternFaceBuilder and PatternFaceFeatureBuilder. The menu definitions expose two routes to the current command and an older command. GeometricUtilities.RenewFeatureBuilder exposes a feature list and a switch to make a renewed feature current. This application has its own native records. The [Siemens pattern overview](https://blogs.sw.siemens.com/designcenter/nx-9-preview-pattern-enhancements/) and [axial pattern update](https://blogs.sw.siemens.com/designcenter/whats-new-in-nx-core-design/) informed the layout choices. [This operator walkthrough](https://plmtechtalk.com/2021/09/27/how-to-renew-nx-sketches-using-renew-feature-in-your-latest-nx-update/) illustrates the feature selection and renewal workflow.

## Related work

For a detail that needs rotation or reflection in the same part, compare [feature and body mirrors](PART-MIRROR.md). Repeating whole instances in a parent assembly uses [Pattern Component](COMPONENT-ARRAYS.md).

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
