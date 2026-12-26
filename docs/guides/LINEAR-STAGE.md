# Drive a linear stage

[Open the native example](../../examples/Open%20Linear%20Stage.cmd) or choose **File → Linear Stage**. The same example starts with `.\run.cmd --stage`. Keep the assembly as the Work Part.

![Seven-component linear stage with the Screw Coupler open](../evidence/stage-coupling.png)

## Move the saddle

1. Find **Expressions** with **Ctrl+K**. Select **Turns** and enter `-3.5`. The handwheel rotates and the turquoise saddle moves to −21 mm along the assembly X axis. The hole in the wheel shows its angular position.
2. Accept the change. Press **Ctrl+Z**. The starting pose is 4.25 turns or 1530° and 25.5 mm of travel. The angle keeps its complete revolutions.
3. Try `10`. The resulting travel of 60 mm would exceed the upper limit of 58 mm. Correct the input or cancel to keep the previous pose.
4. Edit **RailDia** to `13 mm`. Both rails change together. The support and saddle holes follow. Save to FCStd, reopen and try another turn count.

The example has seven occurrences and six definitions including the assembly. The two fixed supports share a definition, as do the two rails. A separate drive carries the spindle and wheel. The bed, supports and saddle illustrate machined features.

## Play Motion

Use **Assembly → Motion → Play Motion** or find **animate joint** with **Ctrl+K**. [Watch a 12-second recording](../evidence/play-stage.mp4). The recording shows 288 calculated steps at a fixed video rate. Live speed depends on the model and computer.

![The saddle and its traced path at step 50](../evidence/play-stage.png)

1. Select the saddle or **Saddle travel** and open Play Motion. **Drive** follows the screw coupler to the Handwheel and then to **Turns**. For a direct numeric driver, select the joint itself. You can also vary a named constant such as the arm length in the four-bar example.
2. Use 4.25 and −4.25 for the limits and 68 intervals. Under **Trace point**, select **Saddle**. Use local XYZ `0, 0, 19` for a point on top. Play to step 50. The display reads −2 turns, −720°, −12 mm and Work XYZ `-12, 0, 53` mm. Only consecutive solved samples are joined.
3. **Once** stops at the end. **Loop** restarts and **Retrace** returns along the path. Set the delay between steps, drag the slider or use the four step buttons. The joint values are calculated from the assembly at each position.
4. With start 0, end 10 and 10 intervals, the travel limit interrupts step 10. **Last valid step** returns to 9 turns or 54 mm after playing through the range. A direct jump returns to whichever step was valid immediately before the jump.
5. **Stop at a sampled overlap** compares solids at each displayed position. Touching is allowed. Short collisions between positions can be missed. This mode is slower.
6. **Close** discards the preview. **Keep value** commits one change. When the handwheel's formula is driving it, varying **Turns** preserves that formula. Varying the calculated angle itself is preview-only. A free hinge or slide uses **Add driver** to create one explicit motion input. **Undo** restores the earlier constraint and pose.

Trace positions are in the displayed Work Part coordinates. Enter point offsets in the selected component's own axes. Exploded views affect displayed positions. Collision checks always use the solved positions. The calculation has no time-dependent forces.

Siemens illustrates the [slider and revolute joint workflow](https://blogs.sw.siemens.com/designcenter/getting-started-with-nx-animation-designer/). The local NX 2406 reference also lists `Motion.AnimationControl` for steps, modes and delay and `Motion.PlayMode` for play once, loop and retrace. Here the active assembly stays in Modeling.

## Edit the mechanism

**Drive center** locates the motion axis 34 mm above the bed origin. In the Part Navigator select **Handwheel** and open **Joint Driver**. Its hinge rotates about the X axis of that datum. The input is `Turns * 360 deg`.

Select **Saddle travel** and open **Assembly → Motion → Screw Coupler**, or search for **lead screw**. The follower is a Slide relation on the saddle and the driver is the Handwheel hinge. Each revolution advances the saddle by pitch times the number of starts.

- **Pitch** uses the expression `Pitch`, initially 6 mm. Try `Fine = 2 mm` with two starts to get 17 mm at 4.25 turns. Cancel to discard the new name and trial.
- **Starting value** offsets the slide. **Reverse travel** changes its travel direction. The lower and upper limits are optional distances.
- **Displacement table** takes increasing angle and travel pairs. Enter one pair per row. Travel varies linearly between rows. Angles outside the table stop the preview.
- **Remove existing drive** releases the selected relation from its driver. The underlying Slide constraint remains.

For example, 450° gives 6 mm with the table below when the starting value is zero.

```text
0 deg, 0 mm
360 deg, 5 mm
720 deg, 9 mm
```

Use **OK** to commit the preview. Undo restores the previous motion definition. The native mate records the optional `motion.kind` value `Screw`, its source hinge, pitch and starts or a table, sense, starting value and limits. Older projects without this option keep their original joint behavior.

## Exchange the solved position

[Open the STEP example](../../examples/LinearStage.step) to inspect the geometry. The wheel, rails and saddle keep their poses. Motion, expression links, symbolic threads and editable machining steps stay in the native model. [NX 2406 measurements](../evidence/nx2406-stage.json) compare eight positioned solids, seven placements, six definitions and the two reused pairs across AP242 in inches, AP214 in mm and AP203 in mm. Names may change on return.

The motion is kinematic. Material stiffness, thread friction, backlash, driving force, torque and contact dynamics are outside this example. The sample clearance checks evaluate discrete poses. The display thread on the lead screw is symbolic.

## Reference and repeatable checks

The installed NX 2406 managed API lists axis, origin and ratio inputs on `Mechatronics.ScrewJointBuilder`. [NX Open JointDefine](https://www.ugapi.com/doc/nxopen/a04326.html) describes screw-joint methods. Ascend NX uses an existing hinge and slide with a lead or a displacement table.

```powershell
.\run.cmd test tests.motion.test_articulation tests.motion.test_screw tests.motion.test_motion tests.motion.test_motion_ui tests.loops.test_example tests.integration.test_ribbon
.\run.cmd test tests.accept_exchange.test_machine
```

The motion checks include unwrapped angles, dependent couplers, invalid limits, direct formula entry, cancellation, undo, contact samples, save and reopen. The second command compares the shipped STEP to a newly built native assembly and checks the [recorded independent returns](../EXCHANGE.md#machined-assemblies). It does not launch NX.

## Related work

At 4.25 turns and 6 mm per turn, the expected travel is 25.5 mm. Compare that solved position with the [three external returns](../EXCHANGE.md#machined-assemblies). Use FCStd to resume driving the coupler after reopening.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
