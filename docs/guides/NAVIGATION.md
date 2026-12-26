# Mouse controls and radial tools

Open the [Guide assembly](../../examples/Open%20Guide.cmd) and point inside the graphics area. All of these actions keep the current part and assembly in the same window. The shortcuts follow the examples in Siemens' [mouse and radial toolbar guide](https://blogs.sw.siemens.com/designcenter/nx-timesaving-clicks-and-tricks-two/) and [Orient View guide](https://blogs.sw.siemens.com/designcenter/nx-timesaving-clicks-tricks-part-3/). They are Ascend NX defaults. The setup does not read or change any NX preferences.

## Navigate and confirm

| Action | Default effect |
| --- | --- |
| Middle drag | Orbit about the selected datum or view center. |
| Hold middle still over a face, then drag | After 350 ms a target appears at the visible surface. Orbit about that point until release. The target uses the displayed triangles and never creates a modeling reference. |
| Shift + middle drag | Pan. Dimension labels stay attached. |
| Ctrl + middle drag | Zoom about the starting pointer position. |
| Wheel | Zoom toward or away from the pointer, 16% per notch. |
| F or Ctrl+F in the view | Fit. Double-clicking empty space also fits when no editor is open. |
| Ctrl + right click | Access Fit, Orient View, Previous View, standard orientations, display controls and selection filters even when a body fills the view. |
| F8 | Face a selected plane, coordinate frame, sketch or flat body face. A rotated component uses the displayed placement. Clear selection to snap to the closest principal view and quarter turn. |
| Shift+F8 | Orient to the current or selected sketch. |
| Ctrl+F8 | Return to the trimetric view. |
| Middle click | Press the active command's OK button. A drag or a held pivot never accepts the command. |
| Ctrl + middle click | Apply once when the command offers Apply. The command stays open. |
| Enter or Escape | Confirm or cancel. When typing in a dimension callout these keys act on that field first. |

Search **Previous View** to switch between the current and last saved navigation position in the same work part. The eight standard choices include Top, Bottom, Front, Back, Left, Right, Isometric and Trimetric. A curved face has no single plane. Use a datum instead.

## Choose a command around the pointer

Hold **Ctrl + Shift**, press a mouse button, drag toward a command and release. Alternatively click the chord and release at the center. Use a second click, Tab and Enter, or the arrow keys and Enter. Escape closes the ring and keeps an open editor.

![The assembly controls with Move Component highlighted](../evidence/wheel-Assembly.png)

| Ctrl + Shift with | Default commands |
| --- | --- |
| Left | Sketch, Extrude, Hole, Edge Blend, Edit Dimensions, Revolve, Datum Plane and Datum CSYS |
| Middle | Add, Constrain, Move, Mirror, Pattern, Replace, Make Work Part and Work Parent |
| Right | Fit, standard orientations, Orient and Display |
| Left during Sketch | Line, rectangle, circle, arc, rapid dimension, slot, polyline and spline |

**Customize it.** Open **Mouse and Radial Tools** from View, Tools, the Ctrl + right click menu or Command Finder. In **Navigation**, set each middle-click action to OK, Apply or No action. Change rotation behavior, delay, speed, zoom direction and the wheel step. In **Radial tools**, choose a bank and a direction, search for a command and double-click it. **Use favorites** copies eligible pinned commands in order. **Restore Defaults** stages the original configuration. OK saves the choices to the private Ascend NX profile and Cancel discards them.

![The modeling controls](../evidence/wheel-Modeling.png)

These settings are independent of the part file and the host CAD application. Some actions, including file transfer and deletion, remain in the normal menus. The current command must accept an operation before its shortcut can take effect. See the [Qt interaction tests](../../tests/integration/test_navigation.py). Reproduce with `.\run.cmd test tests.integration.test_navigation tests.integration.test_ribbon tests.test_workspace tests.test_dynamic_csys tests.integration.test_favorites`.

## Related work

Use the [Guide walkthrough](../WORKFLOWS.md) to practice picking inside the displayed assembly. For the difference between dragging a handle and typing a precise offset, try the [automatic CSYS controls](DATUM-SETTINGS.md#automatic-placement).

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
