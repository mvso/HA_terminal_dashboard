#!/bin/bash
################################################################################
# Add-on: HAOS Kiosk Display (haoskiosk)
# File: ha_console_shell.sh
# Version: 1.4.0
# Added by mvso, December 2026 (see README "Based on HAOS-kiosk")
#
# Interactive Home Assistant command line, like the 'ha >' prompt on the HAOS
# console. Runs inside the split screen console window (see ha_console.sh).
#
# Only 'ha' commands can be run (e.g., 'core info', 'addons', 'host reboot').
# The line is split into arguments like a shell would (quotes work), but it
# is never run by a shell, so no other programs can be started from here.
################################################################################
HISTFILE="${HOME:-/root}/.ha_console_history"
HISTSIZE=500

# Split a command line into arguments (handles quotes) without running a shell
split_args() {
    python3 -c 'import shlex, sys
try:
    print("\0".join(shlex.split(sys.argv[1])), end="")
except ValueError as e:
    sys.exit(f"Invalid input: {e}")' "$1"
}

ha banner 2>/dev/null || true
echo
echo "Home Assistant command line. Type 'help' for commands."
echo "Type 'exit' or press Ctrl+Alt+c to close the console."
echo

history -r "$HISTFILE" 2>/dev/null
while true; do
    if ! IFS= read -e -r -p "ha > " line; then  # Ctrl+D
        echo
        break
    fi
    [ -z "${line// /}" ] && continue
    history -s "$line"
    history -w "$HISTFILE" 2>/dev/null

    case "$line" in
        exit|quit|logout) break ;;
        clear) clear; continue ;;
        login) echo "'login' (host shell) is not available here, only 'ha' commands"; continue ;;
    esac

    args=()
    mapfile -d '' -t args < <(split_args "$line")
    [ "${#args[@]}" -eq 0 ] && continue  # Invalid input (error already shown)
    [ "${#args[@]}" -gt 0 ] && [ "${args[0]}" = "ha" ] && args=("${args[@]:1}")  # Allow typing 'ha core info'
    ha "${args[@]}"
done
