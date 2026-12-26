#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Kerem Kilic (Ellic Studio)
"""The Release 3 qualification's install cases (BUILD.md 7.37 Q4; Round 31, 7.50): the live installer page in headless Chrome
(tools/hw/cdp_install.mjs: one install attempt per build (Round 32, SPEC.md 13.1: a failed install is reported, not retried)), with the
unit's state read before and after each install. It writes firmware to the unit. (Round 32, the owner's rule) Every case runs unattended: no
step waits for a hand or a typed answer; the words that stand for a typed confirmation are given on the command line (--confirm), the page's
questions answered by rule (--answers, default tools/hw/q4_answers_example.json).

  q4_install.py OUT LABEL state                     read only: the version, the pack, the engine modules and the Effects table (the page's own
                                                    probeUnit through oc_install.mjs list: what ~/fm1-hw/r23/st.py printed), the saved objects
                                                    (BACKUP_LIST: id, size, CRC) and the user presets in use
  q4_install.py OUT LABEL a [--no-pause]            (a) 0.15.0 Standard from the live page (the page's build-dual radio; --standard TEXT, default
                                                    "0.15.0", must be in its label or nothing is pressed), then (Round 32) the seed written over
                                                    the editor (tools/hw/unit_objects.py seed: a project with a pool phrase and a scene in slot A,
                                                    two user presets, read back; --no-seed keeps what the unit holds), a complete backup of them,
                                                    then the Nightly (build-nightly-dual) over it, then a backup again: (the owner's decision) the
                                                    derived views, renders and stored diff below, the seed's read-back recorded; (review) at the end the
                                                    backup taken before a1 (on the Nightly) restored and BACKUP_LIST compared with it
  q4_install.py OUT LABEL b-wipe-modules            (b) the module area erased by its documented command: MOD_REMOVE (124) with 127, "the whole
                                                    area" (web/EDITOR_PROTOCOL.md; oc_module.c oc_mod_remove: every start, the tail region too)
  q4_install.py OUT LABEL b-wipe-presets            (b) every user preset erased one slot at a time by the editor's library command (80, op 5: the
                                                    editor page's Erase), the list read back empty (unit_objects.py wipe_presets)
  q4_install.py OUT LABEL b-projects                (b) (Round 32) every project slot A..D emptied over the editor: BACKUP_PUT (67) of objects 2..5
                                                    with size 0, the full backup's restore path, then 64..67 where listed (unit_objects.py
                                                    wipe_projects); every slot read back empty (PROJECT op 2, BACKUP_LIST)
  q4_install.py OUT LABEL b                         (b) after the three above: the Nightly from the live page onto the wiped unit, then (review)
                                                    the first wipe's own backup (OUT/q4-wipe-backups-LABEL.json) restored and compared
  q4_install.py OUT LABEL c --stock FM-1.fwsc       (c) the stock section of the live page with the owner's stock V15 file (its SHA-256 checked
                                                    against web/fm1pkg.js STOCK_V15_SHA256 first), the page's own questions answered yes, its backup
                                                    download kept in OUT; then the Nightly from the live page onto the stock unit
  Unattended: --answers FILE answers the page's questions by rule (an unmatched one cancels and stops the run, exit non-zero; default
  tools/hw/q4_answers_example.json); --confirm WIPE / --confirm STOCK / --confirm INSTALL / --confirm SEED stand for the typed word in that
  invocation (logged); a word not given refuses the step (nothing is asked).
  q4_install.py OUT LABEL d                         (d) the Nightly again over (a)'s result: expected nothing written (no firmware write, every part
                                                    "already current") and no question
  q4_install.py OUT LABEL plan                      (Round 32) the order of the qualification: the units (a then d), b, c, each twice, shuffled by
                                                    random.Random(20261117) (d stays right after its a), printed and saved to OUT/q4-plan-LABEL.json
  q4_install.py OUT LABEL identity [--against FILE] (Round 32) read only: the image the unit runs (INFO's version, MOD_INFO's image block), saved;
                                                    with --against an earlier identity file: equal or exit 1 (7.37 Q2: the candidate reinstalled)
  q4_install.py OUT LABEL rev-set --expect V        (Round 32, 7.37 Q1's REV level) a backup, then the live page: FX LAYER taken off by the page's
                                                    own Remove ("Modules in the unit"), REVERB MODES ticked, FX LAYER the module that gives way
                                                    (cdp_install.mjs --remove fxlayer --ticks +reverbmodes,-fxlayer), Install; judged: the page's
                                                    plan line's starts, REVERB MODES registered (state 7) in FX_TABLE and FX LAYER absent
  q4_install.py OUT LABEL fx-set --expect V         (Round 32, the FX level, back to the default ticks) a backup, then the page with REVERB MODES
                                                    unticked and FX LAYER ticked (--ticks -reverbmodes,+fxlayer): the page asks to remove REVERB
                                                    MODES (its dropConfirm) and installs FX LAYER; judged: the plan's starts, FX LAYER state 7,
                                                    REVERB MODES absent
(Round 32, BUILD.md 7.37 Q4) Every Nightly install needs --expect VERSION (the page must offer that version, else nothing is pressed); after it
every module of the page's plan is judged registered (state 7) at the start the page planned (its log's plan line, recorded by
cdp_install.mjs; --layout only overrides it); the wipes check their result is empty. (BUILD.md 7.37, the owner's decision on Q4 case (a)) case a
is judged by what the owner gets (tools/hw/q4_views.py): before the Nightly (after the seed) and after it, every project slot, user preset,
pool phrase and scene loaded over the editor and decoded (the derived view), each project (4 bars from step 0 at 120 BPM) and preset (note 60)
rendered from the AUDIO4c, the chain's repeatability measured before the Nightly (the tolerance: max(floor, 2 x spread)); the views equal after
the listed normalisations (SLOT LOAD SAVE BOOT, DUB's conversion, a phrase CRC the stored diff explains), the renders within the tolerance, and
every stored-record byte difference (a-saved -> a-before-nightly, -> a-after, -> a-after-views) explained by q4_views.CAUSES; else exit 1
(OUT/q4-views-LABEL-before.json, -after.json, OUT/renders/). No AUDIO4c: refused before anything is written.
Common: --url (default the live page), --nightly-build (default build-nightly-dual), --minutes (25 per install), --yes (stands for INSTALL;
a wipe always needs --confirm WIPE, the seed --confirm SEED, the stock restore --confirm STOCK). (Review fixes, Round 31) A complete backup, read
back, before every install from the page and before every wipe or seed (or --backup FILE for the wipes, read back and equal to the unit now);
the page's questions are answered by the --answers rules only; c stops unless the page's backup download is in OUT and reads back; a failed stock restore prints the
recovery route (docs/RECOVERY.md, tools/fm1_recover.py). A backup taken on a Nightly does not restore onto 0.15.0 Standard. Every step is logged to
OUT/q4-LABEL.log (one JSON line each) with the page's questions (its dialogs), the writes (the firmware's write lines, the summary per part)
and the state after; the page's own log of each attempt is kept (OUT/<step>/page-log-attemptN.txt).
"""
import argparse
import datetime
import hashlib
import json
import os
import random
import re
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import fm1hw                                            # noqa: E402
import unit_objects as UO                               # noqa: E402
import q4_views as QV                                   # noqa: E402

