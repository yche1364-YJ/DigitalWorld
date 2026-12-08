# -*- coding: utf-8 -*-
# Prints where Claude Desktop keeps its config/logs and the MCP connector logs (read-only).
import glob, json, os
LOCAL = os.environ.get("LOCALAPPDATA", ""); APP = os.environ.get("APPDATA", "")
roots = glob.glob(os.path.join(LOCAL, "Packages", "*Claude*", "LocalCache", "Roaming", "Claude")) + \
        [os.path.join(APP, "Claude"), os.path.join(LOCAL, "AnthropicClaude"), os.path.join(LOCAL, "Claude")]
for r in roots:
    print("[Diag] ROOT", r, "exists" if os.path.isdir(r) else "missing")
    if not os.path.isdir(r):
        continue
    for name in sorted(os.listdir(r))[:60]:
        print("[Diag]    ", name)
    cfg = os.path.join(r, "claude_desktop_config.json")
    if os.path.exists(cfg):
        txt = open(cfg, encoding="utf-8", errors="replace").read()
        print("[Diag] CONFIG", cfg, "\n" + txt[:1500])
    for lf in sorted(glob.glob(os.path.join(r, "logs", "*.log")), key=os.path.getmtime)[-8:]:
        print("[Diag] LOG", lf, os.path.getsize(lf))
    for lf in glob.glob(os.path.join(r, "logs", "mcp*omniverse*.log")) + glob.glob(os.path.join(r, "logs", "mcp.log")):
        lines = open(lf, encoding="utf-8", errors="replace").read().splitlines()
        print("[Diag] TAIL", lf)
        for l in lines[-25:]:
            print("[Diag] |", l[:300])
    for lf in glob.glob(os.path.join(r, "logs", "main.log")):
        lines = [l for l in open(lf, encoding="utf-8", errors="replace").read().splitlines() if "mcp" in l.lower() or "config" in l.lower()]
        print("[Diag] MAIN (mcp/config lines)", lf)
        for l in lines[-25:]:
            print("[Diag] |", l[:300])
print("[Diag] done")
