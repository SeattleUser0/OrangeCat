#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Kerem Kilic (Ellic Studio)
"""The Release 3 soak (BUILD.md 7.37 Q1; Round 31, 7.50): ~/fm1-hw/r7/qual.py (7.18) and ~/fm1-hw/soak/stab_cap.py (7.27) in the repository,
for today's firmware, with midicap.py beside it.

  qual_soak.py OUT LABEL --clock int|ext --fx FX|REV [--minutes 120] [--period-min 10] [--sample-s 20] [--warmup-s 120] [--cap-s 10]
               [--din-row] [--block N] [--preflight-s 60] [--preflight-only]
  qual_soak.py --order BLOCK          the four cells of a block in 7.37's order: random.Random(20261114 + BLOCK).shuffle
  qual_soak.py OUT --next             (Round 32) from OUT's run logs: each cell's runs and verdicts in the drawn order, and the next cell to run

THE LOAD (7.37 Q1, Round 31's: BUILD.md 7.50 has the arithmetic): pattern bank 8 (index 7, saved and put back), LEN 16, DIV 1/16, CHRD OFF,
120 BPM. Track 1 MACRO VA BASS, VCE MONO, one note a step (C3 G3 C4 G3, a bass line); track 2 DRUM-X TECHNO RAW, the kick (36) on every beat
(steps 1 5 9 13); track 3 DRUM-X TECHNO RAW, the snare lane (38) between the beats (steps 3 7 11 15); track 4 DRUM-X TECHNO RAW resting (no
step: an idle track costs no measurable CPU, 7.31, and a DRUM-X track holds 960 B of the arena, a MACRO one 11 KB). REVERB 64 on every
track, DELAY and CHORUS 0. DUB TAPE on track 1 as dub_convert_old (dub_fields.h) maps 7.18's "LEN 32K, PTRN SLAP, SPACE 1/8, SPRP OFF"
with the track's default FEEDBACK 55, SEND 127, FILTER 60: taps 0.5 and 1.5 beats (indexes 6 and 10), SPRING 0, SPEED 64, SYNC, DRIVE 6,
WOW 0, ECHO 100 written last. (Release 2's load, two VA BASS chords and two DRUM-X chords with
every send 64, peaks over the 2,015 us DUB's governor lets it back under: the rehearsal's DUB ended in DUB FULL.) Factor B (--fx), a state
of the unit's modules that this script checks and does not change:
  FX   the default set: FX LAYER (module id 3) registered, REVERB ROOM on the send; (Round 32) GLITCH LATCHED BY THE SCRIPT after the backup and
       before anything is saved or the preflight runs (editor 135 FX_LATCH: LATCH on, GLITCH on; let go first thing in the restore, LATCH off): the
       run refuses to start unless the command answers rc 0 and FX_TABLE then shows `uses` 1 for id 3, and the end checks `uses` 1 again
  REV  REVERB MODES (id 2) in the FX layer's place (the page's give-way choice), TYPE SHIMR on the send: refuses unless id 2 is registered
  BASE (not a level of 7.37: for rehearsing the tool and measuring the load unattended) the default set as FX, FX LAYER registered but no
       GLITCH latch asked (`uses` 0 accepted), REVERB ROOM on the send; says "BASE: rehearsal only, not a qualification row (no FX layer
       effect playing)" at the start and in the result, and never sets PASS_MARK (it is null)
DUB TAPE (id 1) must be registered in both. Factor A (--clock): int (the chain, command 74, bank 8 x 16, restarted whenever it ends, polled
every 0.5 s) or ext (CLK USB: the PC's MIDI Start and 24 clocks a beat, every clock counted). --din-row: a 20 s row on CLK TRS (the AUDIO4c's
DIN out, port name with "DIN") before an ext run, its pulses counted (7.37's check, not a factor).

THE PREFLIGHT (the design check, before anything is timed): the transport started on the run's clock with every DUB field written but ECHO
(0: DUB off), --preflight-s (60) of the load, the worst half read (AUDIO_STATS, reset at the start); then ECHO 100, --preflight-s again,
the worst half with DUB and DUB's state read. DESIGN INVALID (nothing more is run; the guard puts everything back) when the worst half
without DUB is over 1,900 us (DUB's governor lets a released DUB back only while that peak plus its 450 us estimate is under 85 % of the
half, 2,465 us: under about 2,015 us; 1,900 keeps 115 us of margin) or DUB is not running with its memory at the end (state 2, ready, no
DUB FULL), or DUB's governor fired during it. The line is derived from the firmware source (DUBK_GOV_US 450, FX_BACK_US 2,466:
2,466 - 450 - 116 = 1,900); other values or an unreadable source refuse. The numbers are printed either way. --preflight-only: the preflight, then the restore.

THE RUN: the backup (unit_guard: no backup, no run), midicap.py started beside it (its own ALSA client), the editor's reply counters reset
(AUDIO_STATS [1, 5]), the load, the transport, the preflight, --warmup-s with the load playing (7.37: 2 minutes), then the first capture, then every
--period-min an interval row, the last capture in the last minute, then the end. Each interval row: the interval's late halves and worst half
(the counters read for everything since the last row began, then reset), a --sample-s capture of both paths (DAC silences, USB holes, peak,
RMS, the share of 0.5 s windows playing), DUB's state (jfx_full, the governor's firings, track 1's instance: running = state 2, ready, no DUB
FULL), FX_TABLE (each module's state and `uses`), the arena's take failures (AUDIO_STATS [0, 11]), the clocks (ext: sent, CLOCK_STATS
pulses, losses, resyncs, gap), the chain's restarts (int), editor resends and timeouts so far. The return captures (--cap-s, 10 s; Round 32, the owner's decision of November 24: in the first
minute, after every interval row and in the last minute, 13 in 120 minutes): the load
for cap-s - 2 s, then the four tracks muted for 2 s (put back after): the effect's return is the USB capture's RMS 0.15 .. 1.15 s after the
mute (return_db), with the whole capture's RMS. Every editor request that times out is logged (timeouts.jsonl: wall time sent and given up,
command); at the end each is classified against midicap.jsonl as 7.27 did: PC SIDE (the reply reached ALSA in time, the tool's client lost
it), LATE (reached ALSA up to 0.25 s after the give-up), or NEVER REACHED ALSA (the unit, or the USB path below ALSA), the last told apart
by the unit's own reply counters (the command's requests all answered: the unit sent it, the USB path lost it).
THE PASS MARK (7.37, printed at the end, not a judgment of anything else): 0 late halves, 0 DAC silences, every clock received (ext: CLOCK_STATS
pulses = clocks sent), DUB running at the end, `uses` 1 for the level's module in every row, the return rule (BUILD.md 7.37, the owner's
decision of November 24, fixed: |mean(last 3) - mean(first 3)| <= 4.8 dB and |least-squares slope| <= 2.6 dB/h over all the captures, every
capture over -90 dBFS; the same for FX and REV), the unit answering, put back identical (the guard's read-back) and the backup objects from 1 up identical before and after.

(Round 32, BUILD.md 7.37) the image's identity (INFO's version, MOD_INFO's image block) heads the log; a run starts from the unit as the last
restore left it (no DUB TAPE or REVERB MODES instance playing: else refused); --clock ext needs --din-row (its result in the pass-mark parts);
an interval row that raised an error fails PASS_MARK; the return rule needs every return over -90 dBFS; PASS_MARK_fails names each part.
SAFETY: unit_guard.py (a complete backup first, autosave held off by the keep-alive, the step-exact restore read back, a host suite on the PC
refuses the run). --minutes N for a rehearsal of a few minutes (--warmup-s and --period-min shorten with it if given).
(Round 32, BUILD.md 7.37, the owner's decisions on Q1's quiet PC) THE WHOLE RUN WATCHED (run_watch.py, /proc every 2 s, no subprocess): another
suite (the locks /tmp/oc-suite.lock.1/.2 and /tmp/tabby-suite.lock held, read from /proc/locks; make, run_tests.sh, ci_step.py build|test,
build.py outside the soak's tree), a remote-desktop session (Jump's state file, a jumpconnect other than its two daemons, rustdesk, anydesk,
teamviewer, x11vnc, xrdp, a client on a remote-desktop port), a chrome / chromium / firefox process started after the run began. At the start
they refuse the run; during it they make it INVALID ("VERDICT": "INVALID", PASS_MARK null and not judged, each thing seen and when); the run
still ends and restores. The other verdicts: PASS, FAIL, NOT JUDGED. THE MARKER /tmp/oc-soak-running (label, pid, start, expected end; atomic)
before the backup, removed on every exit; another live soak's refuses the start, a stale one is replaced and logged.
"""
import argparse
import datetime
import json
import os
import random
import subprocess
import sys
import threading
import time

