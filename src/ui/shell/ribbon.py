"""Functional command groups in one workspace. Resizing only changes presentation."""
from dataclasses import dataclass

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QFontMetrics, QIcon
from PySide6.QtWidgets import QFrame, QLabel, QMenu, QToolButton, QSizePolicy

from ui.catalog import CATEGORIES
from ui.style import icon

# A heading, primary buttons, three-row stacks, and optional More subgroups.
# Additional catalog entries are retained by sections(). No duplicate dispatchers.
CONSTRUCTION = ("Construction", "sketch plane", "axis csys point")
BASE = (
    "Base", "extrude revolve hole boolean fillet", "trim chamfer shell draft_body pattern mirror",
    ("Copy", "extract_geometry move_body body_pattern geometry_pattern isolate_geometry"),
    ("Design Feature", "block cylinder cone sphere rib groove emboss pocket slot_cut boss"),
    ("Detail", "face_blend threaded_hole thread thin_extrude split divide_face"),
    ("Sweep", "sweep tube"),
)
SYNCHRONOUS = ("Synchronous Modeling", "move_face delete_face", "replace_face offset_region resize_blend",
               ("Resize", "resize_hole"))
EDIT = ("Edit", "", "edit dimension rename", ("Update", "renew_feature update_model delete_body"))
ORGANIZE = ("Organize", "", "group expressions measure")
COMPONENTS = ("Components", "add_component", "move_component mirror_component")
VIEW = ("View", "", "fit standard visibility")
MAIN = {
    "Render": 3,
    "Home": 2, "Modeling": 2, "Curve": 4, "Surface": 3, "Assembly": 3, "Sketch": 4,
    "Sheet Metal": 2, "Analysis": 2, "Direct Edit": 2, "Tools": 2, "View": 2, "PMI": 1,
}

