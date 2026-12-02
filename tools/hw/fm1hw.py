#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Kerem Kilic (Ellic Studio)
"""Drive an FM-1 over USB for render-time measurements: music and settings only.

  fm1hw.py info                                  identity, version, pack, modules, tracks
  fm1hw.py stats [--reset]                       the Audio numbers (schema 8, else schema 2)
  fm1hw.py flash PACKAGE.fwsc --expect VERSION   tools/fm1_install.py (the page's flow), then the version string checked
  fm1hw.py measure --tracks N --engine E [--seconds T] [--bpm B]
  fm1hw.py table [--set heavy|light|macro] [--seconds T] [--out FILE.json] [--label TEXT]
                                                 N = 1..4 x MACRO, SHAPES, DRUM-X, MIX: worst, budget, late, load (SETS)
  fm1hw.py library [--backup FILE] [--store-slot N]  BACKUP_LIST against a backup file, the shared library's list; a store to a free slot
  fm1hw.py snapshot FILE.json / putback FILE.json  the tracks' engine, preset, mix and steps, saved and written back
  fm1hw.py flashid [--json]                      (Round 27) the flash part, read only (editor 134 FLASH_ID): JEDEC id, status registers, SFDP,
                                                 the firmware's verdict (docs/orangecat/FLASH_CHIPS.md)

What it sends: TRACK (27), PRESET (8), TRACK_MIX (28), TRACK_STEP (30), GET / SET of the global CLK (2, 3), DESC (5),
AUDIO_STATS (72), INFO (1), PACK_INFO (115) and MOD_INFO (120) (read only), FLASH_ID (134, through command 0: read only), and MIDI Start / Clock / Stop.
The transport runs on the PC's MIDI clock: CLK is set to USB for a run and put back after it (a normal build has no
editor command for PLAY). It never sends a pack or module command or a backup restore; `library` reads BACKUP_LIST (65) and the
shared library (80, list and get) and stores to a library slot only when given --store-slot (a free one). A flash goes through
tools/fm1_install.py only. Run one measurement at a time; the editor page must not be connected.

The numbers: Worst is the slowest render of a half buffer (us) since the reset, Budget the time a half buffer lasts, Late
the renders the DMA overtook (each one an audible glitch), Load the averaged render share (cpu_q8 / 256). (0.14.1) Two standing columns from
the audio, recorded through every measure when the cards are there (capture.py): USB holes, the gaps in the FM-1's own USB audio stream (a late
render costs the stream its service period, 20 to 24 ms), and DAC silences, the half buffers the converter played as silence (the AUDIO4c's
analog capture: what a listener hears). BUILD.md, "What the three measures answer". Captures go to $FM1HW_WAV_DIR (default the temp folder). Firmware
with schema 8 (0.13.6 and later) resets all three with flag 65; older firmware (schema 2) resets only Worst, so Late is
taken as the difference over the run.

Revisions:
  (Orange Cat 0.13.7) first version (branch linux-hw).
  (Orange Cat 0.14.0, branch engine-candidates) table --set candidates: WHEEL, SEM, HADES (the engine candidates gate).
  (Orange Cat 0.14.1) USB holes and DAC silences in every measure and table row (the captures when the cards are present).
  (Orange Cat 0.13.8) table --set macro: MACRO's 15 models, one preset each, N = 1..4; library (65 and 80: read, and one store to a free slot).
"""
import argparse
import json
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import mido

HDR = [0x7D, 0x46, 0x4C]
PORT_RE = re.compile(r"orange cat|melodee|felucca|fm-1", re.I)
ENGINES = {"MACRO": 8, "DRUM-X": 9, "SHAPES": 14, "PROPHET": 19, "WHEEL": 7, "SEM": 21, "HADES": 22,   # (0.14.0) WHEEL, a module; SEM, HADES: an OC_CANDIDATES build's
           "FMBELL": 24, "SUPERSAW": 25, "DDDD": 26,
           "WAVE": 32}                                                                                       # (Round 33) WAVE, a module: the "wave" set named it and the table did not (KeyError on the unit)                                                                        # (0.14.1) op1r's synths: an OC_CANDIDATES build's
MIX = ("MACRO", "SHAPES", "DRUM-X", "MACRO")       # track k of a MIX run plays MIX[k]
CHORD = {"MACRO": (48, 52, 55, 59), "SHAPES": (48, 52, 55, 59), "DRUM-X": (36, 38, 42, 46), "PROPHET": (48, 52, 55, 59), "WHEEL": (48, 52, 55, 59), "SEM": (48, 52, 55, 59), "HADES": (48, 52, 55, 59),
         "FMBELL": (48, 52, 55, 59), "SUPERSAW": (48, 52, 55, 59), "DDDD": (48, 52, 55, 59), "WAVE": (48, 52, 55, 59)}  # Cmaj7; kick, snare, closed and open hat
FS = 44100
TOOLS = Path(__file__).resolve().parents[1]


def v14(v):
    v += 8192
    return [v & 127, (v >> 7) & 127]


def r14(b):
    return (b[0] | b[1] << 7) - 8192


