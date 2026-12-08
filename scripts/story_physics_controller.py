# -*- coding: utf-8 -*-
r"""
故事物理控制器：依照時間軸，告訴 PhysX 什麼時候做什麼

每次打開 Omniverse 後執行一次（Script Editor 貼這一行）：
  exec(open(r"C:\Projects\Nvidia\AZ_Records\DigitalWorld\scripts\story_physics_controller.py", encoding="utf-8").read())
之後按 Play 就會照劇本動；按 Stop 會自動還原。重跑這行會取代舊的控制器，不會重複。

物理本身（剛體、關節、馬達、重力、碰撞、彈性）都寫在 layers/story_physics.usd，
這個控制器只在對的時間改「馬達目標」和「開關」，所有運動都是 PhysX 算出來的：
  22 s 起   四支灌溉臂：關節馬達追蹤左右擺動的目標角度（臂有質量，所以會有延遲和慣性）
  40/44/48 s  唱片 A / B / C：關節馬達開始加速旋轉
  24-28 s   金唱片：在飛碟下方由小變大、由透明變實體（layer 動畫）
  46 s      金唱片：從飛碟下方「放手」（kinematic → dynamic），受重力掉落、在地面碰撞彈跳
  52 s      金唱片落定後：啟用旋轉關節，開始轉
所有改動寫在 session layer（不會存進檔案）。
"""
import asyncio, builtins, math
import omni.kit.app
import carb
import omni.physx, omni.timeline, omni.usd
from pxr import Sdf, Usd

# ================================================================ 劇本參數（可以改）
ARM_START = 22.0       # 灌溉臂開始擺動（秒）
ARM_START_OVERRIDE = {"Gold": 38.0}   # 金唱片那支：等外星人跳上塔頂之後才開始擺
ARM_RAMP = 3.0         # 幾秒內擺幅從 0 長到最大
ARM_AMP_DEG = 25.0     # 左右各擺幾度
ARM_PERIOD = 6.0       # 擺一個來回幾秒
ARM_PHASE = {"Record_A": 0.0, "Record_B": 0.9, "Record_C": 1.8, "Gold": 2.7}   # 錯開，比較自然
RECORD_SPIN_START = {"Record_A": 40.0, "Record_B": 44.0, "Record_C": 48.0}
RECORD_SPEED = 30.0    # 度/秒
GOLD_DROP = 46.0
GOLD_SPIN_START = 52.0   # 落地彈跳停穩之後
GOLD_SPEED = 20.0

# Step 4: big sweep over each record while it is revealed (times written by step4_record_reveal.py)
import json, os
_tf = r"C:\Projects\Nvidia\AZ_Records\DigitalWorld\data\story_timing.json"
TIMING = json.load(open(_tf, encoding="utf-8")) if os.path.exists(_tf) else {}
SWEEP_START = TIMING.get("sweep_start", {})
SWEEP_DUR = TIMING.get("sweep_dur", 4.0)
SWEEP_AMP = TIMING.get("sweep_amp", 85.0)
SWEEP_BLEND = TIMING.get("sweep_blend", 1.5)
RECORD_SPIN_START.update(TIMING.get("spin_start", {}))   # records start spinning once fully solid

# ================================================================

J = "/Story/Physics/Joints/"
ARM_DRV = "drive:angular:physics:targetPosition"
VEL_DRV = "drive:angular:physics:targetVelocity"
GOLD_BODY = "/Story/Physics/GoldBody"

st = omni.usd.get_context().get_stage()
sess = st.GetSessionLayer()
tl = omni.timeline.get_timeline_interface()
written = set()
state = {"dropped": False, "gold_spin": False}

def put(path, attr, value):
    prim = st.GetPrimAtPath(path)
    a = prim.GetAttribute(attr) if prim else None
    if not a:
        return
    with Usd.EditContext(st, sess):
        a.Set(value)
    written.add((path, attr))

def smooth01(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)

def arm_target(name, ph, t):
    t0 = ARM_START_OVERRIDE.get(name, ARM_START)
    amp = ARM_AMP_DEG * smooth01((t - t0) / ARM_RAMP)
    sway = amp * math.sin(2 * math.pi * (t - t0) / ARM_PERIOD + ph) if t > t0 else 0.0
    ts = SWEEP_START.get(name)
    if ts is None:
        return sway
    if t < ts:
        w = smooth01((t - (ts - SWEEP_BLEND)) / SWEEP_BLEND)
    elif t < ts + SWEEP_DUR:
        w = 1.0
    else:
        w = 1.0 - smooth01((t - ts - SWEEP_DUR) / SWEEP_BLEND)
    sweep = -SWEEP_AMP + 2 * SWEEP_AMP * smooth01((t - ts) / SWEEP_DUR)
    return (1 - w) * sway + w * sweep

