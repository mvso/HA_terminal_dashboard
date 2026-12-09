# HA Terminal Dashboard

Home Assistant dashboards and the Home Assistant terminal on the screen of
your HA server itself.

Version: 1.4.0 (based on HAOS-kiosk 1.3.2 by Jeff Kosowsky)

## What this is

HA Terminal Dashboard is a Home Assistant add-on that turns the screen of
your Home Assistant server into a dashboard viewer *and* a terminal. It is
made for people who run Home Assistant OS on a machine with its own screen
and keyboard, for example an old laptop:

- The screen shows your Home Assistant dashboards in full screen, with
  auto-login, touch gestures and an onscreen keyboard
- Press **Ctrl+Alt+c** to show the Home Assistant command line (`ha`) next
  to the dashboard, on a part of the screen you choose
- Press **Ctrl+Alt+h** to swap between the dashboard and a terminal add-on
  (e.g. *Terminal & SSH*)

So you can watch your home and manage the server from the same screen,
without stopping the add-on or connecting from another computer. The
terminal features are off by default; turn them on in the *Configuration*
tab (see *HA Console (split screen)* and *HA Terminal Add-on* below).

**Not for public spaces.** With the terminal features on, anyone at the
screen can control your Home Assistant server (restart it, stop add-ons,
change settings). Use this add-on on a screen that only you and people you
trust can reach, not as a public kiosk, for example in a shop, a lobby or a
shared hallway.

## Based on HAOS-kiosk

