# -*- coding: utf-8 -*-
r"""
第 4 步：唱片「被澆到水的地方才變成實體」＋ 灌溉臂噴水

在 Omniverse Script Editor 執行（可以重跑，會先清掉上一次的結果）：
  exec(open(r"C:\Projects\Nvidia\AZ_Records\DigitalWorld\scripts\step4_record_reveal.py", encoding="utf-8").read(), {})

做了什麼（全部寫進 layers/story_records.usd）：
  1. 每張唱片的每一個面，依照「灌溉臂什麼時候掃過它」算出顯形時間，
     分成很多小區塊（GeomSubset），每塊一個材質：
       出現前 = 完全透明 → 出現 = 淡淡的半透明（幽靈） → 臂掃過 = 慢慢變實體，同時閃一下濕亮的藍光。
     這些區塊材質是「specialize」原本的 Record_X_Vinyl / Record_X_Label，
     所以你在 Looks 裡改原本材質的顏色，所有區塊都會跟著變。
  2. 每支灌溉臂底下加一片扇形的水幕（貼圖往下流動），跟著臂一起擺（它是臂剛體的子物件）。
  3. 把掃描時間寫進 data/story_timing.json，物理控制器讀它，讓臂在該時間大範圍掃過唱片。
"""
import json, math, os
import numpy as np
import omni.usd
from pxr import Usd, UsdGeom, UsdShade, Sdf, Gf, Vt

ROOT = r"C:\Projects\Nvidia\AZ_Records\DigitalWorld"

# ============================================================ 可以改的參數
TIMING = {
    "arm_start": 22.0,                       # 灌溉臂開始擺、開始噴水
    "arm_start_override": {"Gold": 38.0},    # 金唱片那支等外星人上去才開始
    "sweep_start": {"Record_A": 34.0, "Record_B": 38.0, "Record_C": 42.0},   # 大範圍掃過唱片的開始時間
    "sweep_dur": 4.0,                        # 從一邊掃到另一邊幾秒
    "sweep_amp": 85.0,                       # 掃描時左右各幾度
    "sweep_blend": 1.5,                      # 從平常擺動切換到掃描（和切回來）幾秒
}
APPEAR_LEAD = 1.2      # 唱片在掃描開始前幾秒出現（幽靈）
GHOST = 0.12           # 幽靈階段的不透明度
GHOST_FADE = 1.5       # 幽靈淡入幾秒
SOLIDIFY = 1.5         # 被澆到之後幾秒變成完全實體
LAG = 0.3              # 物理臂比目標角度慢一點（實測約 0.3 秒）
REACH_K = 1.2          # 水噴到臂長的幾倍遠（尾端噴槍）
SPREAD_V = 40000.0     # 臂沒直接掃到的地方，水往外滲的速度（cm/s）
BIN = 0.05             # 每個區塊的時間寬度（秒）
WET_COLOR = (0.45, 0.75, 1.0)
WET_PEAK = 250.0       # 被澆到時閃一下的亮度
JITTER = 0.45          # 濕的邊緣不規則程度（秒），讓水滲開的形狀自然一點
WATER_ALPHA = 0.45     # 水幕的不透明度（越小越透明）
SPIN_GAP = 0.3         # 唱片完全變實後幾秒開始轉
WATER_TILES_U, WATER_TILES_V, WATER_FALL = 14.0, 2.0, 1.6   # 水幕貼圖重複次數、往下流速度（每秒幾格）
FAN_DEG = 22.0         # 水幕往兩側張開的角度
# ============================================================

RECORDS = ["Record_A", "Record_B", "Record_C"]
ARMS = {"Record_A": "/Story/Records/Record_A/ArmPivot", "Record_B": "/Story/Records/Record_B/ArmPivot",
        "Record_C": "/Story/Records/Record_C/ArmPivot", "Gold": "/Story/Records/Gold/ArmPivot"}
LOOKS = "/Story/Records/Looks"

st = omni.usd.get_context().get_stage()
lyr = next(l for l in st.GetLayerStack() if l.identifier.replace("\\", "/").endswith("layers/story_records.usd"))
TCPS = lyr.timeCodesPerSecond
ET = Usd.EditTarget(lyr)
VT = Sdf.ValueTypeNames


