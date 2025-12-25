"""
Multi-Level Debug Logging System

Level 1: General Debug Mode
    - Logs hotkey triggers, window moves, errors, settings changes
    - Enabled via settings checkbox or --debug CLI flag

Level 2a: Hotkey Verbose Logging
    - Logs hotkey registration, message loop, WM_HOTKEY events
    - For investigating hotkey issues

Level 2b: Alt+Drag Verbose Logging
    - Logs every poll cycle (very spammy)
    - For investigating Alt+drag issues
"""

import logging
import os
import sys
from pathlib import Path
from typing import Optional


# Custom log levels
TRACE = 5  # Below DEBUG (10)
logging.addLevelName(TRACE, "TRACE")

# Max log file size (3MB) - truncates to 0 when exceeded
MAX_LOG_SIZE = 3 * 1024 * 1024


class TruncatingFileHandler(logging.FileHandler):
    """File handler that truncates to 0 bytes when max size exceeded"""

    def __init__(self, filename, max_bytes=MAX_LOG_SIZE, **kwargs):
        self.max_bytes = max_bytes
        super().__init__(filename, **kwargs)
        # Check size on init and truncate if needed
        self._check_and_truncate()

    def _check_and_truncate(self):
        """Truncate file to 0 if it exceeds max size"""
        try:
            if os.path.exists(self.baseFilename):
                size = os.path.getsize(self.baseFilename)
                if size > self.max_bytes:
                    # Close, truncate, reopen
                    self.close()
                    with open(self.baseFilename, 'w', encoding='utf-8') as f:
                        f.write(f"[LOG TRUNCATED - was {size} bytes, max {self.max_bytes}]\n")
                    self.stream = self._open()
        except OSError:
            pass

    def emit(self, record):
        """Emit a record, checking size periodically"""
        super().emit(record)
        # Check every ~100 writes (avoid constant stat calls)
        if hasattr(self, '_write_count'):
            self._write_count += 1
            if self._write_count >= 100:
                self._write_count = 0
                self._check_and_truncate()
        else:
            self._write_count = 0


