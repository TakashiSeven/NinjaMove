"""
Hotkey Manager - Global hotkey registration and handling

Uses Windows RegisterHotKey API for system-wide hotkey capture.
Uses a hidden window to receive WM_HOTKEY messages.
Hotkeys can be changed at runtime without restarting.
"""

import ctypes
import queue
from ctypes import wintypes
from typing import Optional, Dict, List
from PySide6.QtCore import QObject, Signal, QThread, QTimer
from PySide6.QtWidgets import QApplication

from core import win32_utils as w32
from debug.logger import get_logger

# Windows constants
WM_HOTKEY = 0x0312
WM_DESTROY = 0x0002

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# Set up proper function signatures
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE

user32.RegisterClassExW.argtypes = [ctypes.c_void_p]
user32.RegisterClassExW.restype = wintypes.ATOM

user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HWND, wintypes.HMENU, wintypes.HMODULE, wintypes.LPVOID
]
user32.CreateWindowExW.restype = wintypes.HWND

user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.DestroyWindow.restype = wintypes.BOOL

user32.UnregisterClassW.argtypes = [wintypes.LPCWSTR, wintypes.HMODULE]
user32.UnregisterClassW.restype = wintypes.BOOL

user32.GetMessageW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.GetMessageW.restype = wintypes.BOOL

user32.TranslateMessage.argtypes = [ctypes.c_void_p]
user32.DispatchMessageW.argtypes = [ctypes.c_void_p]

user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.PostMessageW.restype = wintypes.BOOL

user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.DefWindowProcW.restype = wintypes.LPARAM

user32.PostQuitMessage.argtypes = [ctypes.c_int]

user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.RegisterHotKey.restype = wintypes.BOOL

user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
user32.UnregisterHotKey.restype = wintypes.BOOL

kernel32.SetLastError.argtypes = [wintypes.DWORD]
kernel32.SetLastError.restype = None

kernel32.GetLastError.argtypes = []
kernel32.GetLastError.restype = wintypes.DWORD

# Window procedure callback type
WNDPROC = ctypes.WINFUNCTYPE(wintypes.LPARAM, wintypes.HWND, wintypes.UINT,
                              wintypes.WPARAM, wintypes.LPARAM)


# Custom message for registering hotkeys from within the thread
WM_USER = 0x0400
WM_REGISTER_HOTKEY = WM_USER + 1
WM_UNREGISTER_HOTKEY = WM_USER + 2