def T(sec):
    return sec * TCPS


def spec_attr(path, name, tname):
    ps = Sdf.CreatePrimInLayer(lyr, path)
    a = ps.attributes.get(name)
    if not a:
        a = Sdf.AttributeSpec(ps, name, tname)
    return a


def const(path, name, tname, value):
    spec_attr(path, name, tname).default = value


def keys(path, name, tname, pts):
    a = spec_attr(path, name, tname)
    ap = a.path
    for t in list(lyr.ListTimeSamplesForPath(ap)):
        lyr.EraseTimeSample(ap, t)
    last = None
    for sec, v in sorted(pts, key=lambda p: p[0]):
        if last is not None and sec <= last:
            sec = last + 1.0 / TCPS
        lyr.SetTimeSample(ap, T(sec), v)
        last = sec


def drop(path):
    ps = lyr.GetPrimAtPath(path)
    if ps:
        par = ps.nameParent
        if par:
            del par.nameChildren[ps.name]
        else:
            del lyr.rootPrims[ps.name]


def world_bbox(path):
    r = UsdGeom.BBoxCache(0, ["default", "render"]).ComputeWorldBound(st.GetPrimAtPath(path)).ComputeAlignedRange()
    return r.GetMin(), r.GetMax()


# ------------------------------------------------------------ cleanup previous run
with Sdf.ChangeBlock():
    drop(LOOKS + "/Reveal")
    drop(LOOKS + "/Water")
    for ap in ARMS.values():
        drop(ap + "/Water")
for rec in RECORDS:
    drop(f"/Story/Records/{rec}/Spin/RevealMeshes")
    for p in Usd.PrimRange(st.GetPrimAtPath(f"/Story/Records/{rec}/Spin")):
        for c in p.GetChildren():
            if c.GetName().startswith("Reveal_"):
                drop(str(c.GetPath()))


MAX_PIECE = 4000.0     # cm: largest piece of a record that turns solid at once


def subdivide(points, counts, indices, maxe):
    P = [Gf.Vec3f(v) for v in points]
    out_c, out_i, mids = [], [], {}

    def mid(a, b):
        k = (a, b) if a < b else (b, a)
        if k not in mids:
            P.append((P[a] + P[b]) * 0.5)
            mids[k] = len(P) - 1
        return mids[k]

    def tri(a, b, c, depth=0):
        e = [((P[a] - P[b]).GetLength(), 0), ((P[b] - P[c]).GetLength(), 1), ((P[c] - P[a]).GetLength(), 2)]
        L, which = max(e)
        if L <= maxe or depth > 24:
            out_c.append(3); out_i.extend([a, b, c]); return
        if which == 0:
            m = mid(a, b); tri(a, m, c, depth + 1); tri(m, b, c, depth + 1)
        elif which == 1:
            m = mid(b, c); tri(a, b, m, depth + 1); tri(a, m, c, depth + 1)
        else:
            m = mid(c, a); tri(a, b, m, depth + 1); tri(m, b, c, depth + 1)

    o = 0
    for n in counts:
        f = list(indices[o:o + n]); o += n
        big = max((P[f[i]] - P[f[(i + 1) % n]]).GetLength() for i in range(n)) > maxe
        if not big:
            out_c.append(n); out_i.extend(f); continue
        for i in range(1, n - 1):
            tri(f[0], f[i], f[i + 1])
    return P, out_c, out_i


