# -*- coding: utf-8 -*-
r"""
Music Circles - 步驟 2：在地形圓形農田上建立「被音樂驅動」的半透明發光圓盤

怎麼用（Omniverse Script Editor 貼這一行）：
  exec(open(r"C:\Projects\Nvidia\AZ_Records\DigitalWorld\scripts\step2_build_music_circles.py", encoding="utf-8").read())

會做的事：
  - 讀 data/circles_px.json（俯視圖上找到的圓）、data/circle_capture.json（拍照時的相機）、
    data/vela_data.json（音樂分析資料）
  - 從拍照相機往每個圓射一條光線打到地形，找到圓在場景裡的真實位置和高度
  - 新建 layers/music_circles.usd，所有圓盤、材質、動畫、音檔都寫在這個 layer
  - 原本的場景物件完全不改；主檔只多一行「加入這個 sublayer」（存檔時才會寫入）
  - 再跑一次會整個重建（改了下面的設定就重跑）
  - 不想要了：在 Layer 視窗把 music_circles.usd 移除即可

Data → 效果：
  圓盤表面     = 地面本身的紋理（從俯視圖裁下來），安靜時看起來就是地面
  底色         = 地面紋理 + 大地色調（每個頻段一種大地色：低音深紅褐 → 高音淺沙色）
  發光顏色     ← 這個圓負責的頻段能量：從它的大地色亮到暖白色
  發光強弱     ← 整體音量（再乘上頻段能量）
  節拍放大     ← 低音重拍偵測（瞬間放大再縮回）
  輕輕浮動     ← 緩慢上下飄（每個圓節奏錯開），低音能量讓幅度稍微變大
"""
import asyncio, json, math, os, random

import carb
import omni.kit.app
import omni.usd
from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade, UsdMedia

# ============================================================ 設定（可以改）
EARTH = ["#7a2e1a", "#9c4424", "#b5652e", "#c98a45", "#d9ab6a", "#e6c999"]  # 低音 → 高音的大地色
TINT_MIX = 0.7           # 大地色蓋過原本地面顏色的程度（0 = 跟地面一模一樣，1 = 全部大地色）
DESATURATE = 0.6         # 先把地面原本的顏色淡化多少，再染上大地色
ALBEDO_ADD = 0.2         # 提亮深色的田（不然黑色的田染不上色）
ALBEDO_BRIGHT = 0.95
PEAK_COLOR = "#fff0d0"   # 最大聲時發光顏色會靠近這個暖白色
GLOW_BRIGHTNESS = 0.9    # 大地色提亮到多少當作發光色（0~1）
EMISSIVE_MAX = 3000.0    # 最大發光強度（太亮/太暗就改這裡）
EMISSIVE_FLOOR = 0.0     # 安靜時的發光（0 = 完全跟地面一樣）
SMOOTHING = 0.6          # 0~0.95，越大顏色變化越柔（防頻閃）
LOUD_SMOOTHING = 0.75
BEAT_SCALE = 0.08        # 節拍時放大 8%
BEAT_DECAY_FRAMES = 6    # 放大後縮回的速度
FLOAT_CM = 400.0         # 浮動幅度（cm）= 4 m；圓盤半徑約 390 m
FLOAT_PERIOD_S = (4.0, 7.0)
LIFT_CM = 300.0          # 圓盤離地面高度（cm）
DISC_SEGMENTS = 128      # 圓的邊數，越多越圓
DISC_RADIUS_SCALE = 0.96 # 跟貼圖裁切的大小一致，不要改
SEED = 7
FALLBACK_GROUND_Y = -19000.0   # 射線沒打到地形時用的地面高度（cm）
ROOT = "/MusicCircles"
# ============================================================

stage = omni.usd.get_context().get_stage()
root_layer = stage.GetRootLayer()
proj_dir = os.path.dirname(root_layer.realPath)
P = lambda *a: os.path.join(proj_dir, *a)

cap = json.load(open(P("data", "circle_capture.json"), encoding="utf-8"))
circ = json.load(open(P("data", "circles_px.json"), encoding="utf-8"))
data = json.load(open(P("data", "vela_data.json"), encoding="utf-8"))
ground = json.load(open(P("data", "circles_ground.json"), encoding="utf-8"))
AUDIO_REL = "../assets/Song/vela_composite.wav"   # 相對於 layers/ 資料夾

def log(*a):
    print("[Music Circles]", *a)