class NinjaMoveLogger:
    """Application logger with two-level debug system"""

    def __init__(self):
        self._logger = logging.getLogger("ninjamove")
        self._logger.setLevel(logging.DEBUG)
        self._logger.handlers.clear()

        # State
        self._debug_mode = False
        self._altdrag_verbose = False
        self._hotkey_verbose = False
        self._file_handler: Optional[logging.Handler] = None

        # Console handler (always active for errors)
        self._console_handler = logging.StreamHandler(sys.stdout)
        self._console_handler.setLevel(logging.WARNING)
        self._console_handler.setFormatter(self._get_formatter())
        self._logger.addHandler(self._console_handler)

    def _get_formatter(self) -> logging.Formatter:
        return logging.Formatter(
            "[%(asctime)s.%(msecs)03d] [%(levelname)s] %(message)s",
            datefmt="%H:%M:%S"
        )

    def _get_log_path(self) -> Path:
        """Get log file path in AppData folder"""
        from config.settings import get_app_data_dir
        log_dir = get_app_data_dir()
        log_dir.mkdir(parents=True, exist_ok=True)
        return log_dir / "debug.log"

    def set_debug_mode(self, enabled: bool):
        """Enable/disable general debug mode"""
        self._debug_mode = enabled

        if enabled:
            # Lower console level to show INFO and DEBUG
            self._console_handler.setLevel(logging.DEBUG)

            # Add file handler (truncates at 2MB)
            if self._file_handler is None:
                try:
                    log_path = self._get_log_path()
                    self._file_handler = TruncatingFileHandler(
                        log_path,
                        max_bytes=MAX_LOG_SIZE,
                        encoding='utf-8'
                    )
                    self._file_handler.setLevel(logging.DEBUG)
                    self._file_handler.setFormatter(self._get_formatter())
                    self._logger.addHandler(self._file_handler)
                except (OSError, PermissionError) as e:
                    # Can't create log file - continue without file logging
                    print(f"[WARNING] Cannot create log file: {e}")

            self.info("Debug mode ENABLED")
        else:
            # Raise console level back to warnings only
            self._console_handler.setLevel(logging.WARNING)

            # Remove file handler
            if self._file_handler is not None:
                self._logger.removeHandler(self._file_handler)
                self._file_handler.close()
                self._file_handler = None

            self._altdrag_verbose = False
            self._hotkey_verbose = False

    def set_altdrag_verbose(self, enabled: bool):
        """Enable/disable alt+drag verbose (trace) logging"""
        if enabled and not self._debug_mode:
            # Can't enable verbose without debug mode
            return

        self._altdrag_verbose = enabled
        if enabled:
            self.info("Alt+Drag verbose logging ENABLED (spammy!)")
        else:
            self.info("Alt+Drag verbose logging DISABLED")

    def set_hotkey_verbose(self, enabled: bool):
        """Enable/disable hotkey verbose (trace) logging"""
        if enabled and not self._debug_mode:
            # Can't enable verbose without debug mode
            return

        self._hotkey_verbose = enabled
        if enabled:
            self.info("Hotkey verbose logging ENABLED")
        else:
            self.info("Hotkey verbose logging DISABLED")

    @property
    def is_debug_enabled(self) -> bool:
        return self._debug_mode

    @property
    def is_altdrag_verbose(self) -> bool:
        return self._altdrag_verbose and self._debug_mode

    @property
    def is_hotkey_verbose(self) -> bool:
        return self._hotkey_verbose and self._debug_mode

    # Standard logging methods
    def info(self, msg: str):
        """Info level - general informational messages"""
        if self._debug_mode:
            self._logger.info(msg)

    def debug(self, msg: str):
        """Debug level - detailed debug info"""
        if self._debug_mode:
            self._logger.debug(msg)

    def warning(self, msg: str):
        """Warning level - always shown"""
        self._logger.warning(msg)

    def error(self, msg: str):
        """Error level - always shown"""
        self._logger.error(msg)

    def critical(self, msg: str):
        """Critical level - always shown"""
        self._logger.critical(msg)

    # Hotkey specific trace logging
    def trace_hotkey(self, msg: str):
        """Trace level - only when hotkey verbose is enabled"""
        if self._hotkey_verbose:
            self._logger.log(TRACE, f"[HOTKEY] {msg}")

    def trace_hotkey_register(self, action: str, modifiers: list, key: str, result: bool, error: int = 0):
        """Log hotkey registration attempt"""
        if self._hotkey_verbose:
            mod_str = "+".join(m.upper() for m in modifiers)
            key_str = key.upper() if len(key) == 1 else key.capitalize()
            status = "OK" if result else f"FAILED (error={error})"
            self._logger.log(TRACE, f"[HOTKEY] Register {mod_str}+{key_str} -> {action}: {status}")

    def trace_hotkey_message(self, msg_type: str, wparam: int, lparam: int):
        """Log WM_HOTKEY message received"""
        if self._hotkey_verbose:
            self._logger.log(TRACE, f"[HOTKEY] Message: {msg_type} wparam=0x{wparam:04X} lparam=0x{lparam:08X}")

    def trace_hotkey_window(self, hwnd: int, msg: str):
        """Log hotkey window events"""
        if self._hotkey_verbose:
            self._logger.log(TRACE, f"[HOTKEY] Window 0x{hwnd:08X}: {msg}")

    # Alt+Drag specific trace logging
    def trace_altdrag(self, msg: str):
        """Trace level - only when alt+drag verbose is enabled"""
        if self._altdrag_verbose:
            self._logger.log(TRACE, msg)

    def trace_poll(self, alt_state: int, lbtn_state: int, cursor_x: int, cursor_y: int):
        """Log poll cycle data (very verbose)"""
        if self._altdrag_verbose:
            self._logger.log(
                TRACE,
                f"Poll: Alt=0x{alt_state:04X} LBtn=0x{lbtn_state:04X} Cursor=({cursor_x},{cursor_y})"
            )

    def trace_window_target(self, hwnd: int, class_name: str, title: str):
        """Log target window info"""
        if self._altdrag_verbose:
            self._logger.log(
                TRACE,
                f"Target: hwnd=0x{hwnd:08X} class='{class_name}' title='{title}'"
            )

    # Action logging (shown when debug mode is on)
    def log_window_move(self, title: str, from_pos: tuple, to_pos: tuple):
        """Log a window move action"""
        if self._debug_mode:
            self._logger.info(
                f"Alt+Drag: Moving '{title}' from {from_pos} to {to_pos}"
            )

    def log_hotkey_trigger(self, action: str):
        """Log a hotkey trigger"""
        if self._debug_mode:
            self._logger.info(f"Hotkey triggered: {action}")

    def log_settings_change(self, setting: str, value):
        """Log a settings change"""
        if self._debug_mode:
            self._logger.debug(f"Settings changed: {setting} = {value}")


# Global singleton
_logger: Optional[NinjaMoveLogger] = None


def get_logger() -> NinjaMoveLogger:
    """Get the global logger instance"""
    global _logger
    if _logger is None:
        _logger = NinjaMoveLogger()
    return _logger


# Convenience functions
def info(msg: str):
    get_logger().info(msg)

def debug(msg: str):
    get_logger().debug(msg)

def warning(msg: str):
    get_logger().warning(msg)

def error(msg: str):
    get_logger().error(msg)

def trace_altdrag(msg: str):
    get_logger().trace_altdrag(msg)
