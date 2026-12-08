# -*- coding: utf-8 -*-
r"""
第 5 步：燈光（白天 → 夕陽 → 夜晚，音樂開始後飛碟的光跟著音樂閃）

Script Editor 執行（可以重跑，會整個重建 layers/story_lighting.usd）：
  exec(open(r"C:\Projects\Nvidia\AZ_Records\DigitalWorld\scripts\step5_lighting.py", encoding="utf-8").read(), {})

/Story/Lighting 底下：
  Sun         太陽：0–40 秒午後 → 44–50 秒夕陽（變低、變橘、影子拉長）→ 53 秒落下
  Sky         天空（你的 rogland 夜空 HDR）：白天亮一點偏灰藍，入夜變暗變深藍、看得到星空
  Moon        月光：音樂開始後慢慢亮起，冷藍色
  SaucerGlow  飛碟底下的光：50 秒音樂開始後，亮度跟著音量、顏色跟著高低音變化、節拍時閃一下
原本的 /Environment/DistantLight 和 DomeLight 會被隱藏（load_story_layers.py 也會記得隱藏）。
所有關鍵幀都可以在時間軸／Property 視窗裡直接改。
"""
import json, math, os
import omni.usd
from pxr import Sdf, Usd, UsdGeom, Gf

ROOT = r"C:\Projects\Nvidia\AZ_Records\DigitalWorld"
OUT = os.path.join(ROOT, "layers", "story_lighting.usd")
FPS = 30.0

# ============================================================ 可以改的參數
MUSIC_START = 50.0
SUN_KEYS = [          # 秒, 仰角(度), 方位(度), 亮度, 色溫K
    (0.0, 58.0, 30.0, 2.5, 6500.0),
    (40.0, 40.0, 42.0, 2.7, 5600.0),
    (46.0, 14.0, 50.0, 2.2, 3600.0),
    (50.0, 3.0, 54.0, 1.0, 2600.0),
    (53.0, -4.0, 56.0, 0.0, 2200.0),
]
NIGHT_FROM = 51.0     # 從這秒開始換成夜空 HDR（剛好在鏡頭切換的地方，看不出跳動）
DAY_SKY_KEYS = [      # 白天的天空（沒有星星）：秒, 顏色, 亮度
    (0.0, (0.48, 0.64, 0.92), 420.0),
    (40.0, (0.52, 0.62, 0.86), 400.0),
    (46.0, (0.80, 0.52, 0.36), 330.0),   # 夕陽
    (50.9, (0.40, 0.20, 0.14), 160.0),
]
SKY_KEYS = [          # 夜空 HDR：秒, 顏色, 亮度
    (51.0, (0.10, 0.07, 0.10), 300.0),   # 餘暉
    (55.0, (0.04, 0.05, 0.12), 350.0),   # 夜
]
MOON = {"elev": 35.0, "azim": 230.0, "color": (0.55, 0.65, 1.0), "on": (50.0, 56.0), "intensity": 0.35}
GLOW_BASE = 7.0e5     # 飛碟光的亮度（越大越亮）
GLOW_RADIUS = 3000.0
# 外星人跳舞時的補光（晚上也看得到外星人）
ALIEN_LIGHT = {"on": (49.5, 51.0), "intensity": 3.0e5, "radius": 1500.0,
               "offset": (9000.0, 5000.0, -16000.0),   # 從外星人往鏡頭那一側、斜上方
               "color": (1.0, 0.86, 0.70)}             # 暖白色
# 跟著外星人走的臉部補光（只照外星人，不會讓場景變亮）
FACE_LIGHT = {"intensity": 6.0e4, "radius": 20.0,          # 外星人自己的座標（縮放 50 倍）：20 = 世界 10 公尺
              "pos": (0.0, 115.0, 130.0),                   # 臉的前上方
              "color": (1.0, 0.92, 0.82)}
FACE_LIGHT_ALIENS = ["/Story/Anim/AlienJump", "/Story/Records/Gold/ArmPivot/AlienRide_0"]
# ============================================================

st = omni.usd.get_context().get_stage()
root = st.GetRootLayer()
VT = Sdf.ValueTypeNames

lyr = Sdf.Layer.FindOrOpen(OUT) or Sdf.Layer.CreateNew(OUT)
lyr.Clear()
lyr.timeCodesPerSecond = FPS
lyr.framesPerSecond = FPS


def T(s):
    return s * FPS


def prim(path, type_name="", spec=Sdf.SpecifierDef):
    p = Sdf.CreatePrimInLayer(lyr, path)
    p.specifier = spec
    if type_name:
        p.typeName = type_name
    return p


