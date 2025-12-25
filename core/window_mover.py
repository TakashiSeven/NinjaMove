"""
Window Mover - Alt+Drag functionality

Runs in a separate thread, polls keyboard/mouse state to detect
Alt+LeftClick drag and moves windows accordingly.
"""

import time
from typing import Optional, List, Tuple
from PySide6.QtCore import QThread, Signal, QMutex, QMutexLocker

from core import win32_utils as w32
from debug.logger import get_logger


class WindowMoverThread(QThread):
    """
    Thread that handles Alt+Drag window movement.

    Polls keyboard/mouse state and moves windows when the configured
    modifier keys + left mouse button are held down.
    """

    # Signals for thread-safe communication with GUI
    status_changed = Signal(str)  # "dragging", "idle", "disabled"
    window_moved = Signal(str, tuple, tuple)  # title, from_pos, to_pos
    error_occurred = Signal(str)  # error message

    def __init__(self, parent=None):
        super().__init__(parent)

        # Configuration
        self._modifiers: List[str] = ["alt"]
        self._enabled = True
        self._poll_interval_active = 0.010  # 10ms when dragging (100Hz)
        self._poll_interval_idle = 0.050    # 50ms when idle (20Hz)

        # Thread control
        self._running = False
        self._mutex = QMutex()

        # Drag state
        self._dragging = False
        self._drag_hwnd: Optional[int] = None
        self._drag_start_cursor: Tuple[int, int] = (0, 0)
        self._drag_start_window: Tuple[int, int] = (0, 0)
        self._last_cursor: Tuple[int, int] = (0, 0)

        self._logger = get_logger()

    def set_modifiers(self, modifiers: List[str]):
        """Update the modifier keys (thread-safe)"""
        with QMutexLocker(self._mutex):
            self._modifiers = modifiers.copy()
            self._logger.info(f"Window mover modifiers set to: {modifiers}")

    def set_enabled(self, enabled: bool):
        """Enable/disable the window mover (thread-safe)"""
        with QMutexLocker(self._mutex):
            self._enabled = enabled
            if not enabled:
                self._reset_drag_state()
            self._logger.info(f"Window mover {'enabled' if enabled else 'disabled'}")

    def stop(self):
        """Stop the thread gracefully"""
        self._running = False
        self.wait(1000)  # Wait up to 1 second

    def _reset_drag_state(self):
        """Reset all drag state variables"""
        self._dragging = False
        self._drag_hwnd = None
        self._drag_start_cursor = (0, 0)
        self._drag_start_window = (0, 0)

    def _get_modifiers(self) -> List[str]:
        """Get current modifiers (thread-safe)"""
        with QMutexLocker(self._mutex):
            return self._modifiers.copy()

    def _is_enabled(self) -> bool:
        """Check if enabled (thread-safe)"""
        with QMutexLocker(self._mutex):
            return self._enabled

    def run(self):
        """Main thread loop - polls for Alt+drag"""
        self._running = True
        self._logger.info("Window mover thread started")

        while self._running:
            try:
                if self._is_enabled():
                    self._poll_cycle()
                else:
                    # Disabled - just sleep
                    time.sleep(0.1)

            except Exception as e:
                self._logger.error(f"Window mover error: {e}")
                self.error_occurred.emit(str(e))
                time.sleep(0.1)

        self._logger.info("Window mover thread stopped")

    def _poll_cycle(self):
        """Single poll cycle - check keys and handle dragging"""
        modifiers = self._get_modifiers()

        # Get current state
        cursor_pos = w32.get_cursor_pos()
        modifiers_pressed = w32.are_modifiers_pressed(modifiers)
        lbutton_pressed = w32.is_key_pressed("lbutton")

        # Verbose trace logging (only when enabled)
        if self._logger.is_altdrag_verbose:
            alt_raw = w32.get_key_state_raw("alt")
            lbtn_raw = w32.get_key_state_raw("lbutton")
            self._logger.trace_poll(alt_raw, lbtn_raw, cursor_pos[0], cursor_pos[1])

        # State machine
        if self._dragging:
            # Currently dragging - only left mouse button matters now
            # (Alt initiates drag, but can be released while dragging)
            if not lbutton_pressed:
                # Released mouse button - stop dragging
                self._end_drag()
            else:
                # Continue dragging
                self._continue_drag(cursor_pos)

            time.sleep(self._poll_interval_active)
        else:
            # Not currently dragging
            if modifiers_pressed and lbutton_pressed:
                # Start drag
                self._start_drag(cursor_pos)
                time.sleep(self._poll_interval_active)
            else:
                # Idle
                time.sleep(self._poll_interval_idle)

    def _start_drag(self, cursor_pos: Tuple[int, int]):
        """Begin dragging a window"""
        # Get the foreground window (not window under cursor, to match original behavior)
        hwnd = w32.get_foreground_window()

        if not hwnd:
            self._logger.trace_altdrag("No foreground window")
            return

        # Check if we can move this window
        if not w32.can_move_window(hwnd):
            title = w32.get_window_title(hwnd)
            self._logger.trace_altdrag(f"Cannot move window: {title}")
            return

        # Check for elevated windows
        if w32.is_window_elevated(hwnd) and not w32.is_our_process_elevated():
            title = w32.get_window_title(hwnd)
            self._logger.warning(f"Cannot move elevated window: {title}")
            self.error_occurred.emit(f"Cannot move admin window: {title}")
            return

        # Start tracking
        window_pos = w32.get_window_pos(hwnd)
        title = w32.get_window_title(hwnd)
        class_name = w32.get_window_class(hwnd)

        self._dragging = True
        self._drag_hwnd = hwnd
        self._drag_start_cursor = cursor_pos
        self._drag_start_window = window_pos
        self._last_cursor = cursor_pos

        self._logger.trace_window_target(hwnd, class_name, title)
        self._logger.info(f"Started dragging: '{title}' at {window_pos}")
        self.status_changed.emit("dragging")

    def _continue_drag(self, cursor_pos: Tuple[int, int]):
        """Continue dragging - move window by cursor delta"""
        if not self._drag_hwnd or not w32.is_window_valid(self._drag_hwnd):
            self._end_drag()
            return

        # Calculate delta from drag start
        dx = cursor_pos[0] - self._drag_start_cursor[0]
        dy = cursor_pos[1] - self._drag_start_cursor[1]

        # Calculate new window position
        new_x = self._drag_start_window[0] + dx
        new_y = self._drag_start_window[1] + dy

        # Only move if cursor actually moved (avoid unnecessary SetWindowPos calls)
        if cursor_pos != self._last_cursor:
            # Move the window
            if w32.move_window(self._drag_hwnd, new_x, new_y):
                if self._logger.is_altdrag_verbose:
                    self._logger.trace_altdrag(f"Moved to ({new_x}, {new_y})")
            else:
                self._logger.trace_altdrag(f"Move failed to ({new_x}, {new_y})")

        self._last_cursor = cursor_pos

    def _end_drag(self):
        """End the current drag operation"""
        if self._dragging and self._drag_hwnd:
            title = w32.get_window_title(self._drag_hwnd)
            final_pos = w32.get_window_pos(self._drag_hwnd)

            self._logger.log_window_move(
                title,
                self._drag_start_window,
                final_pos
            )

            self.window_moved.emit(
                title,
                self._drag_start_window,
                final_pos
            )

        self._reset_drag_state()
        self.status_changed.emit("idle")


# Global instance management
_window_mover: Optional[WindowMoverThread] = None


def get_window_mover() -> WindowMoverThread:
    """Get or create the global window mover instance"""
    global _window_mover
    if _window_mover is None:
        _window_mover = WindowMoverThread()
    return _window_mover


def start_window_mover():
    """Start the window mover thread"""
    mover = get_window_mover()
    if not mover.isRunning():
        mover.start()


def stop_window_mover():
    """Stop the window mover thread"""
    global _window_mover
    if _window_mover is not None:
        _window_mover.stop()
        _window_mover = None
