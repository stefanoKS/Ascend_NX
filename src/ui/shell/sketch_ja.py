"""Japanese captions for in-view sketching, spline editing and curve selection.

Only fixed UI phrases and known counters belong here. Model references, names,
coordinate strings, formulas and the selection identifiers stay untouched.
"""
import re


SKETCH = {
    # Sketch mode, direct editing and the graphics shortcut menu.
    "Sketch parameters…": "スケッチのパラメータ…",
    "Look at sketch plane": "スケッチ平面に正対",
    "Snap to sketch grid": "スケッチグリッドにスナップ",
    "Show the sketch grid. Right-click in the view to enable grid snapping.":
        "スケッチグリッドを表示します。ビュー内で右クリックしてグリッドへのスナップを有効にできます。",
    "Dimension here": "ここに寸法を配置",
    "Done dimensioning": "寸法の配置を終了",
    "End quick edit": "クイック編集を終了",
    "Back one point": "1点戻る",
    "Chain curves": "曲線を連続作成",
    "Chain": "連続作成",
    "End chain": "連続作成を終了",
    "Line  A": "直線  A",
    "Arc  A": "円弧  A",
    "Stop picking": "選択を終了",
    "Pick": "選択",
    "Choose a sketch tool": "スケッチツールを選択してください",
    "Reattach": "再アタッチ",
    "Pick a plane": "平面を選択してください",
    "Pick an outer planar face": "外側の平面フェイスを選択してください",
    "Pick a vertical axis": "垂直軸を選択してください",
    "Pick a horizontal axis": "水平軸を選択してください",
    "Pick a point to project onto the support plane": "支持平面に投影する点を選択してください",
    "Pick a work-part edge to project onto the sketch plane": "スケッチ平面に投影する作業パートのエッジを選択してください",
    "Pick a work-part curve, sheet or solid in the view or navigator":
        "ビューまたはナビゲータで作業パートの曲線、シート、ソリッドを選択してください",
    "Draw the first element or enter dimensions and choose Use values.":
        "最初の要素を描くか、寸法を入力して「値を使用」を選択してください。",
    "Pick the next point or click Back.": "次の点を選択するか、「戻る」をクリックしてください。",
    "Complete this element or discard the unfinished picks.": "この要素を完成させるか、途中の選択を破棄してください。",
    "Check the coordinates, then choose Use values.": "座標を確認して「値を使用」を選択してください。",
    "Edit the seed or change the pattern under Modify geometry.": "「形状を修正」で元の要素またはパターンを変更します。",
    "Linked geometry follows its source. Use Project and intersect to replace or detach it.":
        "リンクした形状は元の形状に追従します。「投影と交差」で置換またはリンク解除できます。",
    "Independent section trace. Toggle Construction only to include or exclude it.":
        "独立した断面トレースです。「補助線のみ」で出力に含めるかを切り替えます。",
    "Change the corner size under Modify geometry. Parent dimensions use the original intersection.":
        "「形状を修正」でコーナーのサイズを変更します。親の寸法には元の交点が使われます。",
    "Pick the next end or type a value. F6 changes inputs. Snap to the start to close. Esc ends the chain.":
        "次の終点を指定するか、値を入力します。F6 で入力を切り替え、始点にスナップして閉じ、Esc で連続作成を終了します。",
    "Pick the next line end. Right-click or A switches line and arc. Esc ends the profile.":
        "次の直線の終点を指定します。右クリックまたは A で直線と円弧を切り替え、Esc で終了します。",
    "Pick the next arc end. Right-click or A switches line and arc. Esc ends the profile.":
        "次の円弧の終点を指定します。右クリックまたは A で直線と円弧を切り替え、Esc で終了します。",
    "Chain curves off.": "曲線の連続作成をオフにしました。",
    "Chain curves on · pick consecutive endpoints.": "曲線の連続作成をオンにしました。終点を順に指定してください。",
    "Pick a visible curve near the portion to edit.": "編集する部分の近くで表示中の曲線を選択してください。",
    "Pick boundaries to include or remove. Middle click returns to curve editing.":
        "追加または削除する境界を選択します。中ボタンで曲線編集に戻ります。",
    "Undo trim": "トリムを元に戻す",
    "Undo extend": "延長を元に戻す",
    "Extend boundaries": "境界を延長",
    "Fully defined": "完全拘束",
    "Sketch points": "スケッチ点",
    "Shared": "共有",
    "Select from List": "リストから選択",
    "Display Style": "表示スタイル",
    "Rotate": "回転",
    "Refresh": "更新",

    # Arc, circle and rectangle construction methods.
    "Three points · start, end, on arc": "3点 · 始点、終点、円弧上の点",
    "Three points · start, through, end": "3点 · 始点、通過点、終点",
    "Center and endpoints · CCW": "中心と両端点 · 反時計回り",
    "Center and endpoints · CW": "中心と両端点 · 時計回り",
    "Two endpoints and radius": "両端点と半径",
    "Tangent to previous line": "直前の直線に接する円弧",
    "Center and diameter or radius": "中心と直径または半径",
    "Three points on the circle": "円周上の3点",
    "Opposite corners": "対角の2点",
    "Center and corner": "中心とコーナー",
    "Angled · three points": "傾斜長方形 · 3点",
    "Center · CCW": "中心 · 反時計回り",
    "Center · CW": "中心 · 時計回り",
    "Through second": "2点目を通過",
    "Ends + radius": "両端点と半径",
    "Center + size": "中心とサイズ",
    "Two corners": "対角の2点",
    "From center": "中心から",
    "Choose how to construct the curve. Changing method resets picks.":
        "作成方法を選択します。方法を変えると選択した点がリセットされます。",
    "Choose three distinct points on the circle.": "円周上の異なる3点を選択してください。",
    "Choose two distinct arc points.": "円弧上の異なる2点を選択してください。",
    "Select three distinct, non-collinear points": "同一直線上にない異なる3点を選択してください",
    "Add an arc directly after a line for tangent continuation": "接線方向に続けるには、直線の直後に円弧を追加してください",
    "Choose a different arc end direction": "円弧の終点に別の方向を指定してください",
    "The plane is edge-on. Click Look at plane before drawing.": "平面が横を向いています。作図前に平面に正対してください。",

    # On-canvas dimensional entry.
    "Place": "配置",
    "Done": "完了",
    "Repeat": "繰り返し",
    "Locked": "ロック中",
    "Expression": "式",
    "Value or expression": "値または式",
    "Type to lock": "入力して固定",
    "Press Enter to place this point": "Enter で点を配置します",
    "Press Enter to accept or click in the view to place the label":
        "Enter で確定するか、ビュー内でクリックしてラベルを配置します",
    "Lock this value at the cursor or release it": "カーソル位置の値を固定または解除します",
    "Switch input mode with F6. Only the displayed locks drive this point.":
        "F6 で入力モードを切り替えます。表示中の固定値だけがこの点に適用されます。",
    "Reuse the locked sizes on the next line in this chain. Names stay linked.":
        "固定した寸法を次の直線でも使います。変数名のリンクは保持されます。",
    "Move the cursor to choose a position or enter all the values.":
        "カーソルを移動して位置を指定するか、すべての値を入力します。",
    "Type a value or expression. Tab advances, Enter places, Esc unlocks.":
        "値または式を入力します。Tab で次の欄に移り、Enter で配置し、Esc で固定を解除します。",
    "Edit the value. Enter applies it, Esc restores it.": "値を編集し、Enter で適用するか Esc で元に戻します。",
    "Enter a value or expression.": "値または式を入力してください。",
    "Enter accepts, Esc restores. Up and Down step simple values. Shift ×10, Ctrl ×0.1.":
        "Enter で確定し、Esc で元に戻します。上下キーで数値を増減します。Shift で10倍、Ctrl で0.1倍です。",
    "Measured reference. Edit the driving geometry to change this value.":
        "参照寸法です。この値を変更するには元の形状を編集してください。",
    "Drag this label to move the dimension": "ラベルをドラッグして寸法を移動します",
    "Pick geometry": "形状を選択",
    "Next pick": "次の選択",
    "Draw geometry first": "先に形状を描いてください",
    "Pick a curve, a side or two points. Select a second line for an angle.":
        "曲線、辺、または2点を選択します。角度には2本目の直線を選択してください。",
    "Pick compatible geometry for the selected dimension.": "選んだ寸法に対応する形状を選択してください。",
    "Place the current point or use Back before dimensioning.": "寸法を付ける前に点を配置するか、「戻る」を選択してください。",
    "F6 cycles the dimension types available for the selected geometry.":
        "F6 で選択した形状に使用できる寸法の種類を切り替えます。",
    "Length ∠": "長さ ∠",
    "Start XY": "始点 XY",
    "End XY": "終点 XY",
    "Point XY": "点 XY",
    "End angle": "終了角度",
    "Sweep angle": "中心角",
    "Major arc": "優弧",
    "Minor arc": "劣弧",
    "Major radius": "長半径",
    "Minor radius": "短半径",

    # Constraints, ordered selection, links and continuity.
    "Automatic selection progression": "次の入力に自動で進む",
    "Select the next input and create the constraint after the last pick. "
    "Clear to choose Pick for each input, then Add.":
        "順に選択し、最後の選択後に拘束を作成します。オフの場合は各入力の「選択」を押し、最後に「追加」を押します。",
    "New relation or dimension": "新しい拘束または寸法",
    "Manage constraints…": "拘束を管理…",
    "References": "参照",
    "Issues": "問題",
    "Relations": "拘束",
    "Choose a constraint or dimension to inspect or edit.": "確認または編集する拘束や寸法を選択してください。",
    "Finish the current picks or discard them before constraining.":
        "拘束を追加する前に、現在の選択を完了するか破棄してください。",
    "Choose Add to create the constraint.": "「追加」を選択して拘束を作成します。",
    "Pick a compatible reference": "対応する参照を選択してください",
    "Pick a compatible reference or choose one in the panel.": "対応する参照をビューまたはパネルで選択してください。",
    "Pick a constraint reference or press Esc to stop selecting.": "拘束の参照を選択します。Esc で選択を終了します。",
    "Pick a different reference for the next constraint input.": "次の拘束入力には異なる参照を選択してください。",
    "Type a dimension and press Enter, or choose Reference and Add.":
        "寸法を入力して Enter を押すか、「参照」を選び「追加」を押します。",
    "Measure without driving the geometry": "形状を変更せずに測定します",
    "Collinear": "同一直線上",
    "Angle from X or line": "X軸または直線からの角度",
    "From sketch X": "スケッチのX軸から",
    "Signed X distance": "符号付きX距離",
    "Signed Y distance": "符号付きY距離",
    "Signed normal distance": "符号付き垂直距離",
    "Equal length or radius": "長さまたは半径を等しく",
    "Fix position": "位置を固定",
    "Internal tangency": "内接",
    "Smooth join": "滑らかな接続",
    "Match curvature": "曲率を一致",
    "Match curvature rate": "曲率変化率を一致",
    "Curvature rate": "曲率変化率",
    "Section trace": "断面トレース",
    "A closed spline has no free ends. Use Free at both ends or End open.":
        "閉じたスプラインには端点がありません。両端を「自由」にするか、「開いて終了」を選択してください。",
    "Reference only": "参照のみ",
    "Pick source": "元の形状を選択",
    "Project": "投影",
    "Detach from source": "元の形状とのリンクを解除",
    "Replace selected reference": "選択した参照を置換",
    "Missing source": "参照元がありません",
    "Exclude this curve from the finished section": "完成した断面からこの曲線を除外します",

    # Studio Spline.
    "Add Point Here": "ここに点を追加",
    "Add Points in View": "ビュー内で点を追加",
    "Start Condition": "始点条件",
    "End Condition": "終点条件",
    "Start direction": "始点の方向",
    "End direction": "終点の方向",
    "Start curve": "始点側の曲線",
    "End curve": "終点側の曲線",
    "Pick start edge": "始点側のエッジを選択",
    "Pick end edge": "終点側のエッジを選択",
    "Reverse start tangent": "始点の接線を反転",
    "Reverse end tangent": "終点の接線を反転",
    "Weight": "重み",
    "Connect to": "接続先",
    "Scale": "スケール",
    "Choose an axis": "軸を選択",
    "Select Support": "支持曲線を選択",
    "Select curve or edge": "曲線またはエッジを選択",
    "Move selected row up": "選択行を上へ移動",
    "Move selected row down": "選択行を下へ移動",
    "Enter 0 for automatic degree or 1 through 12.": "自動次数には 0、指定する場合は 1～12 を入力してください。",
    "Free or axis direction. G0 matches position, G1 adds tangency, G2 adds curvature and G3 adds its rate of change.":
        "自由または軸方向です。G0 は位置、G1 は接線、G2 は曲率、G3 は曲率変化率まで一致させます。",
    "Click in the view or link a datum to add the first point.":
        "ビュー内でクリックするか、データムをリンクして最初の点を追加します。",
    "Click in the view or link a datum to add the next point.":
        "ビュー内でクリックするか、データムをリンクして次の点を追加します。",
    "Point added. Click again to add more or drag a point.": "点を追加しました。クリックして点を追加するか、点をドラッグします。",
    "Click to append points. Toggle Add in view again to finish placing.":
        "クリックで点を追加します。「ビュー内で追加」をもう一度押すと配置が終了します。",
    "Drag a point or edit the coordinates in the table.": "点をドラッグするか、表で座標を編集してください。",
    "Choose a point datum first.": "先にデータム点を選択してください。",
    "Pick near the desired end of an open curve or edge.": "開いた曲線またはエッジの目的の端点付近を選択してください。",
    "Pick near the desired end of a curve or edge.": "曲線またはエッジの目的の端点付近を選択してください。",
    "Select an open curve for the end connection": "端点の接続先に開いた曲線を選択してください",
    "Double-click a coordinate or weight. A linked point follows its datum.":
        "座標または重みをダブルクリックします。リンクした点はデータムに追従します。",
    "Click a row or drag a numbered point. Squares follow references. Double-click a cell for a coordinate or expression.":
        "行を選択するか、番号付きの点をドラッグします。四角の点は参照に追従します。セルのダブルクリックで座標や式を入力できます。",
    "Select a start or end condition to match a curve. Scale adjusts tangent strength.":
        "曲線に合わせる始点条件または終点条件を選び、スケールで接線の強さを調整します。",
    "Weights pull the curve toward each pole. A periodic definition joins the first and last spans.":
        "重みを増やすと曲線が制御点に近づきます。周期を選択すると最初と最後の区間がつながります。",
    "Overlapping points. Select the intended row first.": "点が重なっています。先に対象の行を選択してください。",
    "Finish the coordinates before inserting a point.": "座標の入力を完了してから点を挿入してください。",
    "Controlled by a datum or end condition": "データムまたは端点条件によって制御されます",
    "This row follows a datum or adjoining curve. Edit its parent or release the link.":
        "この行はデータムまたは隣接曲線に追従します。親を編集するかリンクを解除してください。",
    "Edit the coordinate formula in the table to preserve its link.": "リンクを保つには表で座標の式を編集してください。",

    # Composite Curve and the shared selection-intent menu.
    "Remove Last Pick": "最後の選択を解除",
    "Clear Path": "パスをクリア",
    "Reverse Chain Direction": "チェーン方向を反転",
    "Max gap": "最大ギャップ",
    "Group": "グループ",
    "Perimeter": "外周",
    "Select one or more curves or edges": "曲線またはエッジを1つ以上選択してください",
    "Pick a curve or edge. Shift-click removes a selected segment.":
        "曲線またはエッジを選択します。Shift＋クリックで選択済みのセグメントを解除します。",
    "Pick the supporting face in the graphics window.": "グラフィックスウィンドウで支持面を選択してください。",
    "Pick the end curve. Reverse changes the direction.": "終端の曲線を選択します。「反転」で方向を変更します。",
    "Pick the start curve or edge.": "開始する曲線またはエッジを選択してください。",
    "Select a feature group or one of its curves.": "フィーチャグループまたはその中の曲線を選択してください。",
    "Pick a curve feature or a sketch with one connected path.": "曲線フィーチャまたは連続するパスが1本あるスケッチを選択してください。",
    "Pick a free boundary edge of a sheet.": "シートの自由境界エッジを選択してください。",
    "Current chaining options apply to the next pick. Shift-click removes one segment.":
        "次の選択に現在のチェーン設定を適用します。Shift＋クリックで1区間を解除します。",
    "Review the composite curve. Choose Select Input to change the path.":
        "複合曲線を確認します。パスを変更するには「入力を選択」を押してください。",
    "Reorder segments with the arrows. Bridge gaps inserts straight segments up to the gap limit. Join preserves corners.":
        "矢印で区間を並べ替えます。ギャップの補間では許容範囲内の隙間を直線でつなぎます。結合ではコーナーを保持します。",
    "Choose Select Input before adding geometry": "形状を追加する前に「入力を選択」を押してください",
    "Choose a group containing earlier curve features": "先に作成した曲線フィーチャを含むグループを選択してください",
    "Choose a start curve and an end curve": "開始曲線と終了曲線を選択してください",
    "Choose an earlier curve or edge in the Work Part": "作業パート内で先に作成した曲線またはエッジを選択してください",
    "Choose one selected segment or remove its row": "選択済みの区間を1つ選ぶか、その行を削除してください",
    "The selection already matches this path": "すでに現在のパスと同じ選択です",
    "This feature has no usable curve": "このフィーチャには使用可能な曲線がありません",
    "This edge is already in the path": "このエッジはすでにパスに含まれています",
}

