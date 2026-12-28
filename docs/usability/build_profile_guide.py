"""Create the offline U21 Profile and Polyline exercise from verified Qt captures."""
from hashlib import sha256
import json
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "evidence"
STEPS = ("tool", "first", "second", "stop", "pick", "end", "result")


def offset_comparison(signed):
    """Cross-check the recorded bodies and show the actual alternatives."""
    baseline = json.loads((EVIDENCE / "U21-nx-offsets.json").read_text("utf8"))
    labels = {
        "sheet": ("Open sheet", "開いたシート"),
        "solid-request": ("Explicit Solid", "ソリッド指定"),
        "sym-half": ("Symmetric, 0.5 mm", "対称 0.5 mm"),
        "sym-full": ("Symmetric, 1 mm", "対称 1 mm"),
        "sym-sheet": ("Symmetric + Sheet", "対称とシート指定"),
        "one-side": ("Single-Sided", "片側"),
        "pair": ("Two-Sided, −0.5 to 0.5", "両側 −0.5 ～ 0.5"),
        "zero-one": ("Two-Sided, 0 to 1", "両側 0 ～ 1"),
        "minus-one-zero": ("Two-Sided, −1 to 0", "両側 −1 ～ 0"),
        "minus-z": ("Reverse extrusion", "押し出し方向を反転"),
        "flip-order": ("Reverse section", "断面の向きを反転"),
        "back-input": ("Draw backwards", "逆向きに作図"),
        "back-input-minus-z": ("Reverse path and arrow", "作図と矢印を反転"),
        "back-input-flip-order": ("Reverse path and section", "作図と断面を反転"),
    }
    fields = ("outcome", "faces", "edges", "vertices", "area_mm2", "volume_mm3", "bounds_mm")
    matches = []
    for nx, local in zip(baseline["cases"], signed["cases"], strict=True):
        key = nx["id"]
        if key != local["id"] or key not in labels:
            raise ValueError("Unexpected offset case")
        sides = [{k: s.get(k) for k in fields} for s in (nx, local)]
        if (sides[0] == sides[1]) != local["match"]:
            raise ValueError(f"Check offset measurements for {key}")
        matches.append(dict(id=key, description=labels[key], nx=sides[0], ascend=sides[1],
                            agrees=local["match"], start=nx["path_start_mm"], z=nx["extrude_z"],
                            request=nx["request"], offset=nx["offset"], values=nx["values_mm"]))
    if ([m["id"] for m in matches] != list(labels)
            or [m["id"] for m in matches if not m["agrees"]] != ["solid-request", "one-side"]):
        raise ValueError("Review the offset instructions against both records")
    return matches


