# -*- coding: utf-8 -*-
"""
Music Circles - 步驟 1：拍俯視圖，用來找地形上的圓形農田

怎麼用：
  1. 在 Omniverse 的 viewport 把鏡頭調成「從正上方往下看」，框住你想要放圓盤的那一片地。
     （等 Google 3D Tiles 載入清楚再拍，不要有模糊的低解析圖磚）
  2. Window > Script Editor，貼上這整個檔案，按 Run（或 Ctrl+Enter）。
  3. 完成後 data 資料夾會多兩個檔案：
       data/circle_capture.png   俯視截圖
       data/circle_capture.json  拍照當下的相機資料（之後用來把圖上的圓換算回場景座標）
  這個腳本不會改動場景裡任何東西。
"""
import asyncio, json, os
import omni.usd
from pxr import Usd, UsdGeom
from omni.kit.viewport.utility import get_active_viewport, capture_viewport_to_file

stage = omni.usd.get_context().get_stage()
root_dir = os.path.dirname(stage.GetRootLayer().realPath)
out_dir = os.path.join(root_dir, "data")
os.makedirs(out_dir, exist_ok=True)
png_path = os.path.join(out_dir, "circle_capture.png")
json_path = os.path.join(out_dir, "circle_capture.json")

vp = get_active_viewport()
cam_path = str(vp.camera_path)
cam_prim = stage.GetPrimAtPath(cam_path)
cam = UsdGeom.Camera(cam_prim)
t = Usd.TimeCode.Default()
m = UsdGeom.Xformable(cam_prim).ComputeLocalToWorldTransform(t)
res = vp.resolution

info = {
    "camera_path": cam_path,
    "world_matrix": [[m[r][c] for c in range(4)] for r in range(4)],  # row-vector convention (USD)
    "projection": str(cam.GetProjectionAttr().Get()),
    "focal_length": cam.GetFocalLengthAttr().Get(),
    "horizontal_aperture": cam.GetHorizontalApertureAttr().Get(),
    "vertical_aperture": cam.GetVerticalApertureAttr().Get(),
    "resolution": [int(res[0]), int(res[1])],
    "up_axis": str(UsdGeom.GetStageUpAxis(stage)),
    "meters_per_unit": UsdGeom.GetStageMetersPerUnit(stage),
    "stage_file": stage.GetRootLayer().realPath,
}
with open(json_path, "w", encoding="utf-8") as f:
    json.dump(info, f, indent=2)

# 檢查鏡頭是不是大致朝下
down = m.TransformDir((0, 0, -1)).GetNormalized()
up_idx = 2 if info["up_axis"] == "Z" else 1
if down[up_idx] > -0.9:
    print("[Music Circles] 提醒：鏡頭沒有完全朝正下方（朝下程度 %.2f）。可以用，但越接近正上方往下看，圓會越準。" % -down[up_idx])

async def _capture():
    helper = capture_viewport_to_file(vp, png_path)
    await helper.wait_for_result()
    print("[Music Circles] 完成！")
    print("  截圖：", png_path)
    print("  相機：", json_path)
    print("  解析度：", info["resolution"], " 相機：", cam_path)

asyncio.ensure_future(_capture())
print("[Music Circles] 正在截圖，請稍等…")
