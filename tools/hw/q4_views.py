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
TOL_FLOOR = {"level_db": 0.2, "spectral_db": 0.34, "envelope_db": 0.5}  # (spectral: capture.py's known-good pair, 0.34 dB, capture.py:44)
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



def rq(u, cmd, args, timeout=2.0, tries=3):
    """(Round 32, gate2/q4c) a READ-ONLY editor request asked again when its reply is lost on the USB path (a TimeoutError; seen once in a
    long run): DESC 5, TRACK_PARAM 31, MOTION 64, STEP 30 and PATTERN's query 73 [t, 0] only; never a request that selects, loads or writes"""
    for k in range(tries):
        try:
            return u.req(cmd, args, timeout=timeout)
        except TimeoutError:
            if k == tries - 1:
                raise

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
    """{id: value} of the ten before and after -> True only when every one of the ten was 0 before (on 0.15.0 they are free ids, unlabelled,
    default 0: v0.15.0 params.c:162-241; a track that never had DUB) and after is exactly dub_convert_old of that (ECHO 0: DUB stays off). A
    non-zero id before converts to other sound (id 45 = 1 becomes ECHO 100): a difference, not explained"""
    return all(not before.get(i) for i in DUB_IDS) and dub_convert_old(before) == after


DROP_IDS = (107, 45, 111, 112, 113)                       # project.c:429-433 proj_motion_drop_old_dub: P_JRES3, P_RESERVED45, P_JRES4..6
DROP_SRC_TRACK = ("project.c:534 proj_motion_drop_old_dub (with proj_dub_fix's old_dub, :510): a track of the layout from before loses its lanes on "
                  "ids 107, 45, 111..113 (SPACE, LEN, THRW, CUT, KICK then; ECHO, SPEED, TIME L, TIME R, SPRING now) at the load, in RAM")
DROP_SRC_V1 = "oc_pool.c:483 (ocp_parse: a version 1 pattern, oc_pool.c:38): its lanes on DUB's ids 107, 45, 111..113 dropped at the read, in RAM"


def motion_reply(r):
    """MOTION (64) query reply: track, rc, on, count, max, then per event of the track's bank: step | (id & 128) >> 1, id, value (v14)
    (editor.c ed_motion_reply) -> (on, [[step, id, value]])"""
    ev = [[r[i] & 63, r[i + 1] | ((r[i] & 64) << 1), r14(r[i + 2:i + 4])] for i in range(5, len(r) - 3, 4)]
    return r[2], ev


# ------------------------------------------------------------------------------------------------ reads
def desc_full(u, scope, pid):
    r = rq(u, 5, [scope, pid])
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
        out.append({"id": p, "label": lab, "value": r14(rq(u, 31, [t, p])[2:4]), "def": d})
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
        q = rq(u, 73, [t, 0])
        active = q[3]
        banks = []
        for b in range(NBANK):
            r = u.req(73, [t, 1, b], timeout=2.0)
            if r[2] or r[3] != b:
                raise UO.Refused(f"q4_views: track {t + 1}: bank {b + 1} not selected ({r[:4]})")
            bp = {lab: r14(rq(u, 31, [t, p])[2:4]) for lab, p in ids.items()}
            on, ev = motion_reply(rq(u, 64, [t]))      # (the bank's motion as the load placed it, in RAM)
            banks.append({"bank": b + 1, "params": bp, "steps": [rq(u, 30, [t, s])[2:] for s in range(nstep)], "motion": ev, "motion_on": on})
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


OCP_STEP, OCP_NOTE, OCP_HEAD_N = 11, 10, 20                 # oc_pool.c:40-43 (step_snapshot.h:16, core.h:555)


