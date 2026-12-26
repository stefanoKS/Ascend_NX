# Automated checks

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
| [Exchange](exchange/) | STEP read, write, rejection and background jobs |
| [Robot](test_ur10e.py) | Articulated assembly and tool targets |
| [Installer](test_installation.py) | Onboarding, isolated staging, verification and recovery |

Use focused tests while editing and the [verification tools](../verification/README.md) for integrated checks. Preserve names used by the published [test browser](../docs/usability/CHECKS.html). A successful internal round trip cannot certify an external CAD translator.