#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Kerem Kilic (Ellic Studio)
"""The sequencer test's bench cells (seqtest.py --list: rec, ctl), on an OC_HW_TEST image (the test surface, editor command 108, arms REC, opens
the pattern's sheet and edits the tracker; a published build has no command 108 and this script refuses to run there).

  rectest.py OUT LABEL [--cell rec|ctl] [--reps 2] [--passes 8]

rec (Round 11, BUILD.md 7.22): one replicate: track 1 MACRO VA BASS in POLY on bank 8 (index 7), REC armed by the surface, eight notes played in
over USB MIDI on channel 1 at planned times (the first note starts the transport: it is step 0's onset), the take stopped by PLAY, REC
disarmed; the recorded events read back through the surface (onset in 1/65536 of a step) against what was sent; SLIDE set on step 9
(0-based, SLIDE_STEP: the cell right before the 60's at 10 while the 48 still sounds; Round 32, the lead's call: r11 set it on step 8, the
48's own cell, and the recorded 60 never took the 48's voice) through the tracker's FX column (KNOB 2 the column, KNOB 3 the effect, KNOB 4 on); the bank heard back through the chain for PASSES
passes: every recorded onset sounds at its recorded time, the overlapping pair (36 held across step 10, 48 played at 10.0) glides and does
not retrigger.

ctl (Round 31, BUILD.md 7.37 Q2's control-note cell, 7.50): DUB TAPE's recorded control notes (OC_CTL_REC 1: KICK, HOLD, DIVE and RISE, MIDI
CC 18 .. 21, recorded as flagged timed notes on a DUB track that is selected and recording: dub_keys.h dubk_ctl_rec) at their recorded
places, as recorded, after SHIFT RIGHT, after SHIFT LEFT (back) and after REVERSE (Round 25's rules: seq_tools.c, recording.c
recording_ctl_target). A control note makes no onset of its own: it acts on DUB's output. So the music is a steady one: track 1 MACRO VA
BASS, MONO, a sustained C3 on every step tied by SLIDE (no retrigger), DUB on it (FEEDBACK 25, SEND 100, FILTER 64, both taps 1/32 = 62.5 ms,
SPRING 64, SPEED 64, SYNC, DRIVE 0, WOW 0, ECHO 100 last); track 2 KICK 909 on step 1 only (the grid's reference: it is not on the DUB
track, so no tool moves it); tracks 3 and 4 silent; sends 0. Against that steady output each control changes DUB's return: KICK kicks the
spring tank (a burst), HOLD sets the loop's feedback to 1.00 (the return builds), DIVE and RISE move the tape an octave (the return's pitch
glides and beats against the dry note).
  The response: the capture's envelope (5 ms hops of 10 ms, full band and above 1.5 kHz) against the same pass position of a BASELINE run (the
  same music with no control note, played first: its per-position median over the passes), the deviation the larger of the two bands' |dB|
  differences; the threshold max(3 dB, the baseline's own 99th percentile deviation + 2 dB). A control is HEARD in a pass when the deviation
  stays over the threshold for 15 ms starting within -0.2 .. +0.9 step of its expected step, and EARLY when it does so in the step before
  (-1.0 .. -0.2): a control note that did not move with the tool plays a step early or late, so it shows as early or missing.
  The take (the POSITIVE CONTROL): CLK USB, REC armed by the surface while stopped, the PC's MIDI Start and clock (120 BPM), a first pass with
  nothing (DUB's loop fills from silence), the four CCs sent in the second pass at 0.3 step into steps 3, 7, 11 and 15 (1-based; 0-based 2, 6, 10, 14: KICK 0.25 step, the others 0.6 step: every gate ends
  inside its step, so REVERSE's l is 1 and step a lands on 15 - a), REC tapped off at its 15.6 steps, a third pass, Stop. The live responses in the
  take's second pass must be HEARD by the same detector at the same places: if not, the detector is NOT PROVEN for that control and its
  playback results are reported but not judged.
  The playbacks (each PASSES passes through the chain, the first pass not judged): P0 as recorded (expected steps 2, 6, 10, 14), P1 after
  SHIFT RIGHT (3, 7, 11, 15), P2 after SHIFT LEFT (2, 6, 10, 14), P3 after REVERSE (13, 9, 5, 1). The tools through the surface: the TRACKER
  page, track 1 selected, OCT+ held 1.1 s (the pattern's sheet), KNOB 2 to the row, OCT+ (the screen must then say SHIFTED RIGHT / SHIFTED
  LEFT / REVERSED). A control passes a playback when HEARD and not EARLY in every judged pass but at most one in eight (slide_checks' rule).
  The cleanup: the sheet's Clear pattern (and its question, OCT+) empties track 1's bank 8 with the take; the drone steps written again; a
  last run (the NEGATIVE CONTROL after the clear) must hear no control at the reversed places. Then the guard's restore.

(Round 32, r32-rect: Q2's bench run of November 27 on the candidate b00462b6, gate2/q2bench) THE SHEET BY ITS ROWS' NAMES: the pattern's sheet
moves one row per UI frame whatever the knob's count (ui_popup.c sheet_input: pop.sel +/- 1, clamped), so the r11 form "KNOB 2 -10, then +row"
moved one row each way and Clear pattern ran Shift right (the notice SHIFTED RIGHT, the take left). Now the rows are read from the firmware's
own SHEET_PATTERN (ui_popup.c), the knob is turned one detent at a time (KNOB_GAP_S apart: no two in one frame) from the nearer end (the clamp
makes the end exact), and the screen's notice is read after each OCT+: a row that acts at once must say its own word (SHIFTED RIGHT, ...); a row
with a question (Clear pattern, Clear motion) must leave the notice as it was at the first OCT+ (else another row ran, or it refused: nothing
more is pressed) and say its word at the second; Clear pattern is judged by the bank read back empty too. THE PAGES by their titles, read
from the candidate once and kept (a page is checked by its title at each use); the surface's state-setting requests are asked again when a
reply is lost (hw_test.py: the ctl run ended on one lost reply of a page select). EVERY FAILED ROW SAYS WHY. THE EXTRA ONSETS (rec) are
classified: inside a recorded note's sounding span (the detector's re-triggers on a held low note: Nov 27's 233 were all there) or outside.

SAFETY: unit_guard.py (a complete backup first, autosave held off, the step-exact restore read back). The take's control notes are not
visible over any surface (recording.c recording_active leaves control notes out of NOTES' list, hence out of command 108 op 6), so the cells
refuse to run unless track 1's bank 8 is empty before (no step, no visible recorded note, no motion): Clear pattern then takes only the
test's own take. ROUT must be CH1-4 (set for the run if not, put back).
"""
import argparse
import json
import math
import os
import sys
import time
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np                                      # noqa: E402
import mido                                             # noqa: E402
import fm1hw, capture, hw_test                          # noqa: E402
from fm1hw import v14                                   # noqa: E402
import seqtest as S                                     # noqa: E402
import unit_guard as UG                                 # noqa: E402

