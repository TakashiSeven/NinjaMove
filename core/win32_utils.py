"""
Win32 API Utilities

Wrappers around pywin32 for window manipulation, key state detection, etc.
"""

import ctypes
from ctypes import wintypes
from typing import Tuple, Optional, List
import win32api
import win32gui
import win32con
import win32process

from debug.logger import get_logger


# Virtual key codes for modifiers
VK_CODES = {
    "ctrl": win32con.VK_CONTROL,
    "shift": win32con.VK_SHIFT,
    "alt": win32con.VK_MENU,
    "win": win32con.VK_LWIN,
    "lbutton": win32con.VK_LBUTTON,
    "rbutton": win32con.VK_RBUTTON,
    "mbutton": win32con.VK_MBUTTON,
    "space": win32con.VK_SPACE,
    "escape": win32con.VK_ESCAPE,
    "return": win32con.VK_RETURN,
    "tab": win32con.VK_TAB,
}

# Add letter keys
for i, char in enumerate("abcdefghijklmnopqrstuvwxyz"):
    VK_CODES[char] = ord(char.upper())

# Add number keys
for i in range(10):
    VK_CODES[str(i)] = ord(str(i))

# Add function keys
for i in range(1, 13):
    VK_CODES[f"f{i}"] = win32con.VK_F1 + (i - 1)


# Hotkey modifier flags
MOD_FLAGS = {
    "alt": win32con.MOD_ALT,
    "ctrl": win32con.MOD_CONTROL,
    "shift": win32con.MOD_SHIFT,
    "win": win32con.MOD_WIN,
}


def get_vk_code(key: str) -> Optional[int]:
    """Get virtual key code for a key name"""
    return VK_CODES.get(key.lower())


def get_mod_flags(modifiers: List[str]) -> int:
    """Convert modifier list to combined MOD_* flags"""
    flags = 0
    for mod in modifiers:
        if mod.lower() in MOD_FLAGS:
            flags |= MOD_FLAGS[mod.lower()]
    return flags


def is_key_pressed(key: str) -> bool:
    """Check if a key is currently pressed"""
    vk_code = get_vk_code(key)
    if vk_code is None:
        return False
    # High bit (0x8000) indicates key is currently down
    return bool(win32api.GetAsyncKeyState(vk_code) & 0x8000)


def are_modifiers_pressed(modifiers: List[str]) -> bool:
    """Check if all specified modifiers are pressed"""
    for mod in modifiers:
        if not is_key_pressed(mod):
            return False
    return True


def get_key_state_raw(key: str) -> int:
    """Get raw key state value for debugging"""
    vk_code = get_vk_code(key)
    if vk_code is None:
        return 0
    return win32api.GetAsyncKeyState(vk_code)


def get_cursor_pos() -> Tuple[int, int]:
    """Get current cursor position"""
    return win32gui.GetCursorPos()


def get_foreground_window() -> int:
    """Get the handle of the foreground (active) window"""
    return win32gui.GetForegroundWindow()


def get_window_at_cursor() -> int:
    """Get the window handle under the cursor"""
    pos = get_cursor_pos()
    return win32gui.WindowFromPoint(pos)


def get_window_rect(hwnd: int) -> Tuple[int, int, int, int]:
    """Get window rectangle (left, top, right, bottom)"""
    try:
        return win32gui.GetWindowRect(hwnd)
    except Exception:
        return (0, 0, 0, 0)


def get_window_pos(hwnd: int) -> Tuple[int, int]:
    """Get window position (left, top)"""
    rect = get_window_rect(hwnd)
    return (rect[0], rect[1])


def get_window_size(hwnd: int) -> Tuple[int, int]:
    """Get window size (width, height)"""
    rect = get_window_rect(hwnd)
    return (rect[2] - rect[0], rect[3] - rect[1])


def get_window_title(hwnd: int) -> str:
    """Get window title text"""
    try:
        return win32gui.GetWindowText(hwnd)
    except Exception:
        return ""


def get_window_class(hwnd: int) -> str:
    """Get window class name"""
    try:
        return win32gui.GetClassName(hwnd)
    except Exception:
        return ""


