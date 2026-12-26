# Product requirements for the first 3D release

The intended operator already knows NX. The priority is to preserve familiar modeling decisions and fast corrections while making the effect of an edit easier to see. The items below are proposed release requirements unless explicitly deferred. They are not a list of implemented commands.

## Reading this release specification

During the holiday hold, [project status](../STATUS.md) identifies what is in each copy. The [validation record](VALIDATION.md) maps the published results to these requirements. Reviewed examples, partial support and release acceptance are distinct.

| Requirement family | Starting point | What remains to check |
| --- | --- | --- |
| U1–U7 | [Continuous Modeling](WORKFLOWS.md) and [operator guide](guides/INTEGRATED.md) | Interaction across the full fixture, repeatable human action counts and comparison with NX |
| P01–P08 | [Datum evidence](M0.md), [direct dimensions](guides/DRIVING.md) and [extraction](guides/EXTRACTION.md) | Non-analytic supports, ambiguous references and limits listed per command |
| A01–A06 | [Placement](guides/MATE-OPTIONS.md), [mirrors](guides/MIRROR-OPTIONS.md) and [seating](guides/SEAT-COMPONENTS.md) | Full assembly cases and separate review of the cross-part extraction prototype |
| X1–X4 | [File contract](EXCHANGE.md) and [runtime](../runtime/README.md) | Repeatability on a clean offline machine, comparable timings and release review |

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
