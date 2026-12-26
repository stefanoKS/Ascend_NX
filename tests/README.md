# Automated checks

**U20 · 26 December 2026.** The [case browser](../docs/usability/U20-CHECKS.html) and [named test list](../docs/usability/evidence/U20-tests.json) refer to `a3ec0e67a385`. Keep [U8](../docs/usability/U8-CHECKS.html) and [U4](../docs/usability/CHECKS.html) with their original case names and counts. Source packages live under `src`. Tests retain the `tests.` prefix.

The [focused pointer replay](../docs/usability/check_history.py) covers the timeline, sketch display and native reopen. The [mirror trial](../docs/usability/check_mirrored_pins.py) checks constraint mapping on two uses of the pin. For the new selection regressions, include `tests.extents.test_section_transitions`, `tests.extents.test_nx_edge_intent`, `tests.curve_inputs.test_station_transitions`, `tests.surface_options.test_thicken_interaction` and `tests.tool_icons.test_u16_dialog_art`.

For the selection and history fixes, use the [U20 verification notes](../verification/README.md), [input browser](../docs/usability/SELECTION-REVIEW.html) and these focused checks.

```powershell
.\run.cmd test tests.integration.test_history_pointer tests.extents.test_section_interaction tests.extents.test_section_intent
.\run.cmd test tests.curve_inputs.test_path_chains tests.curve_inputs.test_sweep_chain tests.surface_options.test_surface_picks
.\run.cmd test tests.command_windows.test_assembly_picks tests.command_windows.test_datum_size tests.tool_icons.test_selection_art
.\run.cmd test tests.command_windows.test_appearance tests.hole_options.test_nx_window
.\run.cmd test tests.curve_inputs.test_composite_members tests.integration.test_quickpick_geometry
.\run.cmd test tests.sweep_options.test_mesh_origin_picks tests.sweep_options.test_swept_seam_picks
.\run.cmd test tests.command_windows.test_selection_strip tests.surface_options.test_extend_sheet_controls tests.surface_options.test_extend_sheet_picks
python -IB -X utf8 docs/usability/replay_selection.py --display
```

Include the three-line cutter and the repeated Bézier crossings in [section intent](extents/test_section_intent.py). When a parent edit is rejected, compare the exact extents of the shape, retained document state and undo depth. An equal length or area can conceal an unintended change to a different interval. Test the command after native reopen and verify the same protection for [sweep and loft stations](curve_inputs/test_path_chains.py).

From the repository root, run `.\run.cmd test` for full discovery with the pinned Windows runtime in an isolated profile. For a shorter check, pass the affected Python test modules.

```powershell
.\run.cmd test tests.independent.test_t00 tests.integration.test_continuous
.\run.cmd test tests.test_installation tests.tool_icons.test_branding
```

| Starting point | Coverage |
| --- | --- |
| [Independent datum tests](independent/) | Analytical geometry, units, preview and native reopen |
| [Continuous workflow](integration/test_continuous.py) | W0–W6, from reference geometry through STEP and direct edits |
| [Guide](integration/test_guide.py) | Linked parts, undo and fresh-process reopen |
| [Command windows](command_windows/) | Theme and language, references, selection rows, panel placement and recovery |
| [Navigation](integration/test_navigator_interaction.py) · [Constraints](integration/test_constraint_navigator.py) | Header, timeline, selection feedback and assembly context |
| [Sketch](sketch_workflow/) · [Curves](curve_inputs/) | Direct reentry, dimension acceptance, arc and spline creation, tangency rules and reference direction |
| [QuickPick](integration/test_quickpick_preferences.py) · [Tangent edge](extents/test_nx_edge_intent.py) | Menu order, seed highlighting, regeneration and undo |
| [Cylindrical joint](mate_options/test_cylindrical_ui.py) | Independent drives, limits and persistence |
| [Exchange](exchange/) | STEP read, write, rejection and background jobs |
| [Robot](test_ur10e.py) | Articulated assembly and tool targets |
| [Installer](test_installation.py) | Onboarding, isolated staging, verification and recovery |

Use focused tests while editing and the [verification tools](../verification/README.md) for integrated checks. Record renamed or removed tests against the previous list. Test IDs tie the evidence to the source under test. A successful internal round trip cannot certify an external CAD translator.
