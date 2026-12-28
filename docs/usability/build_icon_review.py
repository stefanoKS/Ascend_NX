"""Build an offline icon recognition trial using the two actual command palettes."""

import json
from pathlib import Path
import sys
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GATE = next((g for g in ("U21", "U20", "U16") if "--" + g.lower() in sys.argv), "U12")
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from ui.tool_icons import svg_for
from verification.snapshot import fingerprint

PAIRS = (
    ("move_face", "move_edge"), ("emboss", "sheet_form"),
    ("sweep", "swept"), ("through_curves", "curve_mesh"),
    ("extrude", "revolve"), ("chamfer", "fillet"),
    ("extend_sheet", "law_extension"), ("spline", "studio_spline"),
    ("composite", "bridge"), ("project_curve", "offset_curve"),
    ("sew", "unsew"), ("move_component", "mirror_component"),
)


def command_data():
    snapshot = json.loads((HERE / f"evidence/{GATE}-actions.json").read_text(encoding="utf-8"))
    if snapshot["source_sha256"] != fingerprint(ROOT):
        raise ValueError(f"Use the checkout that produced {GATE}-actions.json")
    commands = snapshot["commands"]
    rows = json.loads((HERE / f"evidence/{GATE}-picks.json").read_text(encoding="utf-8"))
    if rows["source_sha256"] != snapshot["source_sha256"]:
        raise ValueError("Use the pick rows captured on the same build")
    result = []
    for pair in PAIRS:
        items = []
        for key in pair:
            cmd = commands[key]
            page = ("SELECTION-REVIEW.html#" + key if key in rows["commands"]
                    else GATE+"-COMMANDS.html?find=" + quote(cmd["title"]))
            items.append(dict(key=key, name=cmd["title"], ja=cmd["ja"],
                              route=" › ".join(cmd["paths"][0]), page=page,
                              light=svg_for(key), dark=svg_for(key, light=True)))
        for theme in ("light", "dark"):
            if items[0][theme] == items[1][theme]:
                raise ValueError(f"Indistinguishable {theme} icons for {pair!r}")
        result.append(items)
    return json.dumps(result, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Can you tell the tools apart? · Ascend NX</title>
<link rel="icon" href="ascend.svg">
<style>
*{box-sizing:border-box}
body{font:16px/1.52 'Segoe UI',Helvetica,sans-serif;margin:0;background:#f3f7fa;color:#132f43}
header{background:#103246;color:white}
header div,main{max-width:900px;margin:auto;padding:20px clamp(16px,4vw,36px)}
header div,nav,.line,.controls,.actions{display:flex;align-items:center;flex-wrap:wrap;gap:14px}
header div,.line{justify-content:space-between}
header strong{display:flex;gap:10px;align-items:center;font-size:18px}
header a{color:#d3f9ff}a{color:#006d81;text-decoration-thickness:1px;text-underline-offset:3px}
a:hover{color:#008ab0}header a:hover{color:white}
h1,h2,p{margin:0 0 .65em}h1{font-size:clamp(25px,5vw,36px);line-height:1.16;letter-spacing:-.025em}
h2{font-size:22px}main{padding-top:32px}
.kicker{font-size:12px;text-transform:uppercase;letter-spacing:.14em;color:#00677a;font-weight:700}
.controls{margin:16px 0 20px}label{display:grid;gap:4px;color:#314b5e;font-size:14px}
button,select{font:inherit;border:1px solid #a8bfcd;border-radius:6px;padding:8px 14px;background:white;color:inherit;cursor:pointer}
button:hover{border-color:#087f94;background:#eaf7fa}
button:focus-visible,select:focus-visible,a:focus-visible,h2:focus-visible{outline:3px solid #ee8b22;outline-offset:3px}
.primary{background:#00637a;color:white;border-color:#00637a}.primary:hover{background:#004e63}
.card{border-radius:12px;padding:clamp(16px,4vw,28px);background:white;border:1px solid #c4d6df}
.line{font-size:14px;color:#364f61;margin-bottom:7px}
progress{display:block;width:100%;height:7px;accent-color:#027e87;margin:0 0 18px}
.choices{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:20px 0 14px}
.choice{padding:12px 5px;display:grid;justify-items:center;min-width:0;gap:6px}
.choice svg{align-self:center;width:var(--size);height:var(--size)}
.choice .cell{height:48px;display:grid;place-items:center}
.choice small,.muted,footer{font-size:14px;color:#4b6475}
.choice.dark{background:#243746;color:white;border-color:#375465}
.choice.dark:hover{background:#304b60}.choice.dark small{color:#d2e1eb}
.choice:disabled{cursor:default;opacity:1}
.choice.ok{box-shadow:inset 0 0 0 3px #10957a}.choice.miss{box-shadow:inset 0 0 0 3px #e48827}
.result{padding:12px 14px;background:#e3f4f4;border-radius:7px;margin-bottom:16px}
.result strong{color:#075e61}.result p{margin:0 0 3px}
[hidden]{display:none!important}
.actions{margin:14px 0 0}.log{list-style:none;margin:14px 0;padding:0}
.log li{display:grid;grid-template-columns:1fr auto;gap:3px 12px;border-top:1px solid #dae4e9;padding:10px 0}
.log small{grid-column:1/-1;color:#486071}
.log b{font-size:14px}footer{margin:20px 0}kbd{font-family:inherit;font-weight:600}
@media(max-width:500px){main{padding-top:21px}.controls{gap:9px}select{padding:7px}.line{gap:5px}.choice{font-size:14px}.log li{display:block}.log small,.log b{display:block}}
</style></head>
<body>
<header><div><strong><img src="ascend.svg" alt="" width="30" height="30">Ascend NX</strong>
<nav><a href="U11.html#tools">Gallery</a><a href="SELECTION-REVIEW.html">Selection guide</a><a href="U11.html#feedback-title">Feedback</a></nav></div></header>
<main>
<p class="kicker">U11 &nbsp; / &nbsp; Icon recognition</p>
<h1>Can you tell the tools apart?</h1>
<p>Pick the symbol that matches the command. After your choice, compare the labels and see the ribbon location. Try both appearances at your usual browser zoom.</p>
<div class="controls">
<label>Palette<select id="theme"><option value="light">Light</option><option value="dark">Dark</option></select></label>
<label>Icon size<select id="size"><option value="16">16 px</option><option value="24">24 px</option><option value="32">32 px</option></select></label>
<label>Command names<select id="language"><option value="name">English</option><option value="ja">日本語</option></select></label>
</div>
<section class="card" aria-label="Trial">
<div class="line"><span id="counter"></span><span id="score"></span></div>
<progress id="progress" aria-label="Completed pairs"></progress>
<div id="quiz">
<h2 tabindex="-1" id="question"></h2>
<div class="choices"><button type="button" class="choice" aria-label="Left symbol, 1"></button><button type="button" class="choice" aria-label="Right symbol, 2"></button></div>
<p id="hint" class="muted">Click an icon or press <kbd>1</kbd> for left and <kbd>2</kbd> for right. Use Tab and Enter for keyboard controls.</p>
<div id="verdict" class="result" role="status" hidden></div>
<button id="next" class="primary" hidden>Next pair</button>
</div>
<div id="done" hidden><h2 tabindex="-1" id="summary">Your results</h2>
<p>Open a command name to check its inputs or look up its place on the ribbon.</p>
<ol id="log" class="log"></ol><div class="actions"><button class="primary" id="retry">Try again</button>
<button id="save">Save results</button></div></div>
</section>
<footer>These are the command vectors rendered by your browser. Screen scaling and Qt may change the final appearance. The order varies each round. Results stay in this tab until you choose to save a text file. Nothing is sent automatically.</footer>
</main>
<script>
const pairs=__PAIRS__;
const $=id=>document.getElementById(id);
const buttons=Array.from(document.querySelectorAll('.choice'));
let order=[],historyRows=[],index=0,target,locked;
function nameOf(t){return t[$('language').value]||t.name}
function shuffle(list){
 const result=list.slice();
 for(let i=result.length-1;i>0;i--){
  const j=Math.floor(Math.random()*(i+1));
  [result[i],result[j]]=[result[j],result[i]];
 }
 return result;
}
function meter(){
 $('counter').textContent=index===pairs.length?'Round complete':'Pair '+(index+1)+' of '+pairs.length;
 $('score').textContent=historyRows.filter(r=>r.correct).length+' correct · '+historyRows.length+' answered';
 $('progress').max=pairs.length;$('progress').value=historyRows.length;
}
function paint(){
 const theme=$('theme').value;
 $('question').textContent='Find '+nameOf(target);
 document.documentElement.style.setProperty('--size',$('size').value+'px');
 buttons.forEach((b,i)=>{
  const t=order[index][i];
  b.className='choice '+theme;b.disabled=false;
  b.innerHTML='<span class="cell" aria-hidden="true">'+t[theme]+'</span><small>'+(i+1)+'</small>';
 });
}
function present(focus){
 locked=false;
 target=order[index][Math.floor(Math.random()*2)];
 $('verdict').hidden=$('next').hidden=true;$('hint').hidden=false;
 meter();paint();if(focus)$('question').focus({preventScroll:true});
}
function choose(i){
 if(locked)return;
 locked=true;const chosen=order[index][i];
 const correct=chosen===target;
 historyRows.push({target,chosen,correct,size:$('size').value,theme:$('theme').value,language:$('language').value});
 reveal();
 $('next').focus({preventScroll:true});
}
function reveal(){
 const {chosen,correct}=historyRows[index];
 buttons.forEach((b,k)=>{
  b.disabled=true;const t=order[index][k];
  b.querySelector('small').textContent=nameOf(t);
  if(t===target)b.classList.add('ok');else if(t===chosen)b.classList.add('miss');
 });
 meter();
 $('hint').hidden=true;$('verdict').hidden=false;
 const status=document.createElement('strong'), info=document.createElement('p');
 status.textContent=correct?'Correct. '+nameOf(target):'You picked '+nameOf(chosen)+'. The other icon is '+nameOf(target)+'.';
 info.textContent=target.route+' › '+target.name;
 $('verdict').replaceChildren(status,info);
 $('next').textContent=index+1===pairs.length?'View results':'Next pair';
 $('next').hidden=false;
}
function finish(){
 $('quiz').hidden=true;$('done').hidden=false;
 $('log').replaceChildren();
 historyRows.forEach(r=>{
  const li=document.createElement('li'),link=document.createElement('a'),state=document.createElement('b'),detail=document.createElement('small');
  link.textContent=r.target[r.language];link.href=r.target.page;link.target='_blank';link.rel='noopener';
  state.textContent=r.correct?'Correct':'Picked '+r.chosen[r.language];
  detail.textContent=r.theme+' · '+r.size+' px · '+r.target.route;
  li.append(link,state,detail);$('log').append(li);
 });
 meter();$('summary').focus();
}
function reset(focus){
 order=shuffle(pairs).map(shuffle);
 index=0;historyRows=[];$('quiz').hidden=false;$('done').hidden=true;present(focus);
}
buttons.forEach((b,i)=>b.onclick=()=>choose(i));
document.addEventListener('keydown',e=>{
 if(!locked&&!e.repeat&&!e.altKey&&!e.ctrlKey&&!e.metaKey&&e.target.tagName!=='SELECT'&&['1','2'].includes(e.key)){
  e.preventDefault();choose(Number(e.key)-1);
 }
});
for(const p of document.querySelectorAll('select'))p.onchange=()=>{
 if(index===pairs.length)return;
 paint();if(locked)reveal();
};
$('next').onclick=()=>{if(++index===pairs.length)finish();else present(true)};
$('retry').onclick=()=>reset(true);
$('save').onclick=()=>{
 const lines=['Ascend NX · U11 · Icon recognition',$('score').textContent,''];
 for(const row of historyRows)lines.push([row.target.name,row.chosen.name,row.correct?'correct':'miss',row.theme,row.size+' px',row.language==='ja'?'JA':'EN'].join(' | '));
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([lines.join('\n')+'\n'],{type:'text/plain;charset=utf-8'}));
 a.download='Ascend-NX-icon-review.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
reset(false);
</script>
</body></html>"""


if __name__ == "__main__":
    palette = GATE if GATE in ("U16", "U20", "U21") else "U11"
    page = PAGE.replace("U11", palette).replace("__PAIRS__", command_data())
    (HERE / "ICON-REVIEW.html").write_text(page + "\n", encoding="utf-8", newline="\n")
