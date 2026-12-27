"""Shortcuts bind to the picked object and the model revision that opened the menu."""

from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QAbstractButton, QMenu
from ui.viewport.visibility import selection
from core.features import reference_type
from .ribbon import dark_icons, route_icon


def viewport_target(w,point,*,at_pointer=True):
    # A context gesture must never submit a pick to a running feature.
    # Preserve the selected subobject when the pointer is on the same body.
    target = w.view.selected
    hit = next((h for h in w.view.candidates(point) if w.selection.accepts(h)),"")
    if not hit and at_pointer:
        return ""
    result = hit if hit and hit.partition(":")[0]!=target.partition(":")[0] else target
    component = result.partition("@")[0]
    return component if component in w.assembly_records else result


def previous_reference(editor):
    """Use the command's real reference controls, leaving all acquired values intact."""
    from ui.parameters.reference_steps import ReferenceStep
    steps = getattr(editor,"steps",None)
    if not isinstance(steps,dict):
        return None
    active = getattr(editor,"active","")
    previous = None
    for key,step in steps.items():
        if key==active:
            return previous
        if isinstance(step,ReferenceStep) and step.isVisibleTo(editor) and step.pick.isEnabled():
            previous = step
    return previous if not active else None


def open_context(w,pos,graphics,*,at_pointer=True):
    from ui.window import NAMES
    from ui.commands.assembly.drive_pick import choices as dimension_choices

    menu = w.popup = QMenu(w)
    editor = w.editor
    point = QPointF(w.view.mapFromGlobal(pos))
    placement = getattr(editor, "setup", None) if getattr(editor, "kind", "") == "sketch" else None
    epoch = w.doc.owner,w.doc.work,w.doc.revision,editor
    target = viewport_target(w,point,at_pointer=at_pointer) if graphics and not editor else w.view.selected
    targets = selection(w,target)
    dark = dark_icons(w)

    def invoke(callback, bind):
        if (epoch != (w.doc.owner,w.doc.work,w.doc.revision,w.editor)
                or placement is not None and placement is not editor.setup):
            w.prompt.setText("The model changed. Open the shortcut menu again.")
            return
        if bind and target!=w.view.selected:
            w.select(target)
            if w.view.selected!=target:
                w.prompt.setText("Select the object again.")
                return
        callback()

    def action(key, title=None, callback=None, *, bind=True, parent=menu, art=None):
        apply = callback if callback is not None else lambda:w.command(key)
        item = parent.addAction(route_icon(art or key, dark), title or NAMES[key])
        item.setData(key)
        item.triggered.connect(lambda:invoke(apply,bind))
        return item

    if graphics:
        if editor and hasattr(editor,"curve_context"):
            editor.curve_context(menu,point)
        if getattr(editor,"kind",None)=="sketch" and placement is None:
            from ui.sketch_tools.menus import sketch_context_menu
            sketch_context_menu(w,menu,pos)
        elif editor:
            from ui.selection.shortcut import add_selection_actions
            add_selection_actions(w, menu)
            action("confirm","OK",bind=False).setEnabled(editor.ok.isEnabled())
            apply = getattr(editor,"apply",None)
            if isinstance(apply,QAbstractButton) and apply.isVisibleTo(editor):
                action("apply","Apply",apply.click,bind=False).setEnabled(apply.isEnabled())
            step = previous_reference(editor)
            if step is not None:
                action("prior_view","Back",step.arm_row,bind=False,art="back_input")
            action("cancel","Cancel",bind=False)
            menu.addSeparator()
        w.selection.at_cursor(menu,point)
        if not target or editor:
            action("visibility","Refresh",w.view.update,bind=False,art="refresh")
        action("fit",bind=False)
        if not target and not editor:
            action("fit","Fit All",bind=False,art="fit_all")
        if targets and not editor:
            action("fit","Fit View to Selection",lambda:w.navigation.fit_selection(targets),bind=False,art="fit_selection")
        view = menu.addMenu(route_icon("view_menu", dark),"View")
        navigation = menu if not target or editor else view
        for key,title in (("zoom_view","Zoom"), ("pan_view","Pan"), ("rotate_view","Rotate")):
            item = action(key,title,bind=False,parent=navigation)
            if key=="rotate_view":
                item.setEnabled(not w.navigation.lock_rotations)
        locked = action("rotate_view","Lock Rotations",w.navigation.toggle_rotation_lock,bind=False,parent=view,
                        art="lock_rotations")
        locked.setCheckable(True)
        locked.setChecked(w.navigation.lock_rotations)
        w.navigation.rotation.menu(navigation)
        w.view_menu(menu.addMenu(route_icon("standard", dark),"Orient View"),"standard")
        w.view_menu(menu.addMenu(route_icon("visibility", dark),"Display Style"),"visibility")
        for key,title in (("window_zoom","Zoom Window"), ("prior_view","Previous View"),
                          ("full_screen","Full Screen"), ("show_hide","Show and Hide")):
            item = action(key,title,bind=False,parent=view)
            if key=="full_screen":
                item.setCheckable(True)
                item.setChecked(w.full_screen)
            elif key=="prior_view":
                previous = w.navigation.previous
                item.setEnabled(bool(previous and previous[:2]==w.navigation.snapshot()[:2]))
        action("selection_sets","Selection Filters",lambda:w.resources.show_page("selection"),bind=False,
               art="select_filters")
        menu.addSeparator()

    if editor:
        if not graphics:
            action("cancel","Cancel",bind=False)
        menu.popup(pos)
        return

    if target:
        selected = target.partition(":")[0]
        path = selected.partition("@")[0]
        component = path in w.assembly_records
        record = w.assembly_records[path] if component else w.records.get(selected,{})
        title = w.occ_items[path].text(0) if component else w.title_for(target)
        menu.addSection(title)
        if target==w.view.selected:
            for text,key in dimension_choices(w):
                action(key,text)
        suppressed = bool(record.get("suppressed"))
        suppress = "Unsuppress" if suppressed else "Suppress"
        suppression_icon = "unsuppress" if suppressed else "suppress"
        visible = True
        if component:
            action("show_component_constraints",callback=lambda:w.component_constraints(path),bind=False)
            if path in w.doc.model.world:
                action("work_part")
                action("make_displayed")
                if w.displays:
                    action("display_back")
            owner = path.rpartition("/")[0]
            if owner!=w.doc.work:
                action("parent_part","Make Parent Work Part",lambda:w.switch_work(owner),bind=False)
            else:
                if not suppressed:
                    for key in ("move_component","constraint","related_constraints","fix","freedom"):
                        action(key)
                action("rename")
                action("suppress",suppress,art=suppression_icon)
                more = menu.addMenu(route_icon("add_component", dark),"Component")
                for key in ("load_component","unload_component","reparent","reuse_constraints",
                            "seat_components","mirror_component","component_pattern","edit_pattern",
                            "make_unique","replace_component","suppression_rule","remove"):
                    action(key,parent=more)
        elif "moving" in record:
            visible = False
            action("edit")
            action("rename")
            action("related_constraints")
            action("constraint","Constraint Navigator",w.resources.constraints.show_all,bind=False,
                   art="navigator_constraints")
            action("suppress",suppress,art=suppression_icon)
            action("remove")
        elif selected in w.doc.model.annotations:
            for key in ("edit","manage_annotations","check_annotations"):
                action(key)
        elif record:
            group = "members" in record
            feature = selected in w.part_nav.history
            if record.get("op")=="sketch":
                action("sketch","Edit Sketch",lambda:w.activation(selected))
                action("edit/rollback","Edit With Rollback")
            elif feature and not suppressed:
                from ui.viewport.section_display import sketch_parents
                sources = sketch_parents(w,selected)
                if sources:
                    action("sketch","Show Sketch" if len(sources)==1 else "Show Sketches",
                           lambda:w.visibility("show",targets=sources),bind=False,art="show_sketch")
            action("edit")
            if feature or group:
                action("dimension")
            action("rename")
            action("suppress",suppress,art=suppression_icon).setEnabled("before_rollback" not in record)
            if feature:
                action("rollback","Make Current Feature",lambda:w.part_nav.make_current(selected)).setEnabled(
                    selected!=w.part_nav.current)
                action("rollforward").setEnabled(w.part_nav.current!=w.part_nav.history[-1])
            if feature or group:
                action("group")
                if group or any(selected in members for members in w.view.feature_groups.values()):
                    action("ungroup")
                action("properties")
                more = menu.addMenu(route_icon("edit", dark),"Feature")
                for key in (("earlier","later","pattern","body_pattern","reference_sets") if group else
                            ("earlier","later","renew_feature","construction")):
                    action(key,parent=more)
                if selected in w.doc.active.shapes:
                    for key in ("extrude","revolve","hole","fillet","inspect_body","geometry_plane",
                                "geometry_axis","geometry_point","geometry_csys"):
                        action(key,parent=more)
            action("remove")
        else:
            owner = target.partition(".")[0]
            if owner in w.doc.local_nodes:
                for key in ("edit","dimension","rename","group","translate","rotate"):
                    action(key)
                if w.doc.nodes[owner]["kind"]=="plane":
                    action("resize")
                if w.doc.nodes[owner]["kind"] in ("csys","plane"):
                    action("grid")
            for key in ("orient","align"):
                action(key)
            if reference_type(w.doc.reference_nodes,target)=="plane":
                action("offsetplane")
                action("angled","Rotate new plane about axis")
        if visible and not suppressed:
            if record.get("op")=="sketch" and len(targets)==1:
                from ui.viewport.section_display import hidden
                is_hidden = hidden(w,selected)
                action("visibility","Show" if is_hidden else "Hide",
                       lambda:w.visibility("toggle",targets=(selected,)),bind=False,
                       art="show_selected" if is_hidden else "hide_selected")
            else:
                action("visibility","Show / hide",lambda:w.visibility("toggle",targets=targets),bind=False)
            if len(targets)==1:
                action("visibility","Isolate",lambda:w.visibility("isolate"),art="isolate")
            else:
                action("show_hide","Hide Selected",lambda:w.visibility("hide",targets=targets),bind=False,art="hide_selected")
                action("show_hide","Show Selected",lambda:w.visibility("show",targets=targets),bind=False,art="show_selected")
    elif not graphics:
        for key in ("navigator_part","navigator_assembly","navigator_constraints"):
            action(key,{"navigator_part":"Part Navigator","navigator_assembly":"Assembly Navigator",
                        "navigator_constraints":"Constraint Navigator"}[key],bind=False)
    if w.view.isolation:
        action("visibility","End isolate",lambda:w.visibility("restore"),bind=False,art="end_isolate")
    if w.view.hidden or w.view.hidden_layers or w.view.isolation:
        action("visibility","Show All",lambda:w.visibility("all"),bind=False,art="show_all")
    if graphics:
        menu.addSeparator()
        parent = menu.addMenu(route_icon("sketch", dark),"Create") if target else menu
        for key in ("sketch","extrude","revolve","csys","plane","axis","point"):
            action(key,parent=parent)
        action("measure")
        if w.view.selected:
            action("selection_sets","Clear Selection",w.selection.deselect,bind=False,art="deselect_all")
        action("undo",bind=False).setEnabled(w.doc.depth>0)
    menu.popup(pos)