class HotkeyThread(QThread):
    """
    Thread that creates a hidden window to receive hotkey messages.
    Hotkeys MUST be registered from the thread that owns the window.
    """

    hotkey_received = Signal(int)  # hotkey_id
    registration_result = Signal(int, bool, int)  # hotkey_id, success, error

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hwnd = None
        self._running = False
        self._hotkey_callback = None
        self._pending_registrations = queue.Queue()
        self._wndproc_ref = None  # Keep reference to prevent GC

    def set_callback(self, callback):
        """Set the callback for hotkey events"""
        self._hotkey_callback = callback

    def get_hwnd(self):
        """Get the hidden window handle (for registering hotkeys)"""
        return self._hwnd

    def request_register(self, hotkey_id: int, mod_flags: int, vk_code: int):
        """Request hotkey registration (thread-safe, will be processed in message loop)"""
        self._pending_registrations.put(('register', hotkey_id, mod_flags, vk_code))
        # Wake up the message loop
        if self._hwnd:
            user32.PostMessageW(self._hwnd, WM_REGISTER_HOTKEY, 0, 0)

    def request_unregister(self, hotkey_id: int):
        """Request hotkey unregistration (thread-safe)"""
        self._pending_registrations.put(('unregister', hotkey_id, 0, 0))
        if self._hwnd:
            user32.PostMessageW(self._hwnd, WM_UNREGISTER_HOTKEY, 0, 0)

    def stop(self):
        """Stop the thread"""
        self._running = False
        if self._hwnd:
            user32.PostMessageW(self._hwnd, WM_DESTROY, 0, 0)
        self.wait(1000)

    def _process_pending_registrations(self):
        """Process any pending hotkey registrations (called from message loop thread)"""
        while not self._pending_registrations.empty():
            try:
                action, hotkey_id, mod_flags, vk_code = self._pending_registrations.get_nowait()

                if action == 'register':
                    get_logger().trace_hotkey(f"[THREAD] Registering hotkey in worker thread: id={hotkey_id} mod=0x{mod_flags:04X} vk=0x{vk_code:02X}")
                    kernel32.SetLastError(0)
                    result = user32.RegisterHotKey(self._hwnd, hotkey_id, mod_flags, vk_code)
                    error = kernel32.GetLastError()
                    get_logger().trace_hotkey(f"[THREAD] RegisterHotKey result: {result}, error: {error}")
                    self.registration_result.emit(hotkey_id, bool(result), error)

                elif action == 'unregister':
                    get_logger().trace_hotkey(f"[THREAD] Unregistering hotkey: id={hotkey_id}")
                    user32.UnregisterHotKey(self._hwnd, hotkey_id)

            except queue.Empty:
                break

    def run(self):
        """Create hidden window and run message loop"""
        self._running = True

        # Define window class
        wc = WNDCLASSEX()
        wc.cbSize = ctypes.sizeof(WNDCLASSEX)
        # Keep reference to prevent garbage collection
        self._wndproc_ref = WNDPROC(self._wnd_proc)
        wc.lpfnWndProc = self._wndproc_ref
        wc.hInstance = kernel32.GetModuleHandleW(None)
        wc.lpszClassName = "NinjaMove_HotkeyWindow"

        # Register class
        atom = user32.RegisterClassExW(ctypes.byref(wc))
        if not atom:
            get_logger().error(f"Failed to register window class: {kernel32.GetLastError()}")
            return

        # Create hidden window
        self._hwnd = user32.CreateWindowExW(
            0,  # dwExStyle
            wc.lpszClassName,
            "NinjaMove Hotkey Receiver",
            0,  # dwStyle
            0, 0, 0, 0,  # x, y, width, height
            None,  # hWndParent
            None,  # hMenu
            wc.hInstance,
            None  # lpParam
        )

        if not self._hwnd:
            get_logger().error(f"Failed to create hidden window: {kernel32.GetLastError()}")
            return

        get_logger().debug(f"Hotkey window created: hwnd=0x{self._hwnd:08X}")
        get_logger().trace_hotkey_window(self._hwnd, "Window created, entering message loop")
        get_logger().trace_hotkey(f"[THREAD] Hotkey window created in thread, hwnd=0x{self._hwnd:08X}")

        # Message loop
        msg = MSG()
        loop_count = 0
        while self._running:
            result = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if result == 0 or result == -1:
                get_logger().trace_hotkey(f"Message loop exit: result={result}")
                break
            loop_count += 1
            if loop_count <= 5 or loop_count % 100 == 0:
                get_logger().trace_hotkey(f"Message loop iteration {loop_count}, msg=0x{msg.message:04X}")
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        # Cleanup
        if self._hwnd:
            user32.DestroyWindow(self._hwnd)
            self._hwnd = None
        user32.UnregisterClassW(wc.lpszClassName, wc.hInstance)

    def _wnd_proc(self, hwnd, msg, wparam, lparam):
        """Window procedure for the hidden window"""
        if msg == WM_REGISTER_HOTKEY or msg == WM_UNREGISTER_HOTKEY:
            # Process pending registrations from within this thread
            self._process_pending_registrations()
            return 0
        elif msg == WM_HOTKEY:
            hotkey_id = wparam
            get_logger().trace_hotkey_message("WM_HOTKEY", wparam, lparam)
            get_logger().trace_hotkey(f"Hotkey triggered! id={hotkey_id}")
            self.hotkey_received.emit(hotkey_id)
            return 0
        elif msg == WM_DESTROY:
            get_logger().trace_hotkey("WM_DESTROY received")
            self._running = False
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


# WNDCLASSEX structure
class WNDCLASSEX(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HMODULE),
        ("hIcon", wintypes.HANDLE),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HANDLE),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
        ("hIconSm", wintypes.HANDLE),
    ]


# MSG structure
class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("message", wintypes.UINT),
        ("wParam", wintypes.WPARAM),
        ("lParam", wintypes.LPARAM),
        ("time", wintypes.DWORD),
        ("pt", wintypes.POINT),
    ]


