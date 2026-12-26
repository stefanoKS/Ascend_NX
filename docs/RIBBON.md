# Ribbon plan for one Modeling session

## Current controls

Open the [ribbon review](usability/U3.html) or [search the current command list](usability/BASE-COMMANDS.html). The 26 December audit lists 459 distinct ribbon commands. A command can appear in more than one group. The [icon gallery](usability/U3.html#tools) also includes selection and view tools.

- At the lower right of the ribbon, open **Ribbon Options**. Choose a group, then check or uncheck a command. **Show Tabs**, **Roles**, **Customize Favorites…** and **Minimize Ribbon** change the layout. Recover a command through search, reset the current tab or choose **Reset Current Role**. The current model and its undo history stay unchanged.
- In the top selection bar, set the object filter and scope. The active command determines suitable collectors and rules. **Region Boundary Curves** with **Add or Remove Region** toggles bounded cells. Review the highlighted result before accepting. See [selection examples](usability/U2.html).
- The top edge of the graphics view contains framing, orientation, navigation, display and rendering tools. Check the overflow list at small widths. The [integrated test](usability/U4.html) covers transitions with a live command.
- Under **Surface → Base** compare Swept, Through Curves, Through Curve Mesh, Law Extension and Thicken. Under **Assembly → Motion** use [Inverse Kinematics](guides/UR10E.md) on a driven chain.

## Shared session

The current [datum workspace](guides/DATUM-SETTINGS.md) exposes Offset plane, At angle, Move datum, Rotate datum and Resize plane in Modeling. View includes Datum grid and Save WCS. [The command registry](../src/ui/catalog.py) defines the current tabs and aliases. [Ribbon tests](../tests/integration/test_ribbon.py) exercise large and narrow layouts and [panel tests](../tests/integration/test_commands.py) open the modeling catalog and cancel.

The tabs organize commands in a single window. Switching between Modeling, Curve, Surface and Assembly changes what is visible on the ribbon. The displayed root, Work Part, selections, camera, active dialog, preview and undo history stay intact. Only an explicit modeling operation changes the document. At narrower widths, open a group arrow or More. Right-click a ribbon action to pin it under the star. Ctrl+K finds commands across tabs.

## Find a command by task

Press **Ctrl+K** from the current design. Search aliases below resolve to the same commands as the ribbon.

| Search text | Opens | Check before acceptance |
| --- | --- | --- |
| Seat pins | [Seat Components](guides/SEAT-COMPONENTS.md) | Which shafts match, whether to fix the plate and whether rotation stays free |
| Hole spacing | [Linear Dimension](guides/DRIVING.md) | Moving and fixed bore, shortest spacing or projection |
| Diameter dimension | [Radial Dimension](guides/DRIVING.md) | Selected bores and diameter or radius convention |
| Angle from reference | [Angular Dimension](guides/DRIVING.md) | Signed target angle and axis direction |
| Extract region | [Extract Geometry](guides/EXTRACTION.md) | One seed, excluded boundaries and whether the result follows edits |
| Play Motion | [Motion playback](guides/LINEAR-STAGE.md#play-motion) | Driver, sampled positions and whether to retain the preview value |

See [navigation](guides/NAVIGATION.md) for mouse settings and [the guide index](INDEX.md) for individual operations.

## Command placement

| Tab or entry | Primary groups | Examples and behavior |
| --- | --- | --- |
| File menu | Documents, recovery, exchange | New, Open, Save, Save As, Package, Import, Export. Choose STEP scope, protocol and units before writing. Optionally save the verified export report. |
| Home | Construction, common features, placement, inspect | Datum CSYS, Plane, Axis, Point, WCS, Sketch, Extrude, Revolve, Hole, Trim Body, Add, Move, Mirror, Measure. Pin frequent commands to Favorites. |
| **Modeling** | Datum, base, detail, Boolean, pattern, direct edit, history | Begin with construction geometry. Include Sweep Along Guide, Tube, draft, shell, blend, hole, face edits and feature replay. |
| **Curve** | Construction, base curves, advanced, derived, edit | Studio Spline, helix, projection, intersection, Curve on Surface, bridge, offset, composite, trim, fit and continuity. |
| **Surface** | Construction, sweep, through curves, blend, offset, trim, sew, shape | Reuse Extrude, Revolve, Sweep Along Guide and Tube. Add Swept, Through Curve Mesh, fill, match, untrim, sew, thicken and pole editing. |
| **Assembly** | Structure, positioning, constraints, reuse, links, clearance, arrangements | Add Component, Make Work Part, Move Component, Touch, Align, Fix, mirror, pattern, replace, interference, interpart links and quantities. |
| Direct Edit | Face operations and relations | Move and offset faces, resize supported details on imported bodies, or add dimensions between analytic supports. |
| Analysis | Measure, inspect, compare | Coordinate readout, distance, mass properties, draft, deviation, curvature, face continuity, verification. |
| View | Navigate, display, section, visibility | Standard and named views, fit, WCS, grids, layers, isolate, clipping, shading and transparency. |
| Tools | Expressions, attributes, reuse, validation, automation | Units, dependencies, materials, templates, checks and reusable definitions. |
| Sketch, contextual | Create, edit, relate, dimension, finish | Appears only during a sketch edit. Finish returns to the command requesting the section, or directly to Modeling for an independent sketch. |
| Sheet Metal | Base sheet, form, bend, develop | Thickness, bend rules, flange, relief, flat pattern. Remain in the same work context. |
| PMI | 3D annotations, views, checks | Dimensions, tolerances and inspection datums attached to 3D geometry. |
| Drafting, final | Sheets, drawing views, annotation, tables, output | Enable only in the final implementation phase. Preserve the 3D source and its references. |

The Specialties worksheet is an investigation list. It does not add a catch-all ribbon tab. Keep File as a menu and expose advanced groups only when their commands are usable. Narrow windows collapse groups into labeled menus. Always keep the current work target, selection filter, Command Finder, active command and confirmation controls accessible.

## Interaction rules

- Register each operation once. Home shortcuts, contextual menus, keyboard bindings and specialist tabs share the same command ID, selection rules and undo record. For instance, M149 and S031 exercise the same Sweep Along Guide operation on different sections.
- Preselected geometry fills compatible fields. Use the active selection field to distinguish a section from a guide or a body from an occurrence. Expose the active filter, selection intent, direction arrows and preview. A tab switch never commits the operation.
- A nested construction command, such as a plane inside a section request, resumes its caller. Cancel restores prior inputs. Selecting a different incompatible operation requires an explicit resolution of the active edit.
- Distinguish changing the Work Part from switching tabs. A face edit modifies its owning definition. Move Component changes placement in the owning parent. Indicate shared effects before committing.
- Provide a single ordered feature history per definition. The Assembly Navigator resolves occurrence paths, the Part Navigator shows the Work Part's features and the Sketch Navigator inspects the active sketch. They share selection and highlighting.

## Implementation order for reference geometry

1. **Fixed basis and units.** Every new definition has immutable absolute coordinates. Start with an origin, orthogonal unit directions and the principal planes. Explicitly distinguish point, vector, normal and plane transformations.
2. **WCS.** Set, translate, rotate, align, show and reset the working frame. Report input and measured coordinates in the selected frame. Moving the WCS leaves existing geometry in place.
3. **Datum CSYS.** Create an editable reference by origin and orientation, three points, two directions, parent-relative transform or a frozen WCS snapshot. Use selectable origin, X/Y/Z axes and XY/YZ/ZX plane identities. Reject degeneracy. Preview the right-handed triad.
4. **Datum children.** Define associative points, axes and principal, offset, mid, angled and three-point planes. Include direction reversal, grid and extent display. Provide edit, hide, show, undo and native reopen. Faces and curve-normal attachments become available when their supporting geometry exists.
5. **Release the sketch dependency.** Only after [T00](ACCEPTANCE.md) passes, allow a sketch to consume a plane, origin and horizontal direction. Default templates can provide the starting CSYS. This development order does not force the operator to rebuild a coordinate system manually in every part.

## Sweep command family

| Command | Selection sequence | Critical evidence |
| --- | --- | --- |
| Sweep Along Guide | Section, ordered guide chain, orientation, output, target | A profile gives solid or sheet output where valid. A reversed path has an explicit preview. |
| Tube | Spine, outside diameter, inside diameter or thickness, end conditions | Hollow wall and path continuity survive an edited bend. |
| Swept | Ordered sections, one or more guides, alignment, orientation and scale | Correspondence markers avoid twist. Disconnected guides produce an actionable diagnostic. |
| Through Curves | Ordered sections, seam points, direction, continuity | Interpolate the sections without requiring a spine. |
| Through Curve Mesh | Primary and crossing curves, boundary conditions | Confirm crossings within tolerance. Identify a missed pair by name. |
| Variational Sweep | Section constraints, guide, varying expressions, station preview | Check driven dimensions at the start, midpoint and end. |
| Styled Sweep | Profile set, guides, influence and continuity controls | Inspect boundary continuity and reflected highlights. |
| Swept Volume | Moving body, path or transforms, bounds | Compare the resulting envelope with a translated box. |

Command details are project targets informed by the [source key](NX-SOURCES.md). Compare exact NX 2406 field order and defaults in a licensed session before treating them as verified.
