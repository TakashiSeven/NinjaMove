#!/usr/bin/env python3
"""
NinjaMove - Alt+Drag Window Manager for Windows

A lightweight window manager for Windows that provides:
- Alt+Drag window movement (like Linux/KDE)
- Global minimize hotkey

Usage:
    python ninjamove.py           # Normal start
    pythonw ninjamove.py          # Run without console window
"""

import sys
import signal
import argparse


def _shutdown_handler(sig, frame):
    """Handle Ctrl+C gracefully"""
    print("\n[OK] NinjaMove stopped (Ctrl+C)")
    sys.exit(0)


def main():
    """Main entry point"""
    # Handle Ctrl+C gracefully
    signal.signal(signal.SIGINT, _shutdown_handler)

    parser = argparse.ArgumentParser(
        description="NinjaMove - Alt+Drag Window Manager for Windows"
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug logging"
    )
    args = parser.parse_args()

    try:
        # Import and run
        from app import run_app
        return run_app(debug_mode=args.debug)
    except KeyboardInterrupt:
        print("\n[OK] Stopped")
        return 0


if __name__ == "__main__":
    sys.exit(main())
