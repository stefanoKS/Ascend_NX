# What we are comparing

**Scope.** This earlier usability reference retains its original checks. Use the [Siemens sources](../NX-SOURCES.md), [current command comparison](U21-COMMANDS.html), [U21 defaults](evidence/U21-options.json) and [recorded outcomes](U21-PATHS.html#nx-compare) for the holiday build.

Use the [Siemens new-user resources](https://www.siemens.com/en-us/products/designcenter/cad-software/new-user/) as the entry point. The linked [interface](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.nx_interface/xid664040), [Discover NX](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.exnx/exnx_ovr), [Modeling](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.modeling/id1363307) and [Assemblies](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.assemblies/id1456702) manuals cover NX 2406. The Sketch link opens the legacy guide. Do not infer the modern Sketch environment from that link alone. The [June 2024 update](https://blogs.sw.siemens.com/designcenter/whats-new-in-nx-june-2024-core-design/) covers the newer workflow. Exact layout depends on the role, release and available screen area.

These observations define comparison cases. Check the [review](index.html) for tested implementation status and differences. No runtime connection to Siemens software or redistribution of Siemens artwork, documentation or binaries is needed.

## U1 · Command windows

- Follow the [NX main frame](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.nx_interface/xid664040) hierarchy. Quick access controls precede command groups. The Menu and type controls occupy the top border bar. Navigators are at the left. The status area gives the next action.
- The [dialog guide](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.nx_interface/ui_use_uiu_dialog_boxes) organizes inputs by task in collapsible groups. Compare against the [Hole and Edge Blend examples](https://blogs.sw.siemens.com/designcenter/nx-how-to-series-modeling-a-part-for-the-first-time/). Keep the viewport available. Keep OK, Apply and Cancel accessible. Only enable a committing action for a valid operation.
- Use the [visual cues](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.nx_interface/ui_use_uiu_visual_cues) to distinguish the current collector, an outstanding requirement, completed input and the next action. Keyboard input and the destination of a geometry pick are separate. [Mouse behavior](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.nx_interface/ui_use_uiu_nav_mouse_ht) distinguishes a middle click from an orbit drag. Middle click advances a required step. Alt plus middle click cancels.
- Compare [title controls](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.nx_interface/uiu_dia_title_ops), [snap locations](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.nx_interface/xid433798) and [collapse](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.nx_interface/ui_use_uiu_hide_dialog_boxes). Retain the same command state through a move, resize or collapse. Preserve the feature and section when entering and leaving Sketch.
- The [Extrude reference](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.modeling/create_features_feat_extrude_dialog) pairs a section collector with Sketch Section, direction, limits and target choices. The [Edge Blend example](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.modeling/create_features_feat_edgeblend_dia) starts with edge selection and the blend definition. Keep unsupported geometry options out of active choices.

## U2 · Selection and visual feedback

Siemens describes [multiple object selection](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.selecting_objects/selecting_selection_multiple_ht) with additive picks, freehand and geometric boundaries. Its [3D box](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.selecting_objects/xid1367143) distinguishes contained objects, intersections and the inverse set. The [navigator options](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.selecting_objects/xid2291622) group type, layer, appearance and scope. Use exact surface and curve information from the part to decide its subtype. Screen coordinates serve solely to locate candidates. Check selected items again before passing them to a feature.

The top of the view retains camera controls when the [full-screen command](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.nx_interface/xid663825) hides the main controls. Test Alt+Enter and restore the former window placement and ribbon state. The local Studio mode is an interactive lighting preset. It has no dependency on a Siemens renderer.

| Reference | What to compare |
| --- | --- |
| [Top Border bar](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.selecting_objects/ui_use_uiu_sel_bar_op) | Type, scope and priority limit candidates before a pick. Selection scope and editing rights serve different purposes. |
| [Scene toolbar](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.nx_interface/xid1859068) and [intent rules](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.selecting_objects/ui_use_uiu_sel_intent_op) | Show a Face Rule or Curve Rule only for compatible command inputs. Apply it to the picked seed. Keep single, adjacent, smooth and connected growth distinct. |
| [Selection during feature creation](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.modeling/create_features_feat_sel_intent) | A rule can express design intent on later edits. Identify which rules are stored and which expand into a list of selected elements. |
| [Region procedure](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.modeling/create_features_feat_sel_intent_egregions) and [Extract Geometry](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.modeling/extract_curve_feat_xtrct_op) | Choose a seed, then individual limits. Boundary faces stop growth and stay out of the result. A profile enclosed by curves and a restricted portion of a single face are two other operations. |
| [Active Selection mini toolbar](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.selecting_objects/suggestive_selection_minibar) | Offer applicable alternatives close to the first picked object. A change of rule must not create a second feature. |
| [QuickPick](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.selecting_objects/ui_use_uiu_sel_rad_qck_pck) and [options](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.selecting_objects/ui_use_uiu_sel_qck_pck_cat) | Rank overlapping candidates, show an upper-right chooser, support narrowing the list and highlight the hovered item. Only the chosen item enters the collector. |
| [Select several objects](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.selecting_objects/selecting_selection_multiple_ht) and [deselection](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.selecting_objects/ui_use_uiu_sel_deselecting_p) | Keep valid multi-picks. Shift removes an individual object. Esc dismisses the active command. With no command it can clear selection. |
| [Preview example](https://blogs.sw.siemens.com/designcenter/nx-design-tips-tricks-delete-curve/) and [face results](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-select-similar-faces/) | Separate selected geometry from the proposed result. Confirm the highlighted geometry matches the list and can be refined. |

### NXOpen cross-check

Read the public managed API reference descriptions shipped with NX 2406.1700 in `NXBIN/managed/NXOpenUI.xml` and `NXBIN/managed/NXOpen.xml`. They describe the interfaces below. Colors and command position come from the UI references.

- `BlockStyler.BlockDialog` distinguishes updates, focus changes, keyboard focus, filtering, button availability, confirmation and cancellation. `UIBlock` exposes expansion, visibility and enabled state.
- `BlockStyler.FaceCollector`, `CurveCollector` and `SectionBuilder` distinguish allowed and default rules, prompts, step state and automatic progression. `SelectObject` exposes the selected list, changes, pick point and filters. `Selection` also provides selection and deselection requests.
- `ScRuleFactory` distinguishes face adjacency with and without the seed, tangency, face regions, outer edges, bounded chains and point-based profile selection. A face set's exposed perimeter alone cannot implement point-based Region Boundary Curves. A tangent-angle limit needs explicit angular units.
- Use persistent model references for regeneration. A displayed element index is valid only against the same topology and occurrence. Changing Work Part never authorizes a different target.

## U3 · Command locations and artwork

Siemens shows the [rendering options](https://blogs.sw.siemens.com/designcenter/rendering-options-nx-tips-and-tricks/) in a separate progressive image window opened from Render. Compare iteration feedback, brightness, quality mode and image export. The Ascend NX renderer is an independent CPU implementation. The live Studio viewport and the ray-traced image serve different inspection tasks.

Compare the [installed group inventory](../NX-SOURCES.md) with Siemens illustrations of [Home](https://blogs.sw.siemens.com/designcenter/nx-how-to-series-modeling-a-part-for-the-first-time/), [Curve](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-curve-on-surface/), [Assemblies](https://blogs.sw.siemens.com/designcenter/nx-how-to-series-building-an-assembly-for-the-first-time/) and [synchronous edits](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-general-selection-filtering-ui/). Match group order, recognizable object shape, highlighted area and operation direction with original artwork. Check every available command after compression and in search. Retain the project's dedicated Modeling tab and shared command handlers.

The [NX ribbon options reference](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.nx_interface/xid642141) is the comparison point for the lower-right control. Ascend NX labels it **Ribbon Options**. Compare hiding and recovering a command, switching roles and restoring the active tab with [the working controls](U3.html).

## U4 · Confidence

Verify the same uninterrupted session with a synthetic work part and displayed assembly. Record a failed or unavailable trial accurately, including release-specific or customized role differences. Screenshots of Ascend NX are for reviewing actual controls. Operator testing is still needed to judge familiarity and speed.

## B0 · Base commands and options

Use the NX 2406 command pages below for the dialog and the installed NXOpen descriptions for selection and builder behavior. The [option guide](OPTIONS.html) reports which settings were exercised. An API enum shared by several builders does not by itself establish that a command exposes the option. The [exchange trial](BASE-OPTIONS.md#independent-surface-exchange) compares finished geometry separately from the command workflow.

| NX 2406 reference | Compare in Ascend NX | Check the limits |
| --- | --- | --- |
| [Swept](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.modeling/create_freeform_swept_options) and [Sweep Along Guide](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.modeling/sweep_along_guide_sweep_along_guide_op) | Section and guide lists, direction, attachment, orientation, scaling and rebuild | [Sweep tests](SELECTION-OPTIONS.md) |
| [Through Curves](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.modeling/create_freeform_fff_curve_options) | Section order and seam, alignment, continuity, rebuild and output | [Loft cases](WINDOWS-OPTIONS.md) |
| [Through Curve Mesh](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.modeling/create_freeform_fff_mesh_options) | Primary and cross curves, intersections, boundary supports, patch and directional settings | [Mesh cases](WINDOWS-OPTIONS.md) |
| [Law Extension](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.modeling/create_freeform_fff_law_extens_dialog) | Edge string, extension side, length and angle, station input and handles | [Law cases](LAW-OPTIONS.md) |
| [Thicken](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.modeling/create_freeform_fff_thick_sheet_op) | Signed limits, target selection, pierce and local overrides, gap diagnosis | [Thicken cases](ICONS-OPTIONS.md) |

## B1 · Assembly verification

The [assembly reference](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.assemblies/id1456702) guides the component workflow. The manufacturer provides the [shared CAD file](https://www.universal-robots.com/download/mechanical-e-series/ur10eur12e/robot-step-file-ur10eur12e-e-series/) and [nominal kinematic parameters](https://www.universal-robots.com/developer/hardware-and-motion/robot-motion-dh-parameters/). The [actual check](../guides/UR10E.md) uses measured joint axes and an independent pose calculation. The inverse solver is an Ascend NX implementation. NX was the independent STEP reader, measurement tool and return translator.
