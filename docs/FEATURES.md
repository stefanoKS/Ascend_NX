# Mechanical CAD feature register

**Implementation status** · The 39 M0 rows passed [G4 verification](M0.md). The [command verification index](COVERAGE.md) tracks test evidence, limitations and open work row by row. The [Excel register](../outputs/01a2a268-b884-78b0-a337-09d3d9ed0a68/CAD-feature-register.xlsx) is the baseline 3 planning snapshot. Read the [delivery plan](../PLAN.md) and [ribbon design](RIBBON.md) before assigning work.

| Stage | Purpose | Items | Matched local entries |
| --- | --- | ---: | ---: |
| M0 | Datum and CSYS first | 39 | 6 |
| M1 | Working fixture | 39 | 19 |
| M2 | Part design and revision | 203 | 128 |
| M3 | Assembly design | 59 | 41 |
| M4 | Offline release and exchange | 5 | 0 |
| Extended | Advanced CAD expansion | 152 | 115 |
| Review | Investigate before committing | 36 | 20 |
| M5 | Drafting last | 23 | 0 |
| Total | All planning items | 556 | 329 |

M0 starts with the absolute basis, WCS and associative datum geometry. Essentials for viewing, saving and testing those references belong to the same first deliverable. M1 through M4 are the planned 3D scope. The Extended rows define four proposed expansion waves after M4. Review identifies specialist domains, ambiguous or legacy entries and format feasibility questions. M5 is the final drafting phase.

## Reading the evidence

**Matched** means we associated one unique control from the installed NX 2406 ribbon metadata with this planning row. The sample comprises the Modeling Home, Curve, Surface and Assemblies definitions, the available groups they reference and directly linked galleries. Shared controls are counted once. Some entries may be hidden, legacy, role-specific or aliases. For example, the same sweep can be reached through more than one tab. Tabs and IDs in this document belong to this project.

The source column points to a Siemens reference for the subject area. It does not certify a command name, a precise local dialog, a license entitlement or the proposed acceptance criterion. Project means an engineering requirement. See [the source key and limitations](NX-SOURCES.md). The register counts work items, not independent features or a percentage of the NX product suite.

## Modeling

