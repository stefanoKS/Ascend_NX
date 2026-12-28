"""Rebuild the icon index from the live registry using the pinned Python at project root."""
import FreeCAD  # Initializes the host before importing the GUI.
from html import escape as e
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT),str(ROOT.parent.parent/"src"),str(ROOT.parent.parent)]

from ui.window import NAMES, TABS
from ui.shell.ribbon import paths
from ui.tool_icons import gallery_data, selection_gallery_data
from ui.shell.view_toolbar import gallery_data as view_gallery


def render():
    gate = next((g for g in ("U21", "U20", "U16", "U12") if "--" + g.lower() in sys.argv), None)
    art = gate if gate in ("U16", "U20", "U21") else "U11"
    if gate is None:
        raise SystemExit("Use --u21 to refresh the current icon library. U3 stays archived.")
    from verification.snapshot import fingerprint
    from build_command_review import load, symbol, titles
    actions, choices = load(gate+"-actions.json"), load(gate+"-rules.json")
    source = fingerprint(ROOT.parent.parent)
    optional = load(gate+"-optional.json")
    if any(row["source_sha256"] != source for row in (actions, choices, optional)):
        raise ValueError("Choose the application build that produced the command evidence")
    routes = paths(TABS,NAMES)
    primary = gallery_data()
    assert {r["id"] for r in primary} == set(NAMES)
    assert all(not row["diagnostics"] and not row["fallback"] for row in primary)
    groups = [
        ("Selection bar",selection_gallery_data()),
        ("View bar",view_gallery()),
        ("Commands",sorted(primary,key=lambda r:NAMES[r["id"]].casefold())),
    ]
    for family in ("Datum and WCS", "Assembly constraints", "Boolean operations"):
        items = []
        for key in actions["opened"]:
            category = ("Assembly constraints" if key.startswith("constraint/") else
                        "Boolean operations" if key.startswith("boolean/") else "Datum and WCS")
            if family == category:
                name = titles(key, {}, actions)[0]
                items.append(dict(id=key, name=name, family=family, svg=symbol(key)))
        groups.append((family,items))
    rule_names, aliases = {}, {"Region": {"Region of Faces"}}
    extra = [field.get("titles", {}) for tool in optional["commands"].values()
             for field in tool["inputs"]]
    for labels in [*choices["labels"].values(), *extra]:
        for name, title in labels.items():
            aliases.setdefault(name, set()).add(title)
            if name != "Feature" or title == "Feature Curves":
                rule_names.setdefault(name, title)
    rule_names["Feature edges"] = "Feature Edges"
    aliases["Feature"].discard("Feature Edges")
    if set(choices["rules"]) != set(rule_names):
        raise ValueError("The recorded rule captions and artwork must match")
    groups.append(("Selection rules", [dict(id=key, name=rule_names.get(key, key.title()),
                                           aliases=" ".join(sorted(aliases.get(key, ()))),
                                           family="Selection rules", svg=svg)
                                       for key,svg in choices["rules"].items()]))
    if gate == "U21":
        groups.append(("Snap Point", [dict(id="snap/" + key, name=item["name"],
                                             aliases=item["ja"]+" Studio Spline", family="Snap Point",
                                             svg=item["svg"]) for key,item in choices["snaps"].items()]))
    total = sum(len(data) for _,data in groups)
    parts = [
        '<details class="galleryControls sheet" id="tools"><summary>Explore the icon library</summary>',
        '<p>Find a tool by name, ribbon location or command ID. The selection and view bars also show shared commands.</p>',
        '<div class="iconActions"><input id="iconFilter" class="filter" type="search" aria-label="Search icons" placeholder="Try Extrude, Datum or Pan">',
        '<select id="iconArea" aria-label="Command location"><option value="">All locations</option>',
        *[f'<option>{title}</option>' for title,_ in groups],
        '</select><span id="iconCount" role="status">'+str(total)+' results</span></div>',
        '<div class="gallery">',
    ]
    for area, data in groups:
        for row in data:
            key = row["id"]
            name = row.get("name",NAMES.get(key,key))
            where = routes.get(key,())
            detail = area if area!="Commands" else (
                " › ".join(where[0]) if where else row["family"]
            )
            all_routes = " • ".join(" › ".join(r) for r in where)
            ja = choices["method_titles_ja"].get(key, actions["commands"].get(key,{}).get("ja",""))
            title = name + " · " + key + (" · "+all_routes if all_routes else "")
            parts.append(
                f'<div class="tool" data-area="{e(area)}" title="{e(title)}">'
                + row["svg"].replace("<svg ",'<svg aria-hidden="true" ',1)
                + f'<b>{e(name)}</b><small>{e(detail)}</small>'
                + f'<span class="hidden">{e(key)} {e(ja)} {e(row["family"])} {e(all_routes)} {e(row.get("aliases",""))}</span></div>'
            )
    parts.append("</div></details>")
    result = dict(source_sha256=source, total=total, groups={k:len(v) for k,v in groups},
                  html="\n".join(parts))
    (ROOT/"evidence"/(art+"-gallery.json")).write_text(
        json.dumps(result, indent=2, ensure_ascii=False)+"\n", encoding="utf-8",newline="\n")
    print("Gallery",[(title,len(rows)) for title,rows in groups])


if __name__=="__main__":
    render()
