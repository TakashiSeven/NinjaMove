"""
Settings Manager - JSON-based configuration persistence

Settings stored in: %APPDATA%/ninjamove/config.json
"""

import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field, asdict
from copy import deepcopy


# App data folder name
APP_DATA_FOLDER = "ninjamove"


def get_app_data_dir() -> Path:
    """
    Get the application data directory.

    Windows: %APPDATA%/ninjamove/
    Linux/WSL: ~/.config/ninjamove/

    Creates the directory if it doesn't exist. Falls back gracefully.
    """
    try:
        if sys.platform == "win32":
            # Windows: use APPDATA (Roaming)
            appdata = os.environ.get("APPDATA")
            if appdata:
                app_dir = Path(appdata) / APP_DATA_FOLDER
            else:
                # Fallback to user home
                app_dir = Path.home() / "AppData" / "Roaming" / APP_DATA_FOLDER
        else:
            # Linux/macOS: use ~/.config
            app_dir = Path.home() / ".config" / APP_DATA_FOLDER

        # Try to create directory
        app_dir.mkdir(parents=True, exist_ok=True)
        return app_dir

    except (OSError, PermissionError) as e:
        # Fallback to temp directory if all else fails
        print(f"[WARNING] Cannot create app data dir: {e}")
        import tempfile
        fallback = Path(tempfile.gettempdir()) / APP_DATA_FOLDER
        try:
            fallback.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        return fallback


@dataclass
class HotkeyConfig:
    """Configuration for a hotkey combination"""
    modifiers: List[str] = field(default_factory=list)  # ["ctrl", "shift", "alt", "win"]
    key: Optional[str] = None  # "space", "a", "f1", etc.

    def to_dict(self) -> Dict:
        return {"modifiers": self.modifiers, "key": self.key}

    @classmethod
    def from_dict(cls, data: Dict) -> "HotkeyConfig":
        return cls(
            modifiers=data.get("modifiers", []),
            key=data.get("key")
        )

    def display_string(self) -> str:
        """Human-readable hotkey string like 'Ctrl+Shift+Space'"""
        parts = [mod.capitalize() for mod in self.modifiers]
        if self.key:
            parts.append(self.key.upper() if len(self.key) == 1 else self.key.capitalize())
        return "+".join(parts) if parts else "(Not Set)"