LIVE = "https://seattleuser0.github.io/OrangeCat/webapp/installer/"
ANSWERS = os.path.join(HERE, "q4_answers_example.json")
CAPTURE = QV.Capture                                     # (the renders: the AUDIO4c; the host check passes its mock)
A = None
PLAN_SEED = 20261117
DEFAULT_LAYOUT = "SHAPES=1,FX LAYER=2,WHEEL=5,MACRO MODELS=17,DUB TAPE=18"   # (7.33's order on a Nightly-to-Nightly unit: an example for --layout only)
ENGINE_OF = {"SHAPES": 14, "WHEEL": 7, "PROPHET": 19}
FX_ID_OF = {"DUB TAPE": 1, "REVERB MODES": 2, "FX LAYER": 3, "MACRO MODELS": 0x4D08}


def plan_order(seed=PLAN_SEED):
    """(Round 32) the units [(a, d), (b,), (c,)] each twice, shuffled: d stays right after its a"""
    units = [("a", "d"), ("b",), ("c",)] * 2
    random.Random(seed).shuffle(units)
    return [c for u in units for c in u]


def layout_of(text):
    out = {}
    for part in text.split(","):
        name, _, start = part.rpartition("=")
        if name.strip() not in ENGINE_OF and name.strip() not in FX_ID_OF:
            raise SystemExit(f"q4_install: --layout: no module {name.strip()!r} (known: {sorted(ENGINE_OF) + sorted(FX_ID_OF)})")
        out[name.strip()] = int(start)
    return out


def plan_layout(plan):
    """(Round 32) the page's own plan (cdp_install.mjs result.plan, from its log's plan line) -> {MODULE NAME: start}; None when the page printed none"""
    if not plan:
        return None
    names = [x["name"].strip().upper() for x in plan]
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        raise SystemExit(f"q4_install: the page's plan names {twice} more than once ({plan}): which start counts is not known; refused")
    return {x["name"].strip().upper(): int(x["start"]) for x in plan}


def judge_layout(probe, layout):
    """(Round 32) every module of the layout registered (state 7) at its start, from the page's own probe (oc_install.mjs list): engine modules by
    MOD_INFO's starts, effect and models modules by the Effects table -> (ok, rows)"""
    rows = []
    mod = (probe or {}).get("mod") or {}
    fx = ((probe or {}).get("fx") or {}).get("effects") or []
    for name, start in layout.items():
        if name not in ENGINE_OF and name not in FX_ID_OF:
            rows.append({"module": name, "start": start, "got": None, "ok": False, "why": "a module this tool cannot look up"})
            continue
        if name in ENGINE_OF:
            st = (mod.get("starts") or [])
            at = [k for k, x in enumerate(st) if x.get("engine") == ENGINE_OF[name] and x.get("state") == 7]
            got = {"state": st[start]["state"] if start < len(st) else None, "starts_ok": at}
            good = start in at
        else:
            x = next((e for e in fx if e.get("id") == FX_ID_OF[name]), None)
            got = {"state": x and x.get("state"), "start": x and x.get("start")}
            good = bool(x) and x.get("state") == 7 and x.get("start") == start
        rows.append({"module": name, "start": start, "got": got, "ok": good})
    return all(r["ok"] for r in rows) and bool(rows), rows


def compare_objects(before, after):
    """(Round 32) the backup objects present before, byte for byte after (the data when both files carry it, else size and CRC-32); new ones listed,
    not differences -> {"differing", "missing", "new", "kept"}"""
    def by_id(path):
        return {o["id"]: o for o in json.load(open(path))["objects"]}
    b, a = by_id(before), by_id(after)
    differing, missing = {}, []
    for k, o in b.items():
        if k == 0:
            continue
        if k not in a:
            missing.append(k); continue
        n = a[k]
        same = (o.get("data") == n.get("data")) if ("data" in o and "data" in n) else (o["size"], o["crc"]) == (n["size"], n["crc"])
        if not same or (o["size"], o["crc"]) != (n["size"], n["crc"]):
            differing[k] = {"before": (o["size"], o["crc"]), "after": (n["size"], n["crc"])}
    new = sorted(k for k in a if k not in b and k != 0)
    return {"differing": differing, "missing": missing, "new": new, "kept": not differing and not missing}


def projects_readback(u):
    """(Round 32) each used project slot loaded over the editor (PROJECT op 0) and read back: every track's engine, preset, level, mute and its
    current pattern's steps, BPM. What this cannot check without the panel: that it sounds as before (by ear), the scenes and pool phrases playing"""
    out = {}
    bpm = u.global_id("BPM")
    for slot in range(4):
        q = u.req(9, [2, slot], timeout=3.0)
        if not (len(q) > 2 and q[2]):
            continue
        u.req(9, [0, slot], timeout=12.0)
        time.sleep(1.5)
        snap = u.snapshot()
        out[slot] = {"tracks": [{k: t[k] for k in ("engine", "preset", "level", "mute")} | {"steps": t["steps"]} for t in snap["tracks"]], "bpm": u.get_global(bpm)}
    return out


def compare_projects(before, after):
    """the read-backs compared slot by slot (a step compared over the bytes both firmwares send) -> list of differences"""
    diff = []
    for slot in sorted(set(before) | set(after), key=int):
        b, a = before.get(slot), after.get(slot)
        if b is None or a is None:
            diff.append(f"slot {int(slot) + 1}: {'gone' if a is None else 'new'}"); continue
        if b["bpm"] != a["bpm"]:
            diff.append(f"slot {int(slot) + 1}: BPM {b['bpm']} -> {a['bpm']}")
        for t, (tb, ta) in enumerate(zip(b["tracks"], a["tracks"])):
            for k in ("engine", "preset", "level", "mute"):
                if tb[k] != ta[k]:
                    diff.append(f"slot {int(slot) + 1} track {t + 1} {k}: {tb[k]} -> {ta[k]}")
            for i, (sb, sa) in enumerate(zip(tb["steps"], ta["steps"])):
                n = min(len(sb), len(sa))
                if sb[:n] != sa[:n]:
                    diff.append(f"slot {int(slot) + 1} track {t + 1} step {i + 1} differs")
    return diff


def log(o):
    line = json.dumps(o, default=str)
    print(line, flush=True)
    with open(f"{A.out}/q4-{A.label}.log", "a") as f:
        f.write(line + "\n")


ALWAYS_TYPED = ("WIPE", "STOCK", "SEED")                 # (review, Round 31) --yes never covers an erase, the seed or the stock restore


