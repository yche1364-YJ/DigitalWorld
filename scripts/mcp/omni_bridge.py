# -*- coding: utf-8 -*-
r"""
Omniverse bridge: lets the Claude MCP connector run Python inside this Omniverse session.

Start it once per Omniverse session (Script Editor):
  exec(open(r"C:\Projects\Nvidia\AZ_Records\DigitalWorld\scripts\mcp\omni_bridge.py", encoding="utf-8").read())

- Listens on 127.0.0.1 only (this computer), port 8226, and needs the token in
  %USERPROFILE%\.omni_bridge_token, so nothing else on the network can reach it.
- Code runs on Omniverse's main thread between frames (safe for USD / physics / timeline).
- Running this file again restarts the bridge.
"""
import asyncio, builtins, contextlib, io, json, os, queue, secrets, threading, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import omni.kit.app

PORT = 8226
TOKEN_FILE = os.path.join(os.path.expanduser("~"), ".omni_bridge_token")
if not os.path.exists(TOKEN_FILE):
    with open(TOKEN_FILE, "w") as f:
        f.write(secrets.token_hex(16))
TOKEN = open(TOKEN_FILE).read().strip()

# stop a previous bridge
prev = getattr(builtins, "_omni_bridge", None)
if prev:
    try:
        prev["server"].shutdown()
        prev["server"].server_close()
    except Exception:
        pass
    prev["sub"] = None

jobs = queue.Queue()
NS = {"__name__": "__omni_bridge__"}


async def _capture(path):
    from omni.kit.viewport.utility import capture_viewport_to_file, get_active_viewport
    h = capture_viewport_to_file(get_active_viewport(), path)
    await h.wait_for_result()
    return path

NS["capture"] = _capture


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _reply(self, obj, code=200):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.headers.get("X-Token") != TOKEN:
            return self._reply({"ok": False, "error": "bad token"}, 403)
        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n) or b"{}")
        job = {"mode": self.path.strip("/"), "code": body.get("code", ""),
               "done": threading.Event(), "out": None}
        jobs.put(job)
        if not job["done"].wait(float(body.get("timeout", 120))):
            return self._reply({"ok": False, "error": "timeout (code may still be running)"})
        self._reply(job["out"])


def _finish(job, buf, err=None):
    out = {"ok": err is None, "output": buf.getvalue()[-20000:]}
    if err:
        out["error"] = err[-8000:]
    if "result" in NS:
        try:
            out["result"] = json.loads(json.dumps(NS.pop("result"), default=str))
        except Exception as e:
            out["result"] = str(e)
    job["out"] = out
    job["done"].set()


def _run_sync(job):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            exec(compile(job["code"], "<claude>", "exec"), NS)
        _finish(job, buf)
    except Exception:
        _finish(job, buf, traceback.format_exc())


async def _run_async(job):
    buf = io.StringIO()
    body = job["code"].strip() or "pass"
    src = "async def __claude_main__():\n" + "\n".join("    " + l for l in body.splitlines())
    try:
        exec(compile(src, "<claude-async>", "exec"), NS)
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            await NS["__claude_main__"]()
        _finish(job, buf)
    except Exception:
        _finish(job, buf, traceback.format_exc())


def _on_update(e):
    while True:
        try:
            job = jobs.get_nowait()
        except queue.Empty:
            return
        if job["mode"] == "exec_async":
            asyncio.ensure_future(_run_async(job))
        else:
            _run_sync(job)


server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
sub = omni.kit.app.get_app().get_update_event_stream().create_subscription_to_pop(_on_update, name="omni_bridge")
builtins._omni_bridge = {"server": server, "sub": sub}
print("[Omni Bridge] running on 127.0.0.1:%d - Claude can now control this Omniverse session." % PORT)