ORDER = {
    "Home": (CONSTRUCTION, BASE, SYNCHRONOUS, ORGANIZE, EDIT,
             ("Feature Replay", "replay_history", ""), COMPONENTS, VIEW, ("WCS", "", "wcs align reset")),
    "Modeling": (CONSTRUCTION, BASE, SYNCHRONOUS, ORGANIZE, EDIT, ("Feature Replay", "replay_history", "")),
    "Curve": (
        CONSTRUCTION,
        ("Base", "point_set curve_line curve_arc studio_spline text_curve", "curve_circle ellipse curve_point"),
        ("Advanced", "curve_on_surface helix", "",
            ("Advanced", "conic law_curve spine_curve fit_curve")),
        ("Derived", "project_curve intersection_curve", "shadow_curve offset_curve offset_in_face bridge composite",
            ("Blend", "blend_curve surface_fillet_curve"),
            ("From Curve", "combined_projection wrap_curve"),
            ("From Body", "iso_curve isocline_curve section_curve virtual_curve revolve_outline extract_edge"),
            ("Copy", "mirror_curve"), ("Offset", "offset_3d scale_curve")),
        ("Edit", "trim_curve arc_length", "extend_curve reverse_curve rebuild_spline",
            ("Smooth", "smooth_chain")),
        ("Non-associative", "parabola hyperbola divide_curve", "",
            ("Shape", "shape_template"), ("Smooth", "smooth_spline simplify_curve optimize_curve")),
        ("Sketch Curves", "line", "rectangle arc circle", ("More Curves", "slot polyline spline")),
    ),
    "Surface": (
        CONSTRUCTION,
        ("Base", "extrude swept through_curves curve_mesh",
            "fillet face_blend offset_surface thicken studio_surface law_extension sweep tube revolve",
            ("Sweep", "styled_sweep variational_sweep section_surface swept_volume"),
            ("Mesh", "ruled"),
            ("Blend", "advanced_face_blend styled_blend bridge_surface blend_corner styled_corner"),
            ("Fill", "through_points fill bounded_plane patch_openings ribbon_surface"),
            ("Fit", "rapid_surface point_cloud fit_surface reverse_engineering"),
            ("Offset", "variable_offset_surface variable_offset_face"),
            ("Flange", "extend_surface surface_flange"),
            ("Midsurface", "mid_surface bisector_surface")),
        ("Combine", "combine_sheets trim_sheet", "extend_sheet trim_extend sew",
            ("Trim", "trim snip_surface untrim delete_edge"),
            ("Combine", "sheet_faces unsew quilt")),
        ("Edit", "surface_pole interactive_form", "match_edge edge_symmetry",
            ("Shape", "overcrown global_deform flatten_form heal_surface"),
            ("Direction", "reverse_surface change_uv"),
            ("Boundary", "enlarge_surface untrim_extend edit_boundary change_edge split_patches"),
            ("Smooth", "regularize_poles refit_face change_degree change_stiffness")),
        ("Realize Shape", "subdivision_shape", ""),
    ),
    "Assembly": (
        ("Base", "add_component", "replace_component remove_component subassembly"),
        ("Position", "move_component constraint", "assembly_align fix show_component_constraints arrangements",
            ("Constraints", "related_constraints reuse_constraints fit_constraint relation_settings seat_components")),
        ("Component", "component_pattern mirror_component", "edit_pattern make_unique reparent",
            ("Options", "suppression_rule reference_sets assign_reference_set find_component")),
        ("Context", "work_part", "display_part parent_part make_displayed",
            ("Display", "display_back load_component unload_component")),
        ("Interpart Links", "geometry_link", "interface_linker product_interface associations",
            ("Update", "relink synchronize load_links")),
        ("Simplify", "simplify_assembly", "wrapped_envelope exterior_representation component_outline"),
        ("Clearance", "clearance", "clearance_studies freedom"),
        ("Explosions", "exploded_view", ""), ("Sequence", "assembly_sequence", "placement_rule"),
    ),
    "Sketch": (
        ("Sketch", "finish_sketch", "cancel_sketch"),
        ("Curve", "sketch_profile line rectangle circle arc", "slot polyline spline"),
        ("Edit", "quick_trim", "quick_extend"),
        ("Profile", "sketch_point polygon", "sketch_ellipse pole_spline sketch_conic"),
        ("Constraints", "sketch_constraints", ""),
        ("Dimension", "rapid_dimension", ""), ("Display", "sketch_navigator", "sketch_axes sketch_grid"),
        ("View", "", "fit standard"),
    ),
    "Sheet Metal": (("Base", "sheet_tab sheet_flange sheet_bend", "sheet_cutout sheet_hem sheet_relief"),
                    ("Bend", "sheet_unbend flat_pattern", "sheet_rebend sheet_rip")),
    "Direct Edit": (SYNCHRONOUS, ("Resize", "resize_hole resize_slot", "resize_chamfer replace_blend resize_pattern")),
    "Analysis": (("Measure", "measure_geometry minimum_distance", "mass_properties measure"),
                 ("Inspect", "inspect_body section_analysis examine_geometry", "compare_bodies")),
    "View": (("Operation", "fit standard orient", "visibility snap_view grid"),
             ("Display", "show_hide named_views layers appearance", "lighting clip_section"),
             ("Resource Bar","","recent_history command_help")),
    "Render": (("Studio","render_studio",""),
               ("Materials and Lighting","lighting appearance materials",""),
               ("Scene","named_views capture_scene","visibility perspective orthographic")),
    "Tools": (("Organize", "expressions dimension", "edit rename group"),
              ("Exchange", "import_step export_step", "package_project import_package project_revisions")),
    "PMI": (("Annotation", "annotation_note annotation_dimension", "inspection_datum feature_control surface_finish"),),
}

@dataclass(frozen=True)
class Section:
    name: str
    primary: tuple
    stack: tuple
    more: tuple
    priority: bool

    @property
    def buttons(self):
        return self.primary + self.stack

    @property
    def commands(self):
        return self.buttons + tuple(key for _, values in self.more for key in values)


def sections(tab, catalog, names, hidden=()):
    """Place each command once, retaining new commands not explicitly positioned."""
    remaining = set(" ".join(catalog).split()).difference(hidden)

    def take(keys):
        found = tuple(k for k in keys.split() if k in remaining)
        remaining.difference_update(found)
        return found

    for i, (name, large, small, *more) in enumerate(ORDER.get(tab, ())):
        primary, stack = take(large), take(small)
        subgroups = tuple((title, ids) for title, keys in more if (ids := take(keys)))
        if primary or stack or subgroups:
            yield Section(name, primary, stack, subgroups, i < MAIN[tab])
    for row in catalog:
        tail = take(row)
        if tail:
            title = CATEGORIES.get(row.split()[0], names[tail[0]])
            yield Section(title, tail[:1], tail[1:4], ((title, tail[4:]),) if len(tail)>4 else (), False)


def paths(tabs, names):
    result = {}
    for tab, groups in tabs.items():
        for section in sections(tab, groups, names):
            for key in section.buttons:
                result.setdefault(key, []).append((tab, section.name))
            for label, keys in section.more:
                for key in keys:
                    result.setdefault(key, []).append((tab, section.name, "More", label))
    return result