@dataclass
class Settings:
    """Application settings with defaults"""

    # Feature hotkeys
    minimize_hotkey: HotkeyConfig = field(
        default_factory=lambda: HotkeyConfig(modifiers=["ctrl", "shift"], key="space")
    )

    # Alt+drag modifier (key is always left mouse button)
    drag_modifiers: List[str] = field(default_factory=lambda: ["alt"])

    # Feature toggles
    enable_minimize_hotkey: bool = True
    enable_alt_drag: bool = True

    # Startup options
    auto_start: bool = False
    start_minimized: bool = True

    # Debug options
    debug_mode: bool = False
    debug_hotkey_verbose: bool = False
    debug_altdrag_verbose: bool = False

    # Window position and size (remember last geometry)
    window_x: int = 100
    window_y: int = 100
    window_width: int = 480
    window_height: int = 520

    def to_dict(self) -> Dict:
        """Convert to JSON-serializable dict"""
        return {
            "minimize_hotkey": self.minimize_hotkey.to_dict(),
            "drag_modifiers": self.drag_modifiers,
            "enable_minimize_hotkey": self.enable_minimize_hotkey,
            "enable_alt_drag": self.enable_alt_drag,
            "auto_start": self.auto_start,
            "start_minimized": self.start_minimized,
            "debug_mode": self.debug_mode,
            "debug_hotkey_verbose": self.debug_hotkey_verbose,
            "debug_altdrag_verbose": self.debug_altdrag_verbose,
            "window_x": self.window_x,
            "window_y": self.window_y,
            "window_width": self.window_width,
            "window_height": self.window_height,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "Settings":
        """Create Settings from dict, using defaults for missing keys"""
        settings = cls()

        if "minimize_hotkey" in data:
            settings.minimize_hotkey = HotkeyConfig.from_dict(data["minimize_hotkey"])
        if "drag_modifiers" in data:
            settings.drag_modifiers = data["drag_modifiers"]
        if "enable_minimize_hotkey" in data:
            settings.enable_minimize_hotkey = data["enable_minimize_hotkey"]
        if "enable_alt_drag" in data:
            settings.enable_alt_drag = data["enable_alt_drag"]
        if "auto_start" in data:
            settings.auto_start = data["auto_start"]
        if "start_minimized" in data:
            settings.start_minimized = data["start_minimized"]
        if "debug_mode" in data:
            settings.debug_mode = data["debug_mode"]
        if "debug_hotkey_verbose" in data:
            settings.debug_hotkey_verbose = data["debug_hotkey_verbose"]
        if "debug_altdrag_verbose" in data:
            settings.debug_altdrag_verbose = data["debug_altdrag_verbose"]
        if "window_x" in data:
            settings.window_x = data["window_x"]
        if "window_y" in data:
            settings.window_y = data["window_y"]
        if "window_width" in data:
            settings.window_width = data["window_width"]
        if "window_height" in data:
            settings.window_height = data["window_height"]

        return settings


class SettingsManager:
    """Manages loading, saving, and accessing settings"""

    def __init__(self, config_path: Optional[Path] = None):
        if config_path is None:
            # Default to config.json in AppData folder
            self.config_path = get_app_data_dir() / "config.json"
        else:
            self.config_path = Path(config_path)

        self._settings: Settings = Settings()
        self._callbacks: List[callable] = []

    @property
    def settings(self) -> Settings:
        return self._settings

    def load(self) -> bool:
        """Load settings from JSON file. Returns True if loaded, False if using defaults."""
        if not self.config_path.exists():
            # First run - save defaults
            self.save()
            return False

        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self._settings = Settings.from_dict(data)
            return True
        except (json.JSONDecodeError, IOError) as e:
            # Corrupted or unreadable - use defaults
            print(f"[WARNING] Failed to load settings: {e}")
            self._settings = Settings()
            return False

    def save(self) -> bool:
        """Save current settings to JSON file. Fails gracefully - app continues working."""
        try:
            # Ensure directory exists
            self.config_path.parent.mkdir(parents=True, exist_ok=True)

            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self._settings.to_dict(), f, indent=2)

            # Notify listeners
            self._notify_change()
            return True
        except (IOError, OSError, PermissionError) as e:
            # Settings won't persist but app continues working
            print(f"[WARNING] Cannot save settings (app will use defaults next run): {e}")
            return False

    def register_callback(self, callback: callable):
        """Register a callback to be notified when settings change"""
        if callback not in self._callbacks:
            self._callbacks.append(callback)

    def unregister_callback(self, callback: callable):
        """Unregister a settings change callback"""
        if callback in self._callbacks:
            self._callbacks.remove(callback)

    def _notify_change(self):
        """Notify all registered callbacks that settings changed"""
        for callback in self._callbacks:
            try:
                callback(self._settings)
            except Exception as e:
                print(f"[ERROR] Settings callback failed: {e}")

    # Convenience methods for common updates
    def update_minimize_hotkey(self, modifiers: List[str], key: str):
        """Update minimize hotkey and save"""
        self._settings.minimize_hotkey = HotkeyConfig(modifiers=modifiers, key=key)
        self.save()

    def update_drag_modifiers(self, modifiers: List[str]):
        """Update alt+drag modifiers and save"""
        self._settings.drag_modifiers = modifiers
        self.save()

    def set_debug_mode(self, enabled: bool):
        """Enable/disable debug mode"""
        self._settings.debug_mode = enabled
        if not enabled:
            # Also disable verbose when main debug is off
            self._settings.debug_hotkey_verbose = False
            self._settings.debug_altdrag_verbose = False
        self.save()

    def set_hotkey_verbose(self, enabled: bool):
        """Enable/disable hotkey verbose logging"""
        self._settings.debug_hotkey_verbose = enabled
        self.save()

    def set_altdrag_verbose(self, enabled: bool):
        """Enable/disable alt+drag verbose logging"""
        self._settings.debug_altdrag_verbose = enabled
        self.save()


# Global singleton instance
_settings_manager: Optional[SettingsManager] = None


def get_settings_manager() -> SettingsManager:
    """Get the global SettingsManager instance"""
    global _settings_manager
    if _settings_manager is None:
        _settings_manager = SettingsManager()
        _settings_manager.load()
    return _settings_manager


def get_settings() -> Settings:
    """Convenience function to get current settings"""
    return get_settings_manager().settings
