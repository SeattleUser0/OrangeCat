#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Kerem Kilic (Ellic Studio)
"""(Round 32, BUILD.md 7.37 Q1) SHIMMER held two hours: is the drop of the REV soak's return real? (B1R1-ext-REV on v0.16.0-b00462: the return
-27.84 dB in the first minute, -34.35 dB in the last, the playing level -16.3 / -16.2 throughout; Nov 21 on v0.16.0-4573e: -30.0 / -29.4.)

  shimmer_hold.py OUT LABEL [--clock int|ext] [--minutes 120] [--period-min 10] [--warmup-s 120] [--cap-s 10] [--preflight-s 60]
                  [--control-reps 3] [--control-quiet-s 10] [--control-settle-max-s 60]

THE RUN (qual_soak.py's own parts, imported: its guard through unit_guard.py, its REV level's checks, its load, its capture):
  the REV level's checks (DUB TAPE and REVERB MODES (id 2) registered, TYPE SHIMR on the unit, the unit as a restore leaves it: no DUB TAPE or
  REVERB MODES instance playing, no FX latch, FX LAYER `uses` 0); the backup (no backup, no run); qual_soak's load (write_load: VA BASS MONO's
  bass line, the two DRUM-X lanes, track 4 resting, REVERB 64 on every track, DUB TAPE on track 1), TYPE SHIMR on the send;
  --clock int (the chain, command 74, bank 8 x 16, restarted whenever it ends) or --clock ext (B1R1's: qual_soak's PcClock, CLK USB, the PC's
  MIDI Start and 24 clocks a beat, every clock counted against CLOCK_STATS; DIN-free: no DIN row, this is not a qualification row);
  THE PREFLIGHT as the soak runs it (qual_soak.preflight, its line from the firmware source: governor_line): --preflight-s of the load with DUB's
  ECHO 0, then ECHO 100 and --preflight-s again; DESIGN INVALID ends the run (the guard's restore follows); then the transport is stopped;
  (c) THE CONTROL, after the preflight with the transport stopped and after the hold: --control-reps captures of one fixed note into the send
      (track 4's DRUM-X, note 38 velocity 100 on MIDI channel 4, ROUT CH1-4) through qual_soak's capture itself: the note 1 s before the
      mute, the four tracks muted for 2 s, the return 0.15 .. 1.15 s after the mute. Before each: the decay to the floor measured (1 s USB
      chunks from the stop, at least --control-quiet-s, until three in a row lie within 1 dB or are at -90 dBFS, at most
      --control-settle-max-s 60: SHIMMER's tail is long). A control is JUDGEABLE only when that quiet settled and its return is at least
      10 dB over the floor measured just before its note (in the same capture); else it is recorded and not judged, and the verdict says so;
  the load playing again, --warmup-s (120 s), then a capture at 0 and every --period-min (10) to --minutes (120): 13 captures;
  (b) EACH CAPTURE: qual_soak's 2 s muted-tail capture (return_capture: --cap-s of the load, the four tracks muted 2 s, put back; return_db is
      the USB capture's RMS 0.15 .. 1.15 s after the mute, so it compares with the soak's cap-first / cap-last), with the playing level, the
      overall RMS, DAC silences and USB holes; the tail's spectrum in octave bands (63 Hz .. 16 kHz, the same 1 s of the return) and its decay
      (the level of 100 ms around 0.5, 1 and 1.5 s after the mute, and the slope); then the unit's state: AUDIO_STATS (worst half, late
      halves since the previous capture, then reset), the arena (AUDIO_STATS [0, 11]: capacity, used, peak, take failures, each track's state
      bytes), the effects' blocks (DUB's state [0, 7]: jfx_full's FX FULL bits per bus (reverb 4) and DUB FULL, the governor's firings, track
      1's DUB instance: its state and the blocks it holds), FX_TABLE (REVERB MODES' state and `uses`), the reverb's parameters as the editor reads them (the
      globals TYPE SIZE DAMP PRE (SHIMMER: AIR) MOD (SHIMMER: the shimmer's amount) RATE FILT WIDE, by label from the unit's descriptor, and each
      track's REV send), the chain's restarts (int) or the clocks sent and received (ext), the editor's resends;
  the end: the transport stopped, the control again, the state, the guard's restore read back.

THE PC (the owner's rule, BUILD.md 7.37: another suite, a remote desktop or a browser launched mid-run makes the run INVALID, not FAIL; redone in the
next free window): qual_soak.py's own watch and marker (run_watch.py, /proc every 2 s, no subprocess): a held suite lock (/tmp/oc-suite.lock.1/.2,
/tmp/tabby-suite.lock), make / run_tests.sh / ci_step.py build|test / build.py outside the run's tree, a remote-desktop session (Jump's state
file, a jumpconnect other than its daemons, rustdesk, anydesk, teamviewer, x11vnc, xrdp, a client on a remote-desktop port) refuse the start
and, seen during the run, make it INVALID with what was seen, when and in which phase; so does a chrome / chromium / firefox started after the
start. /tmp/oc-soak-running (tool, label, start, expected end, pid; atomic; another live soak's refuses, a stale one is replaced and logged)
from before the backup, removed on every exit (Classic Tabby's tools wait while it exists: ~/fm1-hw/NOTE_FOR_TABBY.txt).

THE VERDICT (DROP_DB 3, RECOVER_DB 1.5; the returns must be over -90 dBFS, else UNCLEAR):
  INVALID          the PC was not quiet (the verdict the data would have given is printed beside it)
  REAL DROP        the return falls monotonically by more than 3 dB (last more than 3 dB under the first, and no capture more than 1.5 dB over
                   the lowest one before it), or the judgeable controls' median return fell by more than 3 dB from the start to the end
  NOT REPRODUCED   every capture within 3 dB of the first, and the judgeable controls within 3 dB (no judgeable control at an end: UNCLEAR,
                   "the control not judgeable")
  UNCLEAR          otherwise, with the data
A REAL DROP is a firmware fault (the owner's decision of November 23). Exit 0 when the run and the restore completed (whatever the verdict).
--minutes 3 --period-min 1 --warmup-s 20 --preflight-s 20 --control-reps 1: a rehearsal of a few minutes. The lead runs --clock int first, and
--clock ext (B1R1's conditions) when it reads NOT REPRODUCED.
"""
import argparse
import datetime
import json
import os
import sys
import signal
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import qual_soak as Q                                   # noqa: E402  (its sys.path holds tools/hw)
import numpy as np                                      # noqa: E402
import mido                                             # noqa: E402
import unit_guard as UG                                 # noqa: E402
import capture                                          # noqa: E402
import run_watch as RW                                  # noqa: E402  (the soak's watch and marker, BUILD.md 7.37)