def break_label(title, metrics):
    """Break long labels once, at the narrowest natural word boundary."""
    if metrics.horizontalAdvance(title) <= 56 or " " not in title:
        return title
    options = ((title[:i], title[i + 1:]) for i, c in enumerate(title) if c == " ")
    return "\n".join(min(options, key=lambda pair: max(map(metrics.horizontalAdvance, pair))))


SHORT = {"boolean": "Unite", "point": "Point", "curve_line": "Line", "curve_arc": "Arc",
         "curve_circle": "Circle", "constraint": "Assembly Constraints", "fix": "Fix",
         "move_component": "Move Component", "add_component": "Add Component",
         "standard": "Views", "sweep": "Sweep Along Guide", "draft_body": "Draft Body",
         "replay_history": "Replay", "sheet_tab": "Tab", "sheet_flange": "Flange",
         "sheet_bend": "Bend"}


def dark_icons(owner):
    return getattr(getattr(owner, "tabs", None), "dark", False)


def route_icon(route, dark=False):
    """Use the invoked method's symbol. Unrecognized methods stay blank."""
    kind, sep, option = route.partition("/")
    if not sep:
        return icon(route, dark)
    if kind == "constraint":
        from ..parameters.relation_art import ART, artwork
        return QIcon(artwork(option, dark)) if option in ART else QIcon()
    if kind == "extract_geometry":
        from ..selection.selection_art import filter_icon, rule_icon
        if option == "Edges":
            return filter_icon("edge", dark)
        return rule_icon(option, dark, family="extract")
    datum = kind.removeprefix("geometry_")
    if datum in ("csys", "plane", "axis", "point", "wcs"):
        from ..parameters.method_art import PLATES, GEOMETRY, artwork
        choices = GEOMETRY if datum != kind else PLATES[datum]
        return QIcon(artwork(datum, option, dark)) if option in choices else QIcon()
    return icon(route, dark)


def command_action(menu, owner, name, key):
    action = menu.addAction(route_icon(key, dark_icons(owner)), name)
    action.setData(key)
    action.triggered.connect(lambda checked=False: owner.command(key))
    return action


def constraint_menu(menu, owner):
    from assembly.solver import KINDS
    for name in ("Align", "Touch", "Distance", "Coaxial", "Angle", "Parallel", "Perpendicular"):
        command_action(menu, owner, name, "constraint/" + name)
    group = menu.addMenu(icon("constraint", dark_icons(owner)), "More Constraints")
    command_action(group, owner, "Align / Lock", "constraint/Align/Lock")
    joints=menu.addMenu(route_icon("constraint/Hinge", dark_icons(owner)), "Joints")
    listed = {action.data() for action in menu.actions()}
    for name in KINDS:
        if name in ("Hinge","Slide","Cylindrical","Ball","Planar"):
            label={"Slide":"Slider"}.get(name,name)+" Joint"
            command_action(joints,owner,label,"constraint/"+name)
        elif "constraint/"+name not in listed:
            command_action(group, owner, name, "constraint/" + name)


def build_menu(menu, owner, section, names, whole):
    if whole:
        for key in section.buttons:
            command_action(menu, owner, names[key], key)
            if key == "constraint":
                constraint_menu(menu.addMenu(icon(key, dark_icons(owner)), "Constraint Type"), owner)
    for title, keys in section.more:
        target = menu
        if len(section.more)>1 or len(keys)>5:
            target = menu.addMenu(icon(keys[0], dark_icons(owner)), title)
        for key in keys:
            command_action(target, owner, names[key], key)


