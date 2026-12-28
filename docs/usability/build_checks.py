"""Build the local search page from a completed and matched discovery run."""

from hashlib import sha256
from html import escape as h
import json
from pathlib import Path
import re
import sys

base = Path(__file__).resolve().parent
evidence = base / "evidence"
gate = next((code for code in ("U21", "U20", "U16", "U12", "U8")
             if "--" + code.lower() in sys.argv[1:]), "U4")
summary = json.loads((evidence / (gate+".json")).read_text(encoding="utf8"))
suite = summary["suites"]["discovery"]
raw = (evidence / (gate+"-tests.json")).read_bytes()
data = json.loads(raw)
cases = data["passed"]
if (suite["state"] != "passed" or data["status"] != "OK"
        or sha256(raw).hexdigest() != suite["test_index_sha256"]
        or data["source_sha256"] != summary["source_sha256"]
        or data["log_sha256"] != suite["log_sha256"]
        or not suite["matched_discovery_order"] or suite["skipped"] != 0
        or len(cases) != len(set(cases)) or len(cases) != suite["tests"]):
    raise ValueError("Use the completed discovery run that matches this review.")

modules = {}
for name in cases:
    if not re.fullmatch(r"tests(?:\.[\w]+)+", name):
        raise ValueError(name)
    module, group, case = name.rsplit(".", 2)
    modules.setdefault(module, []).append((group, case))
if len(modules) != data["source_modules"]:
    raise ValueError("Source count changed.")

blocks = []
for module, examples in modules.items():
    path = module.replace(".", "/") + ".py"
    if not (base.parent.parent/path).is_file():
        raise FileNotFoundError(path)
    items = []
    for group, case in examples:
        label = case.removeprefix("test_").replace("_", " ")
        label = label[:1].upper() + label[1:]
        items.append(f'<li title="{h(module+"."+group+"."+case)}">'
                     f'<span>{h(label)}</span><small>{h(group)}</small></li>')
    blocks.append(f'<details><summary><strong>{h(path[6:-3].replace("/", " / ").replace("_", " "))}</strong>'
                  f'<span>{len(items)} cases</span><em>Passed</em></summary>'
                  f'<div class="body"><a href="../../{h(path)}">Open source</a>'
                  f'<p>Run this file in the project folder</p><code>.\\run.cmd test {h(module)}</code>'
                  f'<ul>{"".join(items)}</ul></div></details>')

