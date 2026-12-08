# -*- coding: utf-8 -*-
r"""
Adds the "omniverse" MCP connector to Claude Desktop's config (keeps everything else, makes a backup).
Run in Omniverse Script Editor:
  exec(open(r"C:\Projects\Nvidia\AZ_Records\DigitalWorld\scripts\mcp\install_claude_config.py", encoding="utf-8").read())
Then fully quit Claude Desktop (system tray icon -> Quit) and open it again.
"""
import json, os, shutil, sys, time

import glob
APP = os.environ.get("APPDATA", ""); LOCAL = os.environ.get("LOCALAPPDATA", "")
# Newer Claude Desktop keeps user data in %LOCALAPPDATA%\Claude-Data\<id>\ ; older ones in %APPDATA%\Claude
# or (Microsoft Store) %LOCALAPPDATA%\Packages\Claude_*\LocalCache\Roaming\Claude
dirs = glob.glob(os.path.join(LOCAL, "Claude-Data", "*")) + [os.path.join(APP, "Claude")]
dirs += glob.glob(os.path.join(LOCAL, "Packages", "*Claude*", "LocalCache", "Roaming", "Claude"))
dirs = [d for d in dirs if os.path.isdir(d) and not os.path.exists(os.path.join(d, ".user-data-left." + os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(d)))).lower()))]

def score(d):
    f = os.path.join(d, "claude_desktop_config.json")
    if not os.path.exists(f):
        return 0
    t = open(f, encoding="utf-8", errors="replace").read()
    return 3 if "unreal" in t else (2 if "mcpServers" in t else 1)

for d in dirs:
    print("[Claude config] candidate:", d, "score", score(d))
dirs.sort(key=score, reverse=True)
cfg_dir = dirs[0] if dirs else ""
cfg = os.path.join(cfg_dir, "claude_desktop_config.json")
print("[Claude config] using:", cfg)
SERVER = r"C:\Projects\Nvidia\AZ_Records\DigitalWorld\scripts\mcp\omni_mcp_server.py"

# Kit's bundled python: <kit folder>/python/python.exe (sys.executable is kit.exe)
exe_dir = os.path.dirname(sys.executable)
cand = [os.path.join(exe_dir, "python", "python.exe"),
        os.path.join(exe_dir, "python.exe"),
        os.path.join(os.path.expanduser("~"), r"kit-app-template\_build\windows-x86_64\release\kit\python\python.exe")]
py = next((c for c in cand if os.path.exists(c)), None)
if not py:
    import glob
    hits = glob.glob(os.path.join(os.path.expanduser("~"), r"kit-app-template\_build\windows-x86_64\release\kit\**\python.exe"), recursive=True)
    py = hits[0] if hits else None
print("[Claude config] python:", py)

if not os.path.isdir(cfg_dir):
    print("[Claude config] ERROR: Claude Desktop folder not found:", cfg_dir)
elif not py:
    print("[Claude config] ERROR: could not find python.exe")
else:
    data = {}
    if os.path.exists(cfg):
        shutil.copy(cfg, cfg + ".backup_%d" % int(time.time()))
        with open(cfg, encoding="utf-8") as f:
            txt = f.read().strip()
        data = json.loads(txt) if txt else {}
        print("[Claude config] before:", list(data.get("mcpServers", {}).keys()))
    data.setdefault("mcpServers", {})["omniverse"] = {
        "command": py,
        "args": [SERVER],
    }
    with open(cfg, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print("[Claude config] OK - connectors now:", list(data["mcpServers"].keys()))
    print("[Claude config] Now fully quit Claude Desktop (tray icon -> Quit) and reopen it.")