# Short captions recur in the live input strip and Rapid Dimension.
_SIZE = {
    "End X": "終点 X", "End Y": "終点 Y", "Major": "長半径", "Minor": "短半径",
    "Width": "幅", "Height": "高さ", "Length": "長さ", "Distance": "距離",
    "Diameter": "直径", "Radius": "半径", "Normal": "法線",
}
_ANGLE = {"Angle": "角度", "Rotation": "回転角", "Start": "開始角", "End": "終了角", "Sweep": "中心角"}
for _name, _ja in {**_SIZE, **_ANGLE}.items():
    for _unit in (("°",) if _name in _ANGLE else ("mm", "in")):
        for _lock in ("", "● "):
            SKETCH[f"{_lock}{_name} {_unit}"] = f"{_lock}{_ja} {_unit}"
for _example in ("Tilt = 30 deg", "Width = 25 mm"):
    SKETCH[f"Type a value, formula or {_example}. Right-click to insert a name."] = (
        f"値、式、または {_example} のような定義を入力します。右クリックで変数名を挿入できます。"
    )
for _end, _ja in (("Start", "始点"), ("End", "終点")):
    SKETCH[f"{_end} continuity. Pick a unique endpoint on an existing open curve, "
           "or choose Free to draw independently."] = (
        f"{_ja}の連続性です。既存の開いた曲線で端点を1つ選ぶか、「自由」で独立して作図します。"
    )
    SKETCH[f"Pick a unique existing endpoint for the spline {_end.lower()}, "
           "or choose Free and select named references in Constraints."] = (
        f"スプラインの{_ja}に使う既存の端点を1つ選ぶか、「自由」にして「拘束」で参照を指定してください。"
    )