class RibbonGroup(QFrame):
    """Present a group as tiles, compact icon stacks, a popup or overflow."""
    def __init__(self, owner, spec, names):
        super().__init__(owner.ribbon)
        self.setObjectName("ribbonGroup")
        self.setAccessibleName(spec.name)
        self.setFixedHeight(88)
        self.owner, self.spec = owner, spec
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.mode = None
        self.heading = QLabel(spec.name, self)
        self.heading.setObjectName("groupCaption")
        self.heading.setAlignment(Qt.AlignCenter)
        self.heading.setToolTip(spec.name)
        self.heading.ensurePolished()
        self.buttons = {}
        self.sizes = {}
        self.names = names
        for key in spec.commands:
            button = self.make_button(key)
            self.buttons[key] = owner.ribbon_buttons[key] = button
            button.hide()
            button.ensurePolished()
            fm = QFontMetrics(button.font())
            title = owner.tabs.caption(SHORT.get(key, names[key]))
            wrapped = break_label(title, fm)
            extra = 13 if button.popupMode() == QToolButton.MenuButtonPopup else 0
            self.sizes[key] = (max(47, max(map(fm.horizontalAdvance, wrapped.splitlines())) + 12 + extra),
                               fm.horizontalAdvance(title) + 35, wrapped)
        self.more = self.dropdown("More", owner.tabs.caption("More") + "\n▾", False)
        heading = owner.tabs.caption(spec.name)
        self.fold = self.dropdown(spec.name, break_label(heading, self.fontMetrics()), True)
        self.stacks = [spec.stack[i:i+3] for i in range(0, len(spec.stack), 3)]
        self.widths = [max(self.heading.fontMetrics().horizontalAdvance(heading) + 15,
                           self.arrange(n)) for n in range(3)]

    def make_button(self, key):
        owner = self.owner
        button = QToolButton(self)
        button.setObjectName("tool_" + key)
        button.setProperty("command", key)
        button.setAccessibleName(self.names[key])
        button.setToolTip(self.names[key] + "\n" + self.spec.name)
        button.setIcon(icon(key, getattr(owner.tabs,"dark",False)))
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.setContextMenuPolicy(Qt.CustomContextMenu)
        button.customContextMenuRequested.connect(
            lambda pos: owner.favorites.context(button, key, pos)
        )
        if key in ("arc", "circle", "rectangle", "sketch_constraints"):
            from ..sketch_tools.menus import arc_menu, circle_menu, rectangle_menu, constraints_menu
            if key != "sketch_constraints":
                make_menu = {"arc":arc_menu,"circle":circle_menu,"rectangle":rectangle_menu}[key]
                button.setMenu(make_menu(owner, button))
                button.setPopupMode(QToolButton.MenuButtonPopup)
                button.clicked.connect(lambda checked=False: owner.command(key))
            else:
                button.setMenu(constraints_menu(owner, button))
                button.setPopupMode(QToolButton.InstantPopup)
        elif key in ("standard", "visibility"):
            menu = QMenu(button)
            menu.aboutToShow.connect(lambda: owner.view_menu(menu, key))
            button.setMenu(menu)
            button.setPopupMode(QToolButton.InstantPopup)
        else:
            button.clicked.connect(lambda checked=False: owner.command(key))
        flyouts = {
            "assembly_align": ("constraint/Align", "constraint/Align/Lock", "constraint/Auto Align"),
            "plane": ("plane", "axis", "csys", "point", "offsetplane", "angled", "resize", "grid"),
            "boolean": ("boolean/Unite", "boolean/Subtract", "boolean/Intersect"),
            "fillet": ("fillet", "face_blend"),
            "draft_body": ("draft", "draft_body"),
            "hole": ("hole", "threaded_hole"),
        }
        if key == "constraint":
            menu = QMenu(button)
            constraint_menu(menu, owner)
            button.setMenu(menu)
            button.setPopupMode(QToolButton.MenuButtonPopup)
        if key in flyouts:
            menu = QMenu(button)
            for route in flyouts[key]:
                if route in owner.ribbon_options.hidden(owner.ribbon_options.current_tab()):
                    continue
                command_action(menu, owner, self.names.get(route, route.partition("/")[2]), route)
            button.setMenu(menu)
            button.setPopupMode(QToolButton.MenuButtonPopup)
        return button

    def dropdown(self, label, text, whole):
        button = QToolButton(self)
        button.setObjectName("ribbonFold" if whole else "ribbonMore")
        button.setText(text)
        button.setAccessibleName(self.spec.name if whole else self.spec.name + " · More")
        button.setFocusPolicy(Qt.NoFocus)
        button.setToolTip(label)
        if whole:
            button.setIcon(icon(self.spec.commands[0],getattr(self.owner.tabs,"dark",False)))
            button.setIconSize(QSize(25, 25))
            button.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        menu = QMenu(button)
        build_menu(menu, self.owner, self.spec, self.names, whole)
        button.setMenu(menu)
        button.setPopupMode(QToolButton.InstantPopup)
        button.hide()
        return button

    def arrange(self, mode, apply=False):
        group = self.spec
        if mode == 2:
            fm = QFontMetrics(self.fold.font())
            return max(55, max(map(fm.horizontalAdvance, self.fold.text().splitlines())) + 16)
        x = 4
        if apply:
            x += (self.widths[mode] - self.arrange(mode)) // 2
        for key in group.primary:
            w, _, title = self.sizes[key]
            if apply:
                b = self.buttons[key]
                b.setText(title)
                b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
                b.setIconSize(QSize(32, 32))
                b.setGeometry(x, 0, w, 69)
                b.show()
            x += w
        for stack in self.stacks:
            compact = mode == 1 or group.name == "Construction"
            w = 25 if compact else max(self.sizes[key][1] for key in stack)
            for index, key in enumerate(stack):
                if apply:
                    b = self.buttons[key]
                    b.setText(self.owner.tabs.caption(SHORT.get(key, self.names[key])))
                    b.setToolButtonStyle(Qt.ToolButtonIconOnly if compact else Qt.ToolButtonTextBesideIcon)
                    b.setIconSize(QSize(17, 17))
                    b.setGeometry(x, index * 23, w, 23)
                    b.show()
            x += w
        if group.more:
            if apply:
                self.more.setGeometry(x, 0, 43, 69)
                self.more.show()
            x += 43
        return x + 4

    def present(self, mode):
        if self.mode == mode:
            return
        self.mode = mode
        if mode == 3:
            self.hide()
            return
        width = self.widths[mode]
        self.setFixedWidth(width)
        self.heading.setVisible(mode != 2)
        self.heading.setGeometry(3, 69, width-6, 18)
        heading = self.owner.tabs.caption(self.spec.name)
        self.heading.setText(self.heading.fontMetrics().elidedText(heading, Qt.ElideRight, width-10))
        self.fold.setVisible(mode == 2)
        if mode == 2:
            self.fold.setGeometry(1, 0, width-3, 86)
            for key in self.spec.buttons:
                self.buttons[key].hide()
            self.more.hide()
        else:
            self.arrange(mode, apply=True)
        self.show()