TOOL = "shimmer_hold"
BANDS = (63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000)
DECAY_AT = (0.5, 1.0, 1.5)                             # s after the mute (the mute lasts 2 s)
DECAY_WIN = 0.1
DROP_DB, RECOVER_DB = 3.0, 1.5
CTL_TRACK, CTL_NOTE, CTL_VEL, CTL_LEAD_S = 3, 38, 100, 1.0   # track 4 (MIDI channel 4), DRUM-X's snare, 1 s before the mute
CTL_OVER_FLOOR_DB = 10.0                                # a control's return at least this over the floor just before its note
SETTLE_CHUNK_S, SETTLE_N, SETTLE_SPAN_DB = 1.0, 3, 1.0  # the decay to the floor: 1 s chunks until three in a row lie within 1 dB
REV_LABELS = ("TYPE", "SIZE", "DAMP", "PRE", "BUDGET", "MOD", "RATE", "FILT", "WIDE")   # globals from the reverb TYPE on (core.h G_RTYPE ..)
REV_NAMES = {"PRE": "PRE (SHIMMER: AIR)", "MOD": "MOD (SHIMMER: its amount)", "BUDGET": "BUDGET (not the reverb's)"}
# the watch and the marker as qual_soak.py has them (module values: the host checks point them at a fake /proc)
WATCH_PROC, WATCH_LOCKS, WATCH_JUMP, MARKER_PATH, WATCH_S = "/proc", RW.LOCKS, RW.JUMP_STATE, RW.MARKER, 2.0
A = None


def db(v):
    return round(float(20 * np.log10(max(float(v), 1e-9))), 2)


def rms(x):
    return float(np.sqrt(np.mean(x ** 2))) if len(x) else 0.0


# ---------------------------------------------------------------------------------------------------- the tail
def octave_bands(seg, rate):
    """the segment's level in octave bands (dBFS: a full-scale sine reads 0 in its band, the bands' powers sum to the segment's mean square)"""
    n = len(seg)
    if n < 64:
        return {str(f): None for f in BANDS}
    w = np.hanning(n)
    p = np.abs(np.fft.rfft(seg * w)) ** 2 * 2.0 / (n * float(np.sum(w ** 2)))
    f = np.fft.rfftfreq(n, 1.0 / rate)
    out = {}
    for fc in BANDS:
        sel = (f >= fc / np.sqrt(2)) & (f < fc * np.sqrt(2))
        out[str(fc)] = round(float(10 * np.log10(max(float(p[sel].sum()), 1e-18))), 2)
    return out