def confirm(word, what):
    """(Round 32) nothing is asked: the word stands on the command line (--confirm WORD; --yes for INSTALL), else the step is refused"""
    if A.yes and word not in ALWAYS_TYPED:
        return
    if word in (A.confirm or []):                        # (unattended: --confirm WORD on this one invocation's command line)
        log({"confirmed": word, "by": "--confirm on the command line", "what": what})
        return
    log({"refused": word, "what": what})
    raise SystemExit(f"q4_install: {what}\n  refused: give --confirm {word}" + (" (or --yes)" if word not in ALWAYS_TYPED else "") + " on the command line (nothing is asked)")


def node(*args, timeout=900):
    """(Round 32, gate2/q4c) the Node tool in its own process group: on a timeout the WHOLE group is killed, so the Python MIDI bridge it
    started (tools/hw/midi_bridge.py) never outlives it; two such orphans stayed connected to the FM-1's port and made the next tool's
    replies go missing"""
    p = subprocess.Popen(["node", *args], cwd=REPO, env=dict(os.environ, PYTHON=sys.executable), stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGTERM)
            out, err = p.communicate(timeout=10)
        except (subprocess.TimeoutExpired, ProcessLookupError):
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            out, err = p.communicate()
        raise subprocess.TimeoutExpired(p.args, timeout, out, err)
    return p.returncode, out, err


def state(tag):
    """read only: oc_install.mjs list (the page's probeUnit with the Effects table), the version over the editor, BACKUP_LIST, the presets in use"""
    o = {"tag": tag, "at": datetime.datetime.now().isoformat(timespec="seconds")}
    try:
        rc, out, err = node("tools/hw/oc_install.mjs", "list", timeout=120)
    except subprocess.TimeoutExpired as e:          # (Round 32, gate2/q4c) the listing printed its whole answer, then did not exit
        out = e.stdout or ""; err = e.stderr or ""
        if isinstance(out, bytes): out = out.decode("utf-8", "replace")
        if isinstance(err, bytes): err = err.decode("utf-8", "replace")
        j = out.find("{")
        try:
            json.loads(out[j:]) if j >= 0 else None
            complete = j >= 0
        except ValueError:
            complete = False
        if not complete:                            # (an incomplete answer is still a failure)
            raise
        rc = 0; o["probe_late_exit"] = "oc_install.mjs list printed a complete answer but did not exit within 120 s (the group killed)"
    i = out.find("{")
    try:
        o["probe"] = json.loads(out[i:]) if i >= 0 else None
    except ValueError:
        o["probe"] = None
    if rc:
        o["probe_error"] = (err or out)[-400:]
    try:
        u = fm1hw.Unit()
        try:
            o["describe"] = fm1hw.describe(u)
            lib = fm1hw.library(u)
            o["objects"] = lib["objects"]
            o["presets_used"] = lib["library"]["used"]
        finally:
            u.close()
    except BaseException as e:                           # (a stock unit, or a unit in update mode: no editor; recorded)
        o["editor_error"] = repr(e)[:300]
    log({"state": o})
    return o


def backup(tag):
    path = os.path.join(A.out, f"backup-{A.label}-{tag}-{datetime.datetime.now():%Y%m%d-%H%M%S}.json")
    rc, out, err = node("tools/hw/oc_install.mjs", "backup", path)
    ok, n = rc == 0 and os.path.exists(path), None
    if ok:
        try:
            n = len(objects_of(path))                    # (read back: it parses and names its objects)
            ok = n > 0
        except (ValueError, KeyError, OSError):
            ok = False
    log({"backup": tag, "file": path if ok else None, "ok": ok, "objects": n, "msg": (out + err).strip()[-300:],
         "restore": RESTORE_HINT})
    if not ok:
        raise SystemExit(f"q4_install: the backup ({tag}) failed or does not read back: nothing more is done")
    print(f"q4_install: BACKUP {path} ({n} objects). {RESTORE_HINT}", flush=True)
    return path


RESTORE_HINT = ("Restore it with web/editor.html, Complete backup > Restore backup, on the firmware it was taken on or a newer one: a backup taken on a "
                "Nightly is refused by 0.15.0 Standard (web/fm1backup.js: an object that firmware does not support), so put the Nightly back first; "
                "if anything was changed while the Standard ran, take a second backup there before going on.")
RECOVERY_HINT = ("If the FM-1 does not start (or shows only the update screen and the page cannot reach it): docs/RECOVERY.md, \"FM-1 USB recovery\" "
                 "(ROM recovery mode and tools/fm1_recover.py); for the stock path its section \"Return to stock from running Melodee\". Do not try "
                 "another way first; nothing more is done here.")


def objects_of(path):
    return {o["id"]: (o["size"], o["crc"]) for o in json.load(open(path))["objects"]}


# (Round 32, q4c) the live page's Standard build (build-dual, label "Standard v0.15.0", no hash) as its firmware answers INFO: confirmed on the unit
# (captures/r32/gate2/q4c: the fresh read after case a's install, "ORANGE CAT v0.15.0-d6134"). cdp_install.mjs --expect-info: the module stage's match
STANDARD_INFO = "v0.15.0-d6134"


def page(step, build=None, stock=None, expect=None, take_backup=True, ticks=None, remove=None, expect_info=None):
    """(review, Round 31) a complete backup, read back, before every install from the page (take_backup False only where no editor answers:
    a unit on stock V15 holds no Orange Cat data); (Round 32) every confirm dialog of the page answered by the --answers rules (an unmatched
    one cancelled: the run stops), never put to an operator"""
    if take_backup:
        A_BACKUPS[step] = backup(f"before-{step}")
    d = os.path.join(A.out, step)
    cmd = ["tools/hw/cdp_install.mjs", "--url", A.url, "--out", d, "--minutes", str(A.minutes), "--retries", "1"]   # (Round 32) one install attempt per build (SPEC.md 13.1)
    cmd += ["--stock", os.path.abspath(stock)] if stock else ["--build", build]
    if expect:
        cmd += ["--expect", expect]
    if expect_info or expect:                             # (q4c) the module stage's INFO match, with a hash (the Nightly's own --expect has one)
        cmd += ["--expect-info", expect_info or expect]
    if remove:
        cmd += ["--remove", remove]
    if ticks:
        cmd += ["--ticks", ticks]
    rules = answers_for(step)
    f = os.path.join(A.out, f"answers-{step}.json")
    json.dump(rules, open(f, "w"), indent=1)
    cmd += ["--answers", f]                              # (Round 32: always; no question goes to an operator, never a blind yes)
    log({"page": step, "cmd": "node " + " ".join(cmd)})
    p = subprocess.run(["node", *cmd], cwd=REPO, timeout=A.minutes * 60 * 3 + 300, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True)
    sys.stdout.write(p.stdout[-6000:])
    last = p.stdout.strip().splitlines()[-1] if p.stdout.strip() else "{}"
    try:
        res = json.loads(last)
    except ValueError:
        res = {"ok": False, "error": "no result line"}
    short = {"page": step, "ok": res.get("ok"), "error": res.get("error"), "plan": res.get("plan"), "page_versions": res.get("page"), "chosen": res.get("chosen"),
             "stock_check": res.get("stockCheck"), "downloads": res.get("downloads"), "final": res.get("final"), "ticks": res.get("ticks"),
             "attempts": [{k: a.get(k) for k in ("attempt", "status", "timedOut", "dialogs", "fwWrites", "fwWriteMax", "summary", "resume")} for a in res.get("attempts", [])]}
    short["unmatched_dialogs"] = res.get("unmatched")
    log(short)
    if res.get("unmatched"):
        raise SystemExit(f"q4_install: the page asked something no --answers rule matches (answered Cancel): {res['unmatched']}: stopped")
    time.sleep(5.0)                                      # (the unit's ports settle after Chrome closes)
    return res