| ID | Stage | Group | Operation | Minimum check | NX 2406 entry | Reference |
| --- | --- | --- | --- | --- | --- | --- |
| M130 | M0 | Coordinate systems | Absolute coordinates | The part origin and basis remain fixed after every WCS edit. | — | [CS][CS] |
| M131 | M0 | Coordinate systems | Work coordinate system | Enter a point in local coordinates and check its absolute position. | — | [CS][CS] |
| M132 | M0 | Coordinate systems | Move and rotate WCS | Translate and rotate the input frame without moving existing geometry. | — | [CS][CS] |
| M133 | M0 | Coordinate systems | Align and reset WCS | Align to a datum and return to the absolute frame. | — | [CS][CS] |
| M002 | M0 | Coordinate systems | Datum CSYS | Expose the origin, three axes and three principal planes as stable references. | Matched | [CS][CS] |
| M134 | M0 | Coordinate systems | CSYS by three points | Build a right-handed basis from an origin, X point and XY point. | — | [CS][CS] |
| M135 | M0 | Coordinate systems | CSYS by offset and angles | Compose parent-relative offsets and rotations in the displayed order. | — | [CS][CS] |
| M136 | M0 | Coordinate systems | CSYS by two directions | Reject zero or parallel inputs and preserve the last valid frame. | — | [CS][CS] |
| M137 | M0 | Coordinate systems | CSYS from WCS | Create a snapshot. Subsequent WCS changes leave it fixed. | — | [CS][CS] |
| M138 | M0 | Coordinate systems | Coordinate conversion | Round-trip points and vectors. Translation applies only to points. | — | [CS][CS] |
| M005 | M0 | Construction | Datum point | Enter absolute or relative XYZ. Display the parent and units. | Matched | [RF][RF] |
| M001 | M0 | Construction | Datum axis | Construct from two points or a point and direction. Reject coincident picks. | Matched | [RF][RF] |
| M000 | M0 | Construction | Datum plane | Construct a principal, offset, midplane, angled or three-point plane. | Matched | [RF][RF] |
| M003 | M0 | Construction | Resize datum plane | Resize the displayed patch without changing the infinite support. | Matched | [RF][RF] |
| M008 | M0 | Construction | Datum plane grid | Show spacing in local units and retain the plane origin. | Matched | [RF][RF] |
| M139 | M0 | Construction | Reverse plane normal | Keep a right-handed in-plane basis after a deliberate reversal. | — | [RF][RF] |
| M140 | M0 | Construction | Datum dependencies | Move the parent and rebuild all children. Reject cycles and dangling references. | — | [RF][RF] |
| M141 | M0 | Construction | Datum visibility and selection | Select subreferences in the tree and view. Hiding keeps references alive. | — | [RF][RF] |
| M142 | M0 | Construction | Datum edit and persistence | Preview, cancel, commit, undo, redo and reopen with unchanged IDs. | — | [RF][RF] |
| M010 | M1 | Base features | Extrude | Use an existing or internal section for a solid or sheet. Keep the limits. | Matched | [MD][MD] |
| M011 | M1 | Base features | Revolve | Check a full pin and a partial sheet about a selected datum axis. | Matched | [MD][MD] |
| M012 | M1 | Base features | Hole | Place a through-hole by point and preserve the position on depth edits. | Matched | [MD][MD] |
| M015 | M1 | Boolean and trimming | Trim Body | Use a sheet to trim the actual plate and reverse the retained side. | Matched | [MD][MD] |
| M023 | M1 | Reuse and transformation | Mirror Feature | Drive both plate holes from one expression across the YZ datum. | Matched | [MD][MD] |
| M032 | M1 | History and organization | Update model | Rebuild only affected items and identify the first failed feature. | Matched | [MD][MD] |
| M143 | M2 | Construction | Plane from model geometry | Use a planar face, tangent support or curve-normal plane. Resolve lost supports. | — | [RF][RF] |
| M144 | M2 | Construction | Axis from geometry | Derive an axis from a cylindrical or conical face or plane intersection. | — | [RF][RF] |
| M145 | M2 | Construction | Point on geometry | Snap to center, endpoint, intersection, parameter or distance along a curve. | — | [RF][RF] |
| M006 | M2 | Construction | Point set | Update equal-spacing and count-driven arrays when the guide changes. | Matched | [RF][RF] |
| M146 | M2 | Base features | Counterbore and countersink | Measure seat depth, mouth diameter, angle and pilot size. | — | [MD][MD] |
| M147 | M2 | Base features | Threaded hole | Check size, depth and clearance against the chosen thread series. | — | [MD][MD] |
| M148 | M2 | Base features | Feature limits | Test symmetric, through-all, until-selected and offset end limits. | — | [MD][MD] |
| M056 | M2 | Base features | Block | Build by corner and lengths or opposing corners in a local frame. | Matched | [MD][MD] |
| M057 | M2 | Base features | Cylinder | Validate diameter, height and effective axis with a volume check. | Matched | [MD][MD] |
| M058 | M2 | Base features | Cone | Regenerate from two diameters or an angle including a zero tip. | Matched | [MD][MD] |
| M059 | M2 | Base features | Sphere | Check center, diameter, surface area and volume. | Matched | [MD][MD] |
| M149 | M2 | Sweep and path | Sweep Along Guide | Sweep a closed section along a tangent chain without an unintended twist. | — | [RF][RF] |
| M150 | M2 | Sweep and path | Tube | Measure outside diameter, bore, centerline length and bend clearance. | — | [RF][RF] |
| M013 | M2 | Boolean and trimming | Unite | Join touching compatible volumes and report disjoint targets. | Matched | [MD][MD] |
| M014 | M2 | Boolean and trimming | Subtract | Remove the selected tool volume and support retaining the tool. | Matched | [MD][MD] |
| M016 | M2 | Boolean and trimming | Intersect | Keep only common material. Reject empty intersections cleanly. | Matched | [MD][MD] |
| M081 | M2 | Boolean and trimming | Split Body | Keep both pieces and reconcile their summed volumes. | Matched | [MD][MD] |
| M082 | M2 | Boolean and trimming | Divide Face | Split at the projected boundary without changing volume. | Matched | [MD][MD] |
| M083 | M2 | Boolean and trimming | Delete Body | Remove only the selected body and identify downstream dependencies. | Matched | [MD][MD] |
| M086 | M2 | Boolean and trimming | Offset body or face | Verify signed displacement and detect self-intersection. | Matched | [MD][MD] |
| M087 | M2 | Boolean and trimming | Scale Body | Check the fixed point and cubic volume factor for uniform scale. | Matched | [MD][MD] |
| M017 | M2 | Detail features | Edge Blend | Check constant and variable radii, chain propagation and end stops. | Matched | [MD][MD] |
| M018 | M2 | Detail features | Face Blend | Build a rolling transition between support faces and inspect tangency. | Matched | [MD][MD] |
| M019 | M2 | Detail features | Chamfer | Support symmetric, two-distance and distance-angle definitions. | Matched | [MD][MD] |
| M020 | M2 | Detail features | Draft faces | Keep the neutral section and verify pull direction and taper. | Matched | [MD][MD] |
| M064 | M2 | Detail features | Draft Body | Select parting geometry and verify both sides of the draft. | Matched | [MD][MD] |
| M021 | M2 | Detail features | Shell | Remove a cap and check wall thickness. Reject impossible corners. | Matched | [MD][MD] |
| M065 | M2 | Detail features | Rib | Grow a thin wall from an open profile up to the base body. | Matched | [MD][MD] |
| M066 | M2 | Detail features | Contour Rib | Verify interconnected ribs follow an edited contour. | Matched | [MD][MD] |
| M067 | M2 | Detail features | Thread | Preserve pitch, handedness and runout in symbolic and modeled forms. | Matched | [MD][MD] |
| M068 | M2 | Detail features | Groove | Measure depth, width and placement on a shaft. | Matched | [MD][MD] |
| M069 | M2 | Detail features | Emboss | Raise or recess a profile over a selected face. | Matched | [MD][MD] |
| M151 | M2 | Detail features | Pocket, slot and boss | Verify closed recess, open slot and raised pad sizes on a test block. | — | [MD][MD] |
| M152 | M2 | Detail features | Thin wall extrusion | Control thickness and material side for an open section. | — | [MD][MD] |
| M022 | M2 | Reuse and transformation | Pattern Feature | Edit linear, circular and path spacing, counts and skipped instances. | Matched | [MD][MD] |
| M070 | M2 | Reuse and transformation | Pattern Geometry | Repeat mixed selectable geometry in a chosen frame. | Matched | [MD][MD] |
| M072 | M2 | Reuse and transformation | Pattern Body | Verify repeated solids remain separate until explicitly combined. | Matched | [MD][MD] |
| M073 | M2 | Reuse and transformation | Move Object and copy | Apply a rigid move or copy between two coordinate systems. | Matched | [MD][MD] |
| M074 | M2 | Reuse and transformation | Mirror Face | Reflect a selected set and heal the receiving body. | Matched | [MD][MD] |
| M153 | M2 | Reuse and transformation | Mirror Body | Validate a handed solid by a blind hole and outward normals. | — | [MD][MD] |
| M077 | M2 | Reuse and transformation | Extract Geometry | Link an edge, face, region or body and verify source updates. | Matched | [MD][MD] |
| M029 | M2 | History and organization | Design group | Group features without changing evaluation order. | Matched | [MD][MD] |
| M030 | M2 | History and organization | Edit feature dimensions | Select a dimension in context and update dependents. | Matched | [MD][MD] |
| M031 | M2 | History and organization | Replace feature | Map equivalent outputs and flag ambiguous references. | Matched | [MD][MD] |
| M035 | M2 | History and organization | Suppression by expression | Switch a feature off and on from a Boolean expression. | Matched | [MD][MD] |
| M036 | M2 | History and organization | Assign density | Report the expected mass after a material change. | Matched | [MD][MD] |
| M037 | M2 | History and organization | Remove parameters | Preview lost dependencies before converting a feature to explicit geometry. | Matched | [MD][MD] |
| M038 | M2 | History and organization | Make sketch independent | Detach a copy without altering other consumers. | Matched | [MD][MD] |
| M039 | M2 | History and organization | Repair missing parents | Reselect a lost support and verify surviving dimensions. | Matched | [MD][MD] |
| M040 | M2 | History and organization | Make first feature current | Show the earliest valid state and identify later features. | Matched | [MD][MD] |
| M041 | M2 | History and organization | Previous feature | Move the history cursor back by one feature. | Matched | [MD][MD] |
| M043 | M2 | History and organization | Restore latest state | Return to the fully regenerated model. | Matched | [MD][MD] |
| M044 | M2 | History and organization | Next feature | Advance history by one operation. | Matched | [MD][MD] |
| M092 | M2 | History and organization | Feature appearance | Preserve the feature color across a rebuild. | Matched | [MD][MD] |
| M094 | M2 | History and organization | Edge group | Re-evaluate an edge selection rule when topology changes. | Matched | [MD][MD] |
| M095 | M2 | History and organization | Body group | Keep a named body collection through renaming. | Matched | [MD][MD] |
| M154 | M2 | History and organization | Reorder features | Allow a valid move and reject an order that breaks a dependency. | — | [MD][MD] |
| M155 | M2 | History and organization | Suppress and resume | Report affected children and restore their prior state. | — | [MD][MD] |
| M156 | M2 | History and organization | Parent and child inspection | Trace a selected hole to its sketch, plane and driving expression. | — | [MD][MD] |
| M024 | M2 | Direct editing | Move Face | Translate or rotate a planar face and extend neighboring faces. | Matched | [DM][DM] |
| M025 | M2 | Direct editing | Delete Face | Remove a simple hole or blend and inspect the healed body. | Matched | [DM][DM] |
| M026 | M2 | Direct editing | Replace Face | Extend or trim to a new planar or curved support. | Matched | [DM][DM] |
| M027 | M2 | Direct editing | Offset Region | Move a set of faces along local normals by signed distance. | Matched | [DM][DM] |
| M028 | M2 | Direct editing | Resize Blend | Change radius on a chain and validate tangencies. | Matched | [DM][DM] |
| M099 | M2 | Direct editing | Linear driving dimension | Change the separation of two planar faces on imported geometry. | Matched | [DM][DM] |
| M100 | M2 | Direct editing | Angular driving dimension | Rotate a face to a prescribed angle about a fixed axis. | Matched | [DM][DM] |
| M101 | M2 | Direct editing | Radial driving dimension | Resize an imported cylindrical face using its radius. | Matched | [DM][DM] |
| M106 | M2 | Direct editing | Resize Hole | Change a plain bore from Ø10 to Ø12 without changing depth. | Matched | [DM][DM] |
| M108 | M2 | Direct editing | Copy Face | Copy a local detail to a second position. | Matched | [DM][DM] |
| M111 | M2 | Direct editing | Pattern Face | Add repeated local details with controlled pitch. | Matched | [DM][DM] |
| M113 | M2 | Direct editing | Make coplanar | Move selected planes into coincidence. | Matched | [DM][DM] |
| M114 | M2 | Direct editing | Make coaxial | Align cylinder axes while retaining diameters. | Matched | [DM][DM] |
| M115 | M2 | Direct editing | Make tangent | Check common tangent direction along contact. | Matched | [DM][DM] |
| M116 | M2 | Direct editing | Make symmetric | Maintain equal distances either side of a datum plane. | Matched | [DM][DM] |
| M117 | M2 | Direct editing | Make parallel | Align face normals while retaining intended separation. | Matched | [DM][DM] |
| M118 | M2 | Direct editing | Make perpendicular | Check the final angle is 90 degrees. | Matched | [DM][DM] |
| M119 | M2 | Direct editing | Relate by offset | Keep a driving distance after the reference changes. | Matched | [DM][DM] |
| M120 | M2 | Direct editing | Group related faces | Move a detail set as one direct edit. | Matched | [DM][DM] |
| M075 | M3 | Reuse and transformation | Promote body | Keep the part source intact after an assembly-level modification. | Matched | [MD][MD] |
| M085 | M3 | Reuse and transformation | Assembly Cut | Apply a cut only to specified occurrences and retain original definitions. | Matched | [MD][MD] |
| M007 | Extended | Construction | Point cloud display | Check units, bounds and section sampling on a known scan. | Matched | [RF][RF] |
| M063 | Extended | Detail features | Offset Emboss | Retain intended offsets after support curvature changes. | Matched | [MD][MD] |
| M084 | Extended | Detail features | Emboss Body | Imprint a tool body and validate retained material. | Matched | [MD][MD] |
| M076 | Extended | Reuse and transformation | Isolate geometry | Check retained shapes and dependency changes after isolation. | Matched | [MD][MD] |
| M088 | Extended | Reuse and transformation | User-defined feature | Publish inputs and instantiate an editable feature on a second part. | Matched | [MD][MD] |
| M089 | Extended | Reuse and transformation | Wrap Geometry | Project geometry to a support and inspect seam behavior. | Matched | [MD][MD] |
| M090 | Extended | Reuse and transformation | Tooling Box | Enclose selected bodies with independently editable clearances. | Matched | [MD][MD] |
| M033 | Extended | History and organization | Tolerance browser | Expose recorded tolerances without silently changing geometry. | Matched | [MD][MD] |
| M042 | Extended | History and organization | Next Boolean in history | Advance to the next material operation. | Matched | [MD][MD] |
| M045 | Extended | History and organization | Replay history | Pause and resume without recording new geometry. | Matched | [MD][MD] |
| M091 | Extended | History and organization | Immediate feature color | Preview a local color and restore on cancel. | Matched | [MD][MD] |
| M096 | Extended | Direct editing | Edit cross section | Revise a section and check the resulting local shape. | Matched | [DM][DM] |
| M097 | Extended | Direct editing | Radiate Face | Change the section size relative to a selected axis. | Matched | [DM][DM] |
| M098 | Extended | Direct editing | Pull Face | Extend selected faces along a direction without detaching neighbors. | Matched | [DM][DM] |
| M102 | Extended | Direct editing | Recognize notch blends | Identify transitions correctly on a sample notch. | Matched | [DM][DM] |
| M103 | Extended | Direct editing | Reorder blends | Change rolling order at a corner and inspect the junction. | Matched | [DM][DM] |
| M104 | Extended | Direct editing | Resize chamfer | Edit both setbacks on an imported bevel. | Matched | [DM][DM] |
| M105 | Extended | Direct editing | Recognize chamfers | Distinguish a bevel from a deliberately inclined face. | Matched | [DM][DM] |
| M107 | Extended | Direct editing | Resize pattern | Adjust pitch or count on a recognized repeated set. | Matched | [DM][DM] |
| M109 | Extended | Direct editing | Cut Face | Remove a detail and close the source cavity. | Matched | [DM][DM] |
| M110 | Extended | Direct editing | Paste Face | Reattach copied faces at a target reference. | Matched | [DM][DM] |
| M121 | Extended | Direct editing | Optimize Face | Simplify an imported surface within a declared deviation. | Matched | [DM][DM] |
| M122 | Extended | Direct editing | Replace Blend | Swap the transition and check its boundary. | Matched | [DM][DM] |
| M123 | Extended | Direct editing | Move Edge | Rebuild neighboring faces after an edge displacement. | Matched | [DM][DM] |
| M124 | Extended | Direct editing | Offset Edge | Verify signed offset and corner solutions. | Matched | [DM][DM] |
| M125 | Extended | Direct editing | Adaptive shell | Report local thickness adjustments and failures. | Matched | [DM][DM] |
| M126 | Extended | Direct editing | Shell selected faces | Check the opening, thickness and new walls. | Matched | [DM][DM] |
| M004 | Review | Construction | Print coordinate system | Verify the installed command and intended output against the NX role. | Matched | [RF][RF] |
| M071 | Review | Reuse and transformation | Alternate face pattern entry | Check whether this entry resolves to the main face pattern operation. | Matched | [MD][MD] |
| M034 | Review | History and organization | Renew feature | Confirm the applicable legacy feature and migration behavior. | Matched | [MD][MD] |
| M112 | Review | Direct editing | Legacy face pattern | Verify legacy behavior and decide whether one modern command covers it. | Matched | [DM][DM] |

