# Integrated design workspace

Open [the Guide assembly](../../examples/Open%20Guide.cmd) on Windows. This is a new editable example each time. [The STEP example](../../examples/Guide.step) is the version used in the NX 2406 transfer check. Keep a native FCStd project for feature edits, expressions, groups and constraints.

**Edition guide.** This handover uses the U21 workspace. The original Guide exercise is still available. [Version boundaries](../../STATUS.md#which-copy-to-use) distinguish older portable ZIPs. To begin on a single part, use the [datum-to-sheet exercise](../usability/U21-WALK.html). See [all guides](../INDEX.md) for more operations. Local extraction is available. Extraction directly from a sibling occurrence remains a separate prototype.

## Current interaction guide

See the [U21 review](../usability/index.html) and [command comparison](../usability/U21-COMMANDS.html) for the holiday build. Switch language and appearance in the top bar. Drag the navigator divider to resize it. Right-click a heading to select columns. The three navigators share one view. A saved sketch opens directly with a double-click. Press Enter to accept a sketch dimension. Start a spline with your own points. Use the ellipsis on a pick row to inspect the available filters and rules.

To revisit a feature, click the timeline or **Now**. Ctrl-click a **Time Stamp** cell to jump directly, or Ctrl-click names to select several features. Right-click Extrude or Revolve and choose **Show Sketch**. The sketch's own **Show** cell also restores it. Use **Curve** to isolate it for the next pick. See the [navigator guide](../usability/NAVIGATOR-INTERACTION.md) for layers, temporary visibility and shared occurrences.

Use [Selection by command](../usability/SELECTION-REVIEW.html) to inspect each available row. Entries with **+** include the sequence that exposed the row. Test **Chain Between** with two limits, then **Stop at Intersection** separately on a compatible curve. An unfinished chain must be completed or cancelled before applying the model change.

## Find a workflow

| Task | Guides |
| --- | --- |
| Navigate and confirm | [Radial tools, mouse controls and F8](NAVIGATION.md) |
| Locate geometry | [Datums, WCS and CSYS](DATUM-SETTINGS.md) · [Primitive solids](PRIMITIVES.md) · [Point sets](POINT-SETS.md) · [Holes and threads](HOLE-OPTIONS.md) · [Slots, grooves, pockets and bosses](CUT-OPTIONS.md) |
| Build a section or surface | [Sketch](SKETCH.md) · [Curves and Studio Spline](CURVE-INPUTS.md) · [Extrude and Revolve](EXTENTS.md) · [Sweeps](SWEEP-OPTIONS.md) · [Surface edits](SURFACE-OPTIONS.md) |
| Edit a STEP assembly | [Open STEP Guide](../../examples/Open%20STEP%20Guide.cmd) · [Seat pins](SEAT-COMPONENTS.md) · [Set bore spacing, diameter and angles](DRIVING.md) |
| Move geometry | [Extract Geometry](EXTRACTION.md) · [Move Object and Separate Bodies](MOVE-OBJECT.md) · [Direct face edits](FACE-OPTIONS.md) · [Open Indexed Plates](../../examples/Open%20Index%20Set.cmd) |
| Organize and revise | [Groups, rename and suppression](GROUPS.md) · [Mirror Feature and Body](PART-MIRROR.md) · [Renew and replace](RENEW.md) · [Local revisions](REVISIONS.md) |
| Drive a mechanism | [Lead screw and slide](LINEAR-STAGE.md) · [Play Motion](LINEAR-STAGE.md#play-motion) · [Open the four-bar](../../examples/Open%20Four%20Bar.cmd) |
| Position components | [Editing assemblies](ASSEMBLY-EDITS.md) · [Constraints](MATE-OPTIONS.md) · [Mirrors](MIRROR-OPTIONS.md) · [Component arrays](COMPONENT-ARRAYS.md) · [Restructure](RESTRUCTURE.md) |
| Exchange and inspect | [STEP and native files](../EXCHANGE.md) · [Lightweight review](LIGHTWEIGHT.md) · [Electronics](PCB.md) · [Stock review](STOCK.md) · [Planar studies](STUDIES2D.md) · [Stereo review](IMMERSIVE.md) |

## Try a shared edit

1. Double-click **Plate-1** in Assembly Navigator. Leave Guide displayed. The Part Navigator now shows Plate's features.
2. Open **Expressions** and choose **HalfSpacing**. Enter 40 mm. Both hole positions and the two gold pins move. Cancel to retain ±35 mm, or accept and press Ctrl+Z.
3. Choose **Assembly → Work Root**. Select **Pin-L** and open **Move Component**. The pin is coaxial and seated. A lateral move fails with a constraint diagnostic. A spin about local Z is allowed. Select the contact relation in the Part Navigator and suppress it to free axial motion.
4. Double-click one pin. Both occurrences of the pin share the same definition. Edit **Spindle section** or **HeadHeight** to change both. To edit just one, return to the root, select that pin, then choose **Make Unique**. The new part has independent feature IDs and copies of referenced expressions.
5. Use **Analysis → Check Interference**. The reference configuration has four contacts and zero overlaps. Mass uses an editable density in g/cm³. The default is an assumption of 7.85 g/cm³.

## Position a coordinate system

Choose **Datum CSYS** and leave **Automatic** checked. Click the orange origin and type `Pitch = 28 mm`, `Pitch / 2` and `10 mm`. Tab moves among coordinates. Press Enter to keep this move in the preview, then select the blue rotation grip and enter `60 deg`. Escape in the small box discards that move. **Back** removes the previous move. **OK** commits the full sequence, including the expression, as one undo step. **Cancel** leaves the model alone. The same grips accept exact increments in **Move Component**. Existing assembly constraints still apply.

![Type local coordinates next to the active datum](../evidence/grip-origin.png)

## Build and organize a part

Choose [a blank document](../../run.cmd). Select an XY plane and open **Extrude**. Set the end distance before choosing **Sketch Section**. Pick two corners in the view, or enter a rectangle numerically. Type lengths, angles, expressions or units into the fields. Dimension callouts are editable. Finish Sketch returns to the running feature. A single undo removes an accepted feature and its internal section together. Cancel discards a provisional section. Sketch also works independently.

Use **Solid** for closed sections or **Sheet** for open profiles and surfaces. A sheet can feed Trim Body. The same work target, camera, selection and undo stack follow a change of ribbon tab. The More menu exposes commands that do not fit. Ctrl+K searches commands.

Press **F2** to rename a selected feature, group or occurrence. Select several rows for numbering, prefixes and text substitution. See [organize and rename a part](GROUPS.md) for nesting, timestamp order and membership that drives reference sets. Ctrl-select features and press **Ctrl+G** to make a feature group. Edit a group to revise its members. Ungroup releases members without changing calculation order. Reordering fails if a required input would come later. Roll Back temporarily suppresses subsequent modeling features. Roll Forward restores their previous states. The original datum history precedes the body history.

Use **Add Component** to create a part in place, reuse an existing definition, or embed a saved native design or STEP file. For a second use, select the embedded definition. Native imports require matching project units. STEP inputs are converted into the internal millimetre representation. Changing Work Part never converts geometry. The WCS resets to the target definition's absolute frame.

![On-model dimensions and the same values in the Block panel](../evidence/block-dimensions.png)

**Shortcuts and favorites.** Right-click a command on the ribbon to pin it to the star menu. Open **Tools → Customize Favorites** or type “shortcuts” in the finder. Add a command, choose a row, press a shortcut and save. Existing shortcuts and common text editing keys are reserved. Favorites follow the local application profile across projects. Cancel leaves both the shortcuts and the active design alone.

## Edit dimensions and formulas

**On the model.** Start **Block**. Type `Wall = 24 mm` into the Height callout and `2 * Wall + 10 mm` into Width. With length 120 mm the preview reads 167,040 mm³. Either the panel or the callout edits the same input. Right-click a supported dimension to insert an existing expression or name a value. Apply creates the parameter and the feature together. Reusing a name requires typing just the name. Tab and Shift+Tab move between dimensions. Enter previews an entry, and Escape restores that field. Up and Down step a literal, with Shift for a larger step or Ctrl for a finer one. Drag a callout caption to clear overlapping dimensions. Double-click the caption to reset its placement for the current task.

**Change a value everywhere.** When a callout uses a named expression, click the underlined result or press F2 inside the field. Inspect the affected features and occurrences. Edit the shared formula, preview it, then keep the pending change or reset it. OK commits the shared formula and the local feature together. Cancel restores the previous model. Selecting a feature in the navigator and pressing F2 opens Rename instead.

![Editing an expression shared by several occurrences](../evidence/shared-dimension.png)

### Edit several features together

Ctrl-select features or select their group in the Part Navigator. Choose **Edit Dimensions** from the selection menu or **Home → History**. Clear the selection first to work through all supported inputs in the Work Part. Selecting one ordinary feature opens its usual editor. Selecting a datum shows its driving values without display settings.

1. Create a 90 × 42 × 12 mm block at the origin. Add a 12 mm through hole at X = 65, Y = 22. Select both features and choose **Edit Dimensions**.
2. Type `Span = 56 mm` for the plate length. The shortened plate would exclude the bore, so the preview explains the problem and keeps the committed part intact.
3. Enter `Span / 2` for the hole's X coordinate. Both changes now work. Check the new position at 28 mm, choose **Apply** and press F2 in the Span field to review the shared formula. Cancel discards any further edits. One undo restores the original pair.

![Moving a bore while shortening the plate in a single operation](../evidence/multi-dimensions.png)

The numbers on the callouts identify the matching section in the panel. Up to six values appear in the view. Focus another row to bring it onto the model. Use the search field to narrow a long list by feature name, value, expression or type. Enter moves from search to the first value. Changing pages or filtering leaves the other pending changes intact. Select a displayed body in scope to jump to its entries. **Reset edits** restores the values at the most recent Apply.

The list includes offset and positioning dimensions on datums, explicit driving dimensions on constrained sketches, coordinates and sizes of free sketch geometry, construction-method values on primitive solids and typical scalar feature parameters. Reference dimensions, suppressed features and picked geometry are excluded. Use the feature editor to change an input method, table of stations, reference or constraint. Shared formula changes can reach other parts. Review the listed occurrences and dependencies before committing. See the [multi-feature checks](../../tests/history_edits/test_dimensions.py) and the [Siemens Sketch Navigator overview](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-sketch-navigator/).

### Work in the expression table

**In Expressions.** Double-click a Formula cell. Enter keeps the cell edit in the table and Escape abandons it. Change several rows, then use **Changed** to inspect formulas and dependent values. **Reset row** restores one original. **Cancel** discards all pending edits. **Apply** or **OK** commits the table as one change. When adding several new parameters, use **Add to table** between entries. A missing name, circular reference, invalid dimension or failed downstream feature blocks the change.

| Entry | Example | Result |
| --- | --- | --- |
| Length | `1 in + 2 mm` | 27.4 mm |
| Angle | `atan2(4 mm, 3 mm)` | About 53.13° |
| Number | `ceil(25 mm / 6 mm)` | 5 |
| Circular body pattern | `N = 4` for count, `Sector = 360 deg / N` for angle | Four stations with a 90° pitch |
| Bounded value | `clamp(Wall, 3 mm, 20 mm)` | The closest value within the limits |

Bare lengths use project units. Bare angles and unitless inputs to sin, cos and tan use degrees. A length divided by another length is a number. Unitless powers use `^`. Arithmetic is limited to supported dimensions and functions. Use a named result in a suppression comparison if it needs a function. Enter a literal value in the formula field to enable the adjustment slider. A calculated formula disables the slider to protect the formula.

**Closed linkage.** Open [Four Bar](../../examples/Open%20Four%20Bar.cmd) and select **InputAngle** in Expressions. Move the slider or enter `65 deg`. The coupler and the four shared pin occurrences follow the solved pivots. A near-straight linkage can be singular. Retain the last valid pose and change the input in smaller steps if the solver rejects one.

![Closed linkage and the project expression table](../evidence/expressions.png)

## Extend a part without changing workspaces

See the illustrated [sketch workflow](SKETCH.md), [sweep settings](SWEEP-OPTIONS.md), [sheet and surface options](SURFACE-OPTIONS.md), [face selections](FACE-OPTIONS.md), [shell and draft](WALL-OPTIONS.md), [face patterns and renewal](RENEW.md), [assembly constraints](MATE-OPTIONS.md), [opposite hands](MIRROR-OPTIONS.md), [component patterns](COMPONENT-ARRAYS.md), [assembly restructuring](RESTRUCTURE.md) and [frames and welds](STRUCTURES.md).

- **References.** Select a face or edge before using the appropriate Datum command. The geometry-based commands on Modeling also expose face, curve and intersection choices. Pick a cylindrical wall for its axis or a supporting edge and change the plane angle. Reopen the feature to edit its references. An ambiguous or lost support stops the update.
- **Sketch.** Use L for Line, R for Rectangle and C for Circle during sketch entry. Tab through live dimensions, Enter places the current entity, and D starts Rapid Dimension. Select a label to change its formula. Inspect geometry and relations in the Sketch Navigator. A nested sketch remains provisional until the parent feature is accepted.
- **Limits.** Extrude and Revolve have independent start and end controls. Reverse the direction or choose a symmetric span. Select a perpendicular plane for an extrude stop or a radial plane through a revolve axis. Until Next uses a complete planar crossing. Apply draft to a supported simple polygon or circle. Select extra targets explicitly for multi-body Booleans.
- **Holes and patterns.** Place bores from a point group or supported sketch and drive dimensions by expressions. A symbolic thread remains a pilot and display detail. Modeled threads have a geometric V profile. Pattern layouts include linear grids, circular, axial rings, polygon, along a curve, spiral and helix. Skip a station or override its position. A moving tangent orientation on a path needs a plane. [Edge Blend and Chamfer](EDGE-DETAILS.md) explain variable radii, setbacks and side selection.
- **Curves.** Start a Law Curve using `20*t`, `5*sin(360*t)`, `0` with the range 0 to 1. Unitless angles use degrees. Bare distances use the part unit. The program checks error at intermediate samples. Text on Path creates editable outline wires in osifont. Pick a path or leave it empty for a straight line. Closed, non-overlapping outlines can be extruded.
- **Surface curves.** Pick a face and choose **Curve on Surface**. Use **Pick start / center** and **Pick end**, or enter U and V as percentages of the face domain. Projection uses the support normals. The geodesic is straight in the development of a plane or cylinder. Freeform faces use a numerical local shortest path. A path through an opening is rejected. Wrap and Unwrap use a cylindrical face with a development plane and an explicit seam angle.
- **Profiles and surfaces.** Start Sweep Along Guide with a section and path, or Tube with a path and diameters. Select ordered sections for Through Curves. For a mesh, order both families of curves and ensure every required intersection exists. Bridge and Match Edge use compatible open sides. A stable U or V side is recorded when the sheet boundary is unambiguous. Use Reflection Lines to check transitions while orbiting.
- **Imported geometry.** Select an imported solid and use Direct Edit. For example, select a cylindrical bore to resize it or two suitable planar supports to add a driving distance. Features added after import are editable. Chamfer and blend recognition reports candidates. Placement, adjacency and surface restrictions determine which replacements are possible.
- **Sheet metal.** Set sheet preferences, create a tab and select several straight sides in Multi-edge Flange. Use matching bend radii and angles for miter corners. Overlaps require 90° walls. Seam gaps are measured on straight portions and the bend throat remains open. Distinguish the simplified flat geometry from the folded form before exporting.
- **Routing.** Pick a port, point or coordinate system, then supply route stations and a bend radius. Route Tube supports stock, sleeves and flanges. Route Harness supports round conductors, clocking, jacket and end reserve. Routing Report calculates lengths, bends and a straight cut layout. It does not qualify cable sets or develop branched networks.
- **Display.** Material and Lighting changes the view. Physical mass uses the assigned density. Named views, section clipping and simplified representations leave the underlying exact bodies available.
- **Quality checks.** Wall Thickness samples inward rays to the first exit from solid material. Select a particular face for more detail. A small thin region can lie between samples. Check local distances separately before using a result for a critical decision.

- **Composite parts.** Use [Laminate and Ply Schedule](COMPOSITES.md) for supported flat and cylindrical tools.
- **Manufacturing setup.** A [Print CSYS, build tray and supports](ADDITIVE.md) place bodies for build review. [Mold Core and Cavity and Progressive Strip Layout](TOOLING.md) generate editable tooling examples from supported solids.

### Drive dimensions on a STEP solid

Double-click a flat face to begin a distance or a circular rim to edit the diameter with the corresponding selection filter. Use the context menu to pick an angle or radius instead. The panel reports the measured and proposed values. Choose **Pick additional details** to size related bores together. [Work through the examples](DRIVING.md).

## Assemble and revise

1. Add or reuse a component. **Move Component** supports a handle, point-to-point, CSYS-to-CSYS and absolute poses. Constraints determine residual movement. Use Related Constraints or Degrees of Freedom to investigate a rejected position. A grouping command changes the parent assembly. A feature group changes only the navigator organization.
2. Mirror a placement or make an opposite-hand part. Choose a linked or independent hand when the actual part must be reflected. Use a component pattern for a driven row or circle. Change the count or skip stations in Edit Pattern. Use an arrangement to retain alternative positions or suppression states.
3. Publish a datum or expression through **Product Interface** or select geometry with **Geometry Linker**. Review consumers in Association Manager. References resolve in the destination frame after assembly placement. A cyclic dependency is rejected. Use **Relink** to review a replacement. Linked changes and their dependents share an undo step.
4. Use **Assembly Cut** to modify chosen occurrences while preserving the shared source. **Promote Body** creates an occurrence-specific linked part. **Restore Master** reverses that use. Compare the original use with the modified occurrence before exporting.
5. Use reference sets or saved contexts for inspection. Envelope and outline representations are approximate. A stale representation returns to exact geometry. The second inspection view shares document edits. Exploded sequences affect inspection positions. Joint and coupler tools calculate kinematic motion from position rules.
6. A clearance study records selected occurrences, thresholds and exclusions. Recompute after edits. Classify contact and penetration separately. Keep a bookmark for review or write a CSV. Mass properties honor component transforms, repeated occurrences and assigned density.
7. **Parts Library** uses editable synthetic dimensions. **Feature Templates** accept a bounded set of numeric commands. Part modules expose selected inputs and outputs, retain shared definitions and update through a dependency graph. Check supported feature types in the panel.

**Native components.** Use **Package Project** to create a new folder with a manifest, native project and definition files. Use **Insert Project Package** to insert an editable assembly. Review an unresolved link before locating an alternative. Matching identity and revision are checked. Opening the complete native project retains project-level views and studies. Insertion carries the product graph into the receiving project.

**STEP scope.** Use File to import or export. Choose AP214, AP242 or AP203 in millimetres or inches. AP203 omits colors. Read the [protocol and verification notes](../EXCHANGE.md#tested-step-settings). Choose the displayed assembly, work target, or selection. Complete designs include unsuppressed nonconstruction geometry. Visible-only export uses the bodies exposed by the display filters. It writes full bodies in solved placements, including original geometry behind simplified representations. Bodies cut by a temporary clip remain whole in the file. Different visible subsets of one definition can require distinct STEP products. Identical subsets can share a product.

## Model and file contract

The platform trials selected the pinned [Windows FreeCAD runtime](../../runtime/README.md), a single Qt command controller and an application-owned action registry. The independent assembly and 2D solvers use rigid transforms and numerical residuals. The rendering path uses VTK through the host's Python modules, with a software fallback. Open CASCADE boundary representations remain authoritative. Display triangulation is disposable. Component placement and definition-local geometry are distinct. The root and any nested part can own geometry and components together.

The FreeCAD project object stores versioned design inputs, including embedded BRep payloads for imported geometry. Parametric features regenerate from their inputs. The native project is intended for this application. Stock FreeCAD does not automatically recreate the application-specific features from this metadata. Unextended datum projects retain GPT_NX/M0/2. Adding modeling or assembly data uses GPT_NX/Design/1. Save As preserves an older copy. The application reads data-only native records, stages and validates changes, rejects stale work targets and reopens the staged file before replacing the destination. Undo and view state are session-local. The default recovery copy is separate from the requested save file.

The solver resolves each movable component relative to assembly references or solved siblings. It checks the constraint Jacobian rank to report local freedom. Closed groups of geometric mates use a numerical solve seeded by the previous placement. Results depend on the starting branch. Cyclic feature references and incompatible drives are rejected. A linked opposite-hand leaf mirrors actual shape geometry. A reused placement assumes a suitable local YZ symmetry. A saved mate to a changed or ambiguous support must be remapped. Some planar supports are identified by their extreme plane in the definition. Ambiguous outer faces require reselection.

## Platform trial and evidence

The [verification record](../VALIDATION.md) separates the original F4 checks, the completed 1,508-test run and later focused work. The [technology map](../TECHNOLOGY.md) identifies the runtime, geometry, solver, rendering and file components.

The integrated tests [build the design with Qt commands](../../tests/integration/test_continuous.py) and [exercise the exact graph independently](../../tests/integration/test_guide.py). They include embedded-sketch return, tab continuity, edit/undo, nested transforms, handed stops, shared edits, suppression, constrained motion and exchange. The first integrated discovery passed 142 tests. A later qualitative check in NX found extra one-body assembly levels, which were corrected before the transfer results below.

| Check | Result |
| --- | --- |
| F1 | Start Extrude, choose a sketch on the datum, finish with the end distance intact, or cancel either level. Tested in one Qt session. |
| F2 | The blank is 76,800 mm³, the trimmed plate is 72,000 mm³, and the bored plate is 70,429.203673 mm³. Independent changes and failed edits were exercised. |
| F3 | Pin freedom follows 6 → 2 → 1 → 0. The two pins share a definition. Nested opposite-hand stops have the specified poses and blind-hole side. |
| F4 | The integrated UI carried W0 through W4 step 2 in one session and reopened native and STEP files. The independent batch translator checked the full fixture. Continue on this host. Per-command coverage, performance budgets, clean-machine deployment and interactive NX comparisons remain separate release gates. |

Reproduce the checks in PowerShell from the repository root.

```powershell
.\run.cmd --guide
.\run.cmd test tests.integration.test_continuous tests.integration.test_guide
.\run.cmd test tests.exchange.test_step
.\run.cmd test
```

## Independent NX transfer check

A normally licensed local Siemens NX 2406.1700 installation was used only to verify synthetic examples. The launcher, geometry tools, save and open commands and regression tests run independently of NX. No Siemens runtime files are part of the application.

- The installed AP214 translator imported [Guide.step](../../examples/Guide.step), generated six named native parts and assemblies, and reported four distinct solid bodies without validation faults. Exporting that assembly again in NX and importing the result here retained six products, six placed uses and five solid instances. Both pins referenced the same product. The volume was 79,677.097215 mm³. See the [measured coordinates and totals](../evidence/nx2406-roundtrip.json).
- A separate NXOpen batch journal authored 1 × 2 × 3 inch and 120 × 60 × 10 mm blocks with the block feature builder. NX exported both to AP214. The importer measured 25.4 × 50.8 × 76.2 mm and 120 × 60 × 10 mm respectively.
- NX assigned numeric occurrence identifiers on re-export. Returned colors differed from source colors. The adapter warns for synthesized labels and unpreserved color overrides. The [mixed-product trials](../evidence/nx2406-local.json) preserved local bodies and child components without an auxiliary product. Check the transfer report for other input structures. [Six additional transfers](../evidence/nx2406-output.json) cover the Guide assembly in AP203, AP214 and AP242 in inches and millimetres. [Nine independent imports](../evidence/nx2406-schemas.json) cover NX-generated inputs. These tests do not cover semantic product manufacturing information. No NX interface timing or full command-equivalence claim follows from these file tests.

[Six edited assemblies](../evidence/nx2406-seat.json) and [three sheet sets](../evidence/nx2406-extract.json) extend this evidence. The [comparison table](../VALIDATION.md#independent-step-checks) gives the scope and limitations for every group.

## Workflow sources

The [Siemens expressions design study](https://blogs.sw.siemens.com/designcenter/redesigning-the-nx-11-expressions-dialog-a-success-story-for-customer-involvement/), [advanced patterns walkthrough](https://blogs.sw.siemens.com/designcenter/nx-tips-tricks-advanced-patterns/) and [multi-body holes and threads article](https://blogs.sw.siemens.com/designcenter/nx-multi-body-holes-threads/) informed the editing and selection controls. [The Siemens corner example](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-three-bend-corner/) illustrates a more complex sheet-metal case that remains outside the simple adjacent-wall operation.

The [Siemens Curve on Surface example](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-curve-on-surface/) describes projection and geodesic line modes. The [product-interface example](https://blogs.sw.siemens.com/designcenter/nx-tips-tricks-interpart-modeling-2/) and [assembly restructuring example](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-cut-copy-paste-constraints-within-assemblies/) informed reference and constraint handling.

The [Siemens Sketch Navigator walkthrough](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-sketch-navigator/) describes viewing and editing dimensions and relations in context. [Assembly positioning and residual movement](https://blogs.sw.siemens.com/designcenter/nx-how-to-series-building-an-assembly-for-the-first-time/) informed the constrained placement flow. [Design organization](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-design-organization/) discusses reusable sets in the navigator. Feature groups here organize the history and leave dependencies intact. [Synchronous modeling](https://blogs.sw.siemens.com/designcenter/designcenternx-synchronous-modeling/) provides context for edits to imported solids. These sources guide original implementation choices and describe different NX releases.