def pool_phrases(path):
    """the pool's phrases decoded from a backup's chunks 68..83 (oc_pool.c's layout: the table of four 16-bit lengths, then each phrase: head of
    20 (version, P_COUNT, flags, 0, timing 4 x 16 bits, the step mask 8 bytes), its used steps (11 bytes), the motion count and events (step,
    id, value 16 bits), the count of recorded notes and the notes (10 bytes): the phrases' motion and recorded notes, which no editor command
    reads) -> {phrase number: {...}}"""
    objs = b64objects(path)
    out = {}
    for c in range(16):
        b = objs.get(68 + c) or b""
        if len(b) < OCP_TABLE:
            continue
        at = OCP_TABLE
        for j in range(4):
            ln = b[2 * j] | b[2 * j + 1] << 8
            item = b[at:at + ln]
            at += ln
            if not ln:
                continue
            pid = 4 * c + j + 1
            try:
                mask = int.from_bytes(item[12:20], "little")
                o, steps = OCP_HEAD_N, {}
                for i in range(64):
                    if (mask >> i) & 1:
                        steps[str(i + 1)] = item[o:o + OCP_STEP].hex(); o += OCP_STEP
                nm = item[o]; o += 1
                mot = [[item[o + 4 * e], item[o + 4 * e + 1], int.from_bytes(item[o + 4 * e + 2:o + 4 * e + 4], "little", signed=True)] for e in range(nm)]
                o += 4 * nm
                nn = item[o] | item[o + 1] << 8; o += 2
                notes = [item[o + OCP_NOTE * e:o + OCP_NOTE * (e + 1)].hex() for e in range(nn)]
                out[str(pid)] = {"ver": item[0], "np": item[1], "flags": item[2], "timing": item[4:12].hex(), "steps": steps, "motion": mot,
                                 "crc": (__import__("zlib").crc32(item) | 1),            # (as ARRANGE INFO gives it: oc_pool.c:303, ~crc | 1)
                                 "notes": notes, "len": ln}
            except IndexError:
                out[str(pid)] = {"ver": item[0] if item else None, "unreadable": True, "bytes": item.hex()}
    return out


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
def views(u, cap, tag, render=True, log=lambda o: None, music_first=False, put_back=None, repeats=0):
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
    if repeats and render:
        out["repeatability"] = repeatability(u, cap, out, repeats, log)
    if put_back:                                          # (the owner's music back: objects 0 and 84 from the backup taken before the views)
        out["put_back"] = put_back(u)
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


