"""Create the offline base-command ledger from measurements and the last register audit."""
from html import escape as e
import json
from pathlib import Path
import re

BASE = Path(__file__).resolve().parent
audit = json.loads((BASE/"evidence/B0.json").read_text(encoding="utf-8"))
exchange = json.loads((BASE/"evidence/B0-nx.json").read_text(encoding="utf-8"))
nx_rows = exchange["returned"]["measurements"]
historical = []
for line in (BASE.parent/"COVERAGE.md").read_text(encoding="utf-8").splitlines():
    if line.startswith("## "):
        group = line[3:]
    if line.startswith("| "):
        cols = [item.strip() for item in line.split("|")[1:-1]]
        if len(cols) == 5 and cols[1] in {"M0", "M1", "M2", "M3", "M4"}:
            historical.append([group, *cols])

sheets = {
    "Swept": "SELECTION", "Sweep Along Guide": "SELECTION", "Through Curves": "WINDOWS",
    "Through Curve Mesh": "WINDOWS", "Law Extension": "LAW", "Thicken": "ICONS",
    "Extrude": "EXTENT", "Revolve": "EXTENT", "Hole": "HOLE", "Threaded Hole": "HOLE",
    "Edge Blend": "SELECTION", "Chamfer": "SELECTION", "Sketch": "WINDOWS",
    "Mirror": "MIRROR", "Mirror Geometry": "MIRROR", "Mirror Feature": "MIRROR",
    "Pattern Feature": "PATTERN", "Pattern Geometry": "PATTERN", "Pattern Body": "PATTERN",
    "Shell": "WALL", "Draft": "WALL", "Draft Faces": "WALL", "Boolean": "BASE",
    "Unite": "BASE", "Import STEP": "STEP", "Export STEP": "STEP",
    "Open UR10e": "ROBOT", "Inverse Kinematics": "ROBOT", "Quick Trim": "WINDOWS",
    "Shell Selected Faces": "WALL",
}
focus = ("Swept", "Through Curves", "Through Curve Mesh", "Law Extension", "Thicken")


def link(title):
    ref = sheets.get(title, "")
    return f'<a href="OPTIONS.html#{ref.lower()}">Read option checks</a>' if ref else ""


def format_measure(v):
    if not v:
        return "No B-rep measurement for this trial"
    values = []
    for key, label in (("solids", "solid"), ("faces", "face"), ("edges", "edge"),
                       ("mm", "mm edge length"), ("mm2", "mm²"), ("mm3", "mm³")):
        if key in v and v[key] is not None:
            if key == "mm3" and not v.get("solids"):
                continue
            if key in {"solids", "faces", "edges"} and v[key] != 1:
                label += "s"
            values.append(f"{v[key]:,.6g} {label}")
    return " · ".join(values)


def fixture_link(test):
    parts = test.split(".")
    for end in range(len(parts)-1, 0, -1):
        path = "/".join(parts[:end]) + ".py"
        if (BASE.parent.parent/path).is_file():
            caption = parts[-1].removeprefix("test_").replace("_", " ")
            if test == "verification.base_trials.fixture":
                caption = "shared benchmark example"
            return (f'<p class="fixture">Source example · <a href="../../{e(path)}" '
                    f'title="{e(test)}">{e(caption[:1].upper()+caption[1:])}</a></p>')
    raise ValueError(f"Missing test source for {test}")


def return_check(key, title, native):
    if title not in focus:
        return ""
    row = nx_rows[key]
    picture = f"evidence/b0-{key}.png"
    if not (BASE/picture).is_file() or row["source_test"] != native["test"]:
        raise ValueError(f"Check the independent reference and example for {key}")
    checks = [("Area", row["area_difference_mm2"], "mm²"),
              ("Volume", row["volume_difference_mm3"], "mm³"),
              ("Centroid", row["centroid_difference_mm"], "mm")]
    metrics = "".join(f"<span>{name} <b>{number:.4g} {unit}</b></span>"
                      for name, number, unit in checks if number is not None)
    return f"""<aside class="exchange">
<a href="{picture}" aria-label="Open the {e(title)} command screenshot"><img alt="{e(title)} in Ascend NX" src="{picture}"></a>
<div><strong>NX 2406 · AP242 to AP214</strong>
<p>Absolute differences for the returned {e(row['kind'])}, compared with the original test shape.</p>
<div class="changes">{metrics}</div><a href="evidence/B0-nx.json">Measurements</a>
 · <a href="{picture}">Full example screen</a></div></aside>"""