def attr(path, name, tname, value=None, keys=None, uniform=False):
    ps = lyr.GetPrimAtPath(path)
    a = ps.attributes.get(name) or Sdf.AttributeSpec(ps, name, tname,
                                                     Sdf.VariabilityUniform if uniform else Sdf.VariabilityVarying)
    if value is not None:
        a.default = value
    for s, v in (keys or []):
        lyr.SetTimeSample(a.path, T(s), v)
    return a


def xform(path, translate=None, rotate_keys=None, rotate=None):
    order = []
    if translate is not None:
        attr(path, "xformOp:translate", VT.Double3, Gf.Vec3d(*translate)); order.append("xformOp:translate")
    if rotate_keys is not None or rotate is not None:
        attr(path, "xformOp:rotateXYZ", VT.Double3, Gf.Vec3d(*(rotate or (0, 0, 0))), rotate_keys)
        order.append("xformOp:rotateXYZ")
    attr(path, "xformOpOrder", VT.TokenArray, order, uniform=True)


def sun_rot(elev, azim):
    # distant light shines along its local -Z; rotate X tips it down, rotate Y turns it around
    return Gf.Vec3d(-elev, azim, 0.0)


prim("/Story")
prim("/Story/Lighting", "Scope")

# --- Sun
P = "/Story/Lighting/Sun"
prim(P, "DistantLight")
xform(P, rotate_keys=[(k[0], sun_rot(k[1], k[2])) for k in SUN_KEYS])
attr(P, "inputs:angle", VT.Float, 2.5)
attr(P, "inputs:normalize", VT.Bool, True)
attr(P, "inputs:exposure", VT.Float, 10.0)
attr(P, "inputs:enableColorTemperature", VT.Bool, True)
attr(P, "inputs:intensity", VT.Float, keys=[(k[0], k[3]) for k in SUN_KEYS])
attr(P, "inputs:colorTemperature", VT.Float, keys=[(k[0], k[4]) for k in SUN_KEYS])
attr(P, "inputs:color", VT.Color3f, Gf.Vec3f(0.7645, 0.7645, 0.7645))

# --- Sky (copy of the original dome, animated)
dome = st.GetPrimAtPath("/Environment/DomeLight")
P = "/Story/Lighting/Sky"
prim(P, "DomeLight")
ops = {a.GetName(): a.Get() for a in dome.GetAttributes() if a.GetName().startswith("xformOp:")}
xform(P, translate=tuple(ops.get("xformOp:translate", Gf.Vec3d(0, 0, 0))),
      rotate=tuple(ops.get("xformOp:rotateXYZ", Gf.Vec3d(0, 0, 0))))
attr(P, "inputs:texture:file", VT.Asset, Sdf.AssetPath("../assets/rogland_clear_night_8k.hdr"))
attr(P, "inputs:texture:format", VT.Token, "latlong")
attr(P, "inputs:color", VT.Color3f, keys=[(k[0], Gf.Vec3f(*k[1])) for k in SKY_KEYS])
attr(P, "inputs:intensity", VT.Float, keys=[(k[0], k[2]) for k in SKY_KEYS])
attr(P, "visibility", VT.Token, keys=[(0, "invisible"), (NIGHT_FROM, "inherited")])

# --- Day sky: plain blue dome (the night HDR has stars and would show them at noon)
P = "/Story/Lighting/DaySky"
prim(P, "DomeLight")
attr(P, "inputs:color", VT.Color3f, keys=[(k[0], Gf.Vec3f(*k[1])) for k in DAY_SKY_KEYS])
attr(P, "inputs:intensity", VT.Float, keys=[(k[0], k[2]) for k in DAY_SKY_KEYS])
attr(P, "visibility", VT.Token, keys=[(0, "inherited"), (NIGHT_FROM, "invisible")])

# --- Moon
P = "/Story/Lighting/Moon"
prim(P, "DistantLight")
xform(P, rotate=tuple(sun_rot(MOON["elev"], MOON["azim"])))
attr(P, "inputs:angle", VT.Float, 1.0)
attr(P, "inputs:normalize", VT.Bool, True)
attr(P, "inputs:exposure", VT.Float, 10.0)
attr(P, "inputs:color", VT.Color3f, Gf.Vec3f(*MOON["color"]))
attr(P, "inputs:intensity", VT.Float, keys=[(0, 0.0), (MOON["on"][0], 0.0), (MOON["on"][1], MOON["intensity"])])

# --- Saucer glow, driven by the music
bc = UsdGeom.BBoxCache(Usd.TimeCode(T(55.0)), ["default", "render"])
sr = bc.ComputeWorldBound(st.GetPrimAtPath("/Story/Anim/Saucer")).ComputeAlignedRange()
c = sr.GetMidpoint()
P = "/Story/Lighting/SaucerGlow"
prim(P, "SphereLight")
xform(P, translate=(c[0], sr.GetMin()[1] - GLOW_RADIUS * 1.2, c[2]))
attr(P, "inputs:radius", VT.Float, GLOW_RADIUS)
attr(P, "inputs:normalize", VT.Bool, False)
attr(P, "treatAsPoint", VT.Bool, False)