def repeatability(u, cap, v, repeats=REPEATS, log=lambda o: None):
    """(before the Nightly) every rendered project and preset rendered `repeats` more times (a preset over its project, loaded again) -> per
    object: its renders, its spread per metric (the largest distance between two of them), its tolerance max(TOL_FLOOR, 2 x spread), fit or not;
    the chain: fit only when some project render is OVER_IDLE_DB over the idle unit"""
    floor = v["idle"]["rms_dbfs"] + 3.0
    out = {"idle_rms_dbfs": v["idle"]["rms_dbfs"], "floor_db": floor, "objects": {}, "chain_why": []}
    subjects = [("project", k) for k in v["projects"]] + [("preset", k) for k in v["presets"]]
    for kind, key in subjects:
        recs = [(v["projects"] if kind == "project" else v["presets"])[key]["render"]]
        for n in range(repeats):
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
        out["objects"][f"{kind}:{key}"] = {"kind": kind, "subject": key, "renders": recs, "pairs": pairs, "spread": spread, "tol": tol, "fit": not why, "why": why}
        log({"q4_repeatability": f"{kind}:{key}", "spread": spread, "tol": tol, "fit": not why})
    if v["projects"] and max(v["projects"][k]["render"]["rms_dbfs"] for k in v["projects"]) < v["idle"]["rms_dbfs"] + OVER_IDLE_DB:
        out["chain_why"].append(f"no project render is {OVER_IDLE_DB} dB over the idle unit ({v['idle']['rms_dbfs']} dBFS): the AUDIO4c hears nothing")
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
    def __init__(self, hidden=None):
        self.differences, self.normalised, self.new_fields = [], [], []
        self.hidden = hidden or {"phrases": {}, "slots": {}, "objects": {}}

    def hid(self, where, field, before, after, why):
        self.normalised.append({"where": where, "field": field, "before": before, "after": after, "source": HIDDEN_SRC + " " + why})

    def diff(self, where, b, a):
        self.differences.append(f"{where}: {b!r} -> {a!r}")

    def params(self, where, pb, pa, e0b, e0a, skip=(), dub=True, clamp46=False):
        B, A = keyed(pb, e0b, dub), keyed(pa, e0a, dub)
        converted = False
        db = {int(k[4:]): x["value"] for k, x in B.items() if k.startswith("dub:")}
        da = {int(k[4:]): x["value"] for k, x in A.items() if k.startswith("dub:")}
        if clamp46 and db != da and set(db) == set(da) == set(DUB_IDS) and db.get(46) == 0 and da.get(46) == 64 \
                and all(db[i] == da[i] for i in DUB_IDS if i != 46):
            self.normalised.append({"where": where, "field": "id 46 (MODE) 0 -> 64: the read view clamps a formerly reserved id", "before": 0, "after": 64,
                                    "source": CLAMP_SRC})
            db = da
        if db != da or len(db) != len(da):
            if len(db) == len(da) == len(DUB_IDS) and dub_explained(db, da):
                self.normalised.append({"where": where, "field": "DUB's ten ids (the conversion of an all-zero DUB: ECHO 0, DUB stays off)", "before": db, "after": da,
                                        "source": DUB_SRC})
                converted = True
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
        return converted

    def music(self, where, b, a, explained_phrases, phrase_ver=None):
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
            converted = self.params(w, tb["params"], ta["params"], b["p_e0"], a["p_e0"])
            for bb, ba in zip(tb["banks"], ta["banks"]):
                wb = f"{w} bank {bb['bank']}"
                v1 = bool(bb.get("phrase")) and (phrase_ver or {}).get(str(bb["phrase"])) == 1
                self.motion(wb, bb.get("motion"), ba.get("motion"), converted, v1)
                if bb.get("motion_on") != ba.get("motion_on"):
                    self.diff(f"{wb} motion on", bb.get("motion_on"), ba.get("motion_on"))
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

    def motion(self, where, mb, ma, converted, v1):
        """a bank's motion events (MOTION 64, in RAM): an event gone after is explained only on DUB's old ids (DROP_IDS) of a track converted
        here or of a version 1 phrase; any other event gone, added or changed is a difference"""
        if mb is None or ma is None:
            if mb != ma:
                self.diff(f"{where} motion read", mb is not None, ma is not None)
            return
        B, A = {(e[0], e[1]): e[2] for e in mb}, {(e[0], e[1]): e[2] for e in ma}
        for key in sorted(set(B) | set(A)):
            if key in B and key in A:
                if B[key] != A[key]:
                    self.diff(f"{where} motion step {key[0] + 1} id {key[1]}", B[key], A[key])
            elif key in B and key[1] in DROP_IDS and (converted or v1):
                self.normalised.append({"where": where, "field": f"motion step {key[0] + 1} id {key[1]} dropped at the load", "before": B[key], "after": None,
                                        "source": DROP_SRC_TRACK if converted else DROP_SRC_V1})
            else:
                self.diff(f"{where} motion step {key[0] + 1} id {key[1]}", B.get(key), A.get(key))

    def stored_pool(self, pb, pa):
        """the phrases decoded from the pool chunks (their steps, motion and recorded notes as stored): equal but the version 1 -> 2 (OCP_VER)"""
        for pid in sorted(set(pb) | set(pa), key=int):
            x, y = pb.get(pid), pa.get(pid)
            if not x or not y:
                self.diff(f"stored pool phrase {pid}", bool(x), bool(y))
                continue
            for k in sorted(set(x) | set(y)):
                if k == "crc":
                    continue                                  # (it follows the bytes compared here, the version among them)
                if k == "ver" and x.get(k) == 1 and y.get(k) == 2:
                    self.normalised.append({"where": f"stored pool phrase {pid}", "field": "version 1 -> 2", "before": 1, "after": 2, "source": CAUSES["OCP_VER"]})
                elif x.get(k) != y.get(k):
                    self.diff(f"stored pool phrase {pid} {k}", x.get(k), y.get(k))

    def pool(self, where, pb, pa, explained_phrases):
        for pid in sorted(set(pb) | set(pa), key=int):
            x, y = pb.get(pid), pa.get(pid)
            h = self.hidden["phrases"].get(pid)
            if h and y and (not x or (x["len"] == 0 and x["crc"] == y["crc"])) and y["crc"] == h["crc"]:
                self.hid(where, f"pool phrase {pid} listed empty on 0.15.0 (LEN 0), LEN {y['len']} after", x and x["len"], y["len"], h["why"])
                continue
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