def answers_for(step):
    """--answers FILE (default q4_answers_example.json): a list of {starts, answer} (every step), or an object of such lists by case ("a", "c",
    "d", "b") or by step name ("a1-standard", ...), the step's own list first"""
    d = json.load(open(A.answers or ANSWERS))
    if isinstance(d, list):
        return d
    for k in (step, A.case):
        if k in d:
            return d[k]
    return []                                            # (nothing for this step: any dialog stops it)


def nightly(step, take_backup=True, ticks=None, remove=None, fx_want=None):
    """fx_want (rev-set, fx-set): {module id: True (registered, state 7) | False (absent)} judged in the Effects table after the plan's starts"""
    if not A.expect:
        raise SystemExit("q4_install: a Nightly install needs --expect VERSION (the version the page must offer; Round 32)")
    confirm("INSTALL", f"install the Nightly ({A.nightly_build}, expecting {A.expect}) from {A.url} onto the unit now?"
            + (f" (the page's boxes: {ticks}{'; first ' + remove + ' taken off by the page' + chr(39) + 's Remove' if remove else ''})" if ticks or remove else ""))
    r = page(step, build=A.nightly_build, take_backup=take_backup, expect=A.expect, ticks=ticks, remove=remove)
    if fx_want is not None and not r.get("ok"):
        raise SystemExit(f"q4_install: {step}: the page did not install (NOT ok): {r.get('error') or r.get('final')}")
    if r.get("ok"):
        s = state(f"{step}: the modules")
        if fx_want is not None:
            fx = ((s.get("probe") or {}).get("fx") or {}).get("effects")
            rows = fx_set_rows(fx, fx_want)
            log({"fx_set_judged": step, "rows": rows, "ok": all(x["ok"] for x in rows)})
            if not all(x["ok"] for x in rows):
                raise SystemExit(f"q4_install: {step}: the Effects table is not the set's: {[x for x in rows if not x['ok']]}")
        lay, src = (layout_of(A.layout), "--layout (override)") if A.layout else (plan_layout(r.get("plan")), "the page's plan (its log's plan line)")
        if not lay:
            raise SystemExit(f"q4_install: {step}: the page printed no plan line (a unit with 18 starts, or a page before Round 32): give --layout to judge the starts")
        ok, rows = judge_layout(s.get("probe"), lay)
        log({"modules_judged": step, "by": src, "plan": r.get("plan"), "ok": ok, "rows": rows})
        if not ok:
            raise SystemExit(f"q4_install: {step}: a module of the layout is not registered at its start: {[x for x in rows if not x['ok']]}")
    return r


NAME_OF_FX = {v: k for k, v in FX_ID_OF.items()}
A_BACKUPS = {}                                           # the step -> the backup page() took before it (the way back names it)
FX_SETS = {                                              # (Round 32, 7.37 Q1) the two effect levels: the driver's boxes and the Effects table they must give
    "rev-set": {"remove": "fxlayer", "ticks": "+reverbmodes,-fxlayer", "want": {2: True, 3: False}},
    "fx-set": {"remove": None, "ticks": "-reverbmodes,+fxlayer", "want": {3: True, 2: False}},
}


def fx_set_rows(effects, want):
    """the Effects table (oc_install.mjs list: fx.effects) against {id: True (state 7) | False (absent)} -> rows; no table: every row fails"""
    rows = []
    for mid, present in want.items():
        x = next((e for e in (effects or []) if e.get("id") == mid), None) if effects is not None else None
        good = effects is not None and ((x is not None and x.get("state") == 7) if present else x is None)
        rows.append({"module": NAME_OF_FX[mid], "want": "registered (state 7)" if present else "absent", "got": x if effects is not None else "no Effects table", "ok": good})
    return rows


def version_matches(info, expect):
    """(review of f7f81713) INFO's version ("ORANGE CAT v0.16.0-e2696") against --expect ("0.16.0-e2696a"): X.Y.Z equal, the hashes the shorter a
    prefix of the longer, 5 digits at least (hiss.py ocm_for's rule); no hash on either side: X.Y.Z equal only when neither has one"""
    m = re.search(r"v?(\d+\.\d+\.\d+(?:-[0-9a-f]+)?)\s*$", info or "")
    e = re.search(r"v?(\d+\.\d+\.\d+(?:-[0-9a-f]+)?)\s*$", (expect or "").strip())
    if not m or not e:
        return False
    (b1, _, h1), (b2, _, h2) = m.group(1).partition("-"), e.group(1).partition("-")
    return b1 == b2 and ((not h1 and not h2) or (bool(h1) and bool(h2) and min(len(h1), len(h2)) >= 5 and (h1.startswith(h2) or h2.startswith(h1))))


def case_fx_set(step):
    """(Round 32) rev-set / fx-set: (review of f7f81713) the unit checked first, read only: INFO's version is --expect's and FX_TABLE holds the other
    level's set (rev-set: FX LAYER state 7, REVERB MODES absent; fx-set the mirror), else refused before the backup and the driver. Then a backup
    (page()), the driver with the set's boxes, the plan's starts and the Effects table judged (nightly()); a failure prints the way back"""
    st = FX_SETS[step]
    A_BACKUPS.pop(step, None)
    s0 = state(f"{step}: before (the check)")
    ver = (s0.get("describe") or {}).get("version")
    fx = ((s0.get("probe") or {}).get("fx") or {}).get("effects")
    before = {k: not v for k, v in st["want"].items()}
    rows = fx_set_rows(fx, before)
    problems = ([] if version_matches(ver, A.expect) else [f"the unit runs {ver!r}, not --expect {A.expect!r}'s build"]) + [
        f"{x['module']}: want {x['want']}, got {x['got']}" for x in rows if not x["ok"]]
    log({"fx_set_check": step, "version": ver, "expect": A.expect, "rows": rows, "ok": not problems})
    if problems:
        raise SystemExit(f"q4_install: {step}: refused before anything is written (no backup, no page): the unit is not at the level this step starts from: {problems}")
    try:
        return nightly(step, ticks=st["ticks"], remove=st["remove"], fx_want=st["want"])
    except SystemExit as e:
        if step not in A_BACKUPS:                        # (refused before the backup, e.g. a confirm word missing: nothing was written)
            raise
        back = ("run fx-set (q4_install.py OUT LABEL fx-set --expect V), or the page's Install with the default ticks: it puts FX LAYER back and takes REVERB MODES off"
                if step == "rev-set" else "the page's Install with the default ticks again (fx-set); FX LAYER and DUB TAPE are what the FX level needs")
        msg = f"{e} | THE WAY BACK: {back}; the backup taken before this step: {A_BACKUPS.get(step) or '(none taken)'}. {RESTORE_HINT}"
        log({"fx_set_failed": step, "error": str(e), "way_back": back, "backup": A_BACKUPS.get(step)})
        print(f"q4_install: {msg}", flush=True)
        raise SystemExit(msg)


