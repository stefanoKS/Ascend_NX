"""Japanese interface captions. Values passed to the model always use stable ids."""
import re

from .captions_ja import COMMANDS
from .dialogs_ja import DIALOGS
from .navigator_options import NAVIGATOR_JA
from .sketch_ja import SKETCH, sketch_phrase

LABELS = {
    **SKETCH,
    **DIALOGS,
    **COMMANDS,
    **NAVIGATOR_JA,
    "File":"ファイル", "Home":"ホーム", "Modeling":"モデリング", "Curve":"曲線",
    "Surface":"サーフェス", "Assembly":"アセンブリ", "Analysis":"解析",
    "Direct Edit":"直接編集", "Sheet Metal":"板金", "Tools":"ツール", "View":"表示",
    "Sketch":"スケッチ", "Render":"レンダリング", "Menu":"メニュー",
    "Base":"基本", "Advanced":"高度な操作", "Synchronous Modeling":"同期モデリング",
    "Organize":"整理", "Feature Replay":"履歴の再生", "Components":"構成部品",
    "Assembly Constraints":"アセンブリ拘束", "Position":"位置決め", "Component":"構成部品",
    "Context":"コンテキスト", "Interpart Links":"パート間リンク", "Simplify":"簡略化",
    "Clearance":"クリアランス", "Explosions":"分解", "Sequence":"手順", "Derived":"派生",
    "Sketch Curves":"スケッチ曲線", "Combine":"結合", "Sweep":"スイープ", "Realize Shape":"形状作成",
    "Operation":"操作", "Resource Bar":"リソースバー", "Materials and Lighting":"材料と照明",
    "Scene":"シーン", "Annotation":"注記", "Exchange":"データ交換", "Inspect":"検査",
    "New":"新規作成", "Templates":"テンプレート", "Model":"モデル", "Blank":"空白",
    "Untitled":"無題", "Units":"単位", "Name":"名前", "Millimeters":"ミリメートル",
    "Inches":"インチ", "Cancel":"キャンセル", "Apply":"適用", "Close":"閉じる", "Reset":"リセット",
    "Yes":"はい", "No":"いいえ", "Remove":"削除", "Add":"追加", "Clear":"クリア",
    "Finish":"終了", "Settings":"設定", "Show":"表示", "Hide":"非表示", "Details":"詳細",
    "Show All":"すべて表示", "Hide All":"すべて非表示", "Fit View":"全体表示", "Fix":"固定",
    "Begin with an editable datum coordinate system. Its three planes are available for sketches.":
        "編集可能なデータム座標系を作成します。3つの平面でスケッチを開始できます。",
    "Begin with a datum coordinate system at the assembly origin. Add components or model in place.":
        "アセンブリの原点にデータム座標系を作成します。部品の追加や形状の作成ができます。",
    "Begin with only the absolute frame. Create your own reference geometry.":
        "絶対座標系のみで開始します。必要に応じて参照形状を作成してください。",
    "Part Navigator":"パートナビゲータ", "Assembly Navigator":"アセンブリナビゲータ",
    "Constraint Navigator":"拘束ナビゲータ", "Show Timeline":"タイムラインを表示",
    "Show All Constraints":"すべての拘束を表示", "Time Stamp Order":"タイムスタンプ順",
    "Make Current Feature":"現在のフィーチャに設定", "Columns":"列", "Reset Columns":"列をリセット",
    "Reset Navigator Width":"ナビゲータ幅をリセット", "Work Part":"作業パート", "Now":"現在",
    "Suppress":"抑制", "Unsuppress":"抑制解除", "Time Stamp":"タイムスタンプ", "Type":"タイプ",
    "Parents":"親", "Children":"子", "Status":"状態", "Definition":"定義", "Count":"個数",
    "Moving Component":"移動側の部品", "Reference Component":"基準部品", "Align":"整列",
    "Select Motion Object":"移動オブジェクトを選択", "Select Stationary Object":"固定オブジェクトを選択",
    "Prefer Center/Axis Over Object":"オブジェクトより中心と軸を優先",
    "Geometry to Constrain":"拘束する形状", "Reverse Direction":"方向を反転", "Reverse":"反転",
    "Motion Object":"移動オブジェクト", "Stationary Object":"固定オブジェクト",
    "Lock rotation":"回転をロック", "Coaxial":"同軸", "Concentric":"同心", "Touch":"接触",
    "Distance":"距離", "Parallel":"平行", "Perpendicular":"垂直", "Angle":"角度", "Center":"中心",
    "Coincident":"一致", "Planar":"平面", "Hinge":"ヒンジ", "Slide":"スライド", "Bond":"結合",
    "Auto Align":"自動整列", "Rigid":"剛体", "Ball":"球面", "Reference":"参照", "Relation":"関係",
    "More Constraints":"その他の拘束", "Moving part":"移動パート", "Moving object":"移動側",
    "Fixed object":"固定側", "Select component":"構成部品を選択", "Work part":"作業パート",
    "Filter":"フィルタ", "Selection":"選択", "Selection Intent":"選択意図", "Curve Rule":"曲線規則",
    "Selection Type":"選択タイプ", "Type Filter":"タイプフィルタ", "Subtype":"サブタイプ",
    "Selection Options":"選択オプション", "Selection Options…":"選択オプション…",
    "Selection Filters":"選択フィルタ", "Selection Filters…":"選択フィルタ…", "More Filters…":"詳細フィルタ…",
    "Selection Scope":"選択範囲", "Selection Priority":"選択の優先順位", "Priority":"優先順位",
    "Feature Priority":"フィーチャ優先", "Body Priority":"ボディ優先", "Face Priority":"面優先",
    "Edge Priority":"エッジ優先", "Component Priority":"構成部品優先", "Entire Assembly":"アセンブリ全体",
    "Within Work Part Only":"作業パートのみ", "Work Part and Components":"作業パートと構成部品",
    "No Selection Filter":"選択フィルタなし", "Find a reference":"参照を検索", "Clear selection":"選択を解除",
    "Single Curve":"単一曲線", "Connected Curves":"連結曲線", "Tangent Curves":"接線曲線",
    "Feature Curves":"フィーチャ曲線", "Curves in Group":"グループ内の曲線", "Chain Between":"間のチェーン",
    "Face Edges":"面エッジ", "Outer Loop of Face":"面の外周", "Body Edges":"ボディエッジ",
    "Edge Loop":"エッジループ", "Region Boundary Curves":"領域境界曲線", "Single Face":"単一面",
    "Connected Faces":"連結面", "Tangent Faces":"接面", "Region Faces":"領域面", "Adjacent Faces":"隣接面",
    "Face and Adjacent Faces":"面と隣接面", "Coaxial Faces":"同軸面", "Parallel Faces":"平行面",
    "Coplanar Faces":"同一平面", "Body Faces":"ボディ面", "Equal Radius":"同一半径",
    "Select Face":"面を選択", "Select Curve":"曲線を選択", "Pick edges":"エッジを選択",
    "Pick sections":"断面を選択", "Show Result":"結果を表示", "Select Input":"入力を選択",
    "All":"すべて", "Faces":"面", "Edges":"エッジ", "Bodies":"ボディ", "Curves":"曲線",
    "Sheet Bodies":"シートボディ", "Solid Bodies":"ソリッドボディ", "Features":"フィーチャ",
    "Planes":"平面", "Axes":"軸", "Points":"点", "Directions":"方向", "Coordinate frames":"座標系",
    "Point":"点", "Origin":"原点", "Plane":"平面", "Axis":"軸", "Direction":"方向", "Normal":"法線",
    "Principal plane":"主平面", "Offset from plane":"平面からオフセット", "Midplane":"中間平面",
    "Rotate about axis":"軸回りに回転", "Three points":"3点", "Bisector of two planes":"2平面の二等分面",
    "Parallel through point":"点を通り平行", "Point and normal":"点と法線",
    "Two points, normal to segment":"2点と線分に垂直", "Axis and point":"軸と点",
    "Through two axes":"2軸を通過", "Perpendicular to plane at axis":"軸上で平面に垂直",
    "Normal to axis through point":"点を通り軸に垂直", "Coincident plane":"一致平面",
    "Equation by coefficients":"方程式の係数", "Fixed WCS plane":"固定WCS平面",
    "View plane at WCS origin":"WCS原点のビュー平面", "Offset instance":"オフセットインスタンス",
    "Fixed placement":"固定配置", "Offset and angles":"オフセットと角度", "Two directions":"2方向",
    "Capture current WCS":"現在のWCSを取得", "Origin and two directions":"原点と2方向",
    "Plane, direction and point":"平面と方向と点", "Three planes":"3平面", "Existing coordinate system":"既存の座標系",
    "Current view at WCS origin":"WCS原点での現在のビュー", "Move origin to point":"点に原点を移動",
    "Offset along direction":"指定方向にオフセット", "Coordinates in frozen WCS":"固定WCS座標",
    "Mirror about plane":"平面に対してミラー", "Existing point":"既存の点", "Between two points":"2点の間",
    "Rectangular offset":"直交オフセット", "Along direction":"指定方向", "Cylindrical offset":"円柱座標オフセット",
    "Spherical offset":"球面座標オフセット", "Axis and plane intersection":"軸と平面の交点",
    "Two axes intersection":"2軸の交点", "Three planes intersection":"3平面の交点",
    "Project onto plane":"平面に投影", "Project onto axis":"軸に投影", "Distance along axis":"軸方向の距離",
    "Two points":"2点", "Point and direction":"点と方向", "Principal axis":"主軸",
    "Fixed WCS axis":"固定WCS軸", "Intersection of two planes":"2平面の交線",
    "Normal to plane through point":"点を通り平面に垂直", "Perpendicular to two directions":"2方向に垂直",
    "Perpendicular from point to axis":"点から軸への垂線", "Offset an axis":"軸をオフセット",
    "Existing axis":"既存の軸", "Along curve":"曲線に沿って", "Normal to curve":"曲線に垂直",
    "Curve tangent":"曲線の接線", "Tangent to face":"面に接する", "On face":"面上",
    "Offset":"オフセット", "Additional offset":"追加オフセット", "Reverse additional offset":"追加オフセット反転",
    "Relative to":"基準", "Orientation":"方向", "Reverse normal":"法線を反転", "Associative":"関連付け",
    "Infer":"推定", "Automatic":"自動", "Patch width":"表示幅", "Patch height":"表示高さ",
    "Patch center X":"中心 X", "Patch center Y":"中心 Y", "First point":"始点", "Second point":"2点目",
    "Third point":"3点目", "Absolute CSYS":"絶対座標系", "Start":"開始", "End":"終了",
    "Radius":"半径", "Diameter":"直径", "Height":"高さ", "Width":"幅", "Length":"長さ",
    "Center and radius":"中心と半径", "Horizontal":"水平", "Vertical":"垂直", "Tangent":"正接",
    "Equal":"等しい", "Symmetric":"対称", "Free":"自由", "Dimensions":"寸法", "Length / Angle":"長さ / 角度",
    "Sketch parameters":"スケッチのパラメータ", "Sketch grid":"スケッチグリッド", "End open":"開いて終了",
    "Close loop":"ループを閉じる", "Manage constraints…":"拘束を管理…", "Arc placement method":"円弧の作成方法",
    "G0 Position":"G0 位置", "G1 Tangent":"G1 接線", "G2 Curvature":"G2 曲率", "G3 Curvature derivative":"G3 曲率変化率",
    "Through Points":"点を通る面", "Through points":"点を通過", "By poles":"制御点で作成",
    "Start point":"始点", "End point":"終点", "Degree":"次数", "Section":"断面", "Limits":"制限",
    "Solid":"ソリッド", "Sheet":"シート", "Target":"ターゲット", "Output":"出力", "Method":"方法",
    "Body and Boolean":"ボディとブーリアン", "Unite":"和", "Subtract":"差", "Intersect":"積",
    "Reverse direction":"方向を反転", "Face":"面", "Edge":"エッジ", "Source":"参照元", "Options":"オプション",
    "On Curve":"曲線上", "From start":"始点から", "From end":"終点から", "Through point":"点を通過",
    "Arc length":"弧長", "Select feature":"フィーチャを選択", "Select a reference":"参照を選択",
    "Command Help (F1)":"コマンドヘルプ (F1)", "Reset command":"コマンドをリセット",
    "Dialog Options":"ダイアログオプション", "Cancel command":"コマンドをキャンセル",
    "Dock command":"コマンドをドッキング", "Collapse command":"折りたたむ", "Show or Hide":"表示・非表示",
    "Find a command    Ctrl+Space":"コマンド検索    Ctrl+Space", "Full Screen":"全画面表示",
    "Pan":"パン", "Zoom":"ズーム", "Rotate View":"ビューを回転", "Zoom Window":"範囲ズーム",
    "Shaded":"シェーディング", "Shaded with Edges":"エッジ付きシェーディング", "Wireframe":"ワイヤフレーム",
    "Top":"上面", "Bottom":"下面", "Right":"右", "Left":"左", "Front":"正面",
    "Isometric":"等角投影", "Trimetric":"三等角投影", "Select":"選択", "Hide Selection":"選択を非表示",
    "Fit All":"全体表示", "Show Only":"選択のみ表示", "Deselect All":"すべて選択解除",
    "More Options":"詳細オプション", "Reset Filters":"フィルタをリセット",
    "Draft":"抜き勾配", "Replay":"再生", "Non-associative":"非関連", "Coordinate Readout":"座標表示",
    "Fit Selection":"選択にフィット", "Immediate Hide":"選択して非表示", "Hide Selected":"選択を非表示",
    "Show Selected":"選択を表示", "Back":"戻る", "Feature":"フィーチャ", "Second":"2番目",
    "Location":"位置", "Percent":"パーセント", "Fraction":"比率", "Parameter":"パラメータ",
    "Distance from point":"点からの距離", "Arc length %":"弧長の割合", "Parameter %":"パラメータの割合",
    "Nearest point":"最も近い点", "Select point":"点を選択", "Curve 2":"曲線 2", "Plane 2":"平面 2",
    "X direction":"X方向", "Plane normal":"平面法線", "Axis direction":"軸方向", "Z direction":"Z方向",
    "Use curve normal for X":"曲線の法線をX軸に使用", "Binormal":"従法線", "Planar face":"平面フェース",
    "At angle along edge":"エッジ回りの角度", "Two planes midway":"2平面の中間",
    "Face axis":"面の軸", "Linear edge":"直線エッジ", "Circle axis":"円の軸", "Intersection":"交点",
    "Endpoint":"端点", "Midpoint":"中点", "Arc center":"円弧中心", "Curve parameter":"曲線パラメータ",
    "Body centroid":"ボディの重心", "Plane and direction":"平面と方向", "Normal offset":"法線オフセット",
    "Location on Curve":"曲線上の位置", "Delay Position Update":"位置の更新を遅延",
    "Select Motion Object in graphics window":"移動オブジェクトを選択",
    "Chain within Feature":"同じフィーチャ内で連結", "Tangent Angle (Degrees)":"接線角度（度）",
    "Follow Fillet":"フィレットをたどる", "Boundary Edges Only":"境界エッジのみ",
    "Curve location":"曲線上の位置", "% Arc Length":"弧長の割合", "% Parameter":"パラメータの割合",
    "Align / Lock":"整列／ロック", "Align/Lock":"整列／ロック",
    "Less":"簡易表示", "More":"詳細表示", "Favorites":"お気に入り", "Delete Favorite":"お気に入りを削除",
    "Save Favorite…":"お気に入りを保存…", "Expand Dialog":"展開", "Collapse Dialog":"折りたたむ",
    "Collapse All Groups":"すべてのグループを折りたたむ", "Expand All Groups":"すべてのグループを展開",
    "Restore Position":"位置を復元", "Show Collapsed Groups":"折りたたんだグループを表示",
    "Set Rotation Reference":"回転基準を設定", "Set Rotation Axis":"回転軸を設定",
    "Clear Rotation Reference":"回転基準をクリア", "Lock Rotations":"回転をロック",
    "Rotation Reference":"回転基準",
    "See-Thru":"シースルー", "See-Thru All":"すべてシースルー",
    "See-Thru Preview":"シースループレビュー",
    "See-Thru De-emphasized Objects":"強調解除オブジェクトをシースルー表示",
    "See-Thru Style":"シースルースタイル", "Original Color Shell":"元の色のシェル",
    "Shell":"シェル", "Layers":"レイヤ",
    "Dim geometry outside the selection, active constraint or preview.":"選択、アクティブな拘束、プレビュー以外を半透明にします。",
    "Dim other geometry while showing a model preview.":"モデルのプレビュー中に他の形状を半透明にします。",
    "Dim components outside the Work Part.":"ワークパート以外の構成部品を半透明にします。",
    "Select the stationary object":"固定側のオブジェクトを選択",
    "Drag one object onto another or select two objects":"オブジェクトを相手までドラッグするか、2つのオブジェクトを選択",
    "Reverse Last Constraint":"直前の拘束を反転",
    "Pin Position":"位置を固定", "See-Thru on Hover":"ポインタを合わせるとシースルー表示",
    "Candidates":"選択候補", "No matching objects":"一致するオブジェクトがありません",
    "Use the center or axis of a round face or edge for the next pick.":"次に選択する曲面や円周の中心または軸を使用します。",
    "Drag from one object onto the other object":"一方のオブジェクトからもう一方へドラッグしてください",
    "Drag from a moving component to a different component or the Work Part":"移動側の構成部品から別の構成部品またはワークパートへドラッグしてください",
    "Select the moving component or its geometry":"移動する構成部品またはその形状を選択",
    "Cylindrical":"円筒ジョイント", "Axis on First Object":"1番目のオブジェクトの軸",
    "Axis on Second Object":"2番目のオブジェクトの軸", "Specify Vector":"ベクトルを指定",
    "Specify Point":"点を指定", "Reverse Second Vector":"2番目のベクトルを反転",
    "Distance Value":"距離の値", "Angle Value":"角度の値", "Lower Limit":"下限", "Upper Limit":"上限",
    "Axis Origin":"軸の原点", "References by Name":"名前で参照を指定",
    "Pick a rim center, point on the axis, or choose Axis Origin from Selection Options.":
        "円周の中心または軸上の点を選択するか、選択オプションから「軸の原点」を指定してください。",
    "Pick a cylindrical face, circular rim, straight edge or datum axis.":
        "円筒面、円周、直線エッジまたはデータム軸を選択してください。",
    "Pick faces, circular rims or straight edges. Drag the handle or edit the value in view. Formulas stay linked until edited.":
        "面、円周または直線エッジを選択して、ハンドルをドラッグするか、画面上の値を編集します。式は編集するまでリンクされます。",
}


_FOLDED = {text.casefold(): value for text,value in LABELS.items()}


def japanese(text):
    if not text:
        return text
    if text in LABELS:
        return LABELS[text]
    if text.casefold() in _FOLDED:
        return _FOLDED[text.casefold()]
    if text.startswith("Find a command"):
        return "コマンドを検索   Ctrl+Space"
    if text != text.strip() and text.strip():
        return text[:len(text)-len(text.lstrip())]+japanese(text.strip())+text[len(text.rstrip()):]
    if (caption := sketch_phrase(text)) is not None:
        return caption
    for split in ("\n", " · ", " / ", "\t"):
        if split in text:
            return split.join(japanese(item) for item in text.split(split))
    mark = re.fullmatch(r"([✓*✱☰ ]*)(.+?)(\s*(?:\(\d+\)|▾|\(F\d+\)|\(?Ctrl\+.+)|\s*)",text)
    if mark:
        prefix, title, suffix = mark.groups()
        return prefix+_FOLDED.get(title.casefold(),title)+suffix
    return text