CLAMP_SRC = ("the owner's decision of November 28: the read view clamps a formerly reserved id (upreset.c:418-420 up_values clamps every id into its "
             "range; params.c:223 MODE 64..127; v0.15.0 core.h:269 ids 45..48 reserved, stored 0); the stored library record byte for byte the same")
VA_SRC = ("the owner's decision of November 28: MACRO VA starts the same way every time (9fc31036; CHANGES.md Release 3): the unit's change across the "
          "upgrade matches the host's (the render with the fix minus the 0.15.0 render, r32_render.c) within the object's tolerance plus the capture chain's")
HOST_RENDERS = os.path.expanduser("~/OrangeCat-work/audition/macro-upgrade-2026-11-28")
CHAIN = {"level_db": 0.2, "spectral_db": 1.2, "envelope_db": 0.0}   # (TOL_FLOOR level; capture.py TOL_DB: the AUDIO4c against a digital render;
                                                          #  the envelope within the repeats' tolerance alone: the owner, November 28)


def bank_obj(k):
    """a shared library slot's backup object (web/EDITOR_PROTOCOL.md "Shared user library", the banks' table)"""
    b = k // 18
    return [6, 7, 17, 18][b] if b < 4 else [21, 22, 19, 20][b - 4] if b < 8 else 9 + b - 8 if b < 16 else 23 + b - 16 if b < 21 else 28


def _modl0_macro(v):
    """every playing track MACRO (engine 8) on model 0 (MODL 0)"""
    trs = [t for t in v["tracks"] if not t["mute"]] if "tracks" in v else [v["track1"]]
    return bool(trs) and all(t["engine"] == 8 and any(x["label"] == "MODL" and x["value"] == 0 for x in t["params"]) for t in trs)


def host_change(key, host_dir):
    """the host's render change for a patch: {key}-0.15.0.wav and the other {key}-*.wav (with the fix) in host_dir -> {level_db (signed), spectral_db,
    envelope_db, files} or None"""
    import glob
    import capture
    old = os.path.join(host_dir, f"{key}-0.15.0.wav")
    new = [f for f in sorted(glob.glob(os.path.join(host_dir, f"{key}-*.wav"))) if f != old]
    if not os.path.exists(old) or len(new) != 1:
        return None
    (x0, r0), (x1, r1) = capture.read_wav(old), capture.read_wav(new[0])
    a, b = mono(x0), mono(x1)
    d = render_distance(a, b, r0, -120.0)
    return {"level_db": round(rms_db(b) - rms_db(a), 3), "spectral_db": d["spectral_db"], "envelope_db": d["envelope_db"], "files": [old, new[0]]}


def engines_of(v, names=None):
    names = names or {}
    return [names.get(t["engine"], t["engine"]) for t in v["tracks"] if not t["mute"]] if "tracks" in v else [names.get(v["track1"]["engine"], v["track1"]["engine"])]


