"""Build the searchable operator comparison with Python 3.10+ and no CAD runtime."""
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit
import json
import sys

HERE = Path(__file__).resolve().parent
DATA = HERE/"evidence"
sys.path.insert(0,str(HERE.parents[1]/"src"))
from ui.tool_icons import registered, svg_for, svg_layers
from ui.viewport.glyphs import ART, _layers
from ui.parameters import method_art, relation_art


def load(name):
    return json.loads((DATA/name).read_text(encoding="utf-8"))


def sources_for(gate):
    """Retain the dated comparison and attach current findings only to reviewed rows."""
    topics = load("U8-links.json")
    changes = {}
    if gate == "U21":
        for row in load("U21-options.json"):
            key = row["id"]
            if (key in changes or not all(row[field].strip() for field in
                    ("source", "topic", "nx_class", "observed", "gap"))
                    or urlsplit(row["topic"]).hostname != "docs.sw.siemens.com"):
                raise ValueError("Check the U21 reference for " + key)
            topics[key] = row["topic"]
            changes[key] = row
    return topics, changes


def symbol(key, current=True):
    if current and registered(key):
        return svg_for(key)
    base, sep, detail = key.partition("/")
    if base == "constraint" and detail in relation_art.ART:
        return svg_layers(_layers(relation_art.ART[detail]), False)
    if sep and base.removeprefix("geometry_") in method_art.PLATES:
        return method_art.plate(base.removeprefix("geometry_"), detail)
    fallback = {
        "see_thru":"visibility", "set_rotation_reference":"point", "set_rotation_axis":"axis",
        "clear_rotation_reference":"rotate_view","lock_rotations":"rotate_view",
        "fit_selection":"fit", "fit_all":"fit", "dialog_favorite":"favorites",
        "navigator_part":"edit", "navigator_assembly":"add_component",
        "navigator_constraints":"constraint", "quick_pick":"selection_sets",
        "selection_options":"selection_sets", "selection_target":"selection_sets",
    }
    if base not in ART:
        base = fallback.get(base, "selection_sets" if base.startswith("select") else "visibility")
    return svg_for(base)


def titles(key, data, actions):
    if key in actions["commands"]:
        item = actions["commands"][key]
        return item["title"], item["ja"], item["finder"]
    if key in actions["opened"]:
        item = actions["opened"][key]
        family = key.partition("/")[0]
        label = actions["commands"][family]["title"]
        # Geometry-based methods have a dedicated ribbon command but use
        # the basic datum name in Finder. Match verification.interactions.
        query = ""
        if family not in ("constraint", "boolean"):
            parent = actions["commands"][family.removeprefix("geometry_")]["title"]
            query = parent+" / "+item["title"]
        return label+" / "+item["title"], "", query
    return data["title"], "", ""


def control_locations(key):
    """Describe the actual split buttons and subordinate menus in Ascend NX."""
    display = "Graphics toolbar › Display Style and Visibility"
    rotate = "Graphics toolbar › Rotate View"
    if key in ("Shaded", "Shaded with Edges", "Wireframe"):
        return [display, "Right-click background › Display Style"]
    if key.startswith("see_thru/"):
        path = display + " › See-Thru"
        if key.partition("/")[2] in ("Layers", "Shell", "Original Color Shell"):
            path += " › See-Thru Style"
        return [path]
    if key in ("hide_selected", "one_pick_hide", "show_all", "show_selected"):
        return [display + " › Show and Hide"]
    if key in ("fit_selection", "fit_all"):
        return ["Graphics toolbar › Fit"]
    if key in ("set_rotation_reference", "set_rotation_axis"):
        return [rotate, "Right-click background"]
    if key == "clear_rotation_reference":
        return [rotate + " › After setting a reference"]
    if key == "lock_rotations":
        return [rotate, "Right-click background › View"]
    if key in ("select_rect", "select_lasso", "select_circle", "select_polygon", "select_box"):
        return ["Selection bar › Multi-Select Gesture"]
    if key in ("select_all", "deselect_all", "select_name", "select_invert"):
        return ["Selection bar › Selection commands"]
    if key.startswith("navigator_"):
        return ["Resource Bar"]
    fixed = {
        "select_filters": "Selection bar › Selection Filters",
        "reset_filters": "Selection bar › Reset Filters",
        "selection_options": "Command window › Selection row › Three dots",
        "selection_target": "Command window › Selection row › Target · Graphics window › Active Selection",
        "quick_pick": "Graphics window › Overlapping objects",
        "dialog_favorite": "Command window › Dialog Options › Favorites",
        "show_body": "Command Finder",
    }
    if key not in fixed:
        raise ValueError("Missing command location for "+key)
    return [fixed[key]]


