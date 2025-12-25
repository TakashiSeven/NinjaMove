"""
Dark Theme Styles - Polished Modern Design
"""

COLORS = {
    "bg_primary": "#0d1117",
    "bg_secondary": "#161b22",
    "bg_tertiary": "#21262d",
    "bg_hover": "#30363d",
    "bg_active": "#3d444d",
    "border": "#30363d",
    "border_focus": "#58a6ff",
    "text": "#f0f6fc",
    "text_muted": "#8b949e",
    "text_disabled": "#484f58",
    "accent": "#238636",
    "accent_hover": "#2ea043",
    "accent_blue": "#58a6ff",
    "accent_blue_hover": "#79c0ff",
    "success": "#3fb950",
    "warning": "#d29922",
    "error": "#f85149",
}

DARK_THEME = f"""
/* === GLOBAL === */
* {{
    font-family: "Segoe UI", "SF Pro Display", sans-serif;
    font-size: 13px;
    outline: none;
}}

QMainWindow, QDialog, QWidget {{
    background-color: {COLORS["bg_primary"]};
    color: {COLORS["text"]};
}}

/* === GROUP BOXES === */
QGroupBox {{
    background-color: {COLORS["bg_secondary"]};
    border: 1px solid {COLORS["border"]};
    border-radius: 6px;
    margin-top: 12px;
    padding: 10px;
    padding-top: 22px;
    font-weight: 600;
    font-size: 12px;
}}

QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    top: 3px;
    padding: 0 6px;
    color: {COLORS["text"]};
    background-color: {COLORS["bg_secondary"]};
}}

/* === LABELS === */
QLabel {{
    color: {COLORS["text"]};
    background: transparent;
    padding: 2px;
}}

/* === CHECKBOXES === */
QCheckBox {{
    color: {COLORS["text"]};
    spacing: 8px;
    padding: 2px 0;
    font-size: 12px;
}}

QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 3px;
    border: 2px solid {COLORS["border"]};
    background-color: {COLORS["bg_tertiary"]};
}}

QCheckBox::indicator:hover {{
    border-color: {COLORS["border_focus"]};
    background-color: {COLORS["bg_hover"]};
}}

QCheckBox::indicator:checked {{
    background-color: {COLORS["accent"]};
    border-color: {COLORS["accent"]};
}}

QCheckBox::indicator:checked:hover {{
    background-color: {COLORS["accent_hover"]};
    border-color: {COLORS["accent_hover"]};
}}

QCheckBox:disabled {{
    color: {COLORS["text_disabled"]};
}}

/* === PUSH BUTTONS === */
QPushButton {{
    background-color: {COLORS["bg_tertiary"]};
    border: 1px solid {COLORS["border"]};
    border-radius: 5px;
    padding: 5px 14px;
    min-width: 70px;
    min-height: 26px;
    color: {COLORS["text"]};
    font-weight: 500;
    font-size: 12px;
}}

QPushButton:hover {{
    background-color: {COLORS["bg_hover"]};
    border-color: {COLORS["border_focus"]};
}}

QPushButton:pressed {{
    background-color: {COLORS["bg_active"]};
}}

QPushButton:disabled {{
    background-color: {COLORS["bg_secondary"]};
    color: {COLORS["text_disabled"]};
    border-color: {COLORS["bg_tertiary"]};
}}

/* Primary action button */
QPushButton#primaryBtn {{
    background-color: {COLORS["accent"]};
    border-color: {COLORS["accent"]};
    color: white;
}}

QPushButton#primaryBtn:hover {{
    background-color: {COLORS["accent_hover"]};
    border-color: {COLORS["accent_hover"]};
}}

/* === MODIFIER TOGGLE BUTTONS === */
QPushButton[class="modifier"] {{
    min-width: 42px;
    min-height: 24px;
    padding: 3px 6px;
    border-radius: 4px;
    font-size: 11px;
    font-weight: 600;
}}

QPushButton[class="modifier"]:checked {{
    background-color: {COLORS["accent_blue"]};
    border-color: {COLORS["accent_blue"]};
    color: white;
}}

QPushButton[class="modifier"]:checked:hover {{
    background-color: {COLORS["accent_blue_hover"]};
    border-color: {COLORS["accent_blue_hover"]};
}}

/* === COMBOBOX === */
QComboBox {{
    background-color: {COLORS["bg_tertiary"]};
    border: 1px solid {COLORS["border"]};
    border-radius: 4px;
    padding: 4px 8px;
    min-width: 60px;
    min-height: 24px;
    color: {COLORS["text"]};
    font-size: 12px;
}}

QComboBox:hover {{
    border-color: {COLORS["border_focus"]};
}}

QComboBox::drop-down {{
    border: none;
    width: 24px;
}}

QComboBox::down-arrow {{
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid {COLORS["text_muted"]};
    margin-right: 8px;
}}

QComboBox QAbstractItemView {{
    background-color: {COLORS["bg_secondary"]};
    border: 1px solid {COLORS["border"]};
    border-radius: 6px;
    selection-background-color: {COLORS["accent_blue"]};
    outline: none;
    padding: 4px;
}}

/* === TOOLTIPS === */
QToolTip {{
    background-color: {COLORS["bg_secondary"]};
    color: {COLORS["text"]};
    border: 1px solid {COLORS["border"]};
    border-radius: 6px;
    padding: 8px 12px;
}}

/* === MENU (System Tray) === */
QMenu {{
    background-color: {COLORS["bg_secondary"]};
    border: 1px solid {COLORS["border"]};
    border-radius: 8px;
    padding: 6px;
}}

QMenu::item {{
    padding: 8px 24px;
    border-radius: 4px;
}}

QMenu::item:selected {{
    background-color: {COLORS["accent_blue"]};
}}

QMenu::separator {{
    height: 1px;
    background-color: {COLORS["border"]};
    margin: 6px 12px;
}}

/* === SCROLLBAR === */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}

QScrollBar::handle:vertical {{
    background-color: {COLORS["bg_hover"]};
    border-radius: 5px;
    min-height: 30px;
}}

QScrollBar::handle:vertical:hover {{
    background-color: {COLORS["text_disabled"]};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
"""


def apply_dark_theme(app):
    """Apply the dark theme to a QApplication"""
    app.setStyleSheet(DARK_THEME)