d = json.load(open(os.path.join(ROOT, "data", "vela_data.json"), encoding="utf-8"))
mfps = d["fps"]
loud = d["loudness"]
bands = d["bands"]
beats = [b / mfps for b in d["beat_frames"]]
ikeys, ckeys = [(0.0, 0.0), (MUSIC_START - 0.05, 0.0)], [(0.0, Gf.Vec3f(1, 0.5, 0.9))]
warm, cool = Gf.Vec3f(1.0, 0.35, 0.75), Gf.Vec3f(0.30, 0.80, 1.0)
env = 0.0
n = int(min(d["duration"], 80.0 - MUSIC_START) * FPS)
for i in range(n + 1):
    tm = i / FPS                       # time inside the song
    f = min(int(tm * mfps), len(loud) - 1)
    env = max(loud[f], env * 0.85)      # quick attack, smooth release
    beat = max([math.exp(-(tm - b) / 0.12) for b in beats if 0 <= tm - b < 0.6] or [0.0])
    fade_in = min(1.0, tm / 1.5)
    ikeys.append((MUSIC_START + tm, GLOW_BASE * fade_in * (0.15 + 0.6 * env ** 2 + 0.9 * beat)))
    b = bands[f]
    hi = sum(b[6:]) / 4.0
    lo = sum(b[:4]) / 4.0
    x = max(0.0, min(1.0, 0.5 + (hi - lo)))
    ckeys.append((MUSIC_START + tm, warm * (1 - x) + cool * x))
attr(P, "inputs:intensity", VT.Float, keys=ikeys)
attr(P, "inputs:color", VT.Color3f, keys=ckeys)

# --- Soft fill light on the dancing alien (night scene)
ap = st.GetPrimAtPath("/Story/Records/Gold/ArmPivot/AlienRide_0")
if ap:
    ar = UsdGeom.BBoxCache(Usd.TimeCode(T(55.0)), ["default", "render"]).ComputeWorldBound(ap).ComputeAlignedRange()
    ac = ar.GetMidpoint()
    P = "/Story/Lighting/AlienFill"
    prim(P, "SphereLight")
    o = ALIEN_LIGHT["offset"]
    xform(P, translate=(ac[0] + o[0], ac[1] + o[1], ac[2] + o[2]))
    attr(P, "inputs:radius", VT.Float, ALIEN_LIGHT["radius"])
    attr(P, "inputs:normalize", VT.Bool, False)
    attr(P, "inputs:color", VT.Color3f, Gf.Vec3f(*ALIEN_LIGHT["color"]))
    attr(P, "inputs:intensity", VT.Float, keys=[(0, 0.0), (ALIEN_LIGHT["on"][0], 0.0),
                                                (ALIEN_LIGHT["on"][1], ALIEN_LIGHT["intensity"])])

# --- Face light that travels with each alien; light-linked so it lights only the alien
from pxr import UsdLux
for ap_path in FACE_LIGHT_ALIENS:
    if not st.GetPrimAtPath(ap_path):
        continue
    P = ap_path + "/FaceLight"
    prim(P, "SphereLight")
    xform(P, translate=FACE_LIGHT["pos"])
    attr(P, "inputs:radius", VT.Float, FACE_LIGHT["radius"])
    attr(P, "inputs:normalize", VT.Bool, False)
    attr(P, "inputs:intensity", VT.Float, FACE_LIGHT["intensity"])
    attr(P, "inputs:color", VT.Color3f, Gf.Vec3f(*FACE_LIGHT["color"]))
    attr(P, "collection:lightLink:includeRoot", VT.Bool, False, uniform=True)
    ps = lyr.GetPrimAtPath(P)
    rel = ps.relationships.get("collection:lightLink:includes") or Sdf.RelationshipSpec(ps, "collection:lightLink:includes", custom=False)
    rel.targetPathList.explicitItems = [Sdf.Path(ap_path)]
    ps.SetInfo("apiSchemas", Sdf.TokenListOp.Create(prependedItems=["CollectionAPI:lightLink", "CollectionAPI:shadowLink"]))

lyr.Save()

# --- hide the original lights in the root (stronger than sublayers) and load the layer
with Usd.EditContext(st, Usd.EditTarget(root)):
    for p in ["/Environment/DistantLight", "/Environment/DomeLight"]:
        if st.GetPrimAtPath(p):
            UsdGeom.Imageable(st.GetPrimAtPath(p)).MakeInvisible()
exec(open(os.path.join(ROOT, "scripts", "load_story_layers.py"), encoding="utf-8").read(), {})
print("[Step5] lighting layer written:", OUT, "glow keys:", len(ikeys))