terms = ("Swept", "Through", "Mesh", "Law", "Thicken", "Datum", "Selection", "Assembly", "UR10e")
buttons = "".join(f'<button type="button" data-term="{term}">{term}</button>' for term in terms)
css = (base/"ledger.css").read_text(encoding="utf8")
page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Test results · Ascend NX</title><style>{css}
ul{{padding:0;margin:14px 0 0;list-style:none}}
li{{display:flex;align-items:baseline;justify-content:space-between;gap:8px 24px;flex-wrap:wrap;
border-top:1px solid #dbe4eb;padding:9px 0}}
li[hidden]{{display:none}}li small{{letter-spacing:normal}}.body p{{margin-bottom:0}}
.actions{{gap:6px;margin-top:10px}}.actions button{{min-height:36px;padding:6px 12px}}
.actions button{{font-weight:500}}
.filters{{align-items:flex-end}}.filters label{{flex-basis:360px}}
summary strong{{overflow-wrap:anywhere}}code{{overflow-wrap:anywhere}}
@media(max-width:560px){{header div{{gap:6px}}header a:first-child{{width:100%}}main{{padding-top:20px}}}}
</style></head><body>
<header><div><a href="index.html"><img src="ascend.svg" alt="">Ascend NX</a>
<a href="BASE-COMMANDS.html">Find a command</a><a href="U4.html">← Workflow review</a></div></header>
<main><small>Engineering review &nbsp; / &nbsp; U4</small><h1>Verified test cases</h1>
<p>Find a test by name, then open its source to see the inputs and assertions.
Names describe overlapping examples. A passing example cannot establish every option in a command.
Read the <a href="OPTIONS.html">option notes</a> for known limits.</p>
<div class="metrics"><div><b>{len(cases):,}</b>Passed</div><div><b>{len(modules)}</b>Source files</div>
<div><b>{suite['skipped']}</b>Skipped</div><div><b>{suite['seconds']:,.3f} s</b>Full run</div></div>
<div class="filters"><label for="q">Search tests<input id="q" type="search" placeholder="Try hinge, offset, cell or curve mesh"></label>
<button id="clear">Clear</button><button id="expand">Expand results</button></div>
<div class="actions">{buttons}</div>
<p id="count" role="status"></p><section>{''.join(blocks)}</section>
<footer>Windows 11 · Qt offscreen · Source <code>{h(data['source_sha256'])}</code><br>
<a href="evidence/U4-tests.json">Case list</a> · <a href="evidence/U4.json">Test record</a> ·
<a href="evidence/U4-offline.json">Separate Windows launch record</a></footer></main>
<script>"""
page += r"""
const q=document.querySelector('#q'), expand=document.querySelector('#expand');
const normalize=s=>s.toLowerCase().replaceAll('_',' ').replaceAll('.',' ');
const groups=Array.from(document.querySelectorAll('details'), element=>({
 element, count:element.querySelector('summary span'),
 cases:Array.from(element.querySelectorAll('li'), li=>({li, text:normalize(li.title)}))
}));
function openAll(open){
 for(const group of groups)group.element.open=open&&!group.element.hidden;
 expand.textContent=open?'Collapse results':'Expand results';
}
function update(){
 const words=normalize(q.value).trim().split(/\s+/);
 for(const btn of document.querySelectorAll('[data-term]')){
  btn.setAttribute('aria-pressed',String(normalize(btn.dataset.term)===normalize(q.value).trim()));
 }
 let total=0, files=0;
 for(const group of groups){
  let count=0;
  for(const {li,text} of group.cases){
   li.hidden=!words.every(w=>text.includes(w));
   if(!li.hidden)count++;
  }
  group.element.hidden=count===0;
  group.count.textContent=count+(count===1?' case':' cases');
  if(count)files++;
  total+=count;
 }
 document.querySelector('#count').textContent=total?(total+' matching '+(total===1?'test':'tests')+' in '+files+(files===1?' file':' files')):'No matches. Clear the search or try a shorter name.';
 expand.disabled=!files;
 openAll(files>0&&files<=10&&total<=70);
}
q.oninput=update;
for(const button of document.querySelectorAll('[data-term]'))button.onclick=()=>{q.value=button.dataset.term;update()};
document.querySelector('#clear').onclick=()=>{q.value='';update();q.focus()};
expand.onclick=()=>openAll(expand.textContent==='Expand results');
q.value=new URLSearchParams(location.search).get('find')||'';
update();
</script></body></html>"""
output = "CHECKS.html"
if gate in ("U8", "U12", "U16", "U20", "U21"):
    output = gate+"-CHECKS.html"
    page = page.replace("U4-offline.json", gate+"-install.json").replace("U4", gate)
    page = page.replace("BASE-COMMANDS.html", "COMMAND-REVIEW.html")
    page = page.replace("Workflow review", "Command review")
    page = page.replace("OPTIONS.html", "COMMAND-REVIEW.html")
    page = page.replace("option notes", "command comparison")
    if gate == "U21":
        page = page.replace("U21-install.json", "U21-part.json").replace(
            "Separate Windows launch record", "Part walk, native reopen and STEP checks")
    if gate in ("U12", "U16", "U20", "U21"):
        page = page.replace('href="COMMAND-REVIEW.html"', f'href="{gate}-COMMANDS.html"')
        page = page.replace('Find a command', 'Check a command')
(base/output).write_text(page, encoding="utf8", newline="\n")
print("Test browser", len(cases), "verified cases in", len(modules), "files")
