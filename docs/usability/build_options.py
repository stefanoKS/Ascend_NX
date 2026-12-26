"""Generate the optional, offline review companion. Uses markdown-it-py 2.2.0."""

from html import escape
from pathlib import Path
import re
import posixpath

from markdown_it import MarkdownIt

HERE = Path(__file__).resolve().parent
PAGES = {
    "BASE": "Overview",
    "WINDOWS": "Sketch & Through tools",
    "EXTENT": "Extrude & Revolve",
    "SELECTION": "Swept, Blend & Chamfer",
    "LAW": "Law Extension",
    "ICONS": "Thicken",
    "HOLE": "Hole & Thread",
    "WALL": "Shell & Draft",
    "PATTERN": "Pattern",
    "MIRROR": "Mirror",
    "STEP": "STEP transfer",
    "ROBOT": "UR10e",
}
md = MarkdownIt("commonmark", {"html": False, "linkify": False}).enable("table")


def render_page(key):
    path = {"STEP": "STEP-WINDOWS.md", "ROBOT": "../guides/UR10E.md"}.get(key, key+"-OPTIONS.md")
    body = md.render((HERE/path).read_text(encoding="utf-8"))
    if key == "ROBOT":
        def rebase(match):
            target = posixpath.normpath(posixpath.join(posixpath.dirname(path), match[1]))
            return f'href="{target}"'
        body = re.sub(r'href="(?!https?:|#)([^"]+)"', rebase, body)
    for dest in PAGES:
        source = {"STEP": "STEP-WINDOWS.md", "ROBOT": "../guides/UR10E.md"}.get(dest, dest+"-OPTIONS.md")
        body = body.replace('href="'+source+'"', 'href="#'+dest.lower()+'"')
    body = body.replace("<table>", '<div class="table"><table>').replace("</table>", "</table></div>")
    return (f'<article id="{key.lower()}"><a class="source" href="{path}">Source notes</a>'
            + body + '<a class="back" href="#top">Back to topics ↑</a></article>')


nav = "".join(f'<a href="#{k.lower()}">{escape(title)}</a>' for k, title in PAGES.items())
articles = "\n".join(render_page(k) for k in PAGES)
html = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Option checks · Ascend NX</title><style>
:root{color:#152d3a;background:#f4f7f8;font:16px/1.58 "Segoe UI",system-ui,sans-serif}
*{box-sizing:border-box}body{margin:0}a{color:#006755;text-underline-offset:3px;overflow-wrap:anywhere}
header{background:#123a4b}header div,main{max-width:1330px;margin:auto;padding:18px 4%}
header div{display:flex;align-items:center;flex-wrap:wrap;gap:12px 25px}header a{color:white;font-size:14px}
header a:first-child{display:flex;gap:12px;align-items:center;margin-right:auto;text-decoration:none;font-size:21px;font-weight:650}
header img{width:32px;height:32px}main{display:grid;grid-template-columns:220px minmax(0,1fr);gap:28px;padding-block:32px}
aside{align-self:start;position:sticky;top:12px;max-height:96vh;overflow:auto}
aside>strong{font-size:13px;letter-spacing:.09em;text-transform:uppercase}nav{margin:14px 0 24px}
nav a{display:block;text-decoration:none;padding:9px 10px;border-radius:5px;font-weight:600;font-size:14px;color:#1b4053}
nav a[aria-current=page],nav a:hover{background:#dbeee9;color:#054c46}
aside p{font-size:13px;color:#43616e}button{font:inherit;color:#173b4c;cursor:pointer;background:white;border:1px solid #b6c8ce;padding:7px 12px;border-radius:5px;font-weight:600;font-size:14px}
article{overflow-wrap:anywhere;background:white;border:1px solid #dce5e9;border-radius:9px;padding:clamp(16px,3vw,42px);margin-bottom:22px;scroll-margin-top:15px}
article>:first-child{margin-top:0}article>.source{float:right;font-size:13px;margin-left:16px}
h1,h2,h3{line-height:1.25;letter-spacing:-.02em}h1{font-size:clamp(26px,3vw,36px);margin:0 0 19px}
h2{font-size:23px;margin:38px 0 13px;border-top:1px solid #d5e1e5;padding-top:22px}
h3{margin:27px 0 9px;font-size:19px}li{margin:8px 0}ul,ol{padding-left:24px}
.table{overflow:auto;margin:19px 0;border:1px solid #d6e2e7;border-radius:6px}
table{border-collapse:collapse;font-size:14px;width:100%;min-width:610px;text-align:left}
th,td{padding:12px 14px;vertical-align:top}th{background:#e5eff2;color:#1b4053;font-weight:650}
td{border-top:1px solid #e2eaee}td:first-child{width:20%;font-weight:600}tr:nth-child(even) td{background:#f7fafb}
code{font-size:.91em;color:#12556b;background:#edf4f6;border-radius:3px;padding:2px 4px}pre{border-radius:5px;padding:14px;background:#153c4c;white-space:pre-wrap;word-break:break-word}
pre code{color:white;font-size:13px;background:none;padding:0}img{max-width:100%}a.back{display:inline-block;margin-top:18px}
@media(max-width:850px){main{display:block;padding-block:20px}aside{position:static;max-height:none;overflow:visible}nav{display:flex;flex-wrap:wrap;gap:4px}nav a{font-size:13px;padding:6px 8px;border:1px solid #d3e4e7}article{margin-top:20px}}
@media print{header,aside,.back,.source{display:none!important}body{background:white}main{padding:0;display:block}article{padding:0;border:none}table{min-width:auto;font-size:9pt}.table{overflow:visible}tr{break-inside:avoid}pre{white-space:pre-wrap}pre code{color:#123a4b}}
</style></head><body id="top">
<header><div><a href="index.html"><img src="ascend.svg" alt="">Ascend NX</a>
<a href="BASE-COMMANDS.html">Find a command</a><a href="B0.html">Part review</a><a href="B1.html">Assembly review</a></div></header>
<main><aside><strong>Option checks</strong><nav aria-label="Tool topics">""" + nav + """</nav>
<button id="print" type="button">Print this topic</button>
<p>Choose a topic, then use Ctrl+F to find a setting. Wide tables scroll horizontally on small screens.</p></aside>
<div>""" + articles + """</div></main>
<script>
const all=[...document.querySelectorAll('article')], nav=[...document.querySelectorAll('nav a')];
function activate(){
 const tab=all.find(section=>'#'+section.id===location.hash)||all[0];
 for(const section of all)section.hidden=section!==tab;
 for(const link of nav){
  if(link.hash==='#'+tab.id)link.setAttribute('aria-current','page');
  else link.removeAttribute('aria-current');
 }
 if(innerWidth<=850 && location.hash && location.hash!=='#top')tab.scrollIntoView();
 else scrollTo(0,0);
}
document.getElementById('print').onclick=()=>print();
window.addEventListener('hashchange',activate);
document.querySelectorAll('.back').forEach(a=>a.onclick=e=>{e.preventDefault();scrollTo(0,0);document.querySelector('nav [aria-current]').focus()});
activate();
</script></body></html>"""
(HERE/"OPTIONS.html").write_text(html+"\n", encoding="utf-8", newline="\n")
print("Published", len(PAGES), "topics,", html.count("<table>"), "tables")