def compare_views(before, after, tol=None, explained_phrases=(), pool_before=None, pool_after=None, engine_names=None, hidden=None,
                  presets_stored_same=None, host_renders=None):
    """the views of before and after -> {differences, normalised, new_fields, renders, not_rendered, ok}; tol: repeatability()'s result (None:
    renders not judged); pool_before / pool_after: pool_phrases() of the backups before and after (the phrases' motion and recorded notes);
    hidden: hidden_by_015()'s result (what 0.15.0 could not read and the Nightly shows as the unit held it before case a)"""
    c = Cmp(hidden)
    ex = set(explained_phrases)
    pv = {k: x.get("ver") for k, x in (pool_before or {}).items()}
    c.music("the music loaded", before["music"], after["music"], ex, pv)
    for s in sorted(set(before["projects"]) | set(after["projects"]), key=int):
        b, a = before["projects"].get(s), after["projects"].get(s)
        if not b and a and s in c.hidden["slots"]:
            c.hid(f"project slot {s}", "a slot 0.15.0 lists empty (it names a phrase 0.15.0 refuses), held after", "empty", "held", c.hidden["slots"][s])
            continue
        if not b or not a:
            c.diff(f"project slot {s}", "held" if b else "empty", "held" if a else "empty")
            continue
        c.music(f"project slot {s}", b, a, ex, pv)
    for k in sorted(set(before["presets"]) | set(after["presets"]), key=int):
        b, a = before["presets"].get(k), after["presets"].get(k)
        if not b or not a:
            c.diff(f"user preset U{k}", "used" if b else "empty", "used" if a else "empty")
            continue
        for f in ("used", "engine", "name", "kind", "native"):
            if b["get"][f] != a["get"][f]:
                c.diff(f"user preset U{k} {f}", b["get"][f], a["get"][f])
        c.params(f"user preset U{k} (Get)", b["get"]["by_label"], a["get"]["by_label"], b["p_e0"], a["p_e0"],
                 clamp46=bool((presets_stored_same or {}).get(k)))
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
        elif da and not db and (pid in c.hidden["phrases"] or (da.get("held_by") and all(
                h.split()[1] in c.hidden["slots"] for h in da["held_by"]))):
            c.hid(f"pool phrase {pid}", "decoded after only: held by a bank of a slot 0.15.0 could not read", False, True,
                  (c.hidden["phrases"].get(pid) or {}).get("why") or "held by " + ", ".join(da["held_by"]))
        elif db or da:
            c.diff(f"pool phrase {pid}: decoded on one side only", bool(db), bool(da))
    for k in sorted(set(before["scenes"]) | set(after["scenes"])):
        if before["scenes"].get(k) != after["scenes"].get(k):
            c.diff(f"scene {k} (slot:scene)", before["scenes"].get(k), after["scenes"].get(k))
    if pool_before is not None or pool_after is not None:
        c.stored_pool(pool_before or {}, pool_after or {})
    renders = []
    if tol is not None:
        floor = before["idle"]["rms_dbfs"] + 3.0 if before.get("idle") else -90.0
        objs = tol.get("objects") or {}
        pairs = [(f"project slot {s}", "project", s, before["projects"][s], after["projects"].get(s) or {}) for s in before["projects"]]
        pairs += [(f"user preset U{k}", "preset", k, before["presets"][k], after["presets"].get(k) or {}) for k in before["presets"]]
        for what, kind, key, vb, va in pairs:
            rb, ra = vb.get("render"), va.get("render")
            t = objs.get(f"{kind}:{key}") or {}
            eng = {"engines_before": engines_of(vb, engine_names), "engines_after": engines_of(va, engine_names) if va else None}
            if not rb or not ra:
                renders.append({"what": what, **eng, "ok": False, "why": "not rendered on both sides"})
                continue
            if tol.get("chain_why") or not t.get("fit"):
                renders.append({"what": what, **eng, "ok": False, "why": f"not judgeable: the capture chain's repeatability for it is not fit or not measured: "
                                                                       f"{tol.get('chain_why') or t.get('why') or 'no repeats'}"})
                continue
            xb, rate = load_render(rb)
            xa, rate_a = load_render(ra)
            if rate != rate_a:
                renders.append({"what": what, "ok": False, "why": f"rates {rate} and {rate_a}"})
                continue
            d = render_distance(xb, xa, rate, floor)
            bad = [m for m in TOL_FLOOR if d[m] > t["tol"][m]]
            r = {"what": what, "kind": kind, **eng, **d, "tol": t["tol"], "ok": not bad, "over": bad}
            if bad and host_renders and _modl0_macro(vb) and _modl0_macro(va):
                hk = (f"U{key}" if kind == "preset" else f"project{key}")
                h = host_change(hk, host_renders)
                unit = {"level_db": round(ra["rms_dbfs"] - rb["rms_dbfs"], 3), "spectral_db": d["spectral_db"], "envelope_db": d["envelope_db"]}
                if h is None:
                    r["host"] = f"no host render {hk}-0.15.0.wav and {hk}-<fix>.wav in {host_renders}: render it with r32_render.c from both trees"
                else:
                    lim = {m: round(t["tol"][m] + CHAIN[m], 3) for m in CHAIN}
                    gap = {m: round(abs(unit[m] - h[m]), 3) for m in CHAIN}
                    r["host"] = {"unit_change": unit, "host_change": h, "gap": gap, "limit": lim}
                    rest = [m for m in bad if m not in CHAIN]   # (review: a metric the cause does not judge, the envelope, stays a failure)
                    r["host"]["not_covered"] = {m: {"unit": d[m], "tol": t["tol"][m], "host": h.get(m)} for m in rest}
                    if all(gap[m] <= lim[m] for m in bad if m in CHAIN):   # (each metric over its tolerance matched; one within it needs no cause)
                        r["explained"] = VA_SRC + " (level, spectral and envelope)"
                        r["ok"], r["over"] = not rest, rest
                        c.normalised.append({"where": what, "field": "the render's change across the upgrade (MACRO VA's start, 9fc31036)",
                                             "before": unit, "after": {k2: h[k2] for k2 in CHAIN}, "source": VA_SRC + f"; gaps {gap}, limits {lim}"})
            if not r["ok"]:
                r["report"] = (f"{what} ({', '.join(map(str, eng['engines_before']))}) renders outside the session's tolerance: "
                               + ", ".join(f"{m} {d[m]} dB (tolerance {t['tol'][m]})" for m in r["over"])
                               + (f" (explained in part by MACRO VA's start; the host's own change: "
                                  + ", ".join(f"{m} {x['host']} dB" for m, x in r["host"]["not_covered"].items()) + ")" if r.get("explained") else "")
                               + ". It may be a legitimate change of an engine between 0.15.0 and the Nightly: for the owner to rule on; not passed here")
            renders.append(r)
    not_rendered = [f"scene {k} (slot:scene): no editor command launches a scene; its decoded view is judged" for k in sorted(before["scenes"])]
    not_rendered += [f"pool phrase {pid}: no bank of a saved project holds it; judged by its LEN, CRC and stored bytes only"
                     for pid, x in sorted(before["phrases"].items(), key=lambda kv: int(kv[0])) if x.get("pool") and not x.get("decoded")]
    ok = not c.differences and all(r["ok"] for r in renders)
    return {"differences": c.differences, "normalised": c.normalised, "new_fields": c.new_fields, "renders": renders, "not_rendered": not_rendered,
            "render_failures": [r["report"] for r in renders if r.get("report")], "ok": ok}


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
    "hidden by 0.15.0": "an object 0.15.0 gives as empty (a slot naming a phrase of version 2) that holds after exactly the pre-a1 backup's bytes",
    "module moves": "no stored record holds a module's start (a track stores its engine id, project.c:501; oc_module.c places the modules): explains no byte",
}


