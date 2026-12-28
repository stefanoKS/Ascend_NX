# Product requirements for the first 3D release

The intended operator already knows NX. The priority is to preserve familiar modeling decisions and fast corrections while making the effect of an edit easier to see. The items below are proposed release requirements unless explicitly deferred. They are not a list of implemented commands.

## Reading this release specification

[Project status](../STATUS.md) identifies what is in each copy. The [validation record](VALIDATION.md) maps the published results to these requirements. Reviewed examples, partial support and release acceptance are distinct.

| Requirement family | Starting point | What remains to check |
| --- | --- | --- |
| U1–U7 | [Continuous Modeling](WORKFLOWS.md) and [operator guide](guides/INTEGRATED.md) | Interaction across the full fixture, repeatable human action counts and comparison with NX |
| P01–P08 | [Datum evidence](M0.md), [direct dimensions](guides/DRIVING.md) and [extraction](guides/EXTRACTION.md) | Non-analytic supports, ambiguous references and limits listed per command |
| A01–A06 | [Placement](guides/MATE-OPTIONS.md), [mirrors](guides/MIRROR-OPTIONS.md) and [seating](guides/SEAT-COMPONENTS.md) | Full assembly cases and separate review of the cross-part extraction prototype |
| X1–X4 | [File contract](EXCHANGE.md) and [runtime](../runtime/README.md) | Repeatability on a clean offline machine, comparable timings and release review |