## Curve

| ID | Stage | Group | Operation | Minimum check | NX 2406 entry | Reference |
| --- | --- | --- | --- | --- | --- | --- |
| C010 | M2 | Basic curves | Associative line | Attach ends to datums. Move one parent and check direction. | Matched | [CV][CV] |
| C011 | M2 | Basic curves | Associative arc and circle | Use center, tangent or three-point input. Check radius. | Matched | [CV][CV] |
| C012 | M2 | Basic curves | Studio Spline | Edit poles or through points with end directions and curvature. | Matched | [CV][CV] |
| C013 | M2 | Basic curves | Text on geometry | Place text along a path and retain the editable string. | Matched | [CV][CV] |
| C014 | M2 | Basic curves | Curve on Surface | Create projected and geodesic curves. Sample distance to the support. | Matched | [CO][CO] |
| C015 | M2 | Basic curves | Helix | Check pitch, turns, taper and handedness along a datum axis. | Matched | [CV][CV] |
| C016 | M2 | Basic curves | General conic | Constrain endpoints and slope and inspect the resulting conic. | Matched | [CV][CV] |
| C017 | M2 | Basic curves | Law Curve | Evaluate parameter-driven XYZ coordinates at known values. | Matched | [CV][CV] |
| C019 | M2 | Basic curves | Fit Curve | Fit ordered points within the requested maximum error. | Matched | [CV][CV] |
| C042 | M2 | Basic curves | Parabola | Check focus and directrix distances on sample points. | Matched | [CV][CV] |
| C043 | M2 | Basic curves | Hyperbola | Check branch and focal distance difference. | Matched | [CV][CV] |
| C049 | M2 | Basic curves | Ellipse | Change center, major axis and minor axis independently. | — | [CV][CV] |
| C050 | M2 | Basic curves | Composite Curve | Link mixed edges and curves with a consistent direction. | — | [CV][CV] |
| C051 | M2 | Basic curves | Extract edge curve | Change a source edge and inspect the linked curve. | — | [CV][CV] |
| C052 | M2 | Basic curves | Point-driven 3D spline | Interpolate a nonplanar point set and reuse it as a sweep path. | — | [CV][CV] |
| C020 | M2 | Derived curves | Project Curve | Compare vector and normal projection onto a curved face. | Matched | [CV][CV] |
| C021 | M2 | Derived curves | Intersection Curve | Intersect two sheets or a plane and a body. Update on edit. | Matched | [CV][CV] |
| C022 | M2 | Derived curves | Shadow Curve | Extract the visible outline for a chosen direction. | Matched | [CV][CV] |
| C023 | M2 | Derived curves | Offset Curve | Check signed planar offsets and trimmed corners. | Matched | [CV][CV] |
| C024 | M2 | Derived curves | Offset Curve in Face | Keep the result on its support through a direction reversal. | Matched | [CV][CV] |
| C025 | M2 | Derived curves | Bridge Curve | Test positional, tangent and curvature matching at both ends. | Matched | [CV][CV] |
| C026 | M2 | Derived curves | Circular Blend Curve | Join two curves tangentially at a given radius. | Matched | [CV][CV] |
| C028 | M2 | Derived curves | Combined Projection | Generate a spatial curve from two projected profiles. | Matched | [CV][CV] |
| C030 | M2 | Derived curves | Isoparametric curve | Extract a constant U or V curve from a spline face. | Matched | [CV][CV] |
| C032 | M2 | Derived curves | Section Curve | Extract sections on equally spaced datum planes. | Matched | [CV][CV] |
| C035 | M2 | Derived curves | Mirror Curve | Preserve mirrored distance after a source edit. | Matched | [CV][CV] |
| C036 | M2 | Derived curves | Offset 3D Curve | Control the offset frame along a nonplanar path. | Matched | [CV][CV] |
| C037 | M2 | Derived curves | Scale Curve | Check the scale center and resulting length. | Matched | [CV][CV] |
| C038 | M2 | Edit and repair | Trim and extend curves | Retain the picked branch at a multi-intersection boundary. | Matched | [ID][ID] |
| C039 | M2 | Edit and repair | Edit arc length | Hold one end fixed and meet a target length. | Matched | [ID][ID] |
| C040 | M2 | Edit and repair | Edit curve parameters | Revisit dimensions while keeping downstream references. | Matched | [ID][ID] |
| C041 | M2 | Edit and repair | Smooth curve chain | Remove tangent discontinuities within tolerance. | Matched | [ID][ID] |
| C044 | M2 | Edit and repair | Divide Curve | Split by point, count or parameter and preserve total length. | Matched | [ID][ID] |
| C046 | M2 | Edit and repair | Smooth Spline | Reduce curvature spikes while preserving constrained ends. | Matched | [ID][ID] |
| C047 | M2 | Edit and repair | Simplify Curve | Reduce segment count within a deviation budget. | Matched | [ID][ID] |
| C053 | M2 | Edit and repair | Join curves | Close a permitted gap and reject a discontinuous chain. | — | [ID][ID] |
| C054 | M2 | Edit and repair | Reverse direction | Verify the sweep start follows the reversed path. | — | [ID][ID] |
| C055 | M2 | Edit and repair | Extend by tangent or curvature | Measure continuity across the extension joint. | — | [ID][ID] |
| C056 | M2 | Edit and repair | Rebuild spline | Change degree and control count with an error report. | — | [ID][ID] |
| C057 | M2 | Edit and repair | Curve length and parameter | Evaluate position, tangent and distance along a guide. | — | [ID][ID] |
| C018 | Extended | Basic curves | Spine Curve | Change a controlling section and verify the derived path. | Matched | [CV][CV] |
| C027 | Extended | Derived curves | Blend Curve on Surface | Preserve the contact conditions and surface membership. | Matched | [CV][CV] |
| C029 | Extended | Derived curves | Wrap and unwrap curve | Round-trip a line on a cylinder and measure length. | Matched | [CV][CV] |
| C031 | Extended | Derived curves | Isocline curve | Sample the specified slope against the reference vector. | Matched | [CV][CV] |
| C034 | Extended | Derived curves | Revolved outline | Check outer envelope relative to the axis. | Matched | [CV][CV] |
| C045 | Extended | Edit and repair | Shape by template | Use a control profile and check maximum deviation. | Matched | [ID][ID] |
| C048 | Extended | Edit and repair | Optimize Curve | Report degree, number of poles and deviation before and after. | Matched | [ID][ID] |
| C033 | Review | Derived curves | Virtual curve | Confirm dependency and output type on the reference installation. | Matched | [CV][CV] |

## Surface

