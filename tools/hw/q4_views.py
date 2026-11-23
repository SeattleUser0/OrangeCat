# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Kerem Kilic (Ellic Studio)
"""(Round 32, BUILD.md 7.37, the owner's decision on Q4 case (a)) What the owner gets after the upgrade from 0.15.0 Standard: every project,
user preset, pool phrase and scene the unit holds, loaded over the editor and read as the editor decodes it (the derived view), rendered and
captured from the AUDIO4c; and every stored-record byte difference listed with its explanation from a table of known causes. Used by
tools/hw/q4_install.py case a; host-checked by tools/hw/qual_selfcheck.py (q4a_checks) on tools/hw/editor_mock.py.

  views(u, cap, tag, render=True)          -> the derived views (and renders) of everything the unit holds
  repeatability(u, cap, views)             -> the capture chain's spread per kind and metric (before the Nightly), the tolerance from it
  compare_views(before, after, tol, explained_phrases) -> {differences, normalised, new_fields, renders, ok}
  diff_backups(before.json, after.json, ids) -> every differing byte range with its cause (or unexplained), ok

Only editor commands both firmwares have are sent (BOTH_FIRMWARES in qual_selfcheck.py), each a read, except PROJECT op 0 (a load: the music
loaded is replaced, nothing saved), PATTERN op 1 (a bank selected, put back), library op 4 (a preset loaded onto track 1; the project loaded
again after it), and the transport on the PC's clock (fm1hw.Unit.play) for a render. The autosave writes only after 5 s without a USB packet
(ui_input.c AUTOSAVE_MS, autosave_poll: `r != rx` restarts it) and only music that differs from its slot (project.c:1042-1045): no step here
leaves the music changed and the link quiet that long.
"""
import json
import os
import time

import numpy as np

import unit_objects as UO
from fm1hw import r14

NBANK = 8
BANK_PARAMS = ("LEN", "DIV", "SWG", "SWING", "GATE")      # (EDITOR_PROTOCOL.md "Pattern banks": each bank has LEN/DIV/SWING/GATE)
STEP_COMMON = 12                                          # STEP_GET's bytes both firmwares send (n, notes 4, time, flags, vel, hit, acc, bits, chance);
                                                          # the Nightly's three feel bytes after them have no counterpart (unit_objects.step_same)
GLOBALS_FIRMWARE_SET = {"SLOT": "core.h:342; project.c:926 and :1559 (song.g[G_SLOT] = project_free_slot() + 1), :1157 (a load keeps SLOT, LOAD, SAVE)",
                        "LOAD": "core.h:342; project.c:1157 (a load keeps it), :955 (left out of the music's hash)",
                        "SAVE": "core.h:342; project.c:1157 (a load keeps it), :955 (left out of the music's hash)",
                        "BOOT": "core.h:342 (G_BOOT: a device setting, settings_boot, not song.g); project.c:955 (left out of the music's hash)"}
DUB_IDS = (104, 105, 106, 107, 111, 112, 113, 45, 46, 47)  # FDBK SEND FILTER ECHO TIML TIMR SPRNG SPEED MODE TAPE (dub_fields.h:6-12, :19-28)
DUB_SRC = "dub_fields.h:101-135 dub_convert_old through project.c:415-428 proj_dub_fix (MODE under 64: the layout from before), project.c:510"

RENDER_BPM = 120
RENDER_BARS = 4
RENDER_TAIL_S = 1.5
NOTE, NOTE_VEL, NOTE_HELD_S, NOTE_TAIL_S = 60, 100, 1.5, 1.0
REPEATS = 3
TOL_FLOOR = {"level_db": 0.2, "spectral_db": 0.3, "envelope_db": 0.5}   # (capture.py TOL_DB's known-good pair: 0.34 dB)
SPREAD_MAX = {"level_db": 1.0, "spectral_db": 1.5, "envelope_db": 3.0}  # a chain that repeats worse than this is not fit to judge
OVER_IDLE_DB = 10.0
ALIGN_MS = 300
pause = time.sleep                                        # (the waits after a load; the host check passes none)


# ------------------------------------------------------------------------------------------------ the DUB conversion (dub_fields.h:101-135)
_DIV = np.array([0.125, 1.0 / 6.0, 0.25, 1.0 / 3.0, 0.375, 0.5, 2.0 / 3.0, 0.75, 1.0, 4.0 / 3.0, 1.5, 2.0, 3.0, 4.0], dtype=np.float32)
_H1 = np.array([1.0, 1.0, 1.0, 1.0, 0.75, 1.0], dtype=np.float32)
_H2 = np.array([3.0, 1.0, 1.5, 2.0, 1.0, 2.0], dtype=np.float32)
_SYNC = np.array([0.125, 0.1875, 0.083333, 0.25, 0.375, 0.166667, 0.5, 0.75, 0.333333, 1.0, 1.5, 0.666667, 2.0, 3.0, 1.333333, 4.0, 6.0, 2.666667],
                 dtype=np.float32)


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def dub_t_val(idx):
    return (_clamp(idx, 0, 17) * 128 + 64) // 18