The [U21 part checks](ACCEPTANCE.md#operator-review-checks) clarify U1–U7 and P01–P08. A visible selection cue must agree with the accepted point after a modifier key or snap change. Earlier dimension editors must yield to drawing. A temporary reference filter must restore the operator’s point filter. A center translation or retrim must not silently reverse a saved curve attachment. [The two-leg example](usability/U21-PATHS.html) exercises open sections with typed dimensions and inferred sheet output.

Check a stationary pointer at fractional scale with the same view, pixel and modifiers for move, press and release. The previewed contact and saved relation must agree. For new signed open walls, show the effect of path order, travel and offset direction before acceptance. Preserve older signed wall geometry across edit and reopen.

## First dependency

Implement the absolute part basis, WCS, Datum CSYS and datum geometry before sketching. Pass T00 in [acceptance](ACCEPTANCE.md). Datum references to faces or curves are added when those supports exist. The [feature register](FEATURES.md) assigns individual checks to stages. The original P and A numbers below are requirement families. Three-digit register IDs identify planning rows within those families.

## One modeling environment

| ID | User capability | Observable requirement |
| --- | --- | --- |
| U1 | Start or open a design | A part, an assembly or a mixed design opens in one workspace. A part can gain components. An assembly can own sketches, sheet bodies, solids and features. New Part and New Assembly are starting presets. |
| U2 | Work in context | Show Displayed Part, Work Part and selected occurrence path. Change the work target from the tree or viewport while preserving the camera and surrounding model. Return to the parent in one action. Warn before editing shared geometry. |
| U3 | Select and inspect | Preselect or select during a command. Filter by component, body, face, edge, curve, point or datum. Offer a choice for overlapping picks, chain/tangent selection, hover highlighting and synchronized tree selection. |
| U4 | Navigate and find commands | Follow the [ribbon layout](RIBBON.md). Modeling, Curve, Surface and Assembly are optional ways to find commands in the same session. Home offers Datum CSYS, Plane, Axis, Point, WCS, Sketch, Extrude, Revolve, Hole, Trim Body, Add Component and Move Component together. Command Finder, shortcuts and selection menus reach the same operations. Keep fit, rotation about a pick, pan, zoom, standard views, clipping section, hide, show, isolate, translucency and layers available. |
| U5 | Execute and recover | Show ordered selection fields, preview, direction reversal, limits, target bodies, Apply, OK, Cancel, undo, redo and actionable errors. Keep useful input after a recoverable failure. Allow keyboard entry and mouse confirmation. |
| U6 | Continue an operation | Start Extrude or Revolve with an existing section or create a section inside it. Finish Sketch fills the active section field and restores the feature preview with prior values. Cancel the nested edit to restore the prior field. A standalone sketch remains independently editable. |
| U7 | Use mixed geometry | Extrude and Revolve each accept appropriate curves, edges and sketches. Preview the valid body type and allow Solid or Sheet where supported. A sheet can immediately trim the solid. Both appear in one ordered Part Navigator history for the Work Part. One selection and undo system covers component edits too. |

## Operator review gates

The [usability reviews](usability/GATES.md) use their own numbering. For example, the U5 review covers windows and navigators, while requirement U5 above covers executing and recovering a command. The links below map the operator's checks to the original requirements. Use the [acceptance cases](ACCEPTANCE.md#operator-review-checks) to reproduce them and [project status](../STATUS.md) for the latest integrated evidence.

| Review | Requirements | What an operator must be able to do |
| --- | --- | --- |
| [U5 · Windows and navigators](usability/U5.html) | U1–U5, P07, A01–A03 | Resize the sidebar and the active command window independently. Keep selection rows, field labels, units and confirmation controls reachable. Change English/Japanese and light/dark from the title bar, including during a command. Preserve entered expressions, user names, geometry, selections and undo history. Store display choices in the local profile. |
| [U5 · History and selection](usability/NAVIGATOR-INTERACTION.md) | U2–U5, P07, A01–A03 | Inspect the Work Part's features, displayed assembly occurrences and component constraints in one view. Use header menus to choose columns, grouping, chronological order and timeline where applicable. Distinguish visibility, current feature and suppression. Identify a constraint's participants and owner before editing. A right-click on empty space, geometry, an occurrence or an active input must offer the applicable actions without accepting the preview. |
| [U6 · Sketch](usability/U6.html) | U3–U6, P02–P03 | Double-click a saved sketch in the tree or graphics area to enter a single editing session. Show the sketch plane, grid, constraint tools, status and Finish/Cancel in context. Offer illustrated Arc, Circle and Rectangle methods. A changed sketch dimension remains a draft until Enter. Invalid input retains the last valid geometry. A nested edit returns to its caller with the other fields intact. |
| [U7 · Curves](usability/U7.html) | U3–U7, P02–P03, P06 | Start Sketch Spline, Spline by Poles and Studio Spline without generated points. Expose the supported endpoint conditions and identify linked points. Show the active curve rule, eligible inputs, selected path, direction and removal actions. Respect the command's supported rules and reject an ambiguous branch. |
| [U7 · Datums on curves](usability/CURVE-INTERACTION.md#datums-on-a-curve) | U3–U5, P01, P06 | Choose an illustrated Point, Axis, Plane or Datum CSYS method and an exact supporting edge. Locate a station by length from either end, a percentage, a parameter or a supported point reference. Show position, units and direction. Preserve the parent reference and signed offset. Explain non-unique projections and undefined orientation before commit. |
| [U8 · Command comparison](usability/U8.html) | U1–U7, P01–P08, A01–A06, X4 | For each [command under review](usability/COMMAND-REVIEW.html), identify its location, individual methods, selection order, left/right click behavior, feedback, valid result and recovery. Record the Siemens source and any unsupported setting, unresolved difference or untested workflow separately. |
| [U9 · History and display](usability/U9.html) | U5, U6 | Make the current feature selectable in time order. Separate jump, suppression and multi-select. Restore a consumed sketch over its result, then hide or edit it. Preserve visibility and history across undo and native reopen. |
| [U10 · Selection](usability/U10.html) | U2, U7, U8 | Tie the graphics rule and selection window to the active row. Use compatible subtypes, ordered picks, direction and explicit stopping rules. Reject unresolved or incomplete selections. Preserve compatible inputs on tab changes. |
| [U11 · Artwork](usability/U11.html) | U3, U5 | Give method, shortcut, intent and option controls original illustrations and usable hit targets at working sizes. Preserve meanings in both supported languages and themes. |
| [U12 · Integrated review](usability/U12.html) | U9–U11 | Map part inputs to actual startup and alternate configurations. Verify source, staged install, interaction, geometry, error paths, saved native state and STEP workflows. Run the robot after the part check. Keep unavailable settings and independent acceptance visible. |
| [U13 · Regions](usability/U13.html) | U9, U10 | Hover, disambiguate and accept a visible profile or a cell. Edit one collection, retain other selections and refuse invalidated side references. |
| [U14 · Stations](usability/U14.html) | U13 | Retain ordered paths spanning supported curve features. Insert, edit and replace a section or guide without losing adjacent selections. |
| [U15 · Face and edge intent](usability/U15.html) | U13, U14 | Pick faces or sheets explicitly when ambiguous. Preserve appropriate growth rules on rims, tangent sets and individual members through edit and reopen. |
| [U16 · Integrated UI](usability/U16.html) | U13–U15 | Compare controls in both languages and themes, preserve keyboard traversal and keep preview overlays clear of pending input. Recheck the timeline and consumed sketches. |
| [U17 · Product and exchange](usability/U17.html) | U16 part trials | Verify mapped mates, repeated definitions, Work Part and reversible edits. Run the robot second. Measure STEP structure and geometry in an independent system. |
| [U18 · Curve members](usability/U18.html) | U13, U14 | Keep the intended member, order and source references when editing a collection. Expose overlapping candidates with local type filters and icons. |
| [U19 · Surface references](usability/U19.html) | U14, U18 | Use the selected original crossing rail. Preserve section seam identity on edit, reorder, cancellation and native reopen. |
| [U20 · Control access](usability/U20.html) | U15, U16 | Make the active row, rule and next valid hit accessible while editing a sheet. Retain language, geometry identity and manually placed dimensions. |
| [U21 · Inferred construction](usability/U21.html) | U13–U20 | Use the visible CSYS, accept a sketch support, choose a tangent side, restore the model view and snap Studio Spline to a center and curve. Resolve open sections as sheets. Preserve explicit rules, reject ambiguous replacements and retain exact references through undo and native reopen. |

The [sketch](usability/SKETCH-INTERACTION.md) and [curve](usability/CURVE-INTERACTION.md) notes document method limits. An exercised example covers its stated inputs. Matching the operator's NX role, monitor layout, interaction cost and full option set still needs direct comparison.

## Capabilities exercised in the same design

These IDs group engineering checks. They do not define ribbon tabs, application modes or an order of operation. A user can interleave any compatible commands while working on the fixture. Only the engineering dependencies constrain the build order.

| ID | Scope | Release behavior |
| --- | --- | --- |
| P01 | Reference geometry | Origin, local coordinate systems, points, axes, planes by face, offset, angle and three points. Named expressions with unit checking, dependencies and cycle detection. |
| P02 | Sketch creation | On a principal plane, datum or planar face. Lines, chained profiles, rectangles, circles, arcs, slots, construction geometry and editable splines. Project edges and intersect geometry with explicit association. |
| P03 | Sketch editing | Trim, extend, offset, mirror, pattern, move and copy. Coincident, point-on-object, horizontal, vertical, parallel, perpendicular, equal, concentric, tangent, symmetric and fixed relations. Driving and reference dimensions for lengths, angles, diameters and radii. Show free, defined, conflicting and redundant states. |
| P04 | Construct solids | Blocks, cylinders, extrude, revolve, Sweep Along Guide and Tube. New body, unite, subtract and intersect. Support numeric, symmetric, through-all and until-selected limits where meaningful. Create multiple solids in one part. |
| P05 | Detail and reuse | Simple, counterbored and countersunk holes, edge blend, chamfer, shell, face taper, split body, trim body, linear and circular patterns, feature and body mirrors, move and copy bodies. |
| P06 | Curves and surfaces | Open profiles, 3D curves, spline through points, intersection and projected curves. Planar bounded sheet, extruded or revolved sheet, ruled surface, through curves, swept sheet, fill, offset, trim, extend, sew, unsew and thicken. Use a sheet to split or trim a solid. Check free edges, orientation and gaps. |
| P07 | Edit existing geometry | Edit parameters from history or the viewport. Reorder independent features, suppress, resume, roll back, rename and repair references. For valid imported bodies, add features, move or offset planar faces, resize simple cylindrical holes and delete a face with healing on supported shapes. Keep the source shape recoverable. |
| P08 | Evaluate and revise | Length, angle, radius, minimum distance, area, volume, centroid and mass with assigned density. Section inspection, validity checks, dependency preview, regenerate only affected geometry and identify the first failing feature. |
| A01 | Structure and reuse | Add existing or new components, insert the same definition multiple times, nest subassemblies, reorder and regroup while preserving global pose. Support replace, relink, make unique, suppress, restore, remove occurrence, set visibility and quantity roll-up. |
| A02 | Constraints | Fix/unfix, Touch, Align, coaxial/concentric, distance, angle, parallel and perpendicular on suitable geometry. Reverse orientation, change offsets, lock rotation, edit or suppress a relation. Show remaining motion and identify redundant or conflicting relations. |
| A03 | Move | Drag a triad, relocate its pivot, translate by vector or point-to-point, rotate around an axis or enter numbers. Choose local, parent or absolute frame. Preview free and constrained movement, move a set as a group, copy while moving, cancel and undo. Never silently drop a constraint. |
| A04 | Mirror | Choose a plane, components or a subassembly and an option per item. Reuse a symmetric part, create a linked opposite hand, or make an independent reflected copy. Preview origin and orientation, list affected constraints and resolve ambiguous references before accepting. |
| A05 | Repeat and inspect | Linear and circular component patterns, editable spacing/count, individual exclusions, show related constraints, isolate, section, mass roll-up, parts list and interference results that distinguish contact from positive overlap. |
| A06 | In-context edits | Editing an occurrence's work part updates its shared definition and all uses. Moving changes occurrence placement. Support explicit associative links to selected external geometry, with dependency checks and a snapshot option. Clearly identify the owner of every new feature or relation. |

## Files, deployment and later scope

| ID | Requirement |
| --- | --- |
| X1 | Native project reopen preserves editable history, shared definitions, constraints and stable references. Provide safe save, Save As, recovery and a self-contained project transfer. |
| X2 | Import and export STEP parts, sheet bodies and structured assemblies with placement, unit, metadata and validation reports. See [the exchange contract](EXCHANGE.md). |
| X3 | Windows x64, offline launch, no paid CAD entitlement, external service or NX dependency. Support ordinary user permissions and a clean install. |
| X4 | Measure interaction costs, reliability and responsiveness using [the acceptance suite](ACCEPTANCE.md). State the exact workloads and evidence for any comparison to NX. |

**After the 3D release.** Drafting is the final planned implementation phase. A modeling sheet body is a surface in 3D. A drawing sheet belongs to drafting. They have different schedules.

Native NX files, Parasolid translation, CAM, simulation, PLM integration, sheet-metal manufacturing, advanced class-A surfacing, routing, full geometric feature recognition and large-enterprise assembly streaming are outside the first 3D commitment. Any expansion needs its own scope and benchmark. No project source license has been selected.
