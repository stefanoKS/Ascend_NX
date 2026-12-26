"""Rebuild the icon index from the live registry using the pinned Python at project root."""
from html import escape as e
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent.parent))
import FreeCAD  # Loads the same Qt and installed geometry modules as the desktop app.

from ui.window import NAMES, TABS
from ui.ribbon import paths
from ui.tool_icons import gallery_data, selection_gallery_data
from ui.view_toolbar import gallery_data as view_gallery


def render():
    routes = paths(TABS,NAMES)
    primary = gallery_data()
    assert {r["id"] for r in primary} == set(NAMES)
    assert all(not row["diagnostics"] and not row["fallback"] for row in primary)
    groups = [
        ("Selection bar",selection_gallery_data()),
        ("View bar",view_gallery()),
        ("Commands",sorted(primary,key=lambda r:NAMES[r["id"]].casefold())),
    ]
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
            title = name + " · " + key + (" · "+all_routes if all_routes else "")
            parts.append(
                f'<div class="tool" data-area="{e(area)}" title="{e(title)}">'
                + row["svg"].replace("<svg ",'<svg aria-hidden="true" ',1)
                + f'<b>{e(name)}</b><small>{e(detail)}</small>'
                + f'<span class="hidden">{e(key)} {e(row["family"])} {e(all_routes)}</span></div>'
            )
    parts.append("</div></details>")
    (ROOT/"gallery.inc").write_text("\n".join(parts),encoding="utf-8",newline="\n")
    print("Gallery",[(title,len(rows)) for title,rows in groups])


if __name__=="__main__":
    render()
