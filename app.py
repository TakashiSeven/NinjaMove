"""
NinjaMove Application Manager

Sets up the Qt application, system tray, and coordinates all components.
"""

import sys
from typing import Optional
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QMenu
from PySide6.QtGui import QIcon, QAction, QPixmap, QPainter, QColor, QFont
from PySide6.QtCore import Qt

from config.settings import get_settings_manager
from core.window_mover import get_window_mover, start_window_mover, stop_window_mover
from core.hotkey_manager import setup_hotkey_manager, shutdown_hotkey_manager, get_hotkey_manager
from core import win32_utils as w32
from gui.styles import apply_dark_theme
from gui.main_window import MainWindow
from debug.logger import get_logger


class NinjaMoveApp:
    """Main application class"""

    def __init__(self, debug_mode: bool = False):
        self._debug_mode = debug_mode
        self._app: Optional[QApplication] = None
        self._main_window: Optional[MainWindow] = None
        self._tray_icon: Optional[QSystemTrayIcon] = None
        self._logger = get_logger()

    def run(self) -> int:
        """Run the application"""
        # Single instance check
        if not w32.create_single_instance_mutex():
            print("NinjaMove is already running.")
            return 1

        # Initialize logger - CLI --debug flag OR config file setting
        settings = get_settings_manager().settings
        if self._debug_mode or settings.debug_mode:
            self._logger.set_debug_mode(True)
            if settings.debug_hotkey_verbose:
                self._logger.set_hotkey_verbose(True)
            if settings.debug_altdrag_verbose:
                self._logger.set_altdrag_verbose(True)

        self._logger.info("NinjaMove starting...")

        # Create Qt application
        self._app = QApplication(sys.argv)
        self._app.setQuitOnLastWindowClosed(False)  # Keep running in tray

        # Apply dark theme
        apply_dark_theme(self._app)

        # Create main window
        self._main_window = MainWindow()

        # Setup system tray
        self._setup_tray()

        # Setup hotkey manager
        hotkey_mgr = setup_hotkey_manager(self._app)

        # Register initial hotkeys
        if settings.enable_minimize_hotkey:
            hotkey_mgr.register_hotkey(
                "minimize",
                settings.minimize_hotkey.modifiers,
                settings.minimize_hotkey.key
            )

        # Start window mover thread
        mover = get_window_mover()
        mover.set_modifiers(settings.drag_modifiers)
        mover.set_enabled(settings.enable_alt_drag)
        start_window_mover()

        # Show window or minimize to tray
        if settings.start_minimized:
            self._logger.info("Started minimized to tray")
        else:
            self._main_window.show()

        self._logger.info("NinjaMove ready")

        # Run event loop
        result = self._app.exec()

        # Cleanup
        self._shutdown()

        return result

    def _create_tray_icon(self) -> QIcon:
        """Create a simple tray icon programmatically"""
        size = 64
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)

        # Draw a simple "W" icon
        painter.setBrush(QColor("#0078d4"))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(4, 4, size - 8, size - 8, 8, 8)

        painter.setPen(QColor("white"))
        font = QFont("Segoe UI", 28, QFont.Bold)
        painter.setFont(font)
        painter.drawText(pixmap.rect(), Qt.AlignCenter, "N")

        painter.end()

        return QIcon(pixmap)

    def _setup_tray(self):
        """Setup system tray icon and menu"""
        self._tray_icon = QSystemTrayIcon(self._app)
        self._tray_icon.setIcon(self._create_tray_icon())
        self._tray_icon.setToolTip("NinjaMove - Alt+Drag Window Manager")

        # Create menu
        menu = QMenu()

        # Show/Hide action
        show_action = QAction("Show Settings", menu)
        show_action.triggered.connect(self._show_window)
        menu.addAction(show_action)

        menu.addSeparator()

        # Enable/Disable Alt+Drag
        self._drag_action = QAction("Alt+Drag Enabled", menu)
        self._drag_action.setCheckable(True)
        self._drag_action.setChecked(get_settings_manager().settings.enable_alt_drag)
        self._drag_action.triggered.connect(self._toggle_drag)
        menu.addAction(self._drag_action)

        # Enable/Disable Minimize Hotkey
        self._hotkey_action = QAction("Minimize Hotkey Enabled", menu)
        self._hotkey_action.setCheckable(True)
        self._hotkey_action.setChecked(get_settings_manager().settings.enable_minimize_hotkey)
        self._hotkey_action.triggered.connect(self._toggle_hotkey)
        menu.addAction(self._hotkey_action)

        menu.addSeparator()

        # Exit action
        exit_action = QAction("Exit", menu)
        exit_action.triggered.connect(self._quit)
        menu.addAction(exit_action)

        self._tray_icon.setContextMenu(menu)

        # Left-click to show window
        self._tray_icon.activated.connect(self._on_tray_activated)

        self._tray_icon.show()

    def _show_window(self):
        """Show the main window"""
        if self._main_window:
            self._main_window.show()
            self._main_window.raise_()
            self._main_window.activateWindow()

    def _toggle_drag(self, checked: bool):
        """Toggle Alt+Drag feature"""
        settings = get_settings_manager().settings
        settings.enable_alt_drag = checked
        get_settings_manager().save()
        get_window_mover().set_enabled(checked)

        # Sync with main window if visible
        if self._main_window:
            self._main_window.chk_drag_enabled.setChecked(checked)

    def _toggle_hotkey(self, checked: bool):
        """Toggle minimize hotkey feature"""
        settings = get_settings_manager().settings
        settings.enable_minimize_hotkey = checked
        get_settings_manager().save()

        if checked:
            get_hotkey_manager().register_hotkey(
                "minimize",
                settings.minimize_hotkey.modifiers,
                settings.minimize_hotkey.key
            )
        else:
            get_hotkey_manager().unregister_action("minimize")

        # Sync with main window if visible
        if self._main_window:
            self._main_window.chk_minimize_enabled.setChecked(checked)

    def _on_tray_activated(self, reason):
        """Handle tray icon click"""
        if reason == QSystemTrayIcon.Trigger:  # Left click
            self._show_window()

    def _quit(self):
        """Quit the application"""
        self._logger.info("NinjaMove shutting down...")
        if self._app:
            self._app.quit()

    def _shutdown(self):
        """Clean shutdown of all components"""
        stop_window_mover()
        shutdown_hotkey_manager()
        w32.release_single_instance_mutex()
        self._logger.info("NinjaMove stopped")


def run_app(debug_mode: bool = False) -> int:
    """Entry point for running the application"""
    app = NinjaMoveApp(debug_mode=debug_mode)
    return app.run()
