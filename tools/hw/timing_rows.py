#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Kerem Kilic (Ellic Studio)
"""(Round 36, BUILD.md 7.58) The standing timing rows: run on every Nightly and release image that carries the engines they name, beside seqtest.py.
A row is a fixed load played for 22 s at 120 BPM on the unit's pattern bank 7 (the owner's patterns untouched; unit_guard saves and puts back the
sounds, parameters, globals and patterns, then verifies). Per take: late halves and the worst half (u.stats, after the first 2 s), load, voices.

  W2D2  (judged) WAVE KEYS on tracks 1-2, DDDD SCREAM on tracks 3-4, the realistic pattern on all four (a four-note chord on steps 1 and 9, single
        notes between). Round 36 met its gate with 0 late halves in every take and the worst half 2.72 to 2.83 ms of the 2.90 ms half: within
        0.1 ms. FAIL on any late half in any take: a change that pushes it over is caught before it ships.
  D4    (recorded) DDDD SCREAM on all four tracks, the realistic pattern. Recorded, not judged, unless --judge D4.

A row whose engine is not installed is refused (exit 1), never skipped. Exit 0 only when every judged row passed and the restore verified.

  timing_rows.py OUT LABEL [ROWS=W2D2,D4] [TAKES=3] [--judge ROW,...]"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fm1hw
import unit_guard as UG

HALF_US = 2902                                         # one audio half: 128 frames at 44.1 kHz
BANK, PLAY_S, SETTLE_S, BPM = 7, 22.0, 2.0, 120
ROWS = {
    "W2D2": (("WAVE", "WAVE KEYS"), ("WAVE", "WAVE KEYS"), ("DDDD", "SCREAM"), ("DDDD", "SCREAM")),
    "D4": (("DDDD", "SCREAM"),) * 4,
}
JUDGED = {"W2D2"}


def notes_at(ch, i):
    """the realistic pattern: the chord on steps 1 and 9 (i % 8 == 0), one chord note between"""
    return ch if i % 8 == 0 else (ch[(i // 2) % 4],)


def play_row(u, name, take):
    tracks = ROWS[name]
    engines = [e for e, _ in tracks]
    presets = [u.preset_number(e, p) for e, p in tracks]
    u.setup(engines, presets)
    n = u.info()["nstep"]
    for t, e in enumerate(engines):
        for i in range(n):
            u.step(t, i, notes_at(fm1hw.CHORD[e], i))
    u.trk_off(0)
    st, vo = {}, []

    def during(el):
        if "r" not in st and el >= SETTLE_S:
            u.stats(reset=True); st["r"] = el
        if el >= SETTLE_S + 1.0:
            vo.append(u.trk_off()["voices"])
    u.play(PLAY_S, BPM, during)
    end = u.stats()
    if end.get("schema") != 8 or "r" not in st:              # (schema 2: a reset clears Worst only, so Late would count since boot)
        raise SystemExit(f"timing_rows: row {name} take {take}: the stats window was not reset on schema 8 ({end.get('schema')}, reset {'r' in st}): not judgeable")
    return {"row": name, "take": take, "late": end["late"], "worst_us": end["worst_us"], "margin_us": end.get("budget_us", HALF_US) - end["worst_us"],
            "load_pct": end.get("load_pct"), "voices_max": [max(v[i] for v in vo) for i in range(4)] if vo else None}


def main():
    argv, judged, args = sys.argv[1:], set(JUDGED), []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--judge" or a.startswith("--judge="):
            val = a.split("=", 1)[1] if "=" in a else (argv[i + 1] if i + 1 < len(argv) else "")
            if not val: raise SystemExit("timing_rows: --judge needs ROW[,ROW]")
            judged |= set(val.split(","))
            i += 1 if "=" in a else 2
            continue
        if a.startswith("--"): raise SystemExit(f"timing_rows: unknown flag {a!r}")
        args.append(a); i += 1
    if len(args) < 2:
        print(__doc__); return 2
    out, label = args[0], args[1]
    rows = (args[2] if len(args) > 2 else "W2D2,D4").split(",")
    takes = int(args[3]) if len(args) > 3 else 3
    for r in rows + sorted(judged):
        if r not in ROWS: raise SystemExit(f"timing_rows: no row {r!r} (rows: {', '.join(ROWS)})")
    if takes < 1: raise SystemExit("timing_rows: TAKES must be 1 or more")
    if not judged & set(rows): raise SystemExit(f"timing_rows: no judged row among {rows} (judged: {sorted(judged)}); add one or --judge")
    os.makedirs(out, exist_ok=True)
    logf = os.path.join(out, f"timing-{label}.log")

    def log(o):
        line = json.dumps(o); print(line, flush=True)
        with open(logf, "a") as f: f.write(line + "\n")

    g = UG.Guard("timing_rows", out, label)
    res = {"rows": [], "pass": False}

    def body(u):
        info = u.info()
        mods = u.modules()
        if mods is None: raise SystemExit("timing_rows: refusing to run: the module list was not read (no reply)")
        live = {m["engine"] for m in mods if m["state"] == 7}
        for r in rows:
            for e, p in ROWS[r]:
                if fm1hw.ENGINES[e] not in live:
                    raise SystemExit(f"timing_rows: refusing row {r}: {e} (engine {fm1hw.ENGINES[e]}) is not installed; install it first")
                u.preset_number(e, p)                      # (exits when the preset is not on this firmware)
        saved = g.save(bank=BANK)
        log({"label": label, "version": info["version"], "rows": rows, "takes": takes, "judged": sorted(judged), "saved": saved})
        for take in range(1, takes + 1):
            for r in rows:
                row = play_row(u, r, take); log(row); res["rows"].append(row)
                time.sleep(2.0)
        summ = {}
        for r in rows:
            rr = [x for x in res["rows"] if x["row"] == r]
            ok = all(x["late"] == 0 for x in rr)
            summ[r] = {"late": [x["late"] for x in rr], "worst_us": [x["worst_us"] for x in rr], "min_margin_us": min(x["margin_us"] for x in rr),
                       "judged": r in judged, "pass": ok}
            print(f"timing_rows: {r}: late {summ[r]['late']}, worst {summ[r]['worst_us']} us, least margin {summ[r]['min_margin_us']} us, "
                  f"{'PASS' if ok else 'FAIL'}{'' if r in judged else ' (recorded, not judged)'}", flush=True)
        res["summary"] = summ
        res["pass"] = all(s["pass"] for s in summ.values() if s["judged"])
        json.dump(res, open(os.path.join(out, f"timing-{label}.json"), "w"), indent=1)

    UG.run_guarded(g, body)
    verified = getattr(g, "verified", {}) or {}
    log({"restore": verified, "left": g.left, "pass": res["pass"]})
    return 0 if res["pass"] and verified.get("verify") == "ok" and not g.left else 1


if __name__ == "__main__":
    sys.exit(main())
