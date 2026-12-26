# Automated checks

**Holiday baseline · 26 December 2026.** The project is paused. The [U8 browser](../docs/usability/U8-CHECKS.html) and [test list](../docs/usability/evidence/U8-tests.json) belong to source `333f9100be3d`. The [U4 browser](../docs/usability/CHECKS.html) keeps its original case names and counts. The implementation moved under `src`. Its tests still use the `tests.` prefix.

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