def copy_mesh(src, dst_path, spin_prim):
    """The record asset's meshes carry their own Black/Grey material subsets, which the renderer keeps using
    even when overridden; so we draw an exact, subset-free copy instead and hide the original."""
    rel = xc.GetLocalToWorldTransform(src) * xc.GetLocalToWorldTransform(spin_prim).GetInverse()
    dst = UsdGeom.Mesh.Define(st, dst_path)
    UsdGeom.Xformable(dst).AddTransformOp().Set(rel)
    # big polygons would turn solid all at once: cut them into pieces no longer than MAX_PIECE
    scale = xc.GetLocalToWorldTransform(src).TransformDir(Gf.Vec3d(1, 0, 0)).GetLength()
    pts, cnt, idx = subdivide(src.GetAttribute("points").Get(0), src.GetAttribute("faceVertexCounts").Get(0),
                              src.GetAttribute("faceVertexIndices").Get(0), MAX_PIECE / scale)
    dst.CreatePointsAttr(Vt.Vec3fArray(pts))
    dst.CreateFaceVertexCountsAttr(Vt.IntArray(cnt))
    dst.CreateFaceVertexIndicesAttr(Vt.IntArray(idx))
    dst.CreateExtentAttr(UsdGeom.PointBased.ComputeExtent(Vt.Vec3fArray(pts)))
    dst.CreateSubdivisionSchemeAttr("none")
    UsdGeom.Imageable(src).MakeInvisible()
    return dst.GetPrim()
    for name in ["points", "faceVertexCounts", "faceVertexIndices", "normals", "extent",
                 "subdivisionScheme", "orientation", "doubleSided"]:
        a = src.GetAttribute(name)
        if a and a.HasValue():
            dst.GetPrim().CreateAttribute(name, a.GetTypeName(), False, a.GetVariability()).Set(a.Get(0))
            ip = a.GetMetadata("interpolation")
            if ip:
                dst.GetPrim().GetAttribute(name).SetMetadata("interpolation", ip)
    for pv in UsdGeom.PrimvarsAPI(src).GetPrimvars():
        if pv.GetPrimvarName() in ("displayColor", "displayOpacity"):
            continue
        n = UsdGeom.PrimvarsAPI(dst).CreatePrimvar(pv.GetPrimvarName(), pv.GetTypeName(), pv.GetInterpolation())
        n.Set(pv.Get(0))
        if pv.IsIndexed():
            n.SetIndices(pv.GetIndices(0))
    UsdGeom.Imageable(src).MakeInvisible()
    return dst.GetPrim()

xc = UsdGeom.XformCache(Usd.TimeCode(0))


def arm_geom(piv_path):
    M = xc.GetLocalToWorldTransform(st.GetPrimAtPath(piv_path))
    Mi = M.GetInverse()
    lo, hi = world_bbox(piv_path + "/Scale/Offset/Arm/Head")
    head_w = (lo + hi) / 2
    return M, Mi, head_w


# ------------------------------------------------------------ 1. record reveal
def reveal_times(cent_w, piv_w, alpha0, L, Ts):
    A, dur = TIMING["sweep_amp"], TIMING["sweep_dur"]
    vx = cent_w[:, 0] - piv_w[0]
    vz = cent_w[:, 2] - piv_w[2]
    r = np.hypot(vx, vz)
    phi = (np.degrees(np.arctan2(vx, vz)) - alpha0 + 180.0) % 360.0 - 180.0
    phic = np.clip(phi, -A, A)
    f = (phic + A) / (2 * A)
    x = 0.5 - np.sin(np.arcsin(np.clip(1 - 2 * f, -1, 1)) / 3.0)      # inverse smoothstep
    t = Ts + x * dur + LAG
    excess = np.radians(np.abs(phi - phic)) * r + np.maximum(0.0, r - REACH_K * L)
    x_, z_ = cent_w[:, 0], cent_w[:, 2]
    noise = (np.sin(x_ / 7000.0 + 1.3) * np.sin(z_ / 9000.0 + 0.7)
             + 0.5 * np.sin((x_ + z_) / 4100.0 + 2.1) + 0.3 * np.sin((x_ - z_) / 2300.0 + 0.4)) / 1.8
    return t + excess / SPREAD_V + JITTER * (noise + 1.0) * 0.5


def family_of(prim):
    n = str(prim.GetPath())
    if "/Label" in n:
        return "Label"
    if n.endswith("/SpinMark"):
        return "Streak"
    return "Vinyl"