def tail_metrics(x, rate, t_mute):
    """from the USB capture (frames x 2): the decay (the level of DECAY_WIN around each DECAY_AT after the mute, and the slope in dB/s over
    them) and the octave bands of the return (0.15 .. 1.15 s after the mute, the segment return_db is the RMS of)"""
    m = x.mean(axis=1) if x.ndim == 2 else x
    dec = {}
    for t in DECAY_AT:
        a, b = int((t_mute + t - DECAY_WIN / 2) * rate), int((t_mute + t + DECAY_WIN / 2) * rate)
        dec[str(t)] = db(rms(m[max(0, a):max(0, b)]))
    ys = [dec[str(t)] for t in DECAY_AT]
    slope = round(float(np.polyfit(DECAY_AT, ys, 1)[0]), 2) if min(ys) > -170 else None
    seg = m[int((t_mute + 0.15) * rate):int((t_mute + 1.15) * rate)]
    return {"decay_db": dec, "decay_slope_db_s": slope, "bands_db": octave_bands(seg, rate)}


# ---------------------------------------------------------------------------------------------------- the verdict
def judge(returns, ctrl_start, ctrl_end, quiet, times_min=None, floor=Q.RETURN_FLOOR_DB, ctrl_note=None):
    """returns: the captures' return_db in order; ctrl_*: the JUDGEABLE controls' return_db at the start and the end; quiet: the PC watch's
    result; times_min (the captures' minutes) for the fitted slope; ctrl_note: why controls were not judgeable (said in the verdict)"""
    out = {"returns_db": returns, "control_start_db": ctrl_start, "control_end_db": ctrl_end, "drop_db": DROP_DB, "recover_db": RECOVER_DB}
    why = []
    ok = [r for r in returns if r is not None]
    cs = [r for r in (ctrl_start or []) if r is not None]
    ce = [r for r in (ctrl_end or []) if r is not None]
    if len(ok) < 2 or len(ok) != len(returns):
        data = "UNCLEAR"; why.append(f"{len(returns) - len(ok)} capture(s) missing, {len(ok)} read: too few to judge" if len(ok) < 2 else f"{len(returns) - len(ok)} capture(s) missing")
    elif min(ok) <= floor or (cs and min(cs) <= floor) or (ce and min(ce) <= floor):
        data = "UNCLEAR"; why.append(f"a return at or under {floor} dBFS (no return: muted or digital zero)")
    else:
        first, last = ok[0], ok[-1]
        delta = [round(r - first, 2) for r in ok]
        mono = all(ok[i] <= min(ok[:i]) + RECOVER_DB for i in range(1, len(ok)))
        c0 = float(np.median(cs)) if cs else None
        c1 = float(np.median(ce)) if ce else None
        cdrop = round(c0 - c1, 2) if cs and ce else None
        cmiss = "" if cdrop is not None else " (the control not judgeable at both ends" + (f": {ctrl_note}" if ctrl_note else "") + ")"
        out.update(control_judgeable=cdrop is not None, first_db=first, last_db=last, deltas_db=delta, monotonic=mono, fall_db=round(first - last, 2),
                   control_start_median_db=c0, control_end_median_db=c1, control_drop_db=cdrop)
        if times_min and len(times_min) == len(returns) and len(ok) > 2:
            out["slope_db_per_h"] = round(float(np.polyfit(np.asarray(times_min, float) / 60.0, ok, 1)[0]), 2)
        if (first - last > DROP_DB and mono) or (cdrop is not None and cdrop > DROP_DB):
            data = "REAL DROP"
            if first - last > DROP_DB and mono:
                why.append(f"the return fell monotonically {first - last:.2f} dB ({first} -> {last})")
            if cdrop is not None and cdrop > DROP_DB:
                why.append(f"the control fell {cdrop} dB ({c0} -> {c1})")
            if cmiss:
                why.append(cmiss.strip(" ()"))
        elif all(abs(d) <= DROP_DB for d in delta) and cdrop is not None and abs(cdrop) <= DROP_DB:
            data = "NOT REPRODUCED"; why.append(f"every capture within {DROP_DB} dB of the first (min {min(delta)}, max {max(delta)}), the control {cdrop} dB")
        else:
            data = "UNCLEAR"
            why.append(f"captures {min(delta)} .. {max(delta)} dB from the first, fall {first - last:.2f} dB, monotonic {mono}, the control {cdrop} dB" + cmiss)
    out["data_verdict"] = data
    out["verdict"] = data if quiet else "INVALID"
    if not quiet:
        why.insert(0, f"the PC was not quiet (the data alone would read {data})")
    out["why"] = why
    return out


# ---------------------------------------------------------------------------------------------------- the PC (run_watch.py, the soak's)
def _iso(t):
    return datetime.datetime.fromtimestamp(t).isoformat(timespec="seconds")


def loadavg():
    try:
        return [float(x) for x in open("/proc/loadavg").read().split()[:3]]
    except OSError:
        return None