HW = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HW)
import numpy as np                                      # noqa: E402
import mido                                             # noqa: E402
import fm1hw, capture                                   # noqa: E402
from fm1hw import v14                                   # noqa: E402
import unit_guard as UG                                 # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_watch as RW                                  # noqa: E402

BANK, BPM = 7, 120
# (Round 32) the watch and the marker (BUILD.md 7.37): module values so the host checks point them at a fake /proc
WATCH_PROC, WATCH_LOCKS, WATCH_JUMP, MARKER_PATH, WATCH_S = "/proc", RW.LOCKS, RW.JUMP_STATE, RW.MARKER, 2.0
SETTLE_S = 300.0                                         # (the expected end's allowance: the backup, the load, the restore)
A = None
ID = {}
# the load (BUILD.md 7.50): track 1's bass line (one note a step, VA BASS MONO), the DRUM-X lanes of tracks 2 and 3 (step index: note)
BASS = (48, 55, 60, 55)
DRUMS = {1: {i: 36 for i in (0, 4, 8, 12)}, 2: {i: 38 for i in (2, 6, 10, 14)}}
DUB_LOAD = {"FDBK": 55, "SEND": 127, "FILTER": 60, "TIML": UG.dub_t_val(6), "TIMR": UG.dub_t_val(10), "SPRNG": 0,
            "SPEED": UG.DUB_SPD_MID, "MODE": UG.dub_mode(0, 1), "TAPE": UG.dub_tape(6, 0), "ECHO": 100}
# the preflight's line (fx_insert.c, the governor: a released DUB comes back while the heaviest half without it plus its DUBK_GOV_US is under
# FX_BACK_US, 85 % of the half; BUILD.md 7.46), derived from the firmware's source by governor_line() at the start of every run
GOV_ASSUMED = {"DUBK_GOV_US": 450, "FX_BACK_US": 2466}  # (2,902 us * 85 / 100 in the firmware's integers; the text's 2,465 rounds the half to 2,901)
NODUB_MARGIN_US = 116
NODUB_MAX_US = GOV_ASSUMED["FX_BACK_US"] - GOV_ASSUMED["DUBK_GOV_US"] - NODUB_MARGIN_US        # 1,900


