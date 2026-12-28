# Ribbon guide for one Ascend NX session

**28 December 2026 · U21 handover.** [Modeling workflow](WORKFLOWS.md) · [U5 navigation review](usability/U5.html) · [U21 review](usability/U21.html) · [Command review](usability/U21-COMMANDS.html)

[History and Show Sketch](usability/U9.html) · [Input browser](usability/SELECTION-REVIEW.html) · [Per-tool selection](usability/U10.html) · [Method icons](usability/U11.html) · [NX comparison plan](usability/PARITY-PLAN.md)

Open the command and activate a yellow input. From the ellipsis, choose the supported type and rule. The graphics-area strip follows the current input. Selecting a new row changes the target of the next pick. Cancel a partially selected chain before committing a different result. **Ctrl+click** on the history bar or Time Stamp jumps to a position. Ctrl-click names for multiple selection. The sketch Show cell and the consuming feature’s **Show Sketch** command restore the outline over the result.

## Current controls

Start from the default English layout below. **Home**, **Modeling**, **Curve**, **Surface** and **Assembly** organize commands in one window. Browsing tabs keeps the displayed assembly, Work Part, selections, camera, active dialog, preview and undo history. **Sketch** appears in context. At smaller widths open a group arrow or **More** for hidden rows.

For the [current modeling example](usability/U21-WALK.html), start on **Home**. **Datum Plane** opens on Inferred. **Sketch** asks for its support and closes placement on OK. In **Curve → Studio Spline**, the yellow Specify Points row and **Snap Point** strip control the next input. **Home → Extrude** uses a separate curve rule and body type. Look under **Offset** for **Reverse offset direction**.
- **Find or restore a command.** Press **Ctrl+Space** or **Ctrl+K**. Right-click a ribbon command to add it to Favorites under the star. Use **Ctrl+F1** to collapse or restore the ribbon. Use **Ctrl+F3** to recover the active command window.
- **Customize the layout.** Open **Ribbon Options** at the lower right of the ribbon. Choose a group to toggle individual commands or show or hide the group. Use **Show Tabs**, **Roles → New User Role…**, **Customize Favorites…** or **Minimize Ribbon**. To undo a layout change, reset the named tab or use **Reset Current Role**. These controls leave the model history intact.
- **Switch language or theme.** Use the upper-right buttons labeled with the next choice, such as **日本語** and **Dark**. The same buttons switch back to **English** and **Light**.
- **Choose what to pick.** Set object filter, scope and priority on the selection bar. In the active command use the selection row's three-dot button for its available rules. For example, **Region Boundary Curves** with **Add or Remove Region** toggles bounded cells. Review the highlights before accepting. [Current selection choices](usability/SELECTION-OPTIONS.md) · [Earlier U2 examples](usability/U2.html)
- **Adjust a command.** The floating title bar has **Dialog Options**, **Reset command**, collapse and docking controls where supported. Use **F1** for command help. A field awaiting a guide and a field awaiting a section can interpret the same edge differently.
- **Control the view.** The toolbar directly above the graphics area contains framing, orientation, navigation, display and rendering controls. Check **More View Commands** at small widths. Open the **Fit** arrow for selected objects or all views and the **Rotate View** arrow to set or clear a rotation reference. See the [mouse and viewport comparison](usability/NX-CLICK-AUDIT.md) for short clicks, holds, drags, QuickPick and See-Thru.

## Find a command by task

Use the following searches from the active design. Some open a particular method or start a pick instead of opening a full dialog.