STEP_S, NSTEP, BANK = S.STEP_S, S.NSTEP, S.BANK
PASS_S = NSTEP * STEP_S
# rec: (time in steps, notes, length in steps)
PLAN = [(0.0, (36,), 0.5), (2.25, (60,), 0.5), (4.5, (62,), 0.5), (6.75, (64,), 0.5), (9.0, (48,), 1.4), (10.0, (60,), 0.5), (12.0, (48, 52, 55), 0.5), (14.0, (67,), 0.5)]
# (Round 32, the lead's call, BUILD.md 7.37) the 48 played in step 9 (the SLIDE cell: recording.c recording_slide_in takes only a note recorded in
# the cell before), held 1.4 steps into step 10 where the 60 is, ending at 10.4 as r11's 48 at 8.0 for 2.4 did
STOP_AT = 15.6
SLIDE_STEP = 9                                           # (Round 32, the lead's call, BUILD.md 7.37) the plan's cell before the 60 at step 10 (recording.c recording_slide_in:
                                                         # the cell before has SLIDE); (the owner, November 28) the cell set is the one the take recorded the 48 in (slide_cell)
SLIDE_OLD, SLIDE_NEW, SLIDE_AT = 48, 60, 10.0            # the pair: the 48 held into the 60's cell, the 60 played at step 10
# (the owner, November 28, BUILD.md 7.37) the glide judged by its pitch path: the fundamental's slope from +10 to +40 ms after the 60's own time
# within +/-20 % of the spec's 46 ms an octave (core.h:174), the target within 0.25 semitone by +70 ms; no retrigger (the no-onset check)
SLIDE_MS_OCT, SLIDE_TOL, SLOPE_MS, TARGET_ST, TARGET_BY_MS, PITCH_WIN_S = 46.0, 0.20, (10, 40), 0.25, 70, 0.020
# ctl: (name, CC, 0-based step, onset in the step, length in steps)
CTL = [("KICK", 18, 2, 0.3, 0.25), ("HOLD", 19, 6, 0.3, 0.6), ("DIVE", 20, 10, 0.3, 0.6), ("RISE", 21, 14, 0.3, 0.6)]
CTL_DISARM = 15.6
# (the owner, November 28, BUILD.md 7.37: fixed) the early call's margin over the baseline threshold: the step onset inside the early window measured
# over both bench runs' 42 passes at most +0.01 dB over the threshold, sd 0.35 dB: +0.01 + 3 x 0.35, rounded up; the weakest real KICK 6.16 dB
EARLY_MARGIN_DB = 1.1
CTL_JUDGED = ("KICK",)                                   # (the owner, November 28, BUILD.md 7.37) ctl is accepted on KICK alone: a stated limit
CTL_LIMIT = ("HOLD, DIVE and RISE are not judged by this gate (no detector proven for them): they are on the owner's hands-on list for his first "
             "session with Release 3, their detectors on the tools backlog (BUILD.md 7.37, the owner's decision of November 28)")
OUT = LABEL = None


def log(o):
    line = json.dumps(o); print(line, flush=True)
    with open(f"{OUT}/rectest-{LABEL}.log", "a") as f: f.write(line + "\n")


def armed(u): return u.tracks()[1][0]["armed"]


REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KNOB_GAP_S = 0.08                                        # (Round 32) one detent at a time, this far apart: the sheet moves one row a frame
CONFIRM_ROWS = ("Clear pattern", "Clear motion")         # (ui_popup.c: rows with a question, cf_refused / confirm_open)
ROW_WORD = {"Quantize": "NOTES QUANTIZED", "Shift right": "SHIFTED RIGHT", "Shift left": "SHIFTED LEFT", "Reverse": "REVERSED",
            "Clear pattern": "PATTERN CLEARED", "Clear motion": "MOTION CLEARED"}   # note_tools.c, seq_tools.c seq_tool_ui, ui_input.c seq_clear_now / dq_do


def sheet_rows(src=None):
    """(Round 32) the pattern's sheet's rows, in order, from the firmware's own source (ui_popup.c SHEET_PATTERN)"""
    import re
    txt = open(src or os.path.join(REPO, "firmware", "src", "ui_popup.c"), encoding="latin-1").read()
    m = re.search(r"static const sheet_row_t SHEET_PATTERN\[\]\s*=\s*\{(.*?)\};", txt, re.S)
    if not m:
        raise SystemExit("rectest: SHEET_PATTERN not found in ui_popup.c: the sheet's rows are unknown")
    rows = re.findall(r'\{\s*"([^"]+)"', m.group(1))
    if "Clear pattern" not in rows:
        raise SystemExit(f"rectest: the pattern's sheet has no Clear pattern row: {rows}")
    return rows


def find_page(s, title):
    """(Round 32) the candidate's page with this title: scanned once (op 4 over the indices the firmware takes; a refused index is not a
    page), then kept; at each use the reply's title is checked and the scan made again if it moved"""
    cache = s.__dict__.setdefault("pages", {})
    if title in cache:
        return cache[title]
    for n in range(0, 127):
        try: r = s.page(n)
        except SystemExit: continue
        cache.setdefault(r["title"].strip().upper(), n)
        if r["title"].strip().upper() == title:
            return n
    return None


def open_page(s, title):
    """the page by its title (find_page), its title read back; SystemExit when the candidate has none"""
    pg = find_page(s, title)
    if pg is not None:
        r = s.page(pg)
        if r["title"].strip().upper() == title:
            return pg, r
        s.pages.clear(); pg = find_page(s, title)
        if pg is not None:
            r = s.page(pg)
            if r["title"].strip().upper() == title:
                return pg, r
    raise SystemExit(f"rectest: no {title} page on this image (pages seen: {sorted(getattr(s, 'pages', {}))})")


