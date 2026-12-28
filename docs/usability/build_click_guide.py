"""Build the local, bilingual pick guide from the measured Qt recipients."""

from hashlib import sha256
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent
STEPS = [
    [2, "Datum plane", "データム平面",
     "Pick the model XY plane",
     "モデルの XY 平面を選択",
     "In a new millimeter model choose Home → Datum Plane. Leave Inferred selected. Click the visible XY patch of Datum CSYS.",
     "ミリメートルの新規モデルで、ホームからデータム平面を開きます。推定のまま、「Datum CSYS」の「XY平面」をクリックします。",
     "Select Object should list the model plane. To use Absolute CSYS deliberately, choose its plane by name.",
     "選択欄で参照先を確認します。絶対座標系を使う場合は、名前で平面を選択します。"],
    [4, "Offset", "オフセット",
     "Confirm the 5 mm offset",
     "5 mm のオフセットを確認",
     "In At Distance, set Distance to 5 mm. Look for the new plane above the selected XY patch, then choose OK.",
     "距離に 5 mm と入力します。選択した XY 平面の上に新しい平面が表示されたら、OK を押します。",
     "The new plane is at Z = 5 mm. Its reference stays associative.",
     "新しい平面は Z = 5 mm にあり、元の平面と関連付けられます。"],
    [7, "Placement", "配置",
     "Accept the sketch support",
     "スケッチの基準を確定",
     "Start Sketch. In Specify CSYS, choose Datum Plane 1. Check that Reference is Horizontal, then press OK.",
     "「スケッチ」を開始し、「座標系を指定」で「Datum Plane 1」を選択します。「参照」が「水平」になっていることを確認して OK を押します。",
     "Placement closes. The grid, geometry tools, constraints and Finish Sketch are available.",
     "配置ウィンドウが閉じ、グリッド、作図ツール、拘束、スケッチ終了が使えます。"],
    [15, "Tangent", "接線",
     "Choose a side of the circle",
     "円のどちら側に接するかを選択",
     "With Snap and Infer on, choose Circle. Click the origin, point right, type 20 in Diameter and press Enter. Start Line near (20, 0). Move from (5, −8.66) to (5, 8.66). Click when Tangent appears on the upper side.",
     "「スナップ」と「推定」をオンにし、「円」で原点をクリックします。右へ動かし、直径に 20 と入力して Enter を押します。(20, 0) 付近から直線を開始し、(5, −8.66) 付近から (5, 8.66) 付近に移動します。上側に「正接」が出たらクリックします。",
     "If the cue says On, move slightly outside the circle until it says Tangent. The constraint keeps the contact when the radius changes. Hold Alt for a free point.",
     "「曲線上」と表示されたら、「正接」になるまで円の少し外側に移動します。半径を変更しても接点の拘束は維持されます。自由に配置するには Alt を押します。"],
    [22, "Finish Sketch", "スケッチ終了",
     "Finish the mixed sketch",
     "複数の図形を含むスケッチを終了",
     "Choose Line again. Click near (−10, −20) and point right. Type 20 in Length and press Enter. Draw a rectangle from (23, 8) to (31, 19). Choose Finish Sketch.",
     "再び「直線」を選び、(−10, −20) 付近をクリックして右へ移動します。長さに 20 と入力し、Enter を押します。(23, 8) から (31, 19) まで長方形を描き、「スケッチ終了」を選びます。",
     "All seven edges should remain in the modeling view. Do this check before using Fit.",
     "全体表示を使う前に、モデリング画面で 7 本のエッジが見えることを確認します。"],
    [23, "Model view", "モデル表示",
     "Check the restored view",
     "元の表示を確認",
     "Look at the visible datum and sketch, then choose the Curve tab. Keep working in the same part.",
     "データムとスケッチの表示を確認し、同じパートのまま曲線タブを選択します。",
     "The earlier camera returns. A saved sketch reopens directly with a double-click.",
     "元の視点に戻ります。保存済みのスケッチはダブルクリックで直接編集できます。"],
    [26, "Center", "中心",
     "Acquire the circle center",
     "円の中心を取得",
     "Choose Studio Spline. Keep Through points, degree 5 and Snap Point → Inferred. Hover over the center and click when Arc Center appears.",
     "「スタジオスプライン」で「点を通過」、次数 5、「スナップ点」の「推定」を使います。円の中心に合わせ、「円弧中心」が出たらクリックします。",
     "Row 1 is (0, 0, 5). If QuickPick lists origins, choose the circle. To force Arc Center, use the three dots beside Specify Points. Return to Inferred for the rim.",
     "1 行目は (0, 0, 5) です。原点と重なる場合はクイックピックで円を選びます。必要なら「点を指定」の「…」から「円弧中心」を選び、次の点では「推定」に戻します。"],
    [28, "On curve", "曲線上",
     "Pick a point on the rim",
     "円周上の点を選択",
     "Move to the circumference near (6, −8) in sketch coordinates. Wait for Point on Curve and click once.",
     "スケッチ座標の (6, −8) 付近の円周に移動し、曲線上の点の表示が出たら 1 回クリックします。",
     "The next row is on the curve at Z = 5 mm. Its X and Y depend on the precise cursor position.",
     "次の行は Z = 5 mm の円周上にあります。X と Y はカーソル位置により少し変わります。"],
    [30, "Midpoint", "中点",
     "Snap to the separate line",
     "独立した直線の中点にスナップ",
     "Hover halfway along the 20 mm line. Check the midpoint cue, then click.",
     "長さ 20 mm の直線の中央に移動し、中点の表示を確認してクリックします。",
     "Row 3 in this example is (0, −20, 5). Your X and Y follow the line midpoint. Z stays at 5 mm.",
     "画面例の 3 行目は (0, −20, 5) です。X と Y は直線の中点によって変わり、Z は 5 mm のままです。"],
    [31, "Accept spline", "スプライン確定",
     "Accept the three-point spline",
     "3 点のスプラインを確定",
     "Keep all three points linked. Leave the Start and End constraints at None, then choose OK.",
     "3 点の関連付けを維持し、拘束の「開始」と「終了」は「なし」のまま OK を押します。",
     "The reference part has a degree 5 curve with six poles. The input points and control poles are different quantities.",
     "この例では次数 5 の曲線に制御点が 6 個あります。通過点の数と制御点の数は異なります。"],
    [36, "Spline sheet", "曲面シート",
     "Extrude the open spline",
     "開いたスプラインを押し出す",
     "Select Studio Spline 1 in Part Navigator. Choose Home → Extrude. Keep Infer Curves and Body type → Inferred. Set End to 5 mm and click OK.",
     "パートナビゲータで「Studio Spline 1」を選び、「ホーム」から「押し出し」を開きます。「曲線を推定」と「ボディタイプ」の「推定」はそのままにし、「終了」を 5 mm に変更して OK を押します。",
     "This curved sheet measures about 121.315232 mm² in the recorded part. Its area depends on the rim and midpoint picks.",
     "記録した曲面シートの面積は約 121.315232 mm² です。円周上の点と直線の中点の位置によって変わります。"],
    [38, "Three dots", "詳細設定",
     "Inspect selection options",
     "選択オプションを確認",
     "Click blank space in the view to clear selection. Open Extrude again and click the three dots beside Select Curve.",
     "ビューの空白部分をクリックして選択を解除します。「押し出し」を再度開き、「曲線を選択」の右の「…」を押します。",
     "Selection Options shows intent, type, subtype, scope and priority. Use the separate Section Options group in Extrude for extra inputs.",
     "「選択意図」「タイプフィルタ」「サブタイプ」「選択範囲」「優先順位」を確認できます。追加入力は押し出し画面の「断面オプション」にあります。"],
    [40, "Single Curve", "単一曲線",
     "Try a rule, then cancel",
     "選択規則を試してキャンセル",
     "Under Selection Intent choose Single Curve and click OK. Pick the separate line to the left of its midpoint, near (−5, −20). Click Cancel in Extrude.",
     "「選択意図」で「単一曲線」を選び、OK を押します。独立した直線の中点より左側、(−5, −20) 付近を選び、「押し出し」で「キャンセル」を押します。",
     "Section Options expands and Select Section Edges becomes active. Cancel preserves the first sheet, references and undo depth.",
     "「断面オプション」が開き、「断面エッジを選択」が有効になります。キャンセル後も最初のシート、参照、元に戻す履歴は変わりません。"],
    [46, "Infer Curves", "曲線を推定",
     "Pick just the independent stroke",
     "独立した線だけを選択",
     "Click blank space, then open Extrude. Keep Infer Curves. Pick the line away from its midpoint, where the first sheet touches it. Try the right side if the dialog covers the left.",
     "空白部分をクリックし、「押し出し」を開きます。「曲線を推定」のまま、最初のシートが接する中点を避けて直線をクリックします。左側が隠れているときは右側を選びます。",
     "One edge highlights. For a branching path, choose the exact members explicitly.",
     "1 本だけがハイライトされます。分岐する場合は対象を明示的に選択します。"],
    [48, "Flat sheet", "平面シート",
     "Confirm the flat sheet",
     "平面シートを確定",
     "Set End to 5 mm in the graphics area or Limits. Check the area and click OK.",
     "ビュー内または制限グループで「終了」を 5 mm にします。面積を確認して OK を押します。",
     "A 20 mm line swept 5 mm gives 100 mm². Choose Sheet or Inferred for this open line. Explicit Solid rejects it here.",
     "20 mm の直線を 5 mm 押し出すと 100 mm² になります。開いた線にはシートまたは推定を使います。ソリッドを指定するとエラーになります。"],
    [49, "Show datum", "データム表示",
     "Show only the offset datum",
     "オフセットした平面だけを表示",
     "After the second extrusion click Show beside Datum Plane 1. Click blank space to clear any temporary highlight.",
     "2 回目の押し出し後、「Datum Plane 1」行の「表示」列をクリックし、空白部分で選択を解除します。",
     "The individual plane remains visible. This view override resets when the project reopens.",
     "指定した平面だけが表示され続けます。この表示設定はプロジェクトを開き直すとリセットされます。"],
    [51, "Show sketch", "スケッチ表示",
     "Restore the consumed sketch",
     "使用済みスケッチを再表示",
     "Click the dash in Show beside Sketch 1. The eye icon should return. Click blank space to clear the highlight.",
     "「Sketch 1」行の「表示」列にある「–」をクリックします。目のアイコンが戻ったら空白部分をクリックし、選択を解除します。",
     "The sketch remains visible over the result. The operation is undoable and is stored in the native file.",
     "結果に重ねてスケッチが表示されます。この操作は元に戻せて、ネイティブファイルに保存されます。"],
    [53, "History", "履歴",
     "Return to the sketch station",
     "スケッチの時点に戻る",
     "Hold Ctrl and click the Now cell on the Sketch 1 row. Ctrl-clicking the name selects multiple items instead.",
     "Ctrl を押しながら「Sketch 1」行の「現在」列をクリックします。名前を Ctrl クリックすると複数選択になります。",
     "The timeline reads 1/4. The later features remain in the history.",
     "履歴は 1/4 になります。後続のフィーチャは履歴に残ります。"],
    [54, "Restore", "復元",
     "Move forward to the last sheet",
     "最後のシートまで進める",
     "Ctrl-click Now beside Extrude 2. Check for 4/4. As a separate check, save a native copy, reopen it and edit Datum Plane 1 from 5 to 11 mm.",
     "「Extrude 2」行の「現在」列を Ctrl クリックし、4/4 を確認します。追加の確認としてネイティブ形式で保存し、開き直して「Datum Plane 1」の距離を 5 から 11 mm に変更します。",
     "Both sheets move to Z = 11–16 mm. Their areas stay unchanged. The next check is a periodic section at a seam.",
     "シートは両方とも Z = 11～16 mm に移動し、面積は変わりません。次の確認項目は周期断面の合わせ目です。"],
]