def live(key, obj):
    opened = "fields" in obj
    native, created = obj.get("reopened"), obj.get("committed")
    tags = ["catalog"]
    lines = []
    if opened:
        tags.append("opened")
        lines.append("Opened the part command and inspected its fields.")
    else:
        tags.append("other")
        lines.append("Listed by the command catalog. See the workflow review for separate tests.")
    if created is not None:
        tags.append("created")
        lines.append("Created, measured and undid the new result. "+format_measure(created))
    if obj.get("independent"):
        lines.append("Verified a separate native copy. This action leaves no editable feature.")
    if native:
        tags.append("native")
        lines.append("Saved and reopened an existing feature, checked its edit preview and cancelled.")
        lines.append(format_measure(native["measure"]))
    title = obj["title"]
    if title in focus:
        tags.append("focus")
    result = ("Reopened" if native else "Independent copy" if obj.get("independent") else
              "Opened" if opened else "Catalog only")
    routes = [" → ".join(r) for r in obj["paths"]]
    groups = [r[0] for r in obj["paths"]] or ["No ribbon route"]
    locations = "<br>".join(map(e, routes)) or "Outside the audited ribbon routes"
    names = [k.replace("_"," ") for k in obj.get("fields",[])]
    field_info = (f'<p><b>{len(names)} registered fields</b> including conditional controls</p>'
                  '<div class="pills">'+''.join(f"<span>{e(n)}</span>" for n in names)+'</div>') if names else ""
    content = "".join("<p>"+e(line)+"</p>" for line in lines)
    if native:
        content += fixture_link(native["test"])
    content += return_check(key, title, native)
    return f"""<details id="tool-{e(key)}" data-modes="{' '.join(tags)}" data-groups="{e('|'.join(groups))}">
<summary><strong>{e(title)}</strong><span>{locations}</span><em>{result}</em></summary>
<div class="body"><code>{e(key)}</code>{content}{link(title)}{field_info}</div></details>"""


def historic(row):
    group, key, stage, name, status, note = row
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", note).replace("&#124;", "|")
    return f"""<details data-modes="old {status.lower()}" data-groups="{e(group)}">
<summary><strong>{e(name)}</strong><span>{e(group)} · {key} · {stage}</span><em>{status}</em></summary>
<div class="body"><p>{e(text)}</p><a href="../COVERAGE.md">Open historical evidence</a> {link(name)}</div></details>"""


