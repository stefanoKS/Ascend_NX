"""Build the standalone spline comparison from numerical measurements."""

from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "evidence"
sys.path.insert(0, str(HERE))
from check_spline_reference import points


def read(name):
    return json.loads((EVIDENCE / name).read_text(encoding="utf8"))


def package():
    data = read("U21-splines.json")
    reference = read(data["reference"])
    part = read("U21-part.json")
    if {r["source_sha256"] for r in part.values()} != {data["source_sha256"]}:
        raise ValueError("The part walk and spline trials must use the same build.")
    records = []
    for family, cases in data["series"].items():
        group = ("Controls" if family in reference["control_set"] else
                 "Spacing study" if family in reference["tie_study"] else
                 "Held back" if family in reference["independent_set"] else "Initial")
        for row in cases:
            n = row["count"]
            nx = reference["series"][family][str(n)]
            if row["nx_length_mm"] != nx["length_mm"] or row["poles"] != nx["poles"]:
                raise ValueError(f"Recheck {family}, {n} inputs")
            xyz = [[round(x, 8) for x in pt] for pt in points(family, n)]
            records.append(dict(row, family=family, group=group, xyz=xyz, samples=nx["xyz_mm"]))
    if len(records) != data["summary"]["all"]["cases"] or len({(r["family"], r["count"]) for r in records}) != len(records):
        raise ValueError("Missing or repeated case")
    return dict(cases=records, stats=data["summary"], reference=reference["reference"],
                source=data["source_sha256"], parameters=reference["sample_parameters"])


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Studio Spline · NX comparison · Ascend NX</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#142f43;background:#f4f7f9;font:15px/1.5 "Segoe UI",system-ui,sans-serif}
header{background:#112e43;border-bottom:4px solid #09a9aa}nav,main{width:min(1160px,94%);margin:auto}
nav,.bar,.tools,.legend,.jump{display:flex;align-items:center;gap:10px 18px;flex-wrap:wrap}
nav{padding:14px 0}nav a{color:#fff;text-decoration:none}nav a:first-child{display:flex;align-items:center;
gap:10px;font-size:18px;font-weight:650;margin-right:auto}nav img{width:32px}
main{padding:28px 0 44px}a{color:#006859;text-underline-offset:3px}a:hover{text-decoration:underline}
h1,h2,p,dl,dd,figure{margin:0}h1{font-size:clamp(28px,4vw,40px);line-height:1.13;letter-spacing:-.025em}
h2{font-size:21px;line-height:1.25}p{max-width:86ch;margin-top:9px}small,.tag{font-weight:650;color:#006859}
.tag{text-transform:uppercase;letter-spacing:.085em;font-size:12px;margin-bottom:7px}
.stats{display:grid;grid-template-columns:repeat(4,1fr);margin:21px 0;background:white;border:1px solid #d2e0e6;border-radius:8px}
.stats div{padding:13px 18px;border-right:1px solid #d2e0e6}.stats div:last-child{border:0}
.stats b{display:block;color:#045968;font-size:24px;font-weight:650}.stats span,dt,.note{color:#455e70;font-size:13px}
.panel{border:1px solid #c5d8e0;border-radius:9px;background:white;margin-bottom:20px;overflow:hidden}
.tools{background:#eaf2f5;padding:12px 18px;align-items:end;border-bottom:1px solid #d0dfe6}
.tools label{font-size:13px;font-weight:650}select,button,input{font:inherit;accent-color:#006d69}
button,select{border:1px solid #a0b8c7;color:#143a52;background:white;padding:7px 10px;cursor:pointer;border-radius:4px;font-size:14px}
select{display:block;margin-top:3px;width:100%}.grow{flex:1 1 200px}button:hover{background:#e2f2f0;border-color:#00877c}
button:focus-visible,select:focus-visible,a:focus-visible,input:focus-visible,summary:focus-visible{outline:3px solid #d57500;outline-offset:2px}
button:disabled{color:#9aacb8;cursor:default}.view{display:grid;grid-template-columns:minmax(0,1fr) 306px}
figure{padding:15px 20px;min-width:0}.bar{justify-content:space-between}.bar label{font-size:13px}
svg{display:block;width:100%;height:auto;margin:10px 0;background:#fbfdfe;border:1px solid #e3ebef;border-radius:4px}
.legend{font-size:13px;color:#314e60}.legend span{display:flex;align-items:center;gap:6px}.key{display:inline-block}
.path{width:20px;height:3px;background:#016087}.dot{border:2px solid #006d69;border-radius:50%;width:11px;height:11px}
.diamond{background:#ba490e;width:10px;height:10px;transform:rotate(45deg)}aside{border-left:1px solid #d2e0e6;padding:17px 20px}
dl{display:grid;gap:8px;margin-top:12px}dl div{border-top:1px solid #e1ebf0;padding-top:7px}
dd,.stats,td{font-variant-numeric:tabular-nums}dd{font-size:16px;font-weight:600}.jump{padding:12px 18px;
border-top:1px solid #d2e0e6;background:#f7fafb;gap:7px}.jump strong{font-size:13px;margin-right:5px}
section{margin-top:24px}.cols{display:grid;grid-template-columns:1fr 1fr;gap:28px}
details{background:white;border:1px solid #c7d9e1;border-radius:6px;margin-top:17px;padding:12px 16px}
summary{font-weight:650;color:#075f62;cursor:pointer}.table{overflow:auto;max-height:380px}
table{width:100%;border-collapse:collapse;text-align:right;font-size:14px}th,td{padding:6px 11px;border-bottom:1px solid #dee9ee;white-space:nowrap}
th{background:#eaf2f5;position:sticky;top:0}th:first-child,td:first-child{text-align:left}td button{padding:3px 8px}
tr[aria-current=true]{background:#d3eeeb}code{overflow-wrap:anywhere}footer{border-top:1px solid #cbdbe2;padding-top:14px;margin-top:24px}
@media(max-width:850px){.view,.cols{grid-template-columns:1fr}.stats{grid-template-columns:1fr 1fr}.stats div:nth-child(2n){border:0}
aside{border-top:1px solid #d2e0e6;border-left:0}dl{grid-template-columns:1fr 1fr}.legend{gap:7px 12px}.tools{gap:8px}}
@media(max-width:490px){nav{font-size:13px;gap:9px}nav a:first-child{width:100%}figure,aside,.tools,.jump{padding:12px}
.grow{flex-basis:100%}.stats b{font-size:20px}.stats div{padding:10px}.bar h2{font-size:18px}.tools label{max-width:100%}
dd{font-size:14px}.cols{gap:19px}.jump button{font-size:13px}.jump strong{width:100%}}
@media print{nav,.jump,.tools,details{display:none}header{border:0}body{background:white;font-size:12px}main{width:100%}.panel{break-inside:avoid}}
</style></head><body>
<header><nav aria-label="Review"><a href="index.html"><img src="../../bat/AscendNX.png" alt="">Ascend NX</a>
<a href="U21.html">U21 review</a><a href="U21-COMMANDS.html?find=Studio%20Spline">Commands</a>
<a href="U21-CHECKS.html">Tests</a></nav></header>
<main>
<div class="tag">U21 &nbsp; / &nbsp; Geometry comparison</div>
<h1>Studio Spline in Ascend NX and Siemens NX</h1>
<p>The same points can produce different bends. These tests compare open degree 5 curves by length, knot placement and coordinates at five positions along each curve. The measurements come from the CAD models.</p>
<div class="stats" aria-label="Combined results">
<div><b id="lengths">—</b><span>Lengths within 0.001 mm</span></div>
<div><b id="knots">—</b><span>Knot sets within 10⁻¹⁰</span></div>
<div><b id="samples">—</b><span>Interior point pairs</span></div>
<div><b id="worst">—</b><span>Largest sampled gap in mm</span></div></div>
<div class="panel" id="comparison">
<div class="tools"><label class="grow">Point set<select id="family"></select></label>
<label>Inputs<select id="count"></select></label>
<label>Projection<select id="plane"><option value="iso">Isometric</option><option>XY</option><option>XZ</option><option>YZ</option></select></label>
<button id="prev" type="button">← Previous</button><button id="next" type="button">Next →</button></div>
<div class="view"><figure><div class="bar"><h2 id="caseLabel">Measured curve</h2><label><input id="controls" type="checkbox"> Show control polygon</label></div>
<svg viewBox="0 0 750 320" id="plot" role="img" aria-labelledby="plotTitle plotDetails"></svg>
<figcaption><div class="legend"><span><i class="key path"></i>Ascend curve</span><span><i class="key dot"></i><span id="dotlabel">Input points</span></span>
<span><i class="key diamond"></i>NX samples</span></div><p class="note">Each view fits the selected case. The plotted line uses rounded display poles. Reported values use full CAD precision. A sample can overlap an input in projection.</p></figcaption>
</figure><aside aria-live="polite"><small id="series"></small>
<dl><div><dt>Ascend length</dt><dd id="a"></dd></div><div><dt>Siemens NX length</dt><dd id="n"></dd></div>
<div><dt>Absolute length difference</dt><dd id="length"></dd></div><div><dt>Largest of five point gaps</dt><dd id="gap"></dd></div>
<div><dt>Largest knot difference</dt><dd id="knot"></dd></div><div><dt>Degree / poles</dt><dd id="basis"></dd></div></dl>
</aside></div>
<div class="jump"><strong>Compare examples</strong><button id="part">Three-point sketch</button><button id="tie">13 points, equal spacing</button>
<button id="other">16 points, equal spacing</button><button id="pole">By Poles</button><button id="peak">Largest length difference</button></div></div>
<noscript>Use JavaScript to view the comparison, or open the <a href="evidence/U21-splines.json">measured values</a>.</noscript>
<div class="cols"><div><h2>What changed</h2>
<p>On two to five through points, the new curve reaches degree 5 by degree elevation. On longer unconstrained open fits, the solver adjusts interior knots near averaged chord parameters. It sums each window from its last station so an equal-spacing tie has a consistent result. Guard checks retain the ordinary basis if needed.</p>
<p>Existing projects keep their saved method. By Poles needs at least six poles for degree 5. Tests also check that all four smaller counts leave the model unchanged.</p></div>
<div><h2>How to read the results</h2>
<p>The initial 129 cases included 34 held back for evaluation. The spacing study added 93 unique cases. The final 102 controls used six other spacings, up to 61 inputs. A spacing title gives the X increment and alternating Y amplitude in millimeters.</p>
<p>Each orange diamond is a point evaluated independently by Siemens NX 2406.1700 at a fixed parameter. These finite measurements cannot establish a bound along the full curve. Constrained ends, periodic splines, other degrees and operator interaction require separate checks.</p></div></div>
<details><summary id="listTitle">Browse the measurements</summary>
<p><label>Group <select id="group" style="width:auto;display:inline-block"><option>All</option><option>Initial</option><option>Held back</option><option>Spacing study</option><option>Controls</option></select></label></p>
<div class="table" tabindex="0" role="region" aria-label="Curve measurements"><table>
<thead><tr><th>Point set</th><th>Inputs</th><th>Ascend mm</th><th>NX mm</th><th>|Δ| mm</th><th>Max gap mm</th></tr></thead>
<tbody id="results"></tbody></table></div></details>
<section class="cols"><div><h2>Next check</h2><p>Compare a periodic section or a constrained end on the same part. Verify the derivative and the selected side after a parent edit. For the current part, try the <a href="U21-WALK.html#en-07">modeling steps</a>.</p></div>
<div><h2>Operator input</h2><p>No input is needed to replay these results. If a curve differs, record the first different pick, units, point order, spacing and end constraints in the <a href="U21.html#feedback-title">local review form</a>.</p></div></section>
<footer><a href="evidence/U21-nx2406.json">NX reference</a> · <a href="evidence/U21-splines.json">Ascend results</a> ·
<a href="check_spline_reference.py">Replay script</a> · <a href="@@TOPIC@@">Siemens dialog reference</a>
<p class="note">Source <code id="source"></code>. Run <code>python -IB -X utf8 docs/usability/check_spline_reference.py</code> in a prepared checkout. The replay uses the stored measurements and runs offline.</p></footer>
</main>
<script id="measured" type="application/json">@@DATA@@</script>
<script>
'use strict';
const data=JSON.parse(document.getElementById('measured').textContent);
const el=id=>document.getElementById(id), put=(id,s)=>{el(id).textContent=s};
const cases=data.cases,names=[...new Set(cases.map(r=>r.family))],stats=data.stats.all;
const labels={irregular:'Part and extensions',diagonal:'Diagonal',turn:'Turning path',zigzag:'Spatial zigzag',parabola:'Rising arc',spatial:'Spatial arc',wave:'Wave',equal:'Equal spacing',poles:'Control poles'};
const title=k=>labels[k]||k.replace('steps ','Spacing ').replace(',', ' / ');
const mm=n=>n.toFixed(9)+' mm', compact=n=>n===0?'0':Math.abs(n).toExponential(3).replace('e-','e−');
put('lengths',stats.lengths_within_1um+' / '+stats.cases);
put('knots',stats.knots_within_1e_10+' / '+stats.cases);
put('samples',stats.sampled_points.toLocaleString('en-US'));put('worst',compact(stats.max_sample_gap_mm));
put('source',data.source.slice(0,12));put('listTitle','Browse all '+cases.length+' measurements');
names.forEach(k=>el('family').add(new Option(title(k),k)));
let active=0;
function draw(row){
 const poles=row.view_poles_mm, p=row.degree, t=[...Array(p+1).fill(0),...row.view_knots,...Array(p+1).fill(1)];
 function at(u){
  let j=p;
  while(j<poles.length-1 && t[j+1]<=u) j++;
  const d=poles.slice(j-p,j+1).map(pt=>pt.slice());
  for(let k=1;k<=p;k++) for(let a=p;a>=k;a--){
   const pos=a+j-p, weight=(u-t[pos])/(t[pos+p+1-k]-t[pos]);
   for(let b=0;b<3;b++) d[a][b]=(1-weight)*d[a-1][b]+weight*d[a][b];
  }
  return d[p];
 }
 const plane=el('plane').value;
 function project([x,y,z]){
  if(plane==='XY')return [x,-y];if(plane==='XZ')return [x,-z];if(plane==='YZ')return [y,-z];
  return [(x-y)/Math.sqrt(2),(x+y-2*z)/Math.sqrt(6)];
 }
 const steps=Math.max(320,poles.length*32), trace=Array.from({length:steps+1},(_,i)=>at(i/steps));
 const poly=el('controls').checked, pts=[...trace,...row.xyz,...row.samples,...(poly?poles:[])].map(project);
 const xs=pts.map(pt=>pt[0]),ys=pts.map(pt=>pt[1]),x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);
 const s=Math.min(688/Math.max(.00001,x1-x0),260/Math.max(.00001,y1-y0));
 function view(pt){const [x,y]=project(pt);return [(375+(x-(x0+x1)/2)*s).toFixed(3),(160+(y-(y0+y1)/2)*s).toFixed(3)]}
 function path(arr){return 'M'+arr.map(pt=>view(pt).join(',')).join(' L')}
 const desc=title(row.family)+' · '+row.count+' inputs, '+(row.family==='poles'?'By Poles':'Through Points');
 let svg='<title id="plotTitle">'+desc+'</title><desc id="plotDetails">Projected CAD curve, selected input positions and five independent NX samples. Maximum gap '+compact(row.max_sample_gap_mm)+' millimeters.</desc>';
 if(poly)svg+='<path d="'+path(poles)+'" fill="none" stroke="#899dab" stroke-width="1.6" stroke-dasharray="5 4"/>';
 if(poly)poles.forEach(pt=>{const [x,y]=view(pt);svg+='<rect x="'+(x-3)+'" y="'+(y-3)+'" width="6" height="6" fill="#899dab"/>'});
 svg+='<path d="'+path(trace)+'" fill="none" stroke="#016087" stroke-width="3.1" stroke-linejoin="round"/>';
 row.xyz.forEach((pt,i)=>{const [x,y]=view(pt);svg+='<circle cx="'+x+'" cy="'+y+'" r="4.8" fill="#fff" stroke="#006d69" stroke-width="2.4"><title>Input '+(i+1)+' · '+pt.join(', ')+' mm</title></circle>'});
 row.samples.forEach((pt,i)=>{const [x,y]=view(pt);svg+='<path d="M0 -7L7 0L0 7L-7 0Z" transform="translate('+x+' '+y+')" stroke="white" stroke-width="1.4" fill="#ba490e"><title>NX at '+data.parameters[i]+' · '+pt.map(n=>n.toFixed(6)).join(', ')+' mm</title></path>'});
 el('plot').innerHTML=svg;
 put('caseLabel',title(row.family)+' · '+row.count+' inputs');put('dotlabel',row.family==='poles'?'Input poles':'Input points');
 put('series',row.group+' · '+(row.family==='poles'?'By Poles':'Through Points'));
 put('a',mm(row.length_mm));put('n',mm(row.nx_length_mm));put('length',compact(row.error_mm)+' mm');
 put('gap',compact(row.max_sample_gap_mm)+' mm');put('knot',compact(row.max_knot_difference));put('basis',p+' / '+row.poles);
}
function select(i){
 if(i<0||i>=cases.length)return;
 active=i;const row=cases[i];el('family').value=row.family;el('count').replaceChildren();
 cases.forEach((r,j)=>{if(r.family===row.family)el('count').add(new Option(r.count,j))});
 el('count').value=i;el('prev').disabled=i===0;el('next').disabled=i===cases.length-1;
 draw(row);Array.from(el('results').rows).forEach(t=>t.setAttribute('aria-current',Number(t.dataset.i)===i));
}
function jump(f,n){select(cases.findIndex(r=>r.family===f&&r.count===n))}
function table(){
 const frag=document.createDocumentFragment();
 cases.forEach((r,i)=>{
  if(el('group').value!=='All'&&el('group').value!==r.group)return;
  const tr=document.createElement('tr');tr.dataset.i=i;tr.setAttribute('aria-current',active===i);
  const button=document.createElement('button');button.textContent=title(r.family);button.type='button';
  button.setAttribute('aria-label','Inspect '+title(r.family)+' with '+r.count+' inputs');
  button.onclick=()=>{select(i);el('family').focus({preventScroll:true});el('comparison').scrollIntoView({block:'start'})};
  tr.insertCell().append(button);
  [r.count,r.length_mm.toFixed(8),r.nx_length_mm.toFixed(8),compact(r.error_mm),compact(r.max_sample_gap_mm)].forEach(v=>tr.insertCell().textContent=v);
  frag.append(tr);
 });el('results').replaceChildren(frag)
}
el('group').onchange=table;el('family').onchange=()=>select(cases.findIndex(r=>r.family===el('family').value));
el('count').onchange=()=>select(+el('count').value);el('plane').onchange=el('controls').onchange=()=>draw(cases[active]);
el('prev').onclick=()=>select(active-1);el('next').onclick=()=>select(active+1);
el('part').onclick=()=>jump('irregular',3);el('tie').onclick=()=>jump('equal',13);el('other').onclick=()=>jump('equal',16);
el('pole').onclick=()=>jump('poles',7);el('peak').onclick=()=>select(cases.findIndex(r=>Math.abs(r.error_mm)===stats.max_length_error_mm));
table();jump('irregular',3);
</script></body></html>
"""


def main():
    topic = next(r["topic"] for r in read("U21-options.json") if r["id"] == "studio_spline")
    data = package()
    encoded = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    page = PAGE.replace("@@TOPIC@@", topic).replace("@@DATA@@", encoded)
    (HERE / "U21-SPLINES.html").write_text(page, encoding="utf8", newline="\n")
    print("Wrote U21-SPLINES.html for", len(data["cases"]), "curves")


if __name__ == "__main__":
    main()