def locations(key, actions):
    main = key.partition("/")[0]
    route = actions["commands"].get(main,{})
    paths = [" › ".join(v) for v in route.get("paths",[])]
    for entry in route.get("menu",[]):
        if entry and entry[0]=="File":
            paths.append(" › ".join(entry))
    if route.get("quick_access") or key=="favorites":
        paths.append("Quick Access")
    if key in actions["toolbar"]:
        paths.append("Graphics toolbar")
    if not paths:
        paths = control_locations(key)
    return list(dict.fromkeys(paths))


def build():
    gate = next((g for g in ("U21", "U20", "U16", "U12") if "--" + g.lower() in sys.argv), "U8")
    current = gate != "U8"
    actions = load(gate+"-actions.json")
    links, updates = sources_for(gate)
    base = load(gate+"-base.json")
    picks = load(gate+"-picks.json") if current else {}
    optional = load(gate+"-optional.json") if current else {}
    datums = load(gate+"-datums.json") if current else {}
    assemblies = load(gate+"-assembly.json") if current else {}
    method_labels = load(gate+"-rules.json") if current else {}
    if current and not (optional["source_sha256"] == picks["source_sha256"] == actions["source_sha256"]
                        == datums["source_sha256"] == assemblies["source_sha256"]
                        == method_labels["source_sha256"]):
        raise ValueError("The selection check must use the same command build.")
    if base["source_sha256"] != actions["source_sha256"]:
        raise ValueError("Use matching source snapshots for both trials")
    all_rows = defaultdict(list)
    for file in sorted(DATA.glob("U?-*-options.json")):
        rows = load(file.name)
        if len({r["id"] for r in rows}) != len(rows):
            raise ValueError(f"Duplicate row within {file.name}")
        for r in rows:
            if not all(r.get(k,"").strip() for k in ("id","source","observed","gap","nx_class")):
                raise ValueError("Incomplete comparison "+repr(r))
            all_rows[r["id"]].append(r)
    for key in updates:
        all_rows.setdefault(key, [])
    core = set(actions["commands"])
    if core != set(base["commands"]) or set(links) != set(all_rows):
        raise ValueError("Reconcile the comparison with the command catalog")
    missing = (core | set(actions["toolbar"]) | set(actions["opened"])) - set(all_rows)
    if missing:
        raise ValueError("Missing commands "+repr(missing))
    output = []
    for key, group in all_rows.items():
        item = updates[key] if key in updates else group[0]
        url = links[key]
        if urlsplit(url).hostname not in {"docs.sw.siemens.com","blogs.sw.siemens.com"}:
            raise ValueError("Review source "+url)
        verified = base["commands"].get(key,{})
        title, ja, finder = titles(key, item, actions)
        if current:
            ja = method_labels["method_titles_ja"].get(key, ja)
        proof = []
        if "reopened" in verified:
            proof.append("Reopen and preview")
        if verified.get("independent"):
            proof.append("Independent copy")
        if "committed" in verified:
            proof.append("Create and undo")
        if key in actions["opened"]:
            proof.append("Open and cancel")
        if "fields" in verified:
            proof.append("Part panel")
        if key in actions["toolbar"]:
            proof.append("Toolbar route")
        entry = actions["commands"].get(key,{})
        if entry.get("menu"):
            proof.append("Menu route")
        if entry.get("finder_verified"):
            proof.append("Finder route")
        if not proof:
            proof.append("Control review")
        family = "Command" if key in core else (
            "Relation" if key.startswith("constraint/") else "Boolean" if key.startswith("boolean/")
            else "Datum method" if key in actions["opened"] else "Control")
        paths = locations(key, actions)
        controls = actions["opened"].get(key,{}).get("visible",[]) or verified.get("fields",[])
        case = verified.get("reopened", {})
        check = case.get("test", "")
        module = check.rsplit(".", 2)[0] if check.startswith("tests.") else "verification.base_trials"
        source_file = module.replace(".", "/") + ".py"
        if check and not (HERE.parents[1]/source_file).is_file():
            raise ValueError("Missing example for "+key+" in "+source_file)
        output.append(dict(case=check, check_file="../../"+source_file, result=case.get("measure",{}), key=key,title=title,ja=ja,finder=finder,paths=paths,
                           symbol=symbol(key,current),proof=proof,family=family,
                           controls=controls,ref=url,source=item["source"],
                           cls=list(dict.fromkeys(r["nx_class"] for r in [item, *group])),
                           notes=[[r["observed"],r["gap"]] for r in group]))
        if key in updates:
            output[-1]["current"] = [item["observed"], item["gap"]]
        if current and key in picks["commands"]:
            fields = picks["commands"][key]["inputs"]
            visible = [x for x in fields if x["opened"]]
            later = optional["commands"].get(key, {}).get("inputs", [])
            menus = sum(bool(x["rules"]) for x in visible + later)
            output[-1]["select"] = (f'{len(visible)} on launch • {len(later)} in alternate modes • '
                                    f'{menus} rule menus • {len(fields)-len(visible)-len(later)} untested')
            output[-1]["proof"].append("Selection options")
        elif current and key in datums["methods"]:
            feature = datums["methods"][key]
            later = sum(len(b["inputs"]) for b in feature.get("branches", []))
            output[-1]["select"] = (f'{len(feature["inputs"])} reference rows on launch • '
                                    f'{later} after option changes • Command cancellation checked')
            output[-1]["proof"].append("Method inputs")
        elif current and key in assemblies["commands"]:
            relation = assemblies["commands"][key]
            output[-1]["select"] = (f'{len(relation["inputs"])} selection windows • Preview and cancellation checked')
            output[-1]["proof"].append("Constraint inputs")
    output.sort(key=lambda v:(v["family"]!="Command",v["title"].casefold()))
    model = dict(rows=output,menus=actions["context"],id=actions["source_sha256"][:12],
                 actions=actions["summary"],base=base["summary"],urls=len(set(links.values())))
    template = TEMPLATE
    if current:
        template = template.replace("U8.html", "U12.html").replace("Back to U8", "Back to U12")
        template = template.replace("U8-base.json", "U12-base.json").replace("U8-actions.json", "U12-actions.json")
        template = template.replace("Holiday handover", "U12 · Selection and feedback")
        template = template.replace('<nav aria-label="Comparison views">',
            '<p class="info"><a href="SELECTION-REVIEW.html">Explore selection by input</a>'
            ' · <a href="U9.html">History and visibility</a> · <a href="U10.html">Curves</a>'
            ' · <a href="U11.html">Artwork</a>. The routes and checks use U12. '
            'The original U8 comparison notes remain dated for reference.</p><nav aria-label="Comparison views">')
        template = template.replace("for(const [now,gap] of x.notes)", """if(x.select){
   const box=cell('U12 selection checks',x.select,'full');
   const jump=make('a','See inputs, filters and rule settings');
   jump.href='SELECTION-REVIEW.html#'+x.key;
   box.append(jump);
 }
 for(const [now,gap] of x.notes)""")
        template = template.replace("onchange=draw;draw();",
            "onchange=draw;$('query').value=new URLSearchParams(location.search).get('find')||'';draw();")
        template = template.replace("cell('In Ascend NX',now)", "cell('U8 comparison',now)")
        template = template.replace("cell('Limit or follow-up',gap", "cell('U8 follow-up',gap")
    if current:
        template = template.replace("U12", gate).replace("U11.html", (gate if gate in ("U16", "U20", "U21") else "U11") + ".html")
    if gate == "U21":
        template = template.replace("for(const [now,gap] of x.notes)", """if(x.current){
   cell('U21 behavior',x.current[0]);
   cell('U21 limits and checks',x.current[1],'warn');
 }
 for(const [now,gap] of x.notes)""")
        template = template.replace("The original U8 comparison notes remain dated for reference.",
            "The latest findings are labeled U21. Older U8 notes describe the earlier build.")
    data = json.dumps(model,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    html = template.replace("<!-- RECORDS -->",data)
    (HERE/(gate+"-COMMANDS.html" if current else "COMMAND-REVIEW.html")).write_text(html,encoding="utf8",newline="\n")
    print(len(core),"commands,",len(output),"entries,",model["urls"],"source pages")


TEMPLATE = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ascend NX · Command comparison</title>
<style>
*{box-sizing:border-box}body{margin:0;font:15px/1.52 "Segoe UI",system-ui,sans-serif;color:#132f42;background:#f4f7f9;--sea:#00685e;--line:#d9e2e7;--soft:#506676}
[hidden]{display:none!important}h1,h2,h3,p{margin:0}a{color:var(--sea);text-underline-offset:3px}button,select,input{font:inherit;color:inherit}button,summary,select{cursor:pointer}button,input,select{border:1px solid #bbcbd3;border-radius:6px;padding:8px 12px;background:white;min-width:0}button:hover{background:#e7f6f2}:focus-visible{outline:3px solid #e59631;outline-offset:3px}
header{background:#122d42;color:white}main,header>div{width:min(1200px,92%);margin:auto}header>div,nav,.row,.bar,summary{display:flex;align-items:center;gap:14px}header>div{padding:14px 0;flex-wrap:wrap}header img{height:36px;width:36px}header b{font-size:19px}header a{margin-left:auto;color:white}main{padding:36px 0 80px}.over,h3{font-size:12px;letter-spacing:.085em;text-transform:uppercase;color:var(--sea)}h1{font-size:clamp(30px,4vw,44px);line-height:1.14;letter-spacing:-.04em;font-weight:650;margin:8px 0 13px}main>p{max-width:830px;color:var(--soft);font-size:16px}nav{margin-top:27px;border-bottom:1px solid #bfcdd5;gap:6px}nav button{background:none;border:0;border-bottom:3px solid transparent;border-radius:0;padding:11px 16px;font-weight:600}nav button[aria-pressed=true]{color:var(--sea);border-color:var(--sea)}.filters{display:grid;grid-template-columns:2fr 1fr 1fr auto;gap:12px;align-items:end;margin:20px 0 14px}label{display:grid;gap:5px;font-weight:600;min-width:0;font-size:13px}input,select{font-weight:400;font-size:15px;height:42px}.bar{justify-content:space-between;flex-wrap:wrap;color:var(--soft);font-size:14px;margin:16px 0 11px}.bar b{color:#123140}.list,.info{border:1px solid var(--line);border-radius:10px;background:white}.list>details+details{border-top:1px solid var(--line)}summary{list-style:none;min-height:76px;padding:13px 17px}summary:hover,details[open] summary{background:#edf7f6}summary::-webkit-details-marker{display:none}summary:after{content:'+';font-size:21px;color:var(--sea);margin-left:2px}details[open] summary:after{content:'−'}summary .icon{width:38px;display:flex;justify-content:center}.icon svg{width:32px;height:32px}.headline{flex:1;min-width:0;overflow-wrap:anywhere}.headline strong{display:block;font-size:16px;font-weight:600}.headline small,.light{display:block;color:var(--soft);font-size:13px}.kind{color:var(--soft);font-size:13px}.flag{display:inline-block;color:#225785;font-size:12px;font-weight:600;border-radius:4px;background:#e6f1fa;padding:4px 8px;white-space:nowrap}.flag.strong{color:#006153;background:#d7f2e9}.flag.review{color:#86520a;background:#fcf0d7}
.content{padding:19px 24px 22px 69px;display:grid;grid-template-columns:1fr 1fr;gap:20px 30px;overflow-wrap:anywhere}.full{grid-column:1/-1}h3{margin-bottom:6px}h3.warn{color:#915604}.content p+p{margin-top:5px}.mono,code{font:13px/1.6 Consolas,monospace}code{background:#edf3f5;border-radius:4px;padding:3px 6px;display:inline-block;margin:2px}.row{flex-wrap:wrap;gap:6px}.info{padding:18px 20px;margin:18px 0;color:#425969}.info p+p{margin-top:9px}h2{font-size:21px;letter-spacing:-.02em;margin:18px 0 10px}#more{display:block;margin:15px auto 0}.muted{color:#705331}.item{display:flex;justify-content:space-between;gap:15px;padding:11px 16px;flex-wrap:wrap}.item+.item{border-top:1px solid var(--line)}#contexts label{margin-top:18px;max-width:410px}.item span{color:var(--soft)}.item em{font-size:13px;font-style:normal;color:var(--sea)}.item em.off{color:#885507}footer{margin-top:32px;font-size:13px;color:var(--soft)}footer a{margin-right:14px}
@media(max-width:720px){main{padding-top:25px}.filters{grid-template-columns:1fr 1fr;gap:9px}.filters label:first-child{grid-column:1/-1}.filters button{grid-column:1/-1;font-size:14px}nav{gap:0}nav button{padding:10px 7px;font-size:14px}.content{display:block;padding:12px 15px}.content>div{margin-bottom:15px}summary{display:grid;grid-template-columns:32px 1fr 17px;gap:4px 9px;padding:10px}.kind{display:none}.flag{grid-column:2;justify-self:start}summary:after{grid-column:3;grid-row:1}.bar{gap:5px}header a{font-size:13px}.item{gap:6px}.headline small{font-size:12px}.headline strong{font-size:15px}header b{font-size:17px}}
</style></head>
<body><header><div><img src="ascend.svg" alt=""><b>Ascend NX</b><a href="U8.html">Back to U8 review</a></div></header>
<main><b class="over">26 December 2026 · Holiday handover</b>
<h1>Command comparison</h1>
<p id="scope">Find the command, see where it lives, then open its row to check what works and where the Siemens NX workflow still differs.</p>
<nav aria-label="Comparison views"><button aria-pressed="true" data-tab="commands">Commands</button><button aria-pressed="false" data-tab="contexts">Right-click menus</button><button aria-pressed="false" data-tab="method">Evidence</button></nav>
<section id="commands">
<div class="filters">
<label>Find a command or option<input id="query" type="search" placeholder="Swept, G2, Align, データム…" autocomplete="off"></label>
<label>Type<select id="family"><option value="">All types</option></select></label>
<label>Check performed<select id="proof"><option value="">All checks</option></select></label><button id="reset">Clear filters</button>
</div>
<div class="bar"><b id="count" aria-live="polite"></b><span>Open a row for details and known gaps.</span></div>
<div id="list" class="list"></div><button id="more">Show more</button>
</section>
<section id="contexts" hidden>
<h2>What opens under the pointer</h2>
<p>These are the menu items captured by right-clicking the Ascend NX test scene. Commands can depend on the current selection. A disabled item was visible in that scene. Use Ctrl and right-click for the View popup.</p>
<label>Click location<select id="context"></select></label>
<div class="bar"><b id="menuCount" aria-live="polite"></b><a href="NX-CLICK-AUDIT.md">Mouse and navigator comparison</a></div>
<div class="list" id="items"></div>
</section>
<section id="method" hidden>
<h2>How to read the checks</h2>
<div class="info">
<p><b>Reopen and preview</b> checks saved geometry after loading an FCStd example, entering edit, comparing the regenerated preview and cancelling. It does not change a parameter. <b>Create and undo</b> checks that OK adds a feature and Undo restores the original document on the initial fixture. <b>Independent copy</b> covers the detached copy path. See the <a href="evidence/U8-base.json">base command results</a> for each example.</p>
<p><b>Part panel</b> records a construction panel and its controls. <b>Open and cancel</b> exercises a particular choice, including reference geometry methods, relations and Booleans. The fields shown are internal identifiers. Some appear only with particular options.</p>
<p><b>Finder, menu and toolbar routes</b> show where the application sends a click or search result. Dispatch was intercepted for toolbar checks. <b>Control review</b> identifies additional on-screen actions. The <a href="evidence/U8-actions.json">interaction record</a> lists the captured windows and menus.</p>
<p>These checks can overlap. They do not certify every option or a complete model for every button. Icons help find a tool. Related controls can share a representative icon.</p>
</div>
<h2>Siemens references</h2>
<div class="info"><p id="sources"></p><p>An API name identifies a related public type. It cannot establish the exact appearance, defaults or mouse timing in an operator’s installation. Some commands have only a related topic. No automated entry confers operator acceptance.</p>
<p><a href="../NX-SOURCES.md">Sources and limits</a> · <a href="evidence/U8-links.json">All topic links</a> · <a href="GATES.md">Review criteria</a></p></div>
</section>
<noscript>This offline comparison needs JavaScript. The JSON results in the evidence folder can also be read directly.</noscript>
<footer><a href="U5.html">Navigators</a><a href="U6.html">Sketch</a><a href="U7.html">Curves and datums</a><a href="U8.html">Selection and commands</a><span id="stamp"></span></footer></main>
<script id="data" type="application/json"><!-- RECORDS --></script>
<script>
'use strict';
const $=id=>document.getElementById(id),record=JSON.parse($('data').textContent);
const {rows,menus}=record;
const make=(name,txt,cls)=>{const el=document.createElement(name);if(txt!=null)el.textContent=txt;if(cls)el.className=cls;return el};
const norm=txt=>txt.normalize('NFKC').toLowerCase();
const index=rows.map(({symbol,ref,...rest})=>norm(Object.values(rest).flat(Infinity).join(" ")));
$('stamp').textContent='Source '+record.id;
$('sources').textContent='This comparison covers '+record.actions.commands+' catalog commands, '+record.actions.opened+' command choices and '+(rows.length-record.actions.commands-record.actions.opened)+' other controls. The '+record.urls+' distinct Siemens pages require internet access. The comparison works offline.';
for(const id of ['family','proof']){
 const opts=new Set(rows.flatMap(r=>r[id]));
 for(const name of [...opts].sort())$(id).add(new Option(name,name));
}
for(const btn of document.querySelectorAll('nav button'))btn.onclick=()=>{
 for(const b of document.querySelectorAll('nav button')){
  b.setAttribute('aria-pressed',String(btn===b));$(b.dataset.tab).hidden=btn!==b;
 }
};
const drawMenu=()=>{
 const entries=menus[$('context').value],active=entries.filter(i=>i.enabled).length;
 $('items').replaceChildren();
 $('menuCount').textContent=entries.length+' items · '+active+' enabled · '+(entries.length-active)+' disabled';
 for(const x of entries){
  const li=make('div',null,'item'),name=make('div');
  if(x.path.length)name.append(make('span',x.path.join(' › ')+' › '));
  name.append(document.createTextNode(x.label));li.append(name,make('em',x.enabled?'Enabled':'Disabled',x.enabled?'':'off'));$('items').append(li);
 }
};
for(const key of Object.keys(menus))$('context').add(new Option(key,key));
$('context').onchange=drawMenu;drawMenu();
let filtered=[],shown=0;
function detail(x){
 const el=make('details'),s=make('summary'),icon=make('span',null,'icon'),name=make('div',null,'headline');
 icon.setAttribute('aria-hidden','true');icon.innerHTML=x.symbol;
 name.append(make('strong',x.title),make('small',[x.ja!==x.title?x.ja:'',x.paths[0]].filter(Boolean).join(' · ')));
 const tag=x.proof[0];
 s.append(icon,name,make('span',x.family,'kind'),make('span',tag,'flag '+(tag==='Reopen and preview'?'strong':tag==='Control review'?'review':'')));el.append(s);
 const grid=make('div',null,'content');
 const cell=(title,value,cls,warn=false)=>{
  const box=make('div',null,cls);box.append(make('h3',title,warn?'warn':''));grid.append(box);if(value)box.append(make('p',value));return box;
 };
 for(const [now,gap] of x.notes){cell('In Ascend NX',now);cell('Limit or follow-up',gap,'',true)}
 const place=cell('Where to find it',x.paths.join('  ·  '));
 if(x.finder){
  const query=make('p','Command Finder ');
  query.append(make('code',x.finder));
  place.append(query);
 }
 const checks=cell('Recorded checks',x.proof.join('  ·  '));checks.append(make('p',x.key,'mono'));
 if(x.controls.length){const area=cell('Recorded fields',null,'full');for(const key of x.controls)area.append(make('code',key))}
 if(x.case){
  const test=cell('Example used for the native check',null,'full'),a=make('a',x.case,'mono');
  a.href=x.check_file;test.append(a);
  if(x.result && Object.hasOwn(x.result,'solids')){
   const m=x.result;
   test.append(make('p',m.solids+' solids · '+m.faces+' faces · '+m.edges+' edges · '+m.mm2+' mm² · '+m.mm3+' mm³','light'));
  }
 }
 const ref=cell('Siemens reference',null,'full'),a=make('a',x.source);a.href=x.ref;a.target='_blank';a.rel='noopener noreferrer';
 ref.append(a,make('p',x.cls.join(' · '),'mono'));
 el.append(grid);return el;
}
function more(){
 const end=Math.min(shown+40,filtered.length);
 for(;shown<end;shown++)$('list').append(detail(filtered[shown]));
 $('more').hidden=shown===filtered.length;
 $('count').textContent=filtered.length+' of '+rows.length+' entries · '+shown+' shown';
}
function draw(){
 const tokens=norm($('query').value.trim()).split(/\s+/),type=$('family').value,test=$('proof').value;
 filtered=rows.filter((x,i)=>(!type||x.family===type)&&(!test||x.proof.includes(test))&&tokens.every(t=>index[i].includes(t)));
 $('list').replaceChildren();shown=0;more();
 if(!shown)$('list').append(make('div','No matches. Try a shorter phrase or clear the filters.','item'));
}
$('more').onclick=more;$('reset').onclick=()=>{for(const k of ['query','family','proof'])$(k).value='';draw();$('query').focus()};
$('query').oninput=$('family').onchange=$('proof').onchange=draw;draw();
</script></body></html>'''


if __name__ == "__main__":
    build()
