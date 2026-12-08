# -*- coding: utf-8 -*-
r"""
把 Sequencer 裡的鏡頭剪接成一台相機 /Story/Cameras/RenderCam（輸出影片用）

你在 Sequencer 拖動 / 增減鏡頭，或改了任何一台 Shot 相機之後，跑一次：
  exec(open(r"C:\Projects\Nvidia\AZ_Records\DigitalWorld\scripts\bake_render_camera.py", encoding="utf-8").read(), {})
Movie Capture 的 Camera 選 /Story/Cameras/RenderCam 就會照剪接順序輸出。
"""
import os
import omni.usd
from pxr import Sdf, Usd, UsdGeom, Gf
import SequenceSchema

st = omni.usd.get_context().get_stage()
lyr = next(l for l in st.GetLayerStack() if l.identifier.replace("\\", "/").endswith("layers/story_camera.usd"))
FPS = st.GetTimeCodesPerSecond()
start, end = int(st.GetStartTimeCode()), int(st.GetEndTimeCode())

clips = []
track = st.GetPrimAtPath("/Story/Sequence/Shots")
for c in track.GetChildren():
    if not c.IsA(SequenceSchema.ShotClip) or not c.IsActive():
        continue
    clip = SequenceSchema.ShotClip(c)
    tg = clip.GetAssetPrimRel().GetTargets()
    if not tg:
        continue
    clips.append((float(clip.GetStartTimeAttr().Get()), float(clip.GetEndTimeAttr().Get()), tg[0]))
clips.sort()


def cam_at(frame):
    chosen = None
    for s, e, p in clips:
        if s <= frame < e:
            chosen = p          # later clips on the track win if they overlap
    if chosen is None and clips:
        chosen = clips[-1][2] if frame >= clips[-1][1] else clips[0][2]
    return chosen


path = "/Story/Cameras/RenderCam"
spec = lyr.GetPrimAtPath(path)
if spec:
    del spec.nameParent.nameChildren["RenderCam"]
with Usd.EditContext(st, Usd.EditTarget(lyr)):
    rc = UsdGeom.Camera.Define(st, path)
    x = UsdGeom.Xformable(rc)
    op = x.AddTransformOp()
    attrs = {n: rc.GetPrim().CreateAttribute(n, t) for n, t in [
        ("focalLength", Sdf.ValueTypeNames.Float), ("horizontalAperture", Sdf.ValueTypeNames.Float),
        ("verticalAperture", Sdf.ValueTypeNames.Float), ("focusDistance", Sdf.ValueTypeNames.Float),
        ("fStop", Sdf.ValueTypeNames.Float)]}
    rc.CreateClippingRangeAttr(Gf.Vec2f(100, 1.0e8))
    with Sdf.ChangeBlock():
        for f in range(start, end + 1):
            p = cam_at(f)
            if p is None:
                continue
            src = st.GetPrimAtPath(p)
            tc = Usd.TimeCode(f)
            op.Set(UsdGeom.Xformable(src).ComputeLocalToWorldTransform(tc), tc)
            for n, a in attrs.items():
                sa = src.GetAttribute(n)
                if sa and sa.HasValue():
                    a.Set(sa.Get(tc), tc)
lyr.Save()
print(f"[RenderCam] baked {end - start + 1} frames from {len(clips)} shots:",
      [(round(s / FPS, 1), round(e / FPS, 1), str(p).split('/')[-2]) for s, e, p in clips])
