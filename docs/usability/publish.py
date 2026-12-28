"""Publish the offline usability review. Run with Python 3 from any directory."""
from pathlib import Path
import html
import json
import re
import runpy

ROOT = Path(__file__).resolve().parent
logo = runpy.run_path(str(ROOT.parent.parent/'src'/'ui'/'branding.py'))['SVG']
(ROOT/'ascend.svg').write_text(logo+'\n', encoding='utf-8', newline='\n')
spec = json.loads((ROOT / 'reviews.json').read_text(encoding='utf-8'))
gates = spec['gates']
css = (ROOT / 'review.css').read_text(encoding='utf-8')
def e(value):
    return html.escape(str(value))

def tag(value):
    return re.sub('[^a-z]', '', value.lower())

def link(label, url):
    return f'<a href="{e(url)}">{e(label)}</a>'

def label(key):
    return key + '.html'

def art(i):
    d = ["M3 4h18v16H3z M3 9h18 M9 9v11", "M3 12h17m-6-6 6 6-6 6", "M5 19l4-1 12-12-4-4L5 14z M13 6l4 4 M3 22h17"][i]
    return f'<svg viewBox="0 0 24 24" width="19" height="19" stroke="currentColor" stroke-width="1.7" fill="none" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="{d}"/></svg>'