This add-on started as a fork of
[puterboy/HAOS-kiosk](https://github.com/puterboy/HAOS-kiosk) by Jeff
Kosowsky, a kiosk mode browser for HAOS. It has since been hardened for
security and has gained terminal features, so it now has a different
purpose: a dashboard viewer and terminal for the server's own screen,
rather than a kiosk for others. Changed by mvso in December 2026. The
changes are distributed under the same GNU GPL v2 license as the original.

### Why I changed the code

I use this add-on to show Home Assistant dashboards on a screen connected
directly to the HA server itself, and I use the same screen myself to
manage the server. To show the dashboards, the add-on
runs as root with wide access to the server: host networking, admin
privileges (`SYS_ADMIN`), access to the Home Assistant API, and the HA
username and password used for auto-login.

A security review of the code found that this access could be abused:

- Any web page shown in the kiosk browser could call the add-on's local
  REST API and, through gaps in the command whitelist, run any command as
  root on the HA server
- REST commands could read the HA password, the REST token, and the
  Supervisor API token
- A crafted URL could run shell commands when the browser restarted after
  load errors
- Auto-login could type the HA password into a look-alike page
- Every key typed in the kiosk also went to the HAOS server console
  (`ha >` prompt) hidden behind it: typing `login` and Enter in any text
  field opened a root shell on the server

Because the kiosk sits on the server that controls my home, I want these
holes closed. At the same time, the kiosk should be just as easy to use as
before: no new required settings, and existing automations, `rest_command`
calls, and gestures should keep working.

The kiosk also covers the HAOS server console (the `ha >` prompt) on the
screen, so the only way to use the console was to stop the add-on. I
want to manage the server from the same screen, so I added an optional
split screen with the Home Assistant command line next to the dashboard.

### What changed

- The REST API rejects requests from web browsers unless they carry a
  valid REST_BEARER_TOKEN (HA `rest_command`, `curl`, and scripts are
  unaffected)
- The command whitelist can no longer be bypassed (see *Command Whitelist
  Regex* below), and user commands can't see secrets
- URLs are validated more strictly and safely quoted
- Auto-login only fills in credentials on the exact HA login address
- The log warns about risky settings (REST API on the network without a
  token, HA password sent unencrypted, long VNC passwords)
- Access to Home Assistant APIs the add-on doesn't use has been removed.
  The Supervisor (admin) access is only given to the optional HA console,
  not to the browser, the REST API or gestures
- The browser stays on Home Assistant: other web sites are only shown if
  you add them to *Allowed Domains*
- Keys typed in the kiosk no longer also reach the HAOS server console
  (`ha >` prompt) hidden behind it. Before, typing `login` and Enter in
  any text field opened a root shell on the server, and every command
  typed after that ran as root. The keyboard now goes only to the kiosk
  while it runs; the HAOS console works as before when the add-on stops
- Stricter default command whitelist (no file-reading commands), VNC
  always requires a password, and at most 100 screenshots are kept
- Automated security tests (`tests/test_security.py`) run on every push
- Security problems can be reported privately, see [SECURITY.md](https://github.com/mvso/HA_terminal_dashboard/blob/main/SECURITY.md)

### New features

All new features are off by default:

- **HA Console (split screen):** press **Ctrl+Alt+c** to show the Home
  Assistant command line (`ha`, like the HAOS console) on half of the
  screen next to the dashboard. See *HA Console (split screen)* below
- **HA Terminal Add-on:** press **Ctrl+Alt+h** to switch between the
  dashboard and a terminal add-on such as *Terminal & SSH*. See *HA
  Terminal Add-on* below
- **Allowed Domains:** choose which other web sites the kiosk may show
  besides Home Assistant. See *Allowed Domains* below

The HA console and terminal give anyone at the screen full control of the
HA server. They are meant for a screen that only you use, not for a kiosk
used by others.

See `haoskiosk/CHANGELOG.md` (*v1.4.0*) for the full list.

## Description

Launches X-Windows on local HAOS server followed by OpenBox window manager
and Luakit browser starting with your configured default Home Assistant
dashboard.

- Standard mouse, touchscreen, and keyboard interactions should work
  automatically as well as audio
- Supports touchscreens gestures, screen rotation, and onscreen keyboard
- Includes REST API that can be used to control the display state and to
  send new URLs (e.g., dashboards) to the kiosk browser.
- Optional split screen with the Home Assistant command line (`ha`) next
  to the dashboard (Ctrl+Alt+c), and optional switching to a terminal
  add-on (Ctrl+Alt+h)

You can press `ctl-R` at any time to refresh ( reload) the browser. \
Alternatively, you can right click (or long press touchscreen) to access
browser menu that includes options for page `Back`, `Forward`, `Stop`, and
`Reload`.

**NOTE:** You must enter your HA username and password in the
*Configuration* tab for the Add-on to start.

**NOTE:** The Add-on requires a valid, connected display in order to
start.\
If your display does not show up, try rebooting and restarting the Add-on
with the display attached

**NOTE:** Should support any standard mouse, touchscreen, keypad and
touchpad so long as its `/dev/input/eventN` number is less than 25.

**NOTE:** If you encounter issues with the Add-on, please first check the
original HAOSKiosk github
[issues page](https://github.com/puterboy/HAOS-kiosk/issues) (open and
closed). Note that the original repository (including its testing branch)
does not include the security changes of this fork. If the problem is
caused by this fork's security changes, please report it at
[mvso/HA_terminal_dashboard](https://github.com/mvso/HA_terminal_dashboard); otherwise file an
[issue on github](https://github.com/puterboy/HAOS-kiosk/issues) and
\*\*include full details of your setup (including computer hardware and
display type details)and what you did along with a complete log.

Note you can use the `screenshot` REST API or keybinding (`Ctl+Alt+k`) or
touch gesture (Quadruple 3 finger tap) to save a screenshot to
`/media/screenshots` (at most 100 are kept; the oldest are deleted first)

### If you appreciate these efforts:

Support the original author (Jeff Kosowsky):
[Buy Me a Coffee](https://www.buymeacoffee.com/puterboy)

Support this fork's security work (mvso):

[![Support me on Ko-fi](https://storage.ko-fi.com/cdn/kofi2.png?v=3)](https://ko-fi.com/martisol)

______________________________________________________________________

## Installation

1. Click the **ADD ADD-ON REPOSITORY** button below.

   [![Open your Home Assistant instance and show the add Add-on repository dialog with a specific repository URL pre-filled.](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fmvso%2FHA_terminal_dashboard)

   - Click **Add → Close** (You might need to enter the **internal IP
     address** of your Home Assistant instance first) *or* go to the
     **Add-on store**.
   - Click **⋮ → Repositories**
   - Fill in `https://github.com/mvso/HA_terminal_dashboard`
   - Click **Add → Close**

   If you added this repository before it was renamed (as
   `https://github.com/mvso/haos-kiosk`), keep it as it is: the old address
   still works. Removing it and adding the new address would install the
   add-on again as a new add-on, without your settings.

2. Click on the Add-on, press **Install** and wait until the Add-on is
   installed.

3. You must enter your HA username and password in the **Configuration**
   tab.

4. Press **Start** to run the Add-on.

**Updating:** while this fork is being tested, all changes keep the version
number 1.4.0, so Home Assistant does not offer an update. To get the latest
code, open the add-on and click **⋮ → Rebuild** (or uninstall and install
it again). The version shown stays 1.4.0. If the rebuild fails, the error
is in the Supervisor log (`supervisor logs` on the HAOS console, or
**Settings → System → Logs → Supervisor**).

**If you are having trouble installing the add-on or getting displays and
touchscreens working, please see the **TROUBLESHOOTING** section below as
well as the original github issues page
(https://github.com/puterboy/HAOS-kiosk/issues) as many common issues have
already been addressed and resolved**

______________________________________________________________________

## Configuration Options

### HA Username [required]

Enter your Home Assistant login name.

### HA Password [required]

Enter your Home Assistant password.

### HA URL

Default: `http://localhost:8123`\
In general, you shouldn't need to change this since this is running on the
local server.

### HA Dashboard

Name of starting dashboard.\
(Default: "" - loads the default `Lovelace` dashboard)

### Login Delay

Delay in seconds to allow login page to load.\
(Default: 1 second)

### Zoom Level

Level of zoom with `100` being 100%.\
(Default: 100%)

### Browser Refresh

Time between browser refreshes. Set to `0` to disable.\
Recommended because with the default RPi config, console errors *may*
overwrite the dashboard.\
(Default: 600 seconds)

### Screen Timeout

Time before screen blanks in seconds. Set to `0` to never timeout.
(Default: 0 seconds - never timeout)

### Output Number

Choose which of the *connected* video output ports to use. Set to `1` to
use the first connected port. If selected number exceeds number of
connected ports, then use last valid connected port. (Default: 1)

NOTE: This should always be set to `1` unless you have more than one video
output device connected. If so, use the logs to see how they are numbered.

### Dark Mode

Prefer dark mode where supported if `True`, otherwise prefer light mode.
(Default: True). This preference applies to all URLs

NOTE: This preference applies to all URLs unless overridden in the URL. In
particular, in Home Assistant web pages, This preference for light or dark
mode only takes effect if the user profile (under 'Theme') is set to
`auto`. Otherwise, the user profile `light` or `dark` setting takes
precedence. Similarly, the `Primary` and `Accent` colors set in the profile
take precedence *unless* `HA Theme` is set.

### HA Theme

Set HA theme to given string. This setting applies only to HA dashboards
and may override the value of DARK_MODE unless the theme support both dark
and light variants. See HACS for downloadable themes to use. (Default:
True)

NOTE: You can force the dark or light default theme specifically for HA
dashboards by setting the theme to `{"dark":true}` or `{"dark":false}`
respectively. Similarly, leaving the theme blank (or setting it to `{}` or
`Home Assistant`) is equivalent to "auto", in which case the default light
or dark scheme is governed by the value of DARK_MODE.

### HA Sidebar

Presentation of left sidebar menu (device-specific).\
Options include: (Default: None)

- Full (icons + names)
- Narrow (icons only)
- None (hidden)

### Rotate Display

Rotate the display relative to standard view.\
Options include: (Default: Normal)

- Normal (No rotation)
- Left (Rotate 90 degrees clockwise)
- Right (Rotate 90 degrees counter-clockwise)
- Inverted (Rotate 180 degrees)

### Map Touch Inputs

Map touch inputs to the selected video output, so that the touch devices
get rotated consistently with the video output. (Default: True)

### Cursor Timeout

Time in seconds for cursor to be hidden after last mouse movement or touch.
Cursor will reappear when mouse moved or screen touched again. Set to `0`
to *always* show cursor. Set to `-1` to *never* show cursor. (Default: 5
seconds)

### Keyboard Layout

Set the keyboard layout and language. (Default: us)

While the kiosk runs, it has the keyboard to itself: keys don't also go to
the HAOS server console behind it (see *Based on HAOS-kiosk*). When the add-on
stops, the HAOS console gets the keyboard back. If your keyboard doesn't
work in the kiosk, please report it (see *Xorg.conf* below for the
keyboard settings).

### Onscreen Keyboard

Display an on-screen keyboard when keyboard input expected if set to
`true`. (Default: True)

To move, resize, or configure keyboard options, long press on the `...`
within the `Return` key. You can also resize the keyboard by pressing and
dragging along the keyboard edges.

You can manually toggle keyboard visibility on/off by tapping extreme top
right of screen or triple-clicing.

See https://github.com/dr-ni/onboard for more details

### Save Onscreen Config

Save and restore changes to onscreen keyboard settings made during each
session if set to `True`. Overwrites default settings. (Default: True)

### Xorg.conf

Append to or replace existing, default xorg.conf file.\
Select 'Append' or 'Replace options.\
To restore default, set to empty and select 'Append' option.

If you choose 'Replace', copy the keyboard section from the default
`xorg.conf` (shown at the start of the add-on log) into your own:

```
Section "InputClass"
    Identifier          "evdev keyboard (exclusive)"
    MatchIsKeyboard     "on"
    MatchIsTouchscreen  "off"
    MatchIsTouchpad     "off"
    Driver              "evdev"
    Option              "GrabDevice" "true"
EndSection
```

Without it, everything typed in the kiosk is also typed into the HAOS
server console behind it, including commands like `login` (root shell).
The `libinput` driver ignores "GrabDevice", so keyboards must use `evdev`.

### Audio Sink

Set the audio output sink. (Default: Auto)\
Options include: 'Auto', 'HDMI', 'USB', 'NONE', picking the first
respective audio output, HDMI audio output, and USB/Aux audio output.

### REST IP address

IP address where the REST Server listens. (Default: 127.0.0.1) By default,
for security it only accepts request from localhost -- meaning that REST
commands must originate from the homeassistant localhost.

If you want to accept requests from anywhere, then set to \`\`0.0.0.0\` BUT
BE FOREWARNED that unless you set up and use a REST Bearker Token, this is
a security vulnerability.

### REST Port

Port used for the REST API. Must be between 1024 and 49151. (Default: 8080)

Note for security REST server only listens on localhost (127.0.0.1)

### REST Bearer Token

Optional authorization token for REST API. (Default: "") If set, then you
must add line `-H "Authorization: Bearer <REST_BEARER_TOKEN>"` to REST API
calls.

For security, requests sent from a web browser (e.g., JavaScript on a web
page, including pages shown on the kiosk itself) are rejected unless they
include a valid REST_BEARER_TOKEN. Calls from Home Assistant `rest_command`,
`curl`, and scripts are not affected.

If you change REST IP so that the REST server is reachable from your
network, set a long random REST_BEARER_TOKEN; otherwise anyone on your
network can change what the kiosk displays.

### Allowed Domains

Extra domains the kiosk browser may show besides the host in your HA URL.
(Default: "" = only Home Assistant)

Comma-separated list, e.g. `example.com, yr.no`. A domain also allows its
subdomains (`example.com` allows `www.example.com`). Use `*` to allow any
web page (the behavior before v1.4.0).

If the browser navigates to any other page (e.g., a link on a dashboard, a
gesture, or the `launch_url` REST API), it is sent back to your dashboard
and a warning is written to the log. Only the page itself is checked, so
iframes and images from other domains on a dashboard keep working.

If HA URL is `localhost` or `127.0.0.1`, both of these names are allowed.
To use other names for your HA server (e.g., `homeassistant.local`) with
`launch_url`, add them here.

### HA Terminal Add-on

Show a Home Assistant terminal (with the `ha` command line) on the kiosk
screen. (Default: "" = off)

Set this to the slug of an installed terminal add-on, e.g. `core_ssh` for
the official **Terminal & SSH** add-on. Then press **Ctrl+Alt+h** to switch
between the dashboard and the terminal. The terminal opens in its own tab,
so both keep running while you switch, and the terminal is never
auto-refreshed.

Requirements and caution:

- The terminal add-on must be installed and running
- The HA user of the kiosk (HA Username) must be an **administrator**
- Anyone with access to the screen and a keyboard can then control your
  HA server. Only use this if you are the only one using the screen.

You can also add a gesture for it, e.g.:

```
"4_TOUCH_1_TAP": {"cmds": [["xdotool", "key", "ctrl+alt+h"]], "msg": "Toggle HA terminal"}
```

### HA Console (split screen)

Show the Home Assistant command line (`ha`, the same commands as the `ha >`
prompt on the HAOS server console) on half of the screen, next to the
dashboard. (Default: off)

When enabled, press **Ctrl+Alt+c** to open or close the console (use the
*left* Alt key: on many non-US keyboards the right one is AltGr, which
doesn't work):

- Landscape screen: dashboard on the left, console on the right
- Portrait screen: dashboard on top, console at the bottom

The console takes half of the screen by default. Set *HA Console size* to
change this.

Type commands without `ha` in front, e.g. `core info`, `apps`,
`core restart` or `host reboot` (typing `ha core info` also works). Type
`help` for all commands, and `exit` (or press Ctrl+Alt+c) to close the
console and return the dashboard to full screen. Up/down arrows recall
earlier commands.

Notes:

- Only `ha` commands can be run. The `login` command of the HAOS console
  (root shell on the host) is not available.
- To use the `ha` command line, the add-on has full (admin) access to the
  Home Assistant Supervisor, like the HAOS console. Anyone at the screen
  with a keyboard can then control your HA server. Only enable this if you
  are the only one using the screen.
- Stopping this add-on from the console (`apps stop <slug>`) closes the
  kiosk and shows the HAOS console again. Use `apps` to find the slug
  (e.g. `280ff6b9_haoskiosk`). Older Home Assistant versions call this
  `addons` instead of `apps`.
- If nothing happens on Ctrl+Alt+c, check that *HA Console* is enabled and
  look for lines starting with `[ha_console]` in the add-on log. If there
  are none, the running add-on may be an older build: use **⋮ → Rebuild**
  (see *Installation*).

### HA Console size

How much of the screen the HA console takes, in percent, from 20 to 80. The
dashboard gets the rest. On a landscape screen this is the width, on a
portrait screen the height. For example, `30` gives a narrow console on the
right and leaves 70% of the screen to the dashboard. (Default: 50)

### Gestures

Editable list of JSON-like key-value pairs where the key represents a
(valid) *gesture string* and the value is a structured set of one or more
*action* commands. See section "GESTURE COMMANDS" below for more details,
examples, and default gestures.

### Command Whitelist Regex

Regex (Python) of shell commands that can be used in creating gesture
action commands or when running the `run_command` and `run_commands` REST
APIs.

If only base name given, then path is assumed to be:
`PATH=/bin:/usr/bin/:/usr/local/bin`

Default: `date|dbus-send|echo|false|luakit|notify-send|ping|ping6|sleep|test|true|xdotool|xset`
(Commands that read files, such as `cat`, `grep`, `head`, `tail`, `ls`,
`tree` and `ps`, are no longer allowed by default. Add them to the regex if
you need them.)

If left blank, then all commands in `$PATH` are allowed except for those
blacklisted as dangerous (otherwise, whitelist overrides path restrictions
and internal blacklist).

The pre-defined command blacklist includes commands like:

```
   python
   ash, bash, sh, su
   env, exec
   kill, killall, pkill
   cp, chmod, chown, dd, ln, mv, rm, tar
   mount, umount
   curl, nc, wget
   find, xargs
```

Note that if you want to truly allow *all* commands, then use the wildcard
`.*` but beware that it is DANGEROUS. If you want to disallow all commands
set the regex to `^$`.

For security, REST API commands (`run_command` and `run_commands`) and
gesture action commands are also subject to the following restrictions:
- No newlines or other control characters
- No redirection other than to `/dev/null` or between stdout and stderr
  (e.g., `>/dev/null`, `2>&1`)
- No access to files holding add-on secrets (e.g., `/data/options.json`)
- No `xdotool exec` or `xdotool` script files
- `luakit` only accepts URLs and the `-n` option (no `file:` or
  `javascript:` URLs)
- `dbus-send` can only talk to the onscreen keyboard (`org.onboard.Onboard`)
  and desktop notifications (`org.freedesktop.Notifications`)
- Commands with unbalanced quotes are rejected
- Secrets (HA password, REST bearer token, VNC password, Supervisor token)
  are not visible to the commands as environment variables

### VNC SERVER

Launch VNC Server on port 5900 if password non-blank. This can be used to
view or debug the kiosk remotely. For security, a password is always
required (the old `-` setting for no password is no longer supported), and
VNC only uses the first 8 characters of the password.

To view launch a vnc server (e.g., RealVNC) and point it to port 5900 on
your homeassistant instance (e.g., `homeassistant:5900`)

*Use with caution* as it runs unencrypted and is accessible anywhere on
your network.

### Debug

For debugging purposes, launches `Xorg` and `openbox` and then sleeps
without launching `luakit`.\
Manually, launch `luakit` (e.g.,
`luakit -U localhost:8123/<your-dashboard>`) from Docker container.\
E.g., `sudo docker exec -it addon_haoskiosk bash`

______________________________________________________________________

## REST APIs

### launch_url {"url": "\<url>"}

Launch the specified 'url' in the kiosk display. Overwrites current active
tab. If no url supplied, use HA_URL/HA_DASHBOARD as default url.

Usage:

```
curl -X POST http://localhost:<REST_PORT>/launch_url
curl -X POST http://localhost:<REST_PORT>/launch_url -H "Content-Type: application/json" -d '{"url": "<URL>"}'
```

### refresh_browser

Refresh browser

Usage:

`curl -X POST http://localhost:<REST_PORT>/refresh_browser`

### is_display_on

Returns boolean depending on whether display is on or off.

Usage:

`curl -X GET http://localhost:<REST_PORT>/is_display_on`

### display_on {"timeout": "\<timeout>"}

Turn on display. If optional payload given, then set screen timeout to
`<timeout>` which if 0 means *never* turn off screen and if positive
integer then turn off screen after `<timeout>` seconds

Usage:

```
curl -X POST http://localhost:<REST_PORT>/display_on
curl -X POST http://localhost:<REST_PORT>/display_on -H "Content-Type: application/json" -d '{"timeout": <timeout>}'
```

### display_off

Turn off display

Usage:

`curl -X POST http://localhost:<REST_PORT>/display_off`

### xset

Run `xset <args>` to get/set display information. In particular, use `-q`
to get display information. Can only be run from localhost unless
REST_BEARER_TOKEN set and used.

Usage:

`curl -X POST http://localhost:<REST_PORT>/xset -H "Content-Type: application/json" -d '{"args": "<arg-string>"}'`

### run_command {"cmd": "\<command>"}

Run `command` in the HAOSKiosk Docker container where `cmd_timeout` is an
optional timeout in seconds.

Commands are subject to blacklist/whitelist rules detailed above. Can only
be run from localhost unless REST_BEARER_TOKEN set and used.

Usage:

`curl -X POST http://localhost:<REST_PORT>/run_command -H "Content-Type: application/json" -d '{"cmd": "<command>", "cmd_timeout": <seconds>}'`

### run_commands {"cmds": ["\<command1>", "\<command2>",...], "cmd_timeout": \<seconds>}}

Run multiple commands in the HAOSKiosk Docker container where `cmd_timeout`
is an optional timeout in seconds.

Commands are subject to blacklist/whitelist rules detailed above. Can only
be run from localhost unless REST_BEARER_TOKEN set and used.

Usage:

`curl -X POST http://localhost:<REST_PORT>/run_commands -H "Content-Type: application/json" -d '{"cmds": ["<command1>", "<command2>",...], "cmd_timeout": <seconds>}'`

**NOTE:** The API commands logs results to the HAOSkiosk log and return:

```
{
  "success": bool,
  "result": {
    "success": bool,
    "stdout": str,
    "stderr": str,
    "error": str (optional)
  }
}
```

Note that `run_commands` returns an array of `"results"` of form:
`"results": [{"success": bool, "stdout": str, "stderr": str, "error": str (optional)},...]`

You can format the stdout (and similarly stderr) by piping the output to:
`jq -r .result.stdout`

In the case of `run_commands`, pipe the output to:
`jq -r '.results[]?.stdout'`

### screenshot

Take screen screenshot with optional filename, quality, and delay before
screenshot. Quality only affects jpeg images

Output format is jpeg unless optional filename ends in .bmp, .png, .pnm, or
.tiff

Screenshots are saved to `/media/screenshots`. At most 100 screenshots are
kept: when a new one is taken, the oldest are deleted.

Usage:

```
curl -X POST http://localhost:<REST_PORT>/screenshot
curl -X POST http://localhost:<REST_PORT>/screenshot -H "Content-Type: application/json"
     -d '{"filename": "<filename>", "quality": <1-100>, "delay: <seconds>}'
```

### current_processes

Return number of currently running concurrent processes out of max allowed.

Usage: `curl -X GET http://localhost:<REST_PORT>/current_processes`

### disable_inputs

Disable keyboard and pointer (e.g., mouse, touch) inputs. Can only be run
from localhost unless REST_BEARER_TOKEN set and used.

Usage:

`curl -X POST http://localhost:<REST_PORT>/disable_inputs`

### enable_inputs

(Re)enable keyboard and pointer (e.g., mouse, touch) inputs. Can only be
run from localhost unless REST_BEARER_TOKEN set and used.

Usage:

`curl -X POST http://localhost:<REST_PORT>/enable_inputs`

### mute_audio

Mute audio output for default audio sink. Returns final mute state.

Usage:

`curl -X POST http://localhost:<REST_PORT>/mute_audio`

### unmute_audio {"volume": "\<volume>"}

Unmute audio output for default audio sink. Optionally, set volume (integer
between 0 and 150). Returns final volume and mute state

Usage:

```
curl -X POST http://localhost:<REST_PORT>/unmute_audio
curl -X POST http://localhost:<REST_PORT>/unmute_audio -H "Content-Type: application/json" -d '{"volume": <volume>}'
```

### toggle_audio

Toggle mute for default audio sink. Returns final mute state.

Usage:

`curl -X POST http://localhost:<REST_PORT>/toggle_audio`

#### HA REST Command Syntax

You can also configure all the above REST commands in your
`configuration.yaml` as follows (assuming REST_PORT=8080)

```
rest_command:
  haoskiosk_launch_url:
    url: "http://localhost:8080/launch_url"
    method: POST
    content_type: "application/json"
    payload: '{"url": "{{ url }}"}'

  haoskiosk_refresh_browser:
    url: "http://localhost:8080/refresh_browser"
    method: POST
    content_type: "application/json"
    payload: "{}"

  haoskiosk_is_display_on:
    url: "http://localhost:8080/is_display_on"
    method: GET
    content_type: "application/json"

  haoskiosk_display_on:
    url: "http://localhost:8080/display_on"
    method: POST
    content_type: "application/json"
    payload: >-
      {{
        {
          'timeout': timeout | int if timeout is defined and timeout is number and timeout >= 0 else none
        }
        | to_json
      }}

  haoskiosk_display_off:
    url: "http://localhost:8080/display_off"
    method: POST
    content_type: "application/json"
    payload: "{}"

  haoskiosk_xset:
    url: "http://localhost:8080/xset"
    method: POST
    content_type: "application/json"
    payload: '{"args": "{{ args }}"}'

  haoskiosk_run_command:
    url: "http://localhost:8080/run_command"
    method: POST
    content_type: "application/json"
    payload: >-
      {{
        {
          'cmd': cmd,
          'cmd_timeout': cmd_timeout | int if cmd_timeout is defined and cmd_timeout is number  and cmd_timeout > 0 else none
        }
        | to_json
      }}


  haoskiosk_run_commands:
    url: "http://localhost:8080/run_commands"
    method: POST
    content_type: "application/json"
    payload: >-
      {{
        {
          'cmds': cmds,
          'cmd_timeout': cmd_timeout | int if cmd_timeout is defined and cmd_timeout is number and cmd_timeout > 0 else none
        }
        | to_json
      }}

  haoskiosk_screenshot:
    url: "http://localhost:8080/screenshot"
    method: POST
    content_type: "application/json"
    payload: >-
      {{
        {
          'delay': delay | int if delay is defined and delay | int(0) >= 0 else none,
          'filename': filename if filename is defined and filename != "" and "/" not in filename and "\0" not in filename else none,
          'quality': quality | int if quality is defined and 1 <= quality | int <= 100 else none
        }
        | to_json
      }}

  haoskiosk_current_processes:
    url: "http://localhost:8080/current_processes"
    method: GET
    content_type: "application/json"

  haoskiosk_disable_inputs:
    url: "http://localhost:8080/disable_inputs"
    method: POST
    content_type: "application/json"
    payload: "{}"

  haoskiosk_enable_inputs:
    url: "http://localhost:8080/enable_inputs"
    method: POST
    content_type: "application/json"
    payload: "{}"

  haoskiosk_mute_audio:
    url: "http://localhost:8080/mute_audio"
    method: POST
    content_type: "application/json"

  haoskiosk_unmute_audio:
    url: "http://localhost:8080/unmute_audio"
    method: POST
    content_type: "application/json"
    payload: >-
      {{
        {
          'volume': volume | int if volume is defined and volume is number and 0 <= volume | int <= 150 else none
        }
        | to_json
      }}

  haoskiosk_toggle_audio:
    url: "http://localhost:8080/toggle_audio"
    method: POST
    content_type: "application/json"
```

Note if optional \`REST_BEARER_TOKEN~ is set, then add the following two
authentication lines to each of the above stanzas:

```
    headers:
      Authorization: Bearer <REST_BEARER_TOKEN>
```

The rest commands can then be referenced from automation actions as:
`rest_command.haoskiosk_<command-name>`

#### Examples

```
actions:
  - action: rest_command.haoskiosk_launch_url
  - action: rest_command.haoskiosk_launch_url
    data:
      url: "https://homeassistant.local/my_dashboard"

  - action: rest_command.haoskiosk_refresh_browser

  - action: rest_command.haoskiosk_is_display_on

  - action: rest_command.haoskiosk_display_on
  - action: rest_command.haoskiosk_display_on
    data:
      timeout: 300

  - action: rest_command.haoskiosk_display_off

  - action: rest_command.haoskiosk_xset
    data:
      args: "<arg-string>"

  - action: rest_command.haoskiosk_run_command
    data:
      cmd: "command"
      cmd_timeout: <seconds>

  - action: rest_command.haoskiosk_run_commands
    data:
      cmds:
        - "<command1>"
        - "<command2>"
        ...
      cmd_timeout: <seconds>

  - action: rest_command.haoskiosk_current_processes

  - action: rest_command.haoskiosk_disable_inputs

  - action: rest_command.haoskiosk_enable_inputs

  - action: rest_command.haoskiosk_mute_audio

  - action: rest_command.haoskiosk_unmute_audio
  - action: rest_command.haoskiosk_unmute_audio
    data:
      volume: 100

  - action: rest_command.haoskiosk_toggle_audio
```

### REST API Use Cases

1. Create automations and services to:

   - Turn on/off display based on time-of-day, proximity, event triggers,
     voice commands, etc.

     See 'examples' folder for trigger based on ultrasonic distance and HA
     boolean sensor.

   - Send dashboard or other url to HAOSKiosk display based on event
     triggers or pre-programmed rotation (e.g., to sequentially view
     different cameras).

   - Create simple screensavers using a loop to iterate through an image
     folder and call `launch_url`

     See 'examples' folder for simple Bash script example screensaver.

2. Use custom command(s) to change internal parameters of HAOSKiosk and the
   luakit browser configuration.

______________________________________________________________________

## Gesture Commands

Each Gesture Command is a JSON-like key-value pair where the key is a valid
*Gesture String* corresponding to a specific sequence of button clicks or
finger taps and the value is an *Action Command* containing a structured
set of one or more commands to execute when the gesture is recognized.

The formats of the Gesture Strings and Action Commands are precisely
defined, so if they fail to load check your log for error messages.

### Gesture String Keys

Each Gesture String key is of form:

**`<CONTACTS>_<DEVICE>_<CLICKS>_<GESTURE>`**

where:

**`<CONTACTS>`** field captures he maximal contact set during the gesture.
Either:

- A number (`N`, `N+`, `N-`) representing the (maximum) number of contacts
  (buttons or fingers), where `N+` and `N-` respectively indicate greater
  than and less than or equal to `N`
  - List of button numbers and/or corresponding button names (for
    mouse-type devices only) e.g., `[Left, Right]`, `[1, 3]`, `[Left, 3]`

**`<DEVICE>`** field identifies the type of input contact either by:

- Device Type (e.g., `MOUSE`, `TOUCH`) or the wildcard `ANY`
- Mechanism (e.g., `Button`, `Finger`)

**`<CLICKS>`** field captures the number (`M`, `M+`, `M-`) of clicks/taps
in the gesture where `M+` and `M-` are respectively greater than or less
than or equal to `M` (e.g., `1` for single-click, `2` for double-click,
`2+` for 2 or more clicks)

**`<GESTURE>`** field specifies the general class or device-specific name
of the gesture

- Class (e.g., `CLICKTAP`, `DRAG`, `SWIPE`, `LONG`, `CORNER_<name>`) or the
  wildcard `ANY`
- Friendly Name (e.g., `Click`, `Tap`, `Drag`, `Swipe`, `Long Click`,
  `Long Tap`). Note the names may be device-specific (e.g., Click for
  Mouse, Tap for Touch)

#### Additional notes regarding gesture naming:

- `ANY` is a wildcard matching any gesture
- Corners are named: CORNER_TOPLEFT, CORNER_TOPRIGHT, CORNER_BOTLEFT,
  CORNER_BOTRIGHT
- `DRAG` and `SWIPE` differ primarily in velocity (`SWIPE` is faster)
- Both `DRAG` and `SWIPE` may include suffixes `_LEFT`, `_RIGHT`, `_UP`, or
  `_DOWN`
- Undirected `DRAG`/`SWIPE` act as wildcards for their directional variants
- `LONG` can take the optional device-specific suffixes `_CLICK` or `TAP`
- CORNER\_<name> triggers when click or tap is in within "click_dim" of the
  named corner (default 5 pixels)
- `DRAG`, `SWIPE`, and `LONG` (and their variants) are always single-click
  gestures
- Matching is case-insensitive

Note that Gesture String Keys are matched in order, so that you should
always enter keys from particular to more general when using wildcards

#### Validity Checks

- Single-click gestures cannot be used if more than 1 Click/Tap
- `Click` applies only to mouse devices; `Tap` applies only to touch
  devices

#### Valid Examples

```
[Left, Right]_MOUSE_3_CLICKTAP
[1,2,3]_MOUSE_1+_CORNER_TOPRIGHT
2_TOUCH_1_DRAG_LEFT
2_Button_1_Long Click
3_Finger_2_Tap
2+_Finger_1_Swipe_down
1_ANY_2-_CLICKTAP
1+_ANY_1+_ANY
```

#### Invalid Examples

```
1_Mouse_3-Tap     (Tap is for Touch)
1-Touch_2-Long    (Long gestures must be single contact)
```

### Action Commands

Action commands may be expressed in one of three forms:

1. **Single command string** e.g., `"ls -a -l"` Note that an empty string
   acts as a No-Op -- i.e., it will be ignored and can be used with
   wildcard gestures to block actions of lower priority.

2. **List of commands** - Each command may be either:

   - A string: `"echo hello"`
   - An argv-style list: `["ls", "-a", "-l"]`

Example `["echo hello", ["ls", "-a", "-l"]]`

Note that the commands themselves can either be shell commands or
kiosk-specific internal commands (see below) that begin with the prefix
'kiosk.'

3. **Command dictionary** with required key `"cmds":` and optional keys:
   `"msg":` and `"timeout"`

Examples:

```
{"cmds": "ls -al", "msg": "list all files", "timeout": 1}
{"cmds": ["echo hello", ["ls", "-al"]], "msg": "echo hello and list all files", "timeout": 5}
```

#### Kiosk-specific internal commands

- **kiosk.back**: Go back in browser history
- **kiosk.forward**: Go forward in browser history
- **kiosk.refresh_browser**: Reload current page
- **kiosk.launch_url <url>**: Launch <url> in existing tab/window.\
  If no <url> given, use HA_URL/HA_DASHBOARD as default
- **kiosk.display_on <timeout>**: Turn on display with optional timeout
- **kiosk.display_off**: Turn off display immediately
- **kiosk.toggle_keyboard**: Toggle onscreen keyboard
- **kiosk.toggle_audio**: Toggle mute state of default audio sink

### Defaults Gesture Command Bindings

The following gestures are included by default (but can be removed by
clicking on the `X` next to them):

- **Single Tap or Click in Top Right Corner**: *Toggle on-screen keyboard*

```
"1_ANY_1_CORNER_TOPRIGHT": {"cmds": "kiosk.toggle_keyboard", "msg": "Toggling Onboard keyboard..."}
```

- **Left Triple Mouse Click**: *Toggle on-screen keyboard*

```
"[Left]_MOUSE_3_CLICK": {"cmds": "kiosk.toggle_keyboard", "msg": "Toggling Onboard keyboard..."}
```

- **3-Finger Single Tap**: *Toggle on-screen keyboard*

```
"3_TOUCH_1_TAP": {"cmds": "kiosk.toggle_keyboard", "msg": "Toggling Onboard keyboard..."}
```

- **3-Finger Double Tap**: *Refresh Browser*

```
"3_TOUCH_2_TAP": {"cmds": "kiosk.refresh_browser", "msg": "Refresh Browser"}
```

- **3-Finger Triple Tap**: *Toggle audio mute*

```
"3_TOUCH_3_TAP": {"cmds": "kiosk.toggle_audio", "msg": "Toggle audio mute"}'
```

- **3-Finger Quadruple Tap**: *Save screenshot*

```
"3_TOUCH_4_TAP": {"cmds": "kiosk.screenshot", "msg": "Save screenshot"}'
```

- **3-Finger Left Swipe**: *Go forward one element in browser history*

```
"3_TOUCH_1_SWIPE_LEFT": {"cmds": "kiosk.forward", "msg": "Go forward in the history browser"}
```

- **3-Finger Right Swipe**: *Go back one element in browser history*

```
"3_TOUCH_1_SWIPE_RIGHT": {"cmds": "kiosk.back", "msg": "Go back in the history browser"}
```

- **2-Finger Triple Tap**: *Restore Default HA dashboard
  (HA_URL/HA_Dashboard)*

```
"2_TOUCH_3_TAP": {"cmds": "kiosk.launch_url", "msg": "Restore default dashboard: HA_URL/HA_DASHBOARD"}
```

Note: Earlier versions also opened Google search with a 2-Finger
Quadruple Tap. This was removed since the kiosk should stay on Home
Assistant. To add a gesture that opens another web site, add the site to
*Allowed Domains* and add for example:

```
"2_TOUCH_4_TAP": {"cmds": [["kiosk.launch_url", "www.yr.no"]], "msg": "Open weather forecast"}
```

Note if you didn't have the built-in functions, you could have manually
implemented the above as:

```
"1_ANY_1_CORNER_TOPRIGHT": {"cmds": [["dbus-send", "--type=method_call", "--dest=org.onboard.Onboard", "/org/onboard/Onboard/Keyboard", "org.onboard.Onboard.Keyboard.ToggleVisible"]], "msg": "Toggling Onboard keyboard..."}

"[Left]_MOUSE_3_CLICK": {"cmds": [["dbus-send", "--type=method_call", "--dest=org.onboard.Onboard", "/org/onboard/Onboard/Keyboard", "org.onboard.Onboard.Keyboard.ToggleVisible"]], "msg": "Toggling Onboard keyboard..."}

"3_TOUCH_1_TAP": {"cmds": [["dbus-send", "--type=method_call", "--dest=org.onboard.Onboard", "/org/onboard/Onboard/Keyboard", "org.onboard.Onboard.Keyboard.ToggleVisible"]], "msg": "Toggling Onboard keyboard..."}

"3_TOUCH_2_TAP": {"cmds": [["xdotool", "key", "--clearmodifiers ctrl+r"]], "msg": "Refresh Browser"}

"3_TOUCH_3_TAP": {"cmds": [["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"]], "msg": "Toggle audio mute"}'

"3_TOUCH_1_SWIPE_LEFT": {"cmds": [["xdotool", "key", "--clearmodifiers", "ctrl+Right"]], "msg": "Go forward in the history browser"}

"3_TOUCH_1_SWIPE_RIGHT": {"cmds": [["xdotool", "key", "--clearmodifiers", "ctrl+Left"]], "msg": "Go back in the history browser"}

"2_TOUCH_3_TAP": {"cmds": "luakit \"$HA_URL/$HA_DASHBOARD\"", "msg": "Restore default dashboard"}
```

______________________________________________________________________

## KEYBOARD SHORTCUTS

The following new fixed keyboard shortcuts are defined (but subject to
change).

- **Ctrl+o:** *Toggle Onboard onscreen keyboard*

- **Ctrl+r:** *Reload page*

- **Ctrl+Left:** *Go back in the browser tab history*

- **Ctrl+Right:** *Go forward in the browser tab history*

- **Ctrl+Alt+t:** *Open new tab*

- **Ctrl+Alt+Shift+t:** *Close current tab*

- **Ctrl+Alt+w:** *Open new window*

- **Ctrl+Alt+Shift+w:** *Close current window* (except for last window)

- **Ctl+Alt+Left:** *Previous tab*

- **Ctl+Alt+Right:** *Next tab*

- **Ctl+Alt+Shift+Left:** *Previous window* (Also: **Alt+Shift+Tab**)

- **Ctl+Alt+Shift+Right:** *Next window* (Also: **Alt+Tab**)

- **Ctrl+Alt+k:** *Take screenshot and save to /media/screenshots*

- **Ctrl+Alt+h:** *Switch between dashboard and HA terminal* (if HA
  Terminal Add-on is set)

- **Ctrl+Alt+c:** *Open/close the HA console (`ha` command line) on half of
  the screen* (if HA Console is enabled)

Note that the Onbox Window manager defines many other default bindings.

______________________________________________________________________

## MISCELLANEOUS NOTES

#### Luakit browser

The Luakit browser is launched in kiosk-like (*passthrough*) mode. In
general, you want to stay in `passthrough` mode to preserve the kiosk-like
experience and pass all keystrokes to the browser page (except for explicit
bindings as defined above)

Luakit modes and commands are similar to vi

- To enter *normal* mode (similar to command mode in `vi`), press
  `ctl-alt-esc`.

- To return to *passthrough* mode, press `ctl-Z` or alternatively, press
  `i` to enter *insert*

See [luakit documentation](https://wiki.archlinux.org/title/Luakit) for
further usage information and available commands.

______________________________________________________________________

## TROUBLESHOOTING

- If the display is not working on an RPi3, try adding the following lines
  to the `[pi3]` section of your `config.txt` on the boot partition:

  ```
  dtoverlay=vc4-fkms-v3d
  max_framebuffers=2
  ```

- If you see black borders (underscan) around the display on a Raspberry Pi
  you can disable overscan in `config.txt` on the boot partition:

  ```
  disable_overscan=1
  ```
