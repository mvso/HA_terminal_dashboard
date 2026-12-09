#!/usr/bin/env python3
"""-------------------------------------------------------------------------------
# Add-on: HAOS Kiosk Display (haoskiosk)
# File: winctl.py
# Version: 1.4.0
# Added by mvso, December 2026 (see README "Based on HAOS-kiosk")

 Small window control tool for the split screen HA console (ha_console.sh).
 Talks to the window manager (Openbox) using the standard EWMH messages, like
 'wmctrl' does ('wmctrl' is not available in the Alpine package repositories).

 Usage:
   winctl.py geometry                     Print screen width and height
   winctl.py list CLASS                   Print ids of windows of an X window class
   winctl.py fullscreen on|off WIN...     Make windows full screen (or not)
   winctl.py move X Y W H WIN...          Move and resize windows
   winctl.py activate WIN                 Raise window and give it the keyboard focus
   winctl.py close WIN...                 Ask windows to close
 WIN is a window id as printed by 'list' (e.g., 0x0040000c).
#----------------------------------------------------------------------------"""
from __future__ import annotations
import sys
from Xlib import X, display, error
from Xlib.protocol import event

SOURCE_PAGER = 2  # EWMH: request comes from a pager/tool (always honored by the window manager)
NET_WM_STATE_REMOVE, NET_WM_STATE_ADD = 0, 1


class WinCtl:
    """EWMH window control."""
    def __init__(self) -> None:
        self.disp = display.Display()
        self.root = self.disp.screen().root

    def atom(self, name: str) -> int:
        return self.disp.intern_atom(name)

    def send(self, win_id: int, msg_type: str, data: list[int]) -> None:
        """Send an EWMH client message about window 'win_id' to the window manager."""
        win = self.disp.create_resource_object("window", win_id)
        ev = event.ClientMessage(window=win, client_type=self.atom(msg_type),
                                 data=(32, (data + [0] * 5)[:5]))
        self.root.send_event(ev, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)

    def geometry(self) -> tuple[int, int]:
        screen = self.disp.screen()
        return screen.width_in_pixels, screen.height_in_pixels

    def list(self, wm_class: str) -> list[int]:
        """Ids of the managed windows whose X window class (or instance name) is 'wm_class'."""
        prop = self.root.get_full_property(self.atom("_NET_CLIENT_LIST"), X.AnyPropertyType)
        wanted = wm_class.lower()
        found = []
        for win_id in (prop.value if prop else []):
            try:
                names = self.disp.create_resource_object("window", win_id).get_wm_class() or ()
            except error.XError:  # Window closed meanwhile
                continue
            if wanted in (n.lower() for n in names):
                found.append(int(win_id))
        return found

    def fullscreen(self, win_id: int, on: bool) -> None:
        if on:
            self.send(win_id, "_NET_WM_STATE",
                      [NET_WM_STATE_ADD, self.atom("_NET_WM_STATE_FULLSCREEN"), 0, SOURCE_PAGER])
        else:  # Also remove maximized state, so the window can be placed freely
            for state1, state2 in (("_NET_WM_STATE_FULLSCREEN", None),
                                   ("_NET_WM_STATE_MAXIMIZED_VERT", "_NET_WM_STATE_MAXIMIZED_HORZ")):
                self.send(win_id, "_NET_WM_STATE",
                          [NET_WM_STATE_REMOVE, self.atom(state1),
                           self.atom(state2) if state2 else 0, SOURCE_PAGER])

    def move(self, win_id: int, x: int, y: int, w: int, h: int) -> None:
        # Flags: gravity 0 (window's own), x/y/width/height given (bits 8-11), source (bits 12-13)
        flags = 0xF00 | (SOURCE_PAGER << 12)
        self.send(win_id, "_NET_MOVERESIZE_WINDOW", [flags, x, y, w, h])

    def activate(self, win_id: int) -> None:
        self.send(win_id, "_NET_ACTIVE_WINDOW", [SOURCE_PAGER, X.CurrentTime, 0])

    def close(self, win_id: int) -> None:
        self.send(win_id, "_NET_CLOSE_WINDOW", [X.CurrentTime, SOURCE_PAGER])


def main(argv: list[str]) -> int:  # pylint: disable=too-many-branches
    usage = __doc__.split("Usage:")[1].split("#---")[0]
    if not argv:
        print(f"Usage:{usage}", file=sys.stderr)
        return 2
    try:
        ctl = WinCtl()
    except (error.DisplayError, error.DisplayNameError) as e:
        print(f"winctl: cannot open display: {e}", file=sys.stderr)
        return 1
    cmd, args = argv[0], argv[1:]
    try:
        if cmd == "geometry" and not args:
            print(*ctl.geometry())
        elif cmd == "list" and len(args) == 1:
            for win_id in ctl.list(args[0]):
                print(hex(win_id))
        elif cmd == "fullscreen" and len(args) >= 2 and args[0] in ("on", "off"):
            for win in args[1:]:
                ctl.fullscreen(int(win, 0), args[0] == "on")
        elif cmd == "move" and len(args) >= 5:
            x, y, w, h = (int(a) for a in args[:4])
            for win in args[4:]:
                ctl.move(int(win, 0), x, y, w, h)
        elif cmd == "activate" and len(args) == 1:
            ctl.activate(int(args[0], 0))
        elif cmd == "close" and args:
            for win in args:
                ctl.close(int(win, 0))
        else:
            print(f"Usage:{usage}", file=sys.stderr)
            return 2
    except ValueError as e:
        print(f"winctl: invalid number: {e}", file=sys.stderr)
        return 2
    ctl.disp.sync()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