class Unit:
    def __init__(self, port=None):
        names = mido.get_input_names()
        cand = [n for n in names if (port.lower() in n.lower() if port else PORT_RE.search(n))]
        if not cand:
            raise SystemExit(f"fm1hw: no FM-1 MIDI port (inputs: {', '.join(names) or 'none'})")
        self.name = cand[0]
        self.inp = mido.open_input(self.name)
        self.out = mido.open_output(self.name)
        self.lock = threading.Lock()
        time.sleep(0.3)
        self._info = None

    def close(self):
        self.inp.close()
        self.out.close()

    def send(self, msg):
        with self.lock:
            self.out.send(msg)

    # (round 8) a lost inbound request (the unit never saw it; the installer page retries for the same reason) is sent again, up to 3 more times,
    # for the commands that are reads or set an absolute value, so a second delivery changes nothing: INFO 1, GET/SET param and global 2 and 3,
    # DESC 5, PRESET 8, TRACK select 27, TRACK_MIX 28 (an absolute level and mute), TRACK_STEP 30 (read or write of one step), AUDIO_STATS 72 (a
    # reset flag again is the same reset), the chain 74 (set, start and query set a state), CLOCK_STATS 103. Everything else (the backup and library
    # commands, the pack and module commands) is never resent blind. `retries` counts the resends over the session.
    RESEND_SAFE = frozenset((1, 2, 3, 5, 8, 27, 28, 30, 72, 74, 103))
    retries = 0

    def req(self, cmd, args=(), timeout=3.0):
        for attempt in range(4 if cmd in self.RESEND_SAFE else 1):
            for m in self.inp.iter_pending():
                pass
            self.send(mido.Message("sysex", data=HDR + [cmd] + list(args)))
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                for m in self.inp.iter_pending():
                    if m.type == "sysex" and list(m.data[:4]) == HDR + [cmd]:
                        return list(m.data[4:])
                time.sleep(0.002)
            if attempt < 3 and cmd in self.RESEND_SAFE:
                self.retries += 1
        raise TimeoutError(f"no reply to editor command {cmd} {list(args)}")

    # ---- what the unit is
    def info(self):
        if self._info is None:
            r = self.req(1)
            ver = bytes(r[:r.index(0)]).decode("latin-1")
            n_eng, p_count, g_count, nstep, p_e0 = r[len(ver) + 1:len(ver) + 6]
            names = bytes(r[len(ver) + 6:]).split(b"\0")[:n_eng]
            self._info = {"version": ver, "nengines": n_eng, "p_count": p_count, "g_count": g_count, "nstep": nstep,
                          "p_e0": p_e0, "engines": {i: n.decode("latin-1") for i, n in enumerate(names) if n not in (b"-", b"")}}
        return self._info

    def desc(self, scope, pid):
        r = self.req(5, [scope, pid])
        s = bytes(r[9:]).split(b"\0")
        return s[0].decode("latin-1")

    def global_id(self, label):
        for g in range(self.info()["g_count"]):
            if self.desc(1, g) == label:
                return g
        raise SystemExit(f"fm1hw: no global {label}")

    def get_global(self, gid):
        return r14(self.req(2, [1, gid])[2:4])

    def set_global(self, gid, value):
        return r14(self.req(3, [1, gid, *v14(value)])[2:4])

    def tracks(self):
        r = self.req(27)
        sel, ntrk = r[0], r[1]
        out = []
        for k in range(ntrk):
            e, p, lo, hi, mute, armed = r[2 + 6 * k:8 + 6 * k]
            hi7 = r[2 + 6 * ntrk + k] if len(r) > 2 + 6 * ntrk + k else 0
            out.append({"engine": e, "preset": p | hi7 << 7, "level": (lo | hi << 7) - 8192, "mute": mute, "armed": armed})
        return sel, out

    def pack_state(self):
        try:
            r = self.req(115, timeout=1.0)
        except TimeoutError:
            return None
        return {0: "none", 1: "this build's", 2: "another build's", 3: "damaged"}.get(r[0], r[0])

    def modules(self):
        try:
            r = self.req(120, timeout=1.0)
        except TimeoutError:
            return None
        n, base = r[0], 21
        return [{"start": s, "state": r[base + 6 * s], "engine": r[base + 6 * s + 2],
                 "length": r[base + 6 * s + 3] | r[base + 6 * s + 4] << 7 | r[base + 6 * s + 5] << 14} for s in range(n)]

    # ---- the Audio numbers
    def stats(self, reset=False):
        """schema 8 when the firmware has it, else schema 2; reset: start Worst (and on schema 8 Late, Blocks) over"""
        if getattr(self, "_schema", None) != 2:
            # (a lost reply must not downgrade the session: on schema 2 a reset starts only Worst over, so Late would go on counting.
            # Schema 2 only when a schema 8 build is ruled out: a reply that is not schema 8, or three tries unanswered on a first ask)
            for k in range(3):
                try:
                    d = self.req(72, [64 | (1 if reset else 0)], timeout=1.0)
                except TimeoutError:
                    continue
                if d[0] == 8:
                    self._schema = 8
                    return self._parse(d)
                break
            else:
                if getattr(self, "_schema", None) == 8:
                    raise TimeoutError("no reply to AUDIO_STATS (schema 8) in three tries")
            self._schema = 2
        d = self.req(72, [1] if reset else [])
        return self._parse(d)

    def voices(self, strict=False):
        """(0.13.8) schema 3 (flag 2): voices sounding (not fading), gated, overload sheds and voices given up since boot. No reply: zeros, or None with
        strict (Round 32: a check that judges the voices must not read a lost reply as silence)"""
        try:
            d = self.req(72, [2], timeout=1.0)
        except TimeoutError:
            return None if strict else {"sounding": 0, "gated": 0, "sheds": 0, "kills": 0}
        f = [sum(d[1 + i * 5 + j] << (7 * j) for j in range(5)) for i in range((len(d) - 1) // 5)]
        return {"sounding": f[20], "gated": f[21], "sheds": f[24], "kills": f[25]}

    def trk_off(self, mask=None):
        """(Round 27, BUILD.md 7.40) AUDIO_STATS [0, 11 (, mask)], schema 23 (24: Round 28's caps, rise_bytes): the tracks OFF, the arena, each track's state and voices; mask: set the OFF bits first"""
        d = self.req(72, [0, 11] + ([mask & 15] if mask is not None else []))
        if d[0] not in (23, 24, 25):
            raise RuntimeError(f"AUDIO_STATS [0, 11]: schema {d[0]}, not 23 or 24 (a firmware without track OFF)")
        f = [sum(d[1 + i * 5 + j] << (7 * j) for j in range(5)) for i in range((len(d) - 1) // 5)]
        r = {"off": f[0], "acted": f[1], "released": f[2], "waiting": f[3], "launch_wait": f[4], "arena": f[5], "used": f[6], "peak": f[7],
             "failures": f[8], "state_bytes": f[9:13], "voices": f[13:17], "offs": f[17], "off_bytes": f[18], "ons": f[19], "blocks_waited": f[20]}
        if d[0] >= 24:                                  # (Round 28 item 1, BUILD.md 7.42) the rising cap: each track's POLY cap now, the bytes of its rising blocks
            r.update(caps=f[21:25], rise_bytes=f[25:29])
        if d[0] >= 25:                                  # (Round 30 item 1, BUILD.md 7.47) the borrow of an OC_PJ4=1 build: its counts and its state now
            r.update(borrow_grants=f[29], borrow_no_play=f[30], borrow_no_mem=f[31], borrow_late=f[32], borrow_dropped=f[33], borrow_state=f[34] & 15, borrow_hold=f[34] >> 4)
        return r

    WAVE_START_BINS = ("0", "1-2", "3-4", "5-8", "9+")

    def wave_starts(self, reset=False):
        """(Round 34, OC_CORE_STATS builds) AUDIO_STATS [flags, 8], schema 16: the halves by the WAVE voice starts in them (core_stats.h cs_wave_half).
        bins / after: {"0": {...}, "1-2": ...} each {halves, over, late, max_us}; after: the half after a half with starts, by that half's bin.
        reset: start them over after this reply"""
        d = self.req(72, [1 if reset else 0, 8], timeout=3.0)
        if d[0] != 16:
            raise RuntimeError(f"AUDIO_STATS [0, 8]: schema {d[0]}, not 16 (not an OC_CORE_STATS build with the WAVE start bins)")
        f = [sum(d[1 + i * 5 + j] << (7 * j) for j in range(5)) for i in range((len(d) - 1) // 5)]
        n = f[0]
        keys = ("halves", "over", "late", "max_us")
        row = lambda k: dict(zip(keys, f[3 + 4 * k: 7 + 4 * k]))
        names = self.WAVE_START_BINS if n == len(self.WAVE_START_BINS) else tuple(str(k) for k in range(n))
        return {"starts": f[1], "most": f[2], "bins": {names[k]: row(k) for k in range(n)},
                "after": {names[k]: row(n + k) for k in range(n)}}

    @staticmethod
    def _parse(d):
        n = (len(d) - 1) // 5
        f = [sum(d[1 + i * 5 + j] << (7 * j) for j in range(5)) for i in range(n)]
        s = {"schema": d[0], "late": f[16], "worst_us": f[18], "load_pct": round(f[19] * 100 / 256, 1)}
        if d[0] == 8:
            s.update(block=f[20], budget_us=f[21], blocks=f[22])
        else:
            s.update(block=128, budget_us=128 * 1000000 // FS, blocks=None)
        return s

    # ---- music
    def select(self, t):
        return self.req(27, [t])

    def preset(self, t, engine, preset):
        self.select(t)
        r = self.req(8, [engine, preset & 127, preset >> 7])
        if r[0] != engine or (len(r) > 3 and r[3]):
            raise SystemExit(f"fm1hw: track {t + 1} refused engine {engine} preset {preset}: reply {r}")
        return r

    def preset_names(self, engine):
        """the preset names of an engine (NAMES, paged)"""
        cache = self.__dict__.setdefault("_names", {})
        if engine not in cache:
            names, first = [], 0
            while True:
                r = self.req(10, [ENGINES[engine], first & 127, first >> 7])
                got = [x.decode("latin-1") for x in bytes(r[2:]).split(b"\0")[:r[1]]]
                names += got
                first += len(got)
                total = r[-2] | r[-1] << 7 if len(r) > 2 + sum(len(x) + 1 for x in got) + 2 else len(names)
                if not got or len(names) >= total:
                    break
            cache[engine] = names
        return cache[engine]

    def preset_number(self, engine, name):
        names = self.preset_names(engine)
        if name not in names:
            raise SystemExit(f"fm1hw: {engine} has no preset {name!r} on this firmware")
        return names.index(name)

    def mix(self, t, mute, level=None):
        if level is None:
            r = self.req(28, [t])
            level = r[1] | r[2] << 7
            level -= 8192
        return self.req(28, [t, *v14(level), mute])

    def step(self, t, i, notes=(), vel=100, time_=0, flags=0, hits=(0, 0, 0)):
        notes = list(notes)[:4]
        return self.req(30, [t, i, len(notes), *(notes + [0] * (4 - len(notes))), time_, flags, vel, *hits])

    def get_step(self, t, i):
        return self.req(30, [t, i])[2:]

    def setup(self, engines, presets=None):
        """track k plays engines[k] (a name) with presets[k] (default 0), a chord on every step; the tracks past len(engines) hold rests"""
        nstep = self.info()["nstep"]
        for t in range(4):
            if t < len(engines):
                self.preset(t, ENGINES[engines[t]], presets[t] if presets else 0)
                self.mix(t, 0)
                for i in range(nstep):
                    self.step(t, i, CHORD[engines[t]])
            else:
                for i in range(nstep):
                    self.step(t, i, (), time_=2)
        self.select(0)

    # ---- transport on the PC's clock
    def play(self, seconds, bpm=120, during=None):
        """CLK to USB, Start, 24 clocks a beat for `seconds`, Stop, CLK back; during(elapsed) is called about once a second"""
        clk = self.global_id("CLK")
        old = self.get_global(clk)
        self.set_global(clk, 1)
        stop = threading.Event()

        self.clock_gap_max_ms, self.clock_gap_at = 0.0, None       # the longest gap between two clocks sent (the unit stops after 500 ms)

        def clock():
            dt = 60.0 / (bpm * 24)
            nxt = time.perf_counter()
            last = None
            while not stop.is_set():
                self.send(mido.Message("clock"))
                now = time.perf_counter()
                if last is not None and (now - last) * 1e3 > self.clock_gap_max_ms:
                    self.clock_gap_max_ms, self.clock_gap_at = (now - last) * 1e3, time.monotonic()
                last = now
                nxt += dt
                while (w := nxt - time.perf_counter()) > 0:
                    time.sleep(min(w, 0.002))

        th = threading.Thread(target=clock, daemon=True)
        try:
            time.sleep(0.2)
            self.send(mido.Message("start"))
            th.start()
            t0, last = time.monotonic(), 0
            while (el := time.monotonic() - t0) < seconds:
                if during and el - last >= 1.0:
                    last = el
                    during(el)
                time.sleep(0.05)
        finally:
            self.send(mido.Message("stop"))
            stop.set()
            th.join(timeout=1)
            for ch in range(16):
                self.send(mido.Message("control_change", channel=ch, control=123, value=0))
            time.sleep(0.3)
            self.set_global(clk, old)

    def measure(self, engines, seconds=20.0, bpm=120, settle=2.0, presets=None, audio=None):
        """(0.14.1) audio: the capture sources recorded through the run (default: every one present, audio_sources()); from the reset on, the USB
        capture's holes (capture.py dropouts) and the analog capture's DAC silences (capture.py dac_silences) are the rows' usb_holes and dac_silences"""
        self.setup(engines, presets)
        res = {}
        audio = audio_sources() if audio is None else audio
        recs = {}
        if audio:
            import capture
            for src in audio:
                t = time.monotonic()
                recs[src] = (capture.Recorder(Path(WAV_DIR) / f"fm1hw-{'-'.join(engines) or 'idle'}-{src}.wav", src).start(), t)

        def during(el):
            if not res.get("reset") and el >= settle:
                res["reset_at"] = time.monotonic()
                res["reset"] = self.stats(reset=True)
                res["v0"] = self.voices()
                res["t0"] = el
            elif res.get("reset"):
                s = self.stats()
                res["load_max"] = max(res.get("load_max", 0), s["load_pct"])
                v = self.voices()
                res["voices_max"] = max(res.get("voices_max", 0), v["sounding"])
                res["v1"] = v

        self.play(seconds + settle + 0.5, bpm, during)
        # (the transport has stopped: the numbers below are the run's, Stop adds no render)
        end = self.stats()
        a = res["reset"]
        heard = {}
        for src, (rec, t) in recs.items():
            x, rate = rec.stop()
            an = capture.analyse(x[int(max(0.0, res["reset_at"] - t) * rate):], rate)
            chans = [an[k] for k in an if k.startswith("ch")]
            heard[src] = max(c["dropouts"] if src == "usb" else c["dac_silences"] for c in chans)
        late = end["late"] - (a["late"] if end["schema"] == 2 else 0)
        return {"engines": list(engines), "presets": list(presets or [0] * len(engines)), "tracks": len(engines), "seconds": seconds, "bpm": bpm, "worst_us": end["worst_us"],
                "budget_us": end["budget_us"], "late": late, "load_max_pct": res.get("load_max"), "schema": end["schema"],
                "blocks": end["blocks"], "voices_max": res.get("voices_max"),
                "sheds": res["v1"]["sheds"] - res["v0"]["sheds"] if "v1" in res else None,
                "kills": res["v1"]["kills"] - res["v0"]["kills"] if "v1" in res else None,
                "usb_holes": heard.get("usb"), "dac_silences": heard.get("audio4c")}

    # ---- the tracks as they were
    def snapshot(self):
        sel, trs = self.tracks()
        nstep = self.info()["nstep"]
        for t, tr in enumerate(trs):
            tr["steps"] = [self.get_step(t, i) for i in range(nstep)]
        return {"version": self.info()["version"], "selected": sel, "tracks": trs}

    def putback(self, snap):
        for t, tr in enumerate(snap["tracks"]):
            self.preset(t, tr["engine"], tr["preset"])
            self.req(28, [t, *v14(tr["level"]), tr["mute"]])
            for i, s in enumerate(tr["steps"]):
                self.req(30, [t, i, *s])
        self.select(snap["selected"])


WAV_DIR = __import__("os").environ.get("FM1HW_WAV_DIR", __import__("tempfile").gettempdir())   # (0.14.1) a run's captures (overwritten by the next)


def audio_sources():
    """(0.14.1) the capture sources present: usb (card FM1), audio4c (card AUDIO4c); `arecord -l`"""
    try:
        cards = subprocess.run(["arecord", "-l"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    ids = set(re.findall(r"^card \d+: (\S+) ", cards, re.M))
    return [src for src, card in (("usb", "FM1"), ("audio4c", "AUDIO4c")) if card in ids]


def library(u, backup=None, store_slot=None, store_name="HW TEST"):
    """(0.13.8) read only unless store_slot: BACKUP_LIST (65) against a backup file's objects (size, CRC-32), the shared library's list (80, op 0),
    then with store_slot the selected track stored there (80, op 3, a free slot only) and read back (op 1)"""
    r = u.req(65, timeout=5.0)
    if r[1]:
        raise SystemExit(f"fm1hw: BACKUP_LIST rc {r[1]}")
    n, objs = r[2], {}
    for k in range(n):
        b = r[3 + 11 * k:14 + 11 * k]
        objs[b[0]] = {"size": sum(b[1 + j] << (7 * j) for j in range(5)) & 0xFFFFFFFF, "crc": sum(b[6 + j] << (7 * j) for j in range(5)) & 0xFFFFFFFF}
    out = {"objects": objs}
    if backup:
        f = json.loads(Path(backup).read_text())
        out["against"] = {o["id"]: ("same" if o["id"] in objs and objs[o["id"]]["size"] == o["size"] and objs[o["id"]]["crc"] == o["crc"]
                                    else f"differs (file {o['size']} B {o['crc']:08x}, unit {objs.get(o['id'])})")
                          for o in f["objects"] if o["id"] in objs and (o["size"] or objs[o["id"]]["size"])}
    used, slot, total = [], 0, None
    while total is None or slot < total:
        a = u.req(80, [0, slot & 127, slot >> 7, 16])
        if a[3]:
            raise SystemExit(f"fm1hw: library list rc {a[3]} at {slot}")
        cnt, total, i = a[4], a[5] | a[6] << 7, 7
        for j in range(cnt):
            us, eng, old = a[i], a[i + 1], a[i + 2]
            e = a.index(0, i + 3)
            if us:
                used.append({"slot": slot + j, "engine": eng, "name": bytes(a[i + 3:e]).decode("latin-1")})
            i = e + 1
        slot += cnt
        if not cnt:
            break
    out["library"] = {"slots": total, "used": len(used), "list": used}
    if store_slot is not None:
        if any(x["slot"] == store_slot for x in used):
            raise SystemExit(f"fm1hw: library slot {store_slot} is used: a store goes to a free slot only")
        sel, trs = u.tracks()
        a = u.req(80, [3, store_slot & 127, store_slot >> 7, sel, *store_name.encode()], timeout=5.0)
        g = u.req(80, [1, store_slot & 127, store_slot >> 7], timeout=3.0)
        e = g.index(0, 6)
        out["stored"] = {"rc": a[3], "slot": store_slot, "track": sel + 1, "engine": trs[sel]["engine"], "preset": trs[sel]["preset"],
                         "read_back": {"rc": g[3], "used": g[4], "engine": g[5], "name": bytes(g[6:e]).decode("latin-1")}}
    return out


def describe(u):
    i = u.info()
    sel, trs = u.tracks()
    names = i["engines"]
    return {"port": u.name, "version": i["version"], "pack": u.pack_state(), "modules": u.modules(),
            "tracks": [f"{names.get(t['engine'], t['engine'])}/{t['preset']}{' muted' if t['mute'] else ''}" for t in trs],
            "selected": sel + 1}


def flash(package, expect, port=None):
    """the page's install flow (tools/fm1_install.py), then the version string the unit reports"""
    rc = subprocess.run([sys.executable, TOOLS / "fm1_install.py", str(package), "--yes"]).returncode
    if rc:
        raise SystemExit(f"fm1hw: fm1_install.py ended with {rc}: STOP, look at the unit before anything else")
    for _ in range(30):
        try:
            u = Unit(port)
            break
        except SystemExit:
            time.sleep(1)
    else:
        raise SystemExit("fm1hw: the unit did not come back on MIDI after the install: STOP")
    try:
        for _ in range(20):
            try:
                v = u.info()["version"]
                break
            except TimeoutError:
                time.sleep(1)
        else:
            raise SystemExit("fm1hw: the unit does not answer INFO after the install: STOP")
        d = describe(u)
    finally:
        u.close()
    print(json.dumps(d))
    if expect and not v.endswith(expect):
        raise SystemExit(f"fm1hw: the unit reports {v!r}, expected {expect!r}")
    return d


# the tables: "light" (each engine's preset 0, the first baseline) and "heavy" (the A/B table: each engine's heavy preset that
# fits one track, and a MIX like the user's session, MACRO GLASS BELL on track 4; then MALLET alone, the heaviest single track)
SETS = {
    "light": {"MACRO": [("MACRO", 0)] * 4, "SHAPES": [("SHAPES", 0)] * 4, "DRUM-X": [("DRUM-X", 0)] * 4,
              "MIX": [("MACRO", 0), ("SHAPES", 0), ("DRUM-X", 0), ("MACRO", 0)]},
    "heavy": {"MACRO": [("MACRO", "ADDITIVE PAD")] * 4, "SHAPES": [("SHAPES", "RING BELL")] * 4, "DRUM-X": [("DRUM-X", "TECHNO RAW")] * 4,
              "MIX": [("MACRO", "ADDITIVE PAD"), ("DRUM-X", "BREAKS"), ("SHAPES", "BELL"), ("MACRO", "GLASS BELL")]},
}
# (0.13.8) "macro": each of MACRO's 15 models through one preset of it (eng_macro.c MC_PRESETS), N = 1..4 tracks of it, the four-note chord
MACRO_MODELS = [("VA", "VA BASS"), ("WAVSHP", "FOLD PLUCK"), ("FM", "FM BELL"), ("GRAIN", "FORMANT VOX"), ("ADDTV", "ADDITIVE PAD"),
                ("CHORD", "CHORD MINOR"), ("SWARM", "SWARM PAD"), ("NOISE", "NOISE WIND"), ("PARTCL", "DUST RAIN"), ("STRING", "PLUCKED STRING"),
                ("MODAL", "MALLET"), ("KICK", "KICK DEEP"), ("SNARE", "SNARE"), ("HI-HAT", "HI-HAT"), ("HARP", "HARP")]
SETS["macro"] = {m: [("MACRO", p)] * 4 for m, p in MACRO_MODELS}
# (0.13.8) "prophet": the Prophet module (engine 19), its INIT and two factory programs, N = 1..4
# (Round 33) "wave": WAVE (engine 32, a module) by the presets Session B timed on the host (docs/candidates/wave_stereo.md 4: PAD, KEYS, LEAD) and S&H SWARM
# (the widest unison), DRUM-X's TECHNO RAW (another engine, to be unchanged by OC_STEREO), and a mix; run on a build without and with OC_STEREO
SETS["wave"] = {"PAD": [("WAVE", "WAVE PAD")] * 4, "KEYS": [("WAVE", "WAVE KEYS")] * 4, "LEAD": [("WAVE", "WAVE LEAD")] * 4,
                "SWARM": [("WAVE", "S&H SWARM")] * 4, "DRUM-X": [("DRUM-X", "TECHNO RAW")] * 4,
                "MIX": [("WAVE", "WAVE PAD"), ("DRUM-X", "BREAKS"), ("MACRO", "ADDITIVE PAD"), ("WAVE", "WAVE LEAD")]}
SETS["prophet"] = {"INIT": [("PROPHET", 0)] * 4, "P5": [("PROPHET", 1)] * 4, "SERAPHIM": [("PROPHET", 5)] * 4}
# (0.14.0) "candidates": the engine candidates gate (docs/orangecat/ENGINE_CANDIDATES.md): each candidate's heaviest preset by its source (WHEEL FULL ORGAN: nine
# bars, the drive and the rotor; SEM NOTCH PAD: saw and PWM, the STATE blend; HADES PULSE BAS: the pulse and both subs), N = 1..4; an engine the firmware
# does not offer (no module registered, or SEM and HADES without an OC_CANDIDATES build) is skipped and said so
SETS["candidates"] = {"WHEEL": [("WHEEL", "FULL ORGAN")] * 4, "SEM": [("SEM", "NOTCH PAD")] * 4, "HADES": [("HADES", "PULSE BAS")] * 4}
# (0.14.1) "op1r": op1r's synths through the glue (ENGINE_CANDIDATES.md, "op1r"), each one's heaviest preset by its loop cost: FMBELL FM BASS (full feedback)
SETS["op1r"] = {"FMBELL": [("FMBELL", "FM BASS")] * 4, "SUPERSAW": [("SUPERSAW", "SAW PAD")] * 4,
                "DDDD": [("DDDD", "SCREAM")] * 4}
PROBES = {"heavy": [("MALLET", [("MACRO", "MALLET")])]}     # (a preset by name: the numbers may differ between firmware versions)


def table(u, seconds, label, out, which="heavy"):
    rows = []

    have = set(u.info()["engines"].values())

    def run(case, tracks):
        if any(e not in have for e, _ in tracks):          # (an older firmware: DRUM-X came in 0.9.0)
            print(f"{label:<14} N={len(tracks)} {case:<7} skipped: this firmware has no {', '.join(sorted({e for e, _ in tracks} - have))}", flush=True)
            return
        r = u.measure([e for e, _ in tracks], seconds, presets=[p if isinstance(p, int) else u.preset_number(e, p) for e, p in tracks])
        r.update(case=case, label=label, set=which)
        rows.append(r)
        print(f"{label:<14} N={len(tracks)} {case:<7} worst {r['worst_us']:5d} us / budget {r['budget_us']} us  late {r['late']:5d}  "
              f"USB holes {r['usb_holes'] if r['usb_holes'] is not None else '-':>4}  DAC silences {r['dac_silences'] if r['dac_silences'] is not None else '-':>4}  "
              f"load max {r['load_max_pct']}%  voices {r['voices_max']}  sheds {r['sheds']}  kills {r['kills']}", flush=True)
        if out:
            Path(out).write_text(json.dumps({"label": label, "set": which, "unit": describe(u), "rows": rows}, indent=1) + "\n")

    for n in (1, 2, 3, 4):
        for case, tracks in SETS[which].items():
            run(case, tracks[:n])
    for case, tracks in PROBES.get(which, []):
        run(case, tracks)
    return rows


# ---- (Round 27) editor 134 FLASH_ID: the flash part, read only (web/EDITOR_PROTOCOL.md, docs/orangecat/FLASH_CHIPS.md)
FLASH_PARTS = {0: "FLASH NOT SUPPORTED", 1: "Puya P25Q80/P25Q80H (0x856014)", 2: "UCUN UC25HQ80 (0xB36014)"}
FLASH_RC = {0: "read", 1: "a write was in progress: SR1 only", 2: "not read (the flash interface in a mode the driver does not handle)"}


def parse_flashid(r):
    """the reply's data after the command byte 0: [6, version, verdict, writes, boot id 4x7, rc, id 4x7, SR1 SR2 SR3 2x7 each, sfdp_ok,
    16 SFDP bytes 2x7 each, n, n BFPT bytes 2x7 each, SFC_CON 5x7]"""
    if not r or r[0] != 6:
        raise ValueError("not a FLASH_ID reply")
    i = 1

    def b():
        nonlocal i
        i += 1
        return r[i - 1]

    def u24():
        return b() | b() << 7 | b() << 14 | b() << 21

    def u8():
        return b() | b() << 7
    o = {"version": b(), "verdict": b(), "writes": b() == 1, "boot_id": u24(), "rc": b()}
    o["id"] = u24()
    o["sr1"], o["sr2"], o["sr3"] = u8(), u8(), u8()
    o["sfdp_ok"] = b() == 1
    o["sfdp"] = [u8() for _ in range(16)]
    n = b()
    o["bfpt"] = [u8() for _ in range(n)]
    o["sfc_con"] = sum(b() << (7 * k) for k in range(5))
    return o


def decode_bfpt(t):
    """the JESD216 basic parameter table's fields that matter to the drivers (FLASH_CHIPS.md); a table shorter than a field leaves it out"""
    dw = [int.from_bytes(bytes(t[k:k + 4]), "little") for k in range(0, len(t) - 3, 4)]
    out = {}
    if len(dw) >= 1:
        out["4k_erase"] = "yes" if dw[0] & 3 == 1 else "no"
        out["4k_erase_opcode"] = f"0x{(dw[0] >> 8) & 0xFF:02X}"
    if len(dw) >= 2:
        bits = (1 << (dw[1] & 0x7FFFFFFF)) if dw[1] >> 31 else dw[1] + 1
        out["density_bytes"] = bits // 8
    if len(dw) >= 9:
        out["erase_types"] = [{"size": 1 << sz, "opcode": f"0x{op:02X}"} for sz, op in
                              ((dw[7] & 0xFF, (dw[7] >> 8) & 0xFF), ((dw[7] >> 16) & 0xFF, dw[7] >> 24),
                               (dw[8] & 0xFF, (dw[8] >> 8) & 0xFF), ((dw[8] >> 16) & 0xFF, dw[8] >> 24)) if sz]
    if len(dw) >= 11:
        mult = 2 * ((dw[9] & 0xF) + 1)
        units = (1, 16, 128, 1000)
        typ = [((dw[9] >> s0) & 0x1F, (dw[9] >> s1) & 3) for s0, s1 in ((4, 9), (11, 16), (18, 23), (25, 30))]
        out["erase_ms_typ_max"] = [[(c + 1) * units[u], (c + 1) * units[u] * mult] for c, u in typ]
        pmult = 2 * ((dw[10] & 0xF) + 1)
        out["page_size"] = 1 << ((dw[10] >> 4) & 0xF)
        pp = (((dw[10] >> 8) & 0x1F) + 1) * (64 if dw[10] >> 13 & 1 else 8)
        out["page_program_us_typ_max"] = [pp, pp * pmult]
        ce = (((dw[10] >> 24) & 0x1F) + 1) * (16, 256, 4000, 64000)[(dw[10] >> 29) & 3]
        out["chip_erase_ms_typ_max"] = [ce, ce * pmult]
    if len(dw) >= 15:
        out["qe_requirement"] = (dw[14] >> 20) & 7      # JESD216B: 0 none, 1/4/5 SR2 bit 1, 2 SR1 bit 6, 3 SR2 bit 7, 6 SR2 bit 1 written with 0x31
    return out


def flashid(u):
    r = u.req(0, [6], timeout=2.0)
    o = parse_flashid(r)
    o["verdict_text"] = FLASH_PARTS.get(o["verdict"], f"verdict {o['verdict']}")
    o["rc_text"] = FLASH_RC.get(o["rc"], f"rc {o['rc']}")
    if o["sfdp_ok"]:
        o["sfdp_rev"] = f"{o['sfdp'][5]}.{o['sfdp'][4]}"
        o["bfpt_decoded"] = decode_bfpt(o["bfpt"])
    return o


def flashid_text(o):
    hx = lambda b: " ".join(f"{x:02X}" for x in b)
    lines = [f"verdict     {o['verdict_text']}; the firmware {'writes the flash' if o['writes'] else 'leaves the flash alone'}",
             f"boot id     0x{o['boot_id']:06X} (read by persist_boot)",
             f"read now    {o['rc_text']}",
             f"JEDEC id    0x{o['id']:06X}",
             f"SR1 0x{o['sr1']:02X}  SR2 0x{o['sr2']:02X}  (SR3 not read)   (Puya positions: SR1 BP4..0 = bits 6..2, SRP0 bit 7; "
             f"SR2 QE bit 1, LB1..3 bits 3..5, CMP bit 6, SUS bits 2 and 7)",
             f"SFC_CON     0x{o['sfc_con']:08X} (read mode, bits 11:8: {(o['sfc_con'] >> 8) & 15}; the SDK's sfc_run_mode order: "
             f"0 read, 1 fast read, 2..4 dual, 5..7 quad)",
             f"SFDP        {'header ' + hx(o['sfdp']) if o['sfdp_ok'] else 'no SFDP signature'}"]
    if o["sfdp_ok"]:
        lines.append(f"BFPT        rev {o['sfdp_rev']}, {len(o['bfpt'])} bytes: {hx(o['bfpt'])}")
        for k, v in o["bfpt_decoded"].items():
            lines.append(f"  {k:24} {v}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("info")
    s = sub.add_parser("stats"); s.add_argument("--reset", action="store_true")
    s = sub.add_parser("flash"); s.add_argument("package"); s.add_argument("--expect", required=True)
    s = sub.add_parser("measure"); s.add_argument("--tracks", type=int, required=True); s.add_argument("--engine", required=True)
    s.add_argument("--seconds", type=float, default=20); s.add_argument("--bpm", type=int, default=120)
    s.add_argument("--presets", help="comma-separated preset numbers, one a track (default 0 each)")
    s = sub.add_parser("table"); s.add_argument("--seconds", type=float, default=20); s.add_argument("--out"); s.add_argument("--label", default="")
    s.add_argument("--set", choices=sorted(SETS), default="heavy")
    s = sub.add_parser("library"); s.add_argument("--backup"); s.add_argument("--store-slot", type=int); s.add_argument("--name", default="HW TEST")
    s = sub.add_parser("trkoff", help="(Round 27) the tracks OFF, the arena, each track's state and voices; --set MASK turns tracks OFF (bit k: track k+1)")
    s.add_argument("--set", type=lambda x: int(x, 0))
    s = sub.add_parser("snapshot"); s.add_argument("file")
    s = sub.add_parser("putback"); s.add_argument("file")
    s = sub.add_parser("flashid"); s.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.cmd == "flash":
        flash(a.package, a.expect, a.port)
        return 0
    u = Unit(a.port)
    try:
        if a.cmd == "info":
            print(json.dumps(describe(u), indent=1))
        elif a.cmd == "stats":
            print(json.dumps(u.stats(a.reset)))
        elif a.cmd == "measure":
            engines = list(MIX[:a.tracks]) if a.engine.upper() == "MIX" else [a.engine.upper()] * a.tracks
            print(json.dumps(u.measure(engines, a.seconds, a.bpm, presets=[int(x) for x in a.presets.split(',')] if a.presets else None)))
        elif a.cmd == "table":
            table(u, a.seconds, a.label, a.out, a.set)
        elif a.cmd == "library":
            print(json.dumps(library(u, a.backup, a.store_slot, a.name), indent=1))
        elif a.cmd == "trkoff":
            print(json.dumps(u.trk_off(a.set)))
        elif a.cmd == "snapshot":
            Path(a.file).write_text(json.dumps(u.snapshot()) + "\n")
        elif a.cmd == "putback":
            u.putback(json.loads(Path(a.file).read_text()))
        elif a.cmd == "flashid":
            o = flashid(u)
            print(json.dumps(o, indent=1) if a.json else flashid_text(o))
    finally:
        u.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