| ID | Stage | Group | Operation | Minimum check | NX 2406 entry | Reference |
| --- | --- | --- | --- | --- | --- | --- |
| S011 | M2 | Sweeps and sections | Swept | Build from ordered sections and guides. Check alignment and twist. | Matched | [SW][SW] |
| S031 | M2 | Sweeps and sections | Sweep Along Guide | Use the same operation as Modeling. Test an open ribbon section. | Matched | [SW][SW] |
| S034 | M2 | Sweeps and sections | Tube from path | Reuse the Modeling tube with an edited centerline. | Matched | [SW][SW] |
| S012 | M2 | Sweeps and sections | Through Curves | Align section starts and directions. Check intermediate profiles. | Matched | [SW][SW] |
| S013 | M2 | Sweeps and sections | Through Curve Mesh | Check both curve families and reject inconsistent crossings. | Matched | [SW][SW] |
| S036 | M2 | Sweeps and sections | Ruled Surface | Check straight generators between paired curves. | Matched | [SW][SW] |
| S037 | M2 | Sweeps and sections | N-sided Surface | Close a multi-edge opening and inspect all seams. | Matched | [SW][SW] |
| S043 | M2 | Surface creation | Through Points | Interpolate a rectangular point grid within tolerance. | Matched | [SF][SF] |
| S044 | M2 | Surface creation | From Poles | Move a pole and inspect the supported region of change. | Matched | [SF][SF] |
| S045 | M2 | Surface creation | Fill Hole | Restore a missing face and check the free-edge count. | Matched | [SF][SF] |
| S046 | M2 | Surface creation | Bounded Plane | Build a planar patch with outer and inner loops. | Matched | [SF][SF] |
| S047 | M2 | Surface creation | Patch Openings | Close selected openings and leave the others untouched. | Matched | [SF][SF] |
| S048 | M2 | Surface creation | Four-point surface | Interpolate corner points and verify edge directions. | Matched | [SF][SF] |
| S049 | M2 | Surface creation | Sheet from faces | Extract selected faces as a linked sheet with shared edges. | Matched | [SF][SF] |
| S086 | M2 | Surface creation | Extruded sheet | Use the shared Extrude command with open and closed profiles. | — | [SF][SF] |
| S087 | M2 | Surface creation | Revolved sheet | Use the shared Revolve command and inspect seam orientation. | — | [SF][SF] |
| S040 | M2 | Transitions | Bridge Surface | Connect two sheet edges with adjustable tangent influence. | Matched | [ID][ID] |
| S041 | M2 | Transitions | Blend Corner | Resolve a junction of three blends without open seams. | Matched | [ID][ID] |
| S088 | M2 | Transitions | Continuity constraints | Measure G0 gap, G1 normal angle and G2 curvature difference. | — | [ID][ID] |
| S016 | M2 | Offsets and extensions | Offset Surface | Measure normal distance and identify local foldover. | Matched | [SF][SF] |
| S017 | M2 | Offsets and extensions | Thicken | Create material on one or both sides and check thickness. | Matched | [SF][SF] |
| S055 | M2 | Offsets and extensions | Extend Surface | Verify natural and tangent extension behavior. | Matched | [SF][SF] |
| S021 | M2 | Trim and join | Trim Sheet | Pick a retained region using a projected loop or intersecting sheet. | Matched | [SW][SW] |
| S022 | M2 | Trim and join | Extend Sheet | Advance selected boundaries to a specified limit. | Matched | [SW][SW] |
| S023 | M2 | Trim and join | Trim and Extend | Close a gap between sheets and check both retained sides. | Matched | [SW][SW] |
| S024 | M2 | Trim and join | Sew | Close six faces into a valid solid and report unclosed seams. | Matched | [SW][SW] |
| S065 | M2 | Trim and join | Untrim | Recover the underlying surface within its natural bounds. | Matched | [SW][SW] |
| S066 | M2 | Trim and join | Delete Edge | Remove a redundant boundary without opening a closed shell. | Matched | [SW][SW] |
| S068 | M2 | Trim and join | Patch | Replace damaged topology and reconnect adjoining edges. | Matched | [SW][SW] |
| S069 | M2 | Trim and join | Unsew | Separate selected faces into independently editable sheets. | Matched | [SW][SW] |
| S025 | M2 | Shape controls | Edit surface poles | Move one control point and restore it through undo. | Matched | [ID][ID] |
| S027 | M2 | Shape controls | Match Edge | Match position and tangency and inspect residuals. | Matched | [ID][ID] |
| S074 | M2 | Shape controls | Heal Surface | Show change in gaps, tolerances and invalid edges. | Matched | [ID][ID] |
| S075 | M2 | Shape controls | Reverse Normal | Invert orientation and confirm the new offset direction. | Matched | [ID][ID] |
| S076 | M2 | Shape controls | Change UV direction | Swap or reverse parameters while preserving surface location. | Matched | [ID][ID] |
| S030 | Extended | Sweeps and sections | Styled Sweep | Vary guide influence and match the neighboring boundary. | Matched | [MX][MX] |
| S032 | Extended | Sweeps and sections | Variational Sweep | Drive a section dimension along the spine and check three stations. | Matched | [VS][VS] |
| S033 | Extended | Sweeps and sections | Section Surface | Generate controlled cross sections between boundary curves. | Matched | [SW][SW] |
| S035 | Extended | Sweeps and sections | Swept Volume | Validate the envelope of a moving solid against a simple analytic path. | Matched | [SW][SW] |
| S018 | Extended | Sweeps and sections | Studio Surface | Edit a multi-section patch and retain continuity to supports. | Matched | [SW][SW] |
| S050 | Extended | Surface creation | Ribbon Surface | Create a narrow strip with controlled width and orientation. | Matched | [SF][SF] |
| S051 | Extended | Surface creation | Rapid surfacing | Fit patches to a scan and display residual distances. | Matched | [SF][SF] |
| S052 | Extended | Surface creation | Fit Surface | Measure maximum error to a point set. | Matched | [SF][SF] |
| S038 | Extended | Transitions | Advanced face blend | Vary section shape and inspect curvature on both supports. | Matched | [ID][ID] |
| S039 | Extended | Transitions | Styled Blend | Check the prescribed highlight flow across a transition. | Matched | [ID][ID] |
| S042 | Extended | Transitions | Styled Corner | Edit boundary shape and verify continuity around the corner. | Matched | [ID][ID] |
| S019 | Extended | Offsets and extensions | Law Extension | Vary extension length along the boundary by a function. | Matched | [SF][SF] |
| S053 | Extended | Offsets and extensions | Variable offset surface | Check offset values at prescribed stations. | Matched | [SF][SF] |
| S054 | Extended | Offsets and extensions | Variable offset face | Preserve connections to adjacent faces after variation. | Matched | [SF][SF] |
| S056 | Extended | Offsets and extensions | Surface flange | Control angle, length and continuity from the base edge. | Matched | [SF][SF] |
| S057 | Extended | Offsets and extensions | Mid Surface | Recover the middle of a constant-thickness wall. | Matched | [SF][SF] |
| S058 | Extended | Offsets and extensions | User-defined mid surface | Select paired faces and override their separation. | Matched | [SF][SF] |
| S060 | Extended | Offsets and extensions | Bisector Surface | Check equal spacing between supported faces. | Matched | [SF][SF] |
| S064 | Extended | Trim and join | Snip Surface | Remove a bounded portion while preserving nearby trims. | Matched | [SW][SW] |
| S070 | Extended | Trim and join | Quilt | Join a patch network and isolate remaining gaps. | Matched | [SW][SW] |
| S026 | Extended | Shape controls | Interactive forming | Deform a bounded region while fixing protected edges. | Matched | [ID][ID] |
| S028 | Extended | Shape controls | Edge Symmetry | Reflect a patch across a datum and check seam smoothness. | Matched | [ID][ID] |
| S029 | Extended | Shape controls | Subdivision shape | Edit a control cage and convert to a checked boundary model. | Matched | [ID][ID] |
| S071 | Extended | Shape controls | Overcrown | Measure controlled shape change relative to the nominal patch. | Matched | [ID][ID] |
| S072 | Extended | Shape controls | Global deformation | Bend the selected shape while preserving fixed points. | Matched | [ID][ID] |
| S073 | Extended | Shape controls | Flattening and forming | Report stretch during flattening and compare the formed result. | Matched | [ID][ID] |
| S077 | Extended | Shape controls | Enlarge Surface | Increase the parameter domain without shifting the retained area. | Matched | [ID][ID] |
| S078 | Extended | Shape controls | Untrim and extend | Preserve the intended boundaries while extending the base surface. | Matched | [ID][ID] |
| S079 | Extended | Shape controls | Edit boundary | Change one surface boundary and verify trim loops. | Matched | [ID][ID] |
| S080 | Extended | Shape controls | Change edge | Replace an edge curve and verify local surface fit. | Matched | [ID][ID] |
| S081 | Extended | Shape controls | Split into patches | Preserve combined shape and identify new seams. | Matched | [ID][ID] |
| S082 | Extended | Shape controls | Regularize poles | Improve control-net spacing within a deviation limit. | Matched | [ID][ID] |
| S083 | Extended | Shape controls | Refit Face | Reduce pole count and check residual error. | Matched | [ID][ID] |
| S084 | Extended | Shape controls | Change degree | Raise the degree without shape change. Bound reduction error. | Matched | [ID][ID] |
| S085 | Extended | Shape controls | Change stiffness | Vary local shape response while holding selected boundaries. | Matched | [ID][ID] |
| S059 | Review | Offsets and extensions | Legacy mid surface | Determine whether old results require a distinct migration. | Matched | [SF][SF] |
| S020 | Review | Trim and join | Combine surfaces | Confirm the intended sheet combination and associativity. | Matched | [SW][SW] |
| S062 | Review | Trim and join | Alternate trim and extend | Compare its options to the standard operation before merging. | Matched | [SW][SW] |

## Assembly