def case_a():
    s0 = state("a: before")
    print(f"q4_install: case a. The backup taken next is the Nightly's: {RESTORE_HINT}", flush=True)
    cap = CAPTURE(A.out)
    if not cap.present():                                # (the owner's decision: case a is judged by the renders too; refused before any write)
        raise SystemExit("q4_install: case a renders every project and preset from the AUDIO4c (BUILD.md 7.37, the owner's decision on Q4 case (a)): "
                         "no AUDIO4c capture card (arecord -l): refused, nothing written")
    confirm("INSTALL", f"install {A.standard} Standard (build-dual) from {A.url} onto the unit now? (a downgrade from a Nightly: the page's own warnings apply)")
    if not A.no_seed:                                    # (review) every word checked before the first write
        confirm("SEED", "write the seed (project slot A with a pool phrase and a scene, user presets U71 and U72) over the editor?")
    b0 = backup("before-a1-standard")                    # (review) restored at the end, on the Nightly (the seed's slots 70, 71 and slot A come back too)
    try:
        r2, ok, res = case_a_run(cap, b0)
    except BaseException as e:                           # (review) a failed install, a refused seed, a stop: the restore is owed
        pending_restore(b0, f"case a stopped before its restore: {e.code if isinstance(e, SystemExit) else repr(e)}", [])
    rs = restore_backup(b0, "a: the unit as before a1 (the Nightly's backup), on the Nightly")
    if not rs["ok"]:
        pending_restore(b0, f"case a: the restore does not verify: {rs['problems'][:4]}", rs.get("written", []))
    if not ok:
        raise SystemExit(f"q4_install: case a: NOT kept: views {res['views']['differences'][:6]} renders {[r for r in res['views']['renders'] if not r['ok']][:4]} "
                         f"stored {sum((d['unexplained'] for d in res['stored']), [])[:6]} repeatability {res['repeatability_why'][:4]}")
    return r2


def views_of(cap, tag, music_first, music_backup, repeat=False):
    """(BUILD.md 7.37, the owner's decision on Q4 case (a)) the derived views and renders of everything the unit holds, saved to OUT; with repeat
    every rendered object's repeatability (before the Nightly); then the owner's music put back: objects 0 and 84 (the music loaded and its
    lists) written from `music_backup` (taken before the views, on this firmware) and read back, so the music in RAM is not the last slot loaded"""
    objs = QV.b64objects(music_backup)

    def put_back(u):
        done = {}
        for oid in (0, 84):                              # (restoreBackup's order: the music, then its arrangement)
            if oid in objs and objs[oid]:
                UO.put_object(u, oid, objs[oid], log=lambda line: log({"put_back": json.loads(line)}))
                done[oid] = len(objs[oid])
        now = UO.backup_list(u, arr=True)
        bad = [oid for oid in done if now.get(oid) != (len(objs[oid]), UO.crc32(objs[oid]))]
        if bad:
            raise UO.Refused(f"q4_install: the music put back does not read back (objects {bad}): {music_backup}")
        return {"from": music_backup, "objects": done}
    u = fm1hw.Unit()
    try:
        v = QV.views(u, cap, f"{A.label}-{tag}", render=True, log=log, music_first=music_first, put_back=put_back,
                     repeats=QV.REPEATS if repeat else 0)
    finally:
        u.close()
    rep = v.pop("repeatability", None)
    f = os.path.join(A.out, f"q4-views-{A.label}-{tag}.json")
    json.dump({"views": v, "repeatability": rep}, open(f, "w"), indent=1, default=str)
    log({"case": "a", "views": tag, "file": f, "projects": sorted(v["projects"], key=int), "presets": sorted(v["presets"], key=int),
         "phrases": sorted(v["phrases"], key=int), "scenes": sorted(v["scenes"])})
    return v, rep


def case_a_run(cap, b_pre_a1=None):
    """case a from the Standard install to the judgement (no restore: the caller's) -> (r2, ok, result). BUILD.md 7.37, the owner's decision:
    the derived views and renders of every project, user preset, pool phrase and scene before and after, and the stored records' differences
    each explained from q4_views.CAUSES"""
    r1 = page("a1-standard", build="build-dual", expect=A.standard, take_backup=False,
              expect_info=STANDARD_INFO if A.standard == "0.15.0" else None)   # (q4c) another --standard: its INFO unknown here, the module stage refuses
    if not r1.get("ok"):
        raise SystemExit("q4_install: the Standard install did not end clean: stop and look (nothing more is done)")
    s1 = state("a: after Standard")
    manifest = None
    if not A.no_seed:                                    # (Round 32) the plan's objects written over the editor, not on the panel
        manifest = seed_objects()
    b_saved = backup("a-saved")
    v1, rep = views_of(cap, "before", False, b_saved, repeat=True)      # (on the Standard: what the Nightly must keep, rendered)
    b_pre = backup("a-before-nightly")
    r2 = nightly("a2-nightly", take_backup=False)
    s2 = state("a: after the Nightly")
    if not r2.get("ok"):                                 # (Round 31) a refusal (no "Result:" line) is not an install: nothing to compare
        log({"case": "a", "ok": False, "error": r2.get("error") or r2.get("final")})
        raise SystemExit(f"q4_install: case a: the Nightly install did not end clean (NOT ok): {r2.get('error') or r2.get('final')}")
    b_after = backup("a-after")
    v2, _ = views_of(cap, "after", True, b_after)
    b_views = backup("a-after-views")
    names = {}
    try:
        u = fm1hw.Unit()
        try:
            names = u.info()["engines"]
        finally:
            u.close()
    except BaseException:                                # (the engines' names only label the report)
        pass
    sv = None
    if manifest:
        u = fm1hw.Unit()
        try:
            sv = UO.verify(u, manifest, log=lambda line: None)
        finally:
            u.close()
    ok, res = judge_a(v1, v2, rep, {"pre_a1": b_pre_a1, "saved": b_saved, "pre": b_pre, "after": b_after, "views": b_views}, names, sv)
    cmpv = res["views"]
    if cmpv["render_failures"]:
        print("q4_install: RENDER FAILURES (for the owner to rule on; not passed):\n  " + "\n  ".join(cmpv["render_failures"]), flush=True)
    return r2, ok, res


