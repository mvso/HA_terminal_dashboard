"""-------------------------------------------------------------------------------
# Add-on: HAOS Kiosk Display (haoskiosk)
# File: command_security.py
# Version: 1.4.0
# Copyright Jeff Kosowsky
# Date: April 2026
# Modified by mvso, December 2026: security hardening (see README "Based on HAOS-kiosk")

 Shared security checks for user-supplied shell commands, used by both
 'rest_server.py' (REST API commands) and 'mouse_touch_inputs.py' (gesture commands).

 These checks come on top of each program's whitelist/blacklist/path checks and
 close ways in which an allowed command can be used to run *any* command or to
 read the add-on's secrets:
   - Control characters (e.g., newlines) are hidden command separators
   - Redirection (other than to /dev/null or between stdout/stderr) can write files
   - Files holding add-on secrets (HA password, tokens) may not be referenced
   - Arguments that turn whitelisted programs into general command runners
     ('xdotool exec', luakit options and file:/javascript: URLs, 'dbus-send' to
     anything other than the onscreen keyboard or notifications)
#----------------------------------------------------------------------------"""
from __future__ import annotations
import os
import re
import shlex
from typing import Final

__version__ = "1.4.0"

# Control characters (e.g., newline) act as hidden command separators in the shell (tab is allowed)
FORBIDDEN_CONTROL_CHARS_REGEX: Final[re.Pattern[str]] = re.compile(r"[\x00-\x08\x0a-\x1f\x7f]")

# Files and paths holding add-on secrets (HA password, tokens) -- never allowed in user commands
SENSITIVE_PATH_REGEX: Final[re.Pattern[str]] = re.compile(
    r"options\.json|environ|x11vnc\.pass|/run/s6|/var/run/s6|(?:^|[\s'\"=:])/data(?:/|\b)|\.config/luakit|\.local/share/luakit",
    re.IGNORECASE
)

# Allowed Redirections
SAFE_REDIRECT_REGEX: Final[re.Pattern[str]] = re.compile(
    r">\s*/dev/null|"
    r">>\s*/dev/null|"
    r"2\s*>\s*/dev/null|"
    r"2\s*>>\s*/dev/null|"
    r"&\s*>\s*/dev/null|"
    r"&\s*>>\s*/dev/null|"
    r"2\s*>&\s*1|"
    r"1\s*>&\s*2"
)

# Environment variables holding secrets -- removed from the environment of user commands
SECRET_ENV_VARS: Final[frozenset[str]] = frozenset({
    "HA_PASSWORD", "REST_BEARER_TOKEN", "VNC_SERVER", "SUPERVISOR_TOKEN", "HASSIO_TOKEN",
})

LUAKIT_ALLOWED_FLAGS: Final[frozenset[str]] = frozenset({"-n", "--nonblock"})
BLOCKED_URL_SCHEMES: Final[tuple[str, ...]] = ("file:", "javascript:", "data:", "luakit:")

# 'dbus-send' may only talk to the onscreen keyboard and the desktop notification service
# (Other destinations, e.g., the luakit browser itself, could be used to bypass the checks here)
DBUS_ALLOWED_DEST_PREFIXES: Final[tuple[str, ...]] = ("org.onboard.Onboard", "org.freedesktop.Notifications")
DBUS_BLOCKED_FLAGS: Final[tuple[str, ...]] = ("--system", "--address", "--bus")


def user_command_env() -> dict[str, str]:
    """Return a copy of the current environment without secrets."""
    return {k: v for k, v in os.environ.items() if k not in SECRET_ENV_VARS}


