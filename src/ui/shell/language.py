"""Japanese interface captions. Values passed to the model always use stable ids."""
import re

from .captions_ja import COMMANDS
from .dialogs_ja import DIALOGS, SHEET_ERRORS
from .navigator_options import NAVIGATOR_JA
from .sketch_ja import SKETCH, sketch_phrase
from ..commands.assembly.assembly_ja import ASSEMBLY_JA

LABELS = {
    "Suggested":"候補",
    "Pick the internal sketch first or clear the section.":"内部スケッチを先に選択するか、断面をクリアしてください。",
    "Choose a curve or use Sketch Section.":"曲線を選択するか、断面をスケッチしてください。",
    "Chamfer type":"面取りタイプ", "Two distances":"2つの距離",
    "Distance and angle":"距離と角度", "Second distance":"第2距離",
    "Review faces":"面を確認", "Return to wall":"肉厚の設定に戻る",
    "Show failure data":"エラーの詳細を表示", "Inspect gashes":"切り込みを確認",
    "Add chain":"チェーンを追加", "Cancel chain":"チェーンをキャンセル",
    "Select From and To Points":"始点と終点を選択", "Select Additional Bodies":"ボディを追加選択",
    "Select Start Object":"開始オブジェクトを選択", "Select End Object":"終了オブジェクトを選択",
    "Select Limit Bodies":"リミットボディを選択", "Inside Point":"内部点",
    "Pick edges, or leave blank for a free curve":"エッジを選択。独立曲線の場合は空欄",
    "First offset":"第1オフセット", "Second offset":"第2オフセット",
    "All free edges":"すべての自由エッジ",
    "Swap the two sides":"両側を入れ替え", "Reverse Face Normal":"面の法線を反転",
    "Add location":"位置を追加", "Pick new location":"新しい位置を選択",
    "End plane":"終了平面", "Select end plane":"平面を選択",
    "Add or remove cell":"領域を追加・削除", "Remove cell":"領域を削除",
    "Cancel region pick":"領域選択をキャンセル", "Pick inside region":"領域の内部を選択",
    **ASSEMBLY_JA,
    **SKETCH,
    **DIALOGS,
    **COMMANDS,
    **NAVIGATOR_JA,
    "Work":"作業パート", "Displayed":"表示パート", "Nominal":"公称", "WCS origin":"WCS原点",
    "X axis":"X軸", "Y axis":"Y軸", "Z axis":"Z軸",
    "XY plane":"XY平面", "YZ plane":"YZ平面", "ZX plane":"ZX平面",
    "Preview":"プレビュー", "Volume":"体積", "Area":"面積",
    "Sheet area":"シート面積", "Edge length":"エッジ長",
    "Work part changed":"作業パートを変更しました",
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
    "Section Options":"断面オプション", "Selection Options":"選択オプション", "Selection Options…":"選択オプション…",
    "Selection Filters":"選択フィルタ", "Selection Filters…":"選択フィルタ…", "More Filters…":"詳細フィルタ…",
    "Selection Scope":"選択範囲", "Selection Priority":"選択の優先順位", "Priority":"優先順位",
    "All Objects":"すべてのオブジェクト", "Search":"検索", "Newer":"新しい", "Older":"古い",
    "Solid Body":"ソリッドボディ", "Sheet Body":"シートボディ", "Annotations":"注記",
    "QuickPick category":"クイックピックのカテゴリ", "Search QuickPick":"クイックピックで検索",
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


LABELS.update({
    "Complete Section":"断面全体", "Infer Curves":"曲線を推定", "Planar Face Boundary":"平面の境界",
    "Sheet Edges":"シートエッジ", "Body Edges":"ボディエッジ", "Feature Edges":"フィーチャエッジ",
    "Outer Edges of Faces":"面の外側エッジ", "Outer Loop of Face":"面の外周ループ",
    "Add or Remove Region":"領域の追加または除去", "Reverse Chain Direction":"チェーン方向を反転",
    "Remove Last Pick":"最後の選択を解除", "Stop at Intersection":"交点で停止",
    "Edit Selection":"選択を編集", "Remove This Curve":"この曲線を除外",
    "Remove Collection":"選択グループを解除", "All of Intent":"インテント全体",
    "Add New Section":"新規断面を追加", "Add New Guide":"新規ガイドを追加",
    "Add New Primary Curve":"新規プライマリ曲線を追加", "Add New Cross Curve":"新規クロス曲線を追加",
    "Replace Selected":"選択した行を置換", "Cancel Replacement":"置換をキャンセル",
    "Pick a replacement for row":"置換する曲線を選択 · 行",
    "Pick section":"断面を選択", "Guide":"ガイド", "Path":"経路", "Continue chain":"連結を続ける",
    "Add connected curves to the current section":"現在の断面に接続曲線を追加",
    "Add connected curves to the current guide":"現在のガイドに接続曲線を追加",
    "Add selected reference":"選択した参照を追加", "Move earlier":"上へ移動", "Move later":"下へ移動",
    "Remove selected row":"選択した行を削除", "Reversed":"反転", "Unavailable support":"参照先なし",
    "Seam %":"シーム %", "Reverse row":"行の向きを反転",
    "Select Section Edges":"断面エッジを選択", "Add Curve Features":"曲線フィーチャを追加",
    "Curve Rule":"曲線規則", "Face Rule":"面規則", "Body Rule":"ボディ規則",
    "Tangent Angle (Degrees)":"接線角度（度）", "Select Components":"構成部品を選択",
    "Select additional components in the graphics window. Pick again to remove.":
        "グラフィックス領域で構成部品を追加します。再選択すると解除します。",
    "Check references in the required order. Uncheck to remove.":
        "参照を必要な順にチェックします。チェックを外すと選択を解除します。",
    "Pick compatible geometry in the view.":"ビューで適合する形状を選択します。",
    "Select in graphics window":"グラフィックス領域で選択", "More Filters…":"その他のフィルタ…",
    "Select Curve":"曲線を選択", "Select Face":"面を選択", "Select Body":"ボディを選択",
    "Specify Vector":"ベクトルを指定", "Specify Point":"点を指定", "Select More":"追加選択",
    "Start object":"開始オブジェクト", "End object":"終了オブジェクト", "Section region":"断面領域",
    "Support plane":"支持平面", "Region boundary":"領域境界", "Reversal":"反転",
    "Hover to inspect the result. Shift-click a seed to remove its selection.":
        "ポインタを合わせて結果を確認します。起点を Shift キーを押しながらクリックすると選択を解除します。",
    "Pick an entire sketch or curve feature, or choose a curve selection rule.":
        "スケッチまたは曲線フィーチャ全体を選択するか、曲線規則を選択します。",
    "Pick a planar face to use its complete boundary and normal.":
        "平面を選択して、境界全体と法線を使用します。",
    "Pick the end of the chain. Remove Last cancels the start.":
        "チェーンの終点を選択します。「最後の選択を解除」で始点を取り消します。",
    "Pick inside a closed profile. Add or Remove Region changes one cell at a time.":
        "閉じた輪郭の内側を選択します。「領域の追加または除去」で 1 領域ずつ変更します。",
    "Select Sections":"断面を選択", "Select Guides":"ガイドを選択",
    "Select Support":"支持を選択", "Primary":"主曲線", "Cross":"交差曲線",
    "Select Support plane":"支持平面を選択", "Select Origin":"原点を選択",
    "Select Target body":"ターゲットボディを選択", "Select Direction":"方向を選択",
    "Pick an edge away from its endpoints.":"端点から離れた位置でエッジを選択します。",
    "Pick a complete curve feature or sketch.":"曲線フィーチャまたはスケッチ全体を選択します。",
    "Pick an individual curve or edge.":"個別の曲線またはエッジを選択します。",
    "Pick Form Centre":"変形の中心を選択", "Pick X plane":"X 平面を選択", "Pick Y plane":"Y 平面を選択",
    "Pick again":"再選択", "Pick axis":"軸を選択", "Pick blank":"ブランクを選択",
    "Pick center":"中心を選択", "Pick center on a face":"面上の中心を選択", "Pick corner":"コーナーを選択",
    "Pick cross edges":"交差エッジを選択", "Pick earlier features":"先行フィーチャを選択",
    "Pick edge":"エッジを選択", "Pick end":"終点を選択", "Pick end edge":"終端エッジを選択",
    "Pick face":"面を選択", "Pick face in view":"ビューで面を選択",
    "Pick guide":"ガイドを選択", "Pick guides":"ガイドを選択",
    "Pick local wall":"局所的な壁を選択", "Pick location on a face":"面上の位置を選択",
    "Pick more":"追加選択", "Pick more bodies":"ボディを追加選択", "Pick more cutters":"切削ツールを追加選択",
    "Pick normal":"法線を選択", "Pick object":"オブジェクトを選択", "Pick opening":"開口部を選択",
    "Pick outer loop of a face":"面の外側ループを選択", "Pick plane or face":"平面または面を選択",
    "Pick primary edges":"主エッジを選択", "Pick product":"製品を選択",
    "Pick reference face":"参照面を選択", "Pick region":"領域を選択", "Pick section edges":"断面エッジを選択",
    "Pick section face":"断面の面を選択", "Pick seed":"シードを選択",
    "Pick shaft or bore wall":"軸または穴の壁面を選択", "Pick start / center":"始点または中心を選択",
    "Pick start edge":"開始エッジを選択", "Pick station face":"ステーション面を選択",
    "Pick stationary face":"固定面を選択", "Pick support face":"支持面を選択",
    "Pick targets":"ターゲットを選択", "Pick tools":"ツールを選択", "Pick wall":"壁面を選択",
    "All faces":"すべての面", "Select tool":"ツールを選択", "Select target":"ターゲットを選択",
    "Find a reference":"参照を検索", "No matching references":"一致する参照がありません",
    "Choose one of the matching references":"一致する参照の中から 1 つを選択してください",
    "Choose an ordered list of sections":"断面を順番に選択してください",
    "Pick a curve or edge":"曲線またはエッジを選択してください",
    "Complete or clear the pending edge selection":"エッジの選択を完了するかクリアしてください",
    "Complete or clear the pending selection":"選択を完了するかクリアしてください",
    "Primary curves":"主曲線", "Cross curves":"交差曲線", "Choose one of the matching references.":"一致する参照を 1 つ選択してください。",
})
# Inferred datum, sketch placement and spline Snap Point controls.
LABELS.update({
    "Inferred": "推定",
    "Objects to Define Plane": "平面を定義するオブジェクト",
    "Select Object": "オブジェクトを選択",
    "Select a reference in the view or navigator.": "ビューまたはナビゲータで参照を選択してください。",
    "Select a datum plane for a sketch or start a modeling command":
        "スケッチ用のデータム平面を選ぶか、モデリングコマンドを開始します。",
    "Plane Type": "平面タイプ",
    "At Distance": "距離",
    "Select a second object.": "2 つ目のオブジェクトを選択してください。",
    "Choose a compatible reference.": "有効な参照を選択してください。",
    "Remove last object": "最後のオブジェクトを削除",
    "Number of planes": "平面数",
    "Reverse offset side": "オフセット方向を反転",
    "Two Lines": "2 直線",
    "Offset from datum": "データムからオフセット",
    "Select two straight edges.": "2 本の直線エッジを選択してください。",
    "Create Sketch": "スケッチを作成",
    "Select plane or face": "平面またはフェース",
    "CSYS, plane or face": "座標系・平面・面",
    "Automatic direction": "自動方向",
    "Overlapping snap points. Choose a specific snap type.": "スナップ点が重なっています。種類を指定してください。",
    "On Plane": "平面上",
    "Sketch CSYS": "スケッチ座標系",
    "Plane Method": "平面の指定方法",
    "New Plane": "新規平面",
    "Specify CSYS": "座標系を指定",
    "Select a plane or planar face": "平面または平面フェースを選択",
    "Select a work-part CSYS, plane or planar face": "作業パートの座標系、平面または平面フェースを選択",
    "Select a work-part plane or planar face": "作業パートの平面または平面フェースを選択",
    "Select a work-part point": "作業パートの点を選択",
    "Select a work-part axis": "作業パートの軸を選択",
    "Origin Method": "原点の指定方法",
    "Use Work Part Origin": "作業パートの原点",
    "Select a CSYS, plane or planar face, then choose OK.": "座標系、平面または平面フェースを選び「OK」。",
    "Select a plane or planar face, then choose OK.": "平面または平面フェースを選択して「OK」を押してください。",
    "Choose OK to start sketching.": "「OK」を押してスケッチを開始します。",
    "Choose a sketch tool to draw on the selected plane.": "スケッチツールを選択し、指定した平面に作図します。",
    "Select a point for the sketch origin.": "スケッチの原点となる点を選択してください。",
    "Corner captured as fixed offsets.": "コーナーの位置を固定オフセットとして取得しました。",
    "Reset origin": "原点をリセット",
    "Snap to points, curves and directions. Pick just outside a circle for a tangent.":
        "点、曲線、方向にスナップします。円のすぐ外側で接線を指定できます。",
    "Hold Shift to draw horizontally or vertically. Hold Alt for free placement.":
        "Shift を押しながら水平線または垂直線を描きます。Alt を押すと自由に配置できます。",
    "Quadrant": "四分点",
    "Select a curve feature, an edge or a planar face to sketch on.":
        "曲線フィーチャ、エッジ、またはスケッチを作成する平面フェースを選択します。",
    "Select a planar face for the sketch": "スケッチを作成する平面フェースを選択します。",
    "Snap Point": "スナップ点",
    "End Point": "端点",
    "Mid Point": "中点",
    "Cursor Location": "カーソル位置",
    "Specify Points": "点を指定",
    "Point Location": "点の位置",
    "Edge rule": "エッジ規則",
    "degrees": "度",
    "Snap Point and Selection Options": "スナップ点と選択オプション",
    "Pick a point in the view. Use the arrow to edit the coordinates.":
        "ビュー上で点を選択します。矢印を押すと座標を編集できます。",
    "Pole Location": "制御点の位置",
    "Parameterization": "パラメータ化",
    "Drawing Plane": "作図平面",
    "Movement": "移動",
    "G0 · Position": "G0 · 位置",
    "G1 · Tangent": "G1 · 接線",
    "G2 · Curvature": "G2 · 曲率",
    "G3 · Flow": "G3 · 曲率変化率",
    "Choose an oblique vector across each closed profile and away from the section edges":
        "各閉断面を横切り、断面エッジに平行ではない斜めのベクトルを選択してください",
    "Three or more section curves share an endpoint. Choose individual curves.":
        "3本以上の断面曲線が端点を共有しています。曲線を個別に選択してください。",
    "Specify Poles": "極を指定",
    "Alt for free placement": "Alt で自由配置",
    "Link new snap points to geometry. Release a row to edit its coordinates.":
        "新しいスナップ点を形状に関連付けます。座標は行の関連を解除して編集できます。",
    "Controlled by geometry or an end condition": "形状または端部条件により制御",
    "Click to append points. Click the selection row again to finish placing.":
        "クリックして点を追加します。選択行をもう一度クリックして配置を終了します。",
    "Choose a matching snap point or hold Alt.": "指定した種類のスナップ点を選択するか、Alt を押してください。",
    "Turn the view to identify one position on this curve.": "ビューを回転し、この曲線の位置を一意に指定してください。",
    "Zoom in to separate the snap points.": "ズームしてスナップ点を区別してください。",
})
# Feature messages can carry part and feature names before the final separator.
_FEATURE_ERRORS = {
    **SHEET_ERRORS,
    "Close every section loop for a solid or choose Sheet": "ソリッドの断面はすべて閉じるか、シートを選択してください",
    "Enter a positive thickness": "肉厚には 0 より大きい値を入力してください。",
    "Choose an extrusion direction that leaves the open wall's section plane":
        "開いた薄壁の断面平面と平行にならない押し出し方向を選択してください。",
    "Enter a positive second_offset": "終了オフセットには 0 より大きい値を入力してください。",
    "The wall offsets must be different": "開始と終了に異なるオフセットを指定してください。",
    "The second wall offset must exceed the first": "終了オフセットには開始オフセットより大きい値を指定してください。",
    "The two offsets intersect": "2 つのオフセットが交差しています。",
    "Thin walls overlap or touch. Reduce offsets or choose one region":
        "薄壁が重なるか接しています。オフセットを小さくするか、領域を 1 つ選択してください。",
}


LABELS.update({
    **_FEATURE_ERRORS,
    "Closed": "閉じた状態",
    "Kernel default": "カーネルの既定値",
    "Pick a section or create one here. The inner sketch and feature share one undo step.":
        "断面を選択するか、ここで作成します。内部スケッチとフィーチャは 1 回の操作でまとめて元に戻せます。",
    "None / Profile shift": "なし / プロファイル移動",
    "Single-Sided": "片側",
    "Two-Sided": "両側",
    "Total thickness": "全厚",
    "Two offsets (legacy)": "2 つのオフセット（旧方式）",
    "Profile offset": "プロファイルのオフセット",
    "Reverse offset direction": "オフセット方向を反転",
    "Start offset": "開始オフセット",
    "End offset": "終了オフセット",
    "Thickness": "肉厚",
    "Half of the total thickness lies on each side of every profile.":
        "各プロファイルの両側に全厚の半分ずつを割り当てます。",
    "End offset is the distance on each side of the section.":
        "終了オフセットは断面の片側あたりの距離です。",
    "Viewed from the extrusion arrow tip, positive offsets go right on open paths and outward on loops.":
        "押し出し矢印の先端から見ると、正のオフセットは開いた断面では進行方向の右側、閉じた断面では外側に適用されます。",
    "Viewed from the extrusion arrow tip, positive offsets go left on open paths and inward on loops.":
        "押し出し矢印の先端から見ると、正のオフセットは開いた断面では進行方向の左側、閉じた断面では内側に適用されます。",
    "Positive distances go inward on loops and right along open paths.":
        "正の距離は閉じた断面では内側、開いた断面では進行方向の右側に適用されます。",
    "Positive distances go outward on closed profiles and left along open paths.":
        "正の距離は閉じた断面では外側、開いた断面では進行方向の左側に適用されます。",
    "A positive offset expands a closed profile.": "正のオフセットで閉じた断面が広がります。",
    "Drag to move this label · double-click to reset": "ドラッグでラベルを移動し、ダブルクリックで元の位置に戻します。",
    "Enter a value or formula. Type Width = 25 mm to create a named expression. Right-click to insert a name.":
        "値または式を入力します。Width = 25 mm と入力すると名前付きの式を作成できます。右クリックで名前を挿入します。",
    "Enter keeps this field. Esc restores it. Tab cycles. Up and Down step by 1, Shift ×10, Ctrl ×0.1.":
        "Enter でこの欄に留まり、Esc で値を戻します。Tab で欄を切り替えます。上下キーで 1 ずつ増減し、Shift で 10 倍、Ctrl で 0.1 倍になります。",
    "Draft method": "抜き勾配の方法",
    "From Section": "断面から",
    "From Start Limit": "開始制限から",
    "From End Limit": "終了制限から",
    "Asymmetric Angle": "非対称角度",
    "Symmetric Angle": "対称角度",
    "Matched Ends": "両端を一致",
    "Positive angle": "正の角度の向き",
    "Inward": "内向き",
    "Outward": "外向き",
    "Driving limit": "基準となる制限",
    "Angle option": "角度オプション",
    "Draft angle (°)": "抜き勾配角度 (°)",
    "Back angle (°)": "裏側の角度 (°)",
    "Side angles (°)": "側面の角度 (°)",
    "One row per side": "側面ごとに 1 行",
    "Front, back for asymmetric": "非対称の場合は表側、裏側の順",
    "Enter one row per side, starting at the first outward normal counterclockwise "
    "from local +X. For asymmetric draft enter front, back.":
        "ローカル +X 軸から反時計回りに外向き法線の順で、側面ごとに 1 行ずつ入力します。"
        "非対称の場合は表側、裏側の順に入力します。",
    "Positive angles taper the outer wall inward. Negative angles expand it.":
        "正の角度で外壁が内側に傾き、負の角度で外側に広がります。",
    "Set limits on opposite sides of the section.": "断面の両側に制限を設定してください。",
    "Set limits on opposite sides. The driving limit determines both end sizes.":
        "両側に制限を設定します。基準となる制限で両端のサイズが決まります。",
    "Use limits on opposite sides. Positive angles add material away from the section.":
        "両側に制限を設定します。正の角度で断面から離れるほど外側に広がります。",
    "Positive angles add material away from the selected limit.":
        "正の角度で選択した制限から離れるほど外側に広がります。",
    "Positive draft adds material in the extrusion direction from the section.":
        "正の抜き勾配で断面から押し出し方向に向かって外側に広がります。",
})

_FOLDED = {text.casefold(): value for text,value in LABELS.items()}


def japanese(text):
    if not text:
        return text
    # Match the three numeric components of vector_text, preserving their spacing and precision.
    if text.startswith("Normal   ") and re.fullmatch(r"Normal(?:   -?\d+(?:\.\d+)?(?:e[+-]\d+)?){3}", text):
        return LABELS["Normal"] + text[len("Normal"):]
    if count := re.fullmatch(r"(\d+) datums?", text):
        return f"データム {count[1]} 個"
    if count := re.fullmatch(r"(\d+) shared uses", text):
        return f"共有 {count[1]} 箇所"
    if count := re.fullmatch(r"(\d+) section edges?", text):
        return f"断面エッジ {count[1]} 個"
    if count := re.fullmatch(r"(All )?(\d+) free edges?", text):
        return f"自由エッジ {'全' if count[1] else ''}{count[2]}個"
    if count := re.fullmatch(r"(\d+) (edges?|faces?|inputs?|solids?)", text):
        unit = {"edge": "エッジ", "face": "面", "input": "入力", "solid": "ソリッド"}[count[2].rstrip("s")]
        return f"{unit} {count[1]} 個"
    if text in LABELS:
        return LABELS[text]
    if text.casefold() in _FOLDED:
        return _FOLDED[text.casefold()]
    if text.startswith("Corner captured as fixed offsets.\n"):
        return LABELS["Corner captured as fixed offsets."] + text[text.index("\n"):]
    if text.startswith("Find a command"):
        return "コマンドを検索   Ctrl+Space"
    if text != text.strip() and text.strip():
        return text[:len(text)-len(text.lstrip())]+japanese(text.strip())+text[len(text.rstrip()):]
    if (caption := sketch_phrase(text)) is not None:
        return caption
    # A feature error can start with user-defined part and feature names.
    prefix, sep, message = text.rpartition(" · ")
    if sep and message in _FEATURE_ERRORS:
        return prefix + sep + _FEATURE_ERRORS[message]
    for split in ("\n", " · ", " / ", "\t"):
        if split in text:
            return split.join(japanese(item) for item in text.split(split))
    mark = re.fullmatch(r"([✓*✱☰ ]*)(.+?)(\s*(?:\(\d+\)|▾|\(F\d+\)|\(?Ctrl\+.+)|\s*)",text)
    if mark:
        prefix, title, suffix = mark.groups()
        return prefix+_FOLDED.get(title.casefold(),title)+suffix
    return text