def boilerplate(g, page):
    nav = ''
    for m in gates:
        active = ' aria-current="page"' if g['key']==m['key'] else ''
        nav += f'<a href="{label(m["key"])}"{active}><b>{e(m["key"])}</b><div>{e(m["label"])}<span>{e(m["state"])}</span></div></a>'
    key = g['key']
    parts = ''
    for i, (field,title) in enumerate([('now','Current implementation'),('next','Next step'),('input','Your input')]):
        parts += f'<article><h3>{art(i)}{title}</h3><p>{e(g[field])}</p></article>'
    metrics = ''
    if g.get('metrics'):
        metrics = '<div class="stats">'+''.join(f'<div><strong>{e(num)}</strong><span>{e(title)}</span></div>' for num,title in g['metrics'])+'</div>'
    evidence = ''
    for result,name,scope in g['checks']:
        evidence += f'<article class="check"><span class="tag {tag(result)}">{e(result)}</span><div><h3>{e(name)}</h3><p>{e(scope)}</p></div></article>'
    if g.get("run"):
        evidence += '<pre class="run">'+e(g['run'])+'</pre>'
    rows = ''
    if g.get("rows"):
        rows = '<div class="section"><h2>Command locations</h2></div><div class="sheet wide"><table><thead><tr><th>Tool</th><th>NX reference</th><th>Ascend NX</th></tr></thead><tbody>'
        for r in g['rows']:
            rows += '<tr>'+''.join('<td>'+e(v)+'</td>' for v in r)+'</tr>'
        rows += '</tbody></table></div>'
    quick = ''.join(f'<a class="linkbtn" href="{e(url)}">{e(title)} ↗</a>'
                    for title,url in g.get('links',[]))
    if quick:
        quick = '<div class="quick">'+quick+'</div>'
    shots=''
    views=''
    pictures=[[g['shot'],g['caption']],*g.get('extra',[])]
    names=g.get('views',[])
    if names and len(names)!=len(pictures):
        raise ValueError(f"Mismatched image labels on {key}")
    for i,(shot,caption) in enumerate(pictures):
        if names:
            views+=f'<button type="button" data-image="{i}" aria-pressed="{str(i==0).lower()}" aria-controls="photo{i}">{e(names[i])}</button>'
        shots+=f'<figure id="photo{i}"><a href="{e(shot)}" target="_blank" rel="noopener" aria-label="Open screenshot at full size"><img src="{e(shot)}" alt="{e(caption)}"></a><figcaption>{e(caption)}</figcaption></figure>'
    if views:
        views='<div class="views" role="group" aria-label="Workspace examples" hidden>'+views+'</div>'
    trial=''.join(f'<li>{e(item)}</li>' for item in g['trial'])
    references=''.join(link(*entry) for entry in g['refs'])
    pager=''
    for j,direction in [(page-1,-1),(page+1,1)]:
        if 0<=j<len(gates):
            other=gates[j]
            name=e(other["key"]+" · "+other["label"])
            caption=("← "+name if direction<0 else name+" →")
            pager+=f'<a class="linkbtn" href="{label(other["key"])}">{caption}</a>'
        else:
            pager+=('<div></div>' if direction<0 else '<a class="linkbtn" href="U0.html">Return to baseline</a>')
    gallery=(ROOT/'gallery.inc').read_text(encoding='utf-8') if key=='U3' and (ROOT/'gallery.inc').exists() else ''
    if key in ('U11', 'U16', 'U20', 'U21'):
        library = json.loads((ROOT/'evidence'/f'{key}-gallery.json').read_text(encoding='utf-8'))
        if library['source_sha256'][:12] != g["rev"]:
            raise ValueError(f"Regenerate the {key} library on the measured build")
        gallery=library['html']
    rev=g.get('rev',spec['revision'])
    date=g.get('date',spec['date'])
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light"><title>Ascend NX · {key} · {e(g["label"])} design review</title>
<style>{css}</style></head>
<body data-key="{key}" data-rev="{e(rev)}">
<header><div class="top">
<a class="brand" href="index.html" aria-label="Ascend NX current review">{logo}Ascend NX</a>
<span class="project">Usability design review</span><time>{e(date)} UTC</time><button type="button" onclick="print()">Print review</button>
</div></header>
<div class="layout"><aside class="rail"><div class="kicker">Review gates</div><nav aria-label="Review gates">{nav}</nav>
<section class="side"><h3>Reference</h3><p>Siemens NX 2406.1700<br>Modeling workspace</p>
<a href="GATES.md">Gate criteria</a><a href="../INDEX.md">Operating guides</a><a href="../../STATUS.md">Project status</a></section>
<section class="side"><h3>Review policy</h3><p>Test results describe the measured build. Operator acceptance is a separate decision.</p></section></aside>
<main><div class="step"><span class="kicker">Gate {key} &nbsp; / &nbsp; {e(g['label'])}</span><span class="pill {tag(g["state"])}">{e(g['state'])}</span></div>
<h1>{e(g["title"])}</h1><p class="intro">{e(g["intro"])}</p>
<p class="meta"><span>{e(g['owner'])}</span><span class="mon">Source {e(rev)}</span><span>{e(spec["environment"])}</span></p>
<div class="summary">{parts}</div>{metrics}{quick}
<div class="section"><h2>Workspace view</h2><a id="enlarge" href="{e(g['shot'])}" target="_blank" rel="noopener">Full size ↗</a></div>
{views}{shots}{rows}{gallery}
<div class="section"><h2>Checks and evidence</h2></div><div class="sheet">{evidence}</div>
<div class="refs">{references}</div>
<div class="section"><h2>Try it yourself</h2></div><ol class="sheet trial">{trial}</ol>
<section class="reviewform" aria-labelledby="feedback-title"><h2 id="feedback-title">Your review</h2>
<label id="question" for="notes">{e(g["question"])}</label>
<fieldset><legend class="hidden">Your assessment</legend>
<label><input type="radio" name="result" value="Accept">Accept</label>
<label><input type="radio" name="result" value="Request changes">Request changes</label>
<label><input type="radio" name="result" value="Need to try it">Need to try it</label></fieldset>
<textarea id="notes" rows="3" placeholder="Command, action, what you expected and what happened"></textarea>
<div class="actions"><button class="primary" id="copy" type="button">Copy feedback</button><button id="save" type="button">Save feedback</button><span id="message" role="status"></span></div>
<p class="hint">Copy the feedback into chat or save it as a text file. Nothing is submitted automatically. Save before leaving this page.</p></section>
<div class="prevnext">{pager}</div></main></div>
<footer>Ascend NX &nbsp; / &nbsp; Offline project review &nbsp; · &nbsp; Gate {key} &nbsp; · &nbsp; Source identifiers are SHA-256 prefixes.</footer>
<script>{SCRIPT}</script></body></html>"""

SCRIPT = r"""
const pick=id=>document.getElementById(id);
const key=document.body.dataset.key;
const selected=document.querySelector('nav a[aria-current]');
if(selected){
 const nav=selected.closest('nav');
 const rail=nav.closest('.rail');
 if(nav.scrollWidth>nav.clientWidth) nav.scrollLeft=selected.offsetLeft-nav.clientWidth/2;
 if(selected.offsetTop+selected.offsetHeight>rail.clientHeight)
  rail.scrollTop=selected.offsetTop+selected.offsetHeight-rail.clientHeight+10;
}
const views=document.querySelector('.views');
if(views){
 const tabs=[...views.querySelectorAll('button')];
 const select=tab=>{
  for(const other of tabs){
   other.setAttribute('aria-pressed',String(other===tab));
   pick('photo'+other.dataset.image).hidden=other!==tab;
  }
  pick('enlarge').href=pick('photo'+tab.dataset.image).querySelector('a').href;
 };
 for(const tab of tabs)tab.onclick=()=>select(tab);
 views.hidden=false;
 select(tabs[0]);
}
function feedback(){
 const verdict=document.querySelector('[name=result]:checked');
 const scene=views?.querySelector('[aria-pressed=true]')?.textContent;
 return ['Ascend NX · '+key+' · '+document.querySelector('h1').textContent,
 'Source '+document.body.dataset.rev+(scene?' · '+scene:''),
 'Decision — '+(verdict?.value||'No decision yet'),pick('question').textContent,pick('notes').value.trim()||'No notes'].join('\n');
}
pick('save').onclick=()=>{
 const link=document.createElement('a');
 link.href=URL.createObjectURL(new Blob([feedback()],{type:'text/plain;charset=UTF-8'}));
 link.download='Ascend_NX-'+key+'-feedback.txt';
 document.body.appendChild(link);link.click();link.remove();
 setTimeout(()=>URL.revokeObjectURL(link.href),2500);
 pick('message').textContent='Text file requested.';
};
pick('copy').onclick=async()=>{
 try{
  const value=feedback();
  if(!navigator.clipboard?.writeText)throw new Error();
  await navigator.clipboard.writeText(value);
  pick('message').textContent='Copied. Paste it into chat.';
 }catch{
  const t=document.createElement('textarea');t.value=feedback();document.body.appendChild(t);t.select();
  const ok=document.execCommand('copy');t.remove();
  pick('message').textContent=ok?'Copied. Paste it into chat.':'Clipboard unavailable. Use Save feedback.';
 }
};
const input=pick('iconFilter');
function revealTools(){
 if(input && location.hash==='#tools'){
  const gallery=pick('tools');
  gallery.open=true;
  gallery.scrollIntoView({block:'start'});
 }
}
addEventListener('hashchange',revealTools);
revealTools();
if(input)input.oninput=pick('iconArea').onchange=()=>{
 const search=input.value.toLowerCase().trim();
 const area=pick('iconArea').value;
 let count=0;
 for(const x of document.querySelectorAll('.tool')){
  x.hidden=(area && area!==x.dataset.area)||!(x.title+' '+x.textContent).toLowerCase().includes(search);if(!x.hidden)count++;
 }
 pick('iconCount').textContent=count+' results';
};
"""
for page,g in enumerate(gates):
    source=boilerplate(g,page)
    (ROOT/label(g['key'])).write_text(source,encoding='utf-8',newline='\n')
    if page==spec['focus']:
        (ROOT/'index.html').write_text(source,encoding='utf-8',newline='\n')
print('Review pages',len(gates),'current',gates[spec['focus']]['key'])