# ------------------------------------------------------------ camera rays
M = Gf.Matrix4d(*[v for row in cap["world_matrix"] for v in row])
W, H = cap["resolution"]
tanh = cap["horizontal_aperture"] / 2.0 / cap["focal_length"]
tanv = tanh * H / W
cam_pos = M.ExtractTranslation()

def pixel_ray(u, v):
    nx = (u / W) * 2 - 1
    ny = 1 - (v / H) * 2
    d = M.TransformDir(Gf.Vec3d(nx * tanh, ny * tanv, -1.0)).GetNormalized()
    return cam_pos, d

def hit_plane(u, v, y):
    o, d = pixel_ray(u, v)
    t = (y - o[1]) / d[1]
    return o + d * t

# ------------------------------------------------------------ raycast to terrain
async def raycast_all(points):
    results = [None] * len(points)
    try:
        import omni.kit.raycast.query as rq
        rqi = rq.acquire_raycast_query_interface()
    except Exception as e:
        log("raycast 無法使用，改用預設地面高度:", e)
        return results
    pending = {"n": len(points)}

    def make_cb(i):
        def cb(ray, result):
            try:
                if result.valid:
                    path = result.get_target_usd_path()
                    if not str(path).startswith(ROOT):
                        hp = result.hit_position
                        results[i] = (float(hp[0]), float(hp[1]), float(hp[2]))
            finally:
                pending["n"] -= 1
        return cb

    for i, (u, v) in enumerate(points):
        o, d = pixel_ray(u, v)
        rqi.submit_raycast_query(rq.Ray((o[0], o[1], o[2]), (d[0], d[1], d[2])), make_cb(i))
    app = omni.kit.app.get_app()
    for _ in range(600):
        if pending["n"] <= 0:
            break
        await app.next_update_async()
    return results

# ------------------------------------------------------------ data helpers
def hex_rgb(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]

import colorsys
PEAK = hex_rgb(PEAK_COLOR)

EARTH_RGB = [hex_rgb(c) for c in EARTH]

def earth(t):
    x = min(max(t, 0.0), 1.0) * (len(EARTH_RGB) - 1)
    i = min(int(x), len(EARTH_RGB) - 2)
    f = x - i
    return [EARTH_RGB[i][k] * (1 - f) + EARTH_RGB[i + 1][k] * f for k in range(3)]

def glow_base(rgb):
    h, sat, v = colorsys.rgb_to_hsv(*rgb)
    return colorsys.hsv_to_rgb(h, sat, GLOW_BRIGHTNESS)

def tint_of(rgb):
    m = max(rgb)
    return Gf.Vec3f(*[(1 - TINT_MIX) + (c / m) * TINT_MIX for c in rgb])

def glow_color(base, e):
    e = min(max(e, 0.0), 1.0) ** 1.5
    return Gf.Vec3f(*[base[k] * (1 - e) + PEAK[k] * e for k in range(3)])

def smooth(vals, a):
    out, acc = [], vals[0]
    for x in vals:
        k = a * 0.5 if x > acc else a   # 變亮快、變暗慢
        acc = k * acc + (1 - k) * x
        out.append(acc)
    return out

