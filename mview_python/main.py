"""
MView Studio - Windows Companion & OLED Streamer
Main Entry Point
"""

import sys
import os
import argparse

# Add root folder to sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gui.app_window import MViewAppWindow


def main():
    parser = argparse.ArgumentParser(description="MView Studio - Windows OLED Streamer & Companion")
    parser.add_argument("--port", type=str, default=None, help="Serial COM port to connect immediately")
    parser.add_argument("--baud", type=int, default=115200, help="Baud rate (default: 115200)")
    parser.add_argument("--floating", action="store_true", help="Launch directly into floating Mini-OLED mode")

    args = parser.parse_args()

    app = MViewAppWindow()

    # Handle direct connection if port argument provided
    if args.port:
        app.device_comm.connect_serial(args.port, args.baud)

    # Launch floating HUD directly if requested
    if args.floating:
        app.floating_oled.show(app)

    # Ensure window is visible and focused on launch
    app.deiconify()
    app.lift()
    app.focus_force()

    app.mainloop()


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    main()