def contact_cases(evidence, source):
    current = json.loads((evidence / "U21-contacts.json").read_text("utf8"))
    if current["source_sha256"] != source or len(current["profiles"]) != 5:
        raise ValueError("Repeat the stationary contacts on the reviewed source")
    for case in current["profiles"]:
        tangent = case["hover"]["cue"] == "Tangent 1"
        if (tangent != ("tangent" in case["relations"]) or not case["native_reopen"]
                or not case["undo_redo"] or case["saved_mm"] != case["accepted_mm"]
                or case["error_mm"] > 1e-8):
            raise ValueError("Check the point and relation after reopening the sketch")
        for frame in case["images"].values():
            path = evidence / frame["file"]
            if sha256(path.read_bytes()).hexdigest() != frame["sha256"]:
                raise ValueError(frame["file"])
    return current["profiles"]


def targets():
    evidence = ROOT / "evidence"
    info = json.loads((evidence / "U21-targets.json").read_text(encoding="utf8"))
    part = json.loads((evidence / "U21-part.json").read_text(encoding="utf8"))["en-light-100"]
    if info["source_sha256"] != part["source_sha256"] or info["checks"] != part["checks"]:
        raise ValueError("Use one source and one reproducible part")
    steps = []
    for number, *messages in STEPS:
        evt = info["events"][number]
        key = str(number)
        file = info["files"][key]
        if evt["event"] != number or evt["action"] != "click":
            raise ValueError(f"No press at {key}")
        if sha256((evidence / file).read_bytes()).hexdigest() != info["images"][key]:
            raise ValueError(f"Unexpected image for {key}")
        steps.append(dict(image=file, x=evt["x"], y=evt["y"], ctrl=evt["ctrl"],
                          name=messages[:2], title=messages[2:4], text=messages[4:6], outcome=messages[6:]))
    return dict(width=info["width"], height=info["height"], steps=steps,
                contacts=contact_cases(evidence, info["source_sha256"]), build=info["source_sha256"][:12])


TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Datum to sheet · Illustrated workflow · Ascend NX</title>
<style>
@@CSS@@#contacts{padding:19px;margin:22px 0;border-radius:8px;background:#fff;border:1px solid #c4d5dc;scroll-margin:16px}
#contacts h2{margin:3px 0 5px}.contactHead{display:flex;gap:9px 16px;flex-wrap:wrap;align-items:center;justify-content:space-between}
#contactPick{max-width:100%;font-weight:600;font-size:15px}
.contactViews{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin:14px 0}
.contactViews a{display:block;text-decoration:none;min-width:0}.contactViews b{display:block;margin-bottom:6px;font-size:14px}
.contactViews span{display:block;position:relative;aspect-ratio:700/380;overflow:hidden;background:#e6eef4;border:1px solid #b7cbd7;border-radius:4px}
.contactViews img{position:absolute;left:-97.14%;top:-76.58%;width:243.29%;height:auto;max-width:none}
#contacts[data-tangent=true] .contactViews img{left:-64.29%}
#readContact{margin-top:8px;max-width:98ch}.contactFoot{display:flex;align-items:center;gap:10px 18px;flex-wrap:wrap;margin-top:12px;font-size:14px}
#savedPoint{font-variant-numeric:tabular-nums;font-weight:650;background:#e6f5f2;padding:6px 9px;border-left:3px solid #00988d}
#contactScope{color:#405b6d;font-size:14px;max-width:95ch}
@media(max-width:700px){#contacts{padding:13px}.contactViews{grid-template-columns:1fr;gap:9px}#contactPick{font-size:14px}.contactViews b{margin:0 0 4px}}
</style></head>
<body><header><nav aria-label="Ascend NX"><a class="brand" href="index.html"><img src="ascend.svg" alt="">Ascend NX</a>
<a id="review" href="U21.html">U21 review</a><a id="more" href="U21-SPLINES.html">Spline comparison</a><button id="lang" type="button">日本語</button></nav></header>
<main>
<div class="head"><div><p class="kicker" id="section"></p><h1 id="title"></h1><p class="summary" id="intro"></p></div>
<div class="tools"><select id="choose" aria-label="Step"></select><button id="back" type="button"></button><button id="next" type="button"></button></div></div>
<div class="progress"><strong id="number"></strong><progress id="progress" value="1" max="19" aria-label="Step"></progress></div>
<div class="panel" id="panel">
<figure><div class="scene"><a id="imageLink" target="_blank" rel="noopener"><img id="scene" width="1560" height="920" alt=""></a><div id="ring"></div></div>
<div id="outer"><label><input type="checkbox" checked id="marker"><span id="toggle"></span></label><a id="full" target="_blank" rel="noopener"></a></div></figure>
<aside><div class="sizes"><strong class="counter" id="gesture"></strong><small id="zoom"></small></div><div class="inset" aria-hidden="true"><img id="focus" alt=""></div>
<div class="instruction" aria-live="polite"><h2 id="action"></h2><p id="detail"></p></div>
<div class="expected"><h3 id="expect"></h3><p id="outcome"></p></div></aside>
</div>
<div class="steps" id="steps" role="group" aria-label="Steps"></div>
<section id="contacts" aria-labelledby="contactHeading">
 <div class="contactHead">
  <div><span id="contactIntro" class="kicker"></span><h2 id="contactHeading"></h2></div>
  <select id="contactPick" aria-labelledby="contactHeading"></select>
 </div>
 <div aria-live="polite">
  <p id="readContact"></p>
  <div class="contactViews">
   <a id="priorPic" target="_blank" rel="noopener"><b id="priorLabel"></b><span><img id="previewShot" alt=""></span></a>
   <a id="finalPic" target="_blank" rel="noopener"><b id="finalLabel"></b><span><img id="placedShot" alt=""></span></a>
  </div>
  <p id="contactScope"></p>
  <div class="contactFoot">
   <span id="savedPoint"></span>
   <a id="shots" href="evidence/U21-contacts.json"></a>
   <a id="initialProbe" href="evidence/U21-fractional.json"></a>
  </div>
 </div>
</section>
<p class="note" id="note"></p>
<footer><div class="line"><span><a href="evidence/U21-targets.json" id="trace"></a> · <code id="source"></code></span>
<span><a href="U21-PATHS.html" id="wire"></a> · <a href="SELECTION-GUIDE.md#repeat-the-examples" id="practice"></a> · <a href="U21.html#feedback-title" id="feedback"></a></span></div></footer>
<noscript>Open the <a href="SELECTION-GUIDE.md">written instructions</a> or enable JavaScript for the illustrated workflow.</noscript></main>
<script type="application/json" id="steps-data">@@DATA@@</script>
<script>
'use strict';
const el=s=>document.getElementById(s),data=JSON.parse(el('steps-data').textContent),items=data.steps;
let i=0,lang=0;
const text=(key,en,ja)=>{el(key).textContent=lang?ja:en};
const num=n=>String(n).padStart(2,'0');
const hash=()=>{const m=location.hash.match(/^#(en|ja)-(\d+)$/);return m&&+m[2]>0&&+m[2]<=items.length?[+m[2]-1,+(m[1]==='ja')]:[0,0]};
const route=()=>{const tag='#'+(lang?'ja':'en')+'-'+num(i+1);if(location.hash!==tag)history.replaceState(null,'',tag)};
let contactIndex=data.contacts.findIndex(r=>r.hover.cue==='Tangent 1');
function contactLabels(){
 const menu=el('contactPick');
 text('contactIntro','Sketch   /   Line   /   175%','スケッチ   /   直線   /   175%');
 text('contactHeading','On the circle or tangent to it?','円周上の点と円への正接の違い');
 text('shots','Five measured picks','5 回の測定結果');
 text('initialProbe','Earlier comparison','修正前後の比較');
 menu.replaceChildren(...data.contacts.map((r,n)=>{
   const t=r.hover.cue==='Tangent 1';
   const label=lang?(t?'正接':'曲線上'):(t?'Tangent':'On');
   return new Option(label+'  ·  '+r.screen_px.join(', ')+' px',n)
 }));
 menu.value=contactIndex;
 showContact()
}
function showContact(){
 const r=data.contacts[contactIndex], t=r.relations.includes('tangent');
 el('contacts').dataset.tangent=String(t);
 if(t){
  text('readContact','Move toward the rim near the intended tangent. Click when the tangent marker appears. The small orange symbol next to the endpoint shows the new relation.',
       '希望する接点の近くで円周に近づき、「正接」が表示されたらクリックします。端点の横にある橙色の記号が新しい拘束を示します。');
  text('priorLabel','Hover · Tangent 1 (正接 1)','ホバー時 · 正接 1');
  text('finalLabel','After the click · Point on curve and tangent','クリック後 · 曲線上と正接');
 }else{
  text('readContact','Approach from just inside the circle. Click when the On cue appears to keep the endpoint on the rim without adding tangency.',
       '円の少し内側から近づき、「曲線上」が表示されたらクリックします。端点は円周上にとどまり、正接の拘束は付きません。');
  text('priorLabel','Hover · On 1 (曲線上 1)','ホバー時 · 曲線上 1');
  text('finalLabel','After the click · Point on curve','クリック後 · 曲線上');
 }
 for (const [anchor,img,name,label] of [['priorPic','previewShot','hover','priorLabel'],['finalPic','placedShot','accepted','finalLabel']]){
  const url='evidence/'+r.images[name].file;
  el(anchor).href=el(img).src=url;el(img).alt=el(label).textContent;
 }
 const xy=r.saved_mm.map(x=>x.toFixed(6)).join(', ');
 text('savedPoint','Reopened XY  ('+xy+') mm','再度開いた点の XY  ('+xy+') mm');
 text('contactScope','This separate example uses the lower contact on a 20 mm circle. Each pair shows one stationary pixel on a Japanese virtual display. The saved sketch kept the point and relation through reopen, undo and redo. Click either view for the full image.',
  '別の作例で、直径 20 mm の円の下側を使います。日本語の仮想画面上で、ホバーからクリックまでポインタの位置を固定しました。開き直し、元に戻す操作とやり直しの後も、点と拘束は保持されました。画像をクリックすると全体が表示されます。');
}
el('contactPick').onchange=e=>{contactIndex=+e.target.value;showContact()};
function display(){
 const r=items[i],url='evidence/'+r.image;
 document.documentElement.lang=lang?'ja':'en';
 el('choose').value=i;el('back').disabled=i===0;el('progress').value=i+1;
 el('progress').max=items.length;
 text('number','Step '+(i+1)+' of '+items.length,'手順 '+(i+1)+' / '+items.length);
 text('gesture',r.ctrl?'Ctrl + click':'Click',r.ctrl?'Ctrl + クリック':'クリック');
 text('next',i+1===items.length?'Start again':'Next →',i+1===items.length?'最初から':'次へ →');
 el('imageLink').href=el('full').href=el('scene').src=el('focus').src=url;
 el('scene').alt=r.title[lang];el('action').textContent=r.title[lang];el('detail').textContent=r.text[lang];el('outcome').textContent=r.outcome[lang];
 el('ring').style.left=(100*r.x/data.width)+'%';el('ring').style.top=(100*r.y/data.height)+'%';
 el('focus').style.left='calc(50% - '+r.x+'px)';el('focus').style.top='calc(50% - '+r.y+'px)';
 Array.from(el('steps').children).forEach((b,j)=>{if(j===i)b.setAttribute('aria-current','step');else b.removeAttribute('aria-current')});
 document.title=r.title[lang]+' · U21 · Ascend NX';
}
function select(n){i=Math.min(items.length-1,Math.max(0,n));display();route()}
function init(){
 contactLabels();
 text('section','U21 / Illustrated procedure','U21 / 操作ガイド');
 text('title','From datum plane to open sheet','データム平面からシートまで');
 text('intro','Follow the orange ring in each captured view. Use the arrows or choose a step.','オレンジの丸が操作位置です。矢印キーまたは手順一覧で切り替えます。画面例は英語表示です。');
 text('review','U21 review','U21 レビュー');text('more','Spline comparison','スプライン比較');text('lang','日本語','English');
 text('zoom','Target detail','操作位置の詳細');text('expect','Check the result','結果を確認');text('back','← Back','← 戻る');
 text('full','Full view ↗','拡大表示 ↗');text('toggle',' Show click location',' クリック位置を表示');
 text('wire','Open profiles','開いた断面');el('wire').href='U21-PATHS.html#'+(lang?'ja':'en')+'-line-01';
 text('trace','Measured input positions','測定した操作位置');text('practice','Practice files','練習用ファイル');text('feedback','Local feedback','フィードバック');
 text('note','These 19 targets come from a run with 48 mouse presses and seven hovers. A new part hides Absolute CSYS and fits the view to its window. The captures use a fixed view. Type the diameter and length to reproduce the dimensions at any scale.','検証したクリック 48 回とホバー 7 回から 19 箇所を示します。新規モデルでは絶対座標系が非表示になり、画面に合わせて倍率が変わります。画面例は固定した視点で撮影しています。どの倍率でも同じ寸法になるよう直径と長さは数値で入力します。');
 el('source').textContent=data.build;el('choose').replaceChildren();el('steps').replaceChildren();
 for(const key of ['choose','steps','progress'])el(key).setAttribute('aria-label',lang?'手順':'Step');
 items.forEach((r,j)=>{
  el('choose').add(new Option(num(j+1)+'  '+r.name[lang],j));
  const b=document.createElement('button'),span=document.createElement('span');
  b.type='button';span.textContent=num(j+1);b.append(span,document.createTextNode(r.name[lang]));b.onclick=()=>select(j);el('steps').append(b)
 });
 display();
}
el('lang').onclick=()=>{lang=1-lang;init();route()};el('choose').onchange=()=>select(+el('choose').value);
el('marker').onchange=()=>el('panel').classList.toggle('hideTarget',!el('marker').checked);
el('back').onclick=()=>select(i-1);el('next').onclick=()=>select((i+1)%items.length);
window.addEventListener('keydown',e=>{
 if(e.altKey||e.ctrlKey||e.metaKey||e.target.tagName==='SELECT')return;
 if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();select(i+(e.key==='ArrowRight'?1:-1))}
});
window.addEventListener('hashchange',()=>{[i,lang]=hash();init()});
[i,lang]=hash();init();
</script></body></html>
"""


if __name__ == "__main__":
    packed = json.dumps(targets(), ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    css = (ROOT / "procedure.css").read_text(encoding="utf8")
    page = TEMPLATE.replace("@@CSS@@", css).replace("@@DATA@@", packed)
    (ROOT / "U21-WALK.html").write_text(page, encoding="utf8", newline="\n")
    print("Built U21-WALK.html")