def on_step(dt):
    t = tl.get_current_time()
    for name, ph in ARM_PHASE.items():
        put(J + "Arm_" + name, ARM_DRV, float(arm_target(name, ph, t)))
    for name, t0 in RECORD_SPIN_START.items():
        put(J + "Spin_" + name, VEL_DRV, float(RECORD_SPEED * smooth01((t - t0) / 2.0)))
    if t >= GOLD_DROP and not state["dropped"]:
        put(GOLD_BODY, "physics:kinematicEnabled", False)
        state["dropped"] = True
    if t >= GOLD_SPIN_START and not state["gold_spin"]:
        put(J + "Spin_Gold", "physics:jointEnabled", True)
        state["gold_spin"] = True
    if state["gold_spin"]:
        put(J + "Spin_Gold", VEL_DRV, float(GOLD_SPEED * smooth01((t - GOLD_SPIN_START) / 3.0)))

def reset():
    # remove everything we (or PhysX) wrote into the session layer under /Story
    spec = sess.GetPrimAtPath("/Story")
    if spec:
        with Sdf.ChangeBlock():
            del sess.rootPrims["Story"]
    written.clear()
    state["dropped"] = False
    state["gold_spin"] = False

async def _after_stop():
    app = omni.kit.app.get_app()
    for _ in range(3):
        await app.next_update_async()       # let PhysX finish restoring
    reset()
    st.SetEditTarget(state.get("prev_target") or Usd.EditTarget(st.GetRootLayer()))   # back to whatever you were editing

def on_timeline(e):
    # PhysX writes simulation results into the current edit target; keep them out of the saved file
    if e.type == int(omni.timeline.TimelineEventType.PLAY):
        if tl.get_current_time() < 0.1:
            reset()
        cur = st.GetEditTarget()
        if cur.GetLayer() != sess:
            state["prev_target"] = cur
        st.SetEditTarget(Usd.EditTarget(sess))
        music_play()
    elif e.type == int(omni.timeline.TimelineEventType.PAUSE):
        music_stop()
    elif e.type == int(omni.timeline.TimelineEventType.STOP):
        music_stop()
        asyncio.ensure_future(_after_stop())


# ---------------------------------------------------------------- music preview (Play in the viewport)
# Omniverse does not play the USD sound prim on its own, so play the 80 s music file in sync with the timeline.
MUSIC_FILE = r"C:\Projects\Nvidia\AZ_Records\DigitalWorld\assets\Song\AZ_Records_music_80s.wav"
music = {"player": None, "playing": False}
try:
    omni.kit.app.get_app().get_extension_manager().set_extension_enabled_immediate("omni.audioplayer", True)
    import omni.audioplayer
    music["player"] = omni.audioplayer.create_audio_player()
except Exception as _e:
    print("[Story Physics] music preview unavailable:", _e)

def music_play():
    p = music["player"]
    if p:
        p.play_sound(MUSIC_FILE, float(tl.get_current_time()))
        music["playing"] = True

def music_stop():
    p = music["player"]
    if p and music["playing"]:
        p.stop_sound()
        music["playing"] = False

# replace any previous controller (unsubscribe AND empty its list so no stale copy keeps running)
old_stop = getattr(builtins, "_story_music_stop", None)
if old_stop:
    try:
        old_stop()
    except Exception:
        pass
builtins._story_music_stop = music_stop
old = getattr(builtins, "_story_physics_subs", None)
if isinstance(old, list):
    for s_ in old:
        try:
            s_.unsubscribe()
        except Exception:
            pass
    old.clear()
reset()
subs = [
    omni.physx.get_physx_interface().subscribe_physics_step_events(on_step),
    tl.get_timeline_event_stream().create_subscription_to_pop(on_timeline),
]
builtins._story_physics_subs = subs

if not st.GetPrimAtPath("/Story/Physics/PhysicsScene"):
    print("[Story Physics] WARNING: story_physics.usd not loaded - run load_story_layers.py first")
# 金唱片「由透明變實體」需要 RTX 的半透明裁切
carb.settings.get_settings().set("/rtx/raytracing/fractionalCutoutOpacity", True)
print("[Story Physics] controller ready - press Play from frame 0.")