def governor_line(repo=os.path.dirname(os.path.dirname(HW))):
    """DUBK_GOV_US (dub_kern.h) and FX_BACK_US (fx_insert.c: HALF_FRAMES * 1e6 / FS * 85 / 100, core.h) from the source the build uses;
    SystemExit when they cannot be read or differ from GOV_ASSUMED (the preflight's 1,900 us would then be wrong)"""
    import re
    try:
        src = {f: open(os.path.join(repo, "firmware", "src", f)).read() for f in ("dub_kern.h", "fx_insert.c", "core.h")}
        gov = int(re.search(r"#define DUBK_GOV_US (\d+)u", src["dub_kern.h"]).group(1))
        m = re.search(r"#define FX_BACK_US \(\(HALF_FRAMES \* 1000000u / FS\) \* (\d+)u / 100u\)", src["fx_insert.c"])
        half = int(re.search(r"#define HALF_FRAMES (\d+)", src["core.h"]).group(1))
        fs = int(re.search(r"#define FS (\d+)", src["core.h"]).group(1)) if re.search(r"#define FS (\d+)", src["core.h"]) else 44100
        back = (half * 1000000 // fs) * int(m.group(1)) // 100
    except (OSError, AttributeError) as e:
        raise SystemExit(f"qual_soak: DESIGN INVALID: DUB's governor constants cannot be read from the firmware source ({e!r}): the preflight's line is unknown")
    got = {"DUBK_GOV_US": gov, "FX_BACK_US": back}
    if got != GOV_ASSUMED:
        raise SystemExit(f"qual_soak: DESIGN INVALID: DUB's governor constants are {got}, the preflight assumes {GOV_ASSUMED}: revisit NODUB_MAX_US (BUILD.md 7.50)")
    return {**got, "readmit_us": back - gov, "nodub_max_us": NODUB_MAX_US}


BASE_NOTE = "BASE: rehearsal only, not a qualification row (no FX layer effect playing)"
LEVELS = {"FX": {"module": 3, "rtype": "ROOM", "qualifies": True}, "REV": {"module": 2, "rtype": "SHIMR", "qualifies": True},
          "BASE": {"module": 3, "rtype": "ROOM", "qualifies": False}}


LATCH_STEPS = ("the script latches GLITCH itself (editor 135 FX_LATCH, Round 32 firmware: an older one gives no reply); "
               "FX_TABLE must then show `uses` 1 for FX LAYER (id 3). By hand on the unit: hold FX, press G5 (LATCH ON), then GLITCH's key B3")
LATCH_GLITCH = (7, 1, 4, 1)                              # 135 FX_LATCH through the extension (n 7): latch 1, effect 4 (GLITCH), on 1 (web/EDITOR_PROTOCOL.md)
LATCH_OFF = (7, 0)                                       # .. latch 0: LATCH off, every latched effect let go
LATCH_RC = {1: "a value out of range", 2: "the FX LAYER module is not registered (GLITCH's key would do nothing)", 3: "the effect cannot run now"}


def fx_latch(u, args, tries=3):
    """135 FX_LATCH (command 0, n 7): {rc, latch, latched (wire bits), playing, uses, kill}; None when the unit never answers (a firmware before
    Round 32). The set requests are idempotent (they set, they do not toggle), so a lost reply is asked again"""
    for _ in range(tries):
        try:
            r = u.req(0, list(args), timeout=1.5)
        except TimeoutError:
            continue
        if len(r) >= 8 and r[0] == 7:
            return {"rc": r[1], "latch": r[2], "latched": r[3] | r[4] << 7, "playing": r[5], "uses": r[6], "kill": r[7]}
    return None


def latch_glitch(u, settle=3.0):
    """--fx FX: LATCH on and GLITCH latched through the editor, then FX_TABLE read until `uses` is 1 for id 3 (the effect starts at the next
    block stopped, at the next 1/16 playing); the table as last read. SystemExit when the unit refuses or does not answer"""
    r = fx_latch(u, LATCH_GLITCH)
    if r is None:
        raise SystemExit("qual_soak: refusing to run: level FX: no reply to 135 FX_LATCH (a firmware before Round 32?): GLITCH cannot be latched by the script. To do: " + LATCH_STEPS)
    if r["rc"] != 0 or not r["latch"] or not (r["latched"] >> 3) & 1:
        raise SystemExit(f"qual_soak: refusing to run: level FX: 135 FX_LATCH refused GLITCH: rc {r['rc']} ({LATCH_RC.get(r['rc'], '?')}), {r}")
    end, tab = time.monotonic() + settle, None
    while True:
        tab = UG.fx_table(u)
        if latch_problem("FX", tab) is None or time.monotonic() > end:
            return r, tab
        time.sleep(0.25)


def latch_release(u):
    """the restore's first steps: LATCH off (GLITCH let go); None when the unit did not answer"""
    return fx_latch(u, LATCH_OFF)


def release_latch(u, settle=3.0, pause=time.sleep):
    """LATCH off (every latched effect let go), read back: latch 0, nothing latched, and FX_TABLE `uses` 0 for id 3 -> (ok, reply, table)"""
    r = latch_release(u)
    if r is None or r["latch"] or r["latched"]:
        return False, r, None
    end = time.monotonic() + settle
    while True:
        tab = UG.fx_table(u)
        if (UG.fx_row(tab, 3) or {}).get("uses", 0) == 0:
            return True, r, tab
        if time.monotonic() > end:
            return False, r, tab
        pause(0.25)


def arm_latch_release(g, st, log):
    """(Round 32) the latch the script sets is let go on every exit after it was set: as the restore's step when the guard restores, and as a step of
    its own when a refusal comes before anything was saved (the guard then restores nothing). Idempotent: released once, read back"""
    def unlatch():
        if not st.get("latched"):
            return
        ok, r, tab = release_latch(g.u)
        log({"latch_released": r, "read_back_ok": ok, "fx_table": tab})
        if not ok:
            print(f"qual_soak: WARNING: FX LATCH not released ({r}): on the unit hold FX and press OCT- (every effect off, LATCH off)", flush=True)
            raise RuntimeError(f"the FX latch not released: {r}")
        st["latched"] = False
    g.on_restore.append(("the soak's FX latch", unlatch))
    g.always.append(("the soak's FX latch", unlatch))
    return unlatch


def latch_problem(fx, tab):
    """None when the level's latch holds: FX needs FX_TABLE `uses` 1 for id 3 (GLITCH latched: latch_glitch); else what is wrong"""
    if fx != "FX":
        return None
    row = UG.fx_row(tab, 3)
    if not row or row.get("uses") != 1:
        return f"FX LAYER (id 3) shows `uses` {row.get('uses') if row else 'none (not in FX_TABLE)'}, not 1: GLITCH is not latched"
    return None


RETURN_FLOOR_DB = -90.0                                 # (Round 32) a return at or under this is no return (a muted or digital-zero capture: -180 dB)


# (Round 32, the owner's decision of November 24, BUILD.md 7.37: FIXED once Q1 resumes) the return rule over the 13 captures: from the two
# shimmer_hold runs of November 23 (SHIMMER, external clock), the residual sd about each run's line pooled 1.97 dB; the mean-of-3 difference's sd
# 1.97 x sqrt(2/3) = 1.61 dB, the slope's 1.97 / sqrt(5.06 h^2) = 0.88 dB/h; 3 sigma. The FX level takes the same (its own spread not measured)
RETURN_DIFF_DB, RETURN_SLOPE_DB_H, RETURN_MEAN_N = 4.8, 2.6, 3


def return_series(caps):
    """(Round 32) the captures as qual_soak.py keeps them (first, one per interval: a dict with return_db None for one that failed, last) ->
    (returns_db, times_h) for return_rule"""
    return [c.get("return_db") for c in caps], [None if c.get("t_min") is None else c["t_min"] / 60.0 for c in caps]


def return_rule(returns_db, times_h):
    """(Round 32, BUILD.md 7.37) PASS: every capture there and over RETURN_FLOOR_DB, |mean(last 3) - mean(first 3)| <= RETURN_DIFF_DB and the
    least-squares slope over all captures against their time in hours |slope| <= RETURN_SLOPE_DB_H -> {ok, diff_db, slope_db_per_h, n, why}"""
    out = {"n": len(returns_db), "returns_db": list(returns_db), "times_h": [None if t is None else round(t, 3) for t in times_h],
           "diff_max_db": RETURN_DIFF_DB, "slope_max_db_per_h": RETURN_SLOPE_DB_H, "diff_db": None, "slope_db_per_h": None}
    why = []
    pts = [(t, r) for t, r in zip(times_h, returns_db) if r is not None and t is not None]
    out["judgeable"] = len(pts) == len(returns_db)
    if not out["judgeable"]:
        why.append(f"{len(returns_db) - len(pts)} of {len(returns_db)} capture(s) missing: the return rule is not judgeable for this run")
    if any(r <= RETURN_FLOOR_DB for _, r in pts):
        why.append(f"a return at or under {RETURN_FLOOR_DB} dBFS")
    if len(pts) >= 2:
        k = min(RETURN_MEAN_N, len(pts))
        r = [x for _, x in pts]
        out["diff_db"] = round(sum(r[-k:]) / k - sum(r[:k]) / k, 2)
        t = np.asarray([x for x, _ in pts], float)
        out["slope_db_per_h"] = round(float(np.polyfit(t, np.asarray(r, float), 1)[0]), 2) if np.ptp(t) > 0 else None
        if abs(out["diff_db"]) > RETURN_DIFF_DB:
            why.append(f"mean(last {k}) - mean(first {k}) = {out['diff_db']} dB, over {RETURN_DIFF_DB}")
        if out["slope_db_per_h"] is None or abs(out["slope_db_per_h"]) > RETURN_SLOPE_DB_H:
            why.append(f"the slope {out['slope_db_per_h']} dB/h, over {RETURN_SLOPE_DB_H}")
    else:
        why.append(f"{len(pts)} capture(s): too few")
    out["ok"], out["why"] = not why, why
    return out


def args_problem(a):
    """(Round 32) what the command line lacks for a run: an external-clock run needs its DIN row (7.37 Q1: before each external run)"""
    if a.clock == "ext" and not a.din_row and not a.preflight_only:
        return "--clock ext needs --din-row (7.37 Q1: the DIN clock's 20 s row before each external run, its result recorded)"
    return None


def din_refusal(clock, port):
    """(Round 32) --din-row found no DIN port: an external run is refused (7.37 Q1: the DIN row before each external run), an internal one logs it"""
    if clock == "ext" and not port:
        return "qual_soak: refusing the external run: --din-row found no MIDI output port with DIN in its name (7.37 Q1: the DIN row before each external run)"
    return None


def start_problem(tab, fx="FX", latch=None):
    """(Round 32, 7.37's start: the unit as the previous run's restore left it) no DUB TAPE or REVERB MODES instance left playing (`uses` 0 for ids 1
    and 2); for BASE and REV also no FX latch (135's read before anything: latch 0, nothing latched) and FX LAYER `uses` 0 (FX sets its own latch)"""
    bad = [f"{UG.FX_NAMES.get(x['id'], x['id'])} `uses` {x['uses']}" for x in (tab or []) if x["id"] in (1, 2) and x.get("uses")]
    if fx in ("BASE", "REV"):
        if latch is None:
            bad.append("135 FX_LATCH not answered (the latch cannot be read)")
        elif latch.get("latch") or latch.get("latched"):
            bad.append(f"the FX latch is on ({latch})")
        bad += [f"FX LAYER `uses` {x['uses']}" for x in (tab or []) if x["id"] == 3 and x.get("uses")]
    return ("the unit is not as a restore leaves it: " + ", ".join(bad)) if bad else None


def soak_problems(v, end, clock, restore, left, identical):
    """(Round 32) every pass-mark part that fails, by name (the FX latch is judged beside it); an interval row that raised an error had already reset
    the counters, so its interval is unread: any errored row fails the mark"""
    why = []
    if v["late_halves"]: why.append(f"{v['late_halves']} late halves")
    if v["dac_silences"]: why.append(f"{v['dac_silences']} DAC silences")
    if not v["dub_running_at_end"]: why.append("DUB not running at the end")
    if not v["uses_1_every_row"]: why.append("`uses` not 1 in every row")
    if (v.get("return_rule") or {}).get("judgeable") is False: why.append("the return rule not judgeable: " + "; ".join(v["return_rule"]["why"]))
    elif not v["return_rule_ok"]: why.append("the return rule: " + "; ".join((v.get("return_rule") or {}).get("why") or ["not met"])
                                          + f" ({RETURN_DIFF_DB} dB, {RETURN_SLOPE_DB_H} dB/h, every capture over {RETURN_FLOOR_DB} dB)")
    if clock == "ext" and not v["all_clocks_received"]: why.append("a clock lost")
    if v.get("row_errors"): why.append(f"{v['row_errors']} interval row(s) raised an error (their counters were reset unread)")
    if not end.get("answering_at_end"): why.append("the unit not answering at the end")
    if not (restore and restore.get("verify") == "ok") or left: why.append("the restore not clean")
    if not identical: why.append("the backup objects from 1 up not identical")
    return why


def pass_mark(fx, parts_ok):
    """PASS_MARK from its parts' conjunction; None for a level that is not a qualification row (BASE)"""
    return bool(parts_ok) if LEVELS[fx]["qualifies"] else None


def design_check(nodub, withdub, dub, fires=0):
    """the preflight's verdict from the two AUDIO_STATS reads (worst_us, late), DUB's state at the end and the governor's firings in the
    preflight: (ok, reasons)"""
    why = []
    if fires:
        why.append(f"DUB's governor fired {fires} time(s) during the preflight (an eviction: the load with DUB passed the release line)")
    if nodub["worst_us"] > NODUB_MAX_US:
        why.append(f"the worst half without DUB is {nodub['worst_us']} us, over {NODUB_MAX_US} us (DUB's governor would keep a released DUB out)")
    if not dub.get("running"):
        why.append(f"DUB is not running with its memory at the end of the preflight (state {dub.get('inst1')}, DUB FULL bits {dub.get('dubfull')})")
    return not why, why


def log(o, name="qual"):
    line = json.dumps(o, default=str)
    print(line, flush=True)
    with open(f"{A.out}/{name}-{A.label}.log", "a") as f:
        f.write(line + "\n")


def n7(r, o, k=5): return sum(r[o + j] << (7 * j) for j in range(k))


def order(block):
    cells = [("int", "FX"), ("int", "REV"), ("ext", "FX"), ("ext", "REV")]
    random.Random(20261114 + block).shuffle(cells)
    return cells


def preflight(u, wait, secs, echo_on):
    """the design check (BUILD.md 7.50): secs of the load with DUB off (its worst half), echo_on(), secs with DUB (its worst half and DUB's state at
    the end); the verdict by design_check, printed"""
    dub0 = dubstate(u)
    u.stats(reset=True)
    wait(secs)
    nodub = u.stats()
    echo_on()
    u.stats(reset=True)
    wait(secs)
    withdub = u.stats()
    dub1 = dubstate(u)
    ok, why = design_check(nodub, withdub, dub1, dub1["gov_fires"] - dub0["gov_fires"])
    pre = {"preflight": "DESIGN VALID" if ok else "DESIGN INVALID", "seconds_each": secs, "nodub_worst_us": nodub["worst_us"],
           "nodub_late": nodub["late"], "nodub_max_us": NODUB_MAX_US, "dub_worst_us": withdub["worst_us"], "dub_late": withdub["late"],
           "dub_running": dub1["running"], "dub_state": dub1, "gov_fires_in_preflight": dub1["gov_fires"] - dub0["gov_fires"], "why": why}
    print(f"qual_soak: PREFLIGHT {pre['preflight']}: worst half without DUB {nodub['worst_us']} us (line {NODUB_MAX_US}), with DUB "
          f"{withdub['worst_us']} us, late {nodub['late']} / {withdub['late']}, DUB running {dub1['running']}, governor firings "
          f"{pre['gov_fires_in_preflight']}" + ("" if ok else ": " + "; ".join(why)), flush=True)
    return pre


def tracked(u, path):
    """the unit's req, logging each timed-out request (wall time sent and given up, command, arguments) to path (stab_cap.py's, October 27)"""
    orig = u.req

    def req(cmd, args=(), timeout=3.0):
        t = time.time()
        try:
            return orig(cmd, args, timeout)
        except TimeoutError:
            with open(path, "a") as f:
                f.write(json.dumps({"t_sent": t, "t_gave_up": time.time(), "cmd": cmd, "args": list(args)[:8]}) + "\n")
            raise
    u.req = req
    return u


def retry(f, n=5):
    for _ in range(n):
        try:
            return f()
        except TimeoutError:
            time.sleep(2.0)
    return f()


def dubstate(u):
    r = u.req(72, [0, 7], timeout=3.0)
    f = [n7(r, 1 + 5 * i) for i in range((len(r) - 1) // 5)]
    i1 = dict(zip(("state", "ready", "have", "R", "hold", "run"), f[2:8]))
    return {"schema": r[0], "dubfull": f[0] >> 4, "fxfull": f[0] & 15, "gov_fires": f[1], "inst1": i1,
            "running": i1.get("state") == 2 and i1.get("ready") == 1 and not (f[0] >> 4) & 1}


def clockstats(u, reset=False):
    r = u.req(103, [1 if reset else 0], timeout=3.0)
    return {"pulses": n7(r, 0), "losses": n7(r, 5, 3), "resyncs": n7(r, 8, 3), "gap_ms": n7(r, 11, 3), "missed": n7(r, 14, 3)}


def replies(u, reset=False):
    """the editor's reply counters (0.15.0, AUDIO_STATS [flags, 5], schema 12; ~/fm1-hw/soak/replies.py): dropped, too long, cut, and per command
    requests and replies; None on a firmware without them"""
    try:
        r = u.req(72, [1 if reset else 0, 5], timeout=3.0)
    except TimeoutError:
        return None
    if r[0] != 12:
        return None
    out = {"dropped": n7(r, 1), "long": n7(r, 6), "cut": n7(r, 11), "cmds": {}}
    n, i = n7(r, 16), 21
    for _ in range(n):
        out["cmds"][r[i]] = {"req": n7(r, i + 1, 3), "rep": n7(r, i + 4, 3)}
        i += 7
    if 72 in out["cmds"]:
        out["cmds"][72]["rep"] += 1                      # (this read's own reply: counted after it is sent)
    out["unanswered"] = {c: v["req"] - v["rep"] for c, v in out["cmds"].items() if v["req"] != v["rep"]}
    return out


class PcClock:
    """the PC's MIDI clock over USB at BPM, every clock counted; the longest gap between two sends kept"""
    def __init__(self, send):
        self.send, self.sent, self.gap_max_ms, self.stop_ = send, 0, 0.0, threading.Event()

    def start(self):
        def run():
            dt = 60.0 / (BPM * 24); nxt = time.perf_counter(); last = None
            while not self.stop_.is_set():
                self.send(mido.Message("clock")); self.sent += 1
                now = time.perf_counter()
                if last is not None:
                    self.gap_max_ms = max(self.gap_max_ms, (now - last) * 1e3)
                last = now; nxt += dt
                while (w := nxt - time.perf_counter()) > 0:
                    time.sleep(min(w, 0.002))
        self.send(mido.Message("start"))
        self.th = threading.Thread(target=run, daemon=True); self.th.start()

    def stop(self):
        self.stop_.set(); self.th.join(timeout=2); self.send(mido.Message("stop"))


MUTE_GUARD_S = 0.05                                     # (Round 32) the DAC-silence scan ends this long before a deliberate mute (dac_gaps' context: 1 ms)


def analyse_pair(xa, rate_a, xu, rate_u, mute_from_s=None):
    """(Round 32) mute_from_s: the four tracks muted from there to the recording's end (return_capture): the DAC-silence scan covers only the
    recording before it (less MUTE_GUARD_S), so a tail sinking to the -62 dBFS floor in the mute is not a silence; every other figure is the whole"""
    a, uu = capture.analyse(xa, rate_a), capture.analyse(xu, rate_u)
    if mute_from_s is not None:
        n = max(0, int((mute_from_s - MUTE_GUARD_S) * rate_a))
        sc = capture.analyse(xa[:n], rate_a) if n else None
        a = {k: (dict(v, dac_silences=sc[k]["dac_silences"] if sc else 0) if k.startswith("ch") else v) for k, v in a.items()}
    x = xa[:, 0]
    w = int(rate_a * 0.5)
    win = [float((x[i:i + w].astype("float64") ** 2).mean()) for i in range(0, len(x) - w + 1, w)]
    return {"dac_silences": max(a["ch1"]["dac_silences"], a["ch2"]["dac_silences"]), "usb_holes": uu["ch1"]["dropouts"],
            "peak_dbfs": a["ch1"]["peak_dbfs"], "rms_dbfs": a["ch1"]["rms_dbfs"], "usb_rms_dbfs": uu["ch1"]["rms_dbfs"],
            "playing": round(sum(1 for v in win if v > 1e-6) / max(1, len(win)), 2),
            **({"dac_scan_s": round(max(0.0, mute_from_s - MUTE_GUARD_S), 3)} if mute_from_s is not None else {})}


def expected_end(a, start):
    """(Round 32) the marker's expected end: the preflight's two halves, the DIN row, the warm-up and the minutes, plus SETTLE_S"""
    s = 2 * a.preflight_s + (20.0 if a.din_row else 0.0) + SETTLE_S + (0.0 if a.preflight_only else a.warmup_s + a.minutes * 60.0)
    return start + datetime.timedelta(seconds=s)


def judge(out, res, fx, clock, events):
    """(Round 32) the run's verdict into out: INVALID when the watch saw anything during the run (PASS_MARK not computed: null, not judged);
    else PASS / FAIL from PASS_MARK; NOT JUDGED for BASE, --preflight-only, DESIGN INVALID or an error"""
    if events:
        out["VERDICT"] = "INVALID"
        out["PASS_MARK"] = None
        out["PASS_MARK_not_judged"] = (f"INVALID: {len(events)} thing(s) seen during the run (the first: {events[0]['kind']} {events[0]['name']} "
                                       f"pid {events[0]['pid']} at {events[0]['t_s']} s, {events[0]['phase']}): redo this cell in the next free window")
        out["invalid_events"] = events
        if isinstance(res, dict) and "verdict" in res:  # (the review: for information only, never a mark: the run is redone)
            v = res["verdict"]
            out["for_information_PASS_MARK_fails"] = soak_problems(v, res["end"], clock, out.get("restore"), out.get("left"), out.get("objects_1_up_identical"))
            out["for_information_latch_lost"] = v.get("latch_at_end")
        return out
    if isinstance(res, dict) and "preflight" in res:
        out["preflight"] = res["preflight"]["preflight"]
    elif isinstance(res, dict):
        v = res["verdict"]
        if v.get("latch_at_end"):
            out["PASS_MARK_why_false"] = f"the latch was lost during the run: {v['latch_at_end']}"
        out["PASS_MARK_fails"] = soak_problems(v, res["end"], clock, out["restore"], out["left"], out.get("objects_1_up_identical"))
        out["PASS_MARK"] = pass_mark(fx, not v.get("latch_at_end") and not out["PASS_MARK_fails"])
    pm = out.get("PASS_MARK")
    out["VERDICT"] = "PASS" if pm is True else "FAIL" if pm is False else "NOT JUDGED"
    return out


def run_logs(out_dir):
    """(Round 32) every run in OUT's qual-*.log: [{label, block, clock, fx, preflight_only, verdict, file}] (a log appended twice holds two runs)"""
    import glob
    runs = []
    for f in sorted(glob.glob(os.path.join(out_dir, "qual-*.log"))):
        cur = None
        for line in open(f, errors="replace"):
            try:
                o = json.loads(line)
            except ValueError:
                continue
            if not isinstance(o, dict):
                continue
            if "image" in o and "clock" in o and "fx" in o:
                cur = {"label": o.get("label"), "block": o.get("block"), "clock": o.get("clock"), "fx": o.get("fx"),
                       "preflight_only": bool(o.get("preflight_only")), "verdict": "UNFINISHED", "start": f"{o.get('day')} {o.get('time_of_day')}", "file": f}
                runs.append(cur)
            elif cur is not None and ("VERDICT" in o or ("restore" in o and "timeouts" in o)):
                pm = o.get("PASS_MARK")
                cur["verdict"] = o.get("VERDICT") or ("PASS" if pm is True else "FAIL" if pm is False else "NOT JUDGED")
                if o.get("preflight") and "VERDICT" not in o:
                    cur["preflight_only"] = True
    return runs


def next_cell(out_dir, blocks=(1, 2)):
    """(Round 32) the drawn order (block 1 then 2, each by order()) against OUT's runs: each cell's runs, and the first cell without a PASS or
    FAIL run (an INVALID one is redone; a cell whose last run ended NOT JUDGED or UNFINISHED is named for the lead's look)"""
    runs = run_logs(out_dir)
    cells, nxt, look = [], None, []
    for b in blocks:
        for clock, fx in order(b):
            mine = [r for r in runs if r["block"] == b and r["clock"] == clock and r["fx"] == fx and not r["preflight_only"]]
            done = any(r["verdict"] in ("PASS", "FAIL") for r in mine)
            c = {"block": b, "clock": clock, "fx": fx, "runs": [(r["label"], r["verdict"]) for r in mine], "done": done}
            if mine and not done and mine[-1]["verdict"] in ("NOT JUDGED", "UNFINISHED"):
                look.append(c)
            cells.append(c)
            if nxt is None and not done:
                label = f"Q1-B{b}-{clock}-{fx}-{len(mine) + 1}"
                nxt = {**c, "label": label, "command": f"$PY tools/hw/soak/qual_soak.py {out_dir} {label} --clock {clock} --fx {fx} --block {b}"
                       + (" --din-row" if clock == "ext" else "")}
    other = [(r["label"], r["fx"], r["verdict"]) for r in runs if r["block"] not in blocks or r["fx"] == "BASE" or r["preflight_only"]]
    return {"cells": cells, "next": nxt, "for_the_lead": look, "not_counted": other}


def resolve_ids(u, tool):
    """(Round 32, shared with shimmer_hold.py) every id the load writes, by its label (UG.Ids), into ID; -> (ids, DIV's 1/16 value, VCE's MONO value)"""
    ids = UG.Ids(u, tool)
    ID.update(REV=ids.t("REV"), DLY=ids.t("DLY"), CHO=ids.t("CHO"), DUB=ids.dub(), LEN=ids.t_first("LEN"), DIV=ids.t_first("DIV"),
              CHRD=ids.t_first("CHRD"), VOIC=ids.t_first("VOIC"), VCE=ids.t_first("VCE"), G_BPM=ids.g("BPM"), G_CLK=ids.g("CLK"))
    ID["G_RTYPE"], ID["TYPES"] = ids.reverb_type()
    dn = next(d for d in ids.tp if d["id"] == ID["DIV"])
    div16 = dn["min"] + dn["names"].index("1/16")
    vn = next(d for d in ids.tp if d["id"] == ID["VCE"])
    mono = vn["min"] + vn["names"].index("MONO")
    return ids, div16, mono


def write_load(u, info, rtype_name, div16, mono):
    """(Round 32, shared with shimmer_hold.py) the load (BUILD.md 7.50) written, ids from resolve_ids: everything but DUB's ECHO (the caller turns it on)"""
    # ---- the load (BUILD.md 7.50): VA BASS MONO's bass line, two DRUM-X lanes, track 4 DRUM-X resting (960 B of state, not a MACRO's 11 KB); REVERB 64 everywhere; DUB on track 1 written but ECHO
    va, tr = u.preset_number("MACRO", "VA BASS"), u.preset_number("DRUM-X", "TECHNO RAW")
    nstep = info["nstep"]
    for t, (eng, pn) in enumerate((("MACRO", va), ("DRUM-X", tr), ("DRUM-X", tr), ("DRUM-X", tr))):
        u.preset(t, fm1hw.ENGINES[eng], pn)
        u.mix(t, 0)
        for i in range(nstep):
            note = BASS[i % len(BASS)] if t == 0 else DRUMS.get(t, {}).get(i % 16)
            if note is not None:
                u.step(t, i, (note,))
            else:
                u.step(t, i, (), time_=2)
    for t in range(4):
        u.select(t)
        for p, v in ((ID["REV"], 64), (ID["DLY"], 0), (ID["CHO"], 0)):
            UG.setp(u, p, v)
        for p, v in ((ID["LEN"], 16), (ID["DIV"], div16), (ID["CHRD"], 0), (ID["VOIC"], 0)):
            UG.setp(u, p, v)
        UG.setp(u, ID["DUB"]["ECHO"], 0)
    u.select(0)
    UG.setp(u, ID["VCE"], mono)
    rtype = ID["TYPES"].index(rtype_name)
    for gid, v in ((ID["G_RTYPE"], rtype), (ID["G_BPM"], BPM)):
        if u.get_global(gid) != v:
            u.set_global(gid, v)
    time.sleep(1.5)
    u.select(0)
    UG.write_dub(u, ID["DUB"], {k: v for k, v in DUB_LOAD.items() if k != "ECHO"})     # (the times first: ECHO, the preflight's second half, sizes the line)
    time.sleep(1.5)


def quiet_dir(d):
    """(Round 32) a .trackerignore in a directory of captures: GNOME's localsearch indexed the soak's WAVs at over a core (November 24)"""
    try:
        p = os.path.join(d or ".", ".trackerignore")
        if not os.path.exists(p):
            open(p, "w").close()
    except OSError:
        pass


def return_capture(u, prefix, name, cap_s, wait, keep=False):
    """(Round 32, shared with shimmer_hold.py) cap_s: the load, then the four tracks muted for 2 s (put back after): the effect's return is the
    USB capture's RMS 0.15 .. 1.15 s after the mute; keep: also the USB samples, their rate and the mute's time ("_usb": (x, rate, t_mute))"""
    quiet_dir(os.path.dirname(prefix))
    t_rec = time.monotonic()
    ra = capture.Recorder(f"{prefix}-a4c.wav", "audio4c").start()
    ru = capture.Recorder(f"{prefix}-usb.wav", "usb").start()
    wait(max(1.0, cap_s - 2.0))
    t_mute = time.monotonic() - t_rec
    for t in range(4):
        u.mix(t, 1)
    wait(2.0)
    for t in range(4):
        u.mix(t, 0)
    xa, rate_a = ra.stop(); xu, rate_u = ru.stop()
    m = xu.mean(axis=1)
    seg = m[int((t_mute + 0.15) * rate_u):int((t_mute + 1.15) * rate_u)]
    pre = m[int(0.5 * rate_u):int(max(0.6, t_mute - 0.1) * rate_u)]
    ret = {"name": name, "return_db": round(float(20 * np.log10(max(np.sqrt(np.mean(seg ** 2)) if len(seg) else 0.0, 1e-9))), 2),
           "playing_rms_db": round(float(20 * np.log10(max(np.sqrt(np.mean(pre ** 2)) if len(pre) else 0.0, 1e-9))), 2),
           "mute_at_s": round(t_mute, 3), **analyse_pair(xa, rate_a, xu, rate_u, mute_from_s=t_mute), "fx_table": UG.fx_table(u)}
    if keep:
        ret["_usb"] = (xu, rate_u, t_mute)
    return ret


def main():
    global A
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", nargs="?"); ap.add_argument("label", nargs="?")
    ap.add_argument("--order", type=int, help="print a block's order and exit")
    ap.add_argument("--next", action="store_true", help="(Round 32) OUT's runs against the drawn order: the next cell to run")
    ap.add_argument("--clock", choices=("int", "ext"))
    ap.add_argument("--fx", choices=tuple(LEVELS))
    ap.add_argument("--minutes", type=float, default=120.0)
    ap.add_argument("--period-min", type=float, default=None, help="default 10 (a third of --minutes when that is under 30)")
    ap.add_argument("--sample-s", type=float, default=20.0)
    ap.add_argument("--warmup-s", type=float, default=None, help="default 120 (30 when --minutes is under 30)")
    ap.add_argument("--cap-s", type=float, default=10.0)
    ap.add_argument("--din-row", action="store_true")
    ap.add_argument("--block", type=int, default=None)
    ap.add_argument("--preflight-s", type=float, default=60.0, help="each half of the preflight: the load without DUB, then with it (default 60)")
    ap.add_argument("--preflight-only", action="store_true", help="the preflight, then the restore: nothing timed")
    A = ap.parse_args()
    if A.order is not None:
        print(json.dumps({"block": A.order, "order": order(A.order)}))
        return 0
    if A.next:
        if not A.out:
            ap.error("--next needs OUT")
        n = next_cell(A.out)
        for c in n["cells"]:
            print(f"block {c['block']} {c['clock']:3} {c['fx']:3}: {'done' if c['done'] else 'to run'}  {c['runs']}")
        for c in n["for_the_lead"]:
            print(f"for the lead: block {c['block']} {c['clock']} {c['fx']}: the last run ended {c['runs'][-1][1]}")
        print("next: " + (n["next"]["command"] if n["next"] else "none: every cell has a PASS or FAIL run"))
        print(json.dumps(n, default=str))
        return 0
    if not (A.out and A.label and A.clock and A.fx):
        ap.error("OUT LABEL --clock --fx are needed (or --order BLOCK)")
    if args_problem(A):
        ap.error(args_problem(A))
    short = A.minutes < 30
    A.period_min = A.period_min if A.period_min is not None else (max(1.0, A.minutes / 3) if short else 10.0)
    A.warmup_s = A.warmup_s if A.warmup_s is not None else (30.0 if short else 120.0)
    os.makedirs(A.out, exist_ok=True)
    quiet_dir(A.out)                                     # (before any WAV is written there: not indexed)
    tmo = f"{A.out}/timeouts-{A.label}.jsonl"
    mcap = f"{A.out}/midicap-{A.label}.jsonl"
    g = UG.Guard("qual_soak", A.out, A.label)
    st = {"clk": None, "midicap": None, "restarts": 0, "row_errors": 0, "din": None, "events": []}

    # ---- (Round 32, BUILD.md 7.37) the PC watched from before the backup, the marker written
    def term(*_):
        raise KeyboardInterrupt("SIGTERM")
    import signal
    signal.signal(signal.SIGTERM, term)                  # (before the marker: a SIGTERM from here on reaches the finally that removes it)
    signal.signal(signal.SIGHUP, term)                   # (the review: a closed terminal too)
    W = RW.Watch(proc=WATCH_PROC, locks=WATCH_LOCKS, jump_state=WATCH_JUMP)
    busy = W.start_check()
    if busy:
        log({"refused": "the PC is not quiet at the start", "seen": busy})
        raise SystemExit("qual_soak: refusing to run: the PC is not quiet (BUILD.md 7.37): "
                         + "; ".join(f"{x['kind']} {x['name']} pid {x['pid']} ({x['cmdline'][:60]})" for x in busy))
    t_start = datetime.datetime.now()
    M = RW.Marker(MARKER_PATH, proc=WATCH_PROC)

    def seen(ev):
        print(f"qual_soak: RUN INVALID: {ev['kind']} {ev['name']} pid {ev['pid']} ({ev['cmdline'][:80]}), started {ev['start']}, seen {ev['t_s']} s "
              f"into the run ({ev['phase']}): the run goes on to its end and its restore (Ctrl-C ends it now; the restore runs)", flush=True)
        log({"watch_event": ev})
    W.on_event = seen
    W.phase = "backup"

    def stop_transport():
        c, st["clk"] = st["clk"], None
        if c:
            c.stop_.set()                                 # (the clock thread ends; the guard's own first step sends MIDI Stop on its link)
            try:
                c.stop()
            except Exception:
                pass
        try:
            g.u.req(74, [3])
        except TimeoutError:
            pass
    g.on_restore.append(("the soak's transport", stop_transport))
    st["latched"] = False

    arm_latch_release(g, st, log)                        # (Round 32) let go on every exit after the latch, inside or outside the guard

    def body(u):
        try:
            return run_body(u)
        finally:
            st["events"] = W.stop()                       # (the watch ends with the run's body: the restore after it is not the run)
            W.phase = "restore"

    def run_body(u):
        W.phase = "setup"
        tracked(u, tmo)
        info = u.info()
        gl = governor_line()                              # (before anything is written: a changed governor refuses here)
        ids, div16, mono = resolve_ids(u, "qual_soak")
        tab = UG.fx_table(u)
        latch0 = fx_latch(u, (7,)) if A.fx in ("BASE", "REV") else None    # (Round 32) read only: a latch left on would play under BASE and REV
        mods = u.modules()
        if A.fx == "BASE":
            print(f"qual_soak: {BASE_NOTE}", flush=True)
        lv = LEVELS[A.fx]
        want = {1: "DUB TAPE", lv["module"]: UG.FX_NAMES[lv["module"]]}
        for mid, nm in want.items():
            if (UG.fx_row(tab, mid) or {}).get("state") != 7:
                raise SystemExit(f"qual_soak: refusing to run: {nm} (module id {mid}) is not registered on the unit (FX_TABLE {tab}); level {A.fx} needs it")
        if A.fx == "FX":                                  # (Round 32) GLITCH latched by the script (135 FX_LATCH), after the backup, before anything is saved or the preflight
            st["latched"] = True                          # (set first: a reply lost after the unit latched is still let go in the restore)
            lr, tab = latch_glitch(u)
            log({"latch": lr, "fx_table_after_latch": tab})
        lp = latch_problem(A.fx, tab)
        if lp:
            raise SystemExit(f"qual_soak: refusing to run: level FX: the run refuses to start unless FX_TABLE shows `uses` 1 for id 3: {lp}. To do: {LATCH_STEPS}")
        if A.fx == "REV" and "SHIMR" not in ID["TYPES"]:
            raise SystemExit(f"qual_soak: refusing to run: the reverb TYPE has no SHIMR ({ID['TYPES']})")
        if A.fx == "REV" and (UG.fx_row(tab, 3) or {}).get("state") == 7:
            print("qual_soak: note: FX LAYER is registered too (7.37's REV level has REVERB MODES in its place): logged, not refused", flush=True)
        now = datetime.datetime.now()
        sp = start_problem(tab, A.fx, latch0)
        if sp:
            raise SystemExit(f"qual_soak: refusing to run: {sp} (7.37: every run starts from the unit as the previous run's restore left it)")
        head = {"image": UG.image_identity(u), "note": BASE_NOTE if A.fx == "BASE" else None, "label": A.label, "version": info["version"], "clock": A.clock, "fx": A.fx, "block": A.block, "preflight_only": A.preflight_only, "day": now.strftime("%Y-%m-%d %A"),
                "time_of_day": now.strftime("%H:%M"), "minutes": A.minutes, "period_min": A.period_min, "sample_s": A.sample_s, "warmup_s": A.warmup_s,
                "ids": ids.found, "types": ID["TYPES"], "fx_table": tab, "modules": mods, "pack": u.pack_state(), "backup": g.backup, "governor": gl}
        log(head)
        saved = g.save(bank=BANK)
        log({"saved": saved})
        st["midicap"] = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "midicap.py"), mcap])
        r0 = replies(u, True)
        log({"replies_reset": r0 is not None})
        write_load(u, info, lv["rtype"], div16, mono)
        # ---- the DIN row (a check before an external run)
        if A.din_row:
            port = next((n for n in mido.get_output_names() if "DIN" in n), None)
            if not port:
                st["din"] = {"run": False, "why": "no output port with DIN in its name"}
                log({"din_row": "no output port with DIN in its name: not run"})
                if din_refusal(A.clock, port):
                    raise SystemExit(din_refusal(A.clock, port))
            else:
                u.set_global(ID["G_CLK"], 2); clockstats(u, True)
                with mido.open_output(port) as o:
                    c = PcClock(o.send); c.start(); time.sleep(20.0); c.stop()
                time.sleep(0.5)
                cs = clockstats(u)
                st["din"] = {"run": True, "port": port, "sent": c.sent, "received": cs, "all_received": cs["pulses"] == c.sent, "send_gap_max_ms": round(c.gap_max_ms, 1)}
                log({"din_row": st["din"]})
        # ---- the transport
        if A.clock == "ext":
            u.set_global(ID["G_CLK"], 1); clockstats(u, True)
            st["clk"] = PcClock(u.send); st["clk"].start()
        else:
            if u.get_global(ID["G_CLK"]) != 0:
                u.set_global(ID["G_CLK"], 0)
            r = u.req(74, [1, 1, BANK, BANK, BANK, BANK, 16]); assert r[1] == 0, ("chain set", r)
            r = u.req(74, [2]); assert r[1] == 0, ("chain start", r)
        t0 = time.monotonic()

        def poll():
            if A.clock == "ext":
                return
            try:
                if not u.req(74, [0])[3]:
                    u.req(74, [2]); st["restarts"] += 1
            except TimeoutError:
                log({"t_min": round((time.monotonic() - t0) / 60, 2), "error": "no reply to the chain query"})

        def wait(secs):
            e = time.monotonic() + secs
            while time.monotonic() < e:
                poll(); time.sleep(0.5)

        caps = []                                         # (Round 32) every return capture in order, a failed one kept as return_db None

        def ret_capture(name):
            """cap-s: the load, then the four tracks muted for 2 s: the effect's return after the mute (return_capture); an error is recorded
            (return_db None: the rule sees the capture missing), never raised: the row it belongs to is kept"""
            t_min = round((time.monotonic() - t0 - A.warmup_s) / 60, 2)
            try:
                ret = return_capture(u, f"{A.out}/{A.label}-{name}", name, A.cap_s, wait)
            except Exception as e:
                st["capture_errors"] = st.get("capture_errors", 0) + 1
                ret = {"name": name, "return_db": None, "dac_silences": 0, "usb_holes": 0, "error": repr(e)[:200]}
            ret["t_min"] = t_min
            caps.append(ret)
            log(ret)
            return ret

        # ---- the preflight: the load without DUB, then with it; DESIGN INVALID stops here (the guard's restore follows)
        W.phase = "preflight"
        pre = preflight(u, wait, A.preflight_s, lambda: UG.setp(u, ID["DUB"]["ECHO"], DUB_LOAD["ECHO"]))
        log(pre)
        ok, why = pre["preflight"] == "DESIGN VALID", pre["why"]
        if not ok:
            raise SystemExit("qual_soak: DESIGN INVALID: " + "; ".join(why) + ": nothing more is run")
        if A.preflight_only:
            return {"preflight": pre}
        t0 = time.monotonic()
        W.phase = "warm-up"
        wait(A.warmup_s)
        u.stats(reset=True)
        f0 = u.trk_off()["failures"]
        W.phase = "capture first"
        first = ret_capture("cap-first")
        W.phase = "intervals"
        rows, nxt, last_fail = [], A.period_min * 60.0, f0
        end_s = A.minutes * 60.0
        while (el := time.monotonic() - t0 - A.warmup_s) < end_s - max(A.cap_s + 5.0, 15.0):
            poll()
            if el >= nxt:
                nxt += A.period_min * 60.0
                try:
                    si = u.stats(); u.stats(reset=True)
                    ra = capture.Recorder(f"{A.out}/{A.label}-s{len(rows):02d}-a4c.wav", "audio4c").start()
                    ru = capture.Recorder(f"{A.out}/{A.label}-s{len(rows):02d}-usb.wav", "usb").start()
                    wait(A.sample_s)
                    s = u.stats()
                    xa, rate_a = ra.stop(); xu, rate_u = ru.stop()
                    fl = u.trk_off()["failures"]
                    tabn = UG.fx_table(u)
                    row = {"t_min": round(el / 60, 1), "interval_worst_us": si["worst_us"], "interval_late": si["late"], "worst_us": s["worst_us"], "late": s["late"],
                           **analyse_pair(xa, rate_a, xu, rate_u), "dub": dubstate(u), "fx_uses": {UG.FX_NAMES.get(x["id"], x["id"]): (x["state"], x["uses"]) for x in tabn or []},
                           "take_failures": fl - last_fail, "chain_restarts": st["restarts"], "resends": u.retries,
                           "timeouts_so_far": sum(1 for _ in open(tmo)) if os.path.exists(tmo) else 0}
                    last_fail = fl
                    if st["clk"]:
                        row.update(clock=clockstats(u), clocks_sent=st["clk"].sent, send_gap_max_ms=round(st["clk"].gap_max_ms, 1))
                    # (Round 32, BUILD.md 7.37, the owner's decision of November 24) the muted-tail return at every interval, after the row's reads
                    rr = ret_capture(f"cap-s{len(rows):02d}")
                    row["return"] = {k: rr.get(k) for k in ("t_min", "return_db", "playing_rms_db", "mute_at_s", "dac_silences", "usb_holes", "error")}
                    rows.append(row); log(row)
                    json.dump(rows, open(f"{A.out}/rows-{A.label}.json", "w"), indent=1, default=str)
                except Exception as e:
                    st["row_errors"] += 1                # (the counters were reset at the row's start: this interval is unread)
                    if len(caps) < len(rows) + 2:         # (its return capture not taken: the rule sees it missing)
                        caps.append({"name": f"cap-s{len(rows):02d}", "return_db": None, "dac_silences": 0, "usb_holes": 0, "t_min": round(el / 60, 2),
                                     "error": "the interval row raised before its capture"})
                    log({"t_min": round(el / 60, 2), "error": repr(e)[:200], "row_errors": st["row_errors"]})
            time.sleep(0.5)
        W.phase = "capture last"
        last = ret_capture("cap-last")
        W.phase = "end"
        while time.monotonic() - t0 - A.warmup_s < end_s:
            poll(); time.sleep(0.5)
        si = u.stats()
        end = {"answering_at_end": retry(lambda: u.info()["version"]), "last_interval_worst_us": si["worst_us"], "last_interval_late": si["late"],
               "dub_at_end": retry(lambda: dubstate(u)), "fx_table_at_end": UG.fx_table(u), "chain_restarts": st["restarts"],
               "take_failures_total": u.trk_off()["failures"] - f0}
        if st["clk"]:
            st["clk"].stop()
            time.sleep(0.5)
            cs = retry(lambda: clockstats(u))
            end.update(clock_at_end=cs, clocks_sent=st["clk"].sent, send_gap_max_ms=round(st["clk"].gap_max_ms, 1), all_clocks_received=cs["pulses"] == st["clk"].sent)
            st["clk"] = None
        else:
            u.req(74, [3])
        end["replies_end"] = replies(u)
        log(end)
        mid = lv["module"]
        uses_ok = all((r.get("fx_uses", {}).get(UG.FX_NAMES[mid]) or (0, 0))[1] == 1 for r in rows)
        late = sum(r["interval_late"] for r in rows) + end["last_interval_late"]
        rule = return_rule(*return_series(caps))
        verdict = {"late_halves": late, "worst_us": max([r["interval_worst_us"] for r in rows] + [end["last_interval_worst_us"]]),
                   "dac_silences": sum(r["dac_silences"] for r in rows) + sum(c["dac_silences"] for c in caps),
                   "usb_holes": sum(r["usb_holes"] for r in rows), "dub_running_at_end": end["dub_at_end"]["running"],
                   "uses_1_every_row": uses_ok, "return_first_db": first["return_db"], "return_last_db": last["return_db"],
                   "return_rule_ok": rule["ok"], "return_rule": rule, "return_captures": len(caps), "return_capture_errors": st.get("capture_errors", 0), "all_clocks_received": end.get("all_clocks_received"),
                   "row_errors": st["row_errors"], "din_row": st["din"],
                   "take_failures": end["take_failures_total"], "dub_gov_fires_end": end["dub_at_end"]["gov_fires"],
                   "latch_at_end": latch_problem(A.fx, end["fx_table_at_end"])}
        if verdict["latch_at_end"]:
            print(f"qual_soak: THE LATCH WAS LOST during the run: {verdict['latch_at_end']}: PASS_MARK false", flush=True)
        log({"pass_mark_parts": verdict})
        return {"rows": rows, "end": end, "verdict": verdict}

    res, err = None, None
    st["claimed"] = False
    try:
        stale = M.claim({"label": A.label, "out": os.path.abspath(A.out), "clock": A.clock, "fx": A.fx, "block": A.block,
                         "start": t_start.isoformat(timespec="seconds"), "expected_end": expected_end(A, t_start).isoformat(timespec="seconds")})
        if stale is not None:
            print(f"qual_soak: a stale {MARKER_PATH} replaced (its soak is gone): {stale}", flush=True)
            log({"marker_stale_replaced": stale})
        st["claimed"] = True                             # (the review: the marker is written only inside the try whose finally removes it)
        W.start(WATCH_S)
        log({"lock_mtimes_at_start": W.lock_mtimes})
        res = UG.run_guarded(g, body)
    except BaseException as e:                           # (the restore has run: the timeouts and the backups are still read below)
        err = e
        log({"error": repr(e)[:300]})
    finally:
        st["events"] = W.stop() if not st["events"] else st["events"]
        if M.release():
            log({"marker_removed": MARKER_PATH})
        if st["midicap"]:
            st["midicap"].terminate()
            try:
                st["midicap"].wait(timeout=5)
            except subprocess.TimeoutExpired:
                st["midicap"].kill()
    if not st["claimed"]:                                # (refused before the marker was ours: another live soak; nothing ran)
        raise err
    # ---- after the restore: the editor timeouts by side, the backup objects compared
    out = {"restore": getattr(g, "verified", None), "left": g.left}
    tos = [json.loads(x) for x in open(tmo)] if os.path.exists(tmo) else []
    cap = [json.loads(x) for x in open(mcap) if '"cmd"' in x] if os.path.exists(mcap) else []
    rep_end = (res or {}).get("end", {}).get("replies_end") if isinstance(res, dict) else None
    sides = []
    for t in tos:
        inwin = [c for c in cap if c["cmd"] == t["cmd"] and t["t_sent"] <= c["t"] <= t["t_gave_up"]]
        late = [c for c in cap if c["cmd"] == t["cmd"] and t["t_gave_up"] < c["t"] <= t["t_gave_up"] + 0.25]
        if inwin:
            side = "PC SIDE: reached ALSA in time, the tool's client lost it"
        elif late:
            side = f"LATE: reached ALSA {late[0]['t'] - t['t_sent']:.2f} s after the send"
        elif rep_end and str(t["cmd"]) not in {str(k) for k in rep_end.get("unanswered", {})}:
            side = "NEVER REACHED ALSA, the unit counted every request of this command answered: lost on the USB path below ALSA"
        else:
            side = "NEVER REACHED ALSA: the unit did not answer it (or the USB path below ALSA lost it)"
        sides.append({**t, "side": side})
    out["timeouts"] = {"n": len(tos), "by_side": {k: sum(1 for s in sides if s["side"].startswith(k)) for k in ("PC SIDE", "LATE", "NEVER")}, "each": sides,
                       "capture_frames": len(cap)}
    if g.backup and os.path.exists(g.backup):
        after = os.path.join(A.out, f"backup-after-{A.label}-{datetime.datetime.now():%Y%m%d-%H%M%S}.json")
        r = subprocess.run(["node", os.path.join(HW, "oc_install.mjs"), "backup", after], env=dict(os.environ, PYTHON=sys.executable))
        if r.returncode == 0 and os.path.exists(after):
            b0 = {o["id"]: (o["size"], o["crc"]) for o in json.load(open(g.backup))["objects"]}
            b1 = {o["id"]: (o["size"], o["crc"]) for o in json.load(open(after))["objects"]}
            diff = {k: (b0.get(k), b1.get(k)) for k in set(b0) | set(b1) if k != 0 and b0.get(k) != b1.get(k)}
            out["objects_1_up_identical"] = not diff
            out["objects_differing"] = diff
        else:
            out["objects_1_up_identical"] = None
    if A.fx == "BASE":
        out["note"] = BASE_NOTE
    judge(out, res, A.fx, A.clock, st["events"])
    log(out)
    print(f"qual_soak: VERDICT {out['VERDICT']}" + (f": {out['PASS_MARK_not_judged']}" if out["VERDICT"] == "INVALID" else ""), flush=True)
    if A.fx == "BASE":
        print(f"qual_soak: {BASE_NOTE}", flush=True)
    if isinstance(err, KeyboardInterrupt):
        raise err
    return 0 if err is None else 1


if __name__ == "__main__":
    sys.exit(main())