class HotkeyManager(QObject):
    """
    Manages global hotkey registration and callbacks.

    Hotkeys are registered with Windows and trigger signals when pressed.
    Supports runtime changes (unregister old, register new).
    """

    # Signal emitted when any hotkey is triggered
    hotkey_triggered = Signal(str)  # action name

    # Specific action signals
    minimize_triggered = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self._logger = get_logger()
        self._hotkeys: Dict[int, str] = {}  # id -> action name
        self._next_id = 1
        self._thread: Optional[HotkeyThread] = None
        self._pending_registrations: List[tuple] = []  # [(action, mods, key), ...]
        self._pending_results: Dict[int, tuple] = {}  # hotkey_id -> (action, modifiers, key)

        # Current registrations for each action
        self._registrations: Dict[str, int] = {}  # action -> hotkey_id

    def start(self):
        """Start the hotkey thread"""
        if self._thread is None:
            self._thread = HotkeyThread()
            self._thread.hotkey_received.connect(self._on_hotkey)
            self._thread.registration_result.connect(self._on_registration_result)
            self._thread.start()

            # Wait a bit for window to be created, then register pending hotkeys
            QTimer.singleShot(100, self._register_pending)

    def stop(self):
        """Stop the hotkey thread"""
        if self._thread:
            # Unregister all hotkeys first
            self.unregister_all()
            self._thread.stop()
            self._thread = None

    def _register_pending(self):
        """Register any pending hotkey registrations"""
        for action, modifiers, key in self._pending_registrations:
            self._do_register(action, modifiers, key)
        self._pending_registrations.clear()

    def _on_hotkey(self, hotkey_id: int):
        """Called when a hotkey is triggered"""
        self._logger.trace_hotkey(f"_on_hotkey called with id={hotkey_id}")
        self._logger.trace_hotkey(f"Known hotkeys: {self._hotkeys}")

        if hotkey_id in self._hotkeys:
            action = self._hotkeys[hotkey_id]
            self._logger.trace_hotkey(f"Found action: {action}")
            self._logger.log_hotkey_trigger(action)
            self.hotkey_triggered.emit(action)

            # Emit specific signal
            if action == "minimize":
                self._logger.trace_hotkey("Emitting minimize_triggered signal")
                self.minimize_triggered.emit()
        else:
            self._logger.trace_hotkey(f"Unknown hotkey_id: {hotkey_id}")

    def register_hotkey(self, action: str, modifiers: List[str], key: str) -> bool:
        """
        Register a global hotkey for an action.

        Args:
            action: Action name (e.g., "minimize")
            modifiers: List of modifiers ["ctrl", "shift", "alt", "win"]
            key: Key name (e.g., "space", "a", "f1")

        Returns:
            True if registration succeeded (or pending)
        """
        # If thread not ready, queue the registration
        if self._thread is None or self._thread.get_hwnd() is None:
            self._pending_registrations.append((action, modifiers, key))
            return True

        return self._do_register(action, modifiers, key)

    def _do_register(self, action: str, modifiers: List[str], key: str) -> bool:
        """Actually register the hotkey (now via worker thread)"""
        self._logger.trace_hotkey(f"Attempting to register: action={action} mods={modifiers} key={key}")

        # Unregister existing hotkey for this action
        self.unregister_action(action)

        # Get virtual key code
        vk_code = w32.get_vk_code(key)
        if vk_code is None:
            self._logger.error(f"Unknown key: {key}")
            self._logger.trace_hotkey(f"FAILED: Unknown key '{key}'")
            return False

        self._logger.trace_hotkey(f"VK code for '{key}': 0x{vk_code:02X}")

        # Get modifier flags
        mod_flags = w32.get_mod_flags(modifiers)
        self._logger.trace_hotkey(f"Modifier flags: 0x{mod_flags:04X}")

        # Generate unique ID
        hotkey_id = self._next_id
        self._next_id += 1

        # Check thread is ready
        if self._thread is None or self._thread.get_hwnd() is None:
            self._logger.error("Cannot register hotkey: thread/window not ready")
            return False

        # Store pending info - will be confirmed via signal
        self._hotkeys[hotkey_id] = action
        self._registrations[action] = hotkey_id
        self._pending_results[hotkey_id] = (action, modifiers, key)

        # Request registration from worker thread
        self._logger.trace_hotkey(f"[MAIN] Requesting hotkey registration: id={hotkey_id} mod=0x{mod_flags:04X} vk=0x{vk_code:02X}")
        self._thread.request_register(hotkey_id, mod_flags, vk_code)

        # For now, assume success - result will be confirmed via signal
        mod_str = "+".join(m.capitalize() for m in modifiers)
        key_str = key.upper() if len(key) == 1 else key.capitalize()
        self._logger.info(f"Requested hotkey: {mod_str}+{key_str} -> {action}")
        return True

    def _on_registration_result(self, hotkey_id: int, success: bool, error: int):
        """Handle registration result from worker thread"""
        if hotkey_id not in self._pending_results:
            return

        action, modifiers, key = self._pending_results.pop(hotkey_id)
        mod_str = "+".join(m.capitalize() for m in modifiers)
        key_str = key.upper() if len(key) == 1 else key.capitalize()
        hotkey_str = f"{mod_str}+{key_str}"

        if success:
            self._logger.info(f"Hotkey registered successfully: {hotkey_str} -> {action}")
        else:
            # Registration failed - clean up
            if hotkey_id in self._hotkeys:
                del self._hotkeys[hotkey_id]
            if action in self._registrations:
                del self._registrations[action]

            if error == 1408:  # ERROR_HOTKEY_ALREADY_REGISTERED
                self._logger.error(
                    f"Hotkey {hotkey_str} is already registered by another app. "
                    f"Try a different hotkey combination."
                )
            else:
                self._logger.error(f"Failed to register hotkey {hotkey_str}: error {error}")

    def unregister_action(self, action: str) -> bool:
        """Unregister the hotkey for a specific action"""
        if action not in self._registrations:
            return True  # Nothing to unregister

        hotkey_id = self._registrations[action]

        # Request unregistration via worker thread
        if self._thread:
            self._thread.request_unregister(hotkey_id)

        # Clean up our tracking
        if hotkey_id in self._hotkeys:
            del self._hotkeys[hotkey_id]
        del self._registrations[action]

        self._logger.debug(f"Unregistered hotkey for {action}")
        return True

    def unregister_all(self):
        """Unregister all hotkeys"""
        for action in list(self._registrations.keys()):
            self.unregister_action(action)

    def is_action_registered(self, action: str) -> bool:
        """Check if an action has a registered hotkey"""
        return action in self._registrations

    def update_minimize_hotkey(self, modifiers: List[str], key: str) -> bool:
        """Convenience method to update the minimize hotkey"""
        return self.register_hotkey("minimize", modifiers, key)


