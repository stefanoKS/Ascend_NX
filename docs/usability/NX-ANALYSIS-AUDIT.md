# Analysis and PMI review · NX 2406

26 December 2026 · [Search records](evidence/U7-analysis-options.json) · [Siemens book index](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1851843/xid1851946.html)

**Scope.** The 27 Analysis and 13 PMI ribbon entries contain 37 distinct actions. This guide compares 16 analysis and coordinate actions and all ten PMI-specific actions. Seven shared actions are in the [assembly](evidence/U5-assembly-options.json) and [edit](evidence/U5-edit-options.json) audits. Align, Reset, Orient and Visibility are shared coordinate and view controls. The audit covers 3D annotations only. Drafting remains deferred.

**Evidence.** Each internal ID below links to the relevant NX 2406 help article. The search records name 24 related public API types. Exact type mappings for Examine Geometry and Check Annotations remain unresolved. The comparison uses the [ribbon](../../src/ui/shell/ribbon.py), [Analysis panel](../../src/ui/commands/review/analysis_tasks.py), [geometry checks](../../src/analysis_tools), [study editor](../../src/ui/commands/applications/study2d_tasks.py), [coordinate editor](../../src/ui/editor.py), [PMI panel](../../src/ui/commands/applications/annotation_tasks.py) and [annotation records](../../src/annotations3d/records.py). This was a source review. No new geometry, solver or licensed-NX test was run for this audit.

## First comparisons to make

1. Pick two solids with Minimum Distance, swap their order and inspect the marked points. Change to Compare Bodies and verify which side the colors identify as added material. Confirm that closing the read-only panel restores the previous selection and display.
2. Inspect the same wall with two sample counts and review the [NX inspection display](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/mpv/xid432195/mpv_wall_thick_opt_inspect.html). A highlighted minimum is a sampled result. It is unsuitable as a certified lower bound.
3. Place a 3D Note on a visible occurrence. Switch to a named model view, change the attachment and inspect the issue list. For feature controls, compare a single row with the [NX control-frame shortcut menu](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/pmi/id963661/id964581/ann_toolbar_fcf_mb3_op.html).
4. Distinguish the existing style preferences from [MBD creation rules](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/mbd/xid1856144/xid1856138/xid1856147.html) and [PMI Advisor configuration](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/mbd/xid1929478/xid1929482.html). The latter workflows need their own controls and verification.

The existing [analysis window cases](../../tests/analysis_tools/test_window.py), [annotation interaction cases](../../tests/annotations3d/test_annotation_ui.py) and [2D study cases](../../tests/studies2d/test_ui.py) describe repeatable local checks. The most useful review input would be the action ID, the selected geometry and the first expected readout or menu that differs.

## Command index

### Analysis › Measure

| NX reference by action | Current interaction | Difference or pending comparison |
| --- | --- | --- |
| [measure_geometry](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/measure_enter_values/xid1483425/xid1478334.html) | Select an object or reuse a preselection. Filter bodies, faces, edges, curves, components or points. Review its readout in displayed coordinates and copy the result. | The panel is read only. Compare mixed selections, saved measurement features, object sets and the in-view annotation of a measured quantity. |
| [minimum_distance](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/measure_enter_values/xid1483425/xid1482494.html) | Pick A and B. The panel advances to the second input, marks one nearest pair and displays the separation and component vector. Swap reverses the roles. | When several closest pairs exist, one is shown. Compare projected distance, alternative witnesses and extremum direction with NX Measure. |
| [mass_properties](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/nx_analysis/id722775/xid1749002/xid1749005.html) | Select a body or component or choose Whole assembly. Try a temporary density. Hidden solids count in a rollup while suppressed and construction items stay out. | Compare per-part material overrides and assembly updates. A temporary density and copied results do not provide a managed mass budget or property report. |

### Analysis › Inspect