HIDDEN_SRC = ("hidden by 0.15.0: 0.15.0 reads only version 1 phrases (v0.15.0 oc_pool.c:38 OCP_VER 1; :266 ocp_len_of lists another version empty, "
              "LEN 0; :415 ocp_parse refuses it), and a slot whose record names such a phrase does not read (v0.15.0 oc_project.c:391 ocj_read, :438 "
              "ocp_check -> -1; editor_backup.c:197 gives its object 0 bytes); the Nightly reads it as the unit held it before case a's Standard install:")


def hidden_by_015(pre_a1_path, on015_path, after_path, views_after):
    """(the owner's decision, q4c) what 0.15.0 could not read: the phrases stored (on 0.15.0, on015_path) with a version other than 1, whose decoded
    content (steps, motion, recorded notes, LEN, version, CRC) after (after_path) equals the backup taken before case a's Standard install
    (pre_a1_path: the Nightly-era unit); the slots 2..5 empty on 0.15.0 whose record (64 + slot) is there and unchanged, whose object after is
    byte for byte the pre-a1 one, and whose banks (views_after) name such a phrase, every phrase of another version they name being one of them.
    Anything else that appears is not explained here -> {"phrases": {n: {...}}, "slots": {n: why}, "objects": {id: {"bytes", "why"}}, "refused": [...]}"""
    P, S, A = pool_phrases(pre_a1_path), pool_phrases(on015_path), pool_phrases(after_path)
    pre, on, af = b64objects(pre_a1_path), b64objects(on015_path), b64objects(after_path)
    out = {"phrases": {}, "slots": {}, "objects": {}, "refused": []}
    for pid, x in sorted(S.items(), key=lambda kv: int(kv[0])):
        if x.get("ver") == 1:
            continue
        if P.get(pid) == A.get(pid) and A.get(pid):
            out["phrases"][pid] = {"crc": A[pid]["crc"], "why": f"phrase {pid} stored at version {x.get('ver')}, its decoded content after equal to the pre-a1 backup's"}
        else:
            out["refused"].append(f"phrase {pid} (version {x.get('ver')}): its content after is not the pre-a1 backup's")
    for s, v in (views_after.get("projects") or {}).items():
        oid, rec = 1 + int(s), 63 + int(s)
        if on.get(oid) or not af.get(oid):
            continue
        names = sorted({str(b["phrase"]) for t in v["tracks"] for b in t["banks"] if b.get("phrase")}, key=int)
        other = [p for p in names if (S.get(p) or {}).get("ver") not in (None, 1)]
        why = None
        if af.get(oid) != pre.get(oid):
            why = "its object after is not the pre-a1 backup's"
        elif not on.get(rec) or on.get(rec) != af.get(rec):
            why = f"its record (object {rec}) is not there on 0.15.0 or changed"
        elif not other:
            why = "it names no phrase 0.15.0 refuses"
        elif any(p not in out["phrases"] for p in other):
            why = f"phrases {[p for p in other if p not in out['phrases']]} are not explained"
        if why:
            out["refused"].append(f"slot {s} (object {oid}): {why}")
            continue
        w = f"slot {s} names phrases {other} of another version; object {oid} equal to the pre-a1 backup's, byte for byte"
        out["slots"][s] = w
        out["objects"][oid] = {"bytes": af[oid], "why": w}
    return out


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


