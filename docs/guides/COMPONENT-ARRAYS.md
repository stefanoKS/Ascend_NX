# Component arrays

Use **Assembly → Pattern Component** to repeat a component in the current Work Part. Use **Edit Pattern** on one of its members to change the array. These commands cover A030, A036 and A037 in the [feature register](../FEATURES.md), including the quantities and placement checks in [T10](../ACCEPTANCE.md).

## Place bolts on a patterned plate

1. In the plate, make a clearance hole and pattern that hole. A single Hole feature with several positions also works.
2. Return to the assembly Work Part. Insert one bolt. Select it as the seed in **Pattern Component**.
3. Choose **Reference · hole axes**. Pick the patterned feature on the plate or select its occurrence and feature in **Reference**. A nested part is eligible. The seed itself must be an immediate component of the Work Part.
4. Choose the seat in **Seed station**. Coordinates beside each axis are in its part frame, in millimetres. **Seat seed on reference axis** aligns the bolt's chosen frame with that station. For a library hex bolt, use ABS.Z. Add a seat offset along the hole axis, an angle, or reverse the seating axis as needed. The bolt head sits at its local origin.
5. For a bolt already located by mates, clear **Seat seed on reference axis**. The solver retains those mates and applies the bolt's solved offset and rotation at every other axis. The existing mates determine whether the original bolt follows the plate.
6. Use the instance number and **Exclude** or **Restore** to choose active positions. Select **Adjust** for a local X, Y, Z and angle correction. The row `4, 0, 0, 2 mm, 30 deg` raises instance four by 2 mm and turns it 30 degrees about its station Z axis. **Reset** clears that correction.
7. Check the active quantity and visible placements before **OK**. In the plate, change thickness, spacing, orientation or the number of patterned holes. The bolt row updates at regeneration. A change that would remove a constrained bolt identifies the affected relation and stops before commit.

The reference workflow follows the placement use case discussed in the [Siemens NX community thread on patterned holes and bolt orientation](https://community.sw.siemens.com/s/question/0D54O00007lYh5cSAC/component-positioning-using-a-nonplanar-pattern). Here the source must publish named axes. This keeps placement independent of face enumeration.

## Other layouts

| Layout | Controls and behavior |
| --- | --- |
| Linear / grid | Select pitch or total span. Add a row count and independent row axis. Symmetric rows and columns need odd counts. Alternate rows can shift by half a pitch. |
| Circular | Choose a pitch angle, sweep angle or full-circle fill. Follow rotates each member with the array. Fixed preserves seed orientation. |
| Along Curve | Select one connected curve in the Work Part. Instances follow distances measured along it from the first station. Place the seed where the first station should be. Follow needs a planar guide and its normal. Fixed supports spatial guides. |
| Polygon, Spiral, Helix | Choose a rotation axis. Set instances per side, radial growth per turn or rise per turn. Polygon and spiral need an off-axis seed. |
| Mirror · reuse | Reflect the seed placement across a plane while sharing its definition. For an opposite-hand solid use **Mirror Component**. |

On manual layouts, adjustment translations use Work Part coordinates. The rotation is about the layout direction through the copy. Dimensions accept project expressions. The panel uses project length units and degrees unless the input specifies units.

## Identity, failure recovery and limits

- Instance 1 is always the seed. Members share its definition and can serve as references for other components. Constrain the seed or move the plate that drives it. Direct moves of driven members must agree with their solved placements.
- The current station order is separate from occurrence identity. A pattern axis retains its name across skipped cells. A grid retains row and column keys across count changes. Directly entered hole centers use their order in the Hole feature. Reordering such entries changes which locations the names describe.
- Excluded members retain their stored occurrence, visibility and adjustments. Restoring a station recovers its original ID. If an edit would remove a mate target or another pattern's source, resolve that dependency first. Group a reference array together with the component containing its source. A curve-driven array stays in the Work Part that owns the guide.
- Each layout supports 2 to 1000 current stations and up to 4095 stored non-seed station identities. Keep at least one active copy. The reference feature must still contain the seed axis. A missing axis, a conflicting placement rule or a circular dependency blocks the change. No nearest-face substitution is attempted.
- Existing linear and circular records remain readable. Advanced records add a layout, typed options, persistent station slots, current order, keyed exclusions and adjustments to the native pattern. Restore the prior native file or undo the edit to return to a previously saved layout. STEP exchanges the solved exact product structure. Keep the native project to edit the pattern and its references.

## Reproduction

The [pinned runtime](../../runtime/README.md) uses FreeCAD 26.3.0 build 20261203, Python 3.13.18, OCCT 8.0.2 and PySide6 6.11.3. Each launcher command uses an isolated test profile.

```powershell
.\run.cmd test tests.component_arrays.test_reference tests.component_arrays.test_layouts tests.component_arrays.test_panel tests.configuration.test_configuration tests.loops.test_loops tests.loops.test_example tests.integration.test_guide
.\run.cmd test tests.patterns.test_patterns tests.patterns.test_pattern_ui tests.packaging.test_insert tests.packaging.test_package tests.motion.test_motion tests.motion.test_motion_ui tests.deformable.test_deform tests.test_assembly_ui
```

Both runs passed, with 44 and 43 tests respectively. The first includes 15 array checks. The synthetic plate starts at 8 mm thick with four 7 mm bores on 16 mm pitch. The fourth bolt moves from (48, 0, 8) to (63, 0, 12) mm after a thickness and pitch change. After reopening, 19 mm pitch and one exclusion yield a plate and three shared bolt occurrences at X = 0, 19 and 57 mm. STEP reimport checks all three placements and one shared bolt definition. Other checks cover cancellation, Apply, undo, repeat insertion, independent parameters, installed dimensions and nested rotated parents. Live NX and an independent external STEP reader were **not run** for this packet.

## Related work

Check whether the seed is a component occurrence or a local hole. The former belongs to an assembly array. A repeated detail on one solid uses [Pattern Face](RENEW.md). For handed components see [Mirror Component](MIRROR-OPTIONS.md).

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