| Search text | Opens | Check before acceptance |
| --- | --- | --- |
| Seat pins | [Seat Components](guides/SEAT-COMPONENTS.md) | Which shafts match, whether to fix the plate and whether rotation stays free |
| Hole spacing | [Linear Dimension](guides/DRIVING.md) | Moving and fixed bore, shortest spacing or projection |
| Diameter dimension | [Radial Dimension](guides/DRIVING.md) | Selected bores and diameter or radius convention |
| Angle from reference | [Angular Dimension](guides/DRIVING.md) | Signed target angle and axis direction |
| Extract region | [Extract Geometry](guides/EXTRACTION.md) | One seed, excluded boundaries and whether the result follows edits |
| Play Motion | [Motion playback](guides/LINEAR-STAGE.md#play-motion) | Driver, sampled positions and whether to retain the preview value |
| Automatic CSYS | [Datum CSYS](guides/DATUM-SETTINGS.md) with the placement handle | Origin, orientation and input frame |
| Assembly Constraints / Auto Align | [Auto Align](usability/ASSEMBLY-OPTIONS.md) | Movable component, target and proposed relation |
| Show Constraints of Component | [Constraint Navigator](usability/NAVIGATOR-INTERACTION.md) | Occurrence path and participating constraints |
| Set Rotation Reference | [Rotation reference](usability/NX-CLICK-AUDIT.md) | Point to use as the pivot |
| Immediate Hide | [One-pick hide](usability/NX-CLICK-AUDIT.md) | The object below the cursor |
| Ray Traced Studio | [Render controls](usability/NX-CLICK-AUDIT.md) | Quality, lighting and the view to render |

See [navigation](guides/NAVIGATION.md) for mouse settings and [the guide index](INDEX.md) for individual operations.

## Command placement

The paths show the main entry points. A split button's arrow offers related methods. A role can hide a command even when Command Finder still offers it.

| Tab or entry | Where to look | What to do |
| --- | --- | --- |
| File menu | New, Open, Save, Save As, Import STEP, Export STEP | Keep a native project for feature history and constraints. Choose scope, protocol and units for [STEP exchange](usability/STEP-WINDOWS.md). |
| Home | Construction, Base, Components, WCS | Start a sketch on a datum, extrude or revolve it, then add, move or mirror components. Use **WCS** to move, align or reset the working frame. |
| Modeling | Construction, Associative Datum, Placement | Open Datum Plane, Axis, CSYS or Point. Choose **Plane from Geometry**, **Axis from Geometry** or **CSYS from Geometry** for supporting geometry. Under **Placement**, use Offset plane, At angle, Move datum, Rotate datum or **More → Placement → Resize plane**. |
| Modeling | Base, Organize, Feature Replay | Use the Hole and Boolean arrows for methods. Find Sweep Along Guide and Tube under **Base → More → Sweep**. Choose **Organize → Feature Group** for grouping, **Feature Replay → Replay History** to replay, or **Tools → History → Roll Back** to change the current position. |
| Curve | Construction, Base, Derived, Edit | Start [Studio Spline](usability/CURVE-INTERACTION.md) from **Base** or **Composite Curve** from **Derived**. Pick an input, then check direction and continuity before accepting. |
| Surface | Base, Combine, Edit | **Base** contains Swept, Through Curves, Through Curve Mesh, Law Extension and Thicken. **Base → More → Sweep** adds Styled Sweep, Variational Sweep, Section Surface and Swept Volume. Trim and sew under **Combine**. |
| Assembly | Base, Position, Component | Add Component in **Base**. Under **Position** use Move Component, Assembly Constraints, Align or Show Constraints of Component. **More → Constraints** contains Related Constraints, Reuse Constraints and Seat Components. Mirror or pattern occurrences in **Component**. |
| Assembly | Context, Clearance, Motion | **Make Work Part** keeps the assembly on screen. Work Parent and Work Root change the edit target. To change the display, use **Make Displayed Part** and **More → Display → Previous Display**. Inspect Degrees of Freedom under **Clearance**. **Motion** offers Joint Driver, Play Motion and [Inverse Kinematics](guides/UR10E.md) for a driven chain. |
| Direct Edit | Synchronous Modeling, Resize, Dimensions | Edit faces, use **Resize → Replace Blend** for a supported round, or add linear, radial and angular dimensions between supported references. [Edit limits](usability/NX-EDIT-AUDIT.md) |
| Analysis | Measure, Inspect | Measure geometry, minimum distance or mass properties. Inspect bodies, compare them or analyze a section. |
| View | Operation, Display, Orientation, WCS | **Operation** contains Datum grid. **Display** contains Show and Hide, Layers, Named Views and section controls. Use **Orientation → Mouse and Radial Tools** for gestures and **WCS → Save WCS** for the current frame. |
| Render | Studio, Materials and Lighting, Scene | Start **Ray Traced Studio** for a rendered image. Use **Materials and Lighting** for scene inputs. **Scene** holds saved views, capture and projection choices. The interactive Studio display style is separate. |
| Tools | Organize, Exchange, History | Edit expressions, rename or group features, import or export STEP, package projects or roll back history. |
| Sketch, contextual | Curve, Profile, Edit, Constraints, Dimension, Display | Use the Arc arrow for construction methods. Open **Constraints**, **Dimension → Rapid Dimension** or **Display → Sketch Grid**. **Finish Sketch** returns to the requesting feature or to Modeling for a standalone sketch. [Sketch interaction](usability/SKETCH-INTERACTION.md) |
| Sheet Metal | Base, Bend | Create sheet features and inspect bends and flat patterns in the same session. [Sheet metal audit](usability/NX-EDIT-AUDIT.md) |
| PMI | Annotation | Attach supported 3D notes, dimensions or inspection datums. Drawing sheets and drafting remain deferred. |

**Assembly constraint choices.** Open the **Assembly Constraints** arrow in **Position** for common relations, **More Constraints** and **Joints**. The neighboring **Align** arrow offers Align, Align/Lock and Auto Align. Command Finder also lists the general dialog as **Constrain**. Check the [constraint comparison](usability/ASSEMBLY-OPTIONS.md) for supported references and limits.

**Navigators.** Use the Resource Bar for the Part, Assembly and Constraint navigators. The Sketch Navigator is available during sketch editing. See the [navigator interaction guide](usability/NAVIGATOR-INTERACTION.md) for resizable widths, timeline, columns, grouping and filters.

The Specialties worksheet remains an investigation list. Drafting is reserved for the final phase.

## Design rules for review

These are acceptance criteria for future work. Use the command review to check which paths have evidence.

- Register each operation once. Home shortcuts, contextual menus, keyboard bindings and specialist tabs share the same command ID, selection rules and undo record. For instance, M149 and S031 exercise the same Sweep Along Guide operation on different sections.
- Preselected geometry fills compatible fields. Use the active selection field to distinguish a section from a guide or a body from an occurrence. Expose the active filter, selection intent, direction arrows and preview. A tab switch never commits the operation.
- A nested construction command, such as a plane inside a section request, resumes its caller. Cancel restores prior inputs. Selecting a different incompatible operation requires an explicit resolution of the active edit.
- Distinguish changing the Work Part from switching tabs. A face edit modifies its owning definition. Move Component changes placement in the owning parent. Indicate shared effects before committing.
- Provide a single ordered feature history per definition. The Assembly Navigator resolves occurrence paths, the Part Navigator shows the Work Part's features and the Sketch Navigator inspects the active sketch. They share selection and highlighting.

## Historical implementation order for reference geometry

The [M0 record](M0.md) covers the datum foundation. The original development order below explains the dependency on datums. A new Model can already supply a CSYS.

1. **Fixed basis and units.** Every new definition has immutable absolute coordinates. Start with an origin, orthogonal unit directions and the principal planes. Explicitly distinguish point, vector, normal and plane transformations.
2. **WCS.** Set, translate, rotate, align, show and reset the working frame. Report input and measured coordinates in the selected frame. Moving the WCS leaves existing geometry in place.
3. **Datum CSYS.** Create an editable reference by origin and orientation, three points, two directions, parent-relative transform or a frozen WCS snapshot. Use selectable origin, X/Y/Z axes and XY/YZ/ZX plane identities. Reject degeneracy. Preview the right-handed triad.
4. **Datum children.** Define associative points, axes and principal, offset, mid, angled and three-point planes. Include direction reversal, grid and extent display. Provide edit, hide, show, undo and native reopen. Faces and curve-normal attachments become available when their supporting geometry exists.
5. **Release the sketch dependency.** Only after [T00](ACCEPTANCE.md) passes, allow a sketch to consume a plane, origin and horizontal direction. Default templates can provide the starting CSYS. This development order does not force the operator to rebuild a coordinate system manually in every part.

## Sweep and surface command guide

Start in **Surface → Base**. Check the active row before selecting each curve. Where a row represents a single station, use Composite Curve first to combine a multi-segment section. Review the direction arrows and preview before accepting. The last column gives boundaries to check when comparing to NX.

| Command | Ascend inputs | Check or remaining comparison |
| --- | --- | --- |
| Sweep Along Guide | Section, guide chain, offsets, tolerances, output and Boolean target | Confirm path direction and solid or sheet output for the profile. |
| Tube | Guide, outside diameter, bore or thickness, limits and output | Check the wall and continuity after editing a bend. |
| Swept | Ordered sections, up to three guides, optional spine, orientation, laws and rebuild | Inspect section correspondence and twist. Check invalid or disconnected guides. |
| Through Curves | Ordered sections, reversal and seams, end conditions, flow and rebuild | Compare seams and continuity without requiring a spine. |
| Through Curve Mesh | Primary and crossing curves, four boundary conditions, emphasis and directional rebuild | Verify intersections within tolerance. Resolve ambiguous crossings before proceeding. |
| Law Extension | Curve with direction or supporting faces, length and angle stations, side, fit and miter | Inspect concave corners and singular limits. |
| Thicken | Sheets or faces, signed offsets, pierce options, variable regions and Boolean operation | A closed local region must fit on a single face. Check both sides and the target. |
| Variational Sweep | Guide, three diameter values, orientation, range and tolerance | The current profile varies diameter. Arbitrary driven sketch dimensions remain a target. |
| Styled Sweep | Guide and supporting edges, continuity, influence and reversal | Inspect boundary highlights. Additional guide behavior needs comparison. |
| Swept Volume | Moving body and path for the envelope | Compare reference point, orientation and Boolean treatment. |

The [surface comparison](usability/NX-SURFACE-AUDIT.md) records command-specific sources and open questions. The [earlier five-command benchmark](usability/BASE-OPTIONS.md#five-surface-commands) is narrower. Compare exact NX 2406 field order, defaults and visible results in a licensed session before treating them as equivalent.

## Evidence and maintenance

The [U3 review](usability/U3.html), [icon gallery](usability/U3.html#tools), [base audit](usability/BASE-COMMANDS.html) and [U4 integrated run](usability/U4.html) document earlier checkpoints. The earlier inventory counted 459 distinct ribbon commands. The [U8 action snapshot](usability/evidence/U8-actions.json) separately records commands, menu paths, search entries and opened dialogs. A command can appear in several groups. An entry alone cannot establish that its geometry, edit or cancellation behavior matches NX.

For future updates, consult the [catalog](../src/ui/catalog.py), [window and search mappings](../src/ui/window.py), [ribbon groups](../src/ui/shell/ribbon.py), [layout controls](../src/ui/shell/ribbon_options.py), [command window](../src/ui/command_window.py) and [view toolbar](../src/ui/shell/view_toolbar.py). The [ribbon checks](../tests/integration/test_ribbon.py) cover large and narrow layouts. The [panel checks](../tests/integration/test_commands.py) open the modeling catalog and cancel. See the [NX reference key](NX-SOURCES.md) for comparison sources.