def has_unsafe_redirect(command_str: str) -> bool:
    """Return True if command contains an (unquoted) redirection after removing allowed ones."""
    lexer = shlex.shlex(command_str, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    try:
        tokens = list(lexer)
    except ValueError:  # Unbalanced quotes -- treat as unsafe
        return True
    # Unquoted shell operators come out as tokens made only of punctuation characters
    return any(tok and set(tok) <= set("();<>|&") and ("<" in tok or ">" in tok) for tok in tokens)


def check_command_string(command_str: str) -> tuple[bool, str, str]:
    """
    Check a whole (possibly compound) command string.
    Returns (ok, reason, cleaned_command) where cleaned_command has the allowed
    redirections removed, ready to be split into its programs.
    """
    if FORBIDDEN_CONTROL_CHARS_REGEX.search(command_str):
        return False, "Control characters (e.g., newlines) not allowed", command_str

    if SENSITIVE_PATH_REGEX.search(command_str):
        return False, "Access to add-on secrets not allowed", command_str

    cleaned = SAFE_REDIRECT_REGEX.sub(" ", command_str)  # e.g., '2>&1', '>/dev/null'
    if has_unsafe_redirect(cleaned):
        return False, "Redirection not allowed (other than to /dev/null or between stdout/stderr)", command_str

    return True, "", cleaned


def _dbus_dest(args: list[str]) -> str | None:
    """Return the '--dest' argument of a dbus-send command (if any)."""
    for i, arg in enumerate(args):
        if arg.startswith("--dest="):
            return arg.split("=", 1)[1]
        if arg == "--dest" and i + 1 < len(args):
            return args[i + 1]
    return None


def check_program_args(prog: str, args: list[str]) -> tuple[bool, str]:
    """Block arguments that turn otherwise harmless whitelisted programs into a way to run anything."""
    base = os.path.basename(prog)
    if base == "xdotool":
        # 'exec' runs arbitrary programs; a file argument runs an xdotool script
        if "exec" in args:
            return False, "xdotool 'exec' not allowed"
        if args and not args[0].startswith("-") and ("/" in args[0] or os.path.isfile(args[0])):
            return False, "xdotool script files not allowed"
    elif base == "luakit":
        for arg in args:
            if arg.startswith("-"):
                if arg not in LUAKIT_ALLOWED_FLAGS:
                    return False, f"luakit option not allowed: {arg}"
            elif arg.lower().lstrip().startswith(BLOCKED_URL_SCHEMES):
                return False, f"luakit URL scheme not allowed: {arg}"
    elif base == "dbus-send":
        if any(arg.startswith(DBUS_BLOCKED_FLAGS) for arg in args):
            return False, "dbus-send: only the session bus is allowed"
        dest = _dbus_dest(args)
        if dest is None or not any(dest == p or dest.startswith(p + ".") for p in DBUS_ALLOWED_DEST_PREFIXES):
            return False, f"dbus-send destination not allowed: {dest}"
    return True, ""


# --------------------------------------------------------------------------- #
# Screenshot housekeeping (so screenshots can't fill up the disk)
# --------------------------------------------------------------------------- #
SCREENSHOT_DIR: Final[str] = "/media/screenshots"  # Directory to store screenshots
MAX_SCREENSHOTS: Final[int] = 100  # Keep at most this many screenshots (oldest are deleted first)
SCREENSHOT_EXTENSIONS: Final[tuple[str, ...]] = (".jpg", ".jpeg", ".bmp", ".png", ".pnm", ".tiff")


def prune_screenshots(directory: str = SCREENSHOT_DIR, keep: int = MAX_SCREENSHOTS) -> list[str]:
    """Delete the oldest screenshots so at most 'keep' remain. Returns the deleted file names."""
    try:
        entries = [e for e in os.scandir(directory)
                   if e.is_file(follow_symlinks=False) and e.name.lower().endswith(SCREENSHOT_EXTENSIONS)]
    except OSError:
        return []
    entries.sort(key=lambda e: e.stat(follow_symlinks=False).st_mtime, reverse=True)  # Newest first
    deleted = []
    for entry in entries[keep:]:
        try:
            os.remove(entry.path)
            deleted.append(entry.name)
        except OSError:
            pass
    return deleted