def judge_a(v1, v2, rep, bk, names=None, sv=None):
    """case a's judgement from its views (before, after), the repeatability and the backups {pre_a1, saved, pre, after, views} -> (ok, result);
    logged. (q4c) hidden by 0.15.0: what 0.15.0 could not read and the Nightly shows as the pre-a1 backup held it (QV.hidden_by_015)"""
    hidden = QV.hidden_by_015(bk["pre_a1"], bk["pre"], bk["views"], v2) if bk.get("pre_a1") else None
    stored = [QV.diff_backups(bk["saved"], bk["pre"], what="a-saved -> a-before-nightly (the tool's own loads and renders on 0.15.0, the music put back)"),
              QV.diff_backups(bk["pre"], bk["after"], what="a-before-nightly -> a-after (the upgrade: every object)", hidden=hidden),
              QV.diff_backups(bk["pre"], bk["views"], what="a-before-nightly -> a-after-views (every object, the music put back)", hidden=hidden)]
    explained = set().union(*(d["explained_phrases"] for d in stored))
    rep = rep or {}
    rep_why = list(rep.get("chain_why") or []) + [f"{k}: {w}" for k, x in (rep.get("objects") or {}).items() for w in x["why"]]
    ob, ov = QV.b64objects(bk["pre"]), QV.b64objects(bk["views"])
    same = {k: ob.get(QV.bank_obj(int(k) - 1)) == ov.get(QV.bank_obj(int(k) - 1)) and QV.bank_obj(int(k) - 1) in ob for k in v1["presets"]}
    cmpv = QV.compare_views(v1, v2, tol=rep, explained_phrases=explained, pool_before=QV.pool_phrases(bk["pre"]), pool_after=QV.pool_phrases(bk["views"]),
                            engine_names=names or {v: k for k, v in fm1hw.ENGINES.items()}, hidden=hidden, presets_stored_same=same,
                            host_renders=getattr(A, "host_renders", None) or QV.HOST_RENDERS)
    ok = cmpv["ok"] and all(d["ok"] for d in stored) and not rep_why
    res = {"views": cmpv, "stored": stored, "repeatability": {k: {m: x[m] for m in ("spread", "tol", "fit", "why")} for k, x in (rep.get("objects") or {}).items()},
           "repeatability_why": rep_why, "hidden": hidden and {k: hidden[k] for k in ("phrases", "slots", "refused")}}
    log({"case": "a", "ok": ok, "views_differing": cmpv["differences"], "normalised": cmpv["normalised"], "new_fields": cmpv["new_fields"],
         "renders": cmpv["renders"], "render_failures": cmpv["render_failures"], "not_rendered": cmpv["not_rendered"],
         "stored": [{k: d[k] for k in ("what", "objects", "unexplained", "new", "ok")} for d in stored], "hidden_by_015": res["hidden"],
         "repeatability": res["repeatability"], "repeatability_why": rep_why, "seed_verified": sv, "backups": bk,
         "checked": "every project slot, user preset, pool phrase and scene loaded over the editor and decoded (q4_views.views: parameters, steps, "
                    "each bank's motion (MOTION 64), the lists), the pool's phrases decoded from their chunks (steps, motion, recorded notes), each "
                    "project and preset rendered from the AUDIO4c and compared within its own repeatability; every stored byte difference explained",
         "not_checked": "a scene launched and heard (no editor command launches one: its decoded view is judged); recorded notes in RAM (no editor "
                        "command reads them: compared as stored); the AUDIO4c's analog path only (USB reads digital zero)",
         "pass_mark": "BUILD.md 7.37, the owner's decision on Q4 case (a): views equal after the listed normalisations, renders within tolerance, no unexplained byte"})
    return ok, res


def a_judge(src):
    """(q4c) case a judged again from a finished run's files in `src` (no unit): q4-views-LABEL-before/-after.json and the latest backup of each
    tag (before-a1-standard, a-saved, a-before-nightly, a-after, a-after-views) -> exit 0 kept, 1 not"""
    import glob

    def latest(tag):
        f = sorted(glob.glob(os.path.join(src, f"backup-{A.label}-{tag}-*.json")))
        if not f:
            raise SystemExit(f"q4_install: a-judge: no backup-{A.label}-{tag}-*.json in {src}")
        return f[-1]
    vb = json.load(open(os.path.join(src, f"q4-views-{A.label}-before.json")))
    va = json.load(open(os.path.join(src, f"q4-views-{A.label}-after.json")))
    bk = {"pre_a1": latest("before-a1-standard"), "saved": latest("a-saved"), "pre": latest("a-before-nightly"), "after": latest("a-after"),
          "views": latest("a-after-views")}
    ok, res = judge_a(vb["views"], va["views"], vb.get("repeatability"), bk)
    cmpv = res["views"]
    line = (f"q4_install: a-judge {src}: case a {'KEPT' if ok else 'NOT kept'}: {len(cmpv['differences'])} view differences, "
            f"{sum(len(d['unexplained']) for d in res['stored'])} unexplained stored ranges, {len(cmpv['render_failures'])} render failures, "
            f"{len(res['repeatability_why'])} repeatability problems; hidden by 0.15.0: phrases {sorted(res['hidden']['phrases'], key=int) if res['hidden'] else []}, "
            f"slots {sorted(res['hidden']['slots']) if res['hidden'] else []}")
    print(line, flush=True)
    for x in cmpv["differences"] + sum((d["unexplained"] for d in res["stored"]), []) + cmpv["render_failures"] + res["repeatability_why"]:
        print("  " + x, flush=True)
    return 0 if ok else 1


STORED_RECORDS = list(range(2, 29)) + list(range(64, 84))


def restore_backup(path, what):
    """(review, Round 32) the backup written back (unit_objects.restore: web/fm1backup.js restoreBackup's order, then BACKUP_LIST 0 and 1 compared
    with the file) -> its result; a refusal (a suite, the transport, an object the firmware refuses) is a result not ok"""
    try:
        if UO.suites_running():
            raise UO.Refused("q4_install: a host suite is running: the restore is refused")
        u = fm1hw.Unit()
        try:
            was, now = json.load(open(path)).get("firmware"), u.info()["version"]
            if was != now:                               # (review) restored only on the firmware it was taken on: no other firmware's re-pack compared
                raise UO.Refused(f"q4_install: the backup was taken on {was}, the unit runs {now}: restore it on {was}")
            r = UO.restore(u, path, log=lambda line: None)
        finally:
            u.close()
    except SystemExit as e:
        r = {"restore": path, "ok": False, "written": getattr(e, "done", []), "problems": [str(e.code if isinstance(e.code, str) else e)]}
    log({"restored": what, **r})
    return r


