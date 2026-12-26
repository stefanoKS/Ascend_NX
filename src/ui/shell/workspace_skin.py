"""Workspace chrome. Keep model selection colors independent of widget styles."""

CHROME = """
#top, #tabline {background:#00647c; border:0;}
#brand {font-size:14px; padding:0 5px 0 0; color:white;}
#top QLabel, #top QToolButton, #tabline QToolButton {color:white;}
#top QToolButton {padding:3px 5px; border-radius:1px;}
#top QToolButton:hover, #tabline QToolButton:hover {background:#217f93;}
#tabline QToolButton {padding:5px 10px; border-radius:0px;}
QTabBar#workTabs {background:#00647c; color:white;}
QTabBar#workTabs::tab {background:#00647c; color:white; padding:5px 11px 4px;
    border-bottom:3px solid transparent; font-size:13px;}
QTabBar#workTabs::tab:selected {color:white; background:#00647c; font-weight:600;
    border-bottom-color:#ffc72c;}
QTabBar#workTabs::tab:hover {background:#127b92;}
#finder {background:#ffffff; color:#182f3a; border:1px solid #d5e2e6; padding:2px 6px;
    border-radius:1px; font-size:12px; selection-background-color:#007493;}
#finder:focus {border-color:#ffd77e;}
#ribbon {background:#ffffff; border-top:0px; border-bottom:1px solid #b5c2c9;}
QFrame#ribbonGroup {border:0; border-right:1px solid #d5dce0; background:white;}
#ribbonGroup QLabel#groupCaption {color:#445562; font-size:11px; background:#ffffff;}
#ribbon QToolButton {color:#1b2d36; border-radius:1px; font-size:12px;
    border:1px solid transparent; padding:0px;}
#ribbon QToolButton:hover {background:#e6f4f9; border-color:#86b9c9;}
#ribbon QToolButton:pressed {background:#b9e2ee; border-color:#529caf;}
#ribbon QToolButton::menu-button {width:11px; border:0;}
#ribbon QToolButton::menu-button:hover {background:#cce8f2; border-left:1px solid #86b9c9;}
#ribbon QToolButton#ribbonOptions {color:#144353; background:#f0f3f4; font-size:14px;
    border:1px solid #b4c2c9; border-radius:1px;}
#ribbon QToolButton#ribbonOptions:hover {background:#c6eaf7; border-color:#167994;}
#ribbon #ribbonMore {color:#005b74;}
#stripe {background:#f6f7f8; border:0; border-bottom:1px solid #b1bfc5;}
#stripe QToolButton {padding:2px 6px; font-size:12px;}
#stripe QToolButton#selectionTool {padding:1px 7px 1px 1px;}
#stripe QToolButton#selectionTool::menu-indicator {subcontrol-origin:border;
    subcontrol-position:right bottom; height:7px; width:7px; image:none;}
#stripe QToolButton:checked {background:#c2e8f3;border:1px solid #6391ac;}
#stripe QComboBox {padding:2px 17px 2px 5px; min-height:17px;
    border:1px solid #b2bfc6; font-size:12px; border-radius:1px; color:#162d38;}
#stripe QLabel {color:#233c49; font-size:12px;}
#status {border-top:1px solid #a4b2bc; background:#f5f7f8;}
#status QLabel {font-size:12px; color:#2c4855;}
#status #cue {color:#102b3a; font-weight:600;}
#nav {border:0; border-right:1px solid #adbcc5; background:#f5f6f7;}
#nav QLabel#heading {color:#102b38; background:#e2e8eb;
    font-size:13px; font-weight:600; padding:4px 6px;}
#nav QTreeWidget {background:white; color:#202d34;}
#nav QTreeWidget::item {padding:1px; height:21px; border-radius:0;}
#nav QTreeWidget::item:selected {background:#b8e3f1; color:#111f27;}
#nav QTreeWidget::item:hover {background:#d7eff6; color:#102e3a;}
#nav QLabel#feedback {font-size:12px; padding:5px; border-radius:1px; background:#edf1f2;}
#nav QComboBox {padding-top:2px; padding-bottom:2px; border-radius:1px;}
#editor QComboBox, #editor QLineEdit, #editor QPlainTextEdit {border-radius:1px;
    padding-top:2px; padding-bottom:2px; border-color:#a7b4bc;}
#editor QComboBox:focus, #editor QLineEdit:focus, #editor QPlainTextEdit:focus {border-color:#006f8b;}
#editor QPushButton {border-radius:2px; padding:4px 7px;}
#editor QPushButton#primary:enabled {background:#006681; border:1px solid #005b74;}
#editor QLabel#feedback {padding:6px; border-radius:2px; font-size:12px;}
QMenu {background:white; border-radius:0px; border:1px solid #98a8b0; padding:3px;}
QMenu::item {padding:5px 24px 5px 29px;}
QMenu::separator {height:1px; background:#d4dce0; margin:3px 2px;}
QMenu::item:selected {background:#d9eff7; color:#172d38;}
QMenu::item:disabled {color:#788892;}
"""