def dub_convert_old(p):
    """dub_convert_old (dub_fields.h:101-135) on {id: value}: the layout from before (LEN 45, PTRN 46, SPRP 47, TONE 106, SPACE 107) -> today's"""
    q = dict(p)
    ln, ptrn, sprp = _clamp(p[45], 0, 6), _clamp(p[46], 0, 5), _clamp(p[47], 0, 2)
    space, tone = _clamp(p[107], 0, 127), _clamp(p[106], 0, 127)
    d = _DIV[(space if space < 64 else 63) * 14 // 64]
    ta, tb = np.float32(d * _H1[ptrn]), np.float32(d * _H2[ptrn])
    da = db = np.float32(1e9)
    ia = ib = 0
    for i in range(18):
        xa, xb = abs(np.float32(_SYNC[i] - ta)), abs(np.float32(_SYNC[i] - tb))
        if xa < da:
            da, ia = xa, i
        if xb < db:
            db, ib = xb, i
    if not p[104] and not p[105] and not tone and not space:
        q[104], q[105], tone, ia, ib = 55, 127, 60, 7, 9
    q[107] = 100 if ln else 0
    q[106] = tone
    q[111], q[112] = dub_t_val(ia), dub_t_val(ib)
    q[113] = (space - 64) * 2 if sprp and space >= 64 else 0
    q[45] = 64                                            # DUB_SPD_MID
    q[46] = 64 | 1                                        # DUB_MODE_MARK | SYNC
    q[47] = 6 * 12 - 64                                   # DRIVE 6, WOW 0
    return q


def dub_explained(before, after):
    """{id: value} of the ten before and after -> True when after is exactly the conversion of a before of the layout from before"""
    return before[46] < 64 and dub_convert_old(before) == after


# ------------------------------------------------------------------------------------------------ reads
def desc_full(u, scope, pid):
    r = u.req(5, [scope, pid], timeout=2.0)
    return bytes(r[9:]).split(b"\0")[0].decode("latin-1"), r14(r[3:5]), r14(r[5:7]), r14(r[7:9])


def globals_view(u):
    cache = u.__dict__.setdefault("_q4_gdesc", {}).setdefault(u.info()["version"], {})
    out = []
    for g in range(u.info()["g_count"]):
        if g not in cache:
            cache[g] = desc_full(u, 1, g)
        out.append({"id": g, "label": cache[g][0], "value": u.get_global(g), "def": cache[g][3]})
    return out


def track_params(u, t, engine):
    """every track parameter of track t (selected first: DESC 0 answers for the selected track's engine): id, label, value, the DESC default"""
    u.req(27, [t], timeout=2.0)
    cache = u.__dict__.setdefault("_q4_tdesc", {}).setdefault(u.info()["version"], {})
    out = []
    for p in range(u.info()["p_count"]):
        if (engine, p) not in cache:
            cache[(engine, p)] = desc_full(u, 0, p)
        lab, lo, hi, d = cache[(engine, p)]
        out.append({"id": p, "label": lab, "value": r14(u.req(31, [t, p], timeout=2.0)[2:4]), "def": d})
    return out


def bank_pids(u, ntrk):
    """which pool phrase each bank of the music loaded holds: object 84 (BACKUP_LIST, then BACKUP_GET: reads) after the lists -> [[pid + 1]]"""
    objs = UO.backup_list(u, arr=True)
    if 84 not in objs or not objs[84][0]:
        return None
    b = UO.get_object(u, 84, objs[84][0])
    n = len(b) - ntrk * NBANK
    return [list(b[n + NBANK * k:n + NBANK * (k + 1)]) for k in range(ntrk)]


def decode_lists(raw, ntrk):
    L = UO.lists_layout(ntrk)
    f = {k: list(raw[o:o + n]) for k, (o, n) in L.items() if k != "_size"}
    chains = {}
    for c in range(UO.NCHAIN):
        ent = [(f["chain"][2 * (UO.NENT * c + e)], f["chain"][2 * (UO.NENT * c + e) + 1] + 1) for e in range(UO.NENT)]
        if any(p for p, _ in ent):
            chains[str(c + 1)] = [[e + 1, p, r] for e, (p, r) in enumerate(ent) if p]
    song = {str(r + 1): f["song"][ntrk * r:ntrk * (r + 1)] for r in range(UO.NROW) if any(f["song"][ntrk * r:ntrk * (r + 1)])}
    scenes = {}
    for s in range(UO.NSCENE):
        row = [{"track": k + 1, "chain": f["scene"][2 * (ntrk * s + k)], "step": (f["scene"][2 * (ntrk * s + k) + 1] & 127) + 1,
                "mute": f["scene"][2 * (ntrk * s + k) + 1] >> 7} for k in range(ntrk)]
        if (f["scene_used"][0] >> s) & 1 or any(x["chain"] for x in row):
            scenes[str(s + 1)] = {"used": (f["scene_used"][0] >> s) & 1, "tracks": row}
    return {"chains": chains, "song": song, "scenes": scenes, "tchain": f["tchain"], "cur": f["cur"], "row": f["row"], "mode": f["mode"][0],
            "launch": f["launch"][0], "groove": f["groove"], "gamt": f["gamt"]}


def music_view(u):
    """the music loaded as the editor reads it: globals, tracks (mix, every parameter), each bank (its LEN/DIV/SWG/GATE, its 64 steps, its phrase),
    the lists decoded, the pool (ARRANGE INFO)"""
    i = u.info()
    ai = UO.arrange_info(u)
    ntrk, nstep = ai["ntrk"], i["nstep"]
    sel, trs = u.tracks()
    v = {"version": i["version"], "p_count": i["p_count"], "p_e0": i["p_e0"], "globals": globals_view(u), "tracks": []}
    for t, tr in enumerate(trs[:ntrk]):
        params = track_params(u, t, tr["engine"])
        ids = {x["label"]: x["id"] for x in params if x["label"] in BANK_PARAMS}
        q = u.req(73, [t, 0], timeout=2.0)
        active = q[3]
        banks = []
        for b in range(NBANK):
            r = u.req(73, [t, 1, b], timeout=2.0)
            if r[2] or r[3] != b:
                raise UO.Refused(f"q4_views: track {t + 1}: bank {b + 1} not selected ({r[:4]})")
            bp = {lab: r14(u.req(31, [t, p], timeout=2.0)[2:4]) for lab, p in ids.items()}
            banks.append({"bank": b + 1, "params": bp, "steps": [u.req(30, [t, s], timeout=2.0)[2:] for s in range(nstep)]})
        r = u.req(73, [t, 1, active], timeout=2.0)
        if r[3] != active:
            raise UO.Refused(f"q4_views: track {t + 1}: bank {active + 1} not selected back ({r[:4]})")
        v["tracks"].append({k: tr[k] for k in ("engine", "preset", "level", "mute")} | {"params": params, "active": active + 1, "banks": banks})
    u.req(27, [sel], timeout=2.0)
    v["selected"] = sel + 1
    v["lists"] = decode_lists(UO.lists_get(u, ai["size"]), ntrk)
    v["pool"] = {str(p["id"] + 1): {"flags": p["flags"], "len": p["len"], "crc": p["crc"]} for p in ai["phrases"] if p["flags"] & 1}
    pids = bank_pids(u, ntrk)
    for t, tv in enumerate(v["tracks"]):
        for b in tv["banks"]:
            b["phrase"] = pids[t][b["bank"] - 1] if pids else None
    return v


def load_project(u, slot):
    r = u.req(9, [0, slot], timeout=12.0)
    if r[:3] != [0, slot, 1]:
        raise UO.Refused(f"q4_views: PROJECT load of slot {slot + 1}: {r[:3]}")
    pause(1.5)


def preset_get(u, k, p_count):
    """library Get decoded: used, engine, name, P_COUNT values (by index), the native kind and its bytes"""
    g = UO.lib_get(u, k)
    z = g.index(0, 2)
    o = z + 1
    vals = [r14(g[o + 2 * j:o + 2 * j + 2]) for j in range(p_count)]
    o += 2 * p_count + 32
    kind = g[o] if o < len(g) else None
    native = g[o + 1:] if kind else []
    return {"used": g[0], "engine": g[1], "name": bytes(g[2:z]).decode("latin-1"), "values": vals, "kind": kind, "native": native}


def presets_used(u):
    used, old = UO.lib_used(u, old=False), UO.lib_used(u, old=True)
    return used, sorted(set(old) - set(used))


# ------------------------------------------------------------------------------------------------ the renders
class Capture:
    """the AUDIO4c (capture.py Recorder): a project from step 0 on the PC's clock, a preset as one held note; each render kept as a WAV in
    OUT/renders. The USB capture reads digital zero on this bench (BUILD.md 7.37, Q3): the AUDIO4c only"""
    source = "audio4c"

    def __init__(self, out):
        self.dir = os.path.join(out, "renders")
        os.makedirs(self.dir, exist_ok=True)

    def present(self):
        import fm1hw
        return "audio4c" in fm1hw.audio_sources()

    def _rec(self, tag):
        import capture
        return capture.Recorder(os.path.join(self.dir, f"{tag}-raw.wav"), self.source).start()

    def project(self, u, tag):
        r = self._rec(tag)
        time.sleep(0.2)
        u.play(RENDER_BARS * 4 * 60.0 / RENDER_BPM, bpm=RENDER_BPM)
        time.sleep(RENDER_TAIL_S)
        return r.stop()

    def note(self, u, tag, channel=0):
        import mido
        r = self._rec(tag)
        time.sleep(0.2)
        u.send(mido.Message("note_on", note=NOTE, velocity=NOTE_VEL, channel=channel))
        time.sleep(NOTE_HELD_S)
        u.send(mido.Message("note_off", note=NOTE, channel=channel))
        time.sleep(NOTE_TAIL_S)
        for ch in range(16):
            u.send(mido.Message("control_change", channel=ch, control=123, value=0))
        return r.stop()

    def idle(self, u, tag, seconds=2.0):
        r = self._rec(tag)
        time.sleep(seconds)
        return r.stop()


def save_render(cap, tag, xr):
    import capture
    x, rate = xr
    path = os.path.join(cap.dir, f"{tag}.wav")
    capture.write_wav(path, np.asarray(x, dtype=float).reshape(len(x), -1), rate)
    m = mono(x)
    return {"file": path, "rate": rate, "seconds": round(len(m) / rate, 3), "rms_dbfs": rms_db(m)}


def load_render(rec):
    import capture
    x, rate = capture.read_wav(rec["file"])
    return mono(x), rate


def mono(x):
    x = np.asarray(x, dtype=float)
    return x.mean(axis=1) if x.ndim > 1 else x


def rms_db(m):
    return round(float(10 * np.log10(max(float(np.mean(np.asarray(m) ** 2)) if len(m) else 0.0, 1e-18))), 2)


def _env(m, rate, ms):
    hop = max(1, int(rate * ms / 1000))
    n = len(m) // hop
    return 10 * np.log10(np.maximum((m[:n * hop] ** 2).reshape(n, hop).mean(axis=1), 1e-18))


def _spec(m, rate, n=8192):
    if len(m) < n:
        n = 1 << max(8, int(np.log2(max(len(m), 256))))
    w = np.hanning(n)
    frames = [m[i:i + n] * w for i in range(0, len(m) - n + 1, n // 2)] or [np.pad(m, (0, n - len(m)))[:n] * w]
    mag = np.mean([np.abs(np.fft.rfft(f)) for f in frames], axis=0)
    return np.fft.rfftfreq(n, 1 / rate), 20 * np.log10(np.maximum(mag / max(mag.max(), 1e-18), 1e-9))


def render_distance(a, b, rate, floor_db):
    """two renders (mono, one rate) -> level, spectral and envelope distances (dB) after aligning them by their 1 ms envelopes (within ALIGN_MS)"""
    ea, eb = _env(a, rate, 1.0), _env(b, rate, 1.0)

    def onset(e):                                         # (the first 1 ms frame 30 dB under its peak and 10 dB over the floor: the first note)
        th = max(e.max() - 30.0, floor_db + 10.0)
        k = np.flatnonzero(e > th)
        return int(k[0]) if len(k) else 0
    lag = int(_clamp(onset(ea) - onset(eb), -ALIGN_MS, ALIGN_MS))
    best = None
    s0 = int(lag * rate / 1000)                            # (refined to the sample: the 1 ms envelopes of the shifted signals, within one hop)
    hop = max(1, int(rate / 1000))
    win = np.ones(hop) / hop
    sa, sb = np.convolve(a * a, win, mode="same"), np.convolve(b * b, win, mode="same")
    best_s, best_c = s0, None
    for k in range(s0 - hop, s0 + hop + 1):
        x, y = (sa[k:], sb) if k >= 0 else (sa, sb[-k:])
        n = min(len(x), len(y))
        c = float(np.dot(x[:n], y[:n]))
        if best_c is None or c > best_c:
            best_s, best_c = k, c
    lag = round(best_s * 1000 / rate, 3)
    s = abs(best_s)
    a2, b2 = (a[s:], b) if best_s >= 0 else (a, b[s:])
    n = min(len(a2), len(b2))
    a2, b2 = a2[:n], b2[:n]
    level = abs(rms_db(a2) - rms_db(b2))
    f, A = _spec(a2, rate)
    _, B = _spec(b2, rate)
    sel = (f >= 60) & (f <= 12000) & ((A > -40) | (B > -40))
    spectral = float(np.sqrt(np.mean((A[sel] - B[sel]) ** 2))) if sel.any() else 0.0
    ea, eb = np.maximum(_env(a2, rate, 10.0), floor_db), np.maximum(_env(b2, rate, 10.0), floor_db)
    on = (ea > floor_db + 10) | (eb > floor_db + 10)
    env = float(np.sqrt(np.mean((ea[on] - eb[on]) ** 2))) if on.any() else 0.0
    return {"level_db": round(level, 3), "spectral_db": round(spectral, 3), "envelope_db": round(env, 3), "lag_ms": lag}


# ------------------------------------------------------------------------------------------------ the views
def views(u, cap, tag, render=True, log=lambda o: None, music_first=False):
    """every non-empty project slot, user preset and pool phrase, each used scene, and the music loaded: their derived views and (render) renders.
    music_first: the music loaded is read before anything is loaded (after the Nightly: what it booted with); else last, after the presets'
    project is loaded back (before the Nightly: what the Nightly boots with)"""
    UO.stopped(u, "q4_views")
    i = u.info()
    out = {"tag": tag, "version": i["version"], "projects": {}, "presets": {}, "presets_old": [], "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    if music_first:
        out["music"] = music_view(u)
    if render:
        out["idle"] = save_render(cap, f"{tag}-idle", cap.idle(u, f"{tag}-idle"))
    slots = [s for s in range(4) if UO.project_used(u, s)]
    for s in slots:
        load_project(u, s)
        v = music_view(u)
        if render:
            v["render"] = save_render(cap, f"{tag}-project-{s + 1}", cap.project(u, f"{tag}-project-{s + 1}"))
        out["projects"][str(s + 1)] = v
        log({"q4_view": tag, "project": s + 1, "render_rms_dbfs": (v.get("render") or {}).get("rms_dbfs")})
    used, old = presets_used(u)
    out["presets_old"] = old
    out["preset_base"] = slots[0] + 1 if slots else None
    if used and not slots:
        out["presets_not_judgeable"] = "no saved project to load the presets over (a preset's Load on music with no slot would be autosaved to a free slot)"
    elif used:
        load_project(u, slots[0])
        for k in used:
            out["presets"][str(k + 1)] = preset_view(u, cap, tag, k, render)
            load_project(u, slots[0])
            log({"q4_view": tag, "preset": k + 1, "name": out["presets"][str(k + 1)]["get"]["name"]})
    if not music_first:
        out["music"] = music_view(u)
    phrases = {}
    for s, v in out["projects"].items():
        for t, tv in enumerate(v["tracks"]):
            for b in tv["banks"]:
                if b.get("phrase"):
                    phrases.setdefault(str(b["phrase"]), {"held_by": [], "len": b["params"].get("LEN"), "steps": b["steps"]})["held_by"].append(f"slot {s} track {t + 1} bank {b['bank']}")
    pool = (out.get("music") or {}).get("pool", {})
    out["phrases"] = {pid: {"pool": pool.get(pid), "decoded": phrases.get(pid)} for pid in sorted(set(pool) | set(phrases), key=int)}
    out["scenes"] = {}
    for s, v in out["projects"].items():
        L = v["lists"]
        for k, sc in L["scenes"].items():
            named = {str(x["chain"]): L["chains"].get(str(x["chain"])) for x in sc["tracks"] if x["chain"]}
            out["scenes"][f"{s}:{k}"] = {"scene": sc, "chains": named,
                                         "phrases": sorted({str(p) for ch in named.values() if ch for _, p, _ in ch}, key=int)}
    return out


def preset_view(u, cap, tag, k, render):
    p_count = u.info()["p_count"]
    g = preset_get(u, k, p_count)
    r = u.req(80, [4, k & 127, k >> 7, 0], timeout=5.0)
    if r[3]:
        raise UO.Refused(f"q4_views: library Load of slot {k + 1} onto track 1: rc {r[3]}")
    pause(0.3)
    sel, trs = u.tracks()
    params = track_params(u, 0, trs[0]["engine"])
    g["by_label"] = [{"id": j, "label": params[j]["label"] if j < len(params) else "", "value": v} for j, v in enumerate(g["values"])]
    v = {"get": g, "track1": {k2: trs[0][k2] for k2 in ("engine", "preset", "level", "mute")} | {"params": params}, "p_e0": u.info()["p_e0"]}
    if render:
        v["render"] = save_render(cap, f"{tag}-preset-{k + 1}", cap.note(u, f"{tag}-preset-{k + 1}", channel=0))
    return v


def repeatability(u, cap, v, log=lambda o: None):
    """(before the Nightly) the first project's and the first preset's renders REPEATS more times, then the presets' project loaded back -> per
    kind: the renders, the spread per metric (the largest pairwise distance), the tolerance (max(TOL_FLOOR, 2 x spread)), fit or not and why"""
    floor = v["idle"]["rms_dbfs"] + 3.0
    out = {"idle_rms_dbfs": v["idle"]["rms_dbfs"], "floor_db": floor, "kinds": {}}
    subjects = []
    if v["projects"]:
        subjects.append(("project", next(iter(v["projects"]))))
    if v["presets"]:
        subjects.append(("preset", next(iter(v["presets"]))))
    for kind, key in subjects:
        recs = [(v["projects"] if kind == "project" else v["presets"])[key]["render"]]
        for n in range(REPEATS):
            t = f"{v['tag']}-repeat-{kind}-{key}-{n + 1}"
            if kind == "project":
                load_project(u, int(key) - 1)
                recs.append(save_render(cap, t, cap.project(u, t)))
            else:
                load_project(u, v["preset_base"] - 1)
                r = u.req(80, [4, (int(key) - 1) & 127, (int(key) - 1) >> 7, 0], timeout=5.0)
                if r[3]:
                    raise UO.Refused(f"q4_views: library Load of slot {key}: rc {r[3]}")
                pause(0.3)
                recs.append(save_render(cap, t, cap.note(u, t, channel=0)))
        xs = [load_render(r) for r in recs]
        pairs = [render_distance(xs[a][0], xs[b][0], xs[a][1], floor) for a in range(len(xs)) for b in range(a + 1, len(xs))]
        spread = {m: max(p[m] for p in pairs) for m in TOL_FLOOR}
        tol = {m: round(max(TOL_FLOOR[m], 2 * spread[m]), 3) for m in TOL_FLOOR}
        why = [f"{m} spread {spread[m]} dB over {SPREAD_MAX[m]}" for m in TOL_FLOOR if spread[m] > SPREAD_MAX[m]]
        if kind == "project" and recs[0]["rms_dbfs"] < v["idle"]["rms_dbfs"] + OVER_IDLE_DB:
            why.append(f"the project render ({recs[0]['rms_dbfs']} dBFS) is not {OVER_IDLE_DB} dB over the idle unit ({v['idle']['rms_dbfs']} dBFS)")
        out["kinds"][kind] = {"subject": key, "renders": recs, "pairs": pairs, "spread": spread, "tol": tol, "fit": not why, "why": why}
        log({"q4_repeatability": kind, "spread": spread, "tol": tol, "fit": not why})
    if v.get("preset_base"):
        load_project(u, v["preset_base"] - 1)
    return out


# ------------------------------------------------------------------------------------------------ the comparison
def keyed(params, p_e0, dub=True):
    """parameters -> {key: entry}: (track parameters) the DUB ten by id; else the label when it is non-empty and once; else id:N under P_E0,
    eng:N from it"""
    labs = [x["label"] for x in params]
    out = {}
    for x in params:
        if dub and x["id"] in DUB_IDS and x["id"] < p_e0:
            k = f"dub:{x['id']}"
        elif x["label"] and labs.count(x["label"]) == 1:
            k = x["label"]
        else:
            k = f"id:{x['id']}" if x["id"] < p_e0 else f"eng:{x['id'] - p_e0}"
        out[k] = x
    return out


class Cmp:
    def __init__(self):
        self.differences, self.normalised, self.new_fields = [], [], []

    def diff(self, where, b, a):
        self.differences.append(f"{where}: {b!r} -> {a!r}")

    def params(self, where, pb, pa, e0b, e0a, skip=(), dub=True):
        B, A = keyed(pb, e0b, dub), keyed(pa, e0a, dub)
        db = {int(k[4:]): x["value"] for k, x in B.items() if k.startswith("dub:")}
        da = {int(k[4:]): x["value"] for k, x in A.items() if k.startswith("dub:")}
        if db != da or len(db) != len(da):
            if len(db) == len(da) == len(DUB_IDS) and dub_explained(db, da):
                self.normalised.append({"where": where, "field": "DUB's ten ids (the conversion of the layout from before)", "before": db, "after": da, "source": DUB_SRC})
            else:
                self.diff(f"{where} DUB fields", db, da)
        for k in sorted(set(B) | set(A)):
            if k.startswith("dub:") or k in skip:
                continue
            x, y = B.get(k), A.get(k)
            if x and y:
                if x["value"] != y["value"]:
                    self.diff(f"{where} {k}", x["value"], y["value"])
            else:
                z = y or x
                side = "the Nightly" if y else "0.15.0"
                if z.get("def") is not None and z["value"] != z["def"]:
                    self.diff(f"{where} {k} (only on {side}): not at its DESC default {z['def']}", None, z["value"])
                else:
                    self.new_fields.append(f"{where} {k}: only on {side}, at its default {z['value']}")

    def music(self, where, b, a, explained_phrases):
        for k in GLOBALS_FIRMWARE_SET:
            gb = next((x["value"] for x in b["globals"] if x["label"] == k), None)
            ga = next((x["value"] for x in a["globals"] if x["label"] == k), None)
            if gb != ga:
                self.normalised.append({"where": where, "field": f"global {k}", "before": gb, "after": ga, "source": GLOBALS_FIRMWARE_SET[k]})
        gb = [x for x in b["globals"] if x["label"] not in GLOBALS_FIRMWARE_SET]
        ga = [x for x in a["globals"] if x["label"] not in GLOBALS_FIRMWARE_SET]
        self.params(f"{where} global", gb, ga, 10 ** 6, 10 ** 6, dub=False)
        if len(b["tracks"]) != len(a["tracks"]):
            self.diff(f"{where} tracks", len(b["tracks"]), len(a["tracks"]))
        for t, (tb, ta) in enumerate(zip(b["tracks"], a["tracks"])):
            w = f"{where} track {t + 1}"
            for k in ("engine", "preset", "level", "mute", "active"):
                if tb[k] != ta[k]:
                    self.diff(f"{w} {k}", tb[k], ta[k])
            self.params(w, tb["params"], ta["params"], b["p_e0"], a["p_e0"])
            for bb, ba in zip(tb["banks"], ta["banks"]):
                wb = f"{w} bank {bb['bank']}"
                if bb["params"] != ba["params"]:
                    self.diff(f"{wb} LEN/DIV/SWG/GATE", bb["params"], ba["params"])
                if bb.get("phrase") != ba.get("phrase"):
                    self.diff(f"{wb} phrase", bb.get("phrase"), ba.get("phrase"))
                for s, (sb, sa) in enumerate(zip(bb["steps"], ba["steps"])):
                    if list(sb[:STEP_COMMON]) != list(sa[:STEP_COMMON]):
                        self.diff(f"{wb} step {s + 1}", list(sb[:STEP_COMMON]), list(sa[:STEP_COMMON]))
                if len(bb["steps"]) != len(ba["steps"]):
                    self.diff(f"{wb} steps", len(bb["steps"]), len(ba["steps"]))
        for k in ("chains", "song", "scenes", "tchain", "cur", "row", "mode", "launch", "groove", "gamt"):
            if b["lists"][k] != a["lists"][k]:
                self.diff(f"{where} lists {k}", b["lists"][k], a["lists"][k])
        self.pool(where, b["pool"], a["pool"], explained_phrases)

    def pool(self, where, pb, pa, explained_phrases):
        for pid in sorted(set(pb) | set(pa), key=int):
            x, y = pb.get(pid), pa.get(pid)
            if not x or not y:
                self.diff(f"{where} pool phrase {pid}", x, y)
                continue
            if x["len"] != y["len"]:
                self.diff(f"{where} pool phrase {pid} LEN", x["len"], y["len"])
            if x["crc"] != y["crc"]:
                if int(pid) in explained_phrases:
                    self.normalised.append({"where": where, "field": f"pool phrase {pid}'s CRC (ARRANGE INFO)", "before": x["crc"], "after": y["crc"],
                                            "source": "its bytes' difference explained by OCP_VER in the stored diff (oc_pool.c:38, :153; the keep project.c:1042)"})
                else:
                    self.diff(f"{where} pool phrase {pid} CRC (its bytes; no OCP_VER explanation in the stored diff)", x["crc"], y["crc"])


def compare_views(before, after, tol=None, explained_phrases=()):
    """the views of before and after -> {differences, normalised, new_fields, renders: [...], ok}; tol: repeatability()'s kinds (None: renders not judged)"""
    c = Cmp()
    ex = set(explained_phrases)
    c.music("the music loaded", before["music"], after["music"], ex)
    for s in sorted(set(before["projects"]) | set(after["projects"]), key=int):
        b, a = before["projects"].get(s), after["projects"].get(s)
        if not b or not a:
            c.diff(f"project slot {s}", "held" if b else "empty", "held" if a else "empty")
            continue
        c.music(f"project slot {s}", b, a, ex)
    for k in sorted(set(before["presets"]) | set(after["presets"]), key=int):
        b, a = before["presets"].get(k), after["presets"].get(k)
        if not b or not a:
            c.diff(f"user preset U{k}", "used" if b else "empty", "used" if a else "empty")
            continue
        for f in ("used", "engine", "name", "kind", "native"):
            if b["get"][f] != a["get"][f]:
                c.diff(f"user preset U{k} {f}", b["get"][f], a["get"][f])
        c.params(f"user preset U{k} (Get)", b["get"]["by_label"], a["get"]["by_label"], b["p_e0"], a["p_e0"])
        for f in ("engine", "preset", "level", "mute"):
            if b["track1"][f] != a["track1"][f]:
                c.diff(f"user preset U{k} loaded: track 1 {f}", b["track1"][f], a["track1"][f])
        c.params(f"user preset U{k} loaded: track 1", b["track1"]["params"], a["track1"]["params"], b["p_e0"], a["p_e0"])
    if before.get("presets_old") != after.get("presets_old"):
        c.diff("user preset slots of a format the firmware does not read (OLD)", before.get("presets_old"), after.get("presets_old"))
    for w in ("presets_not_judgeable",):
        for v in (before, after):
            if v.get(w):
                c.differences.append(f"{v['tag']}: {v[w]}")
    for pid in sorted(set(before["phrases"]) | set(after["phrases"]), key=int):
        b, a = before["phrases"].get(pid) or {}, after["phrases"].get(pid) or {}
        if bool(b.get("pool")) != bool(a.get("pool")):
            c.diff(f"pool phrase {pid}", "held" if b.get("pool") else "empty", "held" if a.get("pool") else "empty")
        db, da = b.get("decoded"), a.get("decoded")
        if db and da:
            if db["len"] != da["len"] or [s[:STEP_COMMON] for s in db["steps"]] != [s[:STEP_COMMON] for s in da["steps"]]:
                c.diff(f"pool phrase {pid} decoded (LEN, steps)", db["len"], da["len"])
        elif db or da:
            c.diff(f"pool phrase {pid}: decoded on one side only", bool(db), bool(da))
    for k in sorted(set(before["scenes"]) | set(after["scenes"])):
        if before["scenes"].get(k) != after["scenes"].get(k):
            c.diff(f"scene {k} (slot:scene)", before["scenes"].get(k), after["scenes"].get(k))
    renders = []
    if tol is not None:
        floor = before["idle"]["rms_dbfs"] + 3.0 if before.get("idle") else -90.0
        pairs = [(f"project slot {s}", "project", before["projects"][s].get("render"), (after["projects"].get(s) or {}).get("render"))
                 for s in before["projects"]]
        pairs += [(f"user preset U{k}", "preset", before["presets"][k].get("render"), (after["presets"].get(k) or {}).get("render"))
                  for k in before["presets"]]
        for what, kind, rb, ra in pairs:
            t = (tol.get(kind) or {})
            if not rb or not ra:
                renders.append({"what": what, "ok": False, "why": "not rendered on both sides"})
                continue
            if not t.get("fit"):
                renders.append({"what": what, "ok": False, "why": f"the capture chain's repeatability for a {kind} is not fit or not measured: {t.get('why')}"})
                continue
            xb, rate = load_render(rb)
            xa, rate_a = load_render(ra)
            if rate != rate_a:
                renders.append({"what": what, "ok": False, "why": f"rates {rate} and {rate_a}"})
                continue
            d = render_distance(xb, xa, rate, floor)
            bad = [m for m in TOL_FLOOR if d[m] > t["tol"][m]]
            renders.append({"what": what, "kind": kind, **d, "tol": t["tol"], "ok": not bad, "over": bad})
    ok = not c.differences and all(r["ok"] for r in renders)
    return {"differences": c.differences, "normalised": c.normalised, "new_fields": c.new_fields, "renders": renders, "ok": ok}


# ------------------------------------------------------------------------------------------------ the stored records
PV_OBJECTS = (0, 2, 3, 4, 5)                             # the project views (FBK records built from the slots, proj_import) and the music loaded
TRACK_BASE, TRACK_STRIDE = 76, 638                       # one byte an id at 76 + 638 t + id, stored + 64 (project.c:499): found on the unit, Nov 22
PROJ_HASH = (13216, 13220)
BANK_SIZE, BANK_SUM = 27904, (27900, 27904)
G_SLOT_BYTES = (48, 50)
OCP_TABLE = 8
CAUSES = {
    "G_SLOT": "the global SLOT, set by the firmware (core.h:342; project.c:926, :1559; a load keeps it, :1157): object 0 bytes 48-49",
    "DUB": "dub_convert_old of the layout from before (dub_fields.h:101-135; proj_dub_fix project.c:415-428, :510): objects 0, 2..5 at 76 + 638 t + id, "
           "the after bytes exactly the conversion of the before",
    "proj_hash": "proj_hash over the record (project.c:206-207 proj_sum): bytes 13216..13219, beside another explained byte of the object",
    "bank_checksum": "bank_checksum (pattern_store.c:25-29: FNV of the first 27,900 bytes): bytes 27900..27903 of a 27,904-byte object, beside another explained byte",
    "OCP_VER": "a pool phrase's version 1 -> 2 (oc_pool.c:38 OCP_VER, :153; rewritten by the keep, project.c:1042): its first byte, the chunk's table "
               "(four 16-bit lengths, oc_pool.c:56, :266-281) unchanged",
    "module moves": "no stored record holds a module's start (a track stores its engine id, project.c:501; oc_module.c places the modules): explains no byte",
}


def b64objects(path):
    import base64
    return {o["id"]: (base64.b64decode(o["data"]) if o["size"] else b"") for o in json.load(open(path))["objects"]}


def explain_object(oid, b, a):
    """one object's bytes before and after -> the differing ranges, each {from, to, before, after, cause, source} (cause None: unexplained)"""
    if len(b) != len(a):
        return [{"from": 0, "to": max(len(b), len(a)), "before": f"{len(b)} B", "after": f"{len(a)} B", "cause": None,
                 "why": "the size changed (or the object went or came empty)"}]
    if b == a:
        return []
    ba, aa = np.frombuffer(b, dtype=np.uint8), np.frombuffer(a, dtype=np.uint8)
    d = set(np.flatnonzero(ba != aa).tolist())
    cause = {}
    n = len(b)
    if oid in PV_OBJECTS:
        for t in range(4):
            base = TRACK_BASE + TRACK_STRIDE * t
            if base + max(DUB_IDS) >= n:
                break
            offs = {i: base + i for i in DUB_IDS}
            if any(o in d for o in offs.values()):
                vb, va = {i: b[o] - 64 for i, o in offs.items()}, {i: a[o] - 64 for i, o in offs.items()}
                if dub_explained(vb, va):
                    for o in offs.values():
                        if o in d:
                            cause[o] = "DUB"
        if oid == 0:
            for o in range(*G_SLOT_BYTES):
                if o in d:
                    cause[o] = "G_SLOT"
        sums = set(range(*PROJ_HASH)) | (set(range(*BANK_SUM)) if n == BANK_SIZE else set())
        if any(o in cause and o not in sums for o in d):
            for o in d & set(range(*PROJ_HASH)):
                cause[o] = "proj_hash"
            if n == BANK_SIZE:
                for o in d & set(range(*BANK_SUM)):
                    cause[o] = "bank_checksum"
    if 68 <= oid <= 83 and n >= OCP_TABLE and b[:OCP_TABLE] == a[:OCP_TABLE]:
        at = OCP_TABLE
        for j in range(4):
            ln = b[2 * j] | b[2 * j + 1] << 8
            if ln and at in d and b[at] == 1 and a[at] == 2:
                cause[at] = f"OCP_VER phrase {4 * (oid - 68) + j + 1}"
            at += ln
    out = []
    for o in sorted(d):
        c = cause.get(o)
        if out and out[-1]["to"] == o and out[-1]["cause"] == c:
            out[-1]["to"] = o + 1
        else:
            out.append({"from": o, "to": o + 1, "cause": c})
    for r in out:
        r["before"], r["after"] = b[r["from"]:r["to"]].hex(), a[r["from"]:r["to"]].hex()
        key = (r["cause"] or "").split(" phrase")[0]
        r["source"] = CAUSES.get(key) if r["cause"] else None
    return out


def diff_backups(before_path, after_path, ids=None, what=""):
    """two backup files -> every object's differing byte ranges with their causes; ok when every range is explained -> dict"""
    B, A = b64objects(before_path), b64objects(after_path)
    sel = sorted((set(B) | set(A)) if ids is None else (set(B) | set(A)) & set(ids))
    objs, unexplained, new, explained_phrases = {}, [], [], set()
    for k in sel:
        if k not in B:
            new.append(k)
            continue
        if k not in A:
            unexplained.append(f"object {k}: not listed after (it held {len(B[k])} B)")
            continue
        rs = explain_object(k, B[k], A[k])
        if rs:
            objs[str(k)] = rs
            for r in rs:
                if r["cause"] is None:
                    unexplained.append(f"object {k} bytes {r['from']}..{r['to'] - 1}: {r['before'][:32]} -> {r['after'][:32]}" + (f" ({r['why']})" if r.get("why") else ""))
                elif r["cause"].startswith("OCP_VER phrase "):
                    explained_phrases.add(int(r["cause"].split()[-1]))
    return {"what": what, "before": before_path, "after": after_path, "objects": objs, "unexplained": unexplained, "new": new,
            "explained_phrases": sorted(explained_phrases), "causes": CAUSES, "ok": not unexplained}