| ID | Stage | Group | Operation | Minimum check | NX 2406 entry | Reference |
| --- | --- | --- | --- | --- | --- | --- |
| A000 | M1 | Structure | Create assembly | A new part can own children and local geometry in one model. | Matched | [AS][AS] |
| A002 | M1 | Structure | Add Component | Use a saved part twice with independent placements. | Matched | [AS][AS] |
| A003 | M1 | Structure | New component in place | Create Plate in Guide with one occurrence and one definition. | Matched | [AS][AS] |
| A042 | M1 | Structure | Work on displayed assembly | Restore the root edit target without changing the camera. | Matched | [AS][AS] |
| A096 | M1 | Structure | Make Work Part | Edit one definition in context and update both uses. | — | [AS][AS] |
| A006 | M1 | Constraints | Fix and unfix | Fix the plate. Unfix it and recover six unconstrained freedoms. | Matched | [AC][AC] |
| A008 | M1 | Constraints | Touch | Seat a pin shoulder on the plate while preserving spin. | Matched | [AC][AC] |
| A009 | M1 | Constraints | Align | Match oriented planes and test reversal. | Matched | [AC][AC] |
| A012 | M1 | Constraints | Concentric or coaxial | With coaxial axes alone retain spin and axial translation. | Matched | [AC][AC] |
| A013 | M1 | Constraints | Rotation lock | Remove the remaining seated-pin spin and restore it on unlock. | Matched | [AC][AC] |
| A019 | M1 | Constraints | Move Component | Drag, enter a vector, rotate about a pivot and honor existing mates. | Matched | [AC][AC] |
| A025 | M1 | Constraints | Show degrees of freedom | Verify six, two, one and zero freedoms on the test pin. | Matched | [AC][AC] |
| A031 | M1 | Reuse and variants | Mirror Assembly | Reuse the symmetric pin and align it with the mirrored bore. | Matched | [AS][AS] |
| A004 | M3 | Structure | New parent | Regroup selected children without changing their world poses. | Matched | [AS][AS] |
| A097 | M3 | Structure | Make Displayed Part | Change the displayed root and return to the prior context. | — | [AS][AS] |
| A098 | M3 | Structure | Remove occurrence | Keep the shared definition and remaining uses intact. | — | [AS][AS] |
| A099 | M3 | Structure | Reparent between assemblies | Remap constraints or show unresolved pairs before commit. | — | [AS][AS] |
| A007 | M3 | Constraints | Auto Align | Propose matching geometry and let the operator reverse orientation. | Matched | [AC][AC] |
| A010 | M3 | Constraints | Parallel | Keep normals parallel with the permitted translation. | Matched | [AC][AC] |
| A011 | M3 | Constraints | Perpendicular | Maintain a right angle between suitable references. | Matched | [AC][AC] |
| A014 | M3 | Constraints | Distance | Drive a signed spacing and reject a contradiction. | Matched | [AC][AC] |
| A015 | M3 | Constraints | Angle | Change the angle through a quadrant without flipping the solution. | Matched | [AC][AC] |
| A016 | M3 | Constraints | Bond | Move two bodies together while preserving their relative pose. | Matched | [AC][AC] |
| A017 | M3 | Constraints | Center | Keep a slider centered as the slot width changes. | Matched | [AC][AC] |
| A021 | M3 | Constraints | Edit assembly constraints | Edit, suppress, resume and delete relations without stale solver state. | Matched | [AC][AC] |
| A026 | M3 | Constraints | Show related constraints | Filter by occurrence and highlight both references. | Matched | [AC][AC] |
| A027 | M3 | Constraints | Remember constraints | Reuse valid placement references and identify missing targets. | Matched | [AC][AC] |
| A100 | M3 | Constraints | Constraint diagnostics | Identify redundant or conflicting relations and keep the last valid pose. | — | [AC][AC] |
| A101 | M3 | Constraints | Move by points or CSYS | Verify the new pose in local, parent and absolute coordinates. | — | [AC][AC] |
| A102 | M3 | Constraints | Move or copy a group | Preserve internal transforms and create independently placeable copies. | — | [AC][AC] |
| A024 | M3 | Reuse and variants | Arrangements | Switch positions and suppression states and restore the first arrangement. | Matched | [AS][AS] |
| A030 | M3 | Reuse and variants | Component Pattern | Change count, pitch, circular angle and excluded instances. | Matched | [AS][AS] |
| A032 | M3 | Reuse and variants | Make Unique | Edit only the new definition and keep the original unchanged. | Matched | [AS][AS] |
| A034 | M3 | Reuse and variants | Replace Component | Reuse matched references and offer repair for unmapped mates. | Matched | [AS][AS] |
| A036 | M3 | Reuse and variants | Component array | Verify repeated instances share a definition. | Matched | [AS][AS] |
| A037 | M3 | Reuse and variants | Edit array properties | Modify spacing and keep individual exclusions. | Matched | [AS][AS] |
| A038 | M3 | Reuse and variants | Reflect component | Produce an opposite hand. Check the blind hole and a proper rotation. | Matched | [AS][AS] |
| A039 | M3 | Reuse and variants | Edit suppression rule | Drive suppression through an expression or arrangement. | Matched | [AS][AS] |
| A040 | M3 | Reuse and variants | Suppress component | Remove from solve and default export but keep its definition. | Matched | [AS][AS] |
| A041 | M3 | Reuse and variants | Unsuppress component | Rebuild dependencies and restore placement. | Matched | [AS][AS] |
| A103 | M3 | Reuse and variants | Linked and independent hands | Change the master. Only the linked opposite hand follows. | — | [AS][AS] |
| A104 | M3 | Reuse and variants | Mirror subassembly | Check nested placements and resolve ambiguous constraints. | — | [AS][AS] |
| A043 | M3 | Context and loading | Manage reference sets | Store named geometry subsets without duplicating parts. | Matched | [AS][AS] |
| A045 | M3 | Context and loading | Isolate components | Hide the rest temporarily and restore prior visibility. | Matched | [AS][AS] |
| A046 | M3 | Context and loading | Assign reference set | Change only the selected occurrence representation. | Matched | [AS][AS] |
| A047 | M3 | Context and loading | Find component | Locate a repeated part by name, attribute and path. | Matched | [AS][AS] |
| A048 | M3 | Context and loading | Hide in view | Leave other named views unchanged. | Matched | [AS][AS] |
| A049 | M3 | Context and loading | Show in view | Restore the selected occurrence in the current view. | Matched | [AS][AS] |
| A105 | M3 | Context and loading | Load and unload components | Resolve references on demand and flag incomplete analyses. | — | [AS][AS] |
| A106 | M3 | Context and loading | Parts list and quantities | Count two pins and one of each handed stop in the full fixture. | — | [AS][AS] |
| A055 | M3 | Interpart design | Geometry linker | Associate geometry between parts in the correct local frame. | Matched | [IP][IP] |
| A056 | M3 | Interpart design | Association manager | Inspect parent sources, update state and broken links. | Matched | [IP][IP] |
| A057 | M3 | Interpart design | Interface linker | Consume published inputs instead of arbitrary topology. | Matched | [IP][IP] |
| A058 | M3 | Interpart design | Product interface | Publish a named datum and dimension to a dependent part. | Matched | [IP][IP] |
| A062 | M3 | Interpart design | Relink | Substitute a missing parent with an explicit verification step. | Matched | [IP][IP] |
| A064 | M3 | Interpart design | Synchronize links | Propagate one change through multiple affected components. | Matched | [IP][IP] |
| A069 | M3 | Clearance and review | New clearance study | Define components, tolerances and exclusions for a repeatable study. | Matched | [AS][AS] |
| A070 | M3 | Clearance and review | Manage clearance studies | Rename a study and retain its results. | Matched | [AS][AS] |
| A071 | M3 | Clearance and review | Interference and clearance | Distinguish contact, penetration and positive minimum distance. | Matched | [AS][AS] |
| A072 | M3 | Clearance and review | Report interference pairs | List both paths and measured interference or distance. | Matched | [AS][AS] |
| A076 | M3 | Clearance and review | Export clearance report | Verify exported rows, units and occurrence paths. | Matched | [AS][AS] |
| A078 | M3 | Clearance and review | Study summary | Reconcile total pairs against excluded and tested pairs. | Matched | [AS][AS] |
| A001 | Extended | Structure | Insert product | Import a nested product while preserving repeated definitions. | Matched | [AS][AS] |
| A028 | Extended | Structure | Shape component | Create an editable lightweight shape placeholder. | Matched | [AS][AS] |
| A029 | Extended | Structure | Placeholder component | Replace a provisional item and retain its assembly position. | Matched | [AS][AS] |
| A018 | Extended | Constraints | Fit constraint | Verify the selected fit follows a size edit on the reference part. | Matched | [AC][AC] |
| A023 | Extended | Constraints | Relation search settings | Restrict suggested pair types and report tolerance. | Matched | [AC][AC] |
| A033 | Extended | Reuse and variants | Part family update | Change a table-driven member and validate references. | Matched | [AS][AS] |
| A035 | Extended | Reuse and variants | Deformable component | Show two lengths of a spring without modifying its nominal part. | Matched | [AS][AS] |
| A044 | Extended | Context and loading | Compare assembly trees | Highlight added, removed and repositioned occurrences. | Matched | [AS][AS] |
| A050 | Extended | Context and loading | Add context | Add neighboring parts to a stored working subset. | Matched | [AS][AS] |
| A051 | Extended | Context and loading | Isolate in another view | Open an optional inspection view while retaining shared edits. | Matched | [AS][AS] |
| A052 | Extended | Context and loading | Save context | Save selected components, view and display state. | Matched | [AS][AS] |
| A053 | Extended | Context and loading | Restore context | Resolve stored paths and report absent items. | Matched | [AS][AS] |
| A059 | Extended | Interpart design | Interpart navigator | Show cross-part dependents with complete occurrence paths. | Matched | [IP][IP] |
| A060 | Extended | Interpart design | Dependency graph | Trace downstream changes and reject cyclic references. | Matched | [IP][IP] |
| A061 | Extended | Interpart design | Load link data | Resolve unloaded parents without applying a duplicate transform. | Matched | [IP][IP] |
| A063 | Extended | Interpart design | Link 3D annotations | Update linked annotations and flag detached references. | Matched | [IP][IP] |
| A065 | Extended | Large models | Simplify assembly | Remove selected details and record the representation's source revision. | Matched | [AS][AS] |
| A066 | Extended | Large models | Wrapped envelope | Check that the envelope encloses selected parts. | Matched | [AS][AS] |
| A067 | Extended | Large models | Exterior representation | Remove internal detail and retain external surfaces. | Matched | [AS][AS] |
| A068 | Extended | Large models | Manage representations | Switch levels of detail without changing occurrence identity. | Matched | [AS][AS] |
| A073 | Extended | Clearance and review | Clearance connection lines | Draw the closest point pair in world coordinates. | Matched | [AS][AS] |
| A074 | Extended | Clearance and review | Store review context | Preserve camera and pair filters with the result. | Matched | [AS][AS] |
| A075 | Extended | Clearance and review | Restore review context | Return to the saved pair after model reload. | Matched | [AS][AS] |
| A077 | Extended | Clearance and review | Bookmark a clash | Navigate back to a chosen conflicting pair. | Matched | [AS][AS] |
| A091 | Extended | Clearance and review | Select clearance study | Switch studies without mixing results. | Matched | [AS][AS] |
| A092 | Extended | Clearance and review | Study properties | Edit tolerance and mark prior measurements stale. | Matched | [AS][AS] |
| A093 | Extended | Clearance and review | Batch clearance | Reproduce the interactive results in a batch run. | Matched | [AS][AS] |
| A094 | Extended | Clearance and review | Delete clearance study | Preserve all part data after removing a study. | Matched | [AS][AS] |
| A095 | Extended | Clearance and review | Duplicate clearance study | Adjust the copy without affecting the original. | Matched | [AS][AS] |
| A081 | Extended | Motion and sequence | Exploded views | Store offsets separately and restore the solved configuration. | Matched | [AS][AS] |
| A082 | Extended | Motion and sequence | Assembly sequence | Step through assembly operations without changing design placement. | Matched | [AS][AS] |
| A083 | Extended | Motion and sequence | Rule-based assembly | Regenerate a small variant from documented placement rules. | Matched | [AS][AS] |
| A084 | Extended | Motion and sequence | Hinge joint | Retain one rotation around a selected axis. | Matched | [AS][AS] |
| A085 | Extended | Motion and sequence | Slider joint | Retain only axial translation. | Matched | [AS][AS] |
| A086 | Extended | Motion and sequence | Cylindrical joint | Verify axial translation and rotation are independent. | Matched | [AS][AS] |
| A087 | Extended | Motion and sequence | Ball joint | Hold the center while allowing three rotations. | Matched | [AS][AS] |
| A088 | Extended | Motion and sequence | Gear coupler | Check a known angular ratio and sense. | Matched | [AS][AS] |
| A089 | Extended | Motion and sequence | Rack and pinion | Relate angle to travel using the selected pitch radius. | Matched | [AS][AS] |
| A090 | Extended | Motion and sequence | Cable coupler | Check the travel ratio and conserved length. | Matched | [AS][AS] |
| A005 | Review | Structure | Digital mock-up workset | Check whether local operations can replace the managed workset. | Matched | [AS][AS] |
| A020 | Review | Constraints | Alternate motion tool | Compare picking, manipulation and constraints with Move Component. | Matched | [AC][AC] |
| A022 | Review | Constraints | Component labeling | Verify the reference command and the expected annotation scope. | Matched | [AC][AC] |
| A054 | Review | Context and loading | Component outline | Determine which representation is produced and where it is used. | Matched | [AS][AS] |
| A079 | Review | Clearance and review | Refresh review graphics | Verify the intended display behavior with a reference study. | Matched | [AS][AS] |
| A080 | Review | Clearance and review | Reset study review flags | Confirm the effect on review markers and saved results. | Matched | [AS][AS] |

