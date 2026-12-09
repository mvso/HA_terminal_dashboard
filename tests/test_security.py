"""
Security regression tests for the HAOS Kiosk add-on (mvso fork).

Run from the repository root with:
    python3 -m unittest discover -s tests -v

Needs only the Python standard library. Extra tests run when available:
  - REST server middleware tests need 'aiohttp' (pip install aiohttp)
  - userconf.lua quoting tests need a Lua interpreter (lua5.1, lua or luajit)
"""
# pylint: disable=missing-function-docstring,missing-class-docstring,import-outside-toplevel
from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import re
import shutil
import site
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True  # Don't leave __pycache__ in the add-on folder

ROOT = Path(__file__).resolve().parent.parent
ADDON = ROOT / "haoskiosk"
sys.path.insert(0, str(ADDON))

try:
    import aiohttp  # noqa: F401  # pylint: disable=unused-import
    HAVE_AIOHTTP = True
except ImportError:
    HAVE_AIOHTTP = False

try:
    import Xlib  # noqa: F401  # pylint: disable=unused-import
    HAVE_XLIB = True
except ImportError:
    HAVE_XLIB = False
HAVE_X_TOOLS = HAVE_XLIB and all(shutil.which(p) for p in ("Xvfb", "openbox", "xterm", "xdotool", "xprop"))

LUA = next((p for p in ("lua5.1", "luajit", "lua", "lua5.4") if shutil.which(p)), None)


def load_module(name: str, path: Path) -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def load_rest_server(env: dict[str, str] | None = None) -> types.ModuleType:
    """Import rest_server.py (stubbing aiohttp if it isn't installed)."""
    if not HAVE_AIOHTTP and "aiohttp" not in sys.modules:
        stub = types.ModuleType("aiohttp")
        stub.web = types.SimpleNamespace(middleware=lambda f: f)  # type: ignore[attr-defined]
        sys.modules["aiohttp"] = stub
    with mock.patch.dict(os.environ, env or {}, clear=False):
        return load_module("rest_server", ADDON / "rest_server.py")


def load_gesture_engine() -> types.ModuleType:
    """Import mouse_touch_inputs.py with Xlib stubbed out and no command-line arguments."""
    xlib = types.ModuleType("Xlib")
    xlib.display = types.SimpleNamespace()  # type: ignore[attr-defined]
    drawable = types.ModuleType("Xlib.xobject.drawable")
    drawable.Window = object  # type: ignore[attr-defined]
    with mock.patch.dict(sys.modules, {"Xlib": xlib, "Xlib.xobject": types.ModuleType("Xlib.xobject"),
                                       "Xlib.xobject.drawable": drawable}), \
         mock.patch.object(sys, "argv", ["mouse_touch_inputs.py"]):
        return load_module("mouse_touch_inputs", ADDON / "mouse_touch_inputs.py")


def fake_which(prog: str, path: str | None = None) -> str:  # pylint: disable=unused-argument
    """Pretend every program exists in /usr/bin (the test machine may not have xdotool, luakit, ...)."""
    return "/usr/bin/" + os.path.basename(prog)


# Commands that must always be blocked (they run other programs, write files, or read secrets)
BYPASS_COMMANDS = [
    "echo hi\nid",                                      # newline = hidden command separator
    "echo hi\rid",
    "echo ok; id 'x;'",                                 # unbalanced quotes used to skip the check
    "echo x > /tmp/a.lua",                              # redirection writes files
    "echo x >> /tmp/a.lua",
    "cat < /etc/shadow",
    "ls -la <(id)",                                     # process substitution
    "xdotool exec id",                                  # xdotool runs any program
    "xdotool key a exec id",
    "xdotool /tmp/script",                              # xdotool script file
    "luakit -c /tmp/x.lua",                             # luakit config = Lua code
    "luakit file:///etc/passwd",
    "luakit javascript:alert(1)",
    "dbus-send --dest=org.luakit /x y",                 # talk to the browser directly
    "dbus-send --system --dest=org.onboard.Onboard /x y",
    "dbus-send --print-reply /x y",                     # no destination
    "cat /data/options.json",                           # add-on secrets
    "cat /proc/1/environ",
    "grep -r X /run/s6/container_environment",
    "cat /root/.config/luakit/userconf.lua",
    "echo a;id",                                        # non-whitelisted program
    "echo $(id)",
]