def pending_restore(path, why, done):
    """(review) a restore owed: OUT/PENDING-RESTORE-LABEL.json and the log's last lines say which backup, onto which firmware, what was
    written already and the command; then the run stops non-zero"""
    try:
        fw = json.load(open(path)).get("firmware")
    except (OSError, ValueError, AttributeError):
        fw = None
    cmd = f"{sys.executable} tools/hw/unit_objects.py {A.out} {A.label}-restore restore --backup {path} --confirm RESTORE"
    rec = {"pending_restore": path, "onto_firmware": fw, "why": why, "objects_written_already": list(done), "command": cmd,
           "at": datetime.datetime.now().isoformat(timespec="seconds"),
           "note": "install that firmware first if the unit runs another (a Nightly's backup is refused by 0.15.0); the restore writes every object again"}
    f = os.path.join(A.out, f"PENDING-RESTORE-{A.label}.json")
    json.dump(rec, open(f, "w"), indent=1)
    log(rec)
    print(f"q4_install: PENDING RESTORE ({f}): {path} onto {fw}. Run: {cmd}", flush=True)
    raise SystemExit(f"q4_install: {why}; PENDING RESTORE of {path} onto {fw}: {cmd}")


def wipe_backups_file():
    return os.path.join(A.out, f"q4-wipe-backups-{A.label}.json")


def record_wipe_backup(step, path):
    """(review) each wipe's own backup, in order: case b restores the first (the unit before any wipe of this unit)"""
    f = wipe_backups_file()
    rows = json.load(open(f)) if os.path.exists(f) else []
    rows.append({"step": step, "backup": path, "at": datetime.datetime.now().isoformat(timespec="seconds")})
    json.dump(rows, open(f, "w"), indent=1)


def seed_objects():
    """(Round 32) unit_objects.seed after a backup taken now and checked against the unit (unit_objects.preconditions: no suite, stopped)"""
    path = backup("a-before-seed")
    u, _ = UO.preconditions(fm1hw.Unit, A.out, A.label, backup=path, tool="q4_install")
    try:
        m = UO.seed(u, A.out, A.label, log=lambda line: log({"seed": json.loads(line)}))
    finally:
        u.close()
    return m


def checked_backup(tag, given):
    """(review, Round 31) before a wipe: --backup FILE (it must read back) or a new backup now (read back)"""
    if given:
        try:
            n = len(objects_of(given))
        except (ValueError, KeyError, OSError) as e:
            raise SystemExit(f"q4_install: --backup {given} does not read back ({e!r}): refused")
        if not n:
            raise SystemExit(f"q4_install: --backup {given} holds no objects: refused")
        log({"backup_given": given, "objects": n})
        return given
    return backup(tag)


def mod_remove_all():
    confirm("WIPE", "erase the WHOLE module area (MOD_REMOVE 127: every engine and effect module, the tail region too)? The page installs them again")
    record_wipe_backup("b-wipe-modules", checked_backup("before-b-wipe-modules", A.backup))
    u = fm1hw.Unit()
    try:
        before = u.modules()
        r = u.req(124, [127], timeout=30.0)
        time.sleep(1.0)
        after = u.modules()
        log({"b": "modules", "command": "MOD_REMOVE 127 (editor 124)", "rc": r[0] if r else None, "reply": r, "starts_before": before, "starts_after": after})
    finally:
        u.close()
    s = state("b: after the module area erase")
    left = modules_left(after, s.get("probe"))
    if left:
        raise SystemExit(f"q4_install: the module area is not empty after MOD_REMOVE 127: {left}")


def wipe(tag, fn, what):
    """(Round 32) a wipe over the editor (unit_objects): the backup (given or taken now) checked against the unit, no suite, stopped"""
    confirm("WIPE", what)                                # (review) the word before the backup and before any write
    path = checked_backup(tag, A.backup)
    record_wipe_backup(tag, path)
    u, _ = UO.preconditions(fm1hw.Unit, A.out, A.label, backup=path, tool="q4_install")
    try:
        return fn(u, log=lambda line: log({"b": json.loads(line)}))
    finally:
        u.close()


def presets_wipe():
    return wipe("before-b-wipe-presets", UO.wipe_presets, "erase EVERY user preset (the editor's library Erase, slot by slot)?")


def projects_wipe():
    return wipe("before-b-projects", UO.wipe_projects,
                "empty every project slot A..D (BACKUP_PUT of objects 2..5 with size 0: the backup restore's path; then 64..67 where listed)?")


def modules_left(starts, probe):
    """(Round 32) what a whole-area erase left: a start not empty (MD_EMPTY 0) or an effect module in the table"""
    left = [f"start {k}: state {x['state']}" for k, x in enumerate(starts or []) if x.get("state")]
    left += [f"effect module {e.get('id')} at start {e.get('start')}" for e in (((probe or {}).get("fx") or {}).get("effects") or [])]
    return left if starts is not None else ["MOD_INFO not answered"]


def identity(path_against=None):
    import unit_guard as UG
    u = fm1hw.Unit()
    try:
        idn = UG.image_identity(u)
    finally:
        u.close()
    f = os.path.join(A.out, f"identity-{A.label}-{datetime.datetime.now():%Y%m%d-%H%M%S}.json")
    json.dump(idn, open(f, "w"), indent=1)
    out = {"identity": idn, "file": f}
    if path_against:
        was = json.load(open(path_against))
        out["against"] = path_against
        out["equal"] = bool(idn.get("image")) and was.get("image") == idn.get("image") and was.get("version") == idn.get("version")
    log(out)
    print(f"q4_install: IMAGE {idn['id']}" + ("" if not path_against else f": {'EQUAL to' if out['equal'] else 'NOT EQUAL to'} {was.get('id')}"), flush=True)
    return out


def case_c():
    want = re.search(r'STOCK_V15_SHA256 = "([0-9a-f]{64})"', open(os.path.join(REPO, "web/fm1pkg.js")).read()).group(1)
    got = hashlib.sha256(open(A.stock, "rb").read()).hexdigest()
    log({"c": "stock file", "file": os.path.abspath(A.stock), "sha256": got, "page_sha256": want, "match": got == want})
    if got != want:
        raise SystemExit("q4_install: the stock file's digest is not the page's STOCK_V15_SHA256: refused")
    state("c: before the stock restore")
    confirm("STOCK", "return the unit to the official V15 firmware through the page's stock section now? (the page backs the unit up first: the file is kept in OUT)")
    r = page("c1-stock", stock=A.stock)
    if not r.get("ok"):
        print(f"q4_install: the stock restore did not end clean. {RECOVERY_HINT}", flush=True)
        log({"c": "stock restore not clean", "recovery": RECOVERY_HINT})
        raise SystemExit("q4_install: stop and look (nothing more is done)")
    dl = os.path.join(A.out, "c1-stock", "downloads")
    files = [os.path.join(dl, f) for f in sorted(os.listdir(dl))] if os.path.isdir(dl) else []
    good = []
    for f in files:
        try:
            if objects_of(f):
                good.append(f)
        except (ValueError, KeyError, OSError):
            pass
    log({"c": "the page's backup download", "files": files, "readable": good})
    if not good:
        raise SystemExit(f"q4_install: the page's own backup is not in {dl} (or does not read back): stop before installing over it "
                         f"(this script's own backup from before the stock restore is in OUT)")
    state("c: on stock V15 (the editor does not answer there: expected)")
    r2 = nightly("c2-nightly", take_backup=False)    # (stock V15 has no editor and no Orange Cat data to back up)
    state("c: after the Nightly")
    log({"case": "c", "ok": bool(r2.get("ok")), "error": None if r2.get("ok") else (r2.get("error") or r2.get("final"))})
    if not r2.get("ok"):                                 # (Round 31) a refusal (no "Result:" line) is NOT ok
        raise SystemExit(f"q4_install: case c: the Nightly install did not end clean (NOT ok): {r2.get('error') or r2.get('final')}")
    return r2