def expected_end(a, start):
    """the marker's expected end: the controls (each its longest quiet, its capture and the state), the preflight, the warm-up, the minutes, plus Q.SETTLE_S"""
    s = 2 * a.control_reps * (a.control_settle_max_s + a.cap_s + 5.0) + 2 * a.preflight_s + a.warmup_s + a.minutes * 60.0 + Q.SETTLE_S
    return start + datetime.timedelta(seconds=s)


# ---------------------------------------------------------------------------------------------------- the unit
def reverb_ids(ids):
    """the reverb's globals by the unit's descriptor: from the TYPE with ROOM among its names, REV_LABELS in order (else refused)"""
    gid = ids.found.get("REVERB TYPE")
    got = {}
    for i, lab in enumerate(REV_LABELS):
        d = next((x for x in ids.gp if x["id"] == gid + i), None)
        if not d or d["label"] != lab:
            raise SystemExit(f"{TOOL}: refusing to run: the reverb's global {gid + i} is {d and d['label']!r}, not {lab} (core.h G_RTYPE ..)")
        got[lab] = gid + i
    return got


def reverb_params(u, rids, rev_pid, types):
    """the reverb's parameters as the editor reads them (GET global), and each track's REV send (GET param, the track selected, track 1 after)"""
    out = {}
    for lab, gid in rids.items():
        v = u.get_global(gid)
        out[REV_NAMES.get(lab, lab)] = types[v] if lab == "TYPE" and 0 <= v < len(types) else v
    sends = []
    for t in range(4):
        u.select(t)
        sends.append(UG.r14(u.req(2, [0, rev_pid])[2:4]))
    u.select(0)
    out["REV send per track"] = sends
    return out


FULL_BITS = {1: "CHORUS", 2: "DELAY", 4: "REVERB", 8: "SLICER / FX LAYER"}


def unit_state(u, rids, rev_pid, types, reset_stats=True):
    """(b)'s state, every part read on its own (a part that fails is logged as its error, the rest is read)"""
    s = {}

    def part(name, fn):
        try:
            s[name] = fn()
        except Exception as e:                           # (a lost reply: the row says so, the run goes on)
            s[name] = {"error": repr(e)[:160]}
    part("audio_stats", lambda: u.stats())
    if reset_stats:
        part("audio_stats_reset", lambda: (u.stats(reset=True), True)[1])

    def arena():
        a = u.trk_off()
        return {k: a.get(k) for k in ("arena", "used", "peak", "failures", "state_bytes", "blocks_waited", "voices")}
    part("arena", arena)

    def blocks():
        d = Q.dubstate(u)
        return {"fx_full_bits": d["fxfull"], "fx_full": [n for b, n in FULL_BITS.items() if d["fxfull"] & b], "reverb_fx_full": bool(d["fxfull"] & 4),
                "dub_full_bits": d["dubfull"], "gov_fires": d["gov_fires"], "dub_track1": d["inst1"], "dub_running": d["running"], "schema": d["schema"]}
    part("effects_blocks", blocks)

    def fxt():
        tab = UG.fx_table(u)
        return {"reverb_modes": UG.fx_row(tab, 2), "table": tab}
    part("fx_table", fxt)
    part("reverb", lambda: reverb_params(u, rids, rev_pid, types))
    part("resends", lambda: u.retries)
    return s


def control_wait(wait, send, lead=CTL_LEAD_S, track=CTL_TRACK, note=CTL_NOTE, vel=CTL_VEL):
    """a wait for return_capture that plays the control's note `lead` s before the mute: its first wait (the time to the mute) is split around
    the note; t_note is kept (seconds before the mute)"""
    st = {"calls": 0, "note_before_mute_s": lead}

    def w(secs):
        st["calls"] += 1
        if st["calls"] == 1:
            wait(max(0.0, secs - lead))
            send(mido.Message("note_on", channel=track, note=note, velocity=vel))
            wait(min(lead, secs) / 2)
            send(mido.Message("note_off", channel=track, note=note, velocity=0))
            wait(min(lead, secs) / 2)
        else:
            wait(secs)
    w.state = st
    return w


def control_metrics(ret):
    """the control's own numbers beside return_capture's: the floor before the note, the tail"""
    x, rate, t_mute = ret.pop("_usb")
    m = x.mean(axis=1)
    t_note = t_mute - CTL_LEAD_S
    ret["floor_db"] = db(rms(m[int(0.3 * rate):int(max(0.4, t_note - 0.1) * rate)]))
    ret["note_peak_dbfs"] = db(float(np.max(np.abs(m[int(t_note * rate):int(t_mute * rate)]))) if t_mute > t_note else 0.0)
    ret.update(tail_metrics(x, rate, t_mute))
    return ret


