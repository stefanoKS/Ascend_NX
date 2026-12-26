r"""Opt-in Assembly > Assembly Constraints input audit for Ascend NX.

From a checkout with the pinned Windows runtime, run
  .runtime\FreeCAD_26.3-Windows-x86_64\bin\python.exe -IB docs\usability\check_assembly_inputs.py results.json [--captures]
Run in a separate process. The output directory must exist. The script uses an
offscreen Qt profile, temporary native data, and two repeated synthetic plates.
It neither commits a relation nor tests the full range of solver options.
"""

def _launch():
    import argparse
    import os
    from pathlib import Path
    import subprocess
    import sys
    from tempfile import TemporaryDirectory

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--captures", action="store_true")
    args = cli.parse_args()
    output = args.output.resolve()
    if output.exists() or output.suffix.lower() != ".json" or not output.parent.is_dir():
        cli.error("Specify a new .json file in an existing directory")
    root = next((p for p in (Path.cwd(), *Path(__file__).resolve().parents)
                 if (p / "tests/command_windows/test_assembly_picks.py").is_file()), None)
    if not root:
        cli.error("Start the script from the Ascend NX checkout")
    with TemporaryDirectory(dir=output.parent, prefix="qt-assembly-") as home:
        env = os.environ.copy()
        for key in ("FREECAD_USER_HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
                    "HOME", "TEMP", "TMP", "TMPDIR"):
            env[key] = home
        plugin = Path(sys.executable).resolve().parents[1] / "lib/qt6/plugins"
        if plugin.is_dir():
            env["QT_PLUGIN_PATH"] = str(plugin)
            env["QT_QPA_PLATFORM_PLUGIN_PATH"] = str(plugin / "platforms")
        env.update(QT_QPA_PLATFORM="offscreen", ASCEND_ASSEMBLY_QA=str(output),
                   ASCEND_ASSEMBLY_IMAGES="1" if args.captures else "0")
        return subprocess.call([sys.executable, "-IB", str(Path(__file__).resolve())],
                               cwd=root, env=env)


if __name__ == "__main__":
    import os
    if not os.environ.get("ASCEND_ASSEMBLY_QA"):
        raise SystemExit(_launch())


