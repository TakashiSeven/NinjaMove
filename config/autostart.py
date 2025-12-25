"""
Auto-start Management

Manages Windows startup registry entry for the application.
"""

import sys
import winreg
from pathlib import Path
from debug.logger import get_logger

REGISTRY_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_NAME = "NinjaMove"


def get_executable_path() -> str:
    """Get the path to the executable/script for autostart"""
    if getattr(sys, 'frozen', False):
        # Running as compiled exe
        return sys.executable
    else:
        # Running as script - use pythonw to avoid console
        python_path = sys.executable.replace("python.exe", "pythonw.exe")
        script_path = Path(__file__).parent.parent / "ninjamove.py"
        return f'"{python_path}" "{script_path}"'


def is_autostart_enabled() -> bool:
    """Check if autostart is currently enabled"""
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            REGISTRY_KEY,
            0,
            winreg.KEY_READ
        )
        try:
            winreg.QueryValueEx(key, APP_NAME)
            return True
        except FileNotFoundError:
            return False
        finally:
            winreg.CloseKey(key)
    except Exception:
        return False


def set_autostart(enabled: bool) -> bool:
    """Enable or disable autostart"""
    logger = get_logger()

    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            REGISTRY_KEY,
            0,
            winreg.KEY_SET_VALUE
        )

        try:
            if enabled:
                exe_path = get_executable_path()
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, exe_path)
                logger.info(f"Auto-start enabled: {exe_path}")
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                    logger.info("Auto-start disabled")
                except FileNotFoundError:
                    pass  # Already not set

            return True
        finally:
            winreg.CloseKey(key)

    except Exception as e:
        logger.error(f"Failed to set autostart: {e}")
        return False
