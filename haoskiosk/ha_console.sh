#!/bin/bash
################################################################################
# Add-on: HAOS Kiosk Display (haoskiosk)
# File: ha_console.sh
# Version: 1.4.0
# Added by mvso, December 2026 (see README "About this fork")
#
# Toggle split screen: kiosk browser on one half of the screen and the Home
# Assistant server console ('ha' command line) on the other half.
#   - Landscape screen: browser left, console right
#   - Portrait screen:  browser top,  console bottom
# Bound to Ctrl+Alt+c (see run.sh). Only active if option 'ha_console' is true.
# Run again (or type 'exit' in the console) to close the console and return the
# browser to full screen.
################################################################################
CONSOLE_CLASS="haconsole"   # X window class of the console window
BROWSER_CLASS="luakit"      # X window class of the kiosk browser
CONSOLE_SHELL="$(dirname "$(readlink -f "$0")")/ha_console_shell.sh"  # Console program (next to this script)

log() { echo "[ha_console] $*"; }

if [ "${HA_CONSOLE:-false}" != "true" ]; then
    log "Split screen console disabled: set 'ha_console' to true in the add-on configuration"
    exit 0
fi

# Window ids (hex) of all browser / console windows
windows_of_class() { wmctrl -lx 2>/dev/null | awk -v c="$1" 'tolower($3) ~ "(^|\\.)" c "($|\\.)" {print $1}'; }

browser_fullscreen() {  # Return all browser windows to full screen
    local win
    for win in $(windows_of_class "$BROWSER_CLASS"); do
        wmctrl -i -r "$win" -b add,fullscreen
    done
}

# Console open: close it (the browser goes back to full screen when the console exits)
console_wins=$(windows_of_class "$CONSOLE_CLASS")
if [ -n "$console_wins" ]; then
    log "Closing console"
    for win in $console_wins; do
        wmctrl -i -c "$win"
    done
    pkill -f -- "-class $CONSOLE_CLASS" 2>/dev/null
    browser_fullscreen
    exit 0
fi

# Screen size and layout
read -r SCREEN_W SCREEN_H < <(xdotool getdisplaygeometry)
if [ -z "$SCREEN_W" ] || [ -z "$SCREEN_H" ]; then
    log "Could not determine screen size"
    exit 1
fi
if [ "$SCREEN_W" -ge "$SCREEN_H" ]; then  # Landscape: side by side
    B_GEOM="0,0,$((SCREEN_W / 2)),$SCREEN_H"
    C_X=$((SCREEN_W / 2)); C_Y=0; C_W=$((SCREEN_W - SCREEN_W / 2)); C_H=$SCREEN_H
else  # Portrait: top and bottom
    B_GEOM="0,0,$SCREEN_W,$((SCREEN_H / 2))"
    C_X=0; C_Y=$((SCREEN_H / 2)); C_W=$SCREEN_W; C_H=$((SCREEN_H - SCREEN_H / 2))
fi

log "Opening console (screen ${SCREEN_W}x${SCREEN_H})"

# Browser to its half of the screen
for win in $(windows_of_class "$BROWSER_CLASS"); do
    wmctrl -i -r "$win" -b remove,fullscreen,maximized_vert,maximized_horz
    wmctrl -i -r "$win" -e "0,$B_GEOM"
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
    wmctrl -i -r "$win" -e "0,$C_X,$C_Y,$C_W,$C_H"
    wmctrl -i -a "$win"
done