def goto_row(s, rows, name, gap=KNOB_GAP_S):
    """KNOB 2 one detent at a time: past the nearer end (the clamp makes it exact), then back to the row"""
    i, n = rows.index(name), len(rows)
    top = i <= (n - 1) // 2
    for _ in range(n + 2):
        s.turn("K2", -1 if top else 1); time.sleep(gap)
    k = i if top else n - 1 - i
    for _ in range(k):
        s.turn("K2", 1 if top else -1); time.sleep(gap)
    return {"row": name, "index": i, "from": "top" if top else "bottom", "detents_back": k}


def surface_on(u):
    """the test surface over the guard's own link (one client on the port); SystemExit on a published build (no command 108)"""
    try:
        r = u.req(hw_test.CMD, [0], timeout=1.5)
    except TimeoutError:
        raise SystemExit("rectest: no reply to command 108: this is not an OC_HW_TEST image (the bench cells need one)")
    s = hw_test.Surface.__new__(hw_test.Surface)
    s.u, s.map = u, hw_test.parse(r)
    return s


def read_back(s, track=0):
    ev = []
    for st in range(NSTEP):
        for e in s.events(track, st): ev.append(dict(step=st, **e))
    return ev


def pattern_sheet(s, u, name):
    """(Round 32) the pattern's sheet on TRACKER, its row by name (sheet_rows): OCT+ held 1.1 s opens it (the hold is 700 ms), goto_row,
    OCT+ does it; a row with a question asks (OCT+ again only when the first OCT+ left the notice as it was). -> {row, notice, ok, why, ...}"""
    rows = sheet_rows()
    word = ROW_WORD[name]
    pg, _ = open_page(s, "TRACKER")
    u.select(0); time.sleep(0.2)
    before = s.state()["notice"].strip()
    s.press("OCT+"); time.sleep(1.1); s.release("OCT+"); time.sleep(0.25)
    nav = goto_row(s, rows, name)
    s.tap("OCT+"); time.sleep(0.3)
    first = s.state()["notice"].strip()
    out = {"row": name, "rows": rows, "nav": nav, "notice_before": before, "notice_first": first, "page": pg}
    if name in CONFIRM_ROWS:
        if first != before:                              # (a row that acts at once ran, or the question was refused: nothing more is pressed)
            other = next((r for r, w in ROW_WORD.items() if w == first and r != name), None)
            out.update(notice=first, ok=False, why=(f"the screen said {first!r} at the first OCT+: {other} ran, not {name} (nothing more pressed)" if other
                                                    else f"the screen said {first!r} at the first OCT+: {name} refused or another row acted (nothing more pressed)"))
        else:
            s.tap("OCT+"); time.sleep(0.4)
            st = s.state()["notice"].strip()
            out.update(notice=st, ok=st == word, changed=st != before,
                       why=None if st == word else f"the screen said {st!r} after the question, not {word!r}")
    else:
        ok = first == word and first != before
        out.update(notice=first, ok=ok, why=None if ok else (f"the notice was already {word!r}: this run of {name} cannot be read from the screen"
                                                            if first == before == word else f"the screen said {first!r}, not {word!r}: {name} did not run"))
    s.page("HOME"); time.sleep(0.2)
    return out


def clear_take(s, u, g):
    """(Round 32) Clear pattern on track 1's bank: the sheet's word and the bank read back empty (no step, no recorded note)"""
    r = pattern_sheet(s, u, "Clear pattern")
    left = len(read_back(s))
    steps = [i for i in range(NSTEP) if (lambda b: b and (b[0] or any(b[8:11])))(u.get_step(0, i))]
    r["left_recorded"], r["left_steps"] = left, steps
    if r["ok"] and (left or steps):
        r["ok"], r["why"] = False, f"the screen said {r['notice']!r} but the bank holds {left} recorded note(s) and steps {steps[:8]}"
    elif not r["ok"] and not left and not steps:
        r["why"] += " (the bank reads back empty)"
    return r


def bank_empty(s, u, g):
    """track 1's bank (index BANK): no step, no recorded note the surface sees, no motion"""
    steps = g.bankst[0]
    busy = [i for i, b in enumerate(steps) if b and (b[0] or any(b[8:11]))]
    ev = read_back(s)
    mot = g.motion[0]["count"]
    return not busy and not ev and not mot, {"steps_used": busy, "recorded": len(ev), "motion": mot}


# ------------------------------------------------------------------------------------------------------------ rec
def set_slide_tracker(s, u, step):
    """the tracker's FX column on the recorded step: SLIDE on; returns what the surface shows and the step's flags"""
    try:
        pg, st = open_page(s, "TRACKER")
    except SystemExit as e:
        return {"ok": False, "why": str(e)}
    for _ in range(3):                                   # (Round 32: each turn read back after a UI frame, never from the turn's own reply)
        st = s.state()
        if st["cursor"] == step: break
        s.turn("K1", step - st["cursor"]); time.sleep(0.1)
    st = s.state()
    if st["tk_col"] != 5: s.turn("K2", 5 - st["tk_col"]); time.sleep(0.1); st = s.state()
    if st["tk_fx"] != 4: s.turn("K3", 4 - st["tk_fx"]); time.sleep(0.1); st = s.state()
    s.turn("K4", 1); time.sleep(0.1); st = s.state()
    flags = u.req(30, [0, step])[2 + 6]
    s.page("HOME")
    ok = st["cursor"] == step and st["tk_col"] == 5 and st["tk_fx"] == 4 and st.get("fx_value") == "ON" and (flags & 2) != 0
    return {"ok": ok, "why": None if ok else f"the tracker shows step {st['cursor']} (want {step}), column {st['tk_col']}, effect {st['tk_fx']}, value {st.get('fx_value')!r}, step flags {flags} (SLIDE: column 5, effect 4, ON, flag 2)",
            "cursor": st["cursor"], "col": st["tk_col"], "fx": st["tk_fx"],
            "value": st.get("fx_value"), "flags": flags, "page": pg}