# Enumerate the permitted choices for ordered constraint picks.
_ROLES = {
    "segment": "線分", "point": "点", "curve": "曲線", "element or point": "要素または点",
    "segment or round": "線分または円形要素", "circular": "円または円弧",
    "segment or circular": "線分、円または円弧", "end": "端点", "arc": "円弧",
    "round": "円形要素", "width": "幅", "height": "高さ",
}
for _slot in "ABC":
    SKETCH[f"Choose Pick for {_slot} or select from its list."] = (
        f"{_slot} の「選択」を押すか、リストから選んでください。"
    )
    for _role, _ja in _ROLES.items():
        SKETCH[f"Pick {_slot} ({_role})."] = f"{_slot}（{_ja}）を選択してください。"

_EDIT = "Drag points or double-click geometry to dimension it. Use Add geometry to continue."
SKETCH[_EDIT] = "点をドラッグして移動し、形状をダブルクリックして寸法を設定します。「形状を追加」で作図を続けます。"
SKETCH[_EDIT + " Numeric fields below are starting values. Dimensions drive the solved result."] = (
    SKETCH[_EDIT] + " 下の数値は初期値です。計算結果は寸法で決まります。"
)
_PLACE = "Type a value or expression. Enter accepts, or click in empty space to place the label."
SKETCH[_PLACE] = "値または式を入力します。Enter で確定するか、空白をクリックしてラベルを配置します。"
SKETCH[_PLACE + " F6 changes dimension type."] = SKETCH[_PLACE] + " F6 で寸法の種類を変更します。"

