# -*- coding: utf-8 -*-
r"""
第 6 步：鏡頭（8 個鏡頭的相機 + Sequencer）

Script Editor 執行（只在第一次用；之後在 Omniverse 裡直接改相機和 Sequencer 就好）：
  exec(open(r"C:\Projects\Nvidia\AZ_Records\DigitalWorld\scripts\step6_cameras.py", encoding="utf-8").read(), {})

建立在 layers/story_camera.usd：
  /Story/Cameras/Shot01_Tractor ... Shot08_ZoomOut   每個鏡頭一組：ShotXX 管位置/角度（有關鍵幀），ShotXX/Cam 管焦距
  /Story/Sequence                                     Sequencer 的 Sequence，Shots 軌道上 8 個 ShotClip
  /Story/Cameras/RenderCam                            把 8 個鏡頭剪接成一台相機，輸出影片用
改了鏡頭之後，跑 bake_render_camera.py 重新產生 RenderCam。
"""
import math, os
import omni.usd, carb
from pxr import Sdf, Usd, UsdGeom, Gf
import SequenceSchema

ROOT = r"C:\Projects\Nvidia\AZ_Records\DigitalWorld"
OUT = os.path.join(ROOT, "layers", "story_camera.usd")
FPS = 30.0
FORCE = False          # True = 覆蓋已經存在的鏡頭（會蓋掉你手動改的）

# 每個鏡頭：名稱, 開始秒, 結束秒, 關鍵幀 [(秒, 相機位置, 看向哪裡, 焦距mm)]
SHOTS = [
    ("Shot01_Tractor", 0, 8, [
        (0, (461500, -12800, 334000), (457500, -15200, 300000), 35),
        (8, (461000, -12300, 330000), (455500, -15500, 275000), 35)]),
    ("Shot02_SaucerArrives", 8, 22, [
        (8, (372000, 2000, 372000), (520000, 45000, 120000), 20),
        (22, (380000, 4000, 362000), (440000, 9000, 250000), 22)]),
    ("Shot03_ArmsAndGold", 22, 31, [
        (22, (392000, -13500, 312000), (428820, 12000, 252770), 18),
        (31, (398000, -12500, 302000), (428820, 12000, 252770), 20)]),
    ("Shot04_AlienJump", 31, 37.8, [
        (31, (372000, -2000, 318000), (408000, 16000, 262000), 22),
        (34, (373000, -2000, 316500), (402000, 21000, 266000), 22),
        (37.8, (375000, -3000, 313000), (392000, 0, 272000), 22)]),
    ("Shot05_RecordsWatered", 37.8, 46, [
        (36, (225000, 82000, 150000), (372000, -16000, 300000), 18),
        (46, (205000, 72000, 190000), (360000, -16000, 310000), 18)]),
    ("Shot06_GoldDrop", 46, 51, [
        (46, (478000, -9000, 335000), (428820, -2000, 252770), 18),
        (51, (474000, -11000, 330000), (428820, -9000, 252770), 18)]),
    ("Shot07_AlienDance", 51, 56, [
        (51, (402000, -1500, 252000), (388000, -4500, 275000), 28),
        (56, (404000, -2000, 249000), (387000, -5000, 275500), 26)]),
    ("Shot07b_TractorPasses", 56, 62, [
        (56, (268000, -13000, 214000), (330000, -12500, 240000), 30),
        (62, (266000, -13000, 216000), (320000, -12000, 244000), 28)]),
    ("Shot08_ZoomOut", 62, 80, [
        (62, (400000, 4000, 300000), (391000, -6000, 273000), 24),
        (66, (430000, 60000, 380000), (380000, -15000, 280000), 22),
        (72, (420000, 380000, 620000), (250000, -20000, 200000), 20),
        (80, (300000, 1250000, 1150000), (-200000, -22000, 120000), 18)]),
]

st = omni.usd.get_context().get_stage()
root = st.GetRootLayer()

lyr = Sdf.Layer.FindOrOpen(OUT)
if lyr is None:
    lyr = Sdf.Layer.CreateNew(OUT)
lyr.timeCodesPerSecond = FPS
lyr.framesPerSecond = FPS
lyr.Save()

# make sure the camera layer is loaded (top of the story layers)
rel = "./layers/story_camera.usd"
if rel not in list(root.subLayerPaths):
    root.subLayerPaths.insert(0, rel)
lyr = next(l for l in st.GetLayerStack() if l.identifier.replace("\\", "/").endswith("layers/story_camera.usd"))
ET = Usd.EditTarget(lyr)


def euler(eye, target):
    d = (Gf.Vec3d(*target) - Gf.Vec3d(*eye)).GetNormalized()
    pitch = math.degrees(math.asin(max(-1.0, min(1.0, d[1]))))
    yaw = math.degrees(math.atan2(-d[0], -d[2]))
    return pitch, yaw


with Usd.EditContext(st, ET):
    UsdGeom.Scope.Define(st, "/Story/Cameras")
    for name, t0, t1, keys in SHOTS:
        path = "/Story/Cameras/" + name
        if st.GetPrimAtPath(path + "/Cam") and lyr.GetPrimAtPath(path) and not FORCE:
            continue
        # The Sequencer caches the animation of the camera a shot points at, and then ignores later edits.
        # So the movement lives on the parent rig (ShotXX), the camera (ShotXX/Cam) only holds the lens.
        rig = UsdGeom.Xform.Define(st, path)
        x = UsdGeom.Xformable(rig)
        x.ClearXformOpOrder()
        tr = x.AddTranslateOp()
        ro = x.AddRotateXYZOp()
        cam = UsdGeom.Camera.Define(st, path + "/Cam")
        cam.CreateClippingRangeAttr(Gf.Vec2f(100, 1.0e8))
        cam.CreateHorizontalApertureAttr(20.955)
        cam.CreateVerticalApertureAttr(20.955 * 9 / 16)
        cam.CreateFocalLengthAttr(float(keys[0][3]))
        last_yaw = None
        for s, eye, tgt, f in keys:
            tc = Usd.TimeCode(s * FPS)
            p, y = euler(eye, tgt)
            if last_yaw is not None:
                while y - last_yaw > 180: y -= 360
                while y - last_yaw < -180: y += 360
            last_yaw = y
            tr.Set(Gf.Vec3d(*eye), tc)
            ro.Set(Gf.Vec3f(p, y, 0), tc)

    # ---- Sequencer
    seq_path = Sdf.Path("/Story/Sequence")
    SequenceSchema.Sequence.Define(st, seq_path)
    track = SequenceSchema.Track.Define(st, seq_path.AppendChild("Shots"))
    track.CreateTrackTypeAttr().Set("Shot")
    track.CreateLabelAttr().Set("Shots")
    for name, t0, t1, keys in SHOTS:
        cp = track.GetPath().AppendChild(name)
        if st.GetPrimAtPath(cp) and not FORCE:
            continue
        clip = SequenceSchema.ShotClip.Define(st, cp)
        clip.CreateAssetPrimRel().SetTargets([Sdf.Path("/Story/Cameras/" + name + "/Cam")])
        clip.CreateStartTimeAttr().Set(Sdf.TimeCode(t0 * FPS))
        clip.CreateEndTimeAttr().Set(Sdf.TimeCode(t1 * FPS))

lyr.Save()
# let the viewport follow the Sequencer's shots while playing
carb.settings.get_settings().set("/persistent/exts/omni.kit.window.sequencer/useSequencerCamera", True)

exec(open(os.path.join(ROOT, "scripts", "bake_render_camera.py"), encoding="utf-8").read(), {})
print("[Step6] cameras + sequence ready in", OUT)