def diff_backups(before_path, after_path, ids=None, what="", hidden=None):
    """two backup files -> every object's differing byte ranges with their causes; ok when every range is explained -> dict. hidden:
    hidden_by_015()'s objects: an object empty before that holds after exactly what the backup before case a held (cause "hidden by 0.15.0")"""
    hidden = (hidden or {}).get("objects") or {}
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
        if rs and not B[k] and k in hidden and A[k] == hidden[k]["bytes"]:
            rs = [{"from": 0, "to": len(A[k]), "before": "0 B", "after": f"{len(A[k])} B", "cause": "hidden by 0.15.0",
                   "source": HIDDEN_SRC + " " + hidden[k]["why"]}]
        if rs:
            objs[str(k)] = rs
            for r in rs:
                if r["cause"] is None:
                    unexplained.append(f"object {k} bytes {r['from']}..{r['to'] - 1}: {r['before'][:32]} -> {r['after'][:32]}" + (f" ({r['why']})" if r.get("why") else ""))
                elif r["cause"].startswith("OCP_VER phrase "):
                    explained_phrases.add(int(r["cause"].split()[-1]))
    return {"what": what, "before": before_path, "after": after_path, "objects": objs, "unexplained": unexplained, "new": new,
            "explained_phrases": sorted(explained_phrases), "causes": CAUSES, "ok": not unexplained}