stats = {}
for rec in RECORDS:
    Ts = TIMING["sweep_start"][rec]
    tapp = Ts - APPEAR_LEAD
    M, Mi, head_w = arm_geom(ARMS[rec])
    piv_w = M.ExtractTranslation()
    alpha0 = math.degrees(math.atan2(head_w[0] - piv_w[0], head_w[2] - piv_w[2]))
    L = math.hypot(head_w[0] - piv_w[0], head_w[2] - piv_w[2])
    base = {"Vinyl": f"{LOOKS}/{rec}_Vinyl", "Label": f"{LOOKS}/{rec}_Label", "Streak": f"{LOOKS}/Streak"}
    mats = {}

    def bin_mat(fam, k):
        key = (fam, k)
        if key in mats:
            return mats[key]
        tb = max(Ts + (k + 0.5) * BIN, tapp + GHOST_FADE + 0.05)
        path = f"{LOOKS}/Reveal/{rec}/{fam}_{k:02d}"
        with Usd.EditContext(st, ET):
            m = UsdShade.Material.Define(st, path)
            m.GetPrim().GetSpecializes().AddSpecialize(Sdf.Path(base[fam]))
        sh = path + "/Shader"
        with Sdf.ChangeBlock():
            keys(sh, "inputs:opacity_constant", VT.Float,
                 [(0, 0.0), (tapp, 0.0), (tapp + GHOST_FADE, GHOST), (tb, GHOST), (tb + SOLIDIFY, 1.0)])
            const(sh, "inputs:enable_opacity", VT.Bool, True)
            const(sh, "inputs:enable_emission", VT.Bool, True)
            const(sh, "inputs:emissive_color", VT.Color3f, Gf.Vec3f(*WET_COLOR))
            keys(sh, "inputs:emissive_intensity", VT.Float,
                 [(0, 0.0), (tb - 0.05, 0.0), (tb + 0.2, WET_PEAK), (tb + 1.0, 0.0)])
        mats[key] = m
        return m

    nsub = 0
    tmax = 0.0
    spin = st.GetPrimAtPath(f"/Story/Records/{rec}/Spin")
    todo = []
    for p in [q for q in Usd.PrimRange(spin) if q.IsA(UsdGeom.Mesh) and "/RevealMeshes/" not in str(q.GetPath())]:
        if p.GetName() == "Rubber":                 # stray rubber mat of the asset, floats beside the arm: remove
            with Usd.EditContext(st, ET):
                p.GetParent().SetActive(False) if p.GetParent().GetName() == "Rubber" else p.SetActive(False)
            continue
        has_sub = any(c.IsA(UsdGeom.Subset) for c in p.GetAllChildren())
        if has_sub or p.GetName() == "Label":
            with Usd.EditContext(st, ET):
                if p.GetName() == "Disk_01":            # exact duplicate of Disk in the asset: just hide it
                    UsdGeom.Imageable(p).MakeInvisible()
                    continue
                UsdGeom.Xform.Define(st, f"/Story/Records/{rec}/Spin/RevealMeshes")
                p = copy_mesh(p, f"/Story/Records/{rec}/Spin/RevealMeshes/{p.GetName()}", spin)
        todo.append(p)
    for p in todo:
        mesh = UsdGeom.Mesh(p)
        fam = family_of(p)
        pts = np.array(mesh.GetPointsAttr().Get(0), dtype=np.float64)
        cnt = np.array(mesh.GetFaceVertexCountsAttr().Get(0), dtype=np.int64)
        idx = np.array(mesh.GetFaceVertexIndicesAttr().Get(0), dtype=np.int64)
        W = np.array(xc.GetLocalToWorldTransform(p), dtype=np.float64)
        pw = pts @ W[:3, :3] + W[3, :3]
        old_subsets = [UsdGeom.Subset(c) for c in p.GetChildren()
                       if c.IsA(UsdGeom.Subset) and UsdGeom.Subset(c).GetFamilyNameAttr().Get() == "materialBind"]
        if len(cnt) > 200:
            starts = np.concatenate([[0], np.cumsum(cnt)[:-1]])
            cent = np.add.reduceat(pw[idx], starts, axis=0) / cnt[:, None]
            t = reveal_times(cent, piv_w, alpha0, L, Ts)
            k = np.floor((t - Ts) / BIN).astype(int)
            with Usd.EditContext(st, ET):
                for s in old_subsets:            # the asset's own Black/Grey subsets: switch off (RTX ignores empty overrides)
                    s.GetPrim().SetActive(False)
                for kk in np.unique(k):
                    faces = np.nonzero(k == kk)[0]
                    sub = UsdGeom.Subset.Define(st, p.GetPath().AppendChild(f"Reveal_{kk:02d}"))
                    sub.CreateElementTypeAttr("face")
                    sub.CreateFamilyNameAttr("materialBind")
                    sub.CreateIndicesAttr(Vt.IntArray([int(i) for i in faces]))
                    UsdShade.MaterialBindingAPI.Apply(sub.GetPrim()).Bind(bin_mat(fam, int(kk)))
                    nsub += 1
                UsdShade.MaterialBindingAPI.Apply(p).Bind(bin_mat(fam, int(k.max())),
                                                         UsdShade.Tokens.weakerThanDescendants)
            tmax = max(tmax, float(t.max()))
        else:
            c = pw.mean(axis=0)[None, :]
            t = reveal_times(c, piv_w, alpha0, L, Ts)
            kk = int(np.floor((t[0] - Ts) / BIN))
            m = bin_mat(fam, kk)
            with Usd.EditContext(st, ET):
                UsdShade.MaterialBindingAPI.Apply(p).Bind(m)
                for s in old_subsets:
                    s.GetPrim().SetActive(False)
            tmax = max(tmax, float(t[0]))
    # whole record invisible until it appears
    keys(f"/Story/Records/{rec}/Spin", "visibility", VT.Token, [(0, "invisible"), (tapp, "inherited")])
    stats[rec] = {"appear": tapp, "sweep": Ts, "fully_solid": round(tmax + SOLIDIFY, 2),
                  "materials": len(mats), "subsets": nsub, "arm_len_cm": round(L)}