| NX reference by action | Current interaction | Difference or pending comparison |
| --- | --- | --- |
| [examine_geometry](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/nx_analysis/id722887/ana_examgeom_r.html) | Select geometry and inspect invalid edges and faces, open shells, free boundaries and orientation problems. The view traces suspect boundaries. | Compare the selectable NX checklist and highlighting of individual failures. Explicit self-intersection and tiny-object tests need separate evidence. |
| [compare_bodies](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/nx_analysis/xid1930051/xid1926864.html) | Choose two solids at their displayed placements. Teal identifies added material and rose identifies removed material. Swap A and B to reverse the comparison. | The command compares material using Boolean differences. Compare method and tolerance selection, sheet comparison and reporting of matching regions. |
| [section_analysis](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/nx_analysis/id722821/id642556/shp_section_dialog.html) | Choose a solid or sheet, a work-part plane and signed offset. The view traces the section. Closed regions also report area and centroid. | One cutting plane is active. Verify uniform multi-section spacing, per-section analysis display and changes to target scope. |

### Analysis › 2D Static Study

| NX reference by action | Current interaction | Difference or pending comparison |
| --- | --- | --- |
| [plane_stress](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid1967607/xid1970630/xid2058687.html) | Choose a rectangular face and local X direction. Assign thickness, material constants, support and loaded sides, force interval and mesh. Green marks supports and red arrows mark applied loads. | This is a linear, isotropic plane-stress example. The reference covers a wider study workflow. No contact, out-of-plane loading or physical safety assessment is established. |
| [material_layout](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid1967607/xid1970382/xid1970381.html) | Set material fraction, filter radius, iterations and a cutoff for the planar study. Select protected cells and review the optional separate solid snapshot. | The planar grid is narrower than NX topology optimization. Compare independent mass, stress and displacement constraints and preservation regions. |

### Analysis › Surface Checks

| NX reference by action | Current interaction | Difference or pending comparison |
| --- | --- | --- |
| [curve_comb](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/nx_analysis/id722803/id723372/anl_curve_analysis_options.html) | Pick a curve edge and choose the sample count to inspect its curvature comb in the view. | Compare projection, scale, comb controls and the linked curve graph. A sampled peak can miss a tighter local bend. |
| [surface_curvature](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid1119567/xid1121349/xid616888/xid620416.html) | Select a trimmed face and grid density. Colored points identify flat, convex, concave and saddle samples. The readout reports sampled principal extrema. | Compare Gaussian and absolute display modes, adjustable ranges and continuous color plots. Grid samples cannot establish global extrema. |
| [face_continuity](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/nx_analysis/id722821/id642376/feat_surfcont_dialog.html) | Pick two adjacent faces. The tool chooses corresponding boundary edges, highlights both and samples gap, normal angle and principal-curvature jump. | The measurements do not certify G2 continuity along a complete seam. Compare explicit edge-to-edge, edge-to-face and multiface selectors. |
| [draft_analysis](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/nx_analysis/id722821/id642171/shp_drft_analy_diaoptns.html) | Pick a face, choose the pull axis and reverse it when needed. Signed draft samples are marked in three colors. | Compare multiple targets, individual normal reversals, angular tolerance ranges and facet inputs. The current panel analyzes one trimmed face. |

### Analysis › Surface Checks › More

| NX reference by action | Current interaction | Difference or pending comparison |
| --- | --- | --- |
| [deviation_analysis](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/nx_analysis/id722721/id722723/xid1125902.html) | Select two curve edges. Samples project onto the opposite edge in both directions. Inspect the highlighted peak and mean distance. | Curve-to-face and edge-to-face checks need distinct inputs. The present result is a sampled maximum and can miss a peak between samples. |
| [reflection_lines](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/nx_analysis/id722821/id722843/ana_face_reflect_d.html) | Pick a face, sheet or body. Change stripe angle and band count, then orbit the view to inspect reflected stripes across seams. | Compare image-based reflections, source movement and target-specific scene controls. The current display uses 2 to 32 generated bands. |
| [wall_thickness](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/mpv/xid432195/wall_thickness_check_topics.html) | Pick a closed solid or one face. Set a thin-wall threshold and sample count. Inspect highlighted thin areas and the shortest sampled exit ray. | Compare the NX inspection tabs, rolling-ball method and range-area reports. A sampled ray minimum cannot establish the absolute minimum wall. |