def settled(levels, n=SETTLE_N, span=SETTLE_SPAN_DB, floor=Q.RETURN_FLOOR_DB):
    """the tail has reached the floor: the last n levels within span dB of each other (no longer falling), or at the digital floor"""
    if levels and levels[-1] <= floor:
        return True
    return len(levels) >= n and max(levels[-n:]) - min(levels[-n:]) <= span


def settle_to_floor(record, min_s, max_s, now=None):
    """the decay to the floor before a control: record() -> one chunk's level (dB); chunks from now on, at least min_s, until settled() or
    max_s -> {"seconds", "levels", "settled", "floor_db"}"""
    now = now or time.monotonic
    t0, levels = now(), []
    while True:
        levels.append(record())
        el = now() - t0
        if (el >= min_s and settled(levels)) or el >= max_s:
            break
    ok = settled(levels)
    return {"seconds": round(now() - t0, 1), "levels": levels, "settled": ok,
            "floor_db": round(float(np.median(levels[-SETTLE_N:])), 2) if levels else None}


def control_judgeable(ret, quiet):
    """a control is judged only when the quiet before it settled and its return is CTL_OVER_FLOOR_DB over the floor just before its note"""
    why = []
    if not quiet or not quiet.get("settled"):
        why.append(f"the tail had not reached the floor in {quiet.get('seconds') if quiet else '?'} s (levels {(quiet or {}).get('levels', [])[-4:]})")
    r, f = ret.get("return_db"), ret.get("floor_db")
    if r is None or f is None or r < f + CTL_OVER_FLOOR_DB:
        why.append(f"its return {r} dB is not {CTL_OVER_FLOOR_DB:.0f} dB over the floor {f} dB before its note")
    ret["quiet"], ret["judgeable"], ret["not_judgeable_why"] = quiet, not why, why
    return ret


def log(o, name="shimmer"):
    line = json.dumps(o, default=str)
    print(line, flush=True)
    with open(f"{A.out}/{name}-{A.label}.log", "a") as f:
        f.write(line + "\n")


def summary_lines(rows, ctl0, ctl1):
    out = ["   t_min  return  playing  dec0.5  dec1.0  dec1.5  arena_used/peak  fails  worst_us late  reverb_fx_full  rm_uses"]
    for r in rows:
        a = r.get("state", {}).get("arena", {}) or {}
        st = r.get("state", {}).get("audio_stats", {}) or {}
        b = r.get("state", {}).get("effects_blocks", {}) or {}
        f = (r.get("state", {}).get("fx_table", {}) or {}).get("reverb_modes") or {}
        d = r.get("decay_db", {})
        out.append(f"  {r.get('t_min', '?'):>6} {r.get('return_db', '?'):>7} {r.get('playing_rms_db', '?'):>8} {d.get('0.5', '?'):>7} {d.get('1.0', '?'):>7} "
                   f"{d.get('1.5', '?'):>7} {str(a.get('used')) + '/' + str(a.get('peak')):>16} {a.get('failures', '?'):>6} {st.get('worst_us', '?'):>9} "
                   f"{st.get('late', '?'):>4} {str(b.get('reverb_fx_full', '?')):>15} {f.get('uses', '?'):>8}")
    for name, c in (("control start", ctl0), ("control end", ctl1)):
        out.append(f"  {name}: " + ", ".join(f"{x.get('return_db')} dB (floor {x.get('floor_db')}, {'judged' if x.get('judgeable') else 'NOT JUDGEABLE'})" for x in c or []))
    return out