def measured():
    paths = json.loads((EVIDENCE / "U21-paths.json").read_text("utf8"))
    cases = {}
    for case in paths["profiles"]:
        language = case["language"]
        name = {"polyline": "line", "sketch_profile": "profile"}[case["tool"]]
        key = language + "-" + name
        if key in cases or tuple(case["frames"]) != STEPS:
            raise ValueError("Expected one ordered capture per step")
        if (case["changed_by_captions"] or not case["native_reopen"] or not case["undo_redo"]
                or case["sheet_area_mm2"] != sum(case["stroke_mm"]) * 5
                or case["faces"] != 2 or case["solids"]):
            raise ValueError("Check the actual section, labels, area and native replay")
        for frame in case["frames"].values():
            raw = (EVIDENCE / frame["file"]).read_bytes()
            if sha256(raw).hexdigest() != frame["sha256"]:
                raise ValueError(frame["file"])
            w, h = struct.unpack(">II", raw[16:24])
            if [w, h] != case["window_px"]:
                raise ValueError("Changed capture size")
            if frame["position"]:
                x, y = frame["position"]
                if not (0 <= x < w and 0 <= y < h):
                    raise ValueError("Control outside the window")
        cases[key] = case
    if set(cases) != {"en-line", "en-profile", "ja-line", "ja-profile"}:
        raise ValueError("Missing tool or language")
    for key in ("before", "after"):
        image = paths[key]
        if sha256((EVIDENCE / image["file"]).read_bytes()).hexdigest() != image["sha256"]:
            raise ValueError(image["file"])
    result = json.loads((EVIDENCE / "U21-wall.json").read_text("utf8"))
    if result["source_sha256"] != paths["source_sha256"]:
        raise ValueError("Different source builds for the path and wall trials")
    wall = {}
    for row in result["profiles"].values():
        check = row["checks"]
        if (check["sheet_area_mm2"] != 100 or check["volume_mm3"] != 100 or check["area_mm2"] != 250
                or check["solids"] != 1 or check["faces"] != 8 or check["undo_steps"] != 1
                or not all(check[key] for key in ("native_reopen", "undo_redo", "cancel_restored"))):
            raise ValueError("Verify the actual wall and its stored dimensions")
        if "images" in row:
            images = row["images"]
            for key in ("sheet", "wall", "result"):
                if sha256((EVIDENCE / images[key]["file"]).read_bytes()).hexdigest() != images[key]["sha256"]:
                    raise ValueError(images[key]["file"])
            wall[row["language"]] = {key: img["file"] for key, img in images.items()}
    if set(wall) != {"en", "ja"}:
        raise ValueError("Both wall examples must be present")
    signed = json.loads((EVIDENCE / "U21-offsets.json").read_text("utf8"))
    if signed["source_sha256"] != result["source_sha256"]:
        raise ValueError("Repeat the signed wall comparison on the current program")
    pairs = next(row["images"] for row in signed["cases"] if row["id"] == "zero-one")
    for lang in wall:
        for side, volume, area in (("forward", 105, 262), ("reverse", 95, 238)):
            rec = pairs[lang + "-" + side]
            if rec["outcome"] != "solid":
                raise ValueError("Missing solid")
            if (rec["volume_mm3"], rec["area_mm2"]) != (volume, area):
                raise ValueError("The signed wall changed side")
            if sha256((EVIDENCE / rec["file"]).read_bytes()).hexdigest() != rec["sha256"]:
                raise ValueError(rec["file"])
            wall[lang][side] = rec["file"]
    return dict(cases=cases, wall=wall, comparisons=offset_comparison(signed),
                build=paths["source_sha256"][:12], prior=paths["prior"],
                before=paths["before"]["file"], after=paths["after"]["file"])


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Open profile exercise · U21 · Ascend NX</title>
<style>@@CSS@@
.summary{max-width:77ch}.tools{align-self:end}.head{align-items:end}.mode{display:flex;gap:0;max-width:100%}
.mode button{border-radius:0;padding:7px 14px}.mode button:first-child{border-radius:5px 0 0 5px}
.mode button:last-child{border-radius:0 5px 5px 0;border-left:0}.mode button[aria-pressed=true]{color:white;background:#143b51;border-color:#143b51}
.panel{grid-template-columns:minmax(0,1fr) minmax(300px,29%)}.scene img{aspect-ratio:auto}
#ring{width:clamp(16px,2.6%,34px);border-width:2px}
#setup{font-size:13px;color:#34596b}#outer{flex-wrap:wrap}
h2{letter-spacing:-.01em}#stepname{font-size:14px;font-weight:600;color:#006357}
#keys{display:flex;flex-wrap:wrap;gap:10px 6px;align-items:center;margin:17px 0 8px}
kbd{display:inline-block;padding:5px 10px;color:#10394c;background:#f5f9fc;font:600 15px/1.4 "Segoe UI","Yu Gothic UI",sans-serif;
 border:1px solid #b1c9d6;box-shadow:0 2px 0 #b1c9d6;border-radius:5px}
.expected strong{display:block;margin-bottom:4px}.expected p{overflow-wrap:anywhere}.tools button{min-width:54px}
#keys:empty{display:none}
.stepinfo{padding-top:12px;border-top:1px solid #dbe6ea;display:flex;gap:9px;justify-content:space-between}
#facts{color:#36556a;font-size:13px}
details{border:1px solid #c4d5dc;background:white;padding:14px 18px;border-radius:7px;margin-bottom:18px}
summary{cursor:pointer;color:#114354;font-weight:630}details p{max-width:92ch;margin-top:12px}
.duo{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin:16px 0 4px}
.duo a{color:inherit;text-decoration:none;font-weight:600;font-size:14px}.duo img{display:block;width:100%;height:auto;border-radius:5px;margin-top:7px}
#decision{display:block;margin-top:12px}.note{display:flex;gap:12px;flex-wrap:wrap;justify-content:space-between}
footer{padding:9px 0}html[lang=ja] #detail,html[lang=ja] #outcome{line-break:strict}
#wall{margin:24px 0;scroll-margin-top:16px;border:1px solid #bfced7;background:#fff;border-radius:8px;overflow:hidden}
#wall .wallheading{display:flex;align-items:end;justify-content:space-between;flex-wrap:wrap;gap:12px;padding:18px 20px}
#wall h2{margin:3px 0 0}#wallActions{display:flex;flex-wrap:wrap;gap:6px}
#wallActions button{font-size:14px;padding:7px 13px}
#wallActions [aria-pressed=true]{background:#005e72;color:#fff;border-color:#005e72}
.wallgrid{display:grid;grid-template-columns:minmax(0,1fr) minmax(300px,31%);border-top:1px solid #cedbe3}
#wallPic{display:block;background:#e7eff5;align-content:center}#wallImage{display:block;width:100%;height:auto}
.wallbody{padding:22px;background:#f4f8fa}.wallbody p{margin:12px 0;max-width:55ch}
#wallMetric{color:#074553;font-size:32px;line-height:1.12;font-weight:670;font-variant-numeric:tabular-nums}
#wallFormula{display:block;overflow-wrap:anywhere;border-left:3px solid #009b8f;padding:6px 10px;font-weight:600;background:#e3f2ef}
.wallbody footer{font-size:14px}.wallbody small{display:block;color:#466172}
#nx-compare{margin:22px 0;padding:20px;background:white;border:1px solid #c4d5dc;border-radius:8px;scroll-margin:14px}
#nx-compare h2{margin:5px 0 12px}
#nx-compare .compare-controls{display:flex;gap:12px 18px;align-items:center;flex-wrap:wrap}
#nx-compare select{width:min(100%,335px);padding:8px 6px;min-width:0;font-size:15px;font-weight:600}
#nx-compare label{display:flex;align-items:center;gap:7px;cursor:pointer;font-size:15px}
#nx-compare input{width:17px;height:17px;margin:0}
.compare-info{display:grid;grid-template-columns:minmax(200px,24%) minmax(0,1fr);gap:15px;margin-top:17px}
.compare-figure{display:flex;flex-direction:column;justify-content:center;align-items:center;gap:6px;border-radius:6px;background:#eef5f9;padding:9px}
.compare-figure svg{display:block;width:100%;max-width:290px;height:auto;color:#19435b}
.compare-figure span{font-size:14px;font-variant-numeric:tabular-nums}
#pairNotes{color:#39586b;font-size:14px;margin-top:10px}
#compareState{background:#e2f4ee;border-left:4px solid #0b8979;border-radius:3px;padding:9px 13px;line-height:1.5}
#compareState[data-match=false]{border-color:#ba5b0c;background:#fff3e0;color:#693400}
#comparison{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin:15px 0}
#comparison>div{min-width:0}#comparison h3{font-size:15px;margin:0 0 4px}
#comparison strong{display:block;font-size:21px;font-weight:640;color:#17354a;line-height:1.35}
#comparison p{font-size:14px;margin-top:3px;font-variant-numeric:tabular-nums}
#resultNotes{color:#476070;font-size:14px}
#nx-compare .sourceLinks{font-size:14px;display:flex;flex-wrap:wrap;gap:6px 14px;margin-top:10px}
@media(max-width:760px){#nx-compare{padding:14px}.compare-info{display:block}.compare-figure{margin-bottom:14px}.compare-figure svg{max-width:220px}#comparison{gap:9px}#comparison strong{font-size:17px}}
@media(max-width:420px){#comparison{grid-template-columns:1fr}}
@media(max-width:940px){.wallgrid{display:block}.wallbody{padding:16px}.wallbody p{max-width:100%}
#wall .wallheading{padding:15px}#wallActions button{flex:1 1 auto;padding:6px 10px}}
@media(max-width:1010px){.panel{grid-template-columns:1fr}.tools{justify-content:flex-end}
aside{grid-template-columns:minmax(0,1fr) minmax(240px,40%)}.instruction{grid-column:1;grid-row:1/3}h2{margin-bottom:6px}.summary{max-width:90ch}}
@media(max-width:670px){aside{display:flex;padding:14px}.tools{justify-content:flex-start;gap:8px}.mode{width:100%;flex-basis:100%}
.mode button{flex:1}.tools #back,.tools #next{flex:1;font-size:14px;min-width:90px}
#outer{padding:8px 12px}.duo{display:block}.duo a{display:block;margin-bottom:13px}details{padding:12px}.note a{display:block}}
@media print{.tools,.steps,.progress,#outer,header,details,footer,.note{display:none}aside,.panel{display:block}.panel{break-inside:avoid}}
</style></head>
<body>
<header><nav aria-label="Ascend NX"><a class="brand" href="index.html"><img src="ascend.svg" alt="">Ascend NX</a>
<a href="U21.html" id="review">U21 review</a><a href="U21-WALK.html" id="more">Datum to sheet</a>
<button id="lang" type="button">日本語</button></nav></header>
<main><div class="head">
 <div><p class="kicker" id="kicker"></p><h1 id="title"></h1><p id="intro" class="summary"></p></div>
 <div class="tools"><div id="tool" class="mode" role="group"><button type="button" id="line">Polyline</button><button type="button" id="profile">Profile</button></div>
 <button type="button" id="back">← Back</button><button type="button" id="next">Next →</button></div>
</div>
<div class="progress"><strong id="number"></strong><progress id="progress" value="1" max="7" aria-label="Step"></progress><span id="setup"></span></div>
<div class="panel"><figure>
 <div class="scene"><a id="open" target="_blank" rel="noopener"><img id="shot" alt=""></a><div id="ring" hidden></div></div>
 <div id="outer"><label><input id="target" type="checkbox" checked> <span id="toggle"></span></label><a id="full" target="_blank" rel="noopener">Full view ↗</a></div>
</figure>
<aside>
 <div aria-live="polite" class="instruction"><p class="kicker" id="stepname"></p><h2 id="action"></h2><p id="detail"></p><div id="keys"></div></div>
 <div class="expected"><strong id="expect"></strong><p id="outcome"></p></div>
 <div class="stepinfo"><span id="facts"></span><a href="evidence/U21-paths.json" id="evidence"></a></div>
</aside></div>
<div class="steps" id="steps" role="group"></div>
<details><summary id="compare"></summary><p id="what"></p>
 <div class="duo"><a id="old" target="_blank" rel="noopener"><span id="then"></span><img alt="" id="before"></a>
 <a id="new" target="_blank" rel="noopener"><span id="now"></span><img alt="" id="after"></a></div>
 <small id="source"></small></details>
<section id="wall" aria-labelledby="wallHeading">
 <div class="wallheading">
  <div><p class="kicker" id="wallKicker"></p><h2 id="wallHeading"></h2></div>
  <div id="wallActions" role="group" aria-labelledby="wallHeading">
   <button type="button" data-view="sheet"></button><button type="button" data-view="wall"></button><button type="button" data-view="result"></button>
   <button type="button" data-view="forward"></button><button type="button" data-view="reverse"></button>
  </div>
 </div>
 <div class="wallgrid">
  <a target="_blank" rel="noopener" id="wallPic"><img id="wallImage" width="1560" height="920" alt=""></a>
  <div class="wallbody">
   <div aria-live="polite"><strong id="wallMetric"></strong><p id="wallInstruction"></p>
    <span id="wallFormula"></span><p id="wallExplanation"></p></div>
   <small id="wallSetup"></small>
   <footer><a id="wallEvidence" href="evidence/U21-wall.json"></a> · <a id="wallCode" href="wall_flow.py"></a></footer>
  </div>
 </div>
</section>
<section id="nx-compare" aria-labelledby="compareHeading">
 <p class="kicker" id="pairKicker"></p><h2 id="compareHeading"></h2>
 <div class="compare-controls"><select id="caseMenu" aria-labelledby="compareHeading"></select>
 <label><input type="checkbox" id="exceptions"><span id="onlyDiff"></span></label></div>
 <p id="pairNotes"></p>
 <div class="compare-info" aria-live="polite">
  <div class="compare-figure">
   <svg viewBox="0 0 296 206" role="img" aria-labelledby="figureTitle">
    <title id="figureTitle"></title>
    <defs><pattern id="minor" width="16" height="16" x="36" y="6" patternUnits="userSpaceOnUse">
     <path d="M0 0 H16 M0 0 V16" fill="none" stroke="#b6d0df" stroke-width="1"/>
    </pattern></defs>
    <rect x="12" y="12" width="255" height="178" fill="url(#minor)"/>
    <path id="band" fill="#61caba" stroke="#00675e" stroke-width="1.5"/>
    <path d="M36 166H228V38" fill="none" stroke="#103d58" stroke-width="2.5"/>
    <path id="pathArrow" fill="#103d58"/>
    <circle id="pathPoint" r="6" fill="#e57218" stroke="#fff" stroke-width="2"/>
    <g font-weight="600" fill="#163e58" text-anchor="middle" font-size="15">
     <text x="132" y="140">12 mm</text><text x="180" y="101">8 mm</text>
     <text id="axis" x="52" y="46"></text>
    </g>
   </svg>
   <span id="figureSide"></span>
  </div>
  <div>
    <p id="compareState"></p>
    <div id="comparison">
     <div><h3>NXOpen 2406.1700</h3><strong id="nxType"></strong><p id="nxValues"></p><p id="nxBounds"></p></div>
     <div><h3>Ascend NX</h3><strong id="appType"></strong><p id="appValues"></p><p id="appBounds"></p></div>
    </div>
    <p id="resultNotes"></p>
    <div class="sourceLinks"><a href="evidence/U21-nx-offsets.json" id="nxSource"></a>
    <a href="evidence/U21-offsets.json" id="appSource"></a><a href="check_offset_reference.py" id="caseProcedure"></a></div>
  </div>
 </div>
</section>
<div class="note"><span id="nextCheck"></span><a id="decision" href="U21.html#feedback-title"></a></div>
<footer><a id="script" href="check_new_model.py"></a> · <code>python -IB -X utf8 docs/usability/check_new_model.py --chain</code></footer>
<noscript>Open the <a href="SELECTION-GUIDE.md">written procedure</a> or enable JavaScript to use the step controls.</noscript></main>
<script id="data" type="application/json">@@DATA@@</script>
<script>
'use strict';
const el=id=>document.getElementById(id), data=JSON.parse(el('data').textContent);
const order=['tool','first','second','stop','pick','end','result'];
let lang='en', method='line', step=0;
const choose=(en,ja)=>lang==='ja'?ja:en;
const set=(id,en,ja)=>el(id).textContent=choose(en,ja);
const number=n=>String(n).padStart(2,'0');
let selectedCase='zero-one';
function updateCases(){
 const menu=el('caseMenu'),only=el('exceptions').checked;
 set('pairKicker','Measured in NXOpen  ·  12 of 14 results matched','NXOpen 実測値  ·  14 件中 12 件が一致');
 set('compareHeading','Compare the same open section in both programs','同じ開いた断面の結果を比較');
 set('onlyDiff','Only the two differences','差がある 2 件のみ');
 set('nxSource','NX measurements','NX 測定値');
 set('appSource','Ascend measurements','Ascend 測定値');
 set('caseProcedure','Replay procedure','検証手順');
 const all=data.comparisons;
 const active=all.filter(c=>!only||!c.agrees);
 if(!active.some(c=>c.id===selectedCase))selectedCase=active[0].id;
 menu.replaceChildren(...active.map(c=>new Option(number(all.indexOf(c)+1)+'  '+c.description[lang==='ja'?1:0],c.id)));
 menu.value=selectedCase;
 showCase()
}
function showCase(){
 const c=data.comparisons.find(r=>r.id===selectedCase);
 const back=c.start[0]!==0,up=c.z>0,positive=back!==up;
 const given={
  default:choose('Default','既定'), Solid:choose('Solid','ソリッド'),Sheet:choose('Sheet','シート')
 }[c.request];
 const v=c.values,mm=' mm';
 const method={
  NoOffset:choose('No offset','オフセットなし'),
  SymmetricOffset:choose('Symmetric','対称')+' '+v[1]+mm+choose(' per side','（片側）'),
  SingleOffset:choose('Single-Sided','片側')+' '+v[1]+mm,
  NonsymmetricOffset:choose('Two-Sided','両側')+' '+v[0]+' → '+v[1]+mm
 }[c.offset];
 const path=back?choose('Down, then left','下 → 左'):choose('Right, then up','右 → 上');
 const arrow=(up?'+':'−')+'Z';
 el('pairNotes').textContent=[given,method,path,arrow+' · 5 mm'].join('   /   ');
 el('axis').textContent=arrow;
 const state=el('compareState');
 state.dataset.match=String(c.agrees);
 if(c.id==='one-side'){
  set('compareState','Different. NXOpen rejected SingleOffset on this open path. In both programs, Two-Sided from 0 to 1 mm gives the outer wall.',
      '差があります。NXOpen ではこの開いた断面に片側オフセットを指定できません。両方で外側の薄壁を作るには、両側で 0 ～ 1 mm にします。')
 }else if(c.id==='solid-request'){
  set('compareState','Different. NXOpen returned a sheet. Ascend NX keeps OK disabled. Leave the body type on Inferred to create the sheet in Ascend NX.',
      '差があります。NXOpen はシートを返し、Ascend NX では OK が無効になります。シートを作るにはボディタイプを「推定」にします。')
 }else{
  set('compareState','Matched body type, face, edge and vertex counts, bounds, area and solid volume where applicable.',
      'ボディタイプ、面・エッジ・頂点の数、範囲、面積が一致しました。ソリッドの場合は体積も一致しています。')
 }
 // Plan view of the measured L. The low and high signed offsets are in
 // section coordinates, with 16 drawing units per millimeter.
 let [lo,hi]=v;
 if(c.offset==='SymmetricOffset')lo=-hi;
 if(!positive)[lo,hi]=[-hi,-lo];
 const x=d=>228+16*d,y=d=>166+16*d;
 const band=el('band');
 band.setAttribute('d',lo===hi?'':('M36 '+y(hi)+' H'+x(hi)+' V38 H'+x(lo)+' V'+y(lo)+' H36 Z'));
 el('pathPoint').setAttribute('cx',back?'228':'36');
 el('pathPoint').setAttribute('cy',back?'38':'166');
 el('pathArrow').setAttribute('d',back?'M112 166l13 -7v14Z M228 119l-7 -13h14Z':'M138 166l-13 -7v14Z M228 76l-7 13h14Z');
 const side=lo===hi?choose('Open path','開いた断面'):lo===0?choose('Outside bend','曲がりの外側'):hi===0?choose('Inside bend','曲がりの内側'):choose('Centered wall','断面の両側');
 el('figureSide').textContent=side+'  ·  '+choose('Start in orange','橙色が始点');
 el('figureTitle').textContent=path+' · '+arrow+' · '+side;
 for(const [key,row] of [['nx',c.nx],['app',c.ascend]]){
  const rejected=row.outcome==='rejected',solid=row.outcome==='solid';
  el(key+'Type').textContent=rejected?choose('Rejected','作成不可'):solid?choose('Solid','ソリッド')+' · '+row.volume_mm3+' mm³':choose('Sheet','シート')+' · '+row.area_mm2+' mm²';
  el(key+'Values').textContent=rejected?'':(solid?row.area_mm2+' mm²  ·  ':'')+row.faces+choose(' faces',' 面')+' · '+row.edges+choose(' edges',' エッジ')+' · '+row.vertices+choose(' vertices',' 頂点');
  el(key+'Bounds').textContent=rejected?'':'XYZ  ('+row.bounds_mm.slice(0,3).join(', ')+') → ('+row.bounds_mm.slice(3).join(', ')+') mm'
 }
 set('resultNotes','The diagram shows the path from above and the footprint of any accepted wall. These measurements compare feature results. The Ascend check used the final section direction from NXOpen.',
     '図は断面と、作成できた薄壁の範囲を上から見たものです。比較対象はフィーチャの結果です。Ascend 側の検証には NXOpen で測定した最終的な断面の向きを使いました。');
}
el('caseMenu').onchange=e=>{selectedCase=e.target.value;showCase()};
el('exceptions').onchange=updateCases;
let wallView='sheet';
function wallDisplay(){
 set('wallKicker','Extrude / Offset','押し出し / オフセット');
 set('wallHeading','Use the same sketch for a sheet or a wall','同じスケッチからシートまたは薄壁を作る');
 set('wallSetup','This separate part uses the same 12 + 8 mm lengths on a plane at Z = 5 mm. Select the image to enlarge it.',
  '別のパートで、Z = 5 mm の平面上に同じ 12 mm と 8 mm の折れ線を作成しました。画像を選ぶと拡大できます。');
 set('wallEvidence','Measurements','測定記録');set('wallCode','Check procedure','検証手順');
 const states={
  sheet:[choose('Sheet','シート'),'100 mm²','(12 + 8) × 5 = 100 mm²',
   choose('Open Home → Extrude. With Infer Curves, click the first leg once. Both legs highlight. Keep Body type on Inferred. Type 5 mm in the in-view End field, press Enter and leave the preview open.',
          '「ホーム」→「押し出し」で「曲線を推定」のまま 1 本目の中点を 1 回クリックします。2 本が選択されたら「ボディタイプ」は「推定」のまま、ビュー内の「終了」に 5 mm と入力して Enter を押します。まだ OK は押しません。'),
   choose('The two faces have area and no material thickness. Explicit Solid requires a closed boundary or a wall.',
          '2 面のシートには肉厚がありません。ソリッドを作るには断面を閉じるか、肉厚を指定します。')],
  wall:[choose('Wall','薄壁'),'100 mm³','(12 + 8) × 1 × 5 = 100 mm³',
   choose('With End still at 5 mm, expand Offset. Choose Total thickness. Enter 1 mm in Wall thickness.',
          '「終了」を 5 mm のままにして「オフセット」を展開し、「全厚」を選択します。「肉厚」に 1 mm と入力します。'),
   choose('The preview is a solid. Each side extends 0.5 mm. Symmetric uses the distance on each side, so entering 1 mm there makes a 2 mm wall.',
          'ソリッドがプレビューされます。片側は 0.5 mm です。「対称」は片側あたりの距離なので、1 mm と入力すると全厚は 2 mm になります。')],
  forward:[choose('Two-Sided','両側'),'105 mm³','(12 + 8 + 1) × 5 = 105 mm³',
   choose('For another wall, restart at the Sheet preview with the path running right then up, End at 5 mm and the arrow at +Z. Choose Offset → Two-Sided. Type 0 in Start offset, Tab, 1 in End offset, then Tab again. Enter in the dialog can accept Extrude.',
          '別の例です。右へ進み上へ折れるシートのプレビューに戻り、「終了」を 5 mm、矢印を +Z にします。「オフセット」→「両側」で「開始オフセット」に 0、Tab、「終了オフセット」に 1、Tab と入力します。ダイアログで Enter を押すと押し出しが確定することがあります。'),
   choose('The wall lies outside the bend. A 1 mm square fills the outer corner. The solid has 262 mm² of surface area.',
          '曲がりの外側に薄壁が作られます。外側の角には 1 mm 四方の領域が加わり、表面積は 262 mm² になります。')],
  reverse:[choose('Reverse offset direction','オフセット方向を反転'),'95 mm³','(12 + 8 − 1) × 5 = 95 mm³',
   choose('In the same Offset group, select Reverse offset direction. Keep the extrusion arrow and both distances unchanged.',
          '同じ「オフセット」グループの「オフセット方向を反転」をオンにします。押し出し方向と 2 つの距離は変更しません。'),
   choose('The 1 mm wall now lies inside the bend. Its sides overlap at the corner, so the footprint is 19 mm². The solid has 238 mm² of surface area.',
          '肉厚 1 mm の薄壁が曲がりの内側に移ります。角の重なりを除くと底面積は 19 mm² で、表面積は 238 mm² です。')],
  result:[choose('Result','結果'),'250 mm²','2 × 20 + 42 × 5 = 250 mm²',
   choose('For the 1 mm Total thickness preview, click OK. Extrude 1 is selected. At the lower left check Volume (100 mm³) and Area (250 mm²).',
          '「全厚」が 1 mm のプレビューで OK を押します。「Extrude 1」が選択されます。画面左下で「体積」100 mm³ と「面積」250 mm² を確認します。'),
   choose('The footprint is 20 mm² and the perimeter is 42 mm. Both end caps and the six sides form one solid. Reopening preserves the link to the sketch.',
          '底面積は 20 mm²、周長は 42 mm です。上下の面と側面 6 枚で 1 個のソリッドになります。開き直してもスケッチとの関連は保持されます。')]
 };
 for(const b of el('wallActions').querySelectorAll('button')){
  b.textContent=states[b.dataset.view][0];b.setAttribute('aria-pressed',String(wallView===b.dataset.view))
 }
 const [title,metric,formula,instruction,explanation]=states[wallView];
 const signed = wallView==='forward' || wallView==='reverse';
 el('wallEvidence').href=signed?'evidence/U21-offsets.json':'evidence/U21-wall.json';
 el('wallCode').href=signed?'check_offset_reference.py':'wall_flow.py';
 el('wallImage').width=signed?1440:1560;el('wallImage').height=signed?890:920;
 el('wallMetric').textContent=metric;el('wallFormula').textContent=formula;
 el('wallInstruction').textContent=instruction;el('wallExplanation').textContent=explanation;
 el('wallImage').alt=title+' · '+metric+' · '+instruction;
 el('wallImage').src=el('wallPic').href='evidence/'+data.wall[lang][wallView];
}
for(const b of el('wallActions').querySelectorAll('button'))b.onclick=()=>{wallView=b.dataset.view;wallDisplay()};
function read(){
 const match=location.hash.match(/^#(en|ja)-(line|profile)-0?([1-7])$/);
 if(match){lang=match[1];method=match[2];step=+match[3]-1}
 display()
}
function go(i){
 step=Math.max(0,Math.min(i,order.length-1));
 history.replaceState(null,'','#'+lang+'-'+method+'-'+number(step+1));display()
}
function display(){
 const path=data.cases[lang+'-'+method], poly=method==='line';
 const tool=poly?choose('Polyline','ポリライン'):choose('Profile','プロファイル');
 const frame=path.frames[order[step]];
 const [w,h]=path.window_px,[sw,sh]=path.screen_px;
 const menu=[
 ['Tool','ツール','Start '+tool,tool+'を開始',
  'Choose New → Model in millimeters. Start Sketch on Datum CSYS → XY plane. Press OK and choose '+tool+' in the Sketch tab.',
  'mm の新規モデルで、「Datum CSYS」の「XY平面」を 5 mm オフセットします。その平面でスケッチを開始し、OK を押して「'+tool+'」を選びます。'+(poly?'「円弧」の右側に並ぶ 3 つのアイコンの中央です。':''),
  'Click the origin once. Move to the right to show the length and angle inputs.',
  '原点を 1 回クリックし、右へ移動します。長さと角度の入力欄が表示されます。',[]],
 ['12 mm','12 mm','Draw the first leg','最初の線を描く',
  'With the pointer to the right, type the length, press Tab and enter an angle of 0°. Press Enter to accept the point.',
  'ポインタを右に置いたまま長さを入力します。Tab で角度に移り、0° を入力して Enter で確定します。',
  'The first segment ends at (12, 0) in the sketch. The next segment starts there.',
  '最初の線はスケッチ座標 (12, 0) で終わり、次の線がそこから始まります。',['12','Tab','0','Enter']],
 ['8 mm','8 mm','Turn through 90°','90° 曲がる',
  'Move upward. Type 8 for the next length and 90 for the angle. Keep the path open.',
  'ポインタを上に移動します。次の長さに 8、角度に 90 を入力します。断面は閉じません。',
  'The second leg ends at (12, 8). Previous dimensions step aside while a point is pending.',
  '2 本目の終点は (12, 8) です。点の入力中は既存の寸法欄が一時的に非表示になります。',['8','Tab','90','Enter']],
 ['End open','開いたまま',poly?'Choose End open':'Press Esc once',poly?'「開いて終了」を選択':'Esc を 1 回押す',
  poly?'Use End open on the bottom sketch bar. Then click Finish Sketch.':'Stop Profile with Esc after confirming the second leg. Then click Finish Sketch.',
  poly?'スケッチ下部の「開いて終了」を選び、「スケッチ終了」を押します。':'2 本目を確定した後に Esc でプロファイルを止め、「スケッチ終了」を押します。',
  'The model view returns with two connected edges. Click empty space to clear selection.',
  'モデル表示に戻ると 2 本の線がつながっています。空白をクリックして選択を解除します。',
   poly?[choose('End open','開いて終了')]:['Esc']],
 ['Section','断面','Select the open section','開いた断面を選ぶ',
  'Choose Home → Extrude. Keep Infer Curves and Body type → Inferred. Hover over the midpoint of the first leg and click once.',
  '「ホーム」→「押し出し」を選び、「曲線規則」は「曲線を推定」、「ボディタイプ」は「推定」のまま、1 本目の線の中点をクリックします。',
  'Both legs should highlight. The initial 25 mm travel previews a sheet of 500 mm².',
  '両方の線がハイライトされます。初期値の 25 mm ではシート面積が 500 mm² になります。',[]],
 ['Travel','距離','Set End to 5 mm','「終了」を 5 mm に設定',
  'In the view, select the End value. Replace 25 with 5 and press Enter. Check the preview before clicking OK.',
  'ビュー内で「終了」の値を 25 から 5 に変更し、Enter を押します。プレビューを確認してから OK を押します。',
  'The two faces meet at the bend. The area is (12 + 8) × 5 = 100 mm².',
  '曲がり角で 2 つの面が接します。面積は (12 + 8) × 5 = 100 mm² です。',['5','Enter','OK']],
 ['Result','結果','Verify the sheet','シートを確認',
  'OK selects Extrude 1. Read Sheet area at the lower left. Click the dash in Show beside Sketch 1. When the eye returns, click blank space.',
  'OK を押すと「Extrude 1」が選択されます。左下の「シート面積」を確認します。「Sketch 1」行の「表示」列にある「–」をクリックします。目のアイコンが戻ったら空白部分をクリックします。',
  'Two faces, no solid. The sketch stays visible on native reopen. Undo the visibility change before undoing Extrude.',
  'シートは 2 面で、ソリッドはありません。ネイティブ形式で保存して開き直してもスケッチは表示されます。押し出しを元に戻す前に、表示の変更を元に戻します。',[]]
 ];
 document.documentElement.lang=lang;
 set('review','U21 review','U21 レビュー');set('more','Datum to sheet','データムからシートまで');
 el('more').href='U21-WALK.html#'+lang+'-01';
 set('lang','日本語','English');set('kicker','Ascend NX / Open sections','Ascend NX / 開いた断面');
 set('title','Extrude a two-leg sketch','折れ線を押し出す');
 set('intro','Create a 100 mm² sheet. The English example starts at Z = 0 mm and the Japanese one at Z = 5 mm. Switching languages in the app keeps your plane.',
  '100 mm² のシートを作ります。英語の作例は Z = 0 mm、日本語の作例は Z = 5 mm です。アプリの言語を切り替えても平面は移動しません。');
 set('line','Polyline','ポリライン');set('profile','Profile','プロファイル');
 for(const key of ['line','profile'])el(key).setAttribute('aria-pressed',String(key===method));
 el('tool').setAttribute('aria-label',choose('Sketch tool','スケッチツール'));
 for(const id of ['steps','progress'])el(id).setAttribute('aria-label',choose('Step','手順'));
 set('number','Step '+(step+1)+' of 7','手順 '+(step+1)+' / 7');
 el('setup').textContent='XY  ·  Z = '+path.plane_z_mm+' mm  ·  '+sw+' × '+sh;
 set('back','← Back','← 戻る');el('back').disabled=step===0;
 set('next',step===6?'Start again':'Next →',step===6?'最初から':'次へ →');
 el('progress').value=step+1;
 const item=menu[step];
 const img=el('shot');
 img.width=w;img.height=h;img.alt=choose(item[2],item[3]);
 el('open').href=el('full').href=img.src='evidence/'+frame.file;
 set('full','Full view ↗','拡大表示 ↗');set('toggle','Show active target','操作位置を表示');
 el('target').disabled=!frame.position;
 el('ring').hidden=!frame.position||!el('target').checked;
 if(frame.position){
  el('ring').style.left=100*frame.position[0]/w+'%';
  el('ring').style.top=100*frame.position[1]/h+'%';
 }
 el('stepname').textContent=tool+'  /  '+number(step+1);
 set('action',item[2],item[3]);set('detail',item[4],item[5]);set('outcome',item[6],item[7]);set('expect','What to check','確認ポイント');
 el('keys').replaceChildren();for(const txt of item[8]){const k=document.createElement('kbd');k.textContent=txt;el('keys').append(k)}
 set('facts','2 faces  ·  0 solids  ·  100 mm²','2 面  ·  ソリッド 0  ·  100 mm²');
 set('evidence','Record','記録');
 const active=document.activeElement;
 const focusIndex=Array.from(el('steps').children).indexOf(active);
 el('steps').replaceChildren();
 menu.forEach((s,i)=>{
  const b=document.createElement('button'),n=document.createElement('span');b.type='button';n.textContent=number(i+1);
  b.append(n,document.createTextNode(choose(s[0],s[1])));
  b.onclick=()=>go(i);if(step===i)b.setAttribute('aria-current','step');el('steps').append(b)
 });
 if(focusIndex!==-1)el('steps').children[step].focus({preventScroll:true});
 set('compare','What changed at the coordinate origin?','座標原点付近の表示を比較');
 set('what','The WCS label used to cover the midpoint. On the same English Polyline view, we compared 94 pixels along the first leg with captions on and off. The revised labels leave all 94 visible.',
 '以前は WCS ラベルが最初の線の中点を覆っていました。英語版のポリラインでラベル表示の有無による差を測定し、修正後は 94 画素すべてで線が見えることを確認しました。');
 set('then','Earlier build · 49 pixels covered','修正前 · 49 画素に重なり');set('now','Current build · 0 pixels covered','修正後 · 重なりなし');
 el('before').src=el('old').href='evidence/'+data.before;el('after').src=el('new').href='evidence/'+data.after;
 el('before').alt=el('then').textContent;el('after').alt=el('now').textContent;
 el('source').textContent=data.prior.source_sha256.slice(0,12)+' → '+data.build;
 set('nextCheck','Next, try the same section at your usual zoom. If a pick differs, note the first highlight, tool and rule.',
 '普段の倍率で同じ断面を試します。選択が異なる場合は、最初のハイライト、ツール、規則を記録してください。');
 set('decision','Record a difference ↗','違いを記録 ↗');set('script','Repeat the check','検証を再現');
 wallDisplay();updateCases();
 document.title=tool+' · '+el('action').textContent+' · Ascend NX';
}
for(const key of ['line','profile'])el(key).onclick=()=>{method=key;go(step)};
el('lang').onclick=()=>{lang=lang==='en'?'ja':'en';go(step)};
el('target').onchange=display;el('next').onclick=()=>go((step+1)%7);el('back').onclick=()=>go(step-1);
window.addEventListener('keydown',e=>{
 if(e.ctrlKey||e.altKey||e.metaKey||e.target.closest?.("#nx-compare"))return;
 if(['ArrowRight','ArrowLeft'].includes(e.key)){e.preventDefault();go(step+(e.key==='ArrowRight'?1:-1))}
});
window.addEventListener('hashchange',read);read();
</script></body></html>"""


if __name__ == "__main__":
    css = (HERE / "procedure.css").read_text(encoding="utf8")
    data = json.dumps(measured(), ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    html = PAGE.replace("@@CSS@@", css).replace("@@DATA@@", data)
    (HERE / "U21-PATHS.html").write_text(html + "\n", encoding="utf8", newline="\n")
    print("Built U21-PATHS.html with four verified views and seven steps")