def set_window_pos(hwnd: int, x: int, y: int, width: int = 0, height: int = 0,
                   flags: int = win32con.SWP_NOSIZE | win32con.SWP_NOZORDER) -> bool:
    """Move/resize a window. Returns True on success."""
    try:
        win32gui.SetWindowPos(hwnd, 0, x, y, width, height, flags)
        return True
    except Exception as e:
        get_logger().warning(f"SetWindowPos failed: {e}")
        return False


def move_window(hwnd: int, x: int, y: int) -> bool:
    """Move a window to a new position (keep size)"""
    return set_window_pos(hwnd, x, y, flags=win32con.SWP_NOSIZE | win32con.SWP_NOZORDER)


def minimize_window(hwnd: int) -> bool:
    """Minimize a window"""
    try:
        win32gui.PostMessage(hwnd, win32con.WM_SYSCOMMAND, win32con.SC_MINIMIZE, 0)
        return True
    except Exception as e:
        get_logger().warning(f"Minimize failed: {e}")
        return False


def is_window_valid(hwnd: int) -> bool:
    """Check if a window handle is valid"""
    return win32gui.IsWindow(hwnd) if hwnd else False


def is_window_visible(hwnd: int) -> bool:
    """Check if a window is visible"""
    try:
        return win32gui.IsWindowVisible(hwnd)
    except Exception:
        return False


def is_window_minimized(hwnd: int) -> bool:
    """Check if a window is minimized (iconic)"""
    try:
        return win32gui.IsIconic(hwnd)
    except Exception:
        return False


def is_window_maximized(hwnd: int) -> bool:
    """Check if a window is maximized"""
    try:
        style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
        return bool(style & win32con.WS_MAXIMIZE)
    except Exception:
        return False


def can_move_window(hwnd: int) -> bool:
    """Check if we can move this window (not minimized, valid, etc.)"""
    if not is_window_valid(hwnd):
        return False
    if is_window_minimized(hwnd):
        return False
    # Maximized windows can be moved (will restore)
    return True


def is_window_elevated(hwnd: int) -> bool:
    """
    Check if a window belongs to an elevated (admin) process.
    If the target is elevated and we're not, we can't move it.
    """
    try:
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        # Try to open the process - this will fail if elevated and we're not
        handle = ctypes.windll.kernel32.OpenProcess(0x0400, False, pid)  # PROCESS_QUERY_INFORMATION
        if handle:
            ctypes.windll.kernel32.CloseHandle(handle)
            return False  # We could open it, so it's not elevated (or we're elevated too)
        return True  # Couldn't open, likely elevated
    except Exception:
        return False  # Assume not elevated on error


def is_our_process_elevated() -> bool:
    """Check if our own process is running elevated (as admin)"""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False


def get_desktop_rect() -> Tuple[int, int, int, int]:
    """Get the desktop work area (excludes taskbar)"""
    try:
        return win32gui.GetWindowRect(win32gui.GetDesktopWindow())
    except Exception:
        return (0, 0, 1920, 1080)  # Fallback


def force_foreground(hwnd: int) -> bool:
    """Force a window to the foreground (handles focus stealing prevention)"""
    try:
        # Get thread IDs
        foreground_hwnd = get_foreground_window()
        if foreground_hwnd == hwnd:
            return True

        our_thread = win32api.GetCurrentThreadId()
        fg_thread = win32process.GetWindowThreadProcessId(foreground_hwnd)[0]

        if our_thread != fg_thread:
            # Attach to foreground thread's input
            ctypes.windll.user32.AttachThreadInput(our_thread, fg_thread, True)
            win32gui.SetForegroundWindow(hwnd)
            ctypes.windll.user32.AttachThreadInput(our_thread, fg_thread, False)
        else:
            win32gui.SetForegroundWindow(hwnd)

        return True
    except Exception as e:
        get_logger().warning(f"force_foreground failed: {e}")
        return False


# Single instance check
_mutex_handle = None


def create_single_instance_mutex(name: str = "NinjaMove_SingleInstance") -> bool:
    """
    Create a named mutex to prevent multiple instances.
    Returns True if this is the first instance, False if already running.
    """
    global _mutex_handle

    kernel32 = ctypes.windll.kernel32
    _mutex_handle = kernel32.CreateMutexW(None, False, name)

    if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        return False
    return True


def release_single_instance_mutex():
    """Release the single instance mutex"""
    global _mutex_handle
    if _mutex_handle:
        ctypes.windll.kernel32.CloseHandle(_mutex_handle)
        _mutex_handle = None