# Commands that must keep working
ALLOWED_COMMANDS = [
    "echo hi",
    "echo hi 2>&1",
    "ls /media >/dev/null 2>&1",
    "xdotool key ctrl+r",
    "luakit -n http://example.com",
    "xset dpms force off",
    "echo $HA_URL",
    "ping -c 1 192.168.1.1 | tail -1",
    "notify-send 'Hello there'",
    "echo 'a > b'",                                     # quoted '>' is not a redirection
    "date && echo done",
    "dbus-send --type=method_call --dest=org.onboard.Onboard /org/onboard/Onboard/Keyboard "
    "org.onboard.Onboard.Keyboard.ToggleVisible",
]


# Broad whitelist (the pre-1.4.0 default) so the tests check the extra protections, not just the whitelist
BROAD_WHITELIST = "cat|date|dbus-send|echo|false|grep|head|ls|luakit|notify-send|ping|ping6|ps|pstree|sleep|tail|test|top|tree|true|xdotool|xset"


class TestRestCommandFilter(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rs = load_rest_server({"COMMAND_WHITELIST": BROAD_WHITELIST})

    def test_bypasses_blocked(self) -> None:
        with mock.patch("shutil.which", fake_which):
            for cmd in BYPASS_COMMANDS:
                with self.subTest(cmd=cmd):
                    allowed, reason = self.rs.is_command_allowed(cmd)
                    self.assertFalse(allowed, f"should be blocked: {cmd!r}")
                    self.assertTrue(reason)

    def test_normal_commands_allowed(self) -> None:
        with mock.patch("shutil.which", fake_which):
            for cmd in ALLOWED_COMMANDS:
                with self.subTest(cmd=cmd):
                    allowed, reason = self.rs.is_command_allowed(cmd)
                    self.assertTrue(allowed, f"should be allowed: {cmd!r} ({reason})")

    def test_user_commands_get_no_secrets(self) -> None:
        secrets = {"HA_PASSWORD": "pw", "REST_BEARER_TOKEN": "tok", "VNC_SERVER": "vnc",
                   "SUPERVISOR_TOKEN": "sup", "HASSIO_TOKEN": "hassio", "HA_URL": "http://localhost:8123"}
        with mock.patch.dict(os.environ, secrets):
            from command_security import user_command_env
            env = user_command_env()
        for name in ("HA_PASSWORD", "REST_BEARER_TOKEN", "VNC_SERVER", "SUPERVISOR_TOKEN", "HASSIO_TOKEN"):
            self.assertNotIn(name, env)
        self.assertEqual(env["HA_URL"], "http://localhost:8123")  # Non-secret variables are kept

    def test_launch_url_validation(self) -> None:
        good = ["http://homeassistant.local:8123/lovelace/0?kiosk", "example.com/a#b",
                "192.168.1.5:8123", "about:blank", "https://ha.example.com/dashboard-test"]
        bad = ["http://x.invalid/'$(id)'", "http://a.com/`id`", "http://a.com/a\\b",
               'http://a.com/"x', "http://a.com/<script>", "file:///etc/passwd", "javascript:alert(1)", 123]
        for url in good:
            with self.subTest(url=url):
                self.assertTrue(self.rs.is_valid_url(url))
        for url in bad:
            with self.subTest(url=url):
                self.assertFalse(self.rs.is_valid_url(url))


@unittest.skipUnless(HAVE_AIOHTTP, "aiohttp not installed")
class TestRestMiddleware(unittest.TestCase):
    """Requests from web browsers (CSRF / DNS rebinding) must be refused unless a bearer token is used."""

    def _run(self, token: str | None, requests: list[tuple[str, str, dict[str, str]]]) -> list[int]:
        rs = load_rest_server({"COMMAND_WHITELIST": "echo"})
        rs.REST_BEARER_TOKEN = token
        from aiohttp.test_utils import TestClient, TestServer

        async def go() -> list[int]:
            statuses = []
            async with TestClient(TestServer(await rs.create_app())) as client:
                for method, path, headers in requests:
                    resp = await client.request(method, path, json={"cmd": "echo hi"}, headers=headers)
                    statuses.append(resp.status)
            return statuses
        return asyncio.run(go())

    def test_without_token(self) -> None:
        statuses = self._run(None, [
            ("POST", "/run_command", {}),                                   # HA rest_command / curl
            ("POST", "/run_command", {"Origin": "http://evil.example"}),    # web page
            ("POST", "/run_command", {"Origin": "null"}),                   # sandboxed page
            ("POST", "/run_command", {"Sec-Fetch-Mode": "cors"}),           # fetch() without Origin
            ("GET", "/health", {}),
        ])
        self.assertEqual(statuses, [200, 403, 403, 403, 200])

    def test_with_token(self) -> None:
        statuses = self._run("s3cret", [
            ("POST", "/run_command", {"Authorization": "Bearer s3cret"}),
            ("POST", "/run_command", {"Authorization": "Bearer s3cret", "Origin": "http://my.dashboard"}),
            ("POST", "/run_command", {"Authorization": "Bearer wrong"}),
            ("POST", "/run_command", {}),
        ])
        self.assertEqual(statuses, [200, 200, 401, 401])

    def test_run_command_cannot_read_secrets(self) -> None:
        rs = load_rest_server({"COMMAND_WHITELIST": "echo", "HA_PASSWORD": "pw-should-not-leak"})
        result = asyncio.run(rs.execute_command("echo $HA_PASSWORD"))
        self.assertTrue(result["success"])
        self.assertNotIn("pw-should-not-leak", result["stdout"])


class TestGestureCommandFilter(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        with mock.patch.dict(os.environ, {"COMMAND_WHITELIST": BROAD_WHITELIST}):
            cls.mti = load_gesture_engine()
        cls.parser = next(c for c in vars(cls.mti).values()
                          if isinstance(c, type) and "_parse_command_value" in vars(c))

    def parse(self, value: object) -> None:
        with mock.patch("shutil.which", fake_which):
            self.parser._parse_command_value(value)

    def test_bypasses_blocked(self) -> None:
        for cmd in BYPASS_COMMANDS:
            with self.subTest(cmd=cmd):
                with self.assertRaises(ValueError):
                    self.parse(cmd)

    def test_documented_gestures_still_work(self) -> None:
        """Every gesture in config.yaml, gesture_commands.json and the README must still be accepted."""
        values: list[str] = []
        for line in (ADDON / "config.yaml").read_text().splitlines():
            if line.strip().startswith("- '\""):
                values.append(line.strip()[3:-1])
        for path in (ADDON / "README.md", ADDON / "gesture_commands.json"):
            for line in path.read_text().splitlines():
                line = line.strip().rstrip(",")
                if re.match(r'^"[^"]+":\s*[\[{"]', line):
                    values.append(line)
        checked = 0
        for value in values:
            try:
                gesture = json.loads("{" + value + "}")
            except json.JSONDecodeError:
                continue  # Not a gesture line (e.g., other JSON in the README)
            for key, cmd in gesture.items():
                with self.subTest(gesture=key):
                    self.parse(cmd)
                    checked += 1
        self.assertGreater(checked, 10)


@unittest.skipUnless(LUA, "no Lua interpreter")
class TestUserconfLua(unittest.TestCase):
    """Helpers in userconf.lua: shell quoting of URLs and exact (non-pattern) URL prefix matching."""

    @classmethod
    def setUpClass(cls) -> None:
        source = (ADDON / "userconf.lua").read_text()
        funcs = [re.search(rf"^local function {name}\(.*?^end$", source, re.S | re.M) for name in ("starts_with", "shell_quote")]
        assert all(funcs), "helper functions not found in userconf.lua"
        cls.helpers = "\n".join(f.group(0) for f in funcs if f)

    def lua(self, code: str, cwd: str) -> str:
        assert LUA
        return subprocess.run([LUA, "-e", self.helpers + "\n" + code], capture_output=True, text=True,
                              check=True, cwd=cwd).stdout.strip()

    def test_shell_quote_blocks_injection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = self.lua("""os.execute("echo " .. shell_quote("http://x.invalid/'$(touch${IFS}PWNED)'"))""", tmp)
            self.assertEqual(out, "http://x.invalid/'$(touch${IFS}PWNED)'")
            self.assertFalse(Path(tmp, "PWNED").exists())

    def test_login_url_exact_match(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = "http://homeassistant.local:8123/auth/authorize?response_type=code"
            out = self.lua(f"""
                print(starts_with("{base}&client_id=x", "{base}"))
                print(starts_with("http://homeassistant-local:8123/auth/authorize?response_type=code", "{base}"))
                print(starts_with("http://homeassistantXlocal:8123/auth/authorize?response_type=code", "{base}"))
            """, tmp)
            self.assertEqual(out.split(), ["true", "false", "false"])


@unittest.skipUnless(LUA, "no Lua interpreter")
class TestBrowserDomainGuard(unittest.TestCase):
    """userconf.lua: the kiosk browser only shows the HA host plus 'allowed_domains'."""

    @classmethod
    def setUpClass(cls) -> None:
        source = (ADDON / "userconf.lua").read_text()
        block = re.search(r"^-- Domains the browser may show.*?^local home_url.*?$", source, re.S | re.M)
        func = re.search(r"^local function is_allowed_uri\(.*?^end$", source, re.S | re.M)
        assert block and func, "domain guard not found in userconf.lua"
        cls.code = block.group(0) + "\n" + func.group(0)

    def allowed(self, ha_url: str, allowed_domains: str, uris: list[str]) -> list[bool]:
        assert LUA
        lines = "\n".join(f"print(is_allowed_uri({json.dumps(u)}))" for u in uris)
        script = (f"local ha_url = {json.dumps(ha_url)}\n"
                  "local ha_url_base = ha_url:match('^(https?://[%w%.%-%%:]+)') or ha_url\n"
                  f"local _getenv = os.getenv; os.getenv = function(k) if k == 'ALLOWED_DOMAINS' then return {json.dumps(allowed_domains)} end return _getenv(k) end\n"
                  + self.code + "\n" + lines)
        out = subprocess.run([LUA, "-e", script], capture_output=True, text=True, check=True).stdout.split()
        return [x == "true" for x in out]

    def test_default_only_ha(self) -> None:
        uris = ["http://localhost:8123/lovelace/0", "http://127.0.0.1:8123/", "about:blank",
                "https://www.google.com/", "http://localhost.evil.com/", "file:///etc/passwd",
                "javascript:alert(1)", "http://evil.com/?localhost", "http://user@evil.com/"]
        self.assertEqual(self.allowed("http://localhost:8123", "", uris),
                         [True, True, True, False, False, False, False, False, False])

    def test_allowed_domains(self) -> None:
        uris = ["https://ha.example.com/x", "https://cam.example.org/", "https://www.yr.no/",
                "https://yr.no.evil.com/", "https://notyr.no/", "https://other.com/"]
        self.assertEqual(self.allowed("https://ha.example.com", "example.org, yr.no", uris),
                         [True, True, True, False, False, False])

    def test_wildcard_allows_any_web_page(self) -> None:
        self.assertEqual(self.allowed("http://localhost:8123", "*", ["https://other.com/", "file:///etc/passwd"]),
                         [True, False])


@unittest.skipUnless(LUA, "no Lua interpreter")
class TestTerminalToggle(unittest.TestCase):
    """userconf.lua: Ctrl+Alt+h switches between the dashboard and the HA terminal tab."""

    def run_toggle(self, terminal_addon: str, tabs: list[str], current: int, presses: int = 1) -> str:
        assert LUA
        source = (ADDON / "userconf.lua").read_text()
        parts = [re.search(rf"^local function {name}\(.*?^end$", source, re.S | re.M) for name in
                 ("starts_with", "is_terminal_uri", "toggle_terminal")]
        term = re.search(r"^-- Optional HA terminal.*?^local terminal_url = .*?$", source, re.S | re.M)
        assert all(parts) and term
        script = (f"local ha_url_base = 'http://localhost:8123'; local home_url = 'http://localhost:8123/lovelace'\n"
                  "local msg = {info = function() end, warn = function(...) print('WARN') end}\n"
                  f"local _getenv = os.getenv; os.getenv = function(k) if k == 'TERMINAL_ADDON' then return {json.dumps(terminal_addon)} end return _getenv(k) end\n"
                  + term.group(0) + "\n" + "\n".join(p.group(0) for p in parts if p) + "\n"
                  f"local tabs = {{}}; for _, u in ipairs({{{', '.join(json.dumps(t) for t in tabs)}}}) do tabs[#tabs+1] = {{uri = u}} end\n"
                  f"local cur = {current}\n"
                  "local w = {tabs = {children = tabs, current = function() return cur end}}\n"
                  "function w:goto_tab(i) cur = i end\n"
                  "function w:new_tab(u, o) tabs[#tabs+1] = {uri = u}; if o and o.switch then cur = #tabs end end\n"
                  f"for _ = 1, {presses} do toggle_terminal(w) end\n"
                  "local out = {}; for i, t in ipairs(tabs) do out[#out+1] = (i == cur and '*' or '') .. t.uri end\n"
                  "print(table.concat(out, ' '))")
        return subprocess.run([LUA, "-e", script], capture_output=True, text=True, check=True).stdout.strip()

    def test_disabled_by_default(self) -> None:
        self.assertEqual(self.run_toggle("", ["http://localhost:8123/lovelace"], 1),
                         "WARN\n*http://localhost:8123/lovelace")

    def test_open_and_switch_back_and_forth(self) -> None:
        dash, term = "http://localhost:8123/lovelace", "http://localhost:8123/hassio/ingress/core_ssh"
        self.assertEqual(self.run_toggle("core_ssh", [dash], 1, 1), f"{dash} *{term}")  # Opens terminal tab
        self.assertEqual(self.run_toggle("core_ssh", [dash], 1, 2), f"*{dash} {term}")  # Back to dashboard
        self.assertEqual(self.run_toggle("core_ssh", [dash], 1, 3), f"{dash} *{term}")  # Same terminal tab again

    def test_slug_is_sanitized(self) -> None:
        out = self.run_toggle("core_ssh/../../x?y", ["http://localhost:8123/lovelace"], 1)
        self.assertIn("http://localhost:8123/hassio/ingress/core_sshxy", out)

    def test_terminal_never_auto_refreshed(self) -> None:
        self.assertIn("if is_terminal_uri(view.uri) then return end", (ADDON / "userconf.lua").read_text())


class TestHaConsoleShell(unittest.TestCase):
    """ha_console_shell.sh only ever runs 'ha' (never a shell) with the typed arguments."""

    def run_console(self, lines: list[str]) -> list[list[str]]:
        with tempfile.TemporaryDirectory() as tmp:
            calls = Path(tmp, "calls")
            fake_ha = Path(tmp, "ha")
            fake_ha.write_text(f"#!/bin/bash\nprintf '%s\\0' \"$@\" >> {calls}; printf '\\n' >> {calls}\n")
            fake_ha.chmod(0o755)
            env = {**os.environ, "PATH": f"{tmp}:{os.environ['PATH']}", "HOME": tmp}
            subprocess.run(["bash", str(ADDON / "ha_console_shell.sh")], input="\n".join(lines) + "\n",
                           capture_output=True, text=True, env=env, timeout=30, check=False, cwd=tmp)
            self.assertFalse(Path(tmp, "PWNED").exists(), "a shell command was run")
            raw = calls.read_text() if calls.exists() else ""
        return [[a for a in line.split("\0") if a] for line in raw.split("\n") if line]

    def test_commands_and_quoting(self) -> None:
        calls = self.run_console(["core info", "ha addons stop abc_haoskiosk",
                                  "addons options x --options '{\"a\": 1}'", "", "exit", "core info"])
        self.assertEqual(calls, [["banner"], ["core", "info"], ["addons", "stop", "abc_haoskiosk"],
                                 ["addons", "options", "x", "--options", '{"a": 1}']])

    def test_no_shell_injection(self) -> None:
        tmp_marker = "touch PWNED"
        calls = self.run_console([f"core info; {tmp_marker}", f"core $({tmp_marker})", f"core `{tmp_marker}`",
                                  "login", "core 'unbalanced"])
        self.assertEqual(calls[0], ["banner"])
        self.assertEqual(calls[1], ["core", "info;", "touch", "PWNED"])  # Passed to 'ha' as plain words
        self.assertEqual(calls[2], ["core", "$(touch", "PWNED)"])
        self.assertEqual(calls[3], ["core", "`touch", "PWNED`"])
        self.assertEqual(len(calls), 4)  # 'login' and invalid input don't run anything


class TestHaCliDownload(unittest.TestCase):
    def test_every_arch_pinned_with_checksum(self) -> None:
        dockerfile = (ADDON / "Dockerfile").read_text()
        arches = re.search(r"(?ms)^arch:\n(.*?)\n\n", (ADDON / "config.yaml").read_text())
        assert arches
        for arch in re.findall(r"- (\w+)", arches.group(1)):
            with self.subTest(arch=arch):
                self.assertRegex(dockerfile, rf"{arch}\)\s+CLI_VERSION=[\d.]+;\s+CLI_SHA256=[0-9a-f]{{64}} ;;")
        self.assertIn("sha256sum -c", dockerfile)


class TestScreenshotLimit(unittest.TestCase):
    def test_oldest_screenshots_deleted(self) -> None:
        from command_security import prune_screenshots
        with tempfile.TemporaryDirectory() as tmp:
            for i in range(5):
                path = Path(tmp, f"shot{i}.jpg")
                path.write_text("x")
                os.utime(path, (1000 + i, 1000 + i))
            Path(tmp, "notes.txt").write_text("keep")  # Not a screenshot
            deleted = prune_screenshots(tmp, keep=3)
            self.assertEqual(sorted(deleted), ["shot0.jpg", "shot1.jpg"])
            self.assertEqual(sorted(os.listdir(tmp)), ["notes.txt", "shot2.jpg", "shot3.jpg", "shot4.jpg"])


class TestAddonConfig(unittest.TestCase):
    def test_strict_default_whitelist(self) -> None:
        readers = {"cat", "grep", "head", "tail", "tree", "ls", "ps", "pstree", "top"}
        config = (ADDON / "config.yaml").read_text()
        default = re.search(r'(?m)^  command_whitelist: "(.*)"', config)
        assert default
        for source in (default.group(1), load_rest_server().DEFAULT_COMMAND_WHITELIST_REGEX):
            self.assertFalse(readers & set(source.split("|")), source)

    def test_no_ingress_and_no_google_default(self) -> None:
        config = (ADDON / "config.yaml").read_text()
        self.assertNotRegex(config, r"(?m)^ingress:\s*true")
        self.assertNotIn("google", config.lower())

    def test_translation_keys_match_options(self) -> None:
        config = (ADDON / "config.yaml").read_text()
        schema = config.split("\nschema:\n", 1)[1].split("\ntranslations:", 1)[0]
        options = set(re.findall(r"(?m)^  (\w+):", schema))
        translated = set(re.findall(r"(?m)^  (\w+):", (ADDON / "translations" / "en.yaml").read_text()))
        self.assertEqual(translated - options, set(), "translations for options that don't exist")
        self.assertEqual(options - translated, set(), "options without a translation")

    def test_no_unused_api_access(self) -> None:
        config = (ADDON / "config.yaml").read_text()
        self.assertNotRegex(config, r"(?m)^homeassistant_api:\s*true")
        self.assertNotRegex(config, r"(?m)^auth_api:\s*true")

    def test_shared_module_in_image(self) -> None:
        self.assertIn("command_security.py", (ADDON / "Dockerfile").read_text())


class TestKeyboardNotLeakedToServerConsole(unittest.TestCase):
    """Keys typed in the kiosk must not also reach the HAOS console ('ha >' prompt) behind it."""
    def test_keyboards_grabbed_with_evdev(self) -> None:
        conf = (ADDON / "xorg.conf.default").read_text()
        sections = re.findall(r'(?ms)^Section "InputClass"\n(.*?)^EndSection', conf)
        keyboard = [s for s in sections if re.search(r'MatchIsKeyboard\s+"on"', s)]
        self.assertEqual(len(keyboard), 1)
        self.assertIs(keyboard[0], sections[-1], "keyboard section must come last (wins for combo devices)")
        self.assertRegex(keyboard[0], r'Driver\s+"evdev"')  # libinput ignores GrabDevice
        self.assertRegex(keyboard[0], r'Option\s+"GrabDevice"\s+"true"')
        self.assertRegex((ADDON / "Dockerfile").read_text(), r"(?m)^\s+xf86-input-evdev \\$")


class TestSplitScreenBuild(unittest.TestCase):
    def test_only_packages_from_main_or_community(self) -> None:
        # 'wmctrl' is only in Alpine 'testing', so 'apk add' failed and the add-on could not be built
        self.assertNotIn("wmctrl", (ADDON / "Dockerfile").read_text())
        self.assertNotIn("wmctrl", (ADDON / "ha_console.sh").read_text())

    def test_scripts_in_image(self) -> None:
        dockerfile = (ADDON / "Dockerfile").read_text()
        for name in ("ha_console.sh", "ha_console_shell.sh", "winctl.py"):
            with self.subTest(name=name):
                self.assertRegex(dockerfile, rf"(?m)^COPY .*\b{re.escape(name)}\b.* /$")


@unittest.skipUnless(HAVE_X_TOOLS, "needs Xvfb, openbox, xterm, xdotool, xprop and python-xlib")
class TestSplitScreenConsole(unittest.TestCase):
    """Ctrl+Alt+c in a real X server with the add-on's Openbox configuration."""
    SIZE: str | None = None  # Option ha_console_size (None: not set, default 50%)
    CONSOLE_X = 640          # Expected left edge of the console on the 1280x720 screen

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for name in ("ha_console.sh", "ha_console_shell.sh", "winctl.py"):
            shutil.copy(ADDON / name, self.tmp / name)
        home = self.tmp / "home"
        home.mkdir()
        # (Keep Python packages installed with 'pip --user' visible after changing HOME, as on GitHub Actions)
        self.env = dict(os.environ, HOME=str(home), HA_CONSOLE="true", PYTHONUSERBASE=site.getuserbase())
        self.env.pop("HA_CONSOLE_SIZE", None)
        # Openbox must read ~/.config/openbox/rc.xml, as in the add-on (GitHub Actions sets XDG_CONFIG_HOME)
        for var in ("XDG_CONFIG_HOME", "XDG_CONFIG_DIRS"):
            self.env.pop(var, None)
        if self.SIZE is not None:
            self.env["HA_CONSOLE_SIZE"] = self.SIZE

        # Openbox configuration exactly as run.sh writes it (console script path adjusted)
        run_sh = (ADDON / "run.sh").read_text()
        rc_setup = run_sh.split("## Change key bindings\n", 1)[1].split("# Start openbox", 1)[0]
        rc_setup = rc_setup.replace("<command>/ha_console.sh</command>", f"<command>{self.tmp}/ha_console.sh</command>")
        subprocess.run(["bash", "-c", rc_setup], env=self.env, check=True)

        # X server on a free display
        read_fd, write_fd = os.pipe()
        self.start(["Xvfb", "-displayfd", str(write_fd), "-screen", "0", "1280x720x24"], pass_fds=(write_fd,))
        os.close(write_fd)
        with os.fdopen(read_fd) as pipe:
            self.env["DISPLAY"] = ":" + pipe.readline().strip()
        self.oblog = self.tmp / "openbox.log"
        self.start(["sh", "-c", f"exec openbox > {self.oblog} 2>&1"])
        self.wait_for(lambda: "window id" in self.xprop_root("_NET_SUPPORTING_WM_CHECK"))
        subprocess.run(["sleep", "1"], check=True)  # Let Openbox finish starting up (key grabs)
        self.start(["xterm", "-class", "luakit", "-e", "sleep", "60"])  # Stands in for the browser
        self.browser = self.wait_for(lambda: self.winctl("list", "luakit").split())[0]
        # The first synthetic key press after Xvfb starts is sometimes lost: send a harmless one first
        subprocess.run(["xdotool", "key", "shift"], env=self.env, check=True)
        subprocess.run(["sleep", "0.5"], check=True)

    def xprop_root(self, prop: str) -> str:
        return subprocess.run(["xprop", "-root", prop], env=self.env,
                              capture_output=True, text=True, check=True).stdout

    def start(self, cmd: list[str], pass_fds: tuple[int, ...] = ()) -> None:
        out = open(self.tmp / f"{Path(cmd[0]).name}.log", "ab")  # pylint: disable=consider-using-with
        self.addCleanup(out.close)
        proc = subprocess.Popen(cmd, env=self.env, pass_fds=pass_fds, stdout=out, stderr=subprocess.STDOUT)
        self.addCleanup(proc.wait)
        self.addCleanup(proc.terminate)  # (Not kill: Xvfb must remove its lock file)

    def wait_for(self, check, timeout: float = 10.0):  # type: ignore[no-untyped-def]
        """Return the first true result of check() (polled until 'timeout' seconds)."""
        last_error = ""
        for _ in range(int(timeout / 0.1)):
            try:
                result = check()
            except subprocess.CalledProcessError as e:  # X server/window manager not ready yet
                result, last_error = None, f"{e.cmd}: {e.stderr}"
            if result:
                return result
            subprocess.run(["sleep", "0.1"], check=True)
        logs = "\n".join(f"--- {log.name}:\n{log.read_text(errors='replace')[-2000:]}"
                         for log in sorted(self.tmp.glob("*.log")))
        self.fail(f"timed out; last error: {last_error}\n{logs}")

    def press_ctrl_alt_c(self, expected: str) -> None:
        """Press Ctrl+Alt+c until Openbox runs ha_console.sh (synthetic keys in Xvfb are sometimes lost)."""
        before = self.oblog.read_text().count(expected)
        for _ in range(5):
            subprocess.run(["xdotool", "key", "ctrl+alt+c"], env=self.env, check=True)
            for _ in range(20):
                if self.oblog.read_text().count(expected) > before:
                    return
                subprocess.run(["sleep", "0.1"], check=True)
        keymap = subprocess.run(["xmodmap", "-pm"], env=self.env, capture_output=True,
                                text=True).stdout if shutil.which("xmodmap") else "(xmodmap not installed)"
        self.fail(f"Ctrl+Alt+c did not reach Openbox; modifiers:\n{keymap}\n{self.oblog.read_text()}")

    def winctl(self, *args: str) -> str:
        return subprocess.run([sys.executable, str(self.tmp / "winctl.py"), *args], env=self.env,
                              capture_output=True, text=True, check=True).stdout

    def geometry(self, win: str) -> tuple[int, int, int, int]:
        out = subprocess.run(["xdotool", "getwindowgeometry", str(int(win, 16))], env=self.env,
                             capture_output=True, text=True, check=True).stdout
        x, y = map(int, re.search(r"Position: (-?\d+),(-?\d+)", out).groups())  # type: ignore[union-attr]
        w, h = map(int, re.search(r"Geometry: (\d+)x(\d+)", out).groups())  # type: ignore[union-attr]
        return x, y, w, h

    def test_open_and_close(self) -> None:
        self.assertEqual(self.winctl("geometry").split(), ["1280", "720"])
        self.winctl("fullscreen", "on", self.browser)
        self.wait_for(lambda: self.geometry(self.browser) == (0, 0, 1280, 720))
        subprocess.run(["sleep", "0.5"], check=True)

        # Open: browser on the left half, console on the right half
        self.press_ctrl_alt_c("Opening console")
        console = self.wait_for(lambda: self.winctl("list", "haconsole").split())
        edge = self.CONSOLE_X
        self.wait_for(lambda: self.geometry(console[0])[0] >= edge - 2 and self.geometry(self.browser)[2] <= edge + 2)
        self.assertGreater(self.geometry(console[0])[2], 1280 - edge - 20)  # (xterm rounds to whole characters)
        self.assertGreater(self.geometry(self.browser)[2], edge - 10)

        # Close: console gone, browser full screen again
        self.press_ctrl_alt_c("Closing console")
        self.wait_for(lambda: not self.winctl("list", "haconsole").split())
        self.wait_for(lambda: self.geometry(self.browser) == (0, 0, 1280, 720))
        log = self.oblog.read_text()
        self.assertIn("[ha_console] Opening console (screen 1280x720, console ", log)
        self.assertIn("[ha_console] Closing console", log)


class TestSplitScreenConsoleSize(TestSplitScreenConsole):
    """Option ha_console_size: console takes 30% of the screen width."""
    SIZE = "30"
    CONSOLE_X = 896  # 1280 * 70%


class TestSplitScreenConsoleInvalidSize(TestSplitScreenConsole):
    """Invalid ha_console_size falls back to 50%."""
    SIZE = "95; touch PWNED"
    CONSOLE_X = 640

    def test_open_and_close(self) -> None:
        super().test_open_and_close()
        self.assertIn("Invalid ha_console_size", self.oblog.read_text())

if __name__ == "__main__":
    unittest.main()
