# -*- coding: utf-8 -*-
r"""
載入故事用的 layers（每做完一步就重跑一次這個檔案，會自動載入新的 layer）

Script Editor 貼這一行：
  exec(open(r"C:\Projects\Nvidia\AZ_Records\DigitalWorld\scripts\load_story_layers.py", encoding="utf-8").read())

會做的事：
  1. 把 layers/ 資料夾裡所有 story_*.usd 加進場景（已經加過的不會重複）
  2. 隱藏被新版本取代的原始物件（等於在 Stage 視窗按眼睛圖示，隨時可以按回來）
  3. 關掉懸在半空的 groundCollider、時間軸延長到 80 秒
  4. 編輯目標設回主檔 AZ_Records.usd
"""
import os
import omni.usd
from pxr import Sdf, Usd, UsdGeom

ORDER = ["story_physics_bake.usd", "story_tractor_wheels.usd", "story_camera.usd", "story_lighting.usd", "story_physics.usd",
         "story_animation.usd", "story_records.usd"]          # 上面的優先

HIDE = [
    "/World/Disk_Files_01",                                         # 換成 Story/Records/Record_C
    "/World/Classic_Record_Player/Disk_Reader_Parts/Disk_Files",    # 換成 Story/Records/Record_A
    "/World/Classic_Record_Player/Disk_Reader_Parts/Arm_Reader",    # 換成 Story/Records/Gold/ArmPivot
    "/World/Classic_Record_Player/Disk_Reader_Parts/Neck_Support",
    "/World/voyager_golden_disc_project",                           # 換成 Story/Physics/GoldBody（會從飛碟掉下來）
    "/World/Meshy_AI_Tractor_Visible_Cab_20261115_image_to_3d_texture",          # 換成 Story/Anim/Tractor
    "/World/Meshy_AI_Alien_Flying_Saucer_20261115_image_to_3d_texture",          # 換成 Story/Anim/Saucer
    "/World/Meshy_AI_Rigged_Happy_Alien_20261115_animated_mixamo_All_Night_Dance",  # 換成 AlienJump / AlienRide
    "/Environment/DistantLight",                                   # replaced by Story/Lighting/Sun (step 5)
    "/Environment/DomeLight",                                      # replaced by Story/Lighting/Sky
]
END_SECONDS = 80
FPS = 30

st = omni.usd.get_context().get_stage()
root = st.GetRootLayer()
proj = os.path.dirname(root.realPath)
lay_dir = os.path.join(proj, "layers")

present = [f for f in ORDER if os.path.exists(os.path.join(lay_dir, f))]
others = [p for p in root.subLayerPaths if not os.path.basename(p.replace("\\", "/")) in ORDER]
root.subLayerPaths.clear()
for f in present:
    root.subLayerPaths.append("./layers/" + f)
for p in others:
    root.subLayerPaths.append(p)

st.SetEditTarget(root)
with Usd.EditContext(st, root):
    for p in HIDE:
        prim = st.GetPrimAtPath(p)
        if prim.IsValid():
            UsdGeom.Imageable(prim).MakeInvisible()

    # 原本這片碰撞平面在高度 0，比真正的地面高 190 公尺，會讓東西停在半空中
    gc = st.GetPrimAtPath("/Environment/groundCollider")
    if gc.IsValid():
        gc.CreateAttribute("physics:collisionEnabled", Sdf.ValueTypeNames.Bool).Set(False)
    # 影片用 30 fps；各個 layer 都標明了自己的時間單位，所以秒數不會跑掉
    st.SetTimeCodesPerSecond(FPS)
    st.SetFramesPerSecond(FPS)
    st.SetStartTimeCode(0)
    st.SetEndTimeCode(END_SECONDS * FPS - 1)

print("[Story] loaded layers:", present)
print("[Story] all sublayers:", list(root.subLayerPaths))
print("[Story] hidden originals:", len(HIDE), "| edit target:", st.GetEditTarget().GetLayer().identifier)
print("[Story] fps:", st.GetTimeCodesPerSecond(), "| frames 0 -", st.GetEndTimeCode())
print("[Story] Done. Press Ctrl+S to save.")