_PICKS = {
    "Start point": "始点", "End point": "終点", "First corner": "最初のコーナー",
    "Opposite corner": "対角のコーナー", "Center": "中心", "Corner": "コーナー",
    "Next corner": "次のコーナー", "Point on opposite side": "反対側の辺上の点",
    "Point on the circle": "円周上の点", "First point": "1点目", "Second point": "2点目",
    "Third point on the circle": "円周上の3点目", "End direction": "終点の方向",
    "Point on the arc or radius": "円弧上の点または半径", "Through point": "通過点",
    "Radius and side of the chord": "半径と弦に対する側", "Arc endpoint": "円弧の終点",
    "First cap center": "最初の端部の中心", "Second cap center": "次の端部の中心",
    "Point on slot side": "スロット側面上の点", "Vertex": "頂点", "Position": "位置",
    "Major axis endpoint": "長軸の端点", "Point at minor radius": "短半径を決める点",
    "Intersection of tangent lines": "接線の交点",
}
_PICK = ". Pick or type a value. Tab advances, Enter places the point."
_PICK_JA = "を指定するか、値を入力します。Tab で次の欄に移り、Enter で点を配置します。"
_INPUT_HINTS = {"": "", " F6 changes input mode.": " F6 で入力モードを変更します。"}
_MARK = " Cross a circular marker to switch the third pick."
for _name, _ja in _PICKS.items():
    for _mode, _hint in _INPUT_HINTS.items():
        for _marker in ("", _MARK):
            SKETCH[_name + _PICK + _mode + _marker] = (
                _ja + _PICK_JA + _hint
                + (" 丸いマーカーを横切ると3点目の指定方法が変わります。" if _marker else "")
            )