# ------------------------------------------------------------ 2. water curtains
tex_dir = os.path.join(ROOT, "layers", "water_tex")
os.makedirs(tex_dir, exist_ok=True)
tex_name = f"streaks_a{int(WATER_ALPHA * 100)}.png"   # new name when alpha changes, so the renderer reloads it
tex_path = os.path.join(tex_dir, tex_name)
try:
    from PIL import Image
    H, Wd = 512, 256
    rng = np.random.default_rng(7)
    img = np.zeros((H, Wd), np.float32)
    xs = np.arange(Wd)
    for _ in range(80):
        x0 = rng.uniform(0, Wd)
        sig = rng.uniform(0.7, 1.8)
        dx = (xs - x0 + Wd / 2) % Wd - Wd / 2
        prof = np.exp(-0.5 * (dx / sig) ** 2) * rng.uniform(0.35, 1.0)
        for _d in range(rng.integers(2, 6)):
            y0 = int(rng.integers(0, H))
            ln = int(rng.integers(25, 120))
            ys = (y0 + np.arange(ln)) % H
            fade = np.linspace(0.3, 1.0, ln)[:, None]       # drop head brighter
            img[ys] = np.maximum(img[ys], fade * prof[None, :])
    img = np.clip(img * 1.1, 0, 1)
    from PIL import ImageFilter
    img = np.asarray(Image.fromarray((img * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255.0
    img = np.clip(img * WATER_ALPHA * 1.4, 0, WATER_ALPHA)
    Image.fromarray((img * 255).astype(np.uint8)).convert("RGB").save(tex_path)
except Exception as e:
    print("[Step4] texture failed:", e)

water_mat = LOOKS + "/Water"
with Usd.EditContext(st, ET):
    m = UsdShade.Material.Define(st, water_mat)
    m.GetPrim().GetSpecializes().AddSpecialize(Sdf.Path(f"{LOOKS}/Record_A_Vinyl"))
sh = water_mat + "/Shader"
with Sdf.ChangeBlock():
    const(sh, "inputs:diffuse_color_constant", VT.Color3f, Gf.Vec3f(0.72, 0.86, 1.0))
    const(sh, "inputs:reflection_roughness_constant", VT.Float, 0.05)
    const(sh, "inputs:metallic_constant", VT.Float, 0.0)
    const(sh, "inputs:enable_opacity", VT.Bool, True)
    const(sh, "inputs:enable_opacity_texture", VT.Bool, True)
    a = spec_attr(sh, "inputs:opacity_texture", VT.Asset)
    a.default = Sdf.AssetPath("./water_tex/" + tex_name)
    a.SetInfo("colorSpace", "raw")
    const(sh, "inputs:opacity_mode", VT.Int, 1)
    const(sh, "inputs:opacity_constant", VT.Float, 1.0)
    const(sh, "inputs:opacity_threshold", VT.Float, 0.0)
    const(sh, "inputs:enable_emission", VT.Bool, True)
    const(sh, "inputs:emissive_color", VT.Color3f, Gf.Vec3f(0.65, 0.85, 1.0))
    a = spec_attr(sh, "inputs:emissive_mask_texture", VT.Asset)
    a.default = Sdf.AssetPath("./water_tex/" + tex_name)
    a.SetInfo("colorSpace", "raw")
    const(sh, "inputs:emissive_intensity", VT.Float, 200.0)
    keys(sh, "inputs:texture_translate", VT.Float2,
         [(0, Gf.Vec2f(0, 0)), (100, Gf.Vec2f(0, 100 * WATER_FALL))])

for name, piv in ARMS.items():
    M, Mi, head_w = arm_geom(piv)
    lo, hi = world_bbox(piv + "/Scale/Offset/Arm")
    head_l = Mi.Transform(head_w)
    top0 = Mi.Transform(Gf.Vec3d(head_w[0], hi[1], head_w[2]))[1] - 800     # near the tower
    top1 = head_l[1] - 500                                                   # at the head
    g = Mi.Transform(Gf.Vec3d(head_w[0], lo[1], head_w[2]))[1] - 300        # ground
    u = np.array([head_l[0], head_l[2]])
    L = float(np.linalg.norm(u))
    u /= L
    w = np.array([u[1], -u[0]])
    r0, r1, N = 0.12 * L, REACH_K * L, 48
    pts, uv, fvc, fvi = [], [], [], []
    hmax = max(top0, top1) - g
    for fan in (-FAN_DEG, 0.0, FAN_DEG):
        base_i = len(pts)
        for i in range(N + 1):
            s = r0 + (r1 - r0) * i / N
            if s <= L:
                yt = top0 + (top1 - top0) * s / L
            else:
                q = (s - L) / (r1 - L)
                yt = top1 - (top1 - g) * q * q
            yt = max(yt, g + 1.0)
            off = (yt - g) * math.tan(math.radians(fan))
            x, z = u * s
            bx, bz = np.array([x, z]) + w * off
            pts += [Gf.Vec3f(float(x), float(yt), float(z)), Gf.Vec3f(float(bx), float(g), float(bz))]
            us = WATER_TILES_U * i / N
            uv += [Gf.Vec2f(us, WATER_TILES_V * (yt - g) / hmax), Gf.Vec2f(us, 0.0)]
        for i in range(N):
            a0 = base_i + 2 * i
            fvc.append(4)
            fvi += [a0, a0 + 2, a0 + 3, a0 + 1]
    wpath = piv + "/Water"
    with Usd.EditContext(st, ET):
        x = UsdGeom.Xform.Define(st, wpath)
        mesh = UsdGeom.Mesh.Define(st, wpath + "/Curtain")
        mesh.CreatePointsAttr(Vt.Vec3fArray(pts))
        mesh.CreateFaceVertexCountsAttr(Vt.IntArray(fvc))
        mesh.CreateFaceVertexIndicesAttr(Vt.IntArray(fvi))
        mesh.CreateDoubleSidedAttr(True)
        mesh.CreateSubdivisionSchemeAttr("none")
        mesh.CreateExtentAttr(UsdGeom.PointBased.ComputeExtent(Vt.Vec3fArray(pts)))
        UsdGeom.PrimvarsAPI(mesh).CreatePrimvar("st", VT.TexCoord2fArray, UsdGeom.Tokens.vertex).Set(Vt.Vec2fArray(uv))
        UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(UsdShade.Material(st.GetPrimAtPath(water_mat)))
    t_on = TIMING["arm_start_override"].get(name, TIMING["arm_start"])
    keys(wpath, "visibility", VT.Token, [(0, "invisible"), (t_on, "inherited")])

lyr.Save()
TIMING["spin_start"] = {r: round(max(stats[r]["fully_solid"] + SPIN_GAP, TIMING["sweep_start"][r] + 6.0), 2) for r in RECORDS}
with open(os.path.join(ROOT, "data", "story_timing.json"), "w", encoding="utf-8") as f:
    json.dump(TIMING, f, indent=2)
print("[Step4] done", json.dumps(stats))
result = stats