def _run():
    import FreeCAD
    import Part
    import json
    import os
    import sys
    from hashlib import sha256
    from pathlib import Path
    root = Path.cwd()
    out = Path(os.environ["ASCEND_ASSEMBLY_QA"])
    images = os.environ["ASCEND_ASSEMBLY_IMAGES"] == "1"
    sys.path[:0] = [str(root / "src"), str(root)]
    from PySide6.QtCore import Qt, QPoint, QCoreApplication, QEvent, qVersion
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialogButtonBox, QCheckBox
    from assembly.solver import KINDS
    from tests.command_windows.test_assembly_picks import AssemblyPicks
    from ui.parameters.reference_steps import ReferenceStep
    from verification.snapshot import fingerprint

    source = fingerprint(root)
    test = AssemblyPicks()
    test.setUpClass()
    test.setUp()
    w, d = test.w, test.d
    flush, click = test.pump, test.click
    initial = d.state(), d.depth
    catalog = {}
    issues = []
    results = {}

    def menu_entries(menu, path=()):
        for action in menu.actions():
            if action.menu():
                yield from menu_entries(action.menu(), path + (action.text(),))
            elif action.data():
                yield path, menu, action

    def active_rows(panel):
        def position(row):
            pt = row.mapTo(panel, QPoint())
            return pt.y(), pt.x()
        return sorted((r for r in panel.findChildren(ReferenceStep) if r.isVisible()),
                      key=position)

    def filters():
        return (w.filters.snapshot(), w.filter.currentData(), w.selection.scope.currentData(),
                w.selection.priority.currentData())

    def icon_key(icon):
        if icon.isNull():
            return ""
        image = icon.pixmap(24, 24).toImage().convertToFormat(QImage.Format_RGBA8888)
        rgba = bytes(image.constBits())
        return sha256(rgba).hexdigest()[:16] if any(rgba[3::4]) else ""

    def options(box):
        return [dict(id=box.itemData(i), label=box.itemText(i),
                     icon=bool(icon_key(box.itemIcon(i)))) for i in range(box.count())]

    def save(widget, name):
        if images:
            flush()
            assert widget.grab().save(str(out.parent / (name + ".png")))

    def open_options(panel, row):
        panel.scroll.ensureWidgetVisible(row.more)
        flush()
        click(row.more)
        dialog = getattr(row, "options_dialog", None)
        assert dialog and dialog.isVisible() and dialog.key == row.key
        assert panel.active == row.key
        assert w.intent.pointer.source is row and w.intent.pointer.isVisible()
        return dialog

    def inspect_row(p, row, stage):
        item = dict(key=row.key, title=row.text(), stage=stage, required=row.required,
                    compact=row.compact, status_icon=bool(icon_key(row.pick.icon())),
                    target_icon=bool(icon_key(row.target.icon())),
                    options_icon=bool(icon_key(row.more.icon())))
        item["indicator"] = ("icon" if item["status_icon"] else "asterisk" if
                             row.pick.text().startswith("*") else "plain")
        if not row.more.isVisible() or not row.more.isEnabled():
            item["status"] = "unavailable"
            return item
        dlg = open_options(p, row)
        state = (filters(), p.value(row.key), d.state(), d.depth)
        try:
            item["popup"] = dlg.windowTitle()
            item["entries"] = dlg.candidates.count() if dlg.candidates is not None else 0
            item["types"] = []
            item["type_icons"] = True
            catalog.setdefault("priority", options(dlg.priority))
            catalog.setdefault("scope", options(dlg.scope))
            assert catalog["priority"] == options(dlg.priority)
            assert catalog["scope"] == options(dlg.scope)
            for index, entry in enumerate(options(dlg.type)):
                key = entry["id"]
                dlg.type.setCurrentIndex(index)
                item["types"].append(key)
                subs = options(dlg.subtype)
                catalog.setdefault("types", {}).setdefault(key, dict(**entry, subtypes=subs))
                if not entry["icon"] or not all(sub["icon"] for sub in subs):
                    item["type_icons"] = False
                if len(subs) > 1:
                    dlg.subtype.setCurrentIndex(len(subs) - 1)
            if type(p).__name__ == "Align":
                origin = (test.a if row.key == "moving" else test.b) + "@ABS.O"
                item["point_check"] = dict(filter_offered="point" in item["types"],
                                           named_origin=row.box.findData(origin) >= 0,
                                           valid_reference=p.accepts_pick(origin))
            for combo in (dlg.scope, dlg.priority):
                if combo.count() > 1:
                    combo.setCurrentIndex((combo.currentIndex() + 1) % combo.count())
        finally:
            click(dlg.actions.button(QDialogButtonBox.Cancel))
        assert not QApplication.activeModalWidget()
        assert w.editor is p and (filters(), p.value(row.key), d.state(), d.depth) == state
        assert (d.state(), d.depth) == initial
        item["status"] = "opened_cancelled"
        return item

    def choose_named(p, key, data):
        row = p.steps[key]
        assert row.isVisible()
        dlg = open_options(p, row)
        items = dlg.candidates
        item = next(entry for i in range(items.count()) if
                    (entry := items.item(i)).data(Qt.UserRole) == data)
        items.scrollToItem(item)
        flush()
        QTest.mouseClick(items.viewport(), Qt.LeftButton, pos=items.visualItemRect(item).center())
        flush()
        assert items.currentItem() is item
        click(dlg.actions.button(QDialogButtonBox.Ok))
        assert w.editor is p and row.box.currentData() == data

    def select_inputs(p, name):
        # Replay specific compatible values. No synthetic ID is exported to the report.
        if name == "Cylindrical":
            for key, cid in (("local", test.a), ("local2", test.a),
                             ("remote", test.b), ("remote2", test.b)):
                choose_named(p, key, cid + "@ABS.Z")
            return ["Plate 1 Z axis", "Plate 1 axis origin", "Plate 2 Z axis", "Plate 2 axis origin"]
        if name in ("Coaxial", "Concentric", "Hinge", "Slide", "Lock rotation",
                    "Ball", "Coincident", "Rigid"):
            choose_named(p, "moving", test.a)
            choose_named(p, "reference", test.b)
            ref = ("ABS.O" if name in ("Ball", "Coincident") else
                   "ABS" if name == "Rigid" else "ABS.X")
            for key in ("local", "remote"):
                choose_named(p, key, ref)
            return ["Plate 1", "Plate 2", "Plate 1 " + ref, "Plate 2 " + ref]
        click(p.steps["moving"].target)
        test.pick(test.left)
        assert p.active == "reference"
        if name == "Align":
            save(w.command_host, "align-moving")
            dlg = open_options(p, p.steps["reference"])
            save(dlg, "align-options")
            click(dlg.actions.button(QDialogButtonBox.Cancel))
        test.pick(test.right)
        if name == "Bond":
            return ["Plate 1 occurrence", "Plate 2 occurrence"]
        picks = ["Plate 1 top face", "Plate 2 top face"]
        if name == "Center":
            assert p.active == "remote2"
            choose_named(p, "remote2", test.box + ".Bottom")
            picks.append("Plate 2 bottom face")
        return picks

    def switches(p):
        rows = [b for b in p.findChildren(QCheckBox) if b.isVisible()]
        return [b.text() or b.accessibleName() for b in rows]

    def examine(path, menu, action):
        route = action.data()
        name = route.partition("/")[2]
        item = dict(label=action.text(), menu=["Assembly", "Assembly Constraints", *path],
                    action_icon=icon_key(action.icon()), inputs=[])
        results[route] = item
        w.select("")
        before_filters = filters()
        menu.popup(w.mapToGlobal(QPoint(100, 130)))
        flush()
        QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(action).center())
        flush()
        p = w.editor
        if p is None:
            menu.close()
            item["status"] = "unavailable"
            return
        try:
            assert p.kind == "constraint" and w.command_host.isVisible() and p.isVisible()
            assert w.command_host.panel is p and not w.command_host.isModal()
            item.update(title=w.command_host.windowTitle(), panel=type(p).__name__,
                        first_active=p.active, initial_switches=switches(p),
                        input_order=[r.key for r in active_rows(p)])
            if "kind" in p.fields:
                assert p.value("kind") == name
            assert item["input_order"] and item["first_active"] in item["input_order"]
            for row in active_rows(p):
                item["inputs"].append(inspect_row(p, row, "Opening"))
            if (pair := getattr(p, "pair_controls", None)) and not pair.details.isChecked():
                click(pair.details)
                for row in active_rows(p):
                    if row.key not in item["input_order"]:
                        item["inputs"].append(inspect_row(p, row, "References by Name"))
            if name == "Angle":
                toggle = p.fields["directed"]
                assert toggle.isVisible() and not toggle.isChecked()
                click(toggle)
                assert p.steps["about"].isVisible()
                item["inputs"].append(inspect_row(p, p.steps["about"], "Signed angle about an axis"))
                click(toggle)
            if hasattr(p, "alignment_fold"):
                click(p.alignment_fold)
                item["extra_switches"] = [x for x in switches(p) if x not in item["initial_switches"]]
                click(p.alignment_fold)
            item["pick_sequence"] = select_inputs(p, name)
            assert p.change and p.ok.isEnabled()
            preview = json.loads(p.change.design)[d.target]["mates"]
            assert len(preview) == 1
            mate = preview[0]
            assert mate["moving"] == test.a and mate["reference"] == test.b
            assert d.state() == initial[0] and d.depth == initial[1]
            item.update(status="previewed", preview_kind=mate["kind"], last_active=p.active,
                        lock=bool(mate.get("lock")))
            if name == "Align/Lock":
                assert mate["lock"]
        finally:
            if QApplication.activeModalWidget():
                QApplication.activeModalWidget().reject()
                flush()
            if w.editor is p:
                click(p.cancel)
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            flush()
            item["cancelled"] = (w.editor is None and not w.command_host.isVisible()
                                 and not QApplication.activeModalWidget() and not QApplication.activePopupWidget())
            item["unchanged"] = (d.state(), d.depth) == initial
            item["filters_restored"] = filters() == before_filters
            item["pointer_cleared"] = (w.intent.pointer.source is None and not w.intent.pointer.isVisible()
                                       and w.intent.target is None and not w.intent.isVisible())
            assert item["cancelled"] and item["pointer_cleared"]
            assert item["filters_restored"] and item["unchanged"]

    try:
        tab = next(i for i in range(w.tabs.count()) if w.tabs.key(i) == "Assembly")
        QTest.mouseClick(w.tabs, Qt.LeftButton, pos=w.tabs.tabRect(tab).center())
        flush()
        command = w.ribbon_buttons["constraint"]
        assert command.isVisible() and command.isEnabled()
        routes = list(menu_entries(command.menu()))
        for path, menu, action in routes:
            print("Checking", action.data(), flush=True)
            try:
                examine(path, menu, action)
            except (AssertionError, ValueError, RuntimeError, StopIteration, KeyError) as problem:
                import traceback
                traceback.print_exc()
                item = results[action.data()]
                item["status"] = "failed"
                issues.append(dict(route=action.data(), error=type(problem).__name__))
                if not item.get("unchanged") or w.editor is not None:
                    break
    finally:
        test.tearDown()
        test.doCleanups()
    assert source == fingerprint(root)
    expected = {"constraint/" + k for k in (*KINDS, "Align/Lock")}
    missing = sorted(expected - set(results))
    inputs = [r for cmd in results.values() for r in cmd["inputs"]]
    observed = [r for r in inputs if r["status"] == "opened_cancelled"]
    icons = {cmd["action_icon"] for cmd in results.values()} - {""}
    point_conflicts = [r for r in observed if "point_check" in r and len(set(r["point_check"].values())) > 1]
    summary = dict(align_point_mismatches=len(point_conflicts), expected=len(expected), discovered=len(routes), inspected=len(results),
                   previewed=sum(r.get("status") == "previewed" for r in results.values()),
                   openings=sum(r["stage"] == "Opening" for r in inputs),
                   additional_inputs=sum(r["stage"] != "Opening" for r in inputs),
                   options_cancelled=len(observed), distinct_action_icons=len(icons),
                   option_icons=sum(r["options_icon"] for r in observed),
                   target_icons=sum(r["target_icon"] for r in observed),
                   complete_filter_icons=sum(r["type_icons"] for r in observed),
                   state_preserved=sum(bool(r.get("unchanged")) for r in results.values()),
                   filters_restored=sum(bool(r.get("filters_restored")) for r in results.values()),
                   pointer_cleared=sum(bool(r.get("pointer_cleared")) for r in results.values()))
    result = dict(source_sha256=source, freecad=FreeCAD.Version()[:3], qt=qVersion(),
                  fixture="Two occurrences of one 14 x 10 x 6 mm plate and a separate cylindrical sleeve",
                  method="Offscreen Qt menu clicks, selection option edits then Cancel, compatible preview then Cancel",
                  limits="No solver coverage claim, committed relations, reopen, external models or live NX comparison.",
                  summary=summary, missing=missing, errors=issues, catalog=catalog, commands=results)
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary))
    return int(bool(missing or issues or point_conflicts or len(results) != len(expected)
                    or summary["previewed"] != len(expected) or len(inputs) != len(observed)))


if __name__ == "__main__":
    raise SystemExit(_run())
