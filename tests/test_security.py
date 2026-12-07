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


class TestRestCommandFilter(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rs = load_rest_server()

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


class TestAddonConfig(unittest.TestCase):
    def test_no_unused_api_access(self) -> None:
        config = (ADDON / "config.yaml").read_text()
        self.assertNotRegex(config, r"(?m)^homeassistant_api:\s*true")
        self.assertNotRegex(config, r"(?m)^auth_api:\s*true")

    def test_shared_module_in_image(self) -> None:
        self.assertIn("command_security.py", (ADDON / "Dockerfile").read_text())


if __name__ == "__main__":
    unittest.main()
