"""Build the local input browser. One source snapshot supplies routes and live checks."""
import sys
if "--art" in sys.argv:
    import FreeCAD  # Loads the pinned Qt libraries before importing the GUI modules.

import json
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GATE = next((g for g in ("U21", "U20", "U16") if "--" + g.lower() in sys.argv), "U12")
ART = GATE if GATE in ("U16", "U20", "U21") else "U11"
sys.path[:0] = [str(HERE),str(ROOT/"src"), str(ROOT)]
from ui.tool_icons import svg_for


def read(name):
    return json.loads((HERE/"evidence"/name).read_text(encoding="utf-8"))


def capture_labels(data):
    """Copy the actual command-specific labels including the edge and face variants."""
    from verification.selection_checks import (
        fixture, Window, flush, close_window, QCoreApplication, QEvent, FieldRow,
        SelectRow, ReferenceStep, QApplication,
    )
    app = QApplication.instance() or QApplication([])
    model = fixture()
    window = Window(model)
    window.resize(1480, 860)
    window.show()
    window.view.fit()
    flush()
    initial = model.state(), model.depth
    labels = {}
    try:
        for key, record in data["commands"].items():
            if not any(r.get("rules") for r in record["inputs"]):
                continue
            window.select("")
            window.command(key)
            flush()
            panel = window.editor
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            rows = [r for cls in (FieldRow, SelectRow, ReferenceStep) for r in panel.findChildren(cls)]
            if len(rows) != len(record["inputs"]):
                raise ValueError("Input rows changed for " + key)
            for row, empirical in zip(rows, record["inputs"]):
                if not empirical.get("rules"):
                    continue
                row.more.click()
                flush()
                dialog = row.options_dialog
                try:
                    combo = dialog.rule
                    observed = {combo.itemData(i):combo.itemText(i) for i in range(combo.count())}
                    if list(observed) != list(empirical["rules"]):
                        raise ValueError("Selection rules changed for " + key)
                    labels[key + "." + row.key] = observed
                finally:
                    dialog.reject()
                    flush()
            window.cancel()
            flush()
            if (model.state(), model.depth) != initial:
                raise ValueError("Command changed the test part on Cancel")
    finally:
        close_window(window)
    return labels

def capture():
    from verification.snapshot import fingerprint
    from ui.selection.selection_art import RULES, _stack, rule_key, svg_layers

    data = read(GATE+"-picks.json")
    if fingerprint(ROOT) != data["source_sha256"]:
        raise ValueError("The active artwork and input checks must use the same source.")
    drawings = {}
    extra = read(GATE+"-optional.json")
    if data["source_sha256"] != extra["source_sha256"]:
        raise ValueError("Alternate input checks disagree with the current startup snapshot")
    additional = {k for group in extra["commands"].values() for row in group["inputs"] for k in row["rules"]}
    for key in sorted(set(data["summary"]["rules"]) | additional | {"Feature edges"}):
        drawings[key] = svg_layers(_stack(RULES[rule_key(key)]))
    from ui.shell.language import japanese
    actions = read(GATE+"-actions.json")
    art = read(ART+"-art.json")
    if not (art["source_sha256"] == actions["source_sha256"] == data["source_sha256"]):
        raise ValueError("Match the live Japanese labels to the command check")
    names = {key:japanese(item["title"]) for key,item in actions["opened"].items()
             if key.startswith("constraint/")}
    for family, menu in art["methods"]["ja-light"]["datum"].items():
        for item in menu["items"]:
            key = item["key"]
            if key.startswith("support/"):
                route = "geometry_"+family+"/"+key.removeprefix("support/")
            else:
                route = family+"/"+key
            names[route] = item["label"]
    labels = {k:actions["commands"][k.partition("/")[0]]["ja"]+" / "+v for k,v in names.items()}
    result = {"source_sha256":data["source_sha256"], "rules":drawings, "labels":capture_labels(data),
              "method_titles_ja":labels}
    if GATE == "U21":
        from ui.commands.curves.spline_snap_bar import ART as SNAP_ART, MODES
        from ui.selection.selection_art import TYPES
        points, = [r for r in data["commands"]["studio_spline"]["inputs"] if r["input"] == "points"]
        if points["snap_modes"] != list(MODES):
            raise ValueError("The tested Snap Point menu does not match the live registry")
        images = {"point": svg_layers(_stack(TYPES["point"])), "infer": drawings["Infer"],
                  **{k: svg_layers(v) for k, v in SNAP_ART.items()}}
        result["snaps"] = {k: dict(name=name, ja=japanese(name), svg=images[k]) for k, name in MODES.items()}
    (HERE/"evidence"/(GATE+"-rules.json")).write_text(
        json.dumps(result, indent=2, ensure_ascii=False)+"\n", encoding="utf-8", newline="\n")



def other_methods(actions, topics, datums, assembly):
    """Keep the evidence for methods and constraints separate from part creation."""
    from build_command_review import locations, symbol, titles

    output = []
    for group, items in (("datum", datums["methods"]), ("assembly", assembly["commands"])):
        for key, entry in items.items():
            if key not in actions["opened"] or key not in topics:
                raise ValueError("Unmapped method "+key)
            name, ja, query = titles(key, {}, actions)
            row = dict(id=key, category=group, title=name, ja=ja,
                       locations=[p.split(" › ") for p in locations(key, actions)],
                       topic=topics[key], svg=symbol(key), inputs=[],
                       proof=["Method opened", "Cancel checked"], query=query,
                       separate_actions=entry.get("separate_actions", []))
            if group == "datum":
                row["fields"] = list(entry.get("fields", {}).values())
                row["choices"] = {entry["fields"].get(k, k.replace("_"," ").title()):v
                                  for k,v in entry.get("choices", {}).items()}
                row["inputs"].extend(entry["inputs"])
                row["branches"] = []
                for branch in entry.get("branches", []):
                    when = [entry.get("fields",{}).get(k, k.replace("_"," ").title())+" = "+str(v)
                            for k,v in branch["when"].items()]
                    row["branches"].append([when, list(branch.get("fields",{}).values())])
                    for field in branch["inputs"]:
                        row["inputs"].append(dict(field, steps=when))
            else:
                if not all(entry[f] for f in ("cancelled","unchanged","filters_restored","pointer_cleared")):
                    raise ValueError("Check assembly cancellation on "+key)
                row["locations"]=[entry["menu"]]
                row["start"] = entry["first_active"]
                row["proof"].append("Preview checked")
                row["sequence"] = entry["pick_sequence"]
                row["fields"] = [*entry["initial_switches"], *entry.get("extra_switches", [])]
                for field in entry["inputs"]:
                    if field["status"] != "opened_cancelled":
                        raise ValueError("Check selection on "+key)
                    row["inputs"].append(dict(
                        input=field["key"], label=field["title"], types=field["types"],
                        control="Assembly", opened=True, rules={}, rule_types={},
                        steps=None if field["stage"]=="Opening" else [field["stage"]],
                        point_check=field.get("point_check")))
            if not all(r["opened"] for r in row["inputs"]):
                raise ValueError("Review unavailable reference on "+key)
            output.append(row)
    return output