## Home

| ID | Stage | Group | Operation | Minimum check | NX 2406 entry | Reference |
| --- | --- | --- | --- | --- | --- | --- |
| H001 | M0 | Shared session | Command Finder | Find Datum CSYS by name or alias and start the shared operation. | — | Project |
| H002 | M0 | Shared session | Part Navigator | Select a datum subobject and highlight the same reference in the view. | — | Project |
| H003 | M0 | Shared session | Intent selection | Distinguish points, directions, axes, planes and coordinate frames. | — | Project |
| H004 | M0 | Shared session | Quick pick | Choose one of several overlapping datums without changing the view. | — | Project |
| H005 | M0 | Shared session | Preview and confirmation | Apply commits once, OK closes and Cancel discards the active preview. | — | Project |
| H006 | M0 | Shared session | Undo and redo | Undo edits in order across ribbon tabs and restore the same IDs. | — | Project |
| H007 | M0 | Shared session | Ribbon continuity | Browse four tabs during a datum edit without losing inputs, owner or view. | — | Project |
| H008 | M0 | Shared session | Units and expressions | Convert one inch to 25.4 mm. Reject invalid dimensions and cycles. | — | Project |
| H009 | M1 | Shared session | Selection rules | Select single, tangent, connected or feature-derived curves. | — | Project |
| H010 | M1 | Shared session | Assembly Navigator | Highlight one complete occurrence path and its current work status. | — | Project |
| H011 | M2 | Shared session | Context shortcuts | Run a compatible command from a selection or keyboard shortcut. | — | Project |
| H012 | M2 | Shared session | Favorites and customization | Save chosen shortcuts without changing model content. | — | Project |
| H013 | M2 | Shared session | Feature properties | Edit name, visibility and attributes without changing identity. | — | Project |

## Sketch

| ID | Stage | Group | Operation | Minimum check | NX 2406 entry | Reference |
| --- | --- | --- | --- | --- | --- | --- |
| K001 | M1 | Sketch placement | Create Sketch | Choose a principal plane, associative datum or planar face. | Matched | [SK][SK] |
| K002 | M1 | Sketch placement | Section inside a feature | Return to the calling feature with its input values intact. | — | [SK][SK] |
| K003 | M1 | Sketch placement | Sketch orientation | Set origin, horizontal reference and normal from the selected CSYS. | — | [SK][SK] |
| K004 | M1 | Sketch placement | Finish or cancel | Commit a standalone sketch or return control to its caller. | — | [SK][SK] |
| K008 | M1 | Draw and modify | Profile and line | Chain segments with inferred coincidences and close the loop. | — | [MD][MD] |
| K009 | M1 | Draw and modify | Rectangle | Support two corners, center and oriented rectangle methods. | — | [MD][MD] |
| K010 | M1 | Draw and modify | Circle | Drive radius or diameter and retain the center. | — | [MD][MD] |
| K011 | M1 | Draw and modify | Arc | Use three points, center or tangent continuation. | — | [MD][MD] |
| K014 | M1 | Draw and modify | Point and construction geometry | Locate a hole without contributing a solid boundary. | — | [MD][MD] |
| K024 | M1 | Constraints and dimensions | Coincident and point on curve | Drag an endpoint while preserving its attachment. | — | [SN][SN] |
| K025 | M1 | Constraints and dimensions | Horizontal and vertical | Use sketch axes on an inclined plane. | — | [SN][SN] |
| K031 | M1 | Constraints and dimensions | Fix and release | Inspect freedom before and after fixing geometry. | — | [SN][SN] |
| K032 | M1 | Constraints and dimensions | Driving dimensions | Set lengths, distances, angles, diameters and radii. | — | [SN][SN] |
| K005 | M2 | Sketch placement | Reattach Sketch | Map to another plane and preserve intended orientation and dimensions. | — | [SK][SK] |
| K006 | M2 | Sketch placement | Project geometry | Retain source links or deliberately copy a nonassociative reference. | — | [SK][SK] |
| K007 | M2 | Sketch placement | Intersection geometry | Update the trace of an edited body on the sketch plane. | — | [SK][SK] |
| K012 | M2 | Draw and modify | Ellipse and conic | Edit axis lengths and defining parameters. | — | [MD][MD] |
| K013 | M2 | Draw and modify | Sketch spline | Change a pole and maintain specified endpoint tangents. | — | [MD][MD] |
| K015 | M2 | Draw and modify | Slot | Retain tangent ends and a common width after edits. | — | [MD][MD] |
| K016 | M2 | Draw and modify | Polygon | Maintain regularity while changing side count. | — | [MD][MD] |
| K017 | M2 | Draw and modify | Sketch fillet and chamfer | Trim the parent curves and preserve driving dimensions. | — | [MD][MD] |
| K018 | M2 | Draw and modify | Quick Trim | Trim through a crossing and retain surviving constraints. | — | [MD][MD] |
| K019 | M2 | Draw and modify | Extend and split | Extend to a boundary then split at a chosen point. | — | [MD][MD] |
| K020 | M2 | Draw and modify | Offset profile | Offset a closed section and inspect corners. | — | [MD][MD] |
| K021 | M2 | Draw and modify | Mirror sketch geometry | Change the original and check symmetric positions. | — | [MD][MD] |
| K022 | M2 | Draw and modify | Pattern sketch geometry | Edit linear or circular pitch and instance count. | — | [MD][MD] |
| K023 | M2 | Draw and modify | Move, rotate and copy | Transform a selection in plane without unintended fixed relations. | — | [MD][MD] |
| K026 | M2 | Constraints and dimensions | Parallel and perpendicular | Check relation residuals after a driving edit. | — | [SN][SN] |
| K027 | M2 | Constraints and dimensions | Concentric and collinear | Hold a common center or line during drag. | — | [SN][SN] |
| K028 | M2 | Constraints and dimensions | Equal length and radius | Drive several objects with one size. | — | [SN][SN] |
| K029 | M2 | Constraints and dimensions | Tangent and smooth | Check tangent continuity at an arc or spline join. | — | [SN][SN] |
| K030 | M2 | Constraints and dimensions | Symmetry and midpoint | Keep two points symmetric and a third centered. | — | [SN][SN] |
| K033 | M2 | Constraints and dimensions | Reference dimensions | Measure without adding an equation. | — | [SN][SN] |
| K034 | M2 | Constraints and dimensions | Inferred relations | Show suggested relations and allow rejection. | — | [SN][SN] |
| K035 | M2 | Constraints and dimensions | Sketch Navigator | Inspect geometry, relations, references and unresolved issues. | — | [SN][SN] |
| K036 | M2 | Constraints and dimensions | Degrees of freedom | Distinguish fully constrained and movable geometry. | — | [SN][SN] |
| K037 | M2 | Constraints and dimensions | Conflict diagnosis | Identify contradictory and redundant constraints separately. | — | [SN][SN] |
| K038 | M2 | Constraints and dimensions | Profile validation | Locate gaps, overlaps, zero-length segments and self-crossings. | — | [SN][SN] |

## Analysis

| ID | Stage | Group | Operation | Minimum check | NX 2406 entry | Reference |
| --- | --- | --- | --- | --- | --- | --- |
| N001 | M0 | Measurement | Point coordinates | Report the same point in absolute, WCS and selected datum coordinates. | — | [MA][MA] |
| N002 | M0 | Measurement | Angle and distance | Measure the offset and angle between two reference planes. | — | [MA][MA] |
| N003 | M1 | Measurement | Length, radius and diameter | Check the pin diameter and the plate extrusion depth. | — | [MA][MA] |
| N004 | M2 | Measurement | Minimum distance | Show both closest points on selected bodies. | Matched | [MA][MA] |
| N005 | M2 | Measurement | Area and volume | Check the trimmed plate against its analytical volume. | — | [MA][MA] |
| N006 | M2 | Measurement | Mass and density | Change density and verify mass scales proportionally. | — | [MA][MA] |
| N007 | M2 | Measurement | Center of gravity and inertia | Check a symmetric block against a closed-form calculation. | — | [MA][MA] |
| N009 | M2 | Quality analysis | Examine geometry | Identify invalid edges, open shells and inconsistent normals. | — | [ID][ID] |
| N010 | M2 | Quality analysis | Curve comb | Show curvature variation along an edited spline. | — | [ID][ID] |
| N011 | M2 | Quality analysis | Surface curvature | Identify convex, concave and saddle regions. | — | [ID][ID] |
| N012 | M2 | Quality analysis | Reflection lines | Expose a discontinuity at a joined patch. | — | [ID][ID] |
| N013 | M2 | Quality analysis | Deviation analysis | Report maximum deviation between a source and fit. | — | [ID][ID] |
| N014 | M2 | Quality analysis | Face continuity | Measure seam gaps, normal angles and curvature differences. | — | [ID][ID] |
| N015 | M2 | Quality analysis | Draft analysis | Check slope relative to a selected pull vector. | — | [ID][ID] |
| N016 | M2 | Quality analysis | Wall thickness | Locate thin sections on a shelled test model. | — | [ID][ID] |
| N008 | M3 | Measurement | Assembly mass roll-up | Include repeated components and exclude suppressed items. | — | [MA][MA] |
| N017 | M3 | Quality analysis | Compare bodies | Highlight material added and removed between revisions. | — | [ID][ID] |
| N018 | M3 | Quality analysis | Section analysis | Measure an internal cross section without editing the body. | — | [ID][ID] |

