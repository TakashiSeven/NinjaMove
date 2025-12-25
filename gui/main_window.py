"""
Main Settings Window - Polished Dark Theme UI
"""

import sys
import os
import ctypes
from typing import List, Optional
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QGroupBox, QLabel, QPushButton, QCheckBox, QComboBox,
    QApplication, QSizePolicy, QSpacerItem, QScrollArea, QFrame
)
from PySide6.QtCore import Qt, Signal, QProcess, QSize
from PySide6.QtGui import QColor

from config.settings import get_settings_manager, Settings, HotkeyConfig
from core.hotkey_manager import get_hotkey_manager
from core.window_mover import get_window_mover
from debug.logger import get_logger


class ModifierButton(QPushButton):
    """Styled toggle button for modifier keys"""

    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setCheckable(True)
        self.setProperty("class", "modifier")
        self.setFixedSize(46, 26)
        self.setCursor(Qt.PointingHandCursor)


class HotkeyEditor(QWidget):
    """Widget for editing hotkey combinations"""

    hotkey_changed = Signal(list, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        # Modifier buttons
        self.btn_ctrl = ModifierButton("Ctrl")
        self.btn_shift = ModifierButton("Shift")
        self.btn_alt = ModifierButton("Alt")
        self.btn_win = ModifierButton("Win")

        for btn in [self.btn_ctrl, self.btn_shift, self.btn_alt, self.btn_win]:
            btn.clicked.connect(self._emit_change)
            layout.addWidget(btn)

        # Plus separator
        plus_label = QLabel("+")
        plus_label.setFixedWidth(14)
        plus_label.setAlignment(Qt.AlignCenter)
        plus_label.setStyleSheet("color: #8b949e; font-weight: bold;")
        layout.addWidget(plus_label)

        # Key dropdown
        self.key_combo = QComboBox()
        self.key_combo.setMinimumWidth(70)
        keys = (["Space"] +
                [chr(i) for i in range(ord('A'), ord('Z') + 1)] +
                [str(i) for i in range(10)] +
                [f"F{i}" for i in range(1, 13)])
        self.key_combo.addItems(keys)
        self.key_combo.currentTextChanged.connect(self._emit_change)
        layout.addWidget(self.key_combo)

        layout.addStretch()

    def set_hotkey(self, modifiers: List[str], key: Optional[str]):
        self.btn_ctrl.setChecked("ctrl" in modifiers)
        self.btn_shift.setChecked("shift" in modifiers)
        self.btn_alt.setChecked("alt" in modifiers)
        self.btn_win.setChecked("win" in modifiers)

        if key:
            key_text = key.upper() if len(key) == 1 else key.capitalize()
            idx = self.key_combo.findText(key_text, Qt.MatchFixedString)
            if idx >= 0:
                self.key_combo.setCurrentIndex(idx)

    def get_modifiers(self) -> List[str]:
        mods = []
        if self.btn_ctrl.isChecked(): mods.append("ctrl")
        if self.btn_shift.isChecked(): mods.append("shift")
        if self.btn_alt.isChecked(): mods.append("alt")
        if self.btn_win.isChecked(): mods.append("win")
        return mods

    def get_key(self) -> str:
        return self.key_combo.currentText().lower()

    def _emit_change(self):
        self.hotkey_changed.emit(self.get_modifiers(), self.get_key())


class DragModifierEditor(QWidget):
    """Widget for editing Alt+drag modifier keys"""

    modifier_changed = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.btn_ctrl = ModifierButton("Ctrl")
        self.btn_shift = ModifierButton("Shift")
        self.btn_alt = ModifierButton("Alt")

        for btn in [self.btn_ctrl, self.btn_shift, self.btn_alt]:
            btn.clicked.connect(self._on_changed)
            layout.addWidget(btn)

        # Info label
        info_label = QLabel("+ Left Click Drag")
        info_label.setStyleSheet("color: #8b949e; padding-left: 6px; font-size: 11px;")
        layout.addWidget(info_label)
        layout.addStretch()

    def set_modifiers(self, modifiers: List[str]):
        self.btn_ctrl.setChecked("ctrl" in modifiers)
        self.btn_shift.setChecked("shift" in modifiers)
        self.btn_alt.setChecked("alt" in modifiers)

    def get_modifiers(self) -> List[str]:
        mods = []
        if self.btn_ctrl.isChecked(): mods.append("ctrl")
        if self.btn_shift.isChecked(): mods.append("shift")
        if self.btn_alt.isChecked(): mods.append("alt")
        return mods

    def _on_changed(self):
        mods = self.get_modifiers()
        if mods:
            self.modifier_changed.emit(mods)


class MainWindow(QMainWindow):
    """Main settings window with polished dark theme"""

    DEFAULT_WIDTH = 400
    DEFAULT_HEIGHT = 480
    MIN_WIDTH = 340
    MIN_HEIGHT = 300

    def __init__(self, parent=None):
        super().__init__(parent)
        self._is_admin = self._check_admin()
        self._update_window_title()
        self.setMinimumSize(self.MIN_WIDTH, self.MIN_HEIGHT)

        self._settings_mgr = get_settings_manager()
        self._hotkey_mgr = get_hotkey_manager()
        self._window_mover = get_window_mover()
        self._logger = get_logger()

        self._setup_ui()
        self._load_settings()
        self._connect_signals()

    def _check_admin(self) -> bool:
        """Check if running with administrator privileges (Windows only)"""
        if sys.platform != "win32":
            return False
        try:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            return False

    def _update_window_title(self):
        """Set window title with admin/user indicator"""
        suffix = "[Admin]" if self._is_admin else "[User]"
        self.setWindowTitle(f"NinjaMove Settings {suffix}")

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)

        # Main layout - outer container
        outer_layout = QVBoxLayout(central)
        outer_layout.setContentsMargins(12, 12, 12, 12)
        outer_layout.setSpacing(8)

        # Scroll area for content
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        # Scrollable content widget
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 8, 0)
        content_layout.setSpacing(10)

        # === Minimize Window Group ===
        grp_minimize = QGroupBox("Minimize Window")
        lay_minimize = QVBoxLayout(grp_minimize)
        lay_minimize.setContentsMargins(12, 16, 12, 10)
        lay_minimize.setSpacing(8)

        self.chk_minimize_enabled = QCheckBox("Enable minimize hotkey")
        lay_minimize.addWidget(self.chk_minimize_enabled)

        row_hotkey = QHBoxLayout()
        row_hotkey.setSpacing(8)
        lbl_hotkey = QLabel("Hotkey:")
        lbl_hotkey.setFixedWidth(50)
        row_hotkey.addWidget(lbl_hotkey)
        self.minimize_editor = HotkeyEditor()
        row_hotkey.addWidget(self.minimize_editor, 1)
        lay_minimize.addLayout(row_hotkey)

        content_layout.addWidget(grp_minimize)

        # === Alt+Drag Group ===
        grp_drag = QGroupBox("Alt+Drag Window")
        lay_drag = QVBoxLayout(grp_drag)
        lay_drag.setContentsMargins(12, 16, 12, 10)
        lay_drag.setSpacing(8)

        self.chk_drag_enabled = QCheckBox("Enable drag to move windows")
        lay_drag.addWidget(self.chk_drag_enabled)

        row_mod = QHBoxLayout()
        row_mod.setSpacing(8)
        lbl_mod = QLabel("Modifier:")
        lbl_mod.setFixedWidth(50)
        row_mod.addWidget(lbl_mod)
        self.drag_editor = DragModifierEditor()
        row_mod.addWidget(self.drag_editor, 1)
        lay_drag.addLayout(row_mod)

        content_layout.addWidget(grp_drag)

        # === Options Group ===
        grp_options = QGroupBox("Options")
        lay_options = QVBoxLayout(grp_options)
        lay_options.setContentsMargins(12, 16, 12, 10)
        lay_options.setSpacing(6)

        self.chk_auto_start = QCheckBox("Start with Windows")
        self.chk_start_minimized = QCheckBox("Start minimized to tray")
        lay_options.addWidget(self.chk_auto_start)
        lay_options.addWidget(self.chk_start_minimized)

        content_layout.addWidget(grp_options)

        # === Debug Group ===
        grp_debug = QGroupBox("Debug")
        lay_debug = QVBoxLayout(grp_debug)
        lay_debug.setContentsMargins(12, 16, 12, 10)
        lay_debug.setSpacing(6)

        self.chk_debug_mode = QCheckBox("Enable debug logging")
        self.chk_hotkey_verbose = QCheckBox("Hotkey verbose logging")
        self.chk_hotkey_verbose.setEnabled(False)
        self.chk_altdrag_verbose = QCheckBox("Alt+Drag verbose logging (spammy)")
        self.chk_altdrag_verbose.setEnabled(False)
        lay_debug.addWidget(self.chk_debug_mode)
        lay_debug.addWidget(self.chk_hotkey_verbose)
        lay_debug.addWidget(self.chk_altdrag_verbose)

        content_layout.addWidget(grp_debug)

        # Spacer to push content up
        content_layout.addStretch()

        scroll.setWidget(content)
        outer_layout.addWidget(scroll, 1)

        # === Bottom Bar (always visible, outside scroll) ===
        bottom_bar = QHBoxLayout()
        bottom_bar.setSpacing(8)
        bottom_bar.setContentsMargins(0, 4, 0, 0)

        # Status label with admin/user indicator
        if self._is_admin:
            status_text = "Running as Admin"
            status_color = "#f0883e"  # Orange - elevated privileges
        else:
            status_text = "Running as User"
            status_color = "#3fb950"  # Green - normal operation

        self.lbl_status = QLabel(status_text)
        self.lbl_status.setStyleSheet(f"color: {status_color}; font-weight: 600; font-size: 12px;")
        bottom_bar.addWidget(self.lbl_status)

        bottom_bar.addStretch()

        self.btn_restart = QPushButton("Restart App")
        self.btn_restart.setToolTip("Restart application")
        self.btn_restart.clicked.connect(self._restart_app)
        bottom_bar.addWidget(self.btn_restart)

        # Admin restart button (Windows only, hidden if already admin)
        if sys.platform == "win32" and not self._is_admin:
            self.btn_admin = QPushButton("Run as Admin")
            self.btn_admin.setToolTip("Restart with administrator privileges\n(Required to move elevated windows)")
            self.btn_admin.clicked.connect(self._restart_as_admin)
            bottom_bar.addWidget(self.btn_admin)

        self.btn_close = QPushButton("Close to Tray")
        self.btn_close.setObjectName("primaryBtn")
        self.btn_close.clicked.connect(self.hide)
        bottom_bar.addWidget(self.btn_close)

        outer_layout.addLayout(bottom_bar)

    def _load_settings(self):
        s = self._settings_mgr.settings

        # Load feature settings
        self.chk_minimize_enabled.setChecked(s.enable_minimize_hotkey)
        self.minimize_editor.set_hotkey(s.minimize_hotkey.modifiers, s.minimize_hotkey.key)

        self.chk_drag_enabled.setChecked(s.enable_alt_drag)
        self.drag_editor.set_modifiers(s.drag_modifiers)

        self.chk_auto_start.setChecked(s.auto_start)
        self.chk_start_minimized.setChecked(s.start_minimized)

        self.chk_debug_mode.setChecked(s.debug_mode)
        self.chk_hotkey_verbose.setChecked(s.debug_hotkey_verbose)
        self.chk_hotkey_verbose.setEnabled(s.debug_mode)
        self.chk_altdrag_verbose.setChecked(s.debug_altdrag_verbose)
        self.chk_altdrag_verbose.setEnabled(s.debug_mode)

        # Restore window geometry
        width = s.window_width if s.window_width > 0 else self.DEFAULT_WIDTH
        height = s.window_height if s.window_height > 0 else self.DEFAULT_HEIGHT
        self.resize(width, height)

        if s.window_x > 0 and s.window_y > 0:
            self.move(s.window_x, s.window_y)

    def _connect_signals(self):
        self.chk_minimize_enabled.toggled.connect(self._on_minimize_enabled)
        self.minimize_editor.hotkey_changed.connect(self._on_minimize_hotkey)

        self.chk_drag_enabled.toggled.connect(self._on_drag_enabled)
        self.drag_editor.modifier_changed.connect(self._on_drag_modifier)

        self.chk_auto_start.toggled.connect(self._on_auto_start)
        self.chk_start_minimized.toggled.connect(self._on_start_minimized)

        self.chk_debug_mode.toggled.connect(self._on_debug_mode)
        self.chk_hotkey_verbose.toggled.connect(self._on_hotkey_verbose)
        self.chk_altdrag_verbose.toggled.connect(self._on_altdrag_verbose)

    def _save_geometry(self):
        """Save window position and size"""
        s = self._settings_mgr.settings
        pos = self.pos()
        size = self.size()
        s.window_x = pos.x()
        s.window_y = pos.y()
        s.window_width = size.width()
        s.window_height = size.height()
        self._settings_mgr.save()

    def _restart_app(self):
        """Restart the application"""
        self._logger.info("Restarting application...")
        self._save_geometry()

        script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        main_py = os.path.join(script_dir, "ninjamove.py")

        # Preserve debug mode if currently enabled
        args = [main_py]
        if self._settings_mgr.settings.debug_mode:
            args.append("--debug")

        QProcess.startDetached(sys.executable, args)
        QApplication.instance().quit()

    def _restart_as_admin(self):
        """Restart the application with administrator privileges (Windows only)"""
        if sys.platform != "win32":
            return

        self._logger.info("Requesting administrator privileges...")
        self._save_geometry()

        script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        main_py = os.path.join(script_dir, "ninjamove.py")

        # Build command line arguments
        args = f'"{main_py}"'
        if self._settings_mgr.settings.debug_mode:
            args += " --debug"

        # Use ShellExecuteW with "runas" verb to request UAC elevation
        # Returns value > 32 on success, <= 32 on error/cancel
        result = ctypes.windll.shell32.ShellExecuteW(
            None,           # hwnd - parent window
            "runas",        # lpOperation - request elevation
            sys.executable, # lpFile - Python executable
            args,           # lpParameters - script and args
            None,           # lpDirectory - working directory
            1               # nShowCmd - SW_SHOWNORMAL
        )

        if result > 32:
            # Elevation succeeded, quit current instance
            QApplication.instance().quit()
        else:
            # User cancelled UAC or error occurred - stay running
            self._logger.info("Admin elevation cancelled or failed (code: %s)", result)

    # === Settings Handlers ===

    def _on_minimize_enabled(self, enabled: bool):
        s = self._settings_mgr.settings
        s.enable_minimize_hotkey = enabled
        self._settings_mgr.save()

        if enabled:
            self._hotkey_mgr.register_hotkey("minimize", s.minimize_hotkey.modifiers, s.minimize_hotkey.key)
        else:
            self._hotkey_mgr.unregister_action("minimize")
        self._logger.log_settings_change("enable_minimize_hotkey", enabled)

    def _on_minimize_hotkey(self, modifiers: List[str], key: str):
        s = self._settings_mgr.settings
        s.minimize_hotkey = HotkeyConfig(modifiers=modifiers, key=key)
        self._settings_mgr.save()

        if s.enable_minimize_hotkey:
            self._hotkey_mgr.register_hotkey("minimize", modifiers, key)
        self._logger.log_settings_change("minimize_hotkey", f"{modifiers}+{key}")

    def _on_drag_enabled(self, enabled: bool):
        s = self._settings_mgr.settings
        s.enable_alt_drag = enabled
        self._settings_mgr.save()
        self._window_mover.set_enabled(enabled)
        self._logger.log_settings_change("enable_alt_drag", enabled)

    def _on_drag_modifier(self, modifiers: List[str]):
        s = self._settings_mgr.settings
        s.drag_modifiers = modifiers
        self._settings_mgr.save()
        self._window_mover.set_modifiers(modifiers)
        self._logger.log_settings_change("drag_modifiers", modifiers)

    def _on_auto_start(self, enabled: bool):
        s = self._settings_mgr.settings
        s.auto_start = enabled
        self._settings_mgr.save()
        from config.autostart import set_autostart
        set_autostart(enabled)
        self._logger.log_settings_change("auto_start", enabled)

    def _on_start_minimized(self, enabled: bool):
        s = self._settings_mgr.settings
        s.start_minimized = enabled
        self._settings_mgr.save()
        self._logger.log_settings_change("start_minimized", enabled)

    def _on_debug_mode(self, enabled: bool):
        self._settings_mgr.set_debug_mode(enabled)
        self._logger.set_debug_mode(enabled)
        self.chk_hotkey_verbose.setEnabled(enabled)
        self.chk_altdrag_verbose.setEnabled(enabled)
        if not enabled:
            self.chk_hotkey_verbose.setChecked(False)
            self.chk_altdrag_verbose.setChecked(False)

    def _on_hotkey_verbose(self, enabled: bool):
        self._settings_mgr.set_hotkey_verbose(enabled)
        self._logger.set_hotkey_verbose(enabled)

    def _on_altdrag_verbose(self, enabled: bool):
        self._settings_mgr.set_altdrag_verbose(enabled)
        self._logger.set_altdrag_verbose(enabled)

    # === Events ===

    def closeEvent(self, event):
        self._save_geometry()
        event.ignore()
        self.hide()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Save on resize for responsiveness
