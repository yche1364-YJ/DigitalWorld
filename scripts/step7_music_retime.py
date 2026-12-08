# -*- coding: utf-8 -*-
r"""
第 7 步（1/2）：把 79 個音樂圓盤的動畫移到音樂開始的 50 秒

Script Editor 執行：
  exec(open(r"C:\Projects\Nvidia\AZ_Records\DigitalWorld\scripts\step7_music_retime.py", encoding="utf-8").read(), {})

- 音樂分析資料是 60 fps，所以 layer 的時間單位設成 60（Omniverse 會自動換算成場景的 30 fps）
- 所有關鍵幀往後移 MUSIC_START 秒；音樂開始前圓盤完全不發光（看起來就是地面）
- 圓盤裡的音檔也改成 50 秒才開始
- 圓盤抬高 DISC_LIFT_CM（Google 地形細節載入後會比原本高，圓盤會被埋住）
- 圓盤三角形翻面（原本發光的那面朝下，所以從上面看不到發光）
- 發光強度乘上 EMISSIVE_SCALE；音樂開始前圓盤隱藏
重跑沒關係：每一項都會先檢查做過沒有。
"""
import omni.usd
from pxr import Sdf

MUSIC_START = 50.0
DATA_FPS = 60.0
DISC_LIFT_CM = 0.0        # 每個圓盤已依地形各自抬高（xformOp:translate:lift），這裡不要再整體抬高
EMISSIVE_SCALE = 0.25      # 相對於 step2 原本的亮度（越小越暗，發光太亮會蓋住底下的地面）
OPACITY_QUIET = 0.15       # 安靜時的不透明度（越小越透明，看得到底下的地面）
OPACITY_LOUD = 0.55        # 最大聲時的不透明度

st = omni.usd.get_context().get_stage()
lyr = next(l for l in st.GetLayerStack() if l.identifier.replace("\\", "/").endswith("layers/music_circles.usd"))
root = lyr.GetPrimAtPath("/MusicCircles")
prev = root.customData.get("musicviz:startOffsetFrames", 0.0)
new = MUSIC_START * DATA_FPS
shift = new - prev

paths = []
lyr.Traverse("/MusicCircles", lambda p: paths.append(p) if p.IsPropertyPath() else None)
n = 0
with Sdf.ChangeBlock():
    lyr.timeCodesPerSecond = DATA_FPS
    lyr.framesPerSecond = DATA_FPS
    for p in paths:
        ts = lyr.ListTimeSamplesForPath(p)
        if not ts:
            continue
        vals = [(t, lyr.QueryTimeSample(p, t)) for t in ts]
        for t in ts:
            lyr.EraseTimeSample(p, t)
        for t, v in vals:
            if prev and t == prev - 1 and p.name == "inputs:emissive_intensity":
                continue                      # old "quiet before the music" key, re-added below
            lyr.SetTimeSample(p, t + shift, v)
        if p.name == "inputs:emissive_intensity":
            lyr.SetTimeSample(p, new - 1, 0.0)   # dark (looks like ground) until the music starts
        n += 1
    a = lyr.GetAttributeAtPath("/MusicCircles/Audio.startTime")
    if a:
        a.default = Sdf.TimeCode(new)
    root.SetInfo("customData", dict(root.customData, **{"musicviz:startOffsetFrames": new}))
# ---- lift, winding, brightness, visibility
from pxr import Usd, UsdGeom, Gf, Vt
cd = dict(lyr.GetPrimAtPath("/MusicCircles").customData)
with Usd.EditContext(st, Usd.EditTarget(lyr)):
    discs = UsdGeom.Xform.Define(st, "/MusicCircles/Discs")
    x = UsdGeom.Xformable(discs)
    x.ClearXformOpOrder()
    x.AddTranslateOp().Set(Gf.Vec3d(0, DISC_LIFT_CM, 0))
    if not cd.get("musicviz:windingFixed"):
        for c in discs.GetPrim().GetChildren():
            m = UsdGeom.Mesh(st.GetPrimAtPath(str(c.GetPath()) + "/Geom"))
            idx = list(m.GetFaceVertexIndicesAttr().Get())
            m.GetFaceVertexIndicesAttr().Set(Vt.IntArray(
                [v for i in range(0, len(idx), 3) for v in (idx[i], idx[i + 2], idx[i + 1])]))
        cd["musicviz:windingFixed"] = True
k = EMISSIVE_SCALE / cd.get("musicviz:emissiveScale", 1.0)
if abs(k - 1.0) > 1e-6:
    em = []
    lyr.Traverse("/MusicCircles/Looks", lambda p: em.append(p) if p.IsPropertyPath() and p.name == "inputs:emissive_intensity" else None)
    with Sdf.ChangeBlock():
        for p in em:
            for t in lyr.ListTimeSamplesForPath(p):
                lyr.SetTimeSample(p, t, float(lyr.QueryTimeSample(p, t)) * k)
    cd["musicviz:emissiveScale"] = EMISSIVE_SCALE
vis = Sdf.CreatePrimInLayer(lyr, "/MusicCircles/Discs")
va = vis.attributes.get("visibility") or Sdf.AttributeSpec(vis, "visibility", Sdf.ValueTypeNames.Token)
for t in lyr.ListTimeSamplesForPath(va.path):
    lyr.EraseTimeSample(va.path, t)
lyr.SetTimeSample(va.path, 0.0, "invisible")
lyr.SetTimeSample(va.path, new, "inherited")
looks = lyr.GetPrimAtPath("/MusicCircles/Looks")
with Sdf.ChangeBlock():
    for m in looks.nameChildren:
        sh = m.nameChildren.get("Shader")
        if not sh:
            continue
        a = sh.attributes.get("inputs:enable_opacity") or Sdf.AttributeSpec(sh, "inputs:enable_opacity", Sdf.ValueTypeNames.Bool)
        a.default = True
        op = sh.attributes.get("inputs:opacity_constant") or Sdf.AttributeSpec(sh, "inputs:opacity_constant", Sdf.ValueTypeNames.Float)
        for t in lyr.ListTimeSamplesForPath(op.path):
            lyr.EraseTimeSample(op.path, t)
        op.default = OPACITY_QUIET
        # opacity follows the glow: quiet = see-through ground, loud = more solid
        ei = sh.attributes.get("inputs:emissive_intensity")
        ts = lyr.ListTimeSamplesForPath(ei.path) if ei else []
        vals = [float(lyr.QueryTimeSample(ei.path, t)) for t in ts]
        top = max(vals) if vals else 0.0
        for t, v in zip(ts, vals):
            x = (v / top) ** 0.7 if top > 0 else 0.0
            lyr.SetTimeSample(op.path, t, OPACITY_QUIET + (OPACITY_LOUD - OPACITY_QUIET) * x)
lyr.GetPrimAtPath("/MusicCircles").SetInfo("customData", cd)
lyr.Save()
print(f"[Step7] music circles retimed: {n} animated attributes now start at {MUSIC_START}s (layer {DATA_FPS} fps)")