## View

| ID | Stage | Group | Operation | Minimum check | NX 2406 entry | Reference |
| --- | --- | --- | --- | --- | --- | --- |
| V001 | M0 | Navigation | Fit and standard views | Frame the visible datums and switch to principal and isometric views. | — | Project |
| V002 | M0 | Navigation | Orbit, pan and zoom | Keep the selected pivot fixed during rotation. | — | Project |
| V003 | M0 | Navigation | Orient to CSYS or plane | Align the view while preserving all geometry and the WCS. | — | Project |
| V004 | M0 | Navigation | Show, hide and isolate | Restore prior visibility without deleting references. | — | Project |
| V005 | M0 | Navigation | Datum and WCS display | Toggle the triad, axes, reference planes, labels and extents. | — | Project |
| V006 | M1 | Navigation | Display styles | Inspect wireframe, shaded and shaded-with-edges views. | — | Project |
| V007 | M2 | Navigation | Clipping section | Drag and reverse a section without cutting the model. | — | Project |
| V008 | M2 | Navigation | Named views | Restore camera, projection and view-specific visibility. | — | Project |
| V009 | M2 | Navigation | Layers and categories | Set work layer and layer visibility per view. | — | Project |
| V010 | M2 | Navigation | Color and transparency | Distinguish neighboring components without changing selection ownership. | — | Project |
| V011 | M2 | Navigation | Perspective and parallel projection | Retain the target point when switching projections. | — | Project |
| V012 | M3 | Navigation | Scene capture | Export a view at a specified resolution with optional annotations. | — | Project |
| V013 | Extended | Navigation | Material and lighting preview | Switch appearance without changing physical density. | — | Project |

## File

| ID | Stage | Group | Operation | Minimum check | NX 2406 entry | Reference |
| --- | --- | --- | --- | --- | --- | --- |
| F001 | M0 | Local documents | New part | Create a millimetre or inch part with a fixed absolute basis. | — | Project |
| F002 | M0 | Local documents | Save and open reference geometry | Reopen a datum-only document with all parents and directions intact. | — | Project |
| F003 | M0 | Local documents | Save As | Write a second document without changing the original. | — | Project |
| F004 | M0 | Local documents | Safe save and cancel | Simulate a locked file. Retain the previous complete document. | — | Project |
| F005 | M1 | Local documents | Native part and assembly | Reopen editable features, references and solved placements. | — | Project |
| F009 | M1 | Translators | STEP import | Read AP214 solids and sheets with declared units. | — | [XD][XD] |
| F010 | M1 | Translators | STEP export | Reopen a structured AP214 test file and compare placements. | — | [XD][XD] |
| F006 | M3 | Local documents | Package dependent parts | Move an embedded project to a second directory without broken links. | — | Project |
| F007 | M3 | Local documents | Resolve missing references | Relink an external part only after confirming identity. | — | Project |
| F011 | M3 | Translators | STEP assembly transfer | Preserve the repeated pin, rotated parent and true handedness. | — | [XD][XD] |
| F008 | M4 | Local documents | Recovery and migration | Recover interrupted work and reject future schemas safely. | — | Project |
| F012 | M4 | Translators | Independent STEP validation | Measure both exchange directions using a different translator. | — | [XD][XD] |
| F013 | M4 | Translators | Transfer and loss report | Report counts, repairs, units and excluded construction geometry. | — | [XD][XD] |
| F014 | M4 | Translators | AP203 and AP242 trials | Record the exact readable and writable subsets and limitations. | — | [XD][XD] |
| F021 | M4 | Translators | Offline installation | Launch the full 3D package on a clean offline Windows profile. | — | [XD][XD] |
| F015 | Extended | Translators | IGES | Validate a trimmed sheet and report unjoined boundaries. | — | [XD][XD] |
| F016 | Extended | Translators | STL and 3MF | Control tessellation, unit assignment and watertightness. | — | [XD][XD] |
| F017 | Extended | Translators | DXF curve exchange | Round-trip profile units and arcs as modeling geometry. | — | [XD][XD] |
| F018 | Review | Translators | Parasolid XT | Establish a no-fee translator and verify both directions before commitment. | — | [XD][XD] |
| F019 | Review | Translators | Native NX parts | Assess feasible translation separately. Keep STEP independent of NX. | — | [XD][XD] |
| F020 | Review | Translators | JT and lightweight formats | Assess hierarchy, exact geometry and display-only limitations. | — | [XD][XD] |

## Tools

| ID | Stage | Group | Operation | Minimum check | NX 2406 entry | Reference |
| --- | --- | --- | --- | --- | --- | --- |
| T001 | M0 | Parameters and reuse | Expressions | Edit a named length or angle driving a datum and check units. | — | Project |
| T002 | M2 | Parameters and reuse | Attribute editor | Apply and search typed part and occurrence attributes. | — | Project |
| T003 | M2 | Parameters and reuse | Material library | Assign a named material with units and density. | — | Project |
| T004 | M2 | Parameters and reuse | Dependency browser | Trace references upstream and downstream across an edited feature. | — | Project |
| T005 | M2 | Parameters and reuse | Selection sets | Store and recall named groups with stale-reference warnings. | — | Project |
| T006 | M2 | Parameters and reuse | Model validation | Run selected geometry, naming and missing-reference checks. | — | Project |
| T007 | M3 | Parameters and reuse | Parts library | Insert a standard fastener twice and verify shared identity. | — | Project |
| T008 | Extended | Parameters and reuse | Part families | Generate variants from a controlled parameter table. | — | Project |
| T009 | Extended | Automation | Feature templates | Place a saved feature with new references and bounded inputs. | — | [FT][FT] |
| T010 | Extended | Automation | Part modules | Publish a reusable submodel with stable external interfaces. | Matched | [FT][FT] |
| T011 | Extended | Automation | Module inputs | Bind module dimensions and references to a host part. | Matched | [FT][FT] |
| T012 | Extended | Automation | Module outputs | Expose named results to consuming features. | Matched | [FT][FT] |
| T013 | Extended | Automation | Update modules | Regenerate linked definitions in dependency order. | Matched | [FT][FT] |
| T014 | Extended | Automation | Algorithmic modeling | Recompute a small procedural feature graph after a parameter change. | Matched | [FT][FT] |
| T015 | Extended | Automation | Local scripting API | Run a trusted operation through the same validated transaction path. | — | [FT][FT] |
| T016 | Extended | Automation | Record and replay commands | Repeat a parameterized command sequence on a second file. | — | [FT][FT] |
| T017 | Extended | Automation | Batch validation | Collect per-part failures without silently overwriting input data. | — | [FT][FT] |

## Sheet Metal

| ID | Stage | Group | Operation | Minimum check | NX 2406 entry | Reference |
| --- | --- | --- | --- | --- | --- | --- |
| B001 | Extended | Bent parts | Sheet preferences | Apply uniform thickness, bend radius and allowance settings. | — | [SM][SM] |
| B002 | Extended | Bent parts | Tab | Create the base sheet from a closed section. | — | [SM][SM] |
| B003 | Extended | Bent parts | Contour flange | Build a constant-thickness section along an open profile. | — | [SM][SM] |
| B004 | Extended | Bent parts | Flange and miter | Edit length and angle while keeping corner clearance. | — | [SM][SM] |
| B005 | Extended | Bent parts | Bend and jog | Measure offset and inner bend radius after regeneration. | — | [SM][SM] |
| B006 | Extended | Bent parts | Hem | Inspect return clearance and developed length. | — | [SM][SM] |
| B007 | Extended | Bent parts | Bend and corner relief | Prevent a tear or overlap at adjacent bends. | — | [SM][SM] |
| B008 | Extended | Bent parts | Normal cutout | Verify the cut wall stays normal to the sheet. | — | [SM][SM] |
| B009 | Extended | Bent parts | Bead, dimple and louver | Check form depth, direction and minimum edge clearance. | — | [SM][SM] |
| B010 | Extended | Bent parts | Rip and closed corner | Control a seam gap without crossing neighboring walls. | — | [SM][SM] |
| B011 | Extended | Bent parts | Unbend and rebend | Apply a cut in the flat state and verify its folded location. | — | [SM][SM] |
| B012 | Extended | Bent parts | Flat pattern | Check developed length, bend lines and self-overlap. | — | [SM][SM] |
| B013 | Extended | Bent parts | Convert solid to sheet | Detect constant thickness and identify required rips. | — | [SM][SM] |
| B014 | Extended | Bent parts | Variable flange | Inspect changing flange length along its edge. | — | [SM][SM] |
| B015 | Extended | Bent parts | Bend allowance table | Recalculate the same bracket with a measured bend allowance. | — | [SM][SM] |

## PMI