# ------------------------------------------------------------ build
async def build():
    n = data["frame_count"]
    fps = data["fps"]
    NB = len(data["bands"][0])
    pts = circ["circles"]
    r_px = circ["radius_px"]

    log("對 %d 個圓射線找地形高度…" % len(pts))
    hits = await raycast_all(pts)
    n_hit = sum(1 for h in hits if h)
    log("打到地形：%d / %d" % (n_hit, len(pts)))
    ok_y = [h[1] for h in hits if h]
    default_y = sorted(ok_y)[len(ok_y) // 2] if ok_y else FALLBACK_GROUND_Y

    Minv = M.GetInverse()

    def to_pixel(pw):
        q = Minv.Transform(pw)
        nx = q[0] / -q[2] / tanh
        ny = q[1] / -q[2] / tanv
        return (nx + 1) / 2 * W, (1 - ny) / 2 * H

    skip = set(ground.get("skip", []))
    tex_dir = ground["texture_dir"]          # 相對於 layers/
    discs = []
    for i, ((u, v), h) in enumerate(zip(pts, hits)):
        if i in skip:
            continue
        y = h[1] if h else default_y
        c = hit_plane(u, v, y)
        e = hit_plane(u + r_px, v, y)
        r = (Gf.Vec3d(e[0], 0, e[2]) - Gf.Vec3d(c[0], 0, c[2])).GetLength() * DISC_RADIUS_SCALE
        # disc outline + UVs that line the texture up with the ground underneath
        half = r_px * DISC_RADIUS_SCALE
        verts, uvs = [Gf.Vec3f(0, 0, 0)], [Gf.Vec2f(0.5, 0.5)]
        for k in range(DISC_SEGMENTS):
            ang = 2 * math.pi * k / DISC_SEGMENTS
            dx, dz = r * math.cos(ang), r * math.sin(ang)
            px, py = to_pixel(Gf.Vec3d(c[0] + dx, y, c[2] + dz))
            verts.append(Gf.Vec3f(dx, 0, dz))
            uvs.append(Gf.Vec2f((px - (u - half)) / (2 * half), 1 - (py - (v - half)) / (2 * half)))
        discs.append(dict(i=i, x=c[0], y=y, z=c[2], r=r, verts=verts, uvs=uvs,
                          tex="./%s/disc_%03d.png" % (tex_dir, i)))

    # band assignment: balanced & shuffled so every band is scattered across the map
    rng = random.Random(SEED)
    band_of = [k % NB for k in range(len(discs))]
    rng.shuffle(band_of)

    # per-frame curves
    band_e = [smooth([data["bands"][f][b] for f in range(n)], SMOOTHING) for b in range(NB)]
    loud = smooth(data["loudness"], LOUD_SMOOTHING)
    low = band_e[0]
    pulse = [0.0] * n
    for b in data["beat_frames"]:
        for k in range(b, min(n, b + BEAT_DECAY_FRAMES * 4)):
            pulse[k] = max(pulse[k], math.exp(-(k - b) / BEAT_DECAY_FRAMES))

    # layer
    layer_path = P("layers", "music_circles.usd")
    os.makedirs(P("layers"), exist_ok=True)
    rel = "./layers/music_circles.usd"
    for s_ in [s_ for s_ in list(root_layer.subLayerPaths) if s_.replace("\\", "/").endswith("layers/music_circles.usd")]:
        root_layer.subLayerPaths.remove(s_)
    old = Sdf.Layer.Find(layer_path)
    lyr = old if old else (Sdf.Layer.FindOrOpen(layer_path) or Sdf.Layer.CreateNew(layer_path))
    lyr.Clear()
    lyr.timeCodesPerSecond = fps   # match the stage, or USD rescales the animation
    lyr.framesPerSecond = fps
    root_layer.subLayerPaths.insert(0, rel)

    N = DISC_SEGMENTS
    counts = [3] * N
    indices = []
    for k in range(N):
        indices += [0, 1 + k, 1 + (k + 1) % N]

    with Usd.EditContext(stage, lyr):
        UsdGeom.Xform.Define(stage, ROOT).GetPrim().SetCustomDataByKey("musicviz:song", "Chandra Vela pulsar (composite)")
        UsdGeom.Scope.Define(stage, ROOT + "/Looks")
        anim = []
        for k, d in enumerate(discs):
            i = d["i"]
            b = band_of[k]
            mp = "%s/Looks/Disc_%03d" % (ROOT, i)
            mat = UsdShade.Material.Define(stage, mp)
            sh = UsdShade.Shader.Define(stage, mp + "/Shader")
            sh.SetSourceAsset(Sdf.AssetPath("OmniPBR.mdl"), "mdl")
            sh.SetSourceAssetSubIdentifier("OmniPBR", "mdl")
            sh.GetImplementationSourceAttr().Set(UsdShade.Tokens.sourceAsset)
            mat.CreateSurfaceOutput("mdl").ConnectToSource(sh.ConnectableAPI(), "out")
            mat.CreateDisplacementOutput("mdl").ConnectToSource(sh.ConnectableAPI(), "out")
            mat.CreateVolumeOutput("mdl").ConnectToSource(sh.ConnectableAPI(), "out")
            ecol = earth(b / max(NB - 1, 1))
            d["glow"] = glow_base(ecol)
            sh.CreateInput("diffuse_texture", Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath(d["tex"]))
            sh.CreateInput("diffuse_tint", Sdf.ValueTypeNames.Color3f).Set(tint_of(ecol))
            sh.CreateInput("albedo_desaturation", Sdf.ValueTypeNames.Float).Set(DESATURATE)
            sh.CreateInput("albedo_add", Sdf.ValueTypeNames.Float).Set(ALBEDO_ADD)
            sh.CreateInput("albedo_brightness", Sdf.ValueTypeNames.Float).Set(ALBEDO_BRIGHT)
            sh.CreateInput("reflection_roughness_constant", Sdf.ValueTypeNames.Float).Set(0.95)
            sh.CreateInput("specular_level", Sdf.ValueTypeNames.Float).Set(0.0)
            sh.CreateInput("enable_emission", Sdf.ValueTypeNames.Bool).Set(True)
            ec = sh.CreateInput("emissive_color", Sdf.ValueTypeNames.Color3f)
            ei = sh.CreateInput("emissive_intensity", Sdf.ValueTypeNames.Float)

            xp = "%s/Discs/Disc_%03d" % (ROOT, i)
            xf = UsdGeom.Xform.Define(stage, xp)
            t_op = xf.AddTranslateOp()
            mesh = UsdGeom.Mesh.Define(stage, xp + "/Geom")
            mesh.CreatePointsAttr(d["verts"])
            mesh.CreateFaceVertexCountsAttr(counts)
            mesh.CreateFaceVertexIndicesAttr(indices)
            mesh.CreateNormalsAttr([Gf.Vec3f(0, 1, 0)] * len(d["verts"]))
            mesh.SetNormalsInterpolation(UsdGeom.Tokens.vertex)
            mesh.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
            mesh.CreateDoubleSidedAttr(True)
            mesh.CreateExtentAttr([(-d["r"], 0, -d["r"]), (d["r"], 0, d["r"])])
            UsdGeom.PrimvarsAPI(mesh).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray,
                                                    UsdGeom.Tokens.vertex).Set(d["uvs"])
            # 不投射陰影，浮起來也不會在地上多一圈黑影
            UsdGeom.PrimvarsAPI(mesh).CreatePrimvar("doNotCastShadows", Sdf.ValueTypeNames.Bool).Set(True)
            s_op = mesh.AddScaleOp()
            UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(mat)
            pr = xf.GetPrim()
            pr.CreateAttribute("musicviz:band", Sdf.ValueTypeNames.Int, custom=True).Set(b)
            pr.CreateAttribute("musicviz:band_hz", Sdf.ValueTypeNames.Float2, custom=True).Set(
                Gf.Vec2f(data["band_edges_hz"][b], data["band_edges_hz"][b + 1]))
            period = rng.uniform(*FLOAT_PERIOD_S) * fps
            phase = rng.uniform(0, 2 * math.pi)
            anim.append((b, d, ec, ei, t_op, s_op, period, phase))

        log("寫入動畫：%d 幀…" % n)
        with Sdf.ChangeBlock():
            for (b, d, ec, ei, t_op, s_op, period, phase) in anim:
                for f in range(n):
                    e = band_e[b][f]
                    tc = Usd.TimeCode(f)
                    ec.Set(glow_color(d["glow"], e), tc)
                    ei.Set(EMISSIVE_MAX * max(EMISSIVE_FLOOR, loud[f] * (0.25 + 0.75 * e)), tc)
                for f in range(0, n, 3):
                    amp = FLOAT_CM * (0.6 + 0.4 * low[f])
                    t_op.Set(Gf.Vec3d(d["x"], d["y"] + LIFT_CM + amp * math.sin(2 * math.pi * f / period + phase),
                                      d["z"]), Usd.TimeCode(f))
                prev = None
                for f in range(n):
                    sv = round(1.0 + BEAT_SCALE * pulse[f], 4)
                    nxt = round(1.0 + BEAT_SCALE * pulse[f + 1], 4) if f + 1 < n else None
                    if sv != prev or sv != nxt:
                        s_op.Set(Gf.Vec3f(sv, 1.0, sv), Usd.TimeCode(f))
                    prev = sv

        au = UsdMedia.SpatialAudio.Define(stage, ROOT + "/Audio")
        au.CreateFilePathAttr(Sdf.AssetPath(AUDIO_REL))
        au.CreateAuralModeAttr(UsdMedia.Tokens.nonSpatial)
        au.CreatePlaybackModeAttr(UsdMedia.Tokens.onceFromStart)
        au.CreateStartTimeAttr(Sdf.TimeCode(0))

    lyr.Save()
    stage.SetTimeCodesPerSecond(fps)
    stage.SetStartTimeCode(0)
    stage.SetEndTimeCode(n - 1)
    log("完成！%d 個圓盤、%d 個頻段、%d 幀 (%.1f 秒)" % (len(discs), NB, n, n / fps))
    log("Layer：", layer_path)
    log("按 Play 播放。記得存檔（Ctrl+S）主檔才會記住這個 layer。")

asyncio.ensure_future(build())