def modes(groups, width):
    """Keep common tools in place while less-used commands fold from the right."""
    sizes = [g.widths for g in groups]
    levels = [0 for _ in groups]
    total = sum(s[0] for s in sizes)
    for priority, target in ((False, 1), (True, 1), (False, 2), (False, 3), (True, 2), (True, 3)):
        for n in reversed(range(len(groups))):
            if total <= width:
                # Spend spare space on labels nearest the left edge.
                for j, current in enumerate(levels):
                    if current in (1, 2):
                        difference = sizes[j][0] - sizes[j][current]
                        if total + difference <= width:
                            total += difference
                            levels[j] = 0
                return levels
            if groups[n].spec.priority != priority:
                continue
            saving = sizes[n][levels[n]] - (0 if target == 3 else sizes[n][target])
            if saving <= 0:
                continue
            if target == 3 and 3 not in levels:
                total += 78
            total -= saving
            levels[n] = target
    return levels


def render(owner, catalog, names):
    while owner.tools.count():
        child = owner.tools.takeAt(0).widget()
        if child:
            child.hide()
            child.deleteLater()
    owner.ribbon_buttons = {}
    owner.ribbon_groups = []
    owner._ribbon_modes = None
    tab = owner.tabs.key(owner.tabs.currentIndex())
    owner._sections = []
    owner.ribbon_options.button.setAccessibleName(tab + " Ribbon Options")
    for spec in sections(tab, catalog[tab], names, owner.ribbon_options.hidden(tab)):
        group = RibbonGroup(owner, spec, names)
        owner.tools.addWidget(group)
        owner._sections.append(group)
    overflow = QToolButton(owner.ribbon)
    overflow.setObjectName("ribbonOverflow")
    overflow.setText("More ▾")
    overflow.setAccessibleName("More command groups")
    overflow.setFixedSize(72, 67)
    overflow.setMenu(QMenu(overflow))
    overflow.setPopupMode(QToolButton.InstantPopup)
    owner.ribbon_buttons["overflow"] = overflow
    owner.tools.addWidget(overflow)
    owner.tools.addStretch(1)
    if not owner._sections:
        empty = QToolButton(owner.ribbon)
        empty.setText("Show commands on " + tab + "…")
        empty.clicked.connect(owner.ribbon_options.button.showMenu)
        owner.tools.insertWidget(0, empty)
    owner.ribbon_options.position()
    resize(owner)


def resize(owner):
    if not hasattr(owner, "_sections"):
        return
    width = max(270, min(owner.centralWidget().width(), owner.width())) - 36
    levels = modes(owner._sections, width)
    if owner._ribbon_modes == levels:
        return
    owner._ribbon_modes = levels
    overflow = owner.ribbon_buttons["overflow"]
    menu = overflow.menu()
    menu.clear()
    owner.ribbon_groups = []
    for group, mode in zip(owner._sections, levels):
        group.present(mode)
        s = group.spec
        if mode == 3:
            build_menu(menu.addMenu(icon(s.commands[0], dark_icons(owner)), s.name), owner, s, group.names, True)
        button = group.fold if mode == 2 else group.more
        keys = s.commands if mode == 2 else tuple(key for _, row in s.more for key in row)
        owner.ribbon_groups.append((keys, group, button, s.priority, s.name))
    overflow.setVisible(3 in levels)