def record_take(s, u):
    """arm, play the plan in, stop, disarm; returns the send times (s, relative to the first note) as sent"""
    assert armed(u) == 0, "REC armed before the take"
    s.tap("REC"); time.sleep(0.2)
    assert armed(u) == 1, "REC did not arm"
    events = sorted([(t, n, 1) for t, nn, _ in PLAN for n in nn] + [(t + d, n, 0) for t, nn, d in PLAN for n in nn] + [(STOP_AT, None, 2)])
    sent, t_first = [], None
    for t, n, kind in events:
        if t_first is None: t_first = time.perf_counter()
        while (w := t_first + t * STEP_S - time.perf_counter()) > 0: time.sleep(min(w, 0.002))
        now = time.perf_counter()
        if kind == 2: s.tap("PLAY")
        else: u.send(mido.Message("note_on" if kind else "note_off", channel=0, note=n, velocity=100 if kind else 0))
        if kind == 1: sent.append(dict(step=t, note=n, at=round((now - t_first) / STEP_S, 4)))
    time.sleep(0.3)
    playing = u.req(74, [0])[3]
    s.tap("REC"); time.sleep(0.2)
    return sent, armed(u), playing


def compare(sent, ev, tol_steps=0.06):
    rows, ok = [], True
    for x in sent:
        cands = [e for e in ev if e["note"] == x["note"] and abs(e["step"] + e["onset_steps"] - x["at"]) <= tol_steps]
        rows.append(dict(**x, found=cands[0] if cands else None, err_ms=round((cands[0]["step"] + cands[0]["onset_steps"] - x["at"]) * STEP_S * 1000, 1) if cands else None))
        ok &= bool(cands)
    return ok, rows, len(ev)