_ELEMENTS = {
    "Line": "直線", "Rectangle": "長方形", "Arc": "円弧", "Circle": "円", "Polyline": "ポリライン",
    "Polygon": "多角形", "Slot": "スロット", "Point": "点", "Ellipse": "楕円", "Conic": "円錐曲線",
    "Spline": "スプライン", "Spline by poles": "制御点によるスプライン", "Section trace": "断面トレース",
}
_NUMBERS = {"edge": "エッジ", "pole": "制御点", "input": "入力", "DOF": "自由度"}


def sketch_phrase(text):
    """Translate complete UI prompts with numbers, never arbitrary point names."""
    if text.startswith(("Point ", "Pole ")):
        label, prompt, mode = text.partition(_PICK)
        if not prompt or mode not in _INPUT_HINTS:
            return None
        if match := re.fullmatch(r"(Point|Pole) ([1-9][0-9]*)", label):
            name = "点" if match[1] == "Point" else "制御点"
            return f"{name} {match[2]}{_PICK_JA}{_INPUT_HINTS[mode]}"
    elif text.startswith(("Edit ", "Remove ", "Release ")):
        if match := re.fullmatch(r"(Edit|Remove|Release) Point ([1-9][0-9]*)", text):
            verb = {"Edit": "編集", "Remove": "削除", "Release": "リンク解除"}[match[1]]
            return f"点 {match[2]} を{verb}"
        if match := re.fullmatch(r"Edit ([A-Za-z ]+) ([1-9][0-9]*)…", text):
            if match[1] in _ELEMENTS:
                return f"{_ELEMENTS[match[1]]} {match[2]} を編集…"
        if match := re.fullmatch(r"Release R([1-9][0-9]*)", text):
            return f"R{match[1]} を解除"
    elif text.startswith("Inputs "):
        # "Open" describes curve topology here. Elsewhere it opens a document.
        if match := re.fullmatch(
            r"Inputs ([0-9]+) · Edges ([0-9]+) · (Open|Closed)( · [0-9.eE+-]+ (?:mm|in))?", text
        ):
            state = "開いた曲線" if match[3] == "Open" else "閉じた曲線"
            return f"入力 {match[1]} · エッジ {match[2]} · {state}{match[4] or ''}"
    elif text.startswith("Degree "):
        if match := re.fullmatch(r"Degree ([0-9]+)", text):
            return "次数 " + match[1]
    elif text.startswith("D"):
        if match := re.fullmatch(r"(D[1-9][0-9]*) ([A-Za-z]+ (?:mm|in|°))", text):
            if match[2] in SKETCH:
                return f"{match[1]} {SKETCH[match[2]]}"
    elif text[:1].isdigit():
        if match := re.fullmatch(r"([0-9]+) (edges?|poles?|inputs?|DOF)", text):
            return _NUMBERS[match[2].removesuffix("s")] + " " + match[1]
    return None