groups = {p[0] for obj in audit["commands"].values() for p in obj["paths"]}
groups.update(row[0] for row in historical)
groups.add("No ribbon route")
options = "".join(f"<option>{e(k)}</option>" for k in sorted(groups))
items = "".join(live(k,v) for k,v in sorted(audit["commands"].items(), key=lambda p:p[1]["title"].casefold()))
old = "".join(map(historic, historical))
by_title = {entry["title"]: key for key, entry in audit["commands"].items()}
jumps = "".join(f'<a href="#tool-{e(by_title[name])}">{e(name)}</a>' for name in focus)
s = audit["summary"]
body = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Base command checks · Ascend NX</title>
<style>{(BASE/"ledger.css").read_text(encoding="utf-8")}</style></head><body>
<header><div><a href="index.html"><img src="ascend.svg" alt="">Ascend NX</a><a href="B0.html">← B0 review</a></div></header>
<main><small>Engineering review &nbsp; / &nbsp; B0</small><h1>Base command checks</h1>
<p>Find a tool, its ribbon location and the checks run on it. Open a row for measured geometry and the test fixture.
A registered field can appear only in certain modes. Its presence alone does not demonstrate NX behavior.</p>
<div class="metrics"><div><b>{s['commands']}</b>Command IDs</div><div><b>{s['opened']}</b>Part tools opened</div>
<div><b>{s['committed']}</b>Created and undone</div><div><b>{s['native']}</b>Reopened for edit</div></div>
<div class="actions"><button id="focus">Five surface tools</button><button id="all">All commands</button>
<a href="evidence/B0.json">Measurements</a><a href="OPTIONS.html">Methods and limits</a>
<a href="CHECKS.html">Search test cases</a></div>
<div class="filters"><label>Search<input id="q" type="search" placeholder="Try Swept or guide spine"></label>
<label>Evidence<select id="mode"><option value="catalog">Command catalog</option>
<option value="focus">Five surface tools</option><option value="opened">Opened in the editor</option>
<option value="created">Created and undone</option><option value="native">Native edit verified</option>
<option value="other">Catalog only in this trial</option><option value="old">Earlier M0–M4 register</option>
<option value="limited">Earlier register · Limited</option><option value="exercised">Earlier register · Exercised</option>
<option value="g4">Earlier register · G4</option></select></label>
<label>Tab or group<select id="group"><option value="">All groups</option>{options}</select></label></div>
<p id="note"></p><nav id="jumps" aria-label="Jump to a surface tool" hidden>{jumps}</nav>
<div id="count" aria-live="polite"></div><section>{items}{old}</section>
<footer>{audit["started_utc"]} · {audit["source_tests"]} source tests · {len(historical)} historical entries
<br>Source SHA-256 <code>{audit["source_sha256"]}</code></footer></main>
<script>"""
script = r"""
const el = id => document.getElementById(id);
const mode=el('mode'), group=el('group'), q=el('q');
const rows = Array.from(document.querySelectorAll('details')).map(node=>({
  node, modes:node.dataset.modes.split(' '), groups:node.dataset.groups.split('|'),
  text:(node.textContent+' '+(node.querySelector('.fixture a')?.title||'')).toLowerCase().replaceAll('_',' ')
}));
function render(){
  el('focus').setAttribute('aria-pressed',String(mode.value==='focus'));
  el('all').setAttribute('aria-pressed',String(mode.value==='catalog'&&!q.value&&!group.value));
  const historical=['old','limited','exercised','g4'].includes(mode.value);
  el('note').textContent = historical ?
    'The earlier register groups related functions by requirement. Its results predate this review and do not add to the current command count.' :
    'Create and reopen trials overlap. Catalog only means this benchmark did not open the tool. Separate workflow tests may apply.';
  const words=q.value.trim().toLowerCase().split(/[\s_]+/);
  let visible=0;
  for(const r of rows){
    r.node.hidden=!(r.modes.includes(mode.value) && (!group.value || r.groups.includes(group.value)) && words.every(k=>r.text.includes(k)));
    if(!r.node.hidden) visible++;
  }
  el('count').textContent=visible ? visible+' matching '+(visible===1?'entry':'entries') : 'No matches. Clear the search or choose All commands.';
  el('jumps').hidden=mode.value!=='focus' || !!q.value || !!group.value;
}
function show(key){
  q.value=group.value='';mode.value=key;render();
  for(const r of rows) r.node.open=(key==='focus' && !r.node.hidden);
}
for(const control of [mode, group, q]) control.addEventListener('input',render);
for(const id of ['focus','all']) el(id).onclick=()=>show(id==='focus'?'focus':'catalog');
function openRoute(){
  const picked=rows.find(r=>r.node.id && '#'+r.node.id===location.hash);
  show(location.hash==='#five'||picked?.modes.includes('focus')?'focus':'catalog');
  if(picked){
    picked.node.open=true;
    picked.node.scrollIntoView({block:'start'});
    picked.node.querySelector('summary').focus({preventScroll:true});
  }
}
window.addEventListener('hashchange',openRoute);
openRoute();
</script></body></html>"""
(BASE/"BASE-COMMANDS.html").write_text(body+script+"\n", encoding="utf-8", newline="\n")
