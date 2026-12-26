# Direct edits on native and STEP solids

The current work part may contain a native solid or an imported boundary representation. A direct edit creates a feature on that solid. Edit the feature later to change its dimensions or selection. **Keep input body** leaves an additional visible original. Native save retains the editable feature. STEP carries the resulting geometry.

[Drive a distance, diameter or angle](DRIVING.md) by picking a face or rim and typing on the model. [Follow the edits with pinned components](SEAT-COMPONENTS.md) after a STEP import.

## Try a mirrored hole move

1. Use a 100 × 60 × 10 mm plate centered on the YZ plane with two through holes of diameter 10 mm at X = ±25 mm, Y = 0.
2. Start **Move Face**. Pick the left cylindrical bore wall. Select **Mirror** under **Find faces** and choose the absolute YZ plane.
3. Press and hold the selection review button. Orange marks the picked wall and teal marks its partner. Release to see the result.
4. Choose **XYZ** in the absolute frame. Set X to 5 mm and Y and Z to zero. The two axes now lie at X = ±20 mm. Press OK.
5. Use **Resize Hole** on one moved wall. Choose **Clones** and set the diameter to 12 mm. Both walls change. The volume is (6000 − 72π) × 10 mm³.

For supported distances and angles, drag the viewport arrow or dial, or activate the dimension to enter a value or named expression. Cancel discards the preview. Undo reverses a committed feature in one step.

## Drag or type XYZ

Choose **XYZ** in **Move Face** or **Copy Face**. The three arrows use the axes of **XYZ in**. Drag the center in the view plane, or enable **Snap to points** and drag the center onto a visible datum point. Ctrl temporarily bypasses snapping. Click an arrow to select its length field. Enter `Travel = 5 mm` on X in the mirrored-hole example. The preview shows both bores moving inward. A later drag preserves an existing formula reference. Edit its expression to change all uses.

If a move misses the stock, the arrows return to the input location so you can drag again. The operation remains uncommitted until it produces a valid preview. Clear **Drag XYZ in view** to hide the controls.

![In-view displacement of two mirrored bores](../evidence/face-xyz.png)

## Scope of each command

| Command | Selection and controls |
| --- | --- |
| Move Face | Use Normal for plane or cylindrical support offsets. Along axis and XYZ project displacements onto planar normals or move complete local details. Rotate tilts one planar wall or rotates a group of details around a datum axis. Optionally pass the axis through the first selected face's center of area. |
| Offset Region | Offset planes and full cylindrical walls together. Positive distance adds material, so an internal bore gets smaller. The operation checks surviving supports and openings. |
| Pull Face | Specify travel along an axis. Until Selected uses one planar wall and a parallel stop plane. Distance adds a signed allowance along the travel axis. Reverse changes the allowance sign. |
| Replace Face | Use the untrimmed support of a datum plane or picked face. Apply a signed offset. Supported combinations include plane to plane, coaxial cylinders and a plane to an exterior cylindrical crown with its axis parallel to the original plane. |
| Resize Hole | Choose one or several complete cylindrical bore walls. Provide a common diameter. |
| Delete Face | Heal recognized circular holes, straight slots and bosses. Remove recognized isolated straight chamfers or supported rounds in a separate operation. |
| Copy Face | Duplicate recognized local details by axis travel, XYZ in a selected frame or rotation. |
| Paste Face | Pick a receiving plane and a donor detail. Optionally project a datum point to the plane. Local X and Y move the insertion point and an angle rotates the detail in that plane. |

## Selection and limits

- **Selected** uses explicit picks. **Mirror** needs one seed per pair and a unique partner that matches reflected center, area, wire count and support direction or radius. Reflected partners move in the reflected direction. **Clones** matches complete parallel cylindrical holes or bosses with common type, radius, height and opening count. **Parallel** includes both normal directions for plane moves, pulls and offsets.
- Picks resolve by named support or geometric description. The feature stores companion identities in `linked_faces` for inferred groups. Regeneration checks group membership and support resolution. Ambiguous supports, a missing partner or an unexpected new clone can block an upstream revision. Revisit the selection or use explicit picks before changing that geometry.
- The target must yield a single valid solid. A tilted planar wall requires compatible straight boundaries and can contain normal through bores. A crown must span the wall without losing adjacent supports. Arbitrary freeform patches, partial cylindrical offsets, intersecting details and general blend-network healing are outside this scope. A failed operation leaves the committed state unchanged.
- The earlier single-seed form remains accepted. Group commands also accept a list in `face`. The additional controls are optional. A legacy copy defaults to XYZ and a legacy paste uses zero rotation.

## Verification

Run `.\run.cmd test tests.face_options.test_faces tests.face_options.test_face_ui tests.face_options.test_translation`. Four additional handle tests cover local-axis copies, snapped centers, mirrored expressions and recovery after an invalid move. Seven geometry tests exercise analytic volumes, intersections, moved axes, invalid changes, native save and reopen, STEP import and re-export. Four offscreen Qt tests exercise picking, review, live dimensions, preview, cancellation, edit and undo. The STEP readback here uses the application adapter. These examples have no separate NX return. Later [on-model dimension](DRIVING.md) and [pin seating](SEAT-COMPONENTS.md) trials tested a different imported assembly. See the [measured scope](../VALIDATION.md#independent-step-checks) before applying those results to another edit.

## Workflow references

[Siemens on synchronous modeling](https://blogs.sw.siemens.com/designcenter/designcenternx-synchronous-modeling/) illustrates distance and angle manipulation and discovering matching holes. Public NX Open 2306 API mirrors describe [Move Face](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Features.MoveFaceBuilder.html), [Delete Face](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Features.DeleteFaceBuilder.html) and [Replace Face](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Features.ReplaceFaceBuilder.html). The tested subset above uses the local OCCT kernel and runs offline.