def display_steps(command, group):
    """Identify identically labeled options in different groups of one dialog."""
    groups = {
        "law_extension": {"length_law": "Length Law", "angle_law": "Angle Law",
                          "opposite_law": "Side Extension"},
        "through_curves": {"u_rebuild": "Rebuild sections", "v_rebuild": "Rebuild loft"},
        "curve_mesh": {"u_rebuild": "Rebuild primary", "v_rebuild": "Rebuild cross"},
    }.get(command, {})
    steps = []
    for step, action in zip(group["steps"], group["actions"], strict=True):
        prefix = groups.get(action.partition("=")[0])
        steps.append(f"{prefix} › {step}" if prefix else step)
    return steps


def render():
    picks, actions, rules, base, extra, switches = [read(f"{GATE}-{name}.json") for name in (
        "picks", "actions", "rules", "base", "optional", "switches")]
    if len({row["source_sha256"] for row in (picks, actions, rules, base, extra, switches)}) != 1:
        raise ValueError(f"Use the same snapshot for every {GATE} measurement.")
    routes = {}
    for trial in switches["checks"]:
        route = trial["command"], trial["field"], trial["rule"]
        if route in routes:
            raise ValueError(f"Repeated rule trial for {route}")
        routes[route] = trial["active_field"]
    if len(routes) != switches["summary"]["accepted_and_reopened"]:
        raise ValueError("Mismatch in rule acceptance totals.")
    direct = read(GATE+"-direct.json")
    if direct["source_sha256"] != picks["source_sha256"]:
        raise ValueError("Use the two-bore measurements from the reviewed source.")
    for case in direct["cases"]:
        if not (case["committed"] and case["undo_redo"]
                and (case["command"], "face", case["rule"]) in routes):
            raise ValueError("Incomplete direct edit trial")
    curves = read(GATE+"-curves.json")
    if curves["source_sha256"] != picks["source_sha256"]:
        raise ValueError("Use curve measurements from the reviewed source.")
    for case in curves["cases"]:
        if not (case["undo_redo"] and abs(case["preview"] - case["reopened"]) < 1e-5
                and (case["command"], case["field"], case["rule"]) in routes):
            raise ValueError("Incomplete curve pick trial")
    datums, assembly = read(GATE+"-datums.json"), read(GATE+"-assembly.json")
    if not (picks["source_sha256"] == datums["source_sha256"] == assembly["source_sha256"]):
        raise ValueError("The reference and assembly checks must use this build")
    from build_command_review import sources_for
    topics, current = sources_for(GATE)
    rows = []
    entries = picks["commands"]
    for key, command in sorted(entries.items(), key=lambda item:item[1]["title"].casefold()):
        details, report = actions["commands"][key], base["commands"][key]
        if urlsplit(topics[key]).hostname not in ("docs.sw.siemens.com", "blogs.sw.siemens.com"):
            raise ValueError("Check the official topic for "+key)
        proof = [text for field,text in (("reopened","Reopened & previewed"),("committed","Created & undone"),
                                         ("independent","Independent copy")) if field in report]
        for row in command["inputs"]:
            if row.get("rules"):
                row["titles"] = rules["labels"][key + "." + row["input"]]
                if list(row["titles"]) != list(row["rules"]):
                    raise ValueError("Rule names changed for "+key)
        group = extra["commands"].get(key)
        if group:
            dormant = {r["input"]:r for r in command["inputs"] if not r["opened"]}
            if not group["cancelled"] or len(dormant) != len(group["inputs"]) + len(group["residual"]):
                raise ValueError("Conditional rows disagree for "+key)
            ordered_steps = display_steps(key, group)
            for detail in group["inputs"]:
                row = dormant.pop(detail["input"])
                steps = ordered_steps[:detail["after"]]
                if not steps or not detail["opened"] or list(detail.get("titles", {})) != list(detail["rules"]):
                    raise ValueError("Check the recorded mode for "+detail["id"])
                row.update(detail, steps=steps)
            if set(dormant) != set(group["residual"]):
                raise ValueError("Check the untested inputs for "+key)
        captions = {r["input"]:r["label"] for r in command["inputs"] if r["opened"]}
        for row in command["inputs"]:
            if row.get("rules"):
                row["next"] = {name:captions[routes.pop((key, row["input"], name))]
                               for name in row["rules"]}
        rows.append(dict(command, category='part', id=key, ja=details["ja"], proof=proof, svg=svg_for(key), topic=topics[key]))
    if routes:
        raise ValueError(f"Unmatched rule trials {sorted(routes)}")
    columns = [s for item in rows for s in item["inputs"]]
    stats = dict(picks["summary"], at_start=picks["summary"]["opened"], alternate=extra["summary"]["opened"])
    stats["opened"] += stats["alternate"]
    if (len(rows), len(columns), sum(s["opened"] for s in columns)) != (
            stats["commands"], stats["constructed"], stats["opened"]):
        raise ValueError("Command and row counts disagree.")
    additional = other_methods(actions, topics, datums, assembly)
    for row in additional:
        row["ja"] = rules["method_titles_ja"][row["id"]]
    rows.extend(additional)
    if len({row["id"] for row in rows}) != len(rows):
        raise ValueError("Duplicate route")
    stats["methods"] = datums["stats"]["methods"]
    stats["constraints"] = assembly["summary"]["inspected"]
    stats["total"] = sum(i["opened"] for row in rows for i in row["inputs"])
    sheets = {obj:[x["label"] for x in cfg["subtypes"] if x["id"]]
              for obj,cfg in assembly["catalog"]["types"].items()}
    values = dict(rows=rows, rules=rules["rules"], summary=stats, direct=direct["cases"],
                  curves=curves["cases"], segments=curves["segments_xy_mm"], assembly_types=sheets,
                  datum_types=datums["subtypes"], subtypes={**picks["subtypes"], **extra["subtypes"]})
    if GATE == "U21":
        values["snaps"] = rules["snaps"]
        values["updates"] = current
        part = read("U21-part.json")
        if len(part) != 3 or any(trial["source_sha256"] != picks["source_sha256"] for trial in part.values()):
            raise ValueError("Use the U21 part walk from the recorded build at three display scales")
        values["part"] = part["en-light-100"]["checks"]
    if GATE in ("U16", "U20", "U21"):
        trials = {}
        for name in ("sections", "surfaces"):
            measured = read(f"{GATE}-{name}.json")
            if measured["source_sha256"] != picks["source_sha256"]:
                raise ValueError(f"Check the source for the {name} examples")
            for key, check in measured["checks"].items():
                if any(check[stage] != check["reopened"] for stage in ("preview", "accepted", "redone")):
                    raise ValueError(f"Geometry changed during {key}")
                trials[key] = check
        values["trials"] = trials
    if GATE in ("U20", "U21"):
        ids = ("U18", "U19", "U20", "U20") if GATE == "U20" else ("U21",) * 4
        rail, network, layout, picks_at_cursor = [read(prefix + "-" + suffix + ".json")
            for prefix, suffix in zip(ids, ("composite", "network", "extend", "feedback"), strict=True)]
        if any(data["source_sha256"] != picks["source_sha256"]
               for data in (rail, network, layout, picks_at_cursor)):
            raise ValueError("The path and surface examples must use the recorded program")
        solids = {row["name"]: row["volume_mm3"] for row in network["measurements"]}
        areas = {row["edited_mm2"] if GATE == "U21" else row["areas_and_checks"][4]
                 for row in layout["trials"]}
        if len(areas) != 1:
            raise ValueError("Active side extension changed between layouts")
        values["situations"] = dict(
            retained=rail["checks"]["reopened_mm"], edited=rail["checks"]["revised_mm"],
            mesh=round(solids["mesh-03-reopened-input"], 3),
            sweep=round(solids["swept-03-reopen-move"], 3),
            extended=areas.pop(), quick_pick=picks_at_cursor["checks"]["crowded"]["en"])

    source = json.dumps(values, ensure_ascii=False, separators=(",",":")).replace("</", r"<\/")
    page = PAGE.replace("U12", GATE).replace("U11.html", ART+".html")
    content = page.replace("{{data}}",source).replace("{{rev}}",escape(picks["source_sha256"][:12]))
    (HERE/"SELECTION-REVIEW.html").write_text(content, encoding="utf-8", newline="\n")
    print("Selection review",len(rows),"entries",stats["total"],"inputs opened across startup and alternate modes")


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Selection by command · Ascend NX</title><link rel="icon" href="ascend.svg" type="image/svg+xml">
<style>
*{box-sizing:border-box}
:root{--ink:#163445;--muted:#456174;--line:#cddbe2;--accent:#006579;--tint:#e1f4f3;--paper:#fff;--wash:#f1f6f8}
body{margin:0;background:var(--wash);color:var(--ink);font:15px/1.55 "Segoe UI",system-ui,sans-serif}
a{color:#00647c;text-underline-offset:.18em}a:hover{text-decoration-thickness:2px}
h1,h2,h3,p{margin:0}h1,h2{letter-spacing:-.035em}h1{font-size:clamp(24px,4vw,36px)}h2{font-size:26px;line-height:1.18}
h3{font-size:16px}button,input,select{font:inherit;color:inherit}
button,select{cursor:pointer}button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #d17700;outline-offset:1px}
button{border:1px solid var(--line);background:var(--paper);border-radius:5px;padding:6px 11px}
button:hover{background:#e7f2f6}
header{background:#123346;color:white}
.wrap{max-width:1450px;margin:auto;padding:0 4vw}
header .wrap,.brand,.line,.choices,footer,.title,.stats{display:flex;gap:14px;align-items:center;flex-wrap:wrap}
header .wrap{min-height:60px;padding-block:10px}
.brand{font-weight:650;font-size:18px;margin-right:auto;gap:10px}
header a{color:white;font-size:14px;text-decoration:none}header a:hover{text-decoration:underline}
header img{width:30px;height:30px}
.intro{padding:27px 0 17px;display:flex;align-items:flex-end;justify-content:space-between;gap:20px;flex-wrap:wrap}
.intro p{color:var(--muted);max-width:655px}
.stats{gap:21px}.stats b{display:block;font-size:25px;line-height:1.1;color:var(--accent)}.stats div,small{font-size:13px;color:var(--muted)}
.shell{display:grid;grid-template-columns:minmax(282px,.9fr) minmax(0,2.1fr);gap:18px;align-items:start}
aside,article{background:var(--paper);border:1px solid var(--line);border-radius:9px;overflow:hidden}
aside{position:sticky;top:12px;display:flex;flex-direction:column;height:min(76vh,850px)}
.filters{padding:15px;border-bottom:1px solid var(--line);display:grid;gap:9px}
.line{justify-content:space-between;gap:6px}#reset{border:0;color:var(--accent);font-weight:600;padding:3px 6px}
input,select{width:100%;min-width:0;padding:8px 10px;background:var(--paper);border:1px solid #96adbb;border-radius:5px}
#list{overflow:auto;overscroll-behavior:contain;scrollbar-width:thin;scroll-padding-block:6px}
#list button,.option{display:flex;align-items:center;gap:11px;width:100%;text-align:left;border:none;border-radius:0}
#list button{border-bottom:1px solid #edf1f4;border-left:4px solid transparent;padding:10px 12px}
#list button[aria-current=true]{background:var(--tint);border-left-color:var(--accent)}
#list svg{width:26px;height:26px;flex:none}
#list b,#list small{display:block;line-height:1.38}
#list b{font-size:14px;font-weight:600}
#list .count{margin-left:auto;font-variant-numeric:tabular-nums;font-size:13px;color:var(--muted)}
#detail{padding:clamp(15px,2.5vw,32px);overflow-wrap:anywhere;min-height:380px}
.title{gap:13px}.title svg{width:46px;height:46px}.title a{margin-left:auto;font-weight:600}
.where{color:var(--muted);font-size:14px;margin:12px 0;line-height:1.65}
.proof,.tabs,.tags{display:flex;gap:6px;flex-wrap:wrap}.proof span,.tags span{background:#edf3f6;font-size:13px;padding:2px 8px;border-radius:4px}
.proof span{background:#e4f3ec;color:#185c48}
.block{margin-top:22px}.tabs{margin-top:9px;gap:7px}
.tabs button{font-size:14px;min-height:36px}
.tabs button.later{border-style:dashed}.tabs button.later::after{content:' +';color:#075c80;font-weight:700}
.steps{margin:10px 0 15px;background:#e6f4f5;padding:10px 13px;font-size:14px;border-left:3px solid var(--accent)}
.steps summary{font-weight:600;color:#114253}.steps ol{margin:8px 0;padding-left:20px}
.steps li+li{margin-top:4px}.steps p{color:var(--muted);font-size:13px}
.tabs button[aria-pressed=true]{background:#ffdf76;color:#263b45;border-color:#b88218;font-weight:600}
.pickarea{margin-top:15px;padding:16px;border:1px solid var(--line);border-radius:7px;background:#f7fafb}
.picks{display:grid;grid-template-columns:minmax(190px,.85fr) minmax(0,1fr);gap:18px;margin-top:11px;align-items:start}
.options{background:white;border:1px solid var(--line);border-radius:5px;overflow:auto;max-height:364px;scrollbar-width:thin}
.option{font-size:14px;padding:6px 8px;gap:9px}
.option svg{width:24px;height:24px;flex:none}
.option[aria-pressed=true]{background:#006579;color:white}
.option[aria-pressed=true] svg{background:#fff;border-radius:3px}
.types{display:flex;flex-wrap:wrap;gap:6px;margin:7px 0 10px}
.types button{padding:3px 9px;font-size:14px}
.types button[aria-pressed=true]{background:var(--tint);color:#005161;border-color:#078b95}
#subtypes{margin:0 0 12px;font-size:14px;color:var(--muted)}
#mods{margin:7px 0;padding-left:19px;font-size:14px}
.explain{margin-top:13px;font-size:14px;color:var(--muted)}
.active-row{border-left:3px solid #be850e;background:#fff2bf;color:#453810;padding:8px 10px;margin-top:13px;font-size:14px}
.measured{display:grid;grid-template-columns:minmax(140px,208px) 1fr;align-items:center;gap:14px;
  margin-top:17px;padding-top:15px;border-top:1px solid var(--line);font-size:14px}
.measured svg{width:100%;height:auto}.measured p{margin-top:4px}.measured a{font-size:13px}
.example{display:grid;grid-template-columns:120px minmax(0,1fr);gap:14px;background:#edf6f7;padding:12px;margin-top:16px;
border-radius:5px;align-items:center}.example img{display:block;max-width:100%;max-height:135px;object-fit:contain;margin:auto}
.example p{margin:4px 0;font-size:14px}.example a{font-size:13px}.example a:focus-visible{outline:3px solid #15798d}
@media(max-width:640px){.example{grid-template-columns:1fr}.example img{max-height:190px}}
@media(max-width:850px){.measured{grid-template-columns:1fr}.measured svg{max-width:225px}}
details{margin-top:18px;border-top:1px solid var(--line);padding-top:15px}
summary{cursor:pointer;font-weight:600}
details p,.tags{margin-top:8px}
.limit{border-left:3px solid #ce8c22;padding:10px 14px;background:#fff8e6;color:#5d481c;margin-top:20px;font-size:14px}
#empty{padding:16px}footer{padding:20px 0 28px;color:var(--muted);font-size:14px}
[hidden]{display:none!important}
@media(max-width:900px){.shell{grid-template-columns:260px minmax(0,1fr)}.picks{grid-template-columns:1fr}.options{max-height:220px}.title a{margin-left:0}}
@media(max-width:690px){.shell{display:block}aside{position:static;height:auto}#list{max-height:155px}article{margin-top:14px}.intro{padding-top:14px}header .wrap{gap:11px}.brand{width:100%}.stats b{font-size:22px}.stats{gap:14px}.filters{gap:6px;padding:10px}.pickarea{padding:10px}.title svg{width:34px;height:34px}.title h2{font-size:21px}}
@media print{aside,header,footer{display:none}.shell{display:block}article{border:0}.options{max-height:none}.option[aria-pressed=true]{color:#003a4a;border:2px solid}body{background:white}}
</style></head><body>
<header><div class="wrap"><div class="brand"><img alt="" src="ascend.svg"> Ascend NX</div>
<a href="index.html">Design review</a><a href="U10.html">Curve workflow</a><a href="U11.html">Artwork</a>
<a href="U12-COMMANDS.html">All commands</a></div></header>
<main class="wrap">
<section class="intro"><div><h1>Selection by command</h1>
<p>Choose a tool and an input. Compare the rules, types and extra steps that the ellipsis revealed on the test parts.</p></div>
<div class="stats" id="stats"></div></section>
<div class="shell">
<aside><div class="filters"><div class="line"><b id="count" role="status"></b><button id="reset">Reset</button></div>
<input id="query" type="search" autocomplete="off" placeholder="Search tool, rule or input" aria-label="Search commands, rules and inputs">
<select id="category" aria-label="Tool group"><option value="">All tools and methods</option>
<option value="part">Part commands</option><option value="datum">Datum and WCS methods</option>
<option value="assembly">Assembly constraints</option></select>
<select id="kind" aria-label="Filter by input"><option value="">All input states</option>
<option value="rule">With a rule menu</option><option value="short">With a separate pick button</option>
<option value="alternate">With alternate modes</option>
<option value="hidden">With untested inputs</option></select></div>
<div id="list" aria-label="Matching commands"></div></aside>
<article id="detail" aria-label="Command input details"></article></div>
<footer>Build {{rev}} <a href="evidence/U12-picks.json">Startup data</a> <a href="evidence/U12-optional.json">Alternate modes</a> <a href="evidence/U12-datums.json">Datum</a> <a href="evidence/U12-assembly.json">Assembly</a>
<a href="evidence/U12-switches.json">Rule changes</a><a href="evidence/U12-base.json">Geometry trials</a><a href="U12-CHECKS.html">Test browser</a><a href="HANDOVER.html">Handover</a></footer>
</main>
<script>
const data={{data}}, $=id=>document.getElementById(id);
const labels={all:'All types',mixed:'Keep current filter',csys:'CSYS',tangent_angle:'Tangent angle (degrees)',within_feature:'Chain within feature',follow_fillet:'Follow fillet',boundary_only:'Boundary edges only',chain_between:'Chain between',stop_at_intersection:'Stop at intersection',reverse:'Reverse direction'};
const clean=t=>String(t).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const title=t=>labels[t]||String(t).replaceAll('_',' ').replace(/\b\w/g,a=>a.toUpperCase());
const tags=a=>a.map(t=>'<span>'+clean(t)+'</span>').join('');
const stats=data.summary;
$('stats').innerHTML=[[stats.commands,'Part tools'],[stats.methods,'Datum / WCS'],[stats.constraints,'Constraints']].map(([v,n])=>'<div><b>'+v+'</b>'+n+'</div>').join('');
const rows=data.rows;
const get=id=>rows.find(x=>x.id===id);
function destination(){
 let hash=location.hash.slice(1);
 try{hash=decodeURIComponent(hash)}catch{return ['','']}
 if(get(hash))return [hash,''];
 const r=rows.filter(x=>hash.startsWith(x.id+'/')).sort((a,b)=>b.id.length-a.id.length)[0];
 return r?[r.id,hash.slice(r.id.length+1)]:['',''];
}
let active=destination()[0];
let initialRule=new URLSearchParams(location.search).get('rule');
if(!get(active))active='extrude';
function word(s){return s.toLocaleLowerCase().replaceAll('_',' ')}
function entries(obj){return Object.entries(obj||{})}
for(const r of rows){
 r.shown=r.inputs.filter(x=>x.opened).sort((a,b)=>Number(!!a.steps)-Number(!!b.steps));r.hidden=r.inputs.filter(x=>!x.opened);
 const seen=new Set();
 for(const x of r.shown){
  const base=x.input+(r.shown.some(y=>x!==y&&x.input===y.input)?'/'+x.control:'');
  x.slug=base;
  for(let n=2;seen.has(x.slug);n++)x.slug=base+'/'+n;
  seen.add(x.slug);
 }
 r.search=word([r.id,r.title,r.ja,r.query,...(r.fields||[]),...Object.values(r.choices||{}).flat(),...(r.sequence||[]),...r.locations.flat(),...r.separate_actions,
 ...r.inputs.flatMap(x=>[x.input,x.label,...(x.steps||[]),...(x.types||[]),...entries(x.rules).flatMap(([k,v])=>[x.titles[k],...v.map(title),...x.rule_types[k]])])].join(' '));
}
function chooseType(list) {
 const useful=list.filter(k=>k!=='all'&&k!=='mixed');
 function setType(key){
  $('types').innerHTML=list.map(k=>'<button aria-pressed="'+(k===key)+'" data-type="'+clean(k)+'">'+clean(title(k))+'</button>').join('');
  const kind=get(active).category;
  const catalog=kind==='assembly'?data.assembly_types:kind==='datum'?data.datum_types:data.subtypes;
  let subs=catalog[key]||[];
  $('subtypes').textContent=subs.length?subs.join(' · '):key==='all'?'The active tool still checks compatibility.':'No further subtype list on the fixture.';
 }
 $('types').onclick=e=>{const b=e.target.closest('button');if(b){setType(b.dataset.type);$('types').querySelector('[aria-pressed=true]').focus({preventScroll:true})}};
 setType(useful[0]||list[0]);
}
function curveDiagram(t) {
 const x=a=>12+5*a,y=b=>78-5*b;
 const path=data.segments.map(([a,b,c,d],i)=>{
   const on=i<t.input_segments;
   return '<path stroke="'+(on?'#00677c':'#8093a0')+'" stroke-width="'+(on?5:2)+'" '+
    (on?'':'stroke-dasharray="4 4" ')+'d="M'+x(a)+' '+y(b)+'L'+x(c)+' '+y(d)+'"/>';
 }).join('');
 const points=data.segments.map(([a,b])=>'<rect x="'+(x(a)-2.6)+'" y="'+(y(b)-2.6)+'" width="5.2" height="5.2" fill="#163445"/>').join('');
 const seeds=t.clicks_mm.filter(pt=>pt[2]===0).map(([a,b])=>'<circle cx="'+x(a)+'" cy="'+y(b)+'" r="5.5" fill="#ffac36" stroke="#764100" stroke-width="1.3"/>').join('');
 const quantity=t.quantity==='length_mm'?'mm':'mm²';
 const number=Number(t.reopened.toFixed(3));
 const label=t.input_segments+' of 3 segments selected';
 const setup={sweep:'For this open profile, change Solid to Sheet to keep the selection. The guide is 2 mm long.',
   swept:'Use a 2 mm guide normal to the section.',through_curves:'Repeat the picks on a second section 2 mm above the first.',
   extrude:'Extrude a 2 mm sheet.',revolve:'Revolve the sheet 90° around Y.',composite:'The composite retains the selected edges.'};
 return '<svg viewBox="0 0 204 112" role="img" aria-label="'+label+'. Yellow dots show where to click."><rect width="204" height="112" fill="#e3eff3" rx="4"/>'+
  path+points+seeds+'<g fill="#163445" font-size="12" text-anchor="middle"><text x="52" y="100">16</text><text x="132" y="100">16</text><text x="188" y="52">12</text></g></svg>'+
  '<div><h3>'+label+' · '+number+' '+quantity+'</h3><p>Click the first orange dot.'+(t.rule==='Chain'?' Click the second dot to stop before the corner.':'')+
  ' '+setup[t.command]+'</p><p>The solid line shows the selected path. Preview and reopen agreed.</p><a href="evidence/U12-curves.json">Curve measurements in millimeters</a></div>';
}
function showMeasurement(id,field,k){
 const dst=$('measured');
 const curve=data.curves.find(x=>x.command===id&&x.field===field&&x.rule===k);
 if(curve){dst.hidden=false;dst.innerHTML=curveDiagram(curve);return}
 const t=data.direct.find(x=>x.command===id&&x.rule===k);
 dst.hidden=!t;
 if(!t){dst.replaceChildren();return}
 const walls=t.reopened.walls_mm;
 const holes=walls.map(([x,y,r],i)=>{
   const start=25+50*i;
   const changed=i<t.selected_walls;
   return '<circle cx="'+(x+50)+'" cy="'+(30-y)+'" r="'+r+'" fill="#fff" stroke="'+(changed?'#007174':'#5b7281')+'" stroke-width="1.1"/>'+
    (changed?'<circle cx="'+start+'" cy="30" r="5" stroke="#8a4400" fill="none" stroke-width=".75" stroke-dasharray="1.8 1.4"/>':'');
 }).join('');
 const offset=id==='offset_region';
 const values=walls.map(w=>Math.round(w[offset?2:0]*100)/100);
 const qty=t.selected_walls===1?'One bore changed':'Both bores changed';
 const measure=(offset?'Radii after reopening':'Center X coordinates after reopening')+' from left to right are '+values.join(' and ')+' mm.';
 dst.innerHTML='<svg viewBox="-1 -1 102 62" role="img" aria-label="'+clean(qty+'. '+measure)+'"><rect width="100" height="60" rx="1" fill="#e3eff3" stroke="#607c88" stroke-width=".8"/>'+holes+'</svg>'+
  '<div><h3>'+qty+'</h3><p>On a 100 × 60 × 10 mm plate, click the left bore. '+
  (offset?'Offset its wall by 2 mm.':'Translate by 2 mm along X.')+' Dashed circles mark the original positions of the edited walls.</p><p>'+
  clean(measure)+'</p><a href="evidence/U12-direct.json">Measurements from preview and reopen</a></div>';
}
function example(id,field,rule){
 const dst=$('example'),trials=data.trials;
 if(!dst)return;
 dst.hidden=true;
 dst.replaceChildren();
 if(!trials)return;
 const show=(title,photo,detail,result,when)=>{
  const page=photo.split('-')[0]+'.html';
  const file='evidence/'+photo+'.png';
  dst.innerHTML='<a href="'+file+'" aria-label="Open the full-size command example"><img src="'+file+'" alt="'+clean(title)+'"></a>'+
    '<div><h3>'+clean(title)+'</h3><p>'+clean(detail)+'</p><p><b>'+clean(result)+'</b> '+clean(when)+'</p>'+
    '<a href="'+page+'">See the full example</a></div>';
  dst.hidden=false;
 };
 const pick=(key,title,photo,detail)=>{
  const t=trials[key],area=t.quantity==='area_mm2';
  show(title,photo,detail,Number(t.reopened.toFixed(3))+(area?' mm²':' mm³'),'after native reopen');
 };
 const scenario=data.situations;
 if(data.part&&id==='extrude'&&rule==='Infer')show('Pick a separate line inside a mixed sketch','U21-08-open-line',
  'Click the 20 mm line away from the circle and tangent. Keep Infer Curves, set End to 5 mm and inspect the highlighted section.',
  data.part.line_sheet.area_mm2+' mm²','on one flat sheet. Complete Section still takes the full sketch.');
 if(scenario){
  if(id==='composite'&&rule==='Feature')show('Remove one segment','U18-partial-panel',
   'Pick an 8 + 6 + 6 mm rail as one feature. Shift-click the last segment. Check both remaining names before OK.',
   scenario.retained+' mm','after reopen. A parent edit changed the length to '+scenario.edited+' mm.');
  if(id==='composite'&&rule==='Single')show('Choose one overlapping rim','U18-rims-en',
   'Pause over the bore before clicking. In QuickPick, choose Circle and inspect the two candidates. Select just one rim.',
   scenario.quick_pick.rims+' of '+scenario.quick_pick.candidates,'in this separate QuickPick example, before activating a command.');
  if(id==='curve_mesh'&&field==='guides'&&rule==='Connected')show('Start from an existing rail','U19-mesh-02-north-dialog',
   'Reverse a mismatched rail first. Activate Origin rail and pick the original connected guide. The first patch moves to the northwest quadrant.',
   scenario.mesh+' mm³','after reopening the wrapped mesh.');
  if(id==='swept'&&field==='sections'&&rule==='Connected')show('Move the seam with its ring','U19-swept-03-reopen-move-dialog',
   'Set Seam % to 25 on the second circle. Accept and reopen. Move that row up. The first circle in the list should now show 25.',
   scenario.sweep+' mm³','with the section order changed.');
  if(id==='extend_sheet'&&rule==='Single')show('Keep the rim accessible','U20-ja-dark-left-panel',
   'Select one free edge on a 20 × 10 mm sheet. The panel shows the area at 5 mm. Use Show Result and set Distance to 6 mm.',
   scenario.extended+' mm²','for the edited side. A click on the internal seam keeps the previous result.');
 }
 if(id==='extrude'&&rule==='region_pick')pick('region','Inside a divided plate','U13-region',
   'Hover in the 16 × 24 mm bay. The highlighted area excludes a 6 mm hole. Click and extrude by 5 mm.');
 if(id==='extrude'&&rule==='Tangent')pick('members','Retarget one selected rail','U13-member',
   'On a second example, use a right-click to change one connected set to Tangent and keep the other line. The initial sheet was '+trials.members.initial+' mm².');
 if(id==='through_curves'&&field==='sections'&&rule==='Chain')pick('stations','Two features per section','U14-joined',
   'For a second example, join a 12 mm line and a 6 mm return at each level. Set the stations 20 mm apart. The model keeps all four parents.');
 if(id==='thicken'&&field==='wall'&&rule==='Tangent faces')pick('wall','One pick, two faces','U15-wall',
   'Select one of the two coplanar patches. The sharp corner stops the set. Offset the two selected faces by 2 mm.');
 if(id==='law_extension'&&rule==='Loop')pick('inner','Inside rim','U15-loop',
   'Use Vector (ABS Z), Constant at 3 mm. Select the top face, then the circular rim.');
 if(id==='law_extension'&&rule==='Perimeter')pick('outer','Outside rim','U15-perimeter',
   'Use Vector (ABS Z), Constant at 3 mm. Remove the previous loop first, then pick the same top face for its four exterior edges.');
 if(id==='chamfer'&&['Single','Tangent'].includes(rule))pick('detail','Use two rules together','U15-rim',
   'Keep Tangent active for both picks. Right-click the bore rim and use Edit Selection to change only that group to Single Curve.');
 if(id==='extend_sheet'&&rule==='Connected')pick('extend','Stop at the internal seam','U15-rim-row',
   'One free edge gave '+trials.extend.single_side+' mm². Connected found all six boundary edges and excluded the seam.');
 if(id==='extract_geometry'&&field==='face'&&['Connected faces','Faces'].includes(rule))pick('extract','Keep one face','U15-extract',
   'Collect seven connected faces, then right-click the bottom face and change that collection to a single face.');
}
function input(row,i) {
 let box=row.shown[i];
 $('tabs').innerHTML=row.shown.map((x,j)=>'<button class="'+(x.steps?'later':'')+'" title="'+(x.steps?'After changing the command options':'On opening')+'" data-row="'+j+'" aria-pressed="'+(j===i)+'">'+clean(x.label)+(row.shown.some(y=>x!==y&&x.label===y.label)&&x.steps?' · '+clean(x.steps.slice(-1)[0]):'')+'</button>').join('');
 if(!box){
   $('tabs').innerHTML='<small>No reference row was exposed for this method. Use the command controls shown below.</small>';
   $('pick').hidden=true;
   return;
 }
 $('pick').hidden=false;
 const ruleKeys=Object.keys(box.rules);
 const steps=box.steps?'<details open class="steps"><summary>How this input appeared</summary><ol>'+
 box.steps.map(s=>'<li>'+clean(s)+'</li>').join('')+'</ol><p>This is the sequence used during the check. Earlier steps may also test other options. It may be possible to reach this input in fewer steps.</p></details>':'';
 const panel=$('pick');
 panel.innerHTML='<div class="line"><h3>'+clean(box.label)+'</h3><small>'+(ruleKeys.length?'OK · Reopen · Cancel checked':'Options opened · Cancel checked')+'</small></div>'+steps+'<div class="'+(ruleKeys.length?'picks':'block')+'">'+
 (ruleKeys.length?'<div class="options" id="rules"></div>':'')+
 '<div><h3>Type filter</h3><div id="types" class="types"></div><div id="subtypes"></div><h3 id="heading">Selection intent</h3><ul id="mods"></ul><p id="next" role="status" class="active-row" hidden></p><p id="note" class="explain"></p></div></div>';
 if(ruleKeys.length) {
  panel.insertAdjacentHTML('beforeend','<div id="measured" class="measured" hidden></div>');
  if(data.trials)panel.insertAdjacentHTML('beforeend','<div id="example" class="example" hidden></div>');
  function showRule(k) {
   showMeasurement(row.id,box.input,k);
   example(row.id,box.input,k);
   for(const button of $('rules').children)button.setAttribute('aria-pressed',button.dataset.rule===k);
   chooseType(box.rule_types[k]);
   $('heading').textContent='Additional settings';
   $('mods').innerHTML=box.rules[k].map(m=>'<li>'+clean(title(m))+'</li>').join('');
   const options=box.rules[k];
   const notes=[];
   const next=box.next[k];
   $('next').hidden=false;
   $('next').innerHTML=k==='All faces'?'After OK, the entire body supplies the faces. No seed face is needed.':
    (next===box.label?'After OK, continue in ':'After OK, the input switches to ')+'<strong>'+clean(next)+'</strong>.';
   if(next!==box.label||k==='section_face'||k==='region_pick')notes.push('Use Selection Options on the viewport bar to inspect the active rule without reselecting an input.');
   if(k==='Coaxial faces')notes.push('Pick a cylindrical, conical or toroidal face.');
   if(k==='Equal radius')notes.push('Pick a cylindrical or spherical face.');
   if(['pull_face','move_face','offset_region'].includes(row.id)&&k!=='Faces')notes.push('The suggested top face clears when you choose this rule. An incompatible explicit pick stays selected until you change it.');
   if(['Face edges','Perimeter','Outer edges of faces'].includes(k))notes.push('Click a face to collect its edges.');
   if(k==='section_face')notes.push('Select a planar face to take its boundary and normal.');
   if(k==='region_pick')notes.push(data.trials?'Hover inside a visible closed profile. Click to confirm the region. Select a source explicitly to restrict the search.':'Click inside a closed profile.');
   if(k==='Chain'&&box.input!=='edges')notes.push('Pick the first and last curves of the chain.');
   if(k==='Group')notes.push('Choose a feature group or one of its curves.');
   if(k==='Infer')notes.push('Hover first to check whether the preview shows a full profile, edge or planar face.');
   if(k==='Region')notes.push('Choose a seed face and then the faces where the region should stop.');
   if(k==='Region boundary faces')notes.push('Choose a supporting face, boundary curves and an inside point.');
   if(options.includes('stop_at_intersection'))notes.push('With Stop at Intersection enabled, click within the span you want to keep.');
   if(options.includes('chain_between')&&options.includes('stop_at_intersection'))notes.push('Choose either Chain Between or Stop at Intersection.');
   if(row.id==='law_extension'&&k==='Feature')notes.push('Collect usable edges on the selected feature.');
   if(box.input==='edges'&&k==='Chain')notes.push('On a body with faces, pick the supporting face first. Then select the first and last edges.');
   if(box.input==='edges'&&k==='Loop')notes.push('On a body with faces, pick the supporting face first. Then select an edge on the desired loop.');
   if(k==='Adjacent only')notes.push('The seed face is excluded.');
   if(k==='Adjacent faces')notes.push('The seed face is included along with its neighbors.');
   if(row.id==='composite')notes.push('Composite Curve keeps complete edges. It cannot trim at an intersection.');
   if(['sweep','swept','through_curves','curve_mesh'].includes(row.id)){
     if(!data.trials)notes.push('Each station uses edges from one feature.');
     else if(k==='Chain')notes.push('An unambiguous open path can join separate curve features in one row. Check the order and direction before adding another row.');
   }
   if(data.trials&&row.id==='law_extension'){
    if(k==='Loop')notes.push('Choose the supporting face, then a rim on that face.');
    notes.push('Use one owner for the base selection.');
   }
   if(data.trials&&row.id==='thicken'&&box.input==='wall')notes.push('With multiple possible sources, pick a face or a sheet explicitly. Review the grown faces in the list.');
   if(data.trials&&row.id==='extend_sheet')notes.push('Choose a free boundary. A shared seam cannot extend.');
   $('note').textContent=notes.join(' ')||(options.length?'Options depend on the active rule.':'No extra switches were shown for this rule.');
  }
  $('rules').innerHTML=ruleKeys.map(k=>'<button class="option" data-rule="'+clean(k)+'">'+
   data.rules[k==='Feature'&&['edges','target'].includes(box.input)?'Feature edges':k]+clean(box.titles[k])+'</button>').join('');
  $('rules').onclick=e=>{const b=e.target.closest('button');if(b)showRule(b.dataset.rule)};
  let term=word($('query').value.trim());
  const requested=initialRule;
  initialRule=null;
  const startup=data.part&&row.id==='extrude'&&box.input==='section'&&ruleKeys.includes('Infer')?'Infer':ruleKeys[0];
  showRule(ruleKeys.includes(requested)?requested:ruleKeys.find(k=>term&&word([box.titles[k],...box.rules[k].map(title)].join(' ')).includes(term))||startup);
  let option=$('rules').querySelector('[aria-pressed=true]');
  $('rules').scrollTop=Math.max(0,option.offsetTop-$('rules').firstChild.offsetTop-38);
 } else {
  chooseType(box.types);
  $('note').textContent=box.point_check?(box.point_check.filter_offered?'Point references can be used for unlocked alignment.':'With rotation locked, a point alone has no direction. Choose an axis or plane.'):'No multi-rule list appeared for this input. Use its type filter or named references where available.';
   if(box.snap_modes&&data.snaps){
    $('heading').hidden=false;
    $('heading').textContent='Snap Point';
    $('mods').innerHTML=box.snap_modes.map(key=>{
      const item=data.snaps[key];
      return '<li class="line">'+item.svg.replace('<svg ','<svg width="22" height="22" ')+
       '<span>'+clean(item.name)+' · '+clean(item.ja)+'</span></li>';
    }).join('');
    $('note').textContent='Use the three dots to choose a snap or open Selection Options. Alt bypasses snapping for one placement. Release a linked row to move it freely.';
   }
 }
}
function moreInfo(row) {
 let result='';
 if(data.updates?.[row.id]){
  const review=data.updates[row.id];
  const step={plane:'01','plane/inferred':'01','plane/offset':'02',sketch:'03',line:'04',studio_spline:'07',extrude:'12'}[row.id];
  const destination=step?'U21-WALK.html#en-'+step:'U21.html';
  const compare=row.id==='studio_spline'?' · <a href="U21-SPLINES.html">Compare fitted curves ↗</a>':'';
  result+='<div class="block"><h3>U21 workflow</h3><p>'+clean(review.observed)+'</p><p>'+
    clean(review.gap)+'</p><a href="'+destination+'">'+(step?'Inspect the click':'Design review')+' ↗</a>'+compare+'</div>';
 }
 if(data.trials){
  const current=data.situations&&({
   composite:['U18','Retarget a picked segment or filter an overlap'],
   curve_mesh:['U19','Choose the network origin'],
   swept:['U19','Reorder a section with a seam'],
   extend_sheet:['U20','Check a free edge and the distance label']
  })[row.id];
  if(current)result+='<p class="block"><a href="'+current[0]+'.html">'+current[1]+' ↗</a></p>';
  const review=['extrude','revolve'].includes(row.id)?['U13','Pick an inside region or change a collection']:
   ['sweep','swept','through_curves','curve_mesh'].includes(row.id)?['U14','Add, reverse or replace a section']:
   ['law_extension','thicken','fillet','chamfer','extract_geometry','extend_sheet'].includes(row.id)?['U15','Check face and edge membership']:
   row.category==='assembly'?['U17','Inspect the mirrored pin example']:null;
  if(review)result+='<p class="block"><a href="'+review[0]+'.html">'+review[1]+' ↗</a></p>';
 }
 if(row.sequence?.length)result+='<div class="block"><h3>Preview on the assembly fixture</h3><ol>'+
 row.sequence.map(x=>'<li>'+clean(x)+'</li>').join('')+'</ol><p class="explain">The test used two occurrences of one plate and a cylindrical sleeve. The preview was cancelled.</p></div>';
 if(row.fields?.length)result+='<div class="block"><h3>Command controls</h3><div class="tags">'+tags(row.fields)+'</div></div>';
 if(row.choices&&Object.keys(row.choices).length)result+='<div class="block"><h3>Available settings</h3>'+
 entries(row.choices).map(([name,items])=>'<p class="explain"><b>'+clean(name)+'</b> · '+clean(items.join(' · '))+'</p>').join('')+'</div>';
 if(row.branches?.length)result+='<div class="block"><h3>When options change</h3>'+
 row.branches.map(([when,fields])=>'<p class="explain"><b>'+clean(when.join(' & '))+'</b> '+clean(fields.join(' · '))+'</p>').join('')+'</div>';
 return result;
}
function show(row) {
 const host=$('detail');
 if(!row){host.innerHTML='<h2>No matching command</h2><p class="explain">Clear the input filter or <a href="U12-COMMANDS.html?find='+encodeURIComponent($('query').value)+'">search the full command list</a> for datum methods, assembly and other tools.</p>';return}
 active=row.id;
 host.innerHTML='<div class="title">'+row.svg+'<div><h2>'+clean(row.title)+'</h2><small lang="ja">'+clean(row.ja||row.id)+'</small></div><a href="'+clean(row.topic)+'" target="_blank" rel="noopener">Siemens reference ↗</a></div>'+
 '<p class="where">'+(row.locations.map(p=>clean(p.join(' › '))).join('<br>')||'Use Command Finder')+'</p>'+
 '<div class="proof">'+tags(row.proof)+'</div>'+
 '<section class="block"><h3>Choose an input</h3>'+(row.shown.some(x=>x.steps)?'<small>+ shows an input reached by changing options. Choose it to see the steps.</small>':'')+'<div id="tabs" class="tabs"></div></section>'+
 '<section class="pickarea" id="pick"></section>'+
 moreInfo(row)+
 (row.separate_actions.length?'<div class="block"><h3>Other pick buttons</h3><div class="tags">'+tags(row.separate_actions)+'</div></div>':'')+
 (row.hidden.length?'<details '+($('kind').value==='hidden'?'open':'')+'><summary>'+row.hidden.length+' hidden or disabled inputs · untested</summary><p>These internal fields were never presented for selection. Extrude uses its end object and direction inputs. Resize Blend offers Selected and Connected, so the mirror plane is inactive.</p><div class="tags">'+tags(row.hidden.map(x=>x.label+' ('+x.input+')'))+'</div></details>':'')+
 '<div class="limit"><strong>Scope of this check</strong><br>The checks cover menu access and cancellation on synthetic fixtures. References can become unavailable after a pick. A preview or an available type does not establish a saved result. Additional option combinations and comparison in a live NX role remain open.</div>'+
 '<p class="explain">For feedback, note the tool, ribbon tab, yellow row, rule and the pick that should behave differently. <a href="U12.html#feedback-title">Open the review form</a>.</p>';
 $('tabs').onclick=e=>{const b=e.target.closest('button');if(b){input(row,+b.dataset.row);location.hash=row.id+'/'+row.shown[+b.dataset.row].slug;$('tabs').querySelector('[aria-pressed=true]').focus({preventScroll:true})}};
 const target=destination();
 const term=word($('query').value.trim());
 let pick=term?row.shown.findIndex(x=>word([x.label,x.input,...Object.values(x.titles||{}),...(x.steps||[])].join(' ')).includes(term)):-1;
 if(pick<0&&target[0]===row.id&&target[1])pick=row.shown.findIndex(x=>x.slug===target[1]);
 if(pick<0&&$('kind').value==='alternate')pick=row.shown.findIndex(x=>x.steps);
 if(pick<0)pick=row.shown.findIndex(x=>Object.keys(x.rules).length);
 input(row,Math.max(0,pick));
}
function update(visible=false) {
 const search=word($('query').value.trim()), kind=$('kind').value;
 const matches=rows.filter(r=>(!$('category').value||r.category===$('category').value)&&search.split(/\s+/).every(v=>r.search.includes(v))&&
   (!kind||kind==='rule'&&r.shown.some(x=>Object.keys(x.rules).length)||kind==='short'&&r.separate_actions.length||kind==='alternate'&&r.shown.some(x=>x.steps)||kind==='hidden'&&r.hidden.length));
 if(matches.length&&!matches.some(r=>r.id===active))active=matches[0].id;
 $('count').textContent=matches.length+' of '+rows.length+' entries';
 $('list').innerHTML=matches.map(r=>'<button aria-current="'+(r.id===active)+'" data-key="'+clean(r.id)+'">'+r.svg+
 '<span><b>'+clean(r.title)+'</b><small lang="ja">'+clean(r.ja||r.id)+'</small></span><span class="count" title="Dialogs opened">'+r.shown.length+'</span></button>').join('')||'<div id="empty">No results</div>';
 show(matches.find(r=>r.id===active));
 const current=$('list').querySelector('[aria-current=true]');
 if(current&&visible)$('list').scrollTop=Math.max(0,current.offsetTop-$('list').firstChild.offsetTop-48);
}
$('list').onclick=e=>{const b=e.target.closest('button');if(!b)return;
 const old=$('list').querySelector('[aria-current=true]');if(old)old.setAttribute('aria-current','false');
 b.setAttribute('aria-current','true');show(get(b.dataset.key));location.hash=b.dataset.key;
 if(innerWidth<=690)$('detail').scrollIntoView({block:'nearest'})};
function reset(id){active=id;$('category').value='';$('query').value='';$('kind').value='';update(true)}
$('reset').onclick=()=>{reset('extrude');location.hash=active};
$('category').onchange=$('kind').onchange=()=>update(true);
$('query').oninput=()=>update(true);
window.onhashchange=()=>{
 const [key,step]=destination(),row=get(key);
 if(!row)return;
 // Two examples may use the same rule and differ only in the fragment.
 // In that case the browser reuses this document and no load event fires.
 if(active!==key){
  initialRule=new URLSearchParams(location.search).get('rule');
  reset(key);
  return;
 }
 const i=row.shown.findIndex(x=>x.slug===step);
 if(i>=0&&$('tabs').querySelector('[aria-pressed=true]')?.dataset.row!==String(i))input(row,i);
};
update(true);
</script>
</body></html>
"""


if __name__ == "__main__":
    if "--art" in sys.argv:
        capture()
    render()