| ID | Stage | Group | Operation | Minimum check | NX 2406 entry | Reference |
| --- | --- | --- | --- | --- | --- | --- |
| P001 | Extended | 3D annotations | Model views | Associate annotations with stored 3D orientations. | — | [PM][PM] |
| P002 | Extended | 3D annotations | 3D dimensions | Update displayed dimensions when a feature changes. | — | [PM][PM] |
| P003 | Extended | 3D annotations | Datum feature symbols | Attach inspection references independently of modeling datums. | — | [PM][PM] |
| P004 | Extended | 3D annotations | Feature control frames | Validate referenced datum labels and related faces. | — | [PM][PM] |
| P005 | Extended | 3D annotations | Tolerances and fits | Preserve upper and lower deviations through edits. | — | [PM][PM] |
| P006 | Extended | 3D annotations | Surface finish and notes | Maintain leader endpoints on moving geometry. | — | [PM][PM] |
| P007 | Extended | 3D annotations | Annotation planes | Flip annotation orientation and retain readability. | — | [PM][PM] |
| P008 | Extended | 3D annotations | Assembly annotations | Resolve a repeated component by occurrence path. | — | [PM][PM] |
| P009 | Extended | 3D annotations | Semantic annotation checks | Flag lost associations and missing targets. | — | [PM][PM] |
| P010 | Extended | 3D annotations | Annotation rules | Apply a chosen style and identify exceptions. | — | [PM][PM] |

## Specialties

| ID | Stage | Group | Operation | Minimum check | NX 2406 entry | Reference |
| --- | --- | --- | --- | --- | --- | --- |
| X006 | Extended | Advanced engineering | Implicit geometry | Evaluate a field on a bounded domain and measure approximation error. | Matched | [MX][MX] |
| X007 | Extended | Advanced engineering | Facet body from equation | Compare the generated mesh to a known implicit sphere. | Matched | [MX][MX] |
| X008 | Extended | Advanced engineering | Lattice construction | Clip a cell array to an envelope and estimate relative density. | — | [MX][MX] |
| X009 | Extended | Advanced engineering | Mesh repair and conversion | Identify nonmanifold edges and quantify conversion deviation. | — | [MX][MX] |
| X010 | Extended | Advanced engineering | Reverse engineering | Fit reference planes, cylinders and patches to measured points. | — | [MX][MX] |
| X001 | Review | Advanced engineering | Aerospace flange | Review variable flange and relief requirements with an example. | Matched | [MX][MX] |
| X002 | Review | Advanced engineering | Aerospace rib | Review lightening features and wall continuity. | Matched | [MX][MX] |
| X003 | Review | Advanced engineering | Aerospace shelf | Confirm required shelf placement and support rules. | Matched | [MX][MX] |
| X004 | Review | Advanced engineering | Aerospace step | Check stepped panel geometry with the intended role. | Matched | [MX][MX] |
| X005 | Review | Advanced engineering | Blended pocket | Establish the exact pocket and blend construction before design. | Matched | [MX][MX] |
| X011 | Review | Advanced engineering | Topology optimization | Identify solver, loading and validation requirements separately. | Matched | [MX][MX] |
| X012 | Review | Advanced engineering | Tooling and mold design | Scope parting lines, shutoffs, splits, cores and cavities. | — | [MX][MX] |
| X013 | Review | Advanced engineering | Die and progressive tooling | Scope strip layout, stations and stamping checks. | — | [MX][MX] |
| X014 | Review | Advanced engineering | Welds and structures | Scope frames, end treatments, weld connections and cut lists. | — | [MX][MX] |
| X015 | Review | Advanced engineering | Composites | Scope ply boundaries, draping and laminate validation. | — | [MX][MX] |
| X016 | Review | Advanced engineering | Manufacturing and CAM | Assess stock, toolpaths, simulation and posts as a separate product area. | — | [MX][MX] |
| X017 | Review | Advanced engineering | CAE and motion simulation | Separate physical analysis requirements from basic positioning. | — | [MX][MX] |
| X018 | Review | Advanced engineering | Product lifecycle integration | Assess revision control and managed structures without a server dependency. | — | [MX][MX] |
| X019 | Review | Advanced engineering | Additive manufacturing | Separate build setup and support generation from CAD mesh export. | — | [MX][MX] |
| X020 | Review | Advanced engineering | Electrical and PCB integration | Scope board placement, keep-outs and change exchange. | — | [MX][MX] |
| X021 | Review | Advanced engineering | Immersive design review | Assess display hardware and review requirements separately. | — | [MX][MX] |
| X022 | Review | Advanced engineering | Custom development compatibility | Determine automation needs separately from proprietary NX APIs. | — | [MX][MX] |
| X023 | Review | Routed systems | Mechanical routing | Scope paths, stock, fittings, bend rules and reports. | — | [RT][RT] |
| X024 | Review | Routed systems | Electrical harness routing | Scope connectors, lengths, bundles and flattening. | — | [RT][RT] |

## Drafting

| ID | Stage | Group | Operation | Minimum check | NX 2406 entry | Reference |
| --- | --- | --- | --- | --- | --- | --- |
| D001 | M5 | Drawing setup | Drawing from model | Create an associative drawing only after the 3D release. | — | [DR][DR] |
| D002 | M5 | Drawing setup | Sheet and template | Choose size, units, projection standard and scale. | — | [DR][DR] |
| D003 | M5 | Drawing setup | Title block and revision | Update attributes from the model and track revisions. | — | [DR][DR] |
| D004 | M5 | Drawing setup | Multiple sheets | Move a view between sheets and keep references. | — | [DR][DR] |
| D005 | M5 | Associative views | Base view | Verify view orientation and printed scale. | — | [DR][DR] |
| D006 | M5 | Associative views | Projected views | Check alignment and first or third angle projection. | — | [DR][DR] |
| D007 | M5 | Associative views | Section view | Inspect cutting direction, section depth and hatch boundaries. | — | [DR][DR] |
| D008 | M5 | Associative views | Detail view | Change source boundary and update the enlarged region. | — | [DR][DR] |
| D009 | M5 | Associative views | Auxiliary view | Show the true size of an inclined face. | — | [DR][DR] |
| D010 | M5 | Associative views | Broken and breakout views | Preserve real model dimensions across shortened views. | — | [DR][DR] |
| D011 | M5 | Associative views | Exploded assembly view | Check occurrence positions and item identities. | — | [DR][DR] |
| D012 | M5 | Associative views | Hidden lines and view styles | Change edge display without changing geometry. | — | [DR][DR] |
| D013 | M5 | Documentation | Associative dimensions | Move a hole and check dimension placement and value. | — | [DR][DR] |
| D014 | M5 | Documentation | Centerlines and center marks | Follow moving patterned holes. | — | [DR][DR] |
| D015 | M5 | Documentation | Notes, leaders and symbols | Keep targets attached after a rebuild. | — | [DR][DR] |
| D016 | M5 | Documentation | Tolerances and GD&T | Resolve datum references after the associated feature changes. | — | [DR][DR] |
| D017 | M5 | Documentation | Hole callouts and tables | Reconcile hole counts, sizes and coordinates. | — | [DR][DR] |
| D018 | M5 | Documentation | Hatching and boundaries | Close valid regions and flag open loops. | — | [DR][DR] |
| D019 | M5 | Documentation | Parts list and balloons | Match component quantities to assembly item numbers. | — | [DR][DR] |
| D020 | M5 | Documentation | Transfer 3D annotations | Project eligible annotations and identify duplicates. | — | [DR][DR] |
| D021 | M5 | Documentation | Update and repair | Report stale views and disconnected annotations. | — | [DR][DR] |
| D022 | M5 | Documentation | Print and PDF | Check page size, line weights and true scale on a test print. | — | [DR][DR] |
| D023 | M5 | Documentation | DXF drawing export | Reopen the drawing and verify layers, scale and text. | — | [DR][DR] |

[CS]: https://community.sw.siemens.com/s/article/understanding-the-coordinate-systems-in-nx
[EN]: https://training.plm.automation.siemens.com/ilt/iltdescription.cfm?c=TR10051
[RF]: https://www.plm.automation.siemens.com/media/global/zh/NX12%20For%20Engineering%20Design_tcm60-79256.pdf#page=60
[MD]: https://blogs.sw.siemens.com/designcenter/nx-how-to-series-modeling-a-part-for-the-first-time/
[SK]: https://blogs.sw.siemens.com/designcenter/whats-new-in-nx-june-2024-core-design/
[SN]: https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-sketch-navigator/
[CV]: https://blogs.sw.siemens.com/designcenter/whats-new-nx-june-2024-advanced-design/
[CO]: https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-curve-on-surface/
[SW]: https://blogs.sw.siemens.com/designcenter/freeform-modeling-walk-through/
[VS]: https://community.sw.siemens.com/s/article/nx-11-variational-sweep
[SF]: https://www.plm.automation.siemens.com/media/global/zh/NX12%20For%20Engineering%20Design_tcm60-79256.pdf#page=157
[ID]: https://training.plm.automation.siemens.com/ilt/iltdescription.cfm?pID=TR10060_______NX___9.0____B7
[DM]: https://blogs.sw.siemens.com/designcenter/designcenternx-synchronous-modeling/
[AS]: https://blogs.sw.siemens.com/designcenter/nx-how-to-series-building-an-assembly-for-the-first-time/
[AC]: https://blogs.sw.siemens.com/designcenter/designcenter-nx-tips-tricks-assembly-constraints/
[IP]: https://blogs.sw.siemens.com/designcenter/nx-tips-tricks-interpart-modeling-2/
[MA]: https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-mass-properties/
[XD]: https://blogs.sw.siemens.com/designcenter/data-exchange-with-nx/
[SM]: https://blogs.sw.siemens.com/designcenter/nx-how-to-series-sheet-metal/
[PM]: https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-pmi/
[DR]: https://blogs.sw.siemens.com/designcenter/designcenter-nx-how-to-technical-drawings/
[FT]: https://blogs.sw.siemens.com/designcenter/designcenter-feature-templates/
[MX]: https://media.plm.automation.siemens.com/nx/CAD_design-solutions/pdf/05/NXCAD01_05_en_mach_FS.pdf#page=4
[RT]: https://plm.sw.siemens.com/ko-KR/nx/cad-online/mcad-software/routed-systems-wire-harness/