def cell_rec(s, u, reps, passes):
    rows = []
    for rep in range(reps):
        name = f"rec{rep}"
        S.tracks_setup(u, [("MACRO", "VA BASS", ((48,), (48,)))], 0)
        u.select(0)
        for lab, v in (("ATK", 0), ("DEC", 127), ("SUS", 127), ("REL", 40)): u.req(3, [0, S.PID[lab], *v14(v)])
        if u.get_global(S.G_CLK) != 0: u.set_global(S.G_CLK, 0)
        S.clear_steps(u, True); u.select(0); time.sleep(0.5)
        assert read_back(s) == [], "bank 8 holds recorded notes before the take"
        ra = capture.Recorder(f"{OUT}/{LABEL}-{name}-take-a4c.wav", "audio4c").start()
        ru = capture.Recorder(f"{OUT}/{LABEL}-{name}-take-usb.wav", "usb").start()
        sent, still_armed, playing = record_take(s, u)
        ra.stop(); ru.stop()
        ev = read_back(s)
        ok_rec, cmp, n_ev = compare(sent, ev)
        cell, sinfo, swhy = slide_cell(ev)
        if swhy:                                         # (the owner, November 28) the take does not place the notes as the design needs: not judged
            row = {"name": name, "cell": "rec", "take": {"sent": sent, "events": n_ev, "ok": ok_rec, "rows": cmp, "armed_after": still_armed, "playing_after_stop": playing},
                   "slide_cell": sinfo, "judgeable": False, "ok": None, "why": [f"NOT JUDGEABLE: {swhy}"]}
            row["cleared"] = clear_take(s, u, None)
            row["left_after_clear"] = row["cleared"]["left_recorded"]
            if not row["cleared"]["ok"]: row["why"].append("the take not cleared: " + str(row["cleared"]["why"]))
            log(row); rows.append(row)
            json.dump(rows, open(f"{OUT}/rows-{LABEL}.json", "w"), indent=1)
            continue
        slide = set_slide_tracker(s, u, cell)
        slide["cell"] = cell
        exp, rules = [], {"noonset": [], "glide": []}
        for ps in range(passes):
            seen = []
            for x in sent:
                if slide["ok"] and x["step"] == 10.0: continue
                if any(abs(x["at"] - y) < 0.12 for y in seen): continue          # a chord's notes within 15 ms are one onset to the detector
                seen.append(x["at"])
                exp.append(dict(ps=ps, st=int(x["step"]), tr=0, t=(ps * NSTEP + x["at"]) * STEP_S, kind="recorded", req=True))
        if slide["ok"]: rules = {"noonset": [10], "glide": [], "same": [], "chord": []}
        time.sleep(1.0)
        ra = capture.Recorder(f"{OUT}/{LABEL}-{name}-play-a4c.wav", "audio4c").start()
        ru = capture.Recorder(f"{OUT}/{LABEL}-{name}-play-usb.wav", "usb").start()
        time.sleep(0.5); u.stats(reset=True)
        polls, running = S.play_chain(u, passes * PASS_S, 0)
        st = u.stats()
        ra.stop(); xu, rate_u = ru.stop()
        time.sleep(S.RELEASE_S); v_rel = u.voices(strict=True)   # (Round 32) the hung-note check (None: not judgeable, fails)
        mu = xu.mean(axis=1); ons, peaks = S.onsets(mu, rate_u)
        t0 = S.grid_origin(ons, (0,), passes)
        env, dt = S.envelope_db(mu, rate_u)
        res = S.match(ons, peaks, t0, exp, rules, env=env, dt=dt) if t0 is not None else {"error": "no onset"}
        summary, detail = S.slide_checks(mu, rate_u, ons, t0, rules, passes) if t0 is not None else ({}, {})
        gs = []
        if slide["ok"] and t0 is not None:
            tgt = sinfo["target"]
            for ps in range(passes):                     # (the owner, November 28) the pitch path from the 60's own recorded time
                gs.append(dict(ps=ps, **glide_path(mu, rate_u, t0 + (ps * NSTEP + tgt["step"] + tgt["onset_steps"]) * STEP_S)))
            summary["glide"] = dict(n=len(gs), fail=sum(1 for g in gs if not g["ok"]), cell_fail=int(sum(1 for g in gs if not g["ok"]) > len(gs) // 8))
            detail["glide"] = gs
        json.dump(detail, open(f"{OUT}/slide-{LABEL}-{name}.json", "w"), indent=1)
        row = {"name": name, "cell": "rec", "take": {"sent": sent, "events": n_ev, "ok": ok_rec, "rows": cmp, "armed_after": still_armed, "playing_after_stop": playing},
               "judgeable": True, "slide_cell": sinfo, "slide_set": slide, "play": {**res, "late": st["late"], "worst_us": st["worst_us"], "slide": summary, "still_running": running},
               "voices_after_release": v_rel, "hung": S.hung(v_rel)}
        row["extras"] = extra_where(ons, t0, sent, passes) if t0 is not None else None
        # (Round 31) the take out of bank 8 (the r11 form only logged what TRACK_STEP left: the recorded notes stayed in the live project)
        row["cleared"] = clear_take(s, u, None)
        row["left_after_clear"] = row["cleared"]["left_recorded"]
        row["why"] = rec_why(row, cmp, summary, detail)
        row["ok"] = not row["why"]
        log(row); rows.append(row)
        json.dump(rows, open(f"{OUT}/rows-{LABEL}.json", "w"), indent=1)
    return rows


def pitch_st(m, rate, t, lo=110.0, hi=300.0, win=PITCH_WIN_S):
    """the fundamental at t (a Hann window of win centred on it) as a MIDI note number: the harmonic sum (the first five partials, 1/sqrt(k)
    weighted) peaked over lo .. hi Hz in 0.25 Hz steps; an octave's second partial does not win over the true fundamental"""
    n = int(win * rate); i0 = int(t * rate) - n // 2
    if i0 < 0 or i0 + n > len(m): return float("nan")
    X = np.abs(np.fft.rfft(m[i0:i0 + n] * np.hanning(n), 1 << 16)); fr = np.arange(len(X)) * rate / (1 << 16)
    fs = np.arange(lo, hi, 0.25)
    score = sum(np.interp(fs * k, fr, X) / math.sqrt(k) for k in range(1, 6))
    return 69 + 12 * math.log2(float(fs[int(np.argmax(score))]) / 440.0)


def glide_path(m, rate, t_note, old=SLIDE_OLD, new=SLIDE_NEW):
    """(the owner, November 28) one pass's glide from old to new: the pitch every 2 ms from -10 to +80 ms of the new note's time, the slope
    from SLOPE_MS as ms an octave (toward new), when the pitch first lies within TARGET_ST of new; ok: the slope within SLIDE_TOL of
    SLIDE_MS_OCT and the target by TARGET_BY_MS"""
    lo, hi = min(S.hz(old), S.hz(new)) / 1.25, max(S.hz(old), S.hz(new)) * 1.15
    path = [(ms, pitch_st(m, rate, t_note + ms / 1000, lo, hi)) for ms in range(-10, 81, 2)]
    xs = [(ms, p) for ms, p in path if SLOPE_MS[0] <= ms <= SLOPE_MS[1] and not math.isnan(p)]
    slope = float(np.polyfit([a for a, _ in xs], [b for _, b in xs], 1)[0]) if len(xs) >= 3 else float("nan")   # semitones a ms
    toward = slope * (1 if new > old else -1)
    ms_oct = 12.0 / toward if toward > 0 else float("inf")
    reached = next((ms for ms, p in path if 0 <= ms <= TARGET_BY_MS and abs(p - new) <= TARGET_ST), None)
    lo_ms, hi_ms = SLIDE_MS_OCT * (1 - SLIDE_TOL), SLIDE_MS_OCT * (1 + SLIDE_TOL)
    ok = lo_ms <= ms_oct <= hi_ms and reached is not None
    return {"ms_per_octave": round(ms_oct, 1) if math.isfinite(ms_oct) else None, "slope_window_ms": list(SLOPE_MS), "spec_ms_per_octave": SLIDE_MS_OCT,
            "allowed": [round(lo_ms, 1), round(hi_ms, 1)], "target_reached_ms": reached, "target_by_ms": TARGET_BY_MS, "ok": ok,
            "pitch_st": {ms: round(p, 2) for ms, p in path if ms % 10 == 0}}


def slide_cell(ev, old=SLIDE_OLD, new=SLIDE_NEW, at=SLIDE_AT):
    """(the owner, November 28) from the take read back: the target (new, recorded near `at`) and the note sounding before it (old, recorded
    before the target and still sounding at it); the design (recording.c recording_slide_in) needs old's cell directly before the target's.
    -> (the SLIDE cell, {target, old}, None) or (None, {...}, why: the replicate is not judgeable)"""
    tg = [e for e in ev if e["note"] == new and abs(e["step"] + e["onset_steps"] - at) <= 0.25]
    if len(tg) != 1:
        return None, {"target": tg}, f"the take holds {len(tg)} recorded {new}(s) near step {at:g}, not one"
    t = tg[0]; tt = t["step"] + t["onset_steps"]
    od = [e for e in ev if e["note"] == old and e["step"] + e["onset_steps"] < tt < e["step"] + e["onset_steps"] + e["length_steps"]]
    info = {"target": t, "old": od}
    if len(od) != 1:
        return None, info, f"the take holds {len(od)} recorded {old}(s) sounding when the {new} comes (step {tt:.3f}), not one"
    o = od[0]
    if o["step"] != (t["step"] - 1) % NSTEP:
        return None, info, (f"the take placed the {old} in cell {o['step']} (onset {o['step'] + o['onset_steps']:.3f}) and the {new} in cell {t['step']}: "
                            f"the {old}'s cell is not directly before the {new}'s, as the design's slide needs")
    return o["step"], info, None


def rec_why(row, cmp, summary, detail):
    """(Round 32) every reason a rec replicate fails, by name (an empty list: it passes)"""
    why = []
    tk, sl, pl = row["take"], row["slide_set"], row["play"]
    if not tk["ok"]:
        miss = [f"{r['note']}@{r['step']}" for r in cmp if not r["found"]]
        why.append(f"the take: {len(miss)} of {len(cmp)} notes not recorded where played ({', '.join(miss[:6])})")
    if tk.get("armed_after"): why.append("REC still armed after the take")
    if not sl.get("ok"): why.append(f"SLIDE not set on step {sl.get('cell', SLIDE_STEP) + 1} (1-based): " + str(sl.get("why")))
    if "error" in pl: why.append(f"the playback: {pl['error']}")
    if pl.get("missed"): why.append(f"the playback: {len(pl['missed'])} of {pl.get('expected')} onsets missing (first {pl['missed'][:3]})")
    for k, v in (pl.get("slide") or {}).items():
        if v.get("cell_fail", v.get("fail")):
            d = (detail or {}).get(k) or []
            bad = [x for x in d if not x.get("ok", True)]
            ex = {kk: vv for kk, vv in bad[0].items() if kk not in ("ok", "cell_ok")} if bad else {}
            rule = (f" (the fundamental's slope from +{SLOPE_MS[0]} to +{SLOPE_MS[1]} ms as ms an octave within {SLIDE_MS_OCT:g} +/-{SLIDE_TOL:.0%},"
                    f" the {SLIDE_NEW} within {TARGET_ST} semitone by +{TARGET_BY_MS} ms)") if k == "glide" else ""
            why.append(f"{k}: {v.get('fail')} of {v.get('n')} passes failed{rule}; first {ex}")
    if row.get("voices_after_release") is None: why.append("the voices after the release not answered (the hung-note check not judgeable)")
    elif row.get("hung"): why.append(f"a hung note: {row['voices_after_release']}")
    c = row.get("cleared") or {}
    if not c.get("ok"): why.append("the take not cleared: " + str(c.get("why")))
    return why


def extra_where(ons, t0, sent, passes, tol=None):
    """(Round 32) the onsets not at a played note's time (seqtest's extras), each placed in the pass: inside a played note's sounding span
    (its onset to its end + 0.25 step: the detector re-triggering on a held or beating note) or outside (a sound no played note explains)"""
    tol = (tol or S.TOL) / STEP_S
    span = [(x["at"], x["at"] + next((d for t, nn, d in PLAN if t == x["step"] and x["note"] in nn), 0.5) + 0.25, x["note"]) for x in sent]
    inside, outside, by_note = 0, [], {}
    for o in ons:
        r = (o - t0) / STEP_S
        if r < -tol or r >= passes * NSTEP: continue
        p = r % NSTEP
        if any(min(abs(p - x["at"]), NSTEP - abs(p - x["at"])) <= tol for x in sent): continue
        hit = [n for a, b, n in span if a <= p <= b]
        if hit:
            inside += 1; by_note[hit[0]] = by_note.get(hit[0], 0) + 1
        else:
            outside.append(round(p, 2))
    return {"n": inside + len(outside), "inside_played_notes": inside, "inside_by_note": by_note, "outside": len(outside), "outside_at_steps": outside[:12]}


# ------------------------------------------------------------------------------------------------------------ ctl
def ctl_setup(u):
    S.tracks_setup(u, [("MACRO", "VA BASS", ((48,), (48,))), ("MACRO", "KICK 909", ((36,), (36,)))], 0)
    u.select(0)
    u.req(3, [0, S.PID["VCE"], *v14(S.VMODE["MONO"])])
    for lab, v in (("ATK", 0), ("DEC", 127), ("SUS", 127), ("REL", 40)): u.req(3, [0, S.PID[lab], *v14(v)])
    S.clear_steps(u, True)
    drone_steps(u)
    S.put_step(u, 1, 0, (36,))
    u.select(0)
    UG.write_dub(u, S.DUB, {"FDBK": 25, "SEND": 100, "FILTER": 64, "TIML": UG.dub_t_val(0), "TIMR": UG.dub_t_val(0), "SPRNG": 64, "SPEED": UG.DUB_SPD_MID,
                            "MODE": UG.dub_mode(0, 1), "TAPE": UG.dub_tape(0, 0), "ECHO": 100})
    if u.get_global(S.G_CLK) != 0: u.set_global(S.G_CLK, 0)


def drone_steps(u):
    for i in range(NSTEP): S.put_step(u, 0, i, (48,), vel=90, slide=1)


def env2(m, rate):
    a, dt = S.envelope_db(m, rate, hop_ms=5.0, win_ms=10.0)
    b, _ = S.envelope_db(S.highpass(m, rate, 1500.0), rate, hop_ms=5.0, win_ms=10.0)
    n = min(len(a), len(b))
    return np.stack([a[:n], b[:n]]), dt


def passes_of(E, dt, t0, n):
    fpp = int(round(PASS_S / dt)); out = []
    for ps in range(n):
        i0 = int(round((t0 + ps * PASS_S) / dt))
        if i0 < 0 or i0 + fpp > E.shape[1]: break
        out.append(E[:, i0:i0 + fpp])
    return np.array(out)                                 # [pass, band, frame]


def capture_run(u, name, passes, take=None):
    ru = capture.Recorder(f"{OUT}/{LABEL}-{name}-usb.wav", "usb").start()
    ra = capture.Recorder(f"{OUT}/{LABEL}-{name}-a4c.wav", "audio4c").start()
    time.sleep(0.5); u.stats(reset=True)
    info = take() if take else {"polls": S.play_chain(u, passes * PASS_S, 1)}
    st = u.stats()
    ra.stop(); xu, rate = ru.stop()
    time.sleep(S.RELEASE_S); v_rel = u.voices(strict=True)   # (Round 32) a hung note: voices sounding or gated after the stop and the release
    mu = xu.mean(axis=1)
    ons, _ = S.onsets(mu, rate)
    t0 = S.grid_origin(ons, (0,), passes)
    E, dt = env2(mu, rate)
    return {"t0": t0, "E": E, "dt": dt, "late": st["late"], "worst_us": st["worst_us"], "voices_after_release": v_rel, "hung": S.hung(v_rel),
            **({} if take is None else {"take": info})}


def detect(P, ref, thr, dt, places, first=1, early_margin=EARLY_MARGIN_DB):
    """P [pass, band, frame]; places {name: step}; per control: per judged pass heard / early / the offset in ms of the response from the step.
    Heard: three frames over thr starting within -0.2 .. +0.9 step; early: three frames over thr + early_margin within -1.0 .. -0.2 step
    (the owner, November 28: the step onset in the early window is not a control)"""
    out = {}
    for name, a in places.items():
        rows = []
        for ps in range(first, len(P)):
            dev = np.abs(P[ps] - ref).max(axis=0)
            def runs(t):
                o = dev > t
                return o[:-2] & o[1:-1] & o[2:]
            run3, run3e = runs(thr), runs(thr + early_margin)
            def first_in(lo, hi, r):
                i0, i1 = max(0, int((a + lo) * STEP_S / dt)), min(len(r), int((a + hi) * STEP_S / dt))
                k = np.flatnonzero(r[i0:i1])
                return (i0 + int(k[0])) if len(k) else None
            hit, early = first_in(-0.2, 0.9, run3), first_in(-1.0, -0.2, run3e)
            rows.append({"ps": ps, "heard": hit is not None, "early": early is not None,
                         "at_ms": round((hit * dt - a * STEP_S) * 1000, 1) if hit is not None else None,
                         "dev_max_db": round(float(dev[max(0, int((a - 0.2) * STEP_S / dt)):int((a + 0.9) * STEP_S / dt)].max()), 1)})
        bad = sum(1 for r in rows if not r["heard"] or r["early"])
        out[name] = {"step": a, "n": len(rows), "bad": bad, "ok": bad <= len(rows) // 8, "passes": rows}
    return out


def take_fn(s, u):
    """CLK USB, REC armed while stopped, MIDI Start and the PC's clock at 120 BPM; a first pass with nothing (DUB's loop fills from silence); the
    four CCs in the second pass; REC off at its 15.6 steps; a third pass (the take playing); Stop; CLK INT again. Returns the send times (in
    steps from the Start) as sent"""
    def run():
        assert armed(u) == 0, "REC armed before the take"
        u.set_global(S.G_CLK, 1)
        u.select(0)
        s.tap("REC"); time.sleep(0.25)
        if armed(u) != 1: raise RuntimeError("REC did not arm")
        ev = []
        for name, cc, a, on, ln in CTL:
            ev.append((NSTEP + a + on, "cc", cc, 127, name)); ev.append((NSTEP + a + on + ln, "cc", cc, 0, name))
        ev.append((NSTEP + CTL_DISARM, "rec", None, None, "REC off"))
        ev.sort(key=lambda e: e[0])
        stop = threading.Event(); dtc = 60.0 / (S.BPM * 24)
        t_start = [None]

        def clock():
            nxt = t_start[0]
            while not stop.is_set():
                u.send(mido.Message("clock"))
                nxt += dtc
                while (w := nxt - time.perf_counter()) > 0: time.sleep(min(w, 0.001))
        sent = []
        try:
            u.send(mido.Message("start")); t_start[0] = time.perf_counter()
            th = threading.Thread(target=clock, daemon=True); th.start()
            for at, kind, cc, val, name in ev:
                while (w := t_start[0] + at * STEP_S - time.perf_counter()) > 0: time.sleep(min(w, 0.001))
                now = time.perf_counter()
                if kind == "cc": u.send(mido.Message("control_change", channel=0, control=cc, value=val))
                else: s.press("REC"); time.sleep(0.1); s.release("REC")
                sent.append({"what": name, "kind": kind, "value": val, "plan_step": at, "sent_step": round((now - t_start[0]) / STEP_S, 4)})
            while time.perf_counter() < t_start[0] + 3 * PASS_S + 0.3: time.sleep(0.01)
        finally:
            u.send(mido.Message("stop")); stop.set(); time.sleep(0.2)
            for cc in (18, 19, 20, 21): u.send(mido.Message("control_change", channel=0, control=cc, value=0))
            u.set_global(S.G_CLK, 0)
        return {"sent": sent, "armed_after": armed(u)}
    return run


def cell_ctl(s, u, passes):
    rows = []
    ctl_setup(u); time.sleep(3.0)
    base = capture_run(u, "ctl-base", passes)
    if base["t0"] is None: raise SystemExit("rectest ctl: no onset in the baseline (the reference kick on track 2 not heard)")
    B = passes_of(base["E"], base["dt"], base["t0"], passes)[1:]
    ref = np.median(B, axis=0)
    noise = float(np.percentile(np.abs(B - ref).max(axis=1), 99))
    thr = max(3.0, noise + 2.0)
    head = {"cell": "ctl", "baseline": {"passes": len(B), "noise_p99_db": round(noise, 2), "threshold_db": round(thr, 2), "early_threshold_db": round(thr + EARLY_MARGIN_DB, 2), "late": base["late"], "worst_us": base["worst_us"]}}
    log(head)
    places0 = {n: a for n, _, a, _, _ in CTL}
    take = capture_run(u, "ctl-take", 3, take=take_fn(s, u))
    P = passes_of(take["E"], take["dt"], take["t0"], 3) if take["t0"] is not None else np.zeros((0, 2, 1))
    live = detect(P, ref, thr, take["dt"], places0, first=1) if len(P) >= 2 else {}
    proven = {n: bool(live.get(n, {}).get("passes") and live[n]["passes"][0]["heard"] and not live[n]["passes"][0]["early"]) for n in places0}
    rows.append({"run": "take", "sent": take["take"]["sent"], "armed_after": take["take"]["armed_after"], "live_pass_2": {n: live.get(n, {}).get("passes", [None])[0] for n in places0},
                 "recorded_pass_3": {n: (live[n]["passes"][1] if len(live.get(n, {}).get("passes", [])) > 1 else None) for n in places0}, "detector_proven": proven,
                 "late": take["late"], "worst_us": take["worst_us"]})
    log(rows[-1])
    steps = {"P0 as recorded": (None, places0),
             "P1 after SHIFT RIGHT": ("Shift right", {n: (a + 1) % NSTEP for n, a in places0.items()}),
             "P2 after SHIFT LEFT": ("Shift left", places0),
             "P3 after REVERSE": ("Reverse", {n: (2 * NSTEP - a - 1) % NSTEP for n, a in places0.items()})}
    for k, (tool, places) in steps.items():
        notice = None
        if tool:
            t = pattern_sheet(s, u, tool)
            notice = t["notice"]
            if not t["ok"]:
                rows.append({"run": k, "tool_notice": notice, "tool": t, "ok": False, "why": [t["why"]]})
                log(rows[-1]); break
        time.sleep(1.0)
        r = capture_run(u, "ctl-" + k.split()[0], passes)
        res = detect(passes_of(r["E"], r["dt"], r["t0"], passes), ref, thr, r["dt"], places) if r["t0"] is not None else {}
        judged = {n: v for n, v in res.items() if n in CTL_JUDGED}
        why = ([] if res else ["no onset in the run (the reference kick on track 2 not heard): nothing to judge"])
        why += [f"{n}: {v['bad']} of {v['n']} judged passes not heard at step {v['step'] + 1} or early (it must hold in every pass)" for n, v in judged.items() if v["bad"]]
        why += [f"a hung note: {r['voices_after_release']}"] if r["hung"] else []
        rows.append({"run": k, "tool_notice": notice, "expected_steps_0based": places, "controls": res, "not_judged": [n for n in places if n not in CTL_JUDGED],
                     "ok": not why, "why": why, "hung": r["hung"], "late": r["late"], "worst_us": r["worst_us"]})
        log({key: v for key, v in rows[-1].items() if key != "controls"} | {"controls": {n: {x: v[x] for x in ("step", "n", "bad", "ok")} for n, v in res.items()}})
    cl = clear_take(s, u, None)
    cleared = cl["notice"]
    if not cl["ok"]:
        rows.append({"run": "Clear pattern", "tool": cl, "ok": False, "why": [cl["why"]]}); log(rows[-1])
    drone_steps(u); S.put_step(u, 1, 0, (36,)); time.sleep(2.0)
    neg = capture_run(u, "ctl-cleared", passes)
    last = {n: (2 * NSTEP - a - 1) % NSTEP for n, a in places0.items()}
    nres = detect(passes_of(neg["E"], neg["dt"], neg["t0"], passes), ref, thr, neg["dt"], last) if neg["t0"] is not None else {}
    heard_after = {n: sum(1 for p in v["passes"] if p["heard"]) for n, v in nres.items()}
    why = ([] if nres else ["no onset in the run: nothing to judge"]) + [f"{n} heard in {h} of {len(nres[n]['passes'])} passes after the clear"
                                                                      for n, h in heard_after.items() if n in CTL_JUDGED and h > len(nres[n]["passes"]) // 8]
    why += [f"a hung note: {neg['voices_after_release']}"] if neg["hung"] else []
    rows.append({"run": "after Clear pattern (negative control)", "notice": cleared, "heard_at_reversed_places": heard_after,
                 "ok": not why, "why": why, "hung": neg["hung"]})
    log(rows[-1])
    json.dump(rows, open(f"{OUT}/ctl-{LABEL}.json", "w"), indent=1)
    global CTL_VERDICT
    verdict = CTL_VERDICT = ctl_verdict(rows, proven)
    log({"ctl_verdict": verdict, "limit": CTL_LIMIT})
    print(f"rectest: ctl: {verdict}. Limit: {CTL_LIMIT}", flush=True)
    return rows


def main():
    global OUT, LABEL
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out"); ap.add_argument("label")
    ap.add_argument("--cell", choices=("rec", "ctl"), default="rec")
    ap.add_argument("--reps", type=int, default=2, help="rec: replicates")
    ap.add_argument("--passes", type=int, default=8)
    a = ap.parse_args()
    OUT, LABEL = a.out, a.label
    os.makedirs(OUT, exist_ok=True)
    S.OUT, S.LABEL, S.PASSES = OUT, LABEL, a.passes
    g = UG.Guard("rectest", OUT, LABEL)

    def body(u):
        s = surface_on(u)
        g.on_restore.append(("REC off", lambda: (armed(g.u) and surface_on(g.u).tap("REC"))))   # (only once the surface answered: a bench image)
        info = u.info()
        S.resolve_ids(u)
        if not S.v8_ok(u): raise SystemExit("rectest: no v8 step bytes on this image")
        g.save(bank=BANK)
        ok, why = bank_empty(s, u, g)
        if not ok:
            raise SystemExit(f"rectest: track 1's bank {BANK + 1} is not empty ({why}): the cell clears it at the end; refusing (choose a unit whose bank {BANK + 1} of track 1 is empty)")
        rout = u.global_id("ROUT")
        if u.get_global(rout) != 0: u.set_global(rout, 0)             # CH1-4: channel 1 is track 1 (put back by the guard)
        log({"label": LABEL, "version": info["version"], "cell": a.cell, "reps": a.reps, "passes": a.passes, "bank": BANK, "plan": PLAN if a.cell == "rec" else CTL})
        return cell_rec(s, u, a.reps, a.passes) if a.cell == "rec" else cell_ctl(s, u, a.passes)

    rows = UG.run_guarded(g, body)
    ok = rec_ctl_pass(a.cell, rows, CTL_VERDICT)
    if a.cell == "rec":
        v = rec_verdict(rows or [])
        ok = v == "PASS"
        print(f"rectest: rec: {rec_totals(rows or [])} onsets, {v}" + ("".join(f"; {r['name']}: " + "; ".join(r.get("why") or []) for r in rows or [] if not r.get("ok"))), flush=True)
    log({"restore": getattr(g, "verified", None), "left": g.left, "pass": ok})
    return 0 if ok and getattr(g, "verified", {}).get("verify") == "ok" and not g.left else 1


CTL_VERDICT = None


def ctl_verdict(rows, proven):
    """(the owner, November 28) PASS: KICK proven by the take, every playback and the negative control ok (KICK in every pass); NOT JUDGEABLE
    when the take did not prove KICK's detector; else FAIL. HOLD, DIVE and RISE are not judged (CTL_LIMIT)"""
    if not all(proven.get(n) for n in CTL_JUDGED):
        return "NOT JUDGEABLE (the take's live " + ", ".join(n for n in CTL_JUDGED if not proven.get(n)) + " not heard: the detector not proven)"
    runs = [r for r in rows if r["run"] != "take"]
    return "PASS" if runs and all(r.get("ok") for r in runs) else "FAIL"


def rec_verdict(rows):
    """(the owner, November 28) PASS: every replicate judgeable and ok, every onset matched; NOT JUDGEABLE when a replicate's take did not
    place the notes as the design needs; else FAIL"""
    if not rows:
        return "FAIL"
    if any(r.get("judgeable") is False for r in rows):
        return "NOT JUDGEABLE"
    return "PASS" if rec_ctl_pass("rec", rows, None) else "FAIL"


def rec_totals(rows):
    """(Round 32) the rec cell's onsets matched of expected over its replicates"""
    return f"{sum((r.get('play') or {}).get('matched', 0) or 0 for r in rows)} of {sum((r.get('play') or {}).get('expected', 0) or 0 for r in rows)}"


def rec_ctl_pass(cell, rows, ctl_verdict):
    """(Round 32) rec: every replicate ok (onsets, slide, no hung note) and its onsets all matched; ctl: the verdict PASS"""
    if cell == "ctl":
        return ctl_verdict == "PASS"
    if not rows:
        return False
    m, e = (int(x) for x in rec_totals(rows).split(" of "))
    return all(r.get("ok") for r in rows) and e > 0 and m == e


if __name__ == "__main__":
    sys.exit(main())
