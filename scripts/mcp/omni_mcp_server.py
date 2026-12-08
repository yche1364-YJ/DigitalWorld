# -*- coding: utf-8 -*-
"""
MCP server (stdio, standard library only) that talks to omni_bridge.py inside Omniverse.

Tools:
  omniverse_exec        run Python in Omniverse (main thread); set `result = ...` to return data
  omniverse_exec_async  same, but the code may use `await` (e.g. await omni.kit.app.get_app().next_update_async())
  omniverse_screenshot  capture the active viewport and return it as an image
  omniverse_log         tail the newest Omniverse (Kit) log, optionally only errors/warnings
"""
import base64, glob, json, os, sys, tempfile, time, urllib.request

PORT = 8226
TOKEN_FILE = os.path.join(os.path.expanduser("~"), ".omni_bridge_token")
LOG_GLOB = os.path.join(os.path.expanduser("~"), ".nvidia-omniverse", "logs", "Kit", "*", "*", "kit_*.log")
NOT_RUNNING = ("Omniverse bridge is not running. In Omniverse Script Editor run: "
               'exec(open(r"C:\\Projects\\Nvidia\\AZ_Records\\DigitalWorld\\scripts\\mcp\\omni_bridge.py", encoding="utf-8").read())')

TOOLS = [
    {"name": "omniverse_exec",
     "description": "Run Python code inside the running NVIDIA Omniverse (USD Composer) session on its main thread. "
                    "pxr, omni.usd, omni.timeline, omni.physx etc. are importable. print() output is returned; "
                    "assign `result = <json-able value>` to return data. Globals persist between calls.",
     "inputSchema": {"type": "object", "properties": {
         "code": {"type": "string"}, "timeout": {"type": "number", "default": 120}}, "required": ["code"]}},
    {"name": "omniverse_exec_async",
     "description": "Like omniverse_exec, but the code is the body of an async function, so it may `await` "
                    "(e.g. `await omni.kit.app.get_app().next_update_async()` to let frames/physics advance).",
     "inputSchema": {"type": "object", "properties": {
         "code": {"type": "string"}, "timeout": {"type": "number", "default": 300}}, "required": ["code"]}},
    {"name": "omniverse_screenshot",
     "description": "Capture the active Omniverse viewport and return it as a PNG image.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "omniverse_log",
     "description": "Tail the newest Omniverse Kit log file.",
     "inputSchema": {"type": "object", "properties": {
         "lines": {"type": "integer", "default": 80},
         "only_problems": {"type": "boolean", "default": True},
         "contains": {"type": "string", "description": "only lines containing this text"}}}},
]


def bridge(mode, code, timeout):
    try:
        token = open(TOKEN_FILE).read().strip()
    except OSError:
        return {"ok": False, "error": NOT_RUNNING}
    req = urllib.request.Request("http://127.0.0.1:%d/%s" % (PORT, mode),
                                 data=json.dumps({"code": code, "timeout": timeout}).encode(),
                                 headers={"Content-Type": "application/json", "X-Token": token})
    try:
        with urllib.request.urlopen(req, timeout=timeout + 10) as r:
            return json.loads(r.read())
    except Exception as e:
        return {"ok": False, "error": "%s (%s)" % (NOT_RUNNING, e)}


def text(s, err=False):
    return {"content": [{"type": "text", "text": s}], "isError": err}


def call(name, args):
    if name in ("omniverse_exec", "omniverse_exec_async"):
        mode = "exec_async" if name.endswith("async") else "exec"
        r = bridge(mode, args.get("code", ""), float(args.get("timeout", 300 if mode == "exec_async" else 120)))
        parts = []
        if r.get("output"):
            parts.append(r["output"])
        if "result" in r:
            parts.append("result = " + json.dumps(r["result"], ensure_ascii=False, indent=1))
        if r.get("error"):
            parts.append("ERROR:\n" + r["error"])
        return text("\n".join(parts) or "(no output)", not r.get("ok", False))
    if name == "omniverse_screenshot":
        path = os.path.join(tempfile.gettempdir(), "omni_bridge_shot_%d.png" % int(time.time() * 1000))
        r = bridge("exec_async", "await capture(%r)" % path, 60)
        if not r.get("ok"):
            return text(r.get("error", "capture failed"), True)
        for _ in range(50):
            if os.path.exists(path) and os.path.getsize(path) > 0:
                break
            time.sleep(0.1)
        with open(path, "rb") as f:
            data = base64.b64encode(f.read()).decode()
        try:
            os.remove(path)
        except OSError:
            pass
        return {"content": [{"type": "image", "data": data, "mimeType": "image/png"}], "isError": False}
    if name == "omniverse_log":
        files = sorted(glob.glob(LOG_GLOB), key=os.path.getmtime)
        if not files:
            return text("no Kit log found", True)
        with open(files[-1], encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        if args.get("only_problems", True):
            lines = [l for l in lines if "[Error]" in l or "[Warning]" in l]
        if args.get("contains"):
            lines = [l for l in lines if args["contains"] in l]
        n = int(args.get("lines", 80))
        return text(files[-1] + "\n" + "".join(lines[-n:]))
    return text("unknown tool " + name, True)


def send(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        mid, method = msg.get("id"), msg.get("method")
        if mid is None:
            continue                      # notification
        try:
            if method == "initialize":
                res = {"protocolVersion": msg.get("params", {}).get("protocolVersion", "2024-11-05"),
                       "capabilities": {"tools": {}},
                       "serverInfo": {"name": "omniverse", "version": "1.0"}}
            elif method == "tools/list":
                res = {"tools": TOOLS}
            elif method == "tools/call":
                p = msg.get("params", {})
                res = call(p.get("name"), p.get("arguments") or {})
            elif method == "ping":
                res = {}
            else:
                send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "method not found"}})
                continue
            send({"jsonrpc": "2.0", "id": mid, "result": res})
        except Exception as e:
            send({"jsonrpc": "2.0", "id": mid, "result": text("server error: %r" % e, True)})


if __name__ == "__main__":
    main()