# Hotkey action handlers
def handle_minimize():
    """Handle the minimize hotkey - minimize the foreground window"""
    get_logger().trace_hotkey("handle_minimize() called")
    hwnd = w32.get_foreground_window()
    get_logger().trace_hotkey(f"Foreground window: hwnd={f'0x{hwnd:08X}' if hwnd else 'None'}")

    if hwnd:
        title = w32.get_window_title(hwnd)
        class_name = w32.get_window_class(hwnd) if hasattr(w32, 'get_window_class') else "unknown"
        get_logger().trace_hotkey(f"Window: title='{title}' class='{class_name}'")

        result = w32.minimize_window(hwnd)
        get_logger().trace_hotkey(f"minimize_window() returned: {result}")

        if result:
            get_logger().info(f"Minimized window: {title}")
        else:
            get_logger().warning(f"Failed to minimize: {title}")
    else:
        get_logger().trace_hotkey("No foreground window found")


# Global instance
_hotkey_manager: Optional[HotkeyManager] = None


def get_hotkey_manager() -> HotkeyManager:
    """Get the global hotkey manager instance"""
    global _hotkey_manager
    if _hotkey_manager is None:
        _hotkey_manager = HotkeyManager()
    return _hotkey_manager


def setup_hotkey_manager(app: QApplication):
    """Set up the hotkey manager with the application"""
    manager = get_hotkey_manager()
    manager.start()

    # Connect minimize handler
    manager.minimize_triggered.connect(handle_minimize)

    return manager


def shutdown_hotkey_manager():
    """Clean up hotkey manager"""
    global _hotkey_manager
    if _hotkey_manager is not None:
        _hotkey_manager.stop()
        _hotkey_manager = None
