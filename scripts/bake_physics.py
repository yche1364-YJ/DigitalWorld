# -*- coding: utf-8 -*-
r"""
把 PhysX 物理模擬的結果「烘焙」成關鍵幀（layers/story_physics_bake.usd）

為什麼：物理只有在按 Play 時才會算。拖時間軸、或 Movie Capture 逐格輸出時，
物理可能不會跑，金唱片就不會掉、唱片不會轉。烘焙之後，動作就跟其他動畫一樣
寫在檔案裡，任何時候都看得到、每次輸出都一樣。動作本身仍然是 PhysX 算出來的。

用法（Script Editor）：
  exec(open(r"C:\Projects\Nvidia\AZ_Records\DigitalWorld\scripts\bake_physics.py", encoding="utf-8").read(), {})
它會從 START 秒開始自動播放到結尾、邊播邊記錄，結束後自動寫檔。過程約 1–2 分鐘，期間不要動畫面。
想改回即時物理：在 Layer 視窗把 story_physics_bake.usd 關掉（或刪掉），再重跑物理控制器。
"""
import builtins, os
import carb
import omni.kit.app, omni.timeline, omni.usd
from pxr import Gf, Sdf, Usd, UsdGeom

ROOT = r"C:\Projects\Nvidia\AZ_Records\DigitalWorld"
OUT = os.path.join(ROOT, "layers", "story_physics_bake.usd")
REL = "./layers/story_physics_bake.usd"
START = 18.0
END = 79.99
BODIES = ["/Story/Physics/GoldBody",
          "/Story/Records/Record_A/ArmPivot", "/Story/Records/Record_B/ArmPivot",
          "/Story/Records/Record_C/ArmPivot", "/Story/Records/Gold/ArmPivot",
          "/Story/Records/Record_A/Spin", "/Story/Records/Record_B/Spin", "/Story/Records/Record_C/Spin"]
JOINTS_ROOT = "/Story/Physics/Joints"

st = omni.usd.get_context().get_stage()
root = st.GetRootLayer()
tl = omni.timeline.get_timeline_interface()
app = omni.kit.app.get_app()

# take the old bake out of the stage so the simulation runs live
for p in list(root.subLayerPaths):
    if p.replace("\\", "/").endswith("story_physics_bake.usd"):
        root.subLayerPaths.remove(p)

old = getattr(builtins, "_physics_bake", None)
if old and old.get("sub"):
    old["sub"] = None

state = {"rec": {b: [] for b in BODIES}, "done": False, "sub": None, "max_t": 0.0}
builtins._physics_bake = state


def record():
    t = tl.get_current_time()
    if t < START - 0.01 or t <= state["max_t"]:
        return
    state["max_t"] = t
    xc = UsdGeom.XformCache(Usd.TimeCode.Default())
    for b in BODIES:
        prim = st.GetPrimAtPath(b)
        w = xc.GetLocalToWorldTransform(prim)
        pw = xc.GetLocalToWorldTransform(prim.GetParent())
        state["rec"][b].append((t, w * pw.GetInverse()))


def write():
    lyr = Sdf.Layer.FindOrOpen(OUT) or Sdf.Layer.CreateNew(OUT)
    lyr.Clear()
    lyr.timeCodesPerSecond = 30
    lyr.framesPerSecond = 30
    with Sdf.ChangeBlock():
        for b, samples in state["rec"].items():
            ps = Sdf.CreatePrimInLayer(lyr, b)
            op = Sdf.AttributeSpec(ps, "xformOp:transform:physicsBake", Sdf.ValueTypeNames.Matrix4d)
            order = Sdf.AttributeSpec(ps, "xformOpOrder", Sdf.ValueTypeNames.TokenArray, Sdf.VariabilityUniform)
            order.default = ["xformOp:transform:physicsBake"]
            op.default = samples[0][1]
            for t, m in samples:
                lyr.SetTimeSample(op.path, t * 30.0, m)
            # pure keyframed playback: PhysX no longer moves these bodies
            rb = Sdf.AttributeSpec(ps, "physics:rigidBodyEnabled", Sdf.ValueTypeNames.Bool)
            rb.default = False
        for j in st.GetPrimAtPath(JOINTS_ROOT).GetChildren():
            js = Sdf.CreatePrimInLayer(lyr, j.GetPath())
            a = Sdf.AttributeSpec(js, "physics:jointEnabled", Sdf.ValueTypeNames.Bool)
            a.default = False
    lyr.Save()
    if REL not in list(root.subLayerPaths):
        root.subLayerPaths.insert(0, REL)
    root.Save()
    n = len(next(iter(state["rec"].values())))
    g = state["rec"]["/Story/Physics/GoldBody"]
    ys = [(round(t, 1), round(m.ExtractTranslation()[1])) for t, m in g[:: max(1, len(g) // 12)]]
    print("[Physics bake] done: %d samples per body, %.1f-%.1f s -> %s" % (n, g[0][0], g[-1][0], OUT))
    print("[Physics bake] gold height over time:", ys)


def on_update(e):
    if state["done"]:
        return
    if tl.is_playing():
        record()
        if tl.get_current_time() >= END - 0.05:
            tl.stop()
    elif state["max_t"] >= END - 0.5:
        state["done"] = True
        state["sub"] = None
        write()


async def _start():
    tl.stop()
    for _ in range(5):
        await app.next_update_async()
    try:
        tl.set_looping(False)          # don't jump back to 0 at the end
    except Exception:
        pass
    tl.set_current_time(START)
    for _ in range(10):
        await app.next_update_async()
    state["sub"] = app.get_update_event_stream().create_subscription_to_pop(on_update, name="physics_bake")
    tl.play()
    print("[Physics bake] recording %.0f-%.0f s ... don't touch the viewport until it says done." % (START, END))

import asyncio
asyncio.ensure_future(_start())