### Analysis › Coordinates

| NX reference by action | Current interaction | Difference or pending comparison |
| --- | --- | --- |
| [convert](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/coord_sys_datums/coord_systems_ov.html) | Choose Point or Vector and source and destination frames. Enter XYZ or a direction. The readout changes frame without modifying the model. | The reference defines coordinate frames. Verify any matching command shortcut and point-constructor entry. Direction conversion must ignore frame translation. |

### PMI › Annotation

| NX reference by action | Current interaction | Difference or pending comparison |
| --- | --- | --- |
| [annotation_note](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/pmi/id963661/id1185517/annot_opt_reused.html) | Choose a body or face, enter text and optionally include the feature name or occurrence path. Set the plane, activate placement and click a label position in the view. | Compare origin inference, leader attachment, rich-text formatting and object associations. Placement here stores two label offsets in pixels. |
| [annotation_dimension](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/pmi/id963671/id1176854/id1176833/rapid_dialog_box_reused.html) | Choose an extent, radius, diameter, distance or angle. Select a second reference for distances and angles. Supply deviations and an optional fit label. | Compare inferred measurement methods and selection of edges and centers. Fit labels are typed locally. Semantic tolerance exchange requires independent checks. |
| [inspection_datum](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/pmi/id963661/id964561/datum_feature_symbol_op_reused.html) | Choose the occurrence face and enter a datum label. Place it in a selected annotation plane. Feature controls can refer to this symbol. | Check leader terminators, composite identifiers, symbol attachment to another PMI object and the response to a changed face. |
| [feature_control](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/pmi/id963661/id964581/ann_toolbar_fcf_op_reused.html) | Choose one of six controls and enter a positive tolerance. Referenced datums must be distinct and in sequence. Form controls reject datum references. | The current control is one row. Verify composite frames, modifiers, material conditions and the NX scene menu for editing individual segments. |
| [surface_finish](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/pmi/id963661/id1190337/tbx_surf_symbol_types.html) | Attach text to a face, choose a plane and style, then place the surface-finish label in the view. | The input is textual. Compare the standard-specific symbol fields, machining allowance, lay direction and semantic representation. |

### PMI › Associativity

| NX reference by action | Current interaction | Difference or pending comparison |
| --- | --- | --- |
| [linked_annotation](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/pmi/id1340577/id1341970.html) | Select an annotation as the source and include its current value in a label attached to another target. Detached sources produce an issue. | The local reference substitutes source text. NX WAVE links PMI between parts. Cross-part update policy, association scope and occurrence selection require separate work. |
| [annotation_views](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/pmi/id964271/xid1410839/visible_model_views_ov.html) | Save, restore, update or remove a named model view. Assign a label to one named view or to all orientations. | Verify display in several specific views and independent control of each display instance. The current selector holds one view or all views. |
| [annotation_rules](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/pmi/id1171192/id964301/pmi_prefs_ov.html) | Choose style, decimal precision, mm or inches. Flag dimensions without deviations or replace local style overrides. | These are document preferences. NX MBD automation rules can select geometry and create annotations. That rule-authoring workflow needs separate comparison. |

### PMI › Inspect

| NX reference by action | Current interaction | Difference or pending comparison |
| --- | --- | --- |
| [manage_annotations](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/pmi/id1171192/xid2020174/xid2020281/xid2020273.html) | Select an existing annotation to edit, show, hide or delete. Review it against its saved occurrence and view. | Compare the MBD Navigator tree, context filtering, display instances and shortcut actions for multi-selection. |
| [check_annotations](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/mbd/xid1929478/xid1926717.html) | Review affected annotations and open a selected item for repair. Checks include missing dependencies, removed views, style overrides and missing deviations. | PMI Advisor offers advisory and enforced validation with configurable checks. The current local checks cannot establish compliance with a GD&T standard. |
