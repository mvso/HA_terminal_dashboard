#!/bin/bash
################################################################################
# Add-on: HAOS Kiosk Display (haoskiosk)
# File: ha_console.sh
# Version: 1.4.0
# Added by mvso, December 2026 (see README "Based on HAOS-kiosk")
#
# Toggle split screen: kiosk browser on one half of the screen and the Home
# Assistant server console ('ha' command line) on the other half.
#   - Landscape screen: browser left, console right
#   - Portrait screen:  browser top,  console bottom
# Bound to Ctrl+Alt+c (see run.sh). Only active if option 'ha_console' is true.
# Option 'ha_console_size' sets the console's share of the screen in percent
# (width on a landscape screen, height on a portrait screen; default 50).
# Run again (or type 'exit' in the console) to close the console and return the
# browser to full screen.
################################################################################
CONSOLE_CLASS="haconsole"   # X window class of the console window
BROWSER_CLASS="luakit"      # X window class of the kiosk browser
HERE="$(dirname "$(readlink -f "$0")")"
CONSOLE_SHELL="$HERE/ha_console_shell.sh"  # Console program (next to this script)
WINCTL="$HERE/winctl.py"                  # Window control tool (next to this script)

log() { echo "[ha_console] $*"; }

if [ "${HA_CONSOLE:-false}" != "true" ]; then
    log "Split screen console disabled: set 'ha_console' to true in the add-on configuration"
    exit 0
fi

winctl() { python3 "$WINCTL" "$@"; }

# Window ids (hex) of all browser / console windows
windows_of_class() { winctl list "$1" 2>/dev/null; }

browser_fullscreen() {  # Return all browser windows to full screen
    local win
    for win in $(windows_of_class "$BROWSER_CLASS"); do
        winctl fullscreen on "$win"
    done
}

# Console open: close it (the browser goes back to full screen when the console exits)
console_wins=$(windows_of_class "$CONSOLE_CLASS")
if [ -n "$console_wins" ]; then
    log "Closing console"
    for win in $console_wins; do
        winctl close "$win"
    done
    pkill -f -- "-class $CONSOLE_CLASS" 2>/dev/null
    browser_fullscreen
    exit 0
fi

# Console share of the screen in percent (20-80, otherwise 50)
SIZE="${HA_CONSOLE_SIZE:-50}"
if ! [[ "$SIZE" =~ ^[0-9]+$ ]] || [ "$SIZE" -lt 20 ] || [ "$SIZE" -gt 80 ]; then
    log "Invalid ha_console_size '$SIZE' (must be 20-80), using 50"
    SIZE=50
fi

# Screen size and layout
read -r SCREEN_W SCREEN_H < <(winctl geometry)
if [ -z "$SCREEN_W" ] || [ -z "$SCREEN_H" ]; then
    log "Could not determine screen size"
    exit 1
fi
if [ "$SCREEN_W" -ge "$SCREEN_H" ]; then  # Landscape: side by side
    B_W=$((SCREEN_W * (100 - SIZE) / 100))
    B_GEOM="0 0 $B_W $SCREEN_H"
    C_X=$B_W; C_Y=0; C_W=$((SCREEN_W - B_W)); C_H=$SCREEN_H
else  # Portrait: top and bottom
    B_H=$((SCREEN_H * (100 - SIZE) / 100))
    B_GEOM="0 0 $SCREEN_W $B_H"
    C_X=0; C_Y=$B_H; C_W=$SCREEN_W; C_H=$((SCREEN_H - B_H))
fi

log "Opening console (screen ${SCREEN_W}x${SCREEN_H}, console ${SIZE}%)"

# Browser to its half of the screen
for win in $(windows_of_class "$BROWSER_CLASS"); do
    winctl fullscreen off "$win"
    winctl move $B_GEOM "$win"  # (B_GEOM unquoted: 4 numbers)
done

# Start console; when it exits (for any reason), the browser goes back to full screen
(
    xterm -class "$CONSOLE_CLASS" -title "Home Assistant console" \
          -fa "DejaVu Sans Mono" -fs 12 -bg black -fg "#d0d0d0" -bc \
          -geometry "+$C_X+$C_Y" -e "$CONSOLE_SHELL"
    browser_fullscreen
) >/dev/null 2>&1 &

# Wait for the console window, then place it and give it the keyboard focus
for _ in $(seq 50); do
    console_wins=$(windows_of_class "$CONSOLE_CLASS")
    [ -n "$console_wins" ] && break
    sleep 0.1
done
for win in $console_wins; do
    winctl move "$C_X" "$C_Y" "$C_W" "$C_H" "$win"
    winctl activate "$win"
done