def case_d():
    s0 = state("d: before")
    r = nightly("d-repeat")
    s1 = state("d: after")
    a = r.get("attempts", [])
    last = a[-1] if a else {}
    wrote = [l for l in last.get("summary", []) if re.search(r"\binstalled\b", l) and "already" not in l]
    # (Round 31, found in the rehearsal: the page refused the install with its room meter, no "Result:" line, and this said "nothing written nothing asked": true) the
    # case's verdict is the page's: only an install the page ended with its result counts; a refusal is a failed case, with the page's text
    ok = bool(r.get("ok"))
    log({"case": "d", "ok": ok, "error": None if ok else (r.get("error") or r.get("final")), "fw_writes": last.get("fwWrites"), "questions": last.get("dialogs"),
         "parts_written": wrote, "attempts": len(a),
         "nothing_written_nothing_asked": ok and bool(a) and last.get("fwWrites") == 0 and not last.get("dialogs") and not wrote})
    if not ok:
        raise SystemExit(f"q4_install: case d: the page did not install (NOT ok): {r.get('error') or r.get('final')}")
    return r


def main():
    global A
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out"); ap.add_argument("label")
    ap.add_argument("case", choices=("state", "a", "a-judge", "b-wipe-modules", "b-wipe-presets", "b-projects", "b", "c", "d", "plan", "identity", "rev-set", "fx-set"))
    ap.add_argument("--expect", help="the version the page must offer for the Nightly (required for every Nightly install)")
    ap.add_argument("--layout", default=None, help=f"an override of the page's plan: where each module must be registered after a Nightly install (e.g. {DEFAULT_LAYOUT})")
    ap.add_argument("--against", help="identity: an earlier identity file to compare with")
    ap.add_argument("--url", default=LIVE)
    ap.add_argument("--nightly-build", default="build-nightly-dual")
    ap.add_argument("--standard", default="0.15.0")
    ap.add_argument("--stock")
    ap.add_argument("--minutes", type=float, default=25.0)
    ap.add_argument("--no-seed", action="store_true", help="case a: no seed written: the objects the unit holds after the Standard are compared")
    ap.add_argument("--yes", action="store_true", help="no typed INSTALL confirmation (WIPE and STOCK are always typed)")
    ap.add_argument("--answers", default=ANSWERS, help="the page's questions answered by rule (default tools/hw/q4_answers_example.json); an unmatched one stops the run")
    ap.add_argument("--confirm", action="append", choices=("WIPE", "STOCK", "INSTALL", "SEED"), help="the word that stands for a typed confirmation, for this invocation (logged)")
    ap.add_argument("--host-renders", default=None, help="case a: the host's MACRO VA renders ({key}-0.15.0.wav and {key}-<fix>.wav, r32_render.c; "
                    "default ~/OrangeCat-work/audition/macro-upgrade-2026-11-28): the owner's decision of November 28")
    ap.add_argument("--from", dest="from_dir", help="a-judge: the OUT of a finished case a (its views, backups, renders); nothing is sent to a unit")
    ap.add_argument("--backup", help="b's wipes: a backup file already taken (it must read back); else one is taken first")
    A = ap.parse_args()
    os.makedirs(A.out, exist_ok=True)
    log({"q4": A.case, "label": A.label, "url": A.url, "at": datetime.datetime.now().isoformat(timespec="seconds")})
    return run_case()


def run_case():
    if A.case == "plan":
        order = plan_order()
        f = os.path.join(A.out, f"q4-plan-{A.label}.json")
        json.dump({"seed": PLAN_SEED, "order": order}, open(f, "w"))
        log({"plan": order, "seed": PLAN_SEED, "file": f})
        print("q4_install: the order: " + " ".join(order), flush=True)
        return 0
    if A.case == "a-judge":
        if not A.from_dir:
            raise SystemExit("q4_install: a-judge needs --from OUTDIR")
        return a_judge(A.from_dir)
    if A.case == "identity":
        r = identity(A.against)
        return 0 if (not A.against or r["equal"]) else 1
    if A.case in ("a", "b", "c", "d", "rev-set", "fx-set") and not A.expect:
        raise SystemExit("q4_install: cases a, b, c, d, rev-set and fx-set install the Nightly: --expect VERSION is required (Round 32)")
    if A.layout:
        layout_of(A.layout)
    if A.case == "state":
        state("state")
    elif A.case == "a":
        case_a()
    elif A.case == "b-wipe-modules":
        mod_remove_all()
    elif A.case == "b-wipe-presets":
        presets_wipe()
    elif A.case == "b-projects":
        projects_wipe()
    elif A.case == "b":
        state("b: before the install (wiped)")
        rb = nightly("b-nightly")
        state("b: after the Nightly")
        log({"case": "b", "ok": bool(rb.get("ok")), "error": None if rb.get("ok") else (rb.get("error") or rb.get("final"))})
        rows = json.load(open(wipe_backups_file())) if os.path.exists(wipe_backups_file()) else []
        if not rb.get("ok"):
            if rows:
                pending_restore(rows[0]["backup"], f"case b: the page did not install (NOT ok): {rb.get('error') or rb.get('final')}", [])
            raise SystemExit(f"q4_install: case b: the page did not install (NOT ok): {rb.get('error') or rb.get('final')}")
        if not rows:
            raise SystemExit(f"q4_install: case b: no wipe backup recorded in {wipe_backups_file()}: the unit's data cannot be put back (run the wipes with this OUT and LABEL)")
        rs = restore_backup(rows[0]["backup"], f"b: the unit as before {rows[0]['step']}, on the Nightly")
        if not rs["ok"]:
            pending_restore(rows[0]["backup"], f"case b: the restore does not verify: {rs['problems'][:4]}", rs.get("written", []))
        os.replace(wipe_backups_file(), wipe_backups_file().replace(".json", f"-restored-{datetime.datetime.now():%Y%m%d-%H%M%S}.json"))
    elif A.case == "c":
        if not A.stock:
            raise SystemExit("q4_install: case c needs --stock FM-1.fwsc")
        case_c()
    elif A.case == "d":
        case_d()
    elif A.case in FX_SETS:
        case_fx_set(A.case)
    return 0


if __name__ == "__main__":
    sys.exit(main())