def main(argv=None):
    global A
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out"); ap.add_argument("label")
    ap.add_argument("--clock", choices=("int", "ext"), default="int", help="int: the chain; ext: the PC's MIDI clock over USB (B1R1's), DIN-free")
    ap.add_argument("--minutes", type=float, default=120.0)
    ap.add_argument("--period-min", type=float, default=10.0)
    ap.add_argument("--warmup-s", type=float, default=120.0)
    ap.add_argument("--cap-s", type=float, default=10.0)
    ap.add_argument("--control-reps", type=int, default=3)
    ap.add_argument("--control-quiet-s", type=float, default=10.0, help="the least quiet before a control")
    ap.add_argument("--control-settle-max-s", type=float, default=60.0, help="the longest wait for the tail to reach the floor")
    ap.add_argument("--preflight-s", type=float, default=60.0, help="each half of the soak's preflight (DUB off, then on)")
    A = ap.parse_args(argv)
    os.makedirs(A.out, exist_ok=True)
    Q.A = A                                             # (qual_soak's helpers that log read its A)
    def term(*_):
        raise KeyboardInterrupt("SIGTERM")
    signal.signal(signal.SIGTERM, term)                  # (before the marker: a SIGTERM from here on reaches the finally that removes it)
    signal.signal(signal.SIGHUP, term)                   # (the review: a closed terminal too)
    W = RW.Watch(proc=WATCH_PROC, locks=WATCH_LOCKS, jump_state=WATCH_JUMP)
    busy = W.start_check()
    if busy:
        log({"refused": "the PC is not quiet at the start", "seen": busy})
        raise SystemExit(f"{TOOL}: refusing to run: the PC is not quiet (BUILD.md 7.37): "
                         + "; ".join(f"{x['kind']} {x['name']} pid {x['pid']} ({x['cmdline'][:60]})" for x in busy))
    now = datetime.datetime.now()
    M = RW.Marker(MARKER_PATH, proc=WATCH_PROC)
    mk = {"tool": TOOL, "label": A.label, "out": os.path.abspath(A.out), "clock": A.clock, "fx": "REV (SHIMR)", "block": None,
          "start": now.isoformat(timespec="seconds"), "expected_end": expected_end(A, now).isoformat(timespec="seconds")}

    def seen(ev):
        print(f"{TOOL}: RUN INVALID: {ev['kind']} {ev['name']} pid {ev['pid']} ({ev['cmdline'][:80]}), started {ev['start']}, seen {ev['t_s']} s "
              f"into the run ({ev['phase']}): the run goes on to its end and its restore for the data (Ctrl-C ends it now; the restore runs)", flush=True)
        log({"watch_event": ev})
    W.on_event = seen
    W.phase = "backup"
    tmo = f"{A.out}/timeouts-{A.label}.jsonl"
    g = UG.Guard(TOOL, A.out, A.label)
    st = {"chain": False, "restarts": 0, "errors": 0, "events": [], "clk": None, "clock_segments": []}

    def stop_transport():
        st["chain"] = False
        c, st["clk"] = st["clk"], None
        if c:
            c.stop_.set()                                 # (the soak's: the clock thread ends; the guard's own first step sends MIDI Stop)
            try:
                c.stop()
            except Exception:
                pass
        try:
            g.u.req(74, [3])
        except TimeoutError:
            pass
    g.on_restore.append(("the run's transport", stop_transport))

    def body(u):
        try:
            return run_body(u)
        finally:
            st["events"] = W.stop()                       # (the watch ends with the run's body: the restore after it is not the run)
            W.phase = "restore"

    def run_body(u):
        W.phase = "setup"
        Q.tracked(u, tmo)
        info = u.info()
        gl = Q.governor_line()                            # (the soak's: before anything is written, a changed governor refuses here)
        ids, div16, mono = Q.resolve_ids(u, TOOL)
        ID = Q.ID
        rids = reverb_ids(ids)
        rout = ids.g("ROUT")
        rout_names = ids.g_desc(rout)["names"]
        tab = UG.fx_table(u)
        latch0 = Q.fx_latch(u, (7,))
        for mid, nm in ((1, "DUB TAPE"), (2, "REVERB MODES")):
            if (UG.fx_row(tab, mid) or {}).get("state") != 7:
                raise SystemExit(f"{TOOL}: refusing to run: {nm} (module id {mid}) is not registered on the unit (FX_TABLE {tab}); SHIMMER needs it")
        if "SHIMR" not in ID["TYPES"]:
            raise SystemExit(f"{TOOL}: refusing to run: the reverb TYPE has no SHIMR ({ID['TYPES']})")
        sp = Q.start_problem(tab, "REV", latch0)
        if sp:
            raise SystemExit(f"{TOOL}: refusing to run: {sp} (the run starts from the unit as a restore leaves it)")
        head = {"tool": TOOL, "image": UG.image_identity(u), "label": A.label, "version": info["version"], "fx": "REV (SHIMR)", "clock": A.clock,
                "day": now.strftime("%Y-%m-%d %A"), "time_of_day": now.strftime("%H:%M"), "args": vars(A), "ids": ids.found, "reverb_ids": rids,
                "types": ID["TYPES"], "fx_table": tab, "fx_layer_registered": (UG.fx_row(tab, 3) or {}).get("state") == 7, "modules": u.modules(),
                "pack": u.pack_state(), "backup": g.backup, "marker": mk, "loadavg": loadavg(), "governor": gl,
                "control": {"track": CTL_TRACK + 1, "note": CTL_NOTE, "velocity": CTL_VEL, "before_mute_s": CTL_LEAD_S, "quiet_s": A.control_quiet_s,
                            "settle_max_s": A.control_settle_max_s, "over_floor_db": CTL_OVER_FLOOR_DB}}
        log(head)
        log({"saved": g.save(bank=Q.BANK)})
        log({"replies_reset": Q.replies(u, True) is not None})
        Q.write_load(u, info, "SHIMR", div16, mono)
        if u.get_global(rout) != rout_names.index("CH1-4"):
            u.set_global(rout, rout_names.index("CH1-4"))    # (the control's note on MIDI channel 4 plays track 4; the guard puts ROUT back)
        u.select(0)                                       # (DUB's ECHO stays 0: the preflight's second half turns it on, as the soak's)
        time.sleep(1.0)

        def poll():
            if not st["chain"]:
                return
            try:
                if not u.req(74, [0])[3]:
                    u.req(74, [2]); st["restarts"] += 1
            except TimeoutError:
                log({"t": _iso(time.time()), "error": "no reply to the chain query"})

        def wait(secs):
            e = time.monotonic() + secs
            while time.monotonic() < e:
                poll(); time.sleep(min(0.5, max(0.0, e - time.monotonic())))

        def transport_start():
            if A.clock == "ext":
                u.set_global(ID["G_CLK"], 1); Q.clockstats(u, True)
                st["clk"] = Q.PcClock(u.send); st["clk"].start()
            else:
                if u.get_global(ID["G_CLK"]) != 0:
                    u.set_global(ID["G_CLK"], 0)
                r = u.req(74, [1, 1, Q.BANK, Q.BANK, Q.BANK, Q.BANK, 16]); assert r[1] == 0, ("chain set", r)
                r = u.req(74, [2]); assert r[1] == 0, ("chain start", r)
                st["chain"] = True

        def transport_stop(segment):
            """the transport stopped; ext: the segment's clocks sent against CLOCK_STATS' pulses"""
            if A.clock == "ext":
                c, st["clk"] = st["clk"], None
                c.stop(); time.sleep(0.5)
                cs = Q.retry(lambda: Q.clockstats(u))
                seg = {"segment": segment, "sent": c.sent, "received": cs, "all_received": cs["pulses"] == c.sent, "send_gap_max_ms": round(c.gap_max_ms, 1)}
                st["clock_segments"].append(seg); log({"clock": seg})
            else:
                st["chain"] = False
                u.req(74, [3])

        def chunk_level(path):
            def rec():
                ru = capture.Recorder(path, "usb").start()
                wait(SETTLE_CHUNK_S)
                x, rate = ru.stop()
                return db(rms(x.mean(axis=1)))
            return rec

        def controls(name):
            out = []
            for k in range(A.control_reps):
                try:
                    q = settle_to_floor(chunk_level(f"{A.out}/{A.label}-{name}{k}-quiet-usb.wav"), A.control_quiet_s, A.control_settle_max_s)
                    w = control_wait(wait, u.send)
                    r = Q.return_capture(u, f"{A.out}/{A.label}-{name}{k}", f"{name}{k}", A.cap_s, w, keep=True)
                    out.append(control_judgeable(control_metrics(r), q))
                    log(out[-1])
                except Exception as e:
                    st["errors"] += 1
                    out.append({"name": f"{name}{k}", "return_db": None, "error": repr(e)[:200]})
                    log(out[-1])
            log({"control": name, "state": unit_state(u, rids, ID["REV"], ID["TYPES"], reset_stats=False)})
            return out

        # ---- the soak's preflight: the load without DUB, then with it (ECHO 100 from here on); DESIGN INVALID ends the run here
        transport_start()
        W.phase = "preflight"
        pre = Q.preflight(u, wait, A.preflight_s, lambda: UG.setp(u, ID["DUB"]["ECHO"], Q.DUB_LOAD["ECHO"]))
        log(pre)
        if pre["preflight"] != "DESIGN VALID":
            raise SystemExit(f"{TOOL}: DESIGN INVALID: " + "; ".join(pre["why"]) + ": nothing more is run")
        transport_stop("preflight")
        # ---- (c) the control at the start: the load written, DUB on, the transport stopped
        W.phase = "control start"
        ctl0 = controls("control-start")
        # ---- the load playing again
        transport_start()
        W.phase = "warm-up"
        t0 = time.monotonic()
        wait(A.warmup_s)
        u.stats(reset=True)
        f0 = u.trk_off()["failures"]
        rows, k, last_fail = [], 0, f0
        ncap = int(round(A.minutes / A.period_min)) + 1
        W.phase = "the hold"
        while k < ncap:
            due = t0 + A.warmup_s + k * A.period_min * 60.0
            while time.monotonic() < due:
                poll(); time.sleep(0.5)
            el = time.monotonic() - t0 - A.warmup_s
            row = {"k": k, "t_min": round(el / 60, 1), "wall": _iso(time.time())}
            try:
                r = Q.return_capture(u, f"{A.out}/{A.label}-t{k:02d}", f"t{k:02d}", A.cap_s, wait, keep=True)
                x, rate, t_mute = r.pop("_usb")
                row.update(r); row.update(tail_metrics(x, rate, t_mute))
            except Exception as e:
                st["errors"] += 1
                row.update(return_db=None, capture_error=repr(e)[:200])
            row["state"] = unit_state(u, rids, ID["REV"], ID["TYPES"])
            fl = (row["state"].get("arena") or {}).get("failures")
            row["take_failures"] = fl - last_fail if isinstance(fl, int) else None
            last_fail = fl if isinstance(fl, int) else last_fail
            row.update(chain_restarts=st["restarts"], loadavg=loadavg(), pc_events_so_far=len(W.invalid()))
            if st["clk"]:
                try:
                    row.update(clock=Q.clockstats(u), clocks_sent=st["clk"].sent, send_gap_max_ms=round(st["clk"].gap_max_ms, 1))
                except TimeoutError as e:
                    row.update(clock={"error": repr(e)[:120]})
            rows.append(row); log(row)
            json.dump(rows, open(f"{A.out}/rows-{A.label}.json", "w"), indent=1, default=str)
            k += 1
        # ---- the end: the transport stopped, (c) the control again
        transport_stop("hold")
        W.phase = "control end"
        ctl1 = controls("control-end")
        end_state = {"answering_at_end": Q.retry(lambda: u.info()["version"]), "take_failures_total": u.trk_off()["failures"] - f0,
                     "chain_restarts": st["restarts"], "replies_end": Q.replies(u), "errors": st["errors"], "clock_segments": st["clock_segments"]}
        log(end_state)
        return {"rows": rows, "control_start": ctl0, "control_end": ctl1, "end": end_state, "preflight": pre}

    res, err = None, None
    st["claimed"] = False
    try:
        stale = M.claim(mk)
        if stale is not None:
            print(f"{TOOL}: a stale {MARKER_PATH} replaced (its soak is gone): {stale}", flush=True)
            log({"marker_stale_replaced": stale})
        st["claimed"] = True                             # (the review: the marker is written only inside the try whose finally removes it)
        W.start(WATCH_S)
        log({"lock_mtimes_at_start": W.lock_mtimes})
        res = UG.run_guarded(g, body)
    except BaseException as e:
        err = e
        log({"error": repr(e)[:300]})
    finally:
        st["events"] = W.stop() if not st["events"] else st["events"]
        removed = M.release()
        if removed:
            log({"marker_removed": MARKER_PATH})
    if not st["claimed"]:                                # (refused before the marker was ours: another live soak; nothing ran)
        raise err
    out = {"restore": getattr(g, "verified", None), "left": g.left, "marker_removed": removed, "pc_quiet": not st["events"], "invalid_events": st["events"]}
    if isinstance(res, dict):
        rows = res["rows"]
        bad = [f"{c.get('name')}: " + "; ".join(c.get("not_judgeable_why") or [c.get("error", "?")]) for c in res["control_start"] + res["control_end"] if not c.get("judgeable")]
        v = judge([r.get("return_db") for r in rows], [c["return_db"] for c in res["control_start"] if c.get("judgeable")],
                  [c["return_db"] for c in res["control_end"] if c.get("judgeable")], not st["events"], [r.get("t_min") for r in rows],
                  ctrl_note="; ".join(bad)[:400] or None)
        v["controls_not_judgeable"] = bad
        v["q1_return_rule"] = Q.return_rule([r.get("return_db") for r in rows], [None if r.get("t_min") is None else r["t_min"] / 60.0 for r in rows])   # (for information: Q1's rule, BUILD.md 7.37)
        v["clock"] = A.clock
        if A.clock == "ext":
            v["all_clocks_received"] = all(x["all_received"] for x in st["clock_segments"]) if st["clock_segments"] else None
        if rows and rows[0].get("bands_db") and rows[-1].get("bands_db"):
            v["bands_last_minus_first_db"] = {b: (round(rows[-1]["bands_db"][b] - rows[0]["bands_db"][b], 2) if rows[0]["bands_db"][b] is not None
                                                  and rows[-1]["bands_db"][b] is not None else None) for b in rows[0]["bands_db"]}
        v["playing_first_last_db"] = [rows[0].get("playing_rms_db"), rows[-1].get("playing_rms_db")] if rows else None
        v["decay_first_last_db"] = [rows[0].get("decay_db"), rows[-1].get("decay_db")] if rows else None
        out["verdict"] = v
        for l in summary_lines(rows, res["control_start"], res["control_end"]):
            print(l, flush=True)
    log(out)
    if isinstance(res, dict):
        print(f"{TOOL}: VERDICT {out['verdict']['verdict']}: " + "; ".join(out["verdict"]["why"]), flush=True)
        if out["verdict"]["verdict"] == "REAL DROP":
            print(f"{TOOL}: a REAL DROP is a firmware fault (the owner's decision of November 23)", flush=True)
    if isinstance(err, KeyboardInterrupt):
        raise err
    return 0 if err is None and (out["restore"] or {}).get("verify") == "ok" and not g.left else 1


if __name__ == "__main__":
    sys.exit(main())
