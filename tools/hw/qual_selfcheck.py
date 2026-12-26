#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Kerem Kilic (Ellic Studio)
"""(Round 31, BUILD.md 7.50) The qualification tools checked on the host, no unit: a fake unit answers INFO and DESC from the firmware's own
tables (web/app/lib/fw_tables.js, generated from tests/web_tables.c with the Nightly's build switches) and FX_TABLE from a made-up reply, and:
  1. every id seqtest.py, hiss.py and soak/qual_soak.py write resolves by its label to the id the firmware has (DUB TAPE's ten, the sends,
     the reverb TYPE with SHIMR, BPM, CLK, LEN, DIV, CHRD, VOIC), and a missing or doubled label refuses to run;
  2. the DUB encodings are dub_fields.h's (DUB 1: TIME 39 = 1/16T, MODE 65, TAPE 8; the soak's taps 46 and 74);
  3. FX_TABLE's reply is parsed as web/fm1oc.js parseFxTable reads it;
  4. rectest.py's control-note detector: a response at the expected step is HEARD, one a step early is EARLY, none is not heard;
  5. seqtest.py --list and the soak's --order print; cdp_install.mjs parses (node --check);
  6. (Round 31) the soak's load and its preflight on a fake unit (DESIGN VALID / INVALID by the worst half without DUB and DUB's state);
     hiss.py --swap-fx on a fake unit and a fake installer: the files by the unit's version, the steps in order, the FX table put back, and a
     failure at each step stopping with what is left and the way back.
  7. (Round 32) cdp_install.mjs in headless Chrome against a mock installer page whose FM-1 port, like Chrome's Web MIDI, is seen only by a
     browser started after the port appeared, and whose SysEx answers come from the mock unit: after noloader / noreturn fresh browsers read
     what answers; only this package's update loader after an unfinished write gets one more press of the same build; a running FM-1 (also after
     the slow return of a finished resume write) is judged, never pressed; a refusal or "FM-1 not found" ends the attempt
     (CDP_MOCK_ONLY=1: only these checks and 8's)
  8. (Round 32, 7.37 Q1's FX and REV levels) cdp_install.mjs --ticks / --remove against a mock of the page's boxes, meter, give-way choice and
     Remove (its texts checked against web/index_pkg.html); q4_answers_example.json's rev-set and fx-set rules against the page's own texts;
     q4_install.py rev-set and fx-set (backup first, --expect, the driver's arguments, the Effects table judged)
  9. (BUILD.md 7.37, the owner's decisions of November 21; q23_checks) seqtest: DUB evicted recorded, not a fail; late halves allowed (3) only
     in the first run of a heavy DUB cell after the mix changed; the carry-over wait before a DUB cell (60 s, on a fake clock) and the refusal;
     hiss: the absolute floor at or below Release 1's figure per case, no margin, on the USB capture (7.21's), on the AUDIO4c against its own S figure
     when the USB reads digital zero (Round 32's AUDIO4c room:off:100 -91.04 and off:spring:100 -83.09 pass)
 10. (BUILD.md 7.37, the owner's decision on Q4 case (a); q4a_checks, q4a_case_checks, in REMOTE_ONLY too) q4_install.py case a on the mock
     editor and its mock AUDIO4c: equal views pass (DUB's conversion normalised), a changed note fails, a render beyond the tolerance (from the
     repeats) fails, no AUDIO4c refuses; q4_views' stored diff: the Nov 22 differences explained and passing, each unexplained kind failing
 11. (BUILD.md 7.37, the owner's decisions on Q1's quiet PC; watch_checks; WATCH_ONLY=1: only these) qual_soak.py's main on a fake /proc and a
     fake guard: a suite lock taken, a `make suite-run`, a jumpconnect session (and Jump's state file), a chrome started mid-run -> INVALID with
     the event; a quiet run (idle Jump daemons, a browser open before, a browser of the soak's own tree) -> PASS / FAIL; /tmp/oc-soak-running
     written and removed (also on an exception); a stale marker replaced and logged, a live one refusing; a suite at the start refusing; --next
 12. (BUILD.md 7.37 Q1, the owner's decision on the REV soak's return; shimmer_checks; SHIMMER_ONLY=1: only these) soak/shimmer_hold.py:
     qual_soak's load (write_load, shared) on a recording fake (REVERB 64 everywhere, TYPE SHIMR, ECHO 0 until the caller), the reverb's globals
     by the firmware's own descriptor, the tail's octave bands and decay on made-up signals, the control's note 1 s before the mute, the verdict
     (REAL DROP / NOT REPRODUCED / UNCLEAR / INVALID); its main on a fake unit, guard, recorders, clock and /proc (run_watch's watch and
     marker): a flat run NOT REPRODUCED, a falling one REAL DROP, a chrome or a make started mid-run INVALID (with what the data reads), a suite
     at the start refused before the marker; the soak's preflight run; a control whose quiet never settles in 60 s or whose return is not 10 dB
     over its floor not judgeable (UNCLEAR, said); --clock ext through PcClock with every clock counted
     (Q1 return, BUILD.md 7.37, the owner's decision of November 24, fixed) qual_soak.return_rule: Nov 23's two runs pass, a sustained 6 dB
     drop over the last third fails, a steady 2.8 dB/h tilt fails, a floor or missing capture fails; qual_soak.main on the fake bench: 13
     captures in 120 minutes, every 10 minutes, the rule in the pass-mark parts and PASS_MARK_fails
 13. (Round 32, r32-rect; rect_checks, RECT_ONLY=1) rectest.py on MockPanel (oc_hw_test.c's replies over a model of the candidate's sheet: one
     row a UI frame): the r11 knob counts reproduce Nov 27's Shift right for Clear; every row by its name (ui_popup.c SHEET_PATTERN), its word
     read back; another row's word refuses (nothing more pressed); a lost page reply asked again, TRACKER by its title, kept; every failed row's
     why; the extra onsets placed inside or outside the played notes
  ~/fm1-hw/hwvenv/bin/python3 tools/hw/qual_selfcheck.py        (exit 0: every check passed)
"""
import contextlib
import datetime
import http.server
import signal
import socket
import threading
import time
import types
import urllib.parse
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import numpy as np                                      # noqa: E402
import unit_guard as UG                                 # noqa: E402
from fm1hw import v14                                   # noqa: E402

FAILS = []


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what, flush=True)
    if not cond:
        FAILS.append(what)


def fw_tables():
    js = "import('./web/app/lib/fw_tables.js').then(m => process.stdout.write(JSON.stringify({TP: m.FW.TP, GP: m.FW.GP, consts: m.FW.consts})))"
    return json.loads(subprocess.run(["node", "-e", js], cwd=REPO, capture_output=True, text=True, check=True).stdout)


class Fake:
    """INFO and DESC from the tables; FX_TABLE (0, [5]) from `fx`"""
    retries = 0

    def __init__(self, fw, fx=None, drop=None, dup=None):
        self.tp, self.gp = [dict(d) for d in fw["TP"]], [dict(d) for d in fw["GP"]]
        if drop:
            for d in self.tp:
                if d["label"] == drop: d["label"] = drop.lower() + "?"
        if dup:
            self.tp[0]["label"] = dup
        self.fx = fx

    def info(self):
        return {"version": "FAKE", "p_count": len(self.tp), "g_count": len(self.gp), "nstep": 64}

    def req(self, cmd, args=(), timeout=3.0):
        if cmd == 5:
            d = (self.tp if args[0] == 0 else self.gp)[args[1]]
            s = d["label"].encode() + b"\0" + (d.get("unit") or "").encode() + b"\0" + b"".join(n.encode() + b"\0" for n in (d.get("names") or []))
            return [args[0], args[1], d["fmt"], *v14(d["min"]), *v14(d["max"]), *v14(d["def"]), *s]
        if cmd == 0 and list(args) == [5]:
            if self.fx is None: raise TimeoutError("no FX_TABLE")
            out = [5, len(self.fx)]
            for x in self.fx:
                out += [(x["id"] >> (7 * j)) & 127 for j in range(5)] + [1, 2, 3, x["kind"], x.get("count", 1), x["state"], 0, x.get("start", 9), x.get("sectors", 2), 0, x["uses"]]
            return out
        raise TimeoutError(f"the fake has no command {cmd}")


MOCK_PAGE = r"""<!doctype html><meta charset="utf-8"><title>mock installer</title>
<div id="status">Looking for the FM-1</div><span id="dual-version">0.15.0</span><span id="nightly-version">0.16.0-abcde12</span>
<select id="release"><option value="nightly">nightly</option></select>
<label><input type="radio" name="b" id="build-dual"> Standard 0.15.0</label>
<label><input type="radio" name="b" id="build-nightly-dual"> Nightly 0.16.0-abcde12</label><div id="install-what"></div><div id="stages"><input type="checkbox" id="stage-fw" checked><input type="checkbox" id="stage-mod" checked></div>
<progress id="bar" max="100" value="0"></progress><button id="go" disabled>Install</button><pre id="log"></pre>
<script>
let bid = localStorage.getItem("bid");                   // one id per browser profile: a fresh browser has none
if (!bid) { bid = String(Math.random()).slice(2); localStorage.setItem("bid", bid); }
const hello = fetch("/hello?bid=" + bid);
// Web MIDI as Chrome gives it: the ports present when this browser started (the server answers by the unit at this browser's first load); the
// unit's SysEx replies come from the server (the update handshake's identity, the editor's INFO)
navigator.requestMIDIAccess = async () => {
  await hello;
  const names = await (await fetch("/ports?bid=" + bid)).json(), ins = new Map(), outs = new Map();
  for (const name of names) {
    const inp = { name, state: "connected", onmidimessage: null };
    const out = { name, state: "connected", send: (bytes) => { fetch("/midi?bid=" + bid + "&name=" + encodeURIComponent(name) + "&b=" + Array.from(bytes).join(","))
      .then((r) => r.json()).then((rs) => rs.forEach((d) => inp.onmidimessage && inp.onmidimessage({ data: new Uint8Array(d) }))); } };
    ins.set(name, inp); outs.set(name, out);
  }
  return { inputs: ins, outputs: outs };
};
const $ = (x) => document.getElementById(x);
// (review of a0dae465) ?meddle=1: unticking the firmware also unticks the module box (a page whose meter reruns on the untick)
$("stage-fw").addEventListener("change", () => { if (/meddle=1/.test(location.search) && !$("stage-fw").checked) $("stage-mod").checked = false; });
for (const b of ["build-dual", "build-nightly-dual"]) $(b).addEventListener("change", () => { $("go").disabled = false; $("status").textContent = "FM-1 found"; });
$("go").onclick = async () => {
  $("release").disabled = true; $("go").disabled = true; $("bar").value = 10;
  const b = [...document.querySelectorAll("input[name=b]")].find((x) => x.checked);
  const r = await (await fetch("/install?bid=" + bid + "&build=" + (b ? b.id : "") + "&fw=" + ($("stage-fw").checked ? 1 : 0))).json();
  await new Promise((ok) => setTimeout(ok, 1500));
  $("log").textContent += r.log.map((l) => l + "\n").join("");
  $("status").textContent = r.status;
  if (r.hold) return;                                    // (q4c) the page still waiting for the unit when its browser goes
  $("release").disabled = false; $("go").disabled = false;
};
</script>"""

HS_QUERY = [0xF0, 0x00, 0x32, 0x45, 0x00, 0x00, 0x00, 0x40, 0x7F, 0xF7]


def pack7(data):
    out, acc, nb = [], 0, 0
    for b in data:
        acc |= b << nb; nb += 8
        while nb >= 7:
            out.append(acc & 0x7F); acc >>= 7; nb -= 7
    if nb:
        out.append(acc & 0x7F)
    return out


def identity_reply(text):
    """the update handshake's identity (web/fm1ota.js parseIdentity): 34 bytes, 00 59 11, the text at 6..32"""
    d = [0, 0x59, 0x11, 0, 0, 0] + list(text.encode().ljust(27, b"\0")) + [0]
    return [0xF0, *pack7(d), 0xF7]


class MockUnit:
    """the FM-1 as Chrome's Web MIDI shows it: a browser sees the port of the unit's state when its page first loaded (normal, ota: the update
    loader, gone), `settle` s after a change. The first Install: update (switched to update mode, the loader's port not seen: the page's noloader),
    update-back (the same, then the unit back running before a fresh browser looks), noreturn and slowreturn (the whole image written, rebooted,
    the unit running again `settle` s later: the page's noreturn / fm1ota's "did not return after resuming"), refuse (the room meter's refusal),
    notfound. A later Install in a browser that sees the loader finishes the same install (the page's resume); in a browser that sees the unit
    RUNNING it is a new install (switched to update mode again: what the owner's one-attempt limit forbids); else the page's noloader"""
    TEXT = {"update": "The FM-1 in update mode was not found. Replug the USB cable and press Install again (it stays in update mode until it is finished).",
            "noreturn": "The FM-1 did not come back after the write. When it runs again, reload this page and press Install again: the firmware is written, only the modules are left.",
            "slowreturn": "The FM-1 did not return after resuming the write.",
            "refuse": "Room: 12 sectors; this pick needs 15: 3 too many. Leave a model or a wave bank out. Install waits until the models fit.",
            "notfound": "FM-1 not found. Check the USB cable (a data cable), close other apps that use MIDI, and press Install again."}
    PORT = {"normal": "Orange Cat FM-1", "ota": "Orange Cat FM-1 Update"}

    def __init__(self, mode, settle=0.0, version="ORANGE CAT v0.16.0-abcde", reload_blind=False):
        self.mode, self.settle, self.version, self.seen, self.installs, self.pressed = mode, settle, version, {}, [], 0
        self.timeline = [(0.0, "normal")]
        self.reload_blind = reload_blind
        self.browser = None                   # (q4c) (debugging port, TMPDIR) of the driver's Chrome: kill_browser ends that Chrome as a crash would      # (q2bench, --probe-reload) a browser that loaded the page before the unit's last change never hears it again (reloaded or not)

    def state_at(self, t):
        return [st for t0, st in self.timeline if t0 <= t][-1]

    def seen_state(self, bid):
        return self.state_at(self.seen.get(bid, 0.0))

    def ports(self, bid):
        st = self.seen_state(bid)
        return [self.PORT[st]] if st in self.PORT else []

    def midi(self, bid, name, b):
        st = self.seen_state(bid)
        if self.PORT.get(st) != name or self.state_at(time.time()) != st:      # (that port is gone now: nothing answers)
            return []
        if self.reload_blind and self.seen.get(bid, 0.0) < max(t0 for t0, _ in self.timeline if t0 <= time.time()):
            return []
        if b == HS_QUERY:
            return [identity_reply("FM-1_900" if st == "normal" else "ota-FM-1_900")]
        if b == [240, 125, 70, 76, 1, 247] and st == "normal":
            return [[240, 125, 70, 76, 1, *self.version.encode(), 0, 0, 247]]
        return []

    def kill_browser(self):
        if not self.browser:
            return
        port, tmp = self.browser
        for pid in os.listdir("/proc"):
            if not pid.isdigit():
                continue
            try:
                with open(f"/proc/{pid}/cmdline", "rb") as f:
                    cmd = f.read().replace(b"\0", b" ") + b" "    # (Chrome rewrites its title: the arguments may be one space-separated string)
            except OSError:
                continue
            if f" --remote-debugging-port={port} ".encode() in cmd and f" --user-data-dir={tmp}/".encode() in cmd:
                try:
                    os.kill(int(pid), 9)
                except OSError:
                    pass

    NORETURN_MODS = "The FM-1 did not come back after the write. When it runs again, reload this page and press Install again: the firmware is written, only the modules are left."

    def install(self, bid, build, fw="1"):
        now, st = time.time(), self.seen_state(bid)
        self.pressed += 1
        if fw == "0":                                     # (q2bench) the firmware box unticked: the pack and the modules only, on the running unit
            if st == "normal" and self.state_at(now) == "normal":
                out, log = "Result: Firmware: not chosen | Pack: installed | Module: installed", ["plan: SHAPES at start 1 | kept: ", "Result: done"]
            else:
                out, log = self.TEXT["notfound"], []
            self.installs.append((bid, build, st + "/modules", out))
            return {"status": out, "log": log}
        if self.pressed == 1:
            m = self.mode
            if m in ("update", "update-back", "update-noreturn", "update-lost"):
                self.timeline.append((now, "ota"))
                if m == "update-back":
                    self.timeline.append((now + 0.5, "normal"))
                out, log = self.TEXT["update"], ["start FM-1_900", "verify 1", "loader"]
            elif m in ("noreturn", "slowreturn"):
                self.timeline += [(now, "gone"), (now + self.settle, "normal")]
                out, log = self.TEXT[m], [f"write {i}" for i in range(1, 6)] + ["reboot "]
            else:
                out, log = self.TEXT[m], []
        elif st == "ota" and self.state_at(now) == "ota" and self.mode == "update-lost":   # (q4c) the resume writes all; its browser is gone while the page waits
            self.timeline += [(now, "gone"), (now + self.settle, "normal")]
            threading.Timer(5.0, self.kill_browser).start()   # (after the driver read the page once: on the unit it was minutes)
            self.installs.append((bid, build, st, "lost"))
            return {"status": "The write finished; the FM-1 is starting the new firmware (its first start after 0.15.0 can take a few minutes): keep it connected.",
                    "log": ["write 1", "write 2", "reboot "], "hold": True}
        elif st == "ota" and self.state_at(now) == "ota" and self.mode == "update-noreturn":   # (q2bench) the resume writes all, the page does not see it come back
            self.timeline += [(now, "gone"), (now + self.settle, "normal")]
            out, log = self.NORETURN_MODS, ["write 1", "write 2", "reboot ", "late 5"]
        elif st == "ota" and self.state_at(now) == "ota":
            self.timeline.append((now + 1.0, "normal"))
            out, log = "Result: Firmware: installed | Pack: already current, left as it is | Module: installed", ["write 1", "write 2", "write 3", "reboot ", "Result: done"]
        elif st == "normal":
            self.timeline.append((now, "ota"))
            out, log = self.TEXT["update"], ["start FM-1_900", "verify 1", "loader"]
        else:
            out, log = self.TEXT["update"], []
        self.installs.append((bid, build, st, out))
        return {"status": out, "log": log}


def mock_site(unit):
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            u = urllib.parse.urlparse(self.path); q = urllib.parse.parse_qs(u.query); bid = (q.get("bid") or [""])[0]
            if u.path == "/hello":
                unit.seen.setdefault(bid, time.time()); body, ct = b"{}", "application/json"
            elif u.path == "/ports":
                body, ct = json.dumps(unit.ports(bid)).encode(), "application/json"
            elif u.path == "/midi":
                b = [int(x) for x in (q.get("b") or [""])[0].split(",") if x]
                body, ct = json.dumps(unit.midi(bid, (q.get("name") or [""])[0], b)).encode(), "application/json"
            elif u.path == "/install":
                body, ct = json.dumps(unit.install(bid, (q.get("build") or [""])[0], (q.get("fw") or ["1"])[0])).encode(), "application/json"
            else:
                body, ct = MOCK_PAGE.encode(), "text/html"
            self.send_response(200); self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(body))); self.end_headers()
            self.wfile.write(body)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


# (Round 32, 7.37 Q1's REV level) a mock of the installer page's boxes, room meter, give-way choice, "Modules in the unit" (Read, Remove) and the drop
# question, by the page's rules (web/index_pkg.html: removableFx takes only the optional REVERB MODES off, never DUB TAPE or the FX layer; a module that
# gives way stays in the unit; Install reads the unit and clears a choice made for another unit), with the page's English texts (checked against the page
# below). The effect area holds 5 sectors: the default set (DUB TAPE 3, FX LAYER 2) fills it; REVERB MODES takes 1. The unit lives in the server.
MOCK_TICKS_PAGE = r"""<!doctype html><meta charset="utf-8"><title>mock installer (ticks)</title>
<div id="status">Looking for the FM-1</div><span id="dual-version">0.15.0</span><span id="nightly-version">0.16.0-mock</span>
<select id="release"><option value="nightly">nightly</option></select>
<label><input type="radio" name="b" id="build-nightly-dual"> Nightly 0.16.0-mock</label>
<fieldset id="stages">
<p><label><input type="checkbox" id="stage-fw" checked> <span>Firmware</span></label></p>
<p><label><input type="checkbox" id="stage-pack" checked> <span>Asset pack</span></label></p>
<p><label><input type="checkbox" id="stage-mod" checked> <span>SHAPES and WHEEL modules</span></label></p>
<p><label><input type="checkbox" id="stage-prophet"> <span>Prophet module</span></label></p>
<p><label><input type="checkbox" id="stage-fx" checked> <span>Effect modules</span> <span id="fx-names">(DUB TAPE, FX LAYER)</span></label></p>
<p><label><input type="checkbox" id="stage-fx-opt"> <span>More effect modules</span> <span id="fx-opt-names">(REVERB MODES)</span></label></p>
<p><label><input type="checkbox" id="stage-models" checked> <span>MACRO models</span> <span id="models-count">(3)</span></label></p>
<div id="models-pick"><p id="models-list"><label><input type="checkbox" id="mdl-0" checked> VA</label></p><p id="models-room"></p></div>
<p id="give-way" hidden></p>
</fieldset>
<p id="install-what"></p><progress id="bar" max="100" value="0"></progress><p><button id="go" disabled>Install</button></p>
<details id="unit-mods"><button id="unit-read">Read from the unit</button><pre id="unit-fx"></pre>
<select id="fx-remove-id"></select> <button id="fx-remove" disabled>Remove</button></details><pre id="log"></pre>
<script>
const $ = (x) => document.getElementById(x);
const FX = [{id: 1, name: "DUB TAPE", sectors: 3, box: "stage-fx"}, {id: 3, name: "FX LAYER", sectors: 2, box: "stage-fx"}, {id: 2, name: "REVERB MODES", sectors: 1, box: "stage-fx-opt", optional: true}];
const AREA = 5, hex8 = (v) => "0x" + (v >>> 0).toString(16).toUpperCase().padStart(8, "0");
let unit = null, giveWay = null, sig = "", built = false, writing = false;
const ticked = () => FX.filter((x) => $(x.box).checked);
const key = () => JSON.stringify([ticked().map((x) => x.id), unit]);
function room(gw) {                                     // {ok, drop}: the set (less gw) on the unit as read (or counted, unread)
  const set = ticked().filter((x) => x.id !== gw), held = unit ? unit.map((e) => e.id) : [];
  const need = set.filter((x) => !held.includes(x.id)).reduce((s, x) => s + x.sectors, 0);
  const used = unit ? unit.reduce((s, e) => s + e.sectors, 0) : 0;
  if (need <= AREA - used) return {ok: true, drop: []};
  const drop = (unit || []).filter((e) => FX.find((x) => x.id === e.id && x.optional && !$(x.box).checked));
  return need <= AREA - used + drop.reduce((s, e) => s + e.sectors, 0) ? {ok: true, drop} : {ok: false, drop: []};
}
function meter() {
  if (giveWay != null && key() !== sig) giveWay = null;
  let r = room(null), gwOn = false;
  const cands = r.ok ? [] : ticked().filter((x) => room(x.id).ok);
  if (!r.ok && cands.some((x) => x.id === giveWay)) { r = room(giveWay); gwOn = true; }
  const gw = $("give-way");
  gw.hidden = !cands.length;
  gw.innerHTML = cands.length ? "The modules you ticked need more room than the FM-1 has. Choose the effect module that gives way: it is left out of this install, and the rest goes in. " +
    cands.map((x) => `<label><input type="radio" name="give-way" id="gw-${x.id}"> ${x.name} (${x.sectors} ${x.sectors === 1 ? "sector" : "sectors"})</label>`).join(" ") : "";
  cands.forEach((x) => { const b = $("gw-" + x.id); b.checked = gwOn && giveWay === x.id; b.addEventListener("change", () => { if (b.checked) { giveWay = x.id; sig = key(); meter(); } }); });
  const gone = gwOn ? FX.find((x) => x.id === giveWay) : null;
  $("models-room").textContent = (gone ? gone.name + " gives way: it is not installed this time (if it is in the FM-1, it stays there as it is). " : "") + (r.ok ? "Room: it fits." : "Room: it does not fit." + (cands.length ? " Install waits until you choose." : ""));
  $("install-what").textContent = "Install writes: " + ["stage-fw", "stage-pack", "stage-mod", "stage-fx", "stage-fx-opt", "stage-models"].filter((b) => $(b).checked).join(", ") + (gone ? ". " + gone.name + " gives way: it is not installed this time (if it is in the FM-1, it stays there as it is)." : "");
  $("go").disabled = writing || !built || !r.ok;
  return {r, gwOn};
}
const lock = (on) => { writing = on; $("release").disabled = on; $("unit-read").disabled = on; $("fx-remove").disabled = on || !$("fx-remove-id").value; meter(); };
function show(u) {
  unit = u; $("unit-fx").textContent = u.length ? u.map((e) => `${hex8(e.id)}  v1.0.0  ok  start ${e.start}  ${e.sectors} sectors  module`).join("\n") : "none";
  $("fx-remove-id").replaceChildren(...u.map((e) => { const o = document.createElement("option"); o.value = String(e.id); o.textContent = hex8(e.id); return o; }));
}
const pause = (ms) => new Promise((ok) => setTimeout(ok, ms));
["stage-fw", "stage-pack", "stage-mod", "stage-prophet", "stage-fx", "stage-fx-opt", "stage-models"].forEach((b) => $(b).addEventListener("change", meter));
$("build-nightly-dual").addEventListener("change", () => { built = true; $("status").textContent = "FM-1 found"; meter(); });
$("unit-read").addEventListener("click", async () => { lock(true); await pause(300); show(await (await fetch("/unit")).json()); $("status").textContent = "Ready"; lock(false); });
$("fx-remove").addEventListener("click", async () => {
  const id = Number($("fx-remove-id").value);
  if (writing || !(id > 0) || !confirm("This effect module is erased from the unit. Continue?")) return;
  lock(true); await pause(300); show(await (await fetch("/remove?id=" + id)).json()); $("status").textContent = "The effect module was removed"; lock(false);
});
$("go").onclick = async () => {
  lock(true); $("bar").value = 10;
  show(await (await fetch("/unit")).json());             // Install reads the unit again: a choice made for another unit is cleared
  const {r, gwOn} = meter();
  if (!r.ok) { $("status").textContent = $("models-room").textContent; lock(false); return; }
  const names = r.drop.map((e) => FX.find((x) => x.id === e.id).name).join(", ");
  if (r.drop.length && !confirm(`The set you ticked does not fit beside the modules in the FM-1 now. ${names} is in the FM-1 but not in the set you ticked: the page removes it to make room and does not put it back (tick it and install it again if you want it back). Nothing else is moved. Remove ${names} and install the set?`)) {
    $("status").textContent = "Result: Firmware: already current, left as it is | The module was not installed."; lock(false); return;
  }
  const want = ticked().filter((x) => !(gwOn && x.id === giveWay)).map((x) => x.id);
  const res = await (await fetch("/install?want=" + want.join(".") + "&drop=" + r.drop.map((e) => e.id).join("."))).json();
  await pause(500);
  $("log").textContent += res.log.map((l) => l + "\n").join("");
  show(res.unit);
  $("status").textContent = "Result: Firmware: already current, left as it is | Pack: already current, left as it is | " + res.parts.join(" | ") + (r.drop.length ? " | Removed to make room, not put back (not in the set you ticked): " + names + "." : "");
  lock(false);
};
</script>"""

FX_NAME = {1: "DUB TAPE", 2: "REVERB MODES", 3: "FX LAYER"}
FX_SECT = {1: 3, 2: 1, 3: 2}


class TicksUnit:
    """the unit's effect modules [{id, start, sectors}] behind MOCK_TICKS_PAGE; every request logged"""
    def __init__(self, fx):
        self.fx, self.calls = [dict(e) for e in fx], []

    def handle(self, path, q):
        self.calls.append((path, {k: v[0] for k, v in q.items()}))
        if path == "/remove":
            self.fx = [e for e in self.fx if e["id"] != int(q["id"][0])]
            return self.fx
        if path == "/install":
            want = [int(x) for x in (q.get("want") or [""])[0].split(".") if x]
            drop = [int(x) for x in (q.get("drop") or [""])[0].split(".") if x]
            self.fx = [e for e in self.fx if e["id"] not in drop]
            held = [e["id"] for e in self.fx]
            new = [i for i in want if i not in held]
            for i in new:
                self.fx.append({"id": i, "start": 18 if i == 1 else 2, "sectors": FX_SECT[i]})
            kept = [e for e in self.fx if e["id"] in want and e["id"] not in new]
            plan = "plan: " + (", ".join(f"{FX_NAME[i]} at start {18 if i == 1 else 2}" for i in new) or "nothing to write") + (
                " | kept: " + ", ".join(f"{FX_NAME[e['id']]} at start {e['start']}" for e in kept) if kept else "")
            return {"unit": self.fx, "log": [plan, "Result: done"], "parts": ["Module: installed" if i in new else "Module: already current, left as it is" for i in want]}
        return self.fx


def ticks_site(unit):
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            if u.path in ("/unit", "/remove", "/install"):
                body, ct = json.dumps(unit.handle(u.path, urllib.parse.parse_qs(u.query))).encode(), "application/json"
            else:
                body, ct = MOCK_TICKS_PAGE.encode(), "text/html"
            self.send_response(200); self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(body))); self.end_headers()
            self.wfile.write(body)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


DEFAULT_FX = [{"id": 3, "start": 2, "sectors": 2}, {"id": 1, "start": 18, "sectors": 3}]
REV_FX = [{"id": 2, "start": 2, "sectors": 1}, {"id": 1, "start": 18, "sectors": 3}]


def run_ticks(fx, extra, answers_step=None, driver=None):
    """cdp_install.mjs against MOCK_TICKS_PAGE with the unit's effect modules `fx`; answers_step: that step's rules from q4_answers_example.json"""
    driver = driver or os.environ.get("CDP_DRIVER") or os.path.join(HERE, "cdp_install.mjs")
    unit = TicksUnit(fx)
    srv = ticks_site(unit)
    try:
        with tempfile.TemporaryDirectory() as d:
            ex = list(extra)
            if answers_step:
                f = os.path.join(d, "answers.json")
                json.dump(json.load(open(os.path.join(HERE, "q4_answers_example.json")))[answers_step], open(f, "w"))
                ex += ["--answers", f]
            cmd = ["node", driver, "--url", f"http://127.0.0.1:{srv.server_address[1]}/", "--build", "build-nightly-dual", "--out", d,
                   "--minutes", "1", "--retries", "1", "--port", str(free_port()), *ex]
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=180, env=dict(os.environ, TMPDIR=d))
            try:
                res = json.loads(p.stdout.strip().splitlines()[-1])
            except (ValueError, IndexError):
                res = {"ok": False, "error": "no result line: " + (p.stderr or p.stdout)[-300:]}
            res["_stdout"], res["_rc"] = p.stdout, p.returncode
            return res, unit
    finally:
        srv.shutdown(); srv.server_close()


def ticks_checks():
    """(Round 32, 7.37 Q1: FX and REV) cdp_install.mjs --ticks / --remove on MOCK_TICKS_PAGE, the answers file's rev-set and fx-set rules against the
    page's own texts, q4_install.py's rev-set and fx-set: each fails on 52e16b13 (no --ticks: the driver installs the default ticks)"""
    page = open(os.path.join(REPO, "web", "index_pkg.html"), encoding="utf-8").read()
    en = page[page.index('fxRemoveConfirm: "This'):]
    tx = lambda k: re.search(k + r': "([^"]*)"', en).group(1)
    ex = json.load(open(os.path.join(HERE, "q4_answers_example.json")))
    attempt("ticks: the mock page's texts are the page's (fxRemoveConfirm, dropConfirm, giveWayAsk, giveWayChosen) and its boxes' ids",
            lambda: tx("fxRemoveConfirm") in MOCK_TICKS_PAGE and tx("dropConfirm").split("{drop}")[0] in MOCK_TICKS_PAGE and tx("giveWayAsk") in MOCK_TICKS_PAGE
            and tx("giveWayChosen").replace("{name}", "") in MOCK_TICKS_PAGE
            and all(f'id="{b}"' in page and f'id="{b}"' in MOCK_TICKS_PAGE for b in ("stage-fx", "stage-fx-opt", "fx-names", "fx-opt-names", "give-way", "unit-read", "unit-fx", "fx-remove-id", "fx-remove")))
    page_texts = {"rev-set": [tx("fxRemoveConfirm")], "fx-set": [tx("dropConfirm").replace("{drop}", "REVERB MODES")]}
    attempt("ticks: q4_answers_example.json: rev-set answers only fxRemoveConfirm, fx-set only the dropConfirm naming REVERB MODES, both yes, each a prefix of the page's text",
            lambda: all(len(ex.get(s, [])) == 1 and ex[s][0]["answer"] is True and ex[s][0].get("why") and page_texts[s][0].startswith(ex[s][0]["starts"])
                        and ("REVERB MODES is in the FM-1" in ex[s][0]["starts"] if s == "fx-set" else True) for s in page_texts)
            and not tx("dropConfirm").replace("{drop}", "FX LAYER").startswith(ex["fx-set"][0]["starts"])
            and not tx("rearrangeDropConfirm").replace("{drop}", "REVERB MODES").startswith(ex["fx-set"][0]["starts"]))
    if os.environ.get("CDP_SKIP_CHROME"):
        return
    # REV: FX LAYER removed by the page's Remove (its question answered by rev-set's rule), REVERB MODES ticked, FX LAYER the one that gives way
    r, u = run_ticks(DEFAULT_FX, ["--remove", "fxlayer", "--ticks", "+reverbmodes,-fxlayer", "--expect", "0.16.0"], "rev-set")
    t = r.get("ticks") or {}
    attempt("ticks: rev-set: the page's Remove takes FX LAYER off once (its question answered yes), REVERB MODES ticked, FX LAYER gives way; Install writes REVERB MODES alone; ok "
            + str(r.get("error")),
            lambda: r.get("ok") is True and [c for c, _ in u.calls].count("/remove") == 1 and u.calls[[c for c, _ in u.calls].index("/remove")][1] == {"id": "3"}
            and sorted(e["id"] for e in u.fx) == [1, 2] and [q.get("want") for c, q in u.calls if c == "/install"] == ["1.2"]
            and t["removal"]["done"] and [d["text"] for d in t["removal"]["dialogs"]] == [tx("fxRemoveConfirm")]
            and {b["id"]: b["checked"] for b in t["after"]["boxes"]}["stage-fx-opt"] is True and any(g["id"] == "gw-3" and g["checked"] for g in t["after"]["giveWay"])
            and {b["id"]: b["checked"] for b in t["initial"]["boxes"]}["stage-fx-opt"] is False
            and r.get("plan") == [{"name": "REVERB MODES", "start": 2, "kept": False}, {"name": "DUB TAPE", "start": 18, "kept": True}]
            and not r["attempts"][0]["dialogs"] and "the boxes before Install:" in r["_stdout"])
    # FX: back to the default ticks on the REV unit: the page's drop question naming REVERB MODES answered by fx-set's rule, FX LAYER installed
    r, u = run_ticks(REV_FX, ["--ticks", "-reverbmodes,+fxlayer", "--expect", "0.16.0"], "fx-set")
    attempt("ticks: fx-set: REVERB MODES unticked, FX LAYER ticked; the page's dropConfirm naming REVERB MODES answered yes; FX LAYER installed, REVERB MODES gone; ok " + str(r.get("error")),
            lambda: r.get("ok") is True and sorted(e["id"] for e in u.fx) == [1, 3] and "/remove" not in [c for c, _ in u.calls]
            and (r.get("ticks") or {}).get("ok") is True and {b["id"]: b["checked"] for b in r["ticks"]["after"]["boxes"]} == {**{b["id"]: b["checked"] for b in r["ticks"]["initial"]["boxes"]}}
            and {b["id"]: b["checked"] for b in r["ticks"]["after"]["boxes"]}["stage-fx-opt"] is False and not any(g["checked"] for g in r["ticks"]["after"]["giveWay"])
            and [d["text"] for d in r["attempts"][0]["dialogs"]] == [tx("dropConfirm").replace("{drop}", "REVERB MODES")]
            and r.get("plan") == [{"name": "FX LAYER", "start": 2, "kept": False}, {"name": "DUB TAPE", "start": 18, "kept": True}])
    # refusals: a name the page does not have; FX LAYER to give way while the unit holds it (the page never offers it then); nothing written in either
    r, u = run_ticks(DEFAULT_FX, ["--ticks", "+reverb,-fxlayer"], "rev-set")
    attempt("ticks: a name the page has no box or module for (reverb) refuses before anything is read or written",
            lambda: r.get("ok") is False and "no box or module +reverb" in (r.get("error") or "") and not u.calls and r["_rc"] != 0)
    r, u = run_ticks(DEFAULT_FX, ["--ticks", "+reverbmodes,-fxlayer"], "rev-set")
    attempt("ticks: -fxlayer with FX LAYER in the unit: the page does not offer it to give way: refused, Install not pressed",
            lambda: r.get("ok") is False and "does not offer it to give way" in (r.get("error") or "") and [c for c, _ in u.calls] == ["/unit"] and sorted(e["id"] for e in u.fx) == [1, 3])
    r, u = run_ticks(DEFAULT_FX, ["--ticks", "+reverbmodes,-fxlayer", "--remove", "fxlayer"], "fx-set")
    attempt("ticks: the Remove question with no rule for it (fx-set's rules) is cancelled: nothing removed, nothing installed",
            lambda: r.get("ok") is False and "/remove" not in [c for c, _ in u.calls] and "/install" not in [c for c, _ in u.calls] and r.get("unmatched") == [tx("fxRemoveConfirm")])
    r, u = run_ticks(DEFAULT_FX, ["--remove", "fxlayer", "--ticks", "+reverbmodes,-dubtape"], "rev-set")
    attempt("ticks: a refusal after the page's Remove (DUB TAPE is not offered to give way) says FX LAYER is off the unit and the way back",
            lambda: r.get("ok") is False and "does not offer it to give way" in (r.get("error") or "") and "FX LAYER is off the unit" in (r.get("error") or "")
            and "default ticks" in (r.get("error") or "") and r.get("removedOffUnit") == "FX LAYER" and "/install" not in [c for c, _ in u.calls])
    # q4_install.py: rev-set and fx-set: --expect required, a backup first, the driver with the ticks, the FX table judged
    import argparse as AP
    import q4_install as Q4
    with tempfile.TemporaryDirectory() as d:
        order = []
        good = {"rev-set": {"fx": {"effects": [{"id": 2, "state": 7, "start": 2}, {"id": 1, "state": 7, "start": 18}]}, "mod": {"starts": []}},
                "fx-set": {"fx": {"effects": [{"id": 3, "state": 7, "start": 2}, {"id": 1, "state": 7, "start": 18}]}, "mod": {"starts": []}}}
        plans = {"rev-set": [{"name": "REVERB MODES", "start": 2, "kept": False}, {"name": "DUB TAPE", "start": 18, "kept": True}],
                 "fx-set": [{"name": "FX LAYER", "start": 2, "kept": False}, {"name": "DUB TAPE", "start": 18, "kept": True}]}
        probe = {}
        E = lambda *fx: {"fx": {"effects": [{"id": i, "state": st, "start": at} for i, st, at in fx]}, "mod": {"starts": []}}
        start_of = {"rev-set": E((3, 7, 2), (1, 7, 18)), "fx-set": E((2, 7, 2), (1, 7, 18))}   # (review of f7f81713) the level each step starts from

        class P:
            def __init__(self, out): self.stdout, self.returncode = out, 0

        drv = {"ok": True}

        def fake_run(cmd, **k):
            order.append(("driver", cmd))
            return P(json.dumps({"ok": drv["ok"], "plan": plans[Q4.A.case], "attempts": [], "final": "Result: x" if drv["ok"] else "Room: it does not fit.",
                                 "error": None if drv["ok"] else "the page ended without a result"}) + "\n")
        old = (Q4.backup, Q4.state, Q4.subprocess.run, Q4.time.sleep)
        Q4.backup = lambda tag: order.append(("backup", tag)) or f"/x/backup-{tag}.json"
        Q4.state = lambda tag: order.append(("state", tag)) or {"probe": probe["before"] if "the check" in tag else probe.get("p"),
                                                                "describe": {"version": probe.get("ver", "ORANGE CAT v0.16.0-e2696")}}
        Q4.subprocess.run = fake_run
        Q4.time.sleep = lambda s: None
        try:
            def go(case, expect="0.16.0-e2696a", p=None, before=None, ver=None, ok=True):
                order.clear(); probe["p"] = p if p is not None else good[case]; probe["before"] = before if before is not None else start_of[case]
                probe["ver"] = ver or "ORANGE CAT v0.16.0-e2696"; drv["ok"] = ok
                Q4.A = AP.Namespace(out=d, label="T", case=case, expect=expect, layout=None, yes=True, confirm=None, url="x", nightly_build="build-nightly-dual",
                                    minutes=1.0, answers=None)
                try:
                    return Q4.run_case()
                except SystemExit as e:
                    return str(e)
            kinds = lambda: [k for k, _ in order]

            def no_expect():
                rv = go("rev-set", expect=None)
                return isinstance(rv, str) and "--expect" in rv and not order
            attempt("ticks: q4_install rev-set without --expect is refused before anything", no_expect)

            def rev():
                rv = go("rev-set")
                cmd = next(c for k, c in order if k == "driver")
                return (rv == 0 and order[0] == ("state", "rev-set: before (the check)") and order[1] == ("backup", "before-rev-set") and kinds().index("backup") < kinds().index("driver")
                        and cmd[cmd.index("--ticks") + 1] == "+reverbmodes,-fxlayer" and cmd[cmd.index("--remove") + 1] == "fxlayer" and cmd[cmd.index("--expect") + 1] == "0.16.0-e2696a"
                        and cmd[cmd.index("--expect-info") + 1] == "0.16.0-e2696a")   # (q4c) the Nightly's own --expect for the module stage's INFO match
            attempt("ticks: q4_install rev-set: the unit checked, a backup, then the driver with --remove fxlayer --ticks +reverbmodes,-fxlayer --expect; REVERB MODES 7, FX LAYER absent: ok", rev)

            def fx():
                rv = go("fx-set")
                cmd = next(c for k, c in order if k == "driver")
                return rv == 0 and order[1] == ("backup", "before-fx-set") and cmd[cmd.index("--ticks") + 1] == "-reverbmodes,+fxlayer" and "--remove" not in cmd
            attempt("ticks: q4_install fx-set: the unit checked, a backup, then the driver with --ticks -reverbmodes,+fxlayer; FX LAYER 7, REVERB MODES absent: ok", fx)
            both = E((2, 7, 2), (3, 7, 4), (1, 7, 18))
            attempt("ticks: q4_install rev-set fails when FX LAYER is still in the table, or REVERB MODES is not registered (state 2)",
                    lambda: "FX LAYER" in str(go("rev-set", p=both)) and "REVERB MODES" in str(go("rev-set", p=E((2, 2, 2), (1, 7, 18)))))
            attempt("ticks: q4_install fx-set fails when REVERB MODES is still in the table",
                    lambda: "REVERB MODES" in str(go("fx-set", p=both)))

            def refused(case, **k):
                rv = go(case, **k)
                return isinstance(rv, str) and "refused before anything is written" in rv and kinds() == ["state"]
            # (review of f7f81713) the unit checked read only first: refused before the backup and the driver unless it is at the other level, on --expect's build
            attempt("ticks: q4_install rev-set refuses (no backup, no driver) unless FX LAYER is state 7 and REVERB MODES absent, on --expect's build",
                    lambda: refused("rev-set", before=E((1, 7, 18))) and refused("rev-set", before=E((3, 7, 2), (2, 7, 4), (1, 7, 18))) and refused("rev-set", before=E((3, 2, 2), (1, 7, 18)))
                    and refused("rev-set", ver="ORANGE CAT v0.16.0-4573e") and refused("rev-set", ver="ORANGE CAT v0.15.0-e2696") and refused("rev-set", before={"mod": {"starts": []}}))
            attempt("ticks: q4_install fx-set refuses (no backup, no driver) unless REVERB MODES is state 7 and FX LAYER absent (the default unit: refused)",
                    lambda: refused("fx-set", before=start_of["rev-set"]) and refused("fx-set", before=E((2, 7, 2), (3, 7, 4), (1, 7, 18))) and refused("fx-set", ver="ORANGE CAT v0.16.0-4573e"))

            def way_back():
                rv = go("rev-set", ok=False)
                return isinstance(rv, str) and "THE WAY BACK" in rv and "fx-set" in rv and "/x/backup-before-rev-set.json" in rv and Q4.RESTORE_HINT in rv
            attempt("ticks: q4_install rev-set that fails after its backup names the way back (fx-set, the page's default ticks) and the backup's path", way_back)
        finally:
            Q4.backup, Q4.state, Q4.subprocess.run, Q4.time.sleep = old


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); return s.getsockname()[1]


def run_driver(driver, mode, settle=0.0, extra=(), query="", build="build-nightly-dual", **kw):
    """cdp_install.mjs (`driver`) against a mock site of `mode`, one attempt (its default); (the result line, the unit)"""
    unit = MockUnit(mode, settle, **kw)
    srv = mock_site(unit)
    try:
        with tempfile.TemporaryDirectory() as d:
            dport = free_port(); unit.browser = (dport, d)
            cmd = ["node", driver, "--url", f"http://127.0.0.1:{srv.server_address[1]}/{query}", "--build", build, "--out", d,
                   "--minutes", "2", "--port", str(dport), "--retry-wait", "1", "--return-wait", "1", "--probe-wait", "30", *extra]
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=300, env=dict(os.environ, TMPDIR=d))
            try:
                res = json.loads(p.stdout.strip().splitlines()[-1])
            except (ValueError, IndexError):
                res = {"ok": False, "error": "no result line: " + (p.stderr or p.stdout)[-300:]}
            res["_stdout"] = p.stdout
            return res, unit
    finally:
        srv.shutdown(); srv.server_close()


def cdp_retry_checks(driver=os.path.join(HERE, "cdp_install.mjs")):
    """(Round 32, one install attempt per build) after the page's noloader / noreturn, fresh browsers read the unit first; Install is pressed only for
    this package's update loader and a write that had not finished"""
    short = lambda u: [(x[2], x[3][:40]) for x in u.installs]
    r, u = run_driver(driver, "update")
    a = r.get("attempts", []); rv = (a[0].get("resume") or {}) if a else {}
    check(r.get("ok") is True and len(a) == 1 and rv.get("pressed") is True and (rv.get("unit") or {}).get("identity") == "ota-FM-1_900"
          and "attempt 1: fresh browser to resume" in r["_stdout"] and len(u.installs) == 2 and u.installs[1][2] == "ota"
          and all(x[1] == "build-nightly-dual" for x in u.installs) and a[0]["fwWrites"] == 3,
          f"cdp_install.mjs: 'update mode was not found': a fresh browser reads the update loader, presses the same build once, the install finishes: {short(u)} {r.get('error')}")
    # the unit's sequence of Round 32 (a1-resume): the page's resume wrote everything, rebooted, "did not return after resuming" (its 40 s), the unit back later
    r, u = run_driver(driver, "slowreturn", settle=8.0)
    a = r.get("attempts", []); rv = (a[0].get("resume") or {}) if a else {}
    check(r.get("ok") is False and len(a) == 1 and len(u.installs) == 1 and rv.get("pressed") is False and rv.get("wroteAll") is True
          and len(rv.get("looks", [])) >= 2 and "the build's version" in (r.get("error") or "") and "NOT the build" not in (r.get("error") or "") and "Install not pressed" in (r.get("error") or ""),
          f"cdp_install.mjs: 'did not return after resuming' after a finished write, the unit back 8 s later: read and judged, no Install pressed: {short(u)} {r.get('error')}")
    # (q2bench) 'did not come back' after a finished write, the FM-1 back running the build: the module stage once in the fresh browser, the firmware unticked
    r, u = run_driver(driver, "noreturn", settle=2.0)
    a = r.get("attempts", []); rv = (a[0].get("resume") or {}) if a else {}; ms = (a[0].get("moduleStage") or {}) if a else {}
    check(r.get("ok") is True and len(u.installs) == 2 and u.installs[1][2] == "normal/modules" and rv.get("pressed") is False and ms.get("pressed") is True
          and ms.get("firmwareBox") == "off" and "attempt 1: module stage finished in a fresh browser" in r["_stdout"] and r.get("final", "").startswith("Result: Firmware: not chosen"),
          f"cdp_install.mjs: 'did not come back' after a finished write, the build running: the module stage once, firmware unticked: {short(u)} {r.get('error')}")
    r, u = run_driver(driver, "noreturn", settle=2.0, version="ORANGE CAT v0.15.0")
    check(r.get("ok") is False and len(u.installs) == 1 and "NOT the build's version" in (r.get("error") or "") and "module stage: NOT the build's version" in (r.get("error") or ""),
          f"cdp_install.mjs: the FM-1 back running another version: judged NOT the build's, no Install pressed (no module stage): {short(u)} {r.get('error')}")
    r, u = run_driver(driver, "noreturn", settle=2.0, version="ORANGE CAT")
    check(r.get("ok") is False and len(u.installs) == 1 and "module stage: the version unknown" in (r.get("error") or ""),
          f"cdp_install.mjs: the FM-1 back with no version in INFO: no module stage: {short(u)} {r.get('error')}")
    # (review of a0dae465) an X.Y.Z-only match is not enough: no hash in INFO, or none in --expect
    # (no hash on either side: the X.Y.Z match the judge accepts, refused here; a hash on one side only: not the build's)
    for ver, ex, why in (("ORANGE CAT v0.16.0", ("--expect", "0.16.0"), "module stage: no build hash on both sides"),
                         ("ORANGE CAT v0.16.0", (), "module stage: NOT the build's version"), ("ORANGE CAT v0.16.0-abcde", ("--expect", "0.16.0"), "module stage: NOT the build's version")):
        r, u = run_driver(driver, "noreturn", settle=2.0, version=ver, extra=ex)
        check(r.get("ok") is False and len(u.installs) == 1 and why in (r.get("error") or ""),
              f"cdp_install.mjs: INFO {ver!r} {' '.join(ex)}: no hash on one side, no module stage: {short(u)} {r.get('error')}")
    # (q4c, on the unit) case a: the page's Standard label "0.15.0" has no hash, the unit back as "ORANGE CAT v0.15.0-d6134": --expect-info (with its hash)
    # is the module stage's INFO match (9b15d68a: "NOT the build's version", not pressed); without a hash, or another hash: refused
    for info, pressed, why in (("v0.15.0-d6134", True, ""), ("0.15.0", False, "--expect-info \"0.15.0\" has no build hash"), ("v0.15.0-e1234", False, "module stage: NOT the build's version")):
        r, u = run_driver(driver, "noreturn", settle=2.0, version="ORANGE CAT v0.15.0-d6134", build="build-dual", extra=("--expect", "0.15.0", "--expect-info", info))
        ms = (r.get("attempts") or [{}])[0].get("moduleStage") or {}
        check((ms.get("pressed") is True and r.get("ok") is True and len(u.installs) == 2) if pressed else (ms.get("pressed") is False and len(u.installs) == 1 and why in (r.get("error") or "")),
              f"cdp_install.mjs --expect 0.15.0 --expect-info {info}: module stage {'pressed' if pressed else 'refused'}: {short(u)} {(r.get('error') or '')[:240]}")
    # (review of a0dae465) the firmware untick changes another box: the module stage refuses
    r, u = run_driver(driver, "noreturn", settle=2.0, query="?meddle=1")
    check(r.get("ok") is False and len(u.installs) == 1 and "unticking the firmware changed the page's boxes" in (r.get("error") or ""),
          f"cdp_install.mjs: the untick changes the module box: no module stage: {short(u)} {r.get('error')}")
    # (q4c, on the unit) noloader, the fresh browser reads the loader, the resume writes all, and its Chrome is gone while the page waits: the driver
    # printed no result (an unsettled await). Now: the press ends lost, judged "the firmware finished by the resume", a fresh read, the module stage
    r, u = run_driver(driver, "update-lost", settle=2.0)
    a = r.get("attempts", []); rv = (a[0].get("resume") or {}) if a else {}; ms = (a[0].get("moduleStage") or {}) if a else {}
    check("no result line" not in (r.get("error") or "") and len(a) == 1 and rv.get("lost") and "the firmware finished by the resume" in (rv.get("judged") or "")
          and [x[2] for x in u.installs] == ["normal", "ota", "normal/modules"] and ms.get("pressed") is True and r.get("ok") is True,
          f"cdp_install.mjs: the resume's browser lost after the write: a result, judged, the module stage once: {short(u)} {(r.get('error') or '')[:300]}")
    # the resume writes all and ends 'did not come back': a fresh browser reads the build running, the module stage once (three presses: install, resume, modules)
    r, u = run_driver(driver, "update-noreturn", settle=2.0)
    a = r.get("attempts", []); rv = (a[0].get("resume") or {}) if a else {}; ms = (a[0].get("moduleStage") or {}) if a else {}
    check(r.get("ok") is True and [x[2] for x in u.installs] == ["normal", "ota", "normal/modules"] and rv.get("pressed") is True and ms.get("pressed") is True
          and (rv.get("after2") or {}).get("unit", {}).get("identity") == "FM-1_900" and r["_stdout"].count("module stage in a fresh browser") == 1,
          f"cdp_install.mjs: noloader, the resume, 'did not come back', the module stage once: {short(u)} {r.get('error')}")
    # --probe-reload: the same browser's reloaded page reads the unit before any fresh browser; a Chrome where only a new process hears it, and one where a reload does
    for blind, want in ((True, "reads nothing"), (False, "reads FM-1_900")):
        r, u = run_driver(driver, "noreturn", settle=2.0, extra=("--probe-reload",), reload_blind=blind)
        a = r.get("attempts", []); rp = (a[0].get("reloadProbe") or []) if a else []
        out = r["_stdout"]
        check(len(rp) == 1 and want in (rp[0].get("verdict") or "") and 0 <= out.find("attempt 1: --probe-reload") < out.find("attempt 1: fresh browser reads the unit: ") and len(u.installs) == 2,
              f"cdp_install.mjs --probe-reload ({'blind' if blind else 'a reload hears it'}): {rp and rp[0].get('verdict')} before the fresh browser: {short(u)} {r.get('error')}")
    r, u = run_driver(driver, "noreturn", settle=2.0)
    check(not (r["attempts"][0].get("reloadProbe")) and "--probe-reload" not in r["_stdout"], "cdp_install.mjs: no reload without --probe-reload")
    r, u = run_driver(driver, "update-back")
    a = r.get("attempts", []); rv = (a[0].get("resume") or {}) if a else {}
    check(r.get("ok") is False and len(u.installs) == 1 and rv.get("pressed") is False and (rv.get("unit") or {}).get("identity") == "FM-1_900",
          f"cdp_install.mjs: 'update mode was not found' but the FM-1 answers running: no Install pressed (it would be a new install): {short(u)} {r.get('error')}")
    r, u = run_driver(driver, "slowreturn", settle=1000.0, extra=("--probe-wait", "8"))
    a = r.get("attempts", []); rv = (a[0].get("resume") or {}) if a else {}
    check(r.get("ok") is False and len(u.installs) == 1 and rv.get("pressed") is False and "nothing answered" in (r.get("error") or ""),
          f"cdp_install.mjs: nothing answers within --probe-wait: no Install pressed: {short(u)} {r.get('error')}")
    # (review of c1106672) a resume read that ends with no press, then --retries 2's second attempt pressed Install in a new browser against the running
    # unit: a second install. --retries other than 1 is refused before anything is pressed
    for n in ("2", "3"):
        r, u = run_driver(driver, "update-back", extra=("--retries", n))
        check(r.get("ok") is False and len(u.installs) == 0 and "refused" in (r.get("error") or ""),
              f"cdp_install.mjs --retries {n}: refused, nothing pressed (one install attempt per build): {short(u)} {(r.get('error') or '')[:160]}")
    r, u = run_driver(driver, "update-back", extra=("--retries", "1"))
    check(len(u.installs) == 1 and not r.get("ok"), f"cdp_install.mjs --retries 1: taken, one press: {short(u)}")
    for mode in ("refuse", "notfound"):
        r, u = run_driver(driver, mode)
        a = r.get("attempts", [])
        check(r.get("ok") is False and len(a) == 1 and len(u.installs) == 1 and not a[0].get("resume") and "fresh browser" not in r["_stdout"],
              f"cdp_install.mjs: a first Install that ends '{mode}' is the end of the attempt (no fresh browser, one press): {short(u)}")


def main():
    if os.environ.get("WATCH_ONLY") or os.environ.get("RECT_ONLY"):
        if os.environ.get("WATCH_ONLY"):                 # (Round 32) only the quiet-PC checks (no unit, no browser, no node)
            watch_checks()
        if os.environ.get("RECT_ONLY"):                  # (Round 32, r32-rect) only rectest.py's sheet and surface checks
            rect_checks()
        print(f"\n{len(FAILS)} failed" if FAILS else "\nevery check passed")
        return 1 if FAILS else 0
    if os.environ.get("REMOTE_ONLY"):                    # (Round 32) only the unattended-objects checks (no Chrome, no node page)
        remote_checks()
        print(f"\n{len(FAILS)} failed" if FAILS else "\nevery check passed")
        return 1 if FAILS else 0
    if os.environ.get("SHIMMER_ONLY"):                   # (Round 32) only shimmer_hold.py's checks
        shimmer_checks()
        print(f"\n{len(FAILS)} failed" if FAILS else "\nevery check passed")
        return 1 if FAILS else 0
    if os.environ.get("CDP_MOCK_ONLY"):
        cdp_retry_checks(os.environ.get("CDP_DRIVER") or os.path.join(HERE, "cdp_install.mjs"))
        ticks_checks()
        print(f"\n{len(FAILS)} failed" if FAILS else "\nevery check passed")
        return 1 if FAILS else 0
    fw = fw_tables()
    tp = {d["label"]: i for i, d in reversed(list(enumerate(fw["TP"])))}
    u = Fake(fw)
    ids = UG.Ids(u, "selfcheck")
    dub = ids.dub()
    check(dub == {"FDBK": 104, "SEND": 105, "FILTER": 106, "ECHO": 107, "TIML": 111, "TIMR": 112, "SPRNG": 113, "SPEED": 45, "MODE": 46, "TAPE": 47},
          f"DUB TAPE's ten ids by label: {dub}")
    rt, names = ids.reverb_type()
    check(rt == 37 and names[:3] == ["ROOM", "SPRING", "SHIMR"], f"the reverb TYPE global {rt}, names {names}")
    check((ids.t("REV"), ids.t("DLY"), ids.t("CHO")) == (108, 109, 110), "the sends REV DLY CHO 108 109 110")
    check((ids.g("BPM"), ids.g("CLK")) == (0, 2), "BPM 0, CLK 2")
    check(all(ids.t_first(x) == tp[x] for x in ("VCE", "GLD", "LEN", "DIV", "GATE", "ATK", "DEC", "SUS", "REL", "CHRD", "VOIC")), "the first of each voice label")
    for bad in (dict(drop="ECHO"), dict(dup="SPEED")):
        try:
            UG.Ids(Fake(fw, **bad), "selfcheck").dub(); refused = False
        except SystemExit as e:
            refused = "refusing" in str(e)
        check(refused, f"refuses to run with {bad}")
    import seqtest as S
    S.resolve_ids(u)
    check(S.DUB == dub and S.REV == 108 and S.G_RTYPE == 37 and S.DIV_16 == 2, f"seqtest resolve_ids (DIV 1/16 = {S.DIV_16})")
    d1, d2 = S.dub_settings(1), S.dub_settings(2)
    check(d1 == {"FDBK": 60, "SEND": 100, "FILTER": 64, "TIML": 39, "TIMR": 39, "SPRNG": 0, "SPEED": 64, "MODE": 65, "TAPE": 8, "ECHO": 100}, f"DUB 1 {d1}")
    check(d2["MODE"] == 67 and d2["TAPE"] == 8 * 12 + 3 - 64 and d2["SPRNG"] == 28 and list(d2)[-1] == "ECHO", f"DUB 2 {d2}, ECHO last")
    check((UG.dub_t_val(6), UG.dub_t_val(10), UG.dub_t_val(0), UG.dub_t_val(3)) == (46, 74, 3, 24), "dub_t_val: 1/8 46, 1/4. 74, 1/32 3, 1/16 24")
    written = []

    class W(Fake):
        def req(self, cmd, args=(), timeout=3.0):
            if cmd == 3:
                written.append(args[1]); return [0, args[1], args[2], args[3]]
            return super().req(cmd, args, timeout)
    UG.write_dub(W(fw), dub, {"ECHO": 100, "TIML": 39, "FDBK": 60})
    check(written == [111, 104, 107], f"write_dub writes ECHO last: {written}")
    fx = [{"id": 1, "kind": 1, "state": 7, "uses": 1}, {"id": 3, "kind": 3, "state": 7, "uses": 0}, {"id": 0x4D08, "kind": 4, "state": 7, "uses": 0}]
    t = UG.fx_table(Fake(fw, fx=fx))
    check([(x["id"], x["kind"], x["state"], x["uses"]) for x in t] == [(1, 1, 7, 1), (3, 3, 7, 0), (0x4D08, 4, 7, 0)], f"FX_TABLE parsed: {t}")
    check(UG.fx_table(Fake(fw)) is None, "FX_TABLE: no reply is None")
    # the control-note detector
    sys.argv = ["rectest.py"]
    import rectest as R
    dt = 0.005
    fpp = int(round(R.PASS_S / dt))
    rng = np.random.default_rng(1)
    base = rng.normal(0, 0.4, (8, 2, fpp)) - 30
    ref = np.median(base[1:], axis=0)
    thr = max(3.0, float(np.percentile(np.abs(base[1:] - ref).max(axis=1), 99)) + 2.0)
    run = rng.normal(0, 0.4, (8, 2, fpp)) - 30

    def bump(P, step, db=8.0, ln=0.4):
        i0 = int(step * R.STEP_S / dt); P[:, 0, i0:i0 + int(ln * R.STEP_S / dt)] += db
    bump(run, 2.3); bump(run, 6.0 - 0.7); bump(run, 10.5)
    res = R.detect(run, ref, thr, dt, {"KICK": 2, "HOLD": 6, "DIVE": 10, "RISE": 14})
    check(res["KICK"]["ok"] and res["KICK"]["passes"][0]["heard"], f"a response 0.3 step in is HEARD (threshold {thr:.1f} dB)")
    check(not res["HOLD"]["ok"] and res["HOLD"]["passes"][0]["early"], "a response 0.7 step early is EARLY")
    check(res["DIVE"]["ok"], "a response 0.5 step in is HEARD")
    check(not res["RISE"]["ok"] and not res["RISE"]["passes"][0]["heard"], "no response is not heard")
    check(R.detect(base, ref, thr, dt, {"X": 5})["X"]["bad"] == 7, "the baseline itself hears nothing")
    # the listings and the driver
    p = subprocess.run([sys.executable, os.path.join(HERE, "seqtest.py"), "--list"], capture_output=True, text=True)
    check(p.returncode == 0 and "ctl " in p.stdout and "heavy:2" in p.stdout, "seqtest.py --list")
    p = subprocess.run([sys.executable, os.path.join(HERE, "soak", "qual_soak.py"), "--order", "1"], capture_output=True, text=True)
    check(p.returncode == 0 and json.loads(p.stdout)["order"], "qual_soak.py --order 1")
    p = subprocess.run(["node", "--check", os.path.join(HERE, "cdp_install.mjs")], capture_output=True, text=True)
    check(p.returncode == 0, "cdp_install.mjs parses")
    # (Round 31) the driver's verdict: only the page's own result ends an attempt ok; the room meter's refusal of the rehearsal (q4a2.log) is NOT ok
    src = open(os.path.join(HERE, "cdp_install.mjs")).read()
    line = next((l for l in src.splitlines() if l.startswith("const finishedText = ")), "")
    cases = {"Result: Firmware: installed | Pack: already current, left as it is | Module: installed": True, "Done": True, "結果: ファームウェア": True,
             "Room: 12 sectors; DUB TAPE 3, FX LAYER 2, WHEEL 4, SHAPES 6 take 15; -3 left. This pick (WAVSHP, FM) needs 9: 12 too many. Leave a model or a wave bank out. Install waits until the models fit.": False,
             "ENGINE DUB TAPE INSTALLED AT START 18: REMOVE IT FIRST": False, "": False}
    p = subprocess.run(["node", "-e", line + "\nconsole.log(JSON.stringify(" + json.dumps(list(cases)) + ".map(finishedText)))"], capture_output=True, text=True)
    check(bool(line) and p.returncode == 0 and json.loads(p.stdout) == list(cases.values()), "cdp_install.mjs: a page refusal (no Result: line) is not ok, the page's result is")
    # (the review) a Result line with a part that did not install is not ok; the parts are the error
    i0 = src.index("const resultProblems = "); body = src[i0:src.index("\n};\n", i0) + 3]
    rcases = {"Result: Firmware: installed | Pack: already current, left as it is | Module: installed | Module: already current, left as it is": 0,
              "Result: Firmware: installed | Pack: already current, left as it is | Module: installed | The modules were taken off and installed again in an order that fits.": 0,
              "Result: Firmware: installed | Pack: installed | Module: No place is free for the module.": 1,
              "Result: Firmware: installed | Pack: installed | Module: MACRO models needs 9 sectors in one run; the biggest run the unit's loader can use is 2. The unit has no place for it. Nothing was written": 1,
              "Result: Firmware: not chosen | Pack: not chosen | Module: this module is not for this firmware | Module: ENGINE DUB TAPE INSTALLED AT START 18: REMOVE IT FIRST": 2,
              "Result: Firmware: installed | Pack: installed | Module: installed | There was not enough room, so the modules this run had added were taken out again: the unit is as it was.": 1}
    p = subprocess.run(["node", "-e", body + "\nconsole.log(JSON.stringify(" + json.dumps(list(rcases)) + ".map((x) => resultProblems(x).length)))"], capture_output=True, text=True)
    check(p.returncode == 0 and json.loads(p.stdout) == list(rcases.values()), "cdp_install.mjs: a Result with a part that did not install is not ok, the parts named " + (p.stderr or p.stdout)[-200:])
    cdp_retry_checks()
    ticks_checks()
    soak_checks()
    swap_checks()
    round32_checks()
    gfix_checks()
    q23_checks()
    q2b_checks()
    remote_checks()
    watch_checks()
    shimmer_checks()
    rect_checks()
    print(f"\n{len(FAILS)} failed" if FAILS else "\nevery check passed")
    return 1 if FAILS else 0


def n5(v):
    return [(v >> (7 * j)) & 127 for j in range(5)]


def soak_checks():
    spec = importlib.util.spec_from_file_location("qual_soak", os.path.join(HERE, "soak", "qual_soak.py"))
    Q = importlib.util.module_from_spec(spec); spec.loader.exec_module(Q)
    check(Q.BASS == (48, 55, 60, 55) and sorted(Q.DRUMS[1]) == [0, 4, 8, 12] and sorted(Q.DRUMS[2]) == [2, 6, 10, 14] and 3 not in Q.DRUMS,
          "the soak's load: track 1 a note a step, the kick on the beats, the snare lane between them, track 4 resting")
    check(list(Q.DUB_LOAD)[-1] == "ECHO" and Q.DUB_LOAD["TIML"] == 46 and Q.DUB_LOAD["TIMR"] == 74, "the soak's DUB: taps 46 and 74, ECHO last")

    class U:
        """AUDIO_STATS: the worst halves given; [0, 7]: DUB's state (DUB FULL bits, governor firings, track 1's instance)"""
        def __init__(self, worst, dub_end):
            self.worst, self.dub_end, self.reads, self.echo = list(worst), dub_end, 0, False

        def stats(self, reset=False):
            if reset:
                return {}
            w = self.worst.pop(0)
            return {"worst_us": w, "late": 0}

        def req(self, cmd, args=(), timeout=3.0):
            assert cmd == 72 and list(args) == [0, 7]
            self.reads += 1
            full, fires, state, ready = (0, 0, 0, 0) if self.reads == 1 else self.dub_end
            return [7] + n5(full << 4) + n5(fires) + n5(state) + n5(ready) + n5(1) + n5(0) + n5(0) + n5(1)
    check(Q.pass_mark("BASE", True) is None and Q.pass_mark("FX", True) is True and Q.pass_mark("REV", False) is False
          and Q.LEVELS["BASE"]["module"] == 3 and Q.LEVELS["BASE"]["rtype"] == "ROOM" and "rehearsal only" in Q.BASE_NOTE,
          "the soak's --fx BASE: FX LAYER, ROOM, never a PASS_MARK; FX and REV as before")
    tl = lambda uses: [{"id": 1, "state": 7, "uses": 1}, {"id": 3, "state": 7, "uses": uses}]
    check(Q.latch_problem("FX", tl(1)) is None and "not 1" in Q.latch_problem("FX", tl(0)) and "none" in Q.latch_problem("FX", tl(0)[:1])
          and Q.latch_problem("BASE", tl(0)) is None and Q.latch_problem("REV", []) is None and "GLITCH" in Q.LATCH_STEPS,
          "the soak's FX level: `uses` 1 for id 3 required (at the start and at the end), BASE and REV not asked")
    src = open(os.path.join(HERE, "soak", "qual_soak.py")).read()
    check(src.index("lp = latch_problem(A.fx, tab)") < src.index("saved = g.save(bank=BANK)") and "not v.get(\"latch_at_end\") and" in src,
          "the soak's FX latch: refused before anything is saved or written; a latch lost by the end makes PASS_MARK false")

    # (Round 32) the latch through 135 FX_LATCH: a fake unit answering it (command 0, n 7) and FX_TABLE (command 0, n 5) with GLITCH's `uses`
    class LU:
        def __init__(self, rc=0, answer=True, uses_after=1, kill=0):
            self.rc, self.answer, self.uses_after, self.kill, self.sent, self.latch, self.latched = rc, answer, uses_after, kill, [], 0, 0

        def req(self, cmd, args=(), timeout=3.0):
            assert cmd == 0
            self.sent.append(tuple(args))
            if args[0] == 7:
                if not self.answer:
                    raise TimeoutError("no reply")
                if len(args) == 2 and self.rc == 0:
                    self.latch, self.latched = args[1], 0 if not args[1] else self.latched
                if len(args) == 4 and self.rc == 0:
                    self.latch, self.latched = args[1], self.latched | (1 << (args[2] - 1))
                return [7, self.rc, self.latch, self.latched & 127, self.latched >> 7, 4 if self.latched & 8 else 0, 1 if self.latched & 8 else 0, self.kill]
            assert list(args) == [5]
            row = lambda mid, uses: [mid, 0, 0, 0, 0, 1, 0, 0, 3 if mid == 3 else 1, 4 if mid == 3 else 1, 7, 0, 0, 2, 0, uses]
            return [5, 2] + row(1, 1) + row(3, self.uses_after if self.latched & 8 else 0)
    u = LU()
    r, tab = Q.latch_glitch(u, settle=0.5)
    check(u.sent[0] == (7, 1, 4, 1) and r["rc"] == 0 and r["latch"] == 1 and r["latched"] == 8 and Q.latch_problem("FX", tab) is None,
          "the soak's FX latch: 135 FX_LATCH sent as [7, 1, 4, 1] (LATCH on, GLITCH on), then FX_TABLE read: `uses` 1 for id 3")
    rel = Q.latch_release(u)
    check(u.sent[-1] == (7, 0) and rel["latch"] == 0 and rel["latched"] == 0, "the soak's FX latch released in the restore: [7, 0] (LATCH off, nothing latched)")
    for unit, want, what in ((LU(answer=False), "no reply to 135", "a unit that never answers 135 (a firmware before Round 32)"),
                             (LU(rc=2), "rc 2", "a unit that refuses GLITCH (rc 2: no FX LAYER module)")):
        try:
            Q.latch_glitch(unit, settle=0.2); refused = ""
        except SystemExit as e:
            refused = str(e)
        check(want in refused and "refusing to run" in refused, f"the soak's FX latch refuses to run: {what}")
    u = LU(uses_after=0)
    r, tab = Q.latch_glitch(u, settle=0.3)
    check(r["rc"] == 0 and Q.latch_problem("FX", tab) is not None, "the soak's FX latch: latched but `uses` 0 (GLITCH not playing from the module): the start's latch check still refuses")
    check(src.index('st["latched"] = True') < src.index("lr, tab = latch_glitch(u)") < src.index("lp = latch_problem(A.fx, tab)") < src.index("saved = g.save(bank=BANK)")
          and src.index("lr, tab = latch_glitch(u)") < src.index("pre = preflight(") and 'g.on_restore.append(("the soak\'s FX latch", unlatch))' in src
          and src.index('if A.fx == "FX":                                  # (Round 32)') > src.index("def body(u):"),
          "the soak's FX latch: after the backup (in the guarded body), before anything is saved and before the preflight; let go in the restore (on_restore)")
    p = subprocess.run([sys.executable, os.path.join(HERE, "soak", "qual_soak.py"), "--help"], capture_output=True, text=True)
    check(p.returncode == 0 and "BASE" in p.stdout, "qual_soak.py --fx takes BASE")
    check(Q.design_check({"worst_us": 1700}, {"worst_us": 2100}, {"running": True}, 1)[0] is False
          and Q.design_check({"worst_us": 1700}, {"worst_us": 2100}, {"running": True}, 0)[0] is True,
          "the soak's preflight: a governor firing during it is DESIGN INVALID even with DUB running at the end")
    gl = Q.governor_line()
    check(gl["DUBK_GOV_US"] == 450 and gl["FX_BACK_US"] == 2466 and Q.NODUB_MAX_US == 1900, f"the preflight's line from the firmware source: {gl}")
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "firmware", "src"))
        for f in ("dub_kern.h", "fx_insert.c", "core.h"):
            t = open(os.path.join(REPO, "firmware", "src", f)).read()
            open(os.path.join(d, "firmware", "src", f), "w").write(t.replace("#define DUBK_GOV_US 450u", "#define DUBK_GOV_US 500u"))
        try:
            Q.governor_line(d); refused = False
        except SystemExit as e:
            refused = "DESIGN INVALID" in str(e)
        check(refused, "the preflight refuses when DUBK_GOV_US is not the assumed 450")
        os.remove(os.path.join(d, "firmware", "src", "fx_insert.c"))
        try:
            Q.governor_line(d); refused = False
        except SystemExit as e:
            refused = "cannot be read" in str(e)
        check(refused, "the preflight refuses when the governor's source cannot be read")
    waits = []
    for worst, dub_end, want in (((1850, 2300), (0, 0, 2, 1), "DESIGN VALID"), ((1901, 2300), (0, 0, 2, 1), "DESIGN INVALID"),
                                 ((1700, 2100), (1, 1, 0, 0), "DESIGN INVALID"), ((1700, 2100), (0, 0, 2, 0), "DESIGN INVALID")):
        u = U(worst, dub_end)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            pre = Q.preflight(u, waits.append, 60.0, lambda: setattr(u, "echo", True))
        check(pre["preflight"] == want and u.echo and pre["nodub_worst_us"] == worst[0] and pre["dub_worst_us"] == worst[1]
              and "PREFLIGHT " + want in out.getvalue(), f"the soak's preflight: without DUB {worst[0]} us, DUB {dub_end}: {want} ({pre['why']})")
    check(waits == [60.0] * 8, "the preflight plays 60 s without DUB, then 60 s with it")


def swap_checks():
    sys.argv = ["hiss.py"]
    import hiss as H
    with tempfile.TemporaryDirectory() as d:
        for n in ("orangecat-reverb-0.16.0-fcdc364.ocm", "orangecat-fxlayer-0.16.0-fcdc364.ocm", "orangecat-reverb-0.16.0-43ced7a.ocm",
                  "orangecat-fxlayer-0.16.0-43ced7a.ocm", "orangecat-reverb-0.15.0.ocm"):
            open(os.path.join(d, n), "w").close()
        check(os.path.basename(H.ocm_for(d, "reverb", "v0.16.0-fcdc36")) == "orangecat-reverb-0.16.0-fcdc364.ocm", "--swap-fx: the reverb's file for v0.16.0-fcdc36")
        check(os.path.basename(H.ocm_for(d, "reverb", "v0.15.0")) == "orangecat-reverb-0.15.0.ocm", "--swap-fx: the file for a version without a hash")
        check(os.path.basename(H.ocm_for(d, "reverb", "ORANGE CAT v0.16.0-fcdc3")) == "orangecat-reverb-0.16.0-fcdc364.ocm",
              "--swap-fx: the unit's INFO string as it comes (Round 31: 'ORANGE CAT v0.16.0-fcdc3', the rehearsal's refusal)")
        for v, kind in (("v0.16.0-abcdef", "reverb"), ("v0.15.0", "fxlayer"), ("v0.16.0-fcd", "reverb")):
            try:
                H.ocm_for(d, kind, v); refused = False
            except SystemExit as e:
                refused = "refusing" in str(e)
            check(refused, f"--swap-fx refuses without the {kind} file for {v}")
        open(os.path.join(d, "orangecat-reverb-0.16.0-fcdc3641.ocm"), "w").close()
        try:
            H.ocm_for(d, "reverb", "v0.16.0-fcdc36"); refused = False
        except SystemExit as e:
            refused = "several" in str(e)
        check(refused, "--swap-fx refuses when two files match")
        os.remove(os.path.join(d, "orangecat-reverb-0.16.0-fcdc3641.ocm"))

        class FU:
            """FX_TABLE and FX_REMOVE over a table of modules; `fail` names a step to refuse"""
            def __init__(self, mods, log):
                self.mods, self.log = mods, log
                self.fail = set()
                self.closed = False

            def info(self):
                return {"version": "v0.16.0-fcdc36"}

            def close(self):
                self.closed = True

            def req(self, cmd, args=(), timeout=3.0):
                assert cmd == 0
                if list(args) == [5]:
                    out = [5, len(self.mods)]
                    for x in self.mods:
                        out += n5(x["id"]) + [0, 16, 0, x["kind"], 1, 7, 0, x["start"], x["sectors"], 0, x.get("uses", 0)]
                    return out
                if args[0] == 4:
                    mid = sum(args[1 + j] << (7 * j) for j in range(5))
                    self.log.append(("remove", mid))
                    if ("remove", mid) in self.fail:
                        return [4, 2, 0, 0, 0]
                    self.mods = [x for x in self.mods if x["id"] != mid]
                    if ("lost", mid) in self.fail:
                        raise TimeoutError("the reply to FX_REMOVE lost (the module erased)")
                    return [4, 0, 0, 0, 0]
                raise TimeoutError

        DEFAULT = [{"id": 3, "kind": 3, "start": 2, "sectors": 2}, {"id": 0x4D08, "kind": 4, "start": 17, "sectors": 9}, {"id": 1, "kind": 1, "start": 18, "sectors": 3}]

        def setup(fail=(), mods=None, land=None):
            log = []

            class G:
                pass
            g = G()
            g.u = FU([dict(x) for x in (mods or DEFAULT)], log)
            g.u.fail = set(fail)
            g.opens = 0

            def gopen():
                g.opens += 1
                nu = FU(g.mods_carry, log); nu.fail = g.u_fail; g.u = nu
            g.open = gopen

            def install(path):
                assert g.u is None, "the editor link is closed while oc_install.mjs has the unit"
                b = os.path.basename(path)
                log.append(("install", b))
                if ("install", b.split("-")[1]) in fail:
                    raise RuntimeError("oc_install.mjs fx exited 1")
                if "reverb" in b:
                    g.mods_carry.append({"id": 2, "kind": 2, "start": 2, "sectors": 1})
                else:
                    g.mods_carry.append({"id": 3, "kind": 3, "start": (land or 2), "sectors": 2})
            g.mods_carry, g.u_fail = None, set(fail)
            say = []
            sw = H.FxSwap(g, d, say.append, install=install, pause=lambda s: None)
            orig = sw.install

            def inst(path):                              # (the fake unit's table carried over to the link FxSwap opens after the install)
                g.mods_carry = g.u.mods
                return orig(path)
            sw.install = inst
            return g, sw, log, say
        g, sw, log, say = setup()
        quiet = []
        sw.out(); sw.back(lambda: quiet.append(1))
        check(log == [("remove", 3), ("install", "orangecat-reverb-0.16.0-fcdc364.ocm"), ("remove", 2), ("install", "orangecat-fxlayer-0.16.0-fcdc364.ocm")]
              and quiet == [1] and sw.back_done and g.opens == 2 and H.fx_key(H.UG.fx_table(g.u)) == H.fx_key(sw.tab0),
              f"--swap-fx: FX_REMOVE 3, the reverb installed, the sends quiet, FX_REMOVE 2, the FX layer installed, the table as before: {log}")
        for fail, want_log, want_back in (({("install", "reverb")}, [("remove", 3), ("install", "orangecat-reverb-0.16.0-fcdc364.ocm"), ("install", "orangecat-fxlayer-0.16.0-fcdc364.ocm")], True),
                                          ({("remove", 3)}, [("remove", 3)], True),
                                          ({("lost", 3)}, [("remove", 3), ("install", "orangecat-fxlayer-0.16.0-fcdc364.ocm")], True)):
            g, sw, log, say = setup(fail)
            try:
                sw.out(); failed = False
            except (RuntimeError, TimeoutError):
                failed = True
            sw.back(lambda: None)
            check(failed and log == want_log and sw.back_done == want_back and any("SWAP FAILED" in x and "Install with its default ticks" in x for x in say),
                  f"--swap-fx: {sorted(fail)} fails: stops, says what is left and the way back; the way back reads the table and writes only what is missing: {log}")
        g, sw, log, say = setup({("install", "fxlayer")})
        sw.out()
        try:
            sw.back(lambda: None); failed = False
        except RuntimeError:
            failed = True
        check(failed and not sw.back_done and any("SWAP FAILED" in x and "FX LAYER" not in x.split("now:")[1].split("; before")[0] for x in say),
              "--swap-fx: the FX layer's install fails: stops, the table now (no FX LAYER) and the way back printed")
        n = len(log); sw.back(lambda: None)
        check(len(log) == n and not sw.back_done, "--swap-fx: a way back that failed is not tried again")
        g, sw, log, say = setup(land=5)
        sw.out()
        try:
            sw.back(lambda: None); failed = False
        except RuntimeError:
            failed = True
        check(failed and not sw.back_done, "--swap-fx: the FX layer back at another start is not 'as before'")
        for mods, what in (([{"id": 1, "kind": 1, "start": 18, "sectors": 3}], "no FX LAYER"),
                           (DEFAULT + [{"id": 2, "kind": 2, "start": 3, "sectors": 1}], "REVERB MODES already in")):
            try:
                setup(mods=mods); refused = False
            except SystemExit as e:
                refused = "refusing" in str(e)
            check(refused, f"--swap-fx refuses with {what}")
        g, sw, log, say = setup(mods=[dict(DEFAULT[0], uses=1)] + DEFAULT[1:])
        try:
            sw.out(); failed = False
        except RuntimeError:
            failed = True
        check(failed and log == [] and not sw.out_done, "--swap-fx: an FX layer in use is not removed")


def attempt(what, fn):
    """one Round 32 check: an exception (on e26960bc the functions do not exist) is a failure, not a crash"""
    try:
        ok = fn()
    except BaseException as e:                           # noqa: BLE001
        ok = False
        what += f" (raised {e!r:.120})"
    check(bool(ok), what)


PAGE_PLAN = [{"name": "MACRO models", "start": 16, "kept": False}, {"name": "WHEEL", "start": 17, "kept": False}, {"name": "SHAPES", "start": 1, "kept": True},
             {"name": "FX LAYER", "start": 2, "kept": True}, {"name": "DUB TAPE", "start": 18, "kept": True}]


def round32_checks():
    """(Round 32, BUILD.md 7.37) the blocking review items, on fakes: each fails on e26960bc"""
    import argparse as AP
    spec = importlib.util.spec_from_file_location("qual_soak_r32", os.path.join(HERE, "soak", "qual_soak.py"))
    Q = importlib.util.module_from_spec(spec); spec.loader.exec_module(Q)
    # ---- Q1
    attempt("Q1: -180 dB returns do not pass the return rule; a flat -40 does; a 6 dB fall does not (BUILD.md 7.37, November 24)",
            lambda: not Q.return_rule([-180.0] * 13, [k / 6 for k in range(13)])["ok"] and Q.return_rule([-40.0] * 13, [k / 6 for k in range(13)])["ok"]
            and not Q.return_rule([-40.0] * 7 + [-46.0] * 6, [k / 6 for k in range(13)])["ok"])
    ns = lambda **k: AP.Namespace(**{"clock": "int", "din_row": False, "preflight_only": False, **k})
    attempt("Q1: --clock ext without --din-row is refused; with it, or internal, accepted",
            lambda: Q.args_problem(ns(clock="ext")) and Q.args_problem(ns(clock="ext", din_row=True)) is None and Q.args_problem(ns()) is None)
    v = {"late_halves": 0, "dac_silences": 0, "dub_running_at_end": True, "uses_1_every_row": True, "return_rule_ok": True, "return_first_db": -40,
         "return_last_db": -41, "all_clocks_received": True, "row_errors": 0}
    good = dict(end={"answering_at_end": "v"}, clock="int", restore={"verify": "ok"}, left=[], identical=True)
    attempt("Q1: an interval row that raised an error fails the pass mark (and a clean run passes)",
            lambda: Q.soak_problems(v, **good) == [] and any("error" in w for w in Q.soak_problems({**v, "row_errors": 1}, **good)))
    attempt("Q1: the start check: a DUB instance left running refuses, the FX layer's latch is the level's",
            lambda: Q.start_problem([{"id": 1, "uses": 1}]) and Q.start_problem([{"id": 1, "uses": 0}, {"id": 3, "uses": 1}]) is None)
    r = [21, 18, 0, 3, 40] + [0] * 16 + [7, 0, 14, 0, 0, 0] * 21 + [127] + [21] + list(range(58, 79)) + [1] + [21] + [0] * 210 + n5(0x8A000) + n5(0x12345678) + n5(0x0BADF00D) + [1]

    class IU:
        def info(self): return {"version": "ORANGE CAT v0.16.0-e2696"}
        def req(self, cmd, args=(), timeout=3.0):
            assert cmd == 120
            return r
    attempt("Q1: the image's identity from MOD_INFO's image block (length, body CRC, the rest's CRC) with INFO's version",
            lambda: UG.parse_image(r) == {"len": 0x8A000, "crc": 0x12345678, "rest": 0x0BADF00D} and UG.image_identity(IU())["id"].endswith("crc 12345678 rest 0badf00d")
            and UG.parse_image(r[:-16]) is None)
    # ---- Q2
    import seqtest as S
    attempt("Q2: seqtest's defaults are the qualification's: SEED 20261115, REPS 2", lambda: S.SEED == 20261115 and S.REPS == 2)
    row = {"name": "r00", "cell": "heavy:1", "expected": 512, "matched": 512, "missed": [], "voices_after_release": {"sounding": 0, "gated": 0}, "dub_cell": True, "dub_evicted": False,
           "late": 0, "late_allowed": 0}
    attempt("Q2: a hung note fails a row; DUB evicted fails no cell (the owner's decision of November 21: recorded)",
            lambda: S.row_ok(row)[0] and not S.row_ok({**row, "voices_after_release": {"sounding": 1, "gated": 0}})[0]
            and S.row_ok({**row, "dub_evicted": True})[0] and S.row_ok({**row, "dub_cell": False, "dub_evicted": True})[0])
    attempt("Q2: DUB evicted read from the governor's firings and DUB FULL",
            lambda: S.dub_evicted({"gov": 2}, [(1.0, 2, 3, 0)], {"gov": 3, "full": 0}) and S.dub_evicted({"gov": 2}, [(1.0, 2, 2, 0x10)], {"gov": 2, "full": 0}) and not S.dub_evicted({"gov": 2}, [(1.0, 2, 2, 0)], {"gov": 2, "full": 0}))
    attempt("Q2 (review): an unanswered DUB state read is not judgeable, and fails a DUB cell, never 'not evicted'",
            lambda: S.dub_evicted({"gov": 2}, [], None) is None and S.dub_evicted(None, [], {"gov": 2, "full": 0}) is None
            and not S.row_ok({**row, "dub_evicted": None})[0])
    attempt("Q2: the per-cell total judged: 512 of 512 passes, 511 of 512 fails",
            lambda: S.cell_totals([{**row, "ok": True}, {**row, "name": "r01", "ok": True}])["heavy:1"]["total"] == "1024 of 1024"
            and not S.cell_totals([{**row, "ok": True, "matched": 511}])["heavy:1"]["ok"])
    attempt("Q2: a cell the image cannot run (no v8 bytes) is refused, not skipped",
            lambda: S.refused_cells([("feel",), ("light", "1")], False) == ["feel"] and S.refused_cells([("feel",)], True) == [])
    sys.argv = ["rectest.py"]
    import rectest as R
    attempt("Q2: rectest: rec passes only with every onset and no hung note; ctl only on PASS",
            lambda: R.rec_ctl_pass("rec", [{"ok": True, "play": {"matched": 16, "expected": 16}}], None)
            and not R.rec_ctl_pass("rec", [{"ok": False, "hung": True, "play": {"matched": 16, "expected": 16}}], None)
            and not R.rec_ctl_pass("rec", [], None) and R.rec_ctl_pass("ctl", [], "PASS") and not R.rec_ctl_pass("ctl", [], "INCOMPLETE (x)"))
    # ---- Q3
    sys.argv = ["hiss.py"]
    import hiss as H

    # (the Round 32 cost rule's checks are replaced by q23_checks: the owner's decision of November 21, the absolute floor)
    def hr(rev, dub, vel, f): return {"rev": rev, "dub": dub, "vel": vel, "usb": {"steady": {"floor_db": f}}}
    attempt("Q3: a digital-zero USB capture in a case with a note is not judgeable (fails)",
            lambda: not H.hiss_verdict([hr("off", "off", 30, -180.0), hr("room", "off", 30, -180.0)], 0.2)["pass"])
    # ---- Q4
    import q4_install as Q4
    attempt("Q4: the plan: (a then d), b, c each twice by random.Random(20261117), d right after its a",
            lambda: (lambda o: len(o) == 8 and sorted(o) == sorted("aabbccdd") and all(o[i + 1] == "d" for i, c in enumerate(o) if c == "a")
                     and all(o[i - 1] == "a" for i, c in enumerate(o) if c == "d") and o == Q4.plan_order())(Q4.plan_order()))
    with tempfile.TemporaryDirectory() as d:
        Q4.A = AP.Namespace(out=d, label="T", case="d", expect=None, layout=None, yes=True, confirm=None, url="x", nightly_build="b")
        def no_expect():
            try:
                Q4.run_case(); return False
            except SystemExit as e:
                return "--expect" in str(e)
        attempt("Q4: a Nightly case without --expect is refused before anything", no_expect)
        f1, f2 = os.path.join(d, "b1.json"), os.path.join(d, "b2.json")
        json.dump({"objects": [{"id": 0, "size": 1, "crc": 1}, {"id": 3, "size": 4, "crc": 9, "data": "AAAA"}, {"id": 5, "size": 4, "crc": 7, "data": "BBBB"}]}, open(f1, "w"))
        json.dump({"objects": [{"id": 0, "size": 2, "crc": 2}, {"id": 3, "size": 4, "crc": 9, "data": "AAAA"}, {"id": 5, "size": 4, "crc": 7, "data": "BBBC"}, {"id": 8, "size": 1, "crc": 1}]}, open(f2, "w"))
        attempt("Q4: case a's objects: only those present before compared byte for byte, a new one listed, not a difference",
                lambda: (lambda c: list(c["differing"]) == [5] and c["new"] == [8] and not c["kept"])(Q4.compare_objects(f1, f2)))
        Q4.state = lambda tag: {"tag": tag}
    probe = {"mod": {"starts": [{"state": 0, "engine": 0}] + [{"state": 7, "engine": 14}] + [{"state": 0, "engine": 0}] * 3 + [{"state": 7, "engine": 7}] + [{"state": 0, "engine": 0}] * 15},
             "fx": {"effects": [{"id": 3, "state": 7, "start": 2}, {"id": 0x4D08, "state": 7, "start": 17}, {"id": 1, "state": 7, "start": 18}]}}
    attempt("Q4: every module of the layout registered at its start; one elsewhere fails",
            lambda: Q4.judge_layout(probe, Q4.layout_of("SHAPES=1,FX LAYER=2,WHEEL=5,MACRO MODELS=17,DUB TAPE=18"))[0]
            and not Q4.judge_layout({**probe, "fx": {"effects": [{"id": 3, "state": 7, "start": 3}]}}, Q4.layout_of("SHAPES=1,FX LAYER=2,WHEEL=5,MACRO MODELS=17,DUB TAPE=18"))[0])
    attempt("Q4: the starts judged are the page's own plan (after the 0.15.0 upgrade: models 16, WHEEL 17), not a fixed layout",
            lambda: (lambda lay: lay == {"SHAPES": 1, "FX LAYER": 2, "MACRO MODELS": 16, "WHEEL": 17, "DUB TAPE": 18}
                     and Q4.judge_layout({"mod": {"starts": [{"state": 0, "engine": 0}, {"state": 7, "engine": 14}] + [{"state": 0, "engine": 0}] * 15 + [{"state": 7, "engine": 7}] + [{"state": 0, "engine": 0}] * 3},
                                          "fx": {"effects": [{"id": 3, "state": 7, "start": 2}, {"id": 0x4D08, "state": 7, "start": 16}, {"id": 1, "state": 7, "start": 18}]}}, lay)[0]
                     and Q4.plan_layout(None) is None)(Q4.plan_layout(PAGE_PLAN)))
    src = open(os.path.join(HERE, "cdp_install.mjs")).read()
    line = next((l for l in src.splitlines() if l.startswith("const planOf = ")), "")
    p = subprocess.run(["node", "-e", line + "\nconsole.log(JSON.stringify([planOf(" + json.dumps(["write 1", "plan: MACRO models at start 16, WHEEL at start 17 | kept: SHAPES at start 1, FX LAYER at start 2, DUB TAPE at start 18", "Result: x"]) + "), planOf([\"Done\"])]))"],
                       capture_output=True, text=True)
    attempt("Q4: cdp_install.mjs reads the page's plan line into its JSON (written and kept modules with their starts; none: null)",
            lambda: bool(line) and json.loads(p.stdout) == [PAGE_PLAN, None])
    attempt("Q4: a wipe's result checked empty (a start left, or an effect module, fails)",
            lambda: Q4.modules_left([{"state": 0}] * 21, {"fx": {"effects": []}}) == [] and Q4.modules_left([{"state": 0}, {"state": 7}], None)
            and Q4.modules_left(None, None))
    pb = {0: {"tracks": [{"engine": 8, "preset": 1, "level": 0, "mute": 0, "steps": [[1, 2, 3]]}], "bpm": 120}}
    attempt("Q4: a project's read-back compared (a step over the bytes both firmwares send)",
            lambda: Q4.compare_projects(pb, {0: {"tracks": [{"engine": 8, "preset": 1, "level": 0, "mute": 0, "steps": [[1, 2, 3, 0, 0]]}], "bpm": 120}}) == []
            and Q4.compare_projects(pb, {0: {"tracks": [{"engine": 8, "preset": 2, "level": 0, "mute": 0, "steps": [[1, 2, 3]]}], "bpm": 120}}))


def gfix_checks():
    """(Round 32, the review of r32-int 1f798a0d) each fails there"""
    import argparse as AP
    spec = importlib.util.spec_from_file_location("qual_soak_gfix", os.path.join(HERE, "soak", "qual_soak.py"))
    Q = importlib.util.module_from_spec(spec); spec.loader.exec_module(Q)

    class LU:
        """135 FX_LATCH and FX_TABLE: the latch and GLITCH's `uses` follow the requests"""
        def __init__(self):
            self.latch, self.latched, self.sent = 0, 0, []
        def info(self): return {"version": "FAKE"}
        def close(self): pass
        def req(self, cmd, args=(), timeout=3.0):
            assert cmd == 0
            a = list(args)
            if a == [5]:
                return [5, 1] + n5(3) + [0, 16, 0, 3, 4, 7, 0, 2, 2, 0, 1 if self.latched else 0]
            if a[0] == 7:
                self.sent.append(a)
                if len(a) == 2: self.latch, self.latched = a[1], 0 if not a[1] else self.latched
                if len(a) == 4: self.latch, self.latched = 1, (self.latched | (1 << (a[2] - 1))) if a[3] else 0
                return [7, 0, self.latch, self.latched & 127, self.latched >> 7, 0, 1 if self.latched else 0, 0]
            raise TimeoutError
    for refusal in ("latch_problem", "start_problem", "an exception in image_identity"):
        g = UG.Guard("selfcheck", tempfile.mkdtemp(), "T", backup=False)
        u = LU()
        g.preflight = lambda g=g, u=u: setattr(g, "u", u)
        st, logs = {"latched": False}, []

        def body(_u, st=st, u=u, refusal=refusal):
            st["latched"] = True
            Q.latch_glitch(u, settle=0.0)
            raise SystemExit(f"refusing to run: {refusal}") if refusal != "an exception in image_identity" else RuntimeError(refusal)

        def go(g=g, st=st, logs=logs, body=body):
            Q.arm_latch_release(g, st, logs.append)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    UG.run_guarded(g, body)
            except BaseException:
                pass
            return u.sent[-1] == [7, 0] and u.latch == 0 and not u.latched and not st["latched"] and logs and logs[-1]["read_back_ok"] and not g.done
        attempt(f"gfix: GLITCH latched, then a refusal before the save ({refusal}): the latch is let go and read back (latch 0, uses 0)", go)
    attempt("gfix: BASE and REV start only with the FX latch off (135 read) and FX LAYER `uses` 0; FX sets its own",
            lambda: Q.start_problem([], "BASE", {"latch": 1, "latched": 8}) and Q.start_problem([{"id": 3, "uses": 1}], "REV", {"latch": 0, "latched": 0})
            and Q.start_problem([], "REV", None) and Q.start_problem([], "BASE", {"latch": 0, "latched": 0}) is None and Q.start_problem([{"id": 3, "uses": 1}], "FX", None) is None)
    attempt("gfix: --din-row with no DIN port refuses the external run (an internal one goes on)",
            lambda: Q.din_refusal("ext", None) and Q.din_refusal("int", None) is None and Q.din_refusal("ext", "AUDIO4c DIN") is None)
    import fm1hw as F
    import seqtest as S

    class TU:
        def req(self, *a, **k): raise TimeoutError("lost")
    row = {"name": "r00", "cell": "light:0", "expected": 64, "matched": 64, "missed": [], "voices_after_release": None, "dub_cell": False, "dub_evicted": False, "late": 0}
    attempt("gfix: the voices not answered are not judgeable (strict: None), and the run fails",
            lambda: F.Unit.voices(TU(), strict=True) is None and F.Unit.voices(TU())["sounding"] == 0 and not S.row_ok(row)[0] and S.hung(None))
    attempt("gfix: a DUB eviction is recorded in a cell without DUB (flagged, not failed)",
            lambda: S.dub_fields({"gov": 1}, [], {"gov": 2, "full": 0}, 0) == {"dub_evicted": True, "dub_cell": False}
            and S.row_ok({**row, "voices_after_release": {"sounding": 0, "gated": 0}, "dub_evicted": True})[0])
    js = ("import('./web/fm1oc.js').then((m) => console.log(JSON.stringify([m.planLine({how: 'rearrange', plan: {steps: [{mod: {name: 'WHEEL'}, start: 17}]}, "
          "mods: [{name: 'WHEEL', engine: 7, current: true}], st: {starts: [{state: 7, kind: 0, engine: 7}]}}), m.planLine({how: 'asis', plan: {steps: []}, "
          "mods: [{name: 'WHEEL', engine: 7, current: true}], st: {starts: [{state: 7, kind: 0, engine: 7}]}})])))")
    p = subprocess.run(["node", "-e", js], cwd=REPO, capture_output=True, text=True)
    attempt("gfix: planLine lists kept modules only as the unit stands (asis), not in a rearrange",
            lambda: json.loads(p.stdout) == ["plan: WHEEL at start 17", "plan: nothing to write | kept: WHEEL at start 0"])
    import q4_install as Q4

    def twice():
        try:
            Q4.plan_layout([{"name": "WHEEL", "start": 17, "kept": False}, {"name": "WHEEL", "start": 5, "kept": True}]); return False
        except SystemExit as e:
            return "more than once" in str(e)
    attempt("gfix: a plan that names a module twice is refused (no silent winner)", twice)


def dub_reply(st, rdy, full=0, gov=0):
    """AUDIO_STATS [0, 7] as the firmware sends it: full, gov, then instance 1's st rdy have R hold run, 5 bytes of 7 bits each"""
    return [0] + n5(full) + n5(gov) + n5(st) + n5(rdy) + n5(4) + n5(0) + n5(0) + n5(1 if st == 2 else 0)


class DubUnit:
    """answers only AUDIO_STATS [0, 7]: DUB out (st 0, DUB FULL 16) for `out_polls` reads, then running with its memory; out_polls None: never
    back; lost: no reply at all"""
    def __init__(self, out_polls, lost=False):
        self.out_polls, self.lost, self.reads = out_polls, lost, 0
    def req(self, cmd, args=(), timeout=3.0):
        assert cmd == 72 and list(args) == [0, 7], (cmd, args)
        self.reads += 1
        if self.lost: raise TimeoutError("lost")
        back = self.out_polls is not None and self.reads > self.out_polls
        return dub_reply(2, 1) if back else dub_reply(0, 0, full=16)


def q23_checks():
    """(BUILD.md 7.37, the owner's decisions of November 21, branch r32-q23) each fails on r32-gtools 0c86c900"""
    import seqtest as S
    row = {"name": "r03", "cell": "heavy:1", "expected": 256, "matched": 256, "missed": [], "voices_after_release": {"sounding": 0, "gated": 0},
           "dub_cell": True, "dub_evicted": False, "late": 0, "late_allowed": 0}
    attempt("q23 Q2: DUB evicted in a DUB cell is recorded, not a fail (Round 14's written limit)",
            lambda: S.row_ok({**row, "dub_evicted": True})[0] and S.cell_totals([{**row, "dub_evicted": True, "ok": True}])["heavy:1"]["dub_evicted_runs"] == 1)
    order = [("warm", ("heavy", "2")), ("r00", ("heavy", "2")), ("r01", ("light", "2")), ("r02", ("heavy", "1")), ("r03", ("heavy", "1")),
             ("r04", ("heavy", "0")), ("r05", ("heavy", "2")), ("r06", ("light", "0"))]
    attempt("q23 Q2: late halves allowed (3) only in the first run of a heavy DUB cell after the mix changed (the warm-up counts), 0 elsewhere",
            lambda: [S.late_allowance(order, i) for i in range(len(order))] == [3, 0, 0, 3, 0, 0, 3, 0] and S.LATE_LIMIT == 3)
    attempt("q23 Q2: late halves judged: 3 within the allowance pass, 4 fail; 1 in a run with no allowance fails; unread late fails",
            lambda: S.row_ok({**row, "late": 3, "late_allowed": 3})[0] and not S.row_ok({**row, "late": 4, "late_allowed": 3})[0]
            and not S.row_ok({**row, "late": 1})[0] and not S.row_ok({**row, "cell": "light:2", "late": 1})[0] and not S.row_ok({**row, "late": None})[0])
    attempt("q23 Q2: the onsets total and the hung note stay the mark with late halves allowed",
            lambda: not S.row_ok({**row, "late": 2, "late_allowed": 3, "missed": [{"ps": 0}], "matched": 255})[0]
            and not S.row_ok({**row, "late": 2, "late_allowed": 3, "voices_after_release": {"sounding": 1, "gated": 0}})[0])
    clk = {"t": 0.0}

    def fake_clock(): return clk["t"]
    def fake_sleep(s): clk["t"] += s

    def r24():
        clk["t"] = 0.0
        w = S.wait_dub_ready(DubUnit(out_polls=18), 60.0, 1.0, fake_clock, fake_sleep)
        return w["ready"] and w["waited_s"] == 18.0 and w["first"]["full"] == 16 and w["first"]["i1"]["st"] == 0
    attempt("q23 Q2 carry-over: DUB out at the cell's start (full 16, st 0, as light:2's r24), back 18 s later: the wait ends ready at 18 s", r24)

    def never():
        clk["t"] = 0.0
        w = S.wait_dub_ready(DubUnit(out_polls=None), 60.0, 1.0, fake_clock, fake_sleep)
        clk["t"] = 0.0
        lost = S.wait_dub_ready(DubUnit(out_polls=0, lost=True), 60.0, 1.0, fake_clock, fake_sleep)
        return not w["ready"] and w["waited_s"] == 60.0 and w["polls"] == 61 and not lost["ready"]
    attempt("q23 Q2 carry-over: DUB never back (or no reply): the wait gives up at 60 s, not ready", never)
    attempt("q23 Q2 carry-over: st 2 without rdy, or with DUB FULL, is not ready",
            lambda: not S.dub_ready({"full": 0, "i1": {"st": 2, "rdy": 0}}) and not S.dub_ready({"full": 16, "i1": {"st": 2, "rdy": 1}})
            and S.dub_ready({"full": 0, "i1": {"st": 2, "rdy": 1}}) and not S.dub_ready(None))

    class NoCapture:
        class Recorder:
            def __init__(self, *a, **k): raise AssertionError("a capture started for a refused cell")

    def refused():
        saved = (S.program_load, S.time, S.capture, S.DUB_WAIT_S, S.PASSES)
        try:
            S.PASSES = 16
            S.program_load = lambda u, kind, dub: ([{"req": True}] * 128, {})
            S.time = types.SimpleNamespace(sleep=lambda s: None, monotonic=time.monotonic)
            S.capture = NoCapture
            S.DUB_WAIT_S = 0.0                           # (the bound reached at once: the 60 s wait is checked above on a fake clock)
            u = DubUnit(out_polls=None)
            r = S.run(u, "r24", ("light", "2"))
            tot = S.cell_totals([r])["light:2"]
            return (not r["ok"] and r.get("refused") and "not judgeable" in r["why"][0] and r["dub_wait"]["ready"] is False
                    and not tot["ok"] and tot["total"] == "0 of 128" and u.reads >= 1)
        finally:
            S.program_load, S.time, S.capture, S.DUB_WAIT_S, S.PASSES = saved
    attempt("q23 Q2 carry-over: a DUB cell whose DUB is not back is refused before any capture: not judgeable, the cell fails", refused)
    out_ = {"full": 16, "i1": {"st": 0, "rdy": 0}}; in_ = {"full": 0, "i1": {"st": 2, "rdy": 1}}
    attempt("q23 review: a heavy DUB run whose DUB the wait brought back gets the allowance (3) even after the same cell; DUB running throughout, "
            "a light cell or a refused wait: 0",
            lambda: S.waited_allowance(("heavy", "1"), {"ready": True, "first": out_}) == 3 and S.waited_allowance(("heavy", "1"), {"ready": True, "first": in_}) == 0
            and S.waited_allowance(("light", "2"), {"ready": True, "first": out_}) == 0 and S.waited_allowance(("heavy", "2"), {"ready": False, "first": out_}) == 0
            and S.waited_allowance(("heavy", "0"), None) == 0)
    src_ = open(os.path.join(HERE, "seqtest.py")).read()
    attempt("q23 review: seqtest.run raises the order's allowance by waited_allowance after the wait, before the captures",
            lambda: src_.index("wait = wait_dub_ready(u)") < src_.index("late_allow = max(late_allow, waited_allowance(cell, wait))") < src_.index('capture.Recorder(f"{OUT}/{LABEL}-{name}-a4c.wav"'))
    sys.argv = ["hiss.py"]
    import hiss as H

    def hr(rev, dub, vel, f): return {"rev": rev, "dub": dub, "vel": vel, "usb": {"steady": {"floor_db": f}}}
    def case(v, k): return v["cases"][k]
    attempt("q23 review: digital zero per replicate: USB [-180, -85, -85] is not judgeable on USB (not a -116.7 floor), judged on the AUDIO4c",
            lambda: (lambda v: "not judgeable on USB" in case(v, "room:off:30")["why"] and not v["pass"])(
                H.hiss_verdict([hr("room", "off", 30, -180.0), hr("room", "off", 30, -85.0), hr("room", "off", 30, -85.0)]))
            and (lambda v: case(v, "room:off:30")["source"] == "a4c" and case(v, "room:off:30")["floor_db"] == -81.0 and v["pass"])(
                H.hiss_verdict([{"rev": "room", "dub": "off", "vel": 30, "usb": {"steady": {"floor_db": f}}, "a4c": {"steady": {"floor_db": -81.0}}} for f in (-180.0, -85.0, -85.0)]))
            and not H.hiss_verdict([{"rev": "room", "dub": "off", "vel": 30, "usb": {"steady": {"floor_db": -180.0}}, "a4c": {"steady": {"floor_db": f}}} for f in (-180.0, -82.0, -82.0)])["pass"])
    def hb(rev, dub, vel, u, a): return {"rev": rev, "dub": dub, "vel": vel, "usb": {"steady": {"floor_db": u}}, "a4c": {"steady": {"floor_db": a}}}
    attempt("q23 Q3: Round 32's bench (USB digital zero, -180): not judgeable on USB, said so; judged on the AUDIO4c: room:off:100 -91.04 passes "
            "against S's AUDIO4c -80.15, off:spring:100 -83.09 against -79.75 (no off row needed)",
            lambda: (lambda v: v["pass"] and case(v, "room:off:100")["source"] == "a4c" and case(v, "room:off:100")["figure_db"] == -80.15
                     and "not judgeable on USB" in case(v, "room:off:100")["note"] and case(v, "off:spring:100")["figure_db"] == -79.75
                     and case(v, "off:spring:100")["floor_db"] == -83.09 and case(v, "off:spring:100")["new"])(
                H.hiss_verdict([hb("room", "off", 100, -180.0, -91.04)] * 3 + [hb("off", "spring", 100, -180.0, -83.09)] * 3)))
    attempt("q23 Q3: a live USB capture is the one judged (7.21's source), the AUDIO4c only recorded; the AUDIO4c figure holds on the fallback",
            lambda: (lambda v: v["pass"] and case(v, "room:off:30")["source"] == "usb" and case(v, "room:off:30")["a4c_floor_db"] == -60.0)(
                H.hiss_verdict([hb("room", "off", 30, -85.0, -60.0)]))
            and not H.hiss_verdict([hb("room", "off", 30, -85.0, -60.0), hb("room", "off", 30, -84.0, -60.0)])["pass"]
            and not H.hiss_verdict([hb("room", "off", 30, -180.0, -80.7)])["pass"] and H.hiss_verdict([hb("room", "off", 30, -180.0, -80.77)])["pass"])
    attempt("q23 Q3: both captures unusable (USB digital zero, AUDIO4c none or digital zero): not judgeable, fails",
            lambda: not H.hiss_verdict([hb("room", "off", 100, -180.0, None)])["pass"] and not H.hiss_verdict([hb("room", "off", 100, -180.0, -180.0)])["pass"])
    attempt("q23 Q3: absolute, no margin: room:off:30 -84.6 fails against -84.7 (-84.7 itself passes); off:off:100 -81.0 fails against -81.1",
            lambda: not H.hiss_verdict([hr("room", "off", 30, -84.6)], 5.0)["pass"] and H.hiss_verdict([hr("room", "off", 30, -84.7)])["pass"]
            and not H.hiss_verdict([hr("off", "off", 100, -81.0)])["pass"])
    attempt("q23 Q3: a loud session off does not excuse a case (no cost): off:off:30 -85 and room:off:30 -84 both fail",
            lambda: (lambda v: not v["pass"] and not case(v, "room:off:30")["ok"] and not case(v, "off:off:30")["ok"])(
                H.hiss_verdict([hr("off", "off", 30, -85.0), hr("room", "off", 30, -84.0)])))
    attempt("q23 Q3: SHIMMER and DUB's SPRING against the velocity's highest S case (SPRING's: -80.5 at 30, -79.7 at 100)",
            lambda: H.hiss_verdict([hr("shimr", "off", 30, -80.5), hr("off", "spring", 30, -81.0)])["pass"] and not H.hiss_verdict([hr("shimr", "off", 30, -80.4)])["pass"]
            and not H.hiss_verdict([hr("shimr", "off", 100, -79.6)])["pass"] and H.hiss_verdict([hr("shimr", "off", 100, -79.7)])["pass"])
    idle = lambda f: {"usb": {"steady": {"floor_db": f}}}
    attempt("q23 Q3: idle (the session's idle captures) against off's lowest, -90.9 on USB (-81.36 on the AUDIO4c when USB is digital zero); a digital-zero case with no AUDIO4c fails",
            lambda: (lambda v: v["pass"] and case(v, "idle")["figure_db"] == -90.9)(H.hiss_verdict([hr("room", "off", 30, -86.0)], 0.1, [idle(-91.0)] * 3))
            and not H.hiss_verdict([hr("room", "off", 30, -86.0)], 0.1, [idle(-90.0), idle(-91.0), idle(-91.0)])["pass"]
            and not H.hiss_verdict([hr("room", "off", 30, -86.0)], 0.1, [idle(-180.0)] * 3)["pass"]
            and H.hiss_verdict([hr("room", "off", 30, -86.0)], 0.1, [{"usb": {"steady": {"floor_db": -180.0}}, "a4c": {"steady": {"floor_db": -82.0}}}] * 3)["pass"]
            and not H.hiss_verdict([hr("room", "off", 30, -180.0)], 0.1, [idle(-91.0)] * 3)["pass"])
    attempt("q23 Q3: a velocity without S figures is not judgeable (fails); a non-Q3 case is recorded, not judged",
            lambda: not H.hiss_verdict([hr("room", "off", 64, -95.0)])["pass"]
            and (lambda v: not case(v, "dly:off:30")["judged"] and v["pass"])(H.hiss_verdict([hr("dly", "off", 30, -60.0), hr("room", "off", 30, -90.0)])))


def dub_reply4(insts, full=0, gov=3):
    """AUDIO_STATS [0, 7], schema 14, all four tracks' instances: insts = [(st, rdy, have)] * 4"""
    r = [14] + n5(full) + n5(gov)
    for st, rdy, have in insts:
        r += n5(st) + n5(rdy) + n5(have) + n5(2) + n5(0) + n5(1 if st == 2 else 0)
    return r


class R19Unit:
    """gate2 r19: heavy:0 right after light:1, track 1's DUB still running (st 2, have 4) for `running_polls` reads, then out (st 0, have 0);
    running_polls None: never out"""
    def __init__(self, running_polls):
        self.running_polls, self.reads = running_polls, 0
    def req(self, cmd, args=(), timeout=3.0):
        assert cmd == 72 and list(args) == [0, 7], (cmd, args)
        self.reads += 1
        on = self.running_polls is None or self.reads <= self.running_polls
        return dub_reply4([(2, 1, 4) if on else (0, 0, 0)] + [(0, 0, 0)] * 3)


def q2b_checks():
    """(BUILD.md 7.37, Round 32, November 22: a cell without DUB measured without DUB) each fails on origin/linux-hw b00462b6"""
    import seqtest as S
    clk = {"t": 0.0}
    def fake_clock(): return clk["t"]
    def fake_sleep(x): clk["t"] += x
    attempt("q2b: DUB's state read for all four instances (schema 14); out only when none runs and none holds memory",
            lambda: len(S.dubstate(R19Unit(None))["inst"]) == 4 and not S.dub_out(S.dubstate(R19Unit(None))) and S.dub_out(S.dubstate(R19Unit(0)))
            and not S.dub_out({"inst": [{"st": 3, "have": 4}] + [{"st": 0, "have": 0}] * 3}) and not S.dub_out(None))

    def r19_out():
        clk["t"] = 0.0
        w = S.wait_dub_out(R19Unit(running_polls=5), 60.0, 1.0, fake_clock, fake_sleep)
        return w["out"] and w["waited_s"] == 5.0 and w["first"]["i1"]["st"] == 2 and w["first"]["i1"]["have"] == 4
    attempt("q2b: r19's start (DUB from light:1 still running, st 2 have 4): the wait before heavy:0 ends when DUB is out", r19_out)

    class NoCapture:
        class Recorder:
            def __init__(self, *a, **k): raise AssertionError("a capture started for a refused cell")

    def r19_refused():
        saved = (S.program_load, S.time, S.capture, S.DUB_WAIT_S, S.PASSES)
        try:
            S.PASSES = 16
            S.program_load = lambda u, kind, dub: ([{"req": True}] * 512, {})
            S.time = types.SimpleNamespace(sleep=lambda x: None, monotonic=time.monotonic)
            S.capture = NoCapture
            S.DUB_WAIT_S = 0.0
            r = S.run(R19Unit(None), "r19", ("heavy", "0"))
            tot = S.cell_totals([r])["heavy:0"]
            return (not r["ok"] and "did not go out" in r["why"][0] and r["dub_wait"]["out"] is False and r["dub_cell"] is False
                    and r["dub_before"]["i1"]["st"] == 2 and not tot["ok"] and tot["total"] == "0 of 512")
        finally:
            S.program_load, S.time, S.capture, S.DUB_WAIT_S, S.PASSES = saved
    attempt("q2b: heavy:0 with DUB still running (r19) and never going out: refused before any capture, not judgeable, the cell fails, dub_before recorded",
            r19_refused)
    src_ = open(os.path.join(HERE, "seqtest.py")).read()
    attempt("q2b: the out-wait runs for every cell without DUB, before the captures",
            lambda: src_.index("wait = wait_dub_out(u)") < src_.index('capture.Recorder(f"{OUT}/{LABEL}-{name}-a4c.wav"') and "if not dub:" in src_)


PROMPT_TOOLS = ("q4_install.py", "soak/qual_soak.py", "hiss.py", "seqtest.py", "rectest.py", "cdp_install.mjs", "unit_objects.py")
PROMPT_PATTERNS = (r"\binput\(", r"getpass", r"sys\.stdin", r"createInterface", r"\.question\(", r'"--ask"', r"Press Enter")
BOTH_FIRMWARES = {1, 2, 3, 5, 8, 9, 27, 28, 30, 31, 64, 65, 66, 67, 73, 80, 102}   # the commands of v0.15.0's editor.c that 4573e79d keeps unchanged


def mock_backup(mock, path, arr=True):
    """a backup file of the mock as oc_install.mjs backup writes one (web/fm1backup.js captureBackup: format, version 1, every object's data)"""
    import base64
    o = mock.objects()
    json.dump({"format": "felucca-backup", "version": 1, "firmware": mock.info()["version"],
               "objects": [{"id": k, "size": len(o[k]), "crc": zlib_crc(o[k]) if o[k] else 0, "data": base64.b64encode(o[k]).decode()}
                           for k in list(range(29)) + (list(range(64, 85)) if arr else [])]}, open(path, "w"))
    return path


def zlib_crc(b):
    import zlib
    return zlib.crc32(bytes(b)) & 0xFFFFFFFF


def remote_checks():
    """(Round 32, the owner's rule: every test runs unattended) the saved objects of Q4 written and erased over the editor (tools/hw/unit_objects.py)
    on a mock editor that answers as v0.15.0 and as 4573e79d (tools/hw/editor_mock.py), and no prompt left in the qualification tools; each check
    fails on 52e16b13 (no unit_objects.py, q4_install.py's input() and cdp_install.mjs --ask)"""
    import builtins
    import re
    import argparse as AP

    def no_prompt():
        bad = []
        for f in PROMPT_TOOLS:
            path = os.path.join(HERE, f)
            src = open(path).read() if os.path.exists(path) else None
            bad += [f"{f}: missing"] if src is None else [f"{f}: {pat}" for pat in PROMPT_PATTERNS if re.search(pat, src)]
        if bad:
            print("     prompts left:", bad)
        return not bad
    attempt("remote: no operator prompt in q4_install.py, qual_soak.py, hiss.py, seqtest.py, rectest.py, cdp_install.mjs, unit_objects.py", no_prompt)
    attempt("review: one install attempt per build (SPEC.md 13.1): q4_install.py passes --retries 1, cdp_install.mjs refuses any other",
            lambda: '"--retries", "1"' in open(os.path.join(HERE, "q4_install.py")).read() and '"--retries", "3"' not in open(os.path.join(HERE, "q4_install.py")).read()
            and "--retries other than 1 is refused" in open(os.path.join(HERE, "cdp_install.mjs")).read())
    real_input = builtins.input
    try:
        import unit_objects as _UO_pace
    except ImportError:
        _UO_pace = None
    pace0 = (_UO_pace.PACE_S, _UO_pace.SETTLE_S) if hasattr(_UO_pace, "PACE_S") else None
    if pace0:
        _UO_pace.PACE_S = _UO_pace.SETTLE_S = 0.0           # (no real link: no pause needed)

    try:
        import q4_views as _QV_pause
        _QV_pause.pause = lambda s: None                 # (no real unit: no wait after a load)
    except ImportError:
        pass

    def prompted(*_):
        raise AssertionError("a tool asked the operator (input())")
    builtins.input = prompted
    try:
        for fn in (_remote_unit_checks, _remote_q4_checks, _link_checks, q4a_checks):
            try:
                fn()
            except BaseException as e:                   # noqa: BLE001 (on 52e16b13: no unit_objects.py)
                check(False, f"remote: {fn.__name__} raised {e!r:.160}")
    finally:
        builtins.input = real_input
        if pace0:
            _UO_pace.PACE_S, _UO_pace.SETTLE_S = pace0


def hushed(fn, *a, **k):
    """fn's own printing (a tool's log lines) kept out of the checks' output"""
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return fn(*a, **k)


def _remote_unit_checks():
    import unit_objects as UO
    import editor_mock as EM
    quiet = lambda line: None
    for fw in ("0.15.0", "nightly"):
        d = tempfile.mkdtemp(prefix="uo-")
        u = EM.EditorMock(fw)
        st = {}

        def seeded(u=u, d=d, st=st, fw=fw):
            m = UO.seed(u, d, "T", log=quiet)
            st["m"] = m
            lists = m["lists_written"]
            return (m["phrase"]["len"] == 16 and [p["slot"] for p in m["presets"]] == [70, 71] and lists["scene_used"] == [1]
                    and lists["scene"][:2] == [1, 0] and lists["chain"][0] == m["phrase"]["number"] and m["objects"]["2"]["size"] > 0
                    and m["objects"]["18"]["size"] > 0 and u.projects.get(0) and {c for c, _ in u.sent} <= BOTH_FIRMWARES
                    and os.path.exists(os.path.join(d, "seed-T.json")))
        attempt(f"remote ({fw}): seed writes project slot A (MACRO tracks, the phrase on track 1 bank 1, LEN 16, BPM 120), the scene, presets U71 U72, "
                f"reads them back, with commands both firmwares have", seeded)
        attempt(f"remote ({fw}): the seed's phrase, project record and preset bank are BACKUP_LIST objects on both firmwares (2, 64, 68, 18: 4573e79d builds with OC_PJ4 0)",
                lambda st=st: (lambda o: all(o[k]["size"] > 0 for k in ("2", "64", "68", "18")))(st["m"]["objects"]))
        attempt(f"remote ({fw}): verify passes on the seed, after an install of the Nightly (another P_COUNT: the presets by label) too",
                lambda u=u, st=st: UO.verify(u, st["m"], log=quiet)["ok"] and (u.set_fw("nightly") or True) and UO.verify(u, st["m"], log=quiet)["ok"])

        def broken(u=u, st=st):
            rec = u.projects[0]
            rec["tracks"][0]["banks"][0][4] = EM.EMPTY
            v = UO.verify(u, st["m"], log=quiet)
            return not v["ok"] and any(p.startswith("object 2") for p in v["problems"])
        attempt(f"remote ({fw}): verify fails when a seeded step is gone from the saved project", broken)
        u2 = EM.EditorMock(fw)
        UO.seed(u2, d, "T2", log=quiet)
        u2.projects[2] = u2.projects[0]
        u2.old_records[3] = {"OCJ2": "OLD FORMAT"}

        def wiped(u=u2, fw=fw):
            r = UO.wipe_projects(u, log=quiet)
            objs = UO.backup_list(u)
            return (not u.projects and not u.old_records and all(objs[k] == (0, 0) for k in (2, 3, 4, 5, 64, 65, 66, 67))
                    and not any(UO.project_used(u, s) for s in range(4)) and "67" in r["command"])
        attempt(f"remote ({fw}): wipe-projects empties slots A..D by BACKUP_PUT of 2..5 with size 0 (and an OLD FORMAT record by 64 + slot), read back empty", wiped)
        attempt(f"remote ({fw}): wipe-presets erases every user preset (80 op 5), read back empty",
                lambda u=u2: UO.wipe_presets(u, log=quiet)["used_after"] == [] and not u.lib)
        # the preconditions
        u3 = EM.EditorMock(fw)
        b = mock_backup(u3, os.path.join(d, "b.json"))
        real = UO.suites_running

        def pre(suites, busy, stale, u=u3, b=b, d=d):
            UO.suites_running = lambda: suites
            u.busy = busy
            if stale:
                u.lib[9] = ("MACRO", 8, "NEW", {})
            try:
                uu, path = UO.preconditions(lambda: u, d, "T", backup=b)
                return path == b
            except SystemExit:
                return False
            finally:
                UO.suites_running = real
                u.busy = 0
                u.lib.pop(9, None)
        attempt(f"remote ({fw}): a write refuses while a host suite runs, while the transport runs, and with a backup that is not the unit now; goes on with one that is",
                lambda: not pre([(1, "run_tests.sh")], 0, False) and not pre([], 1, False) and not pre([], 0, True) and pre([], 0, False))

        def cli(u=u3, b=b, d=d):
            UO.suites_running = lambda: []
            try:
                n0 = len(u.sent)
                refused = hushed(UO.main, [d, "C", "seed", "--backup", b], open_unit=lambda: u) == 2 and len(u.sent) == n0
                return refused and hushed(UO.main, [d, "C", "seed", "--backup", b, "--confirm", "SEED"], open_unit=lambda: u) == 0 and u.projects.get(0)
            finally:
                UO.suites_running = real
        attempt(f"remote ({fw}): unit_objects.py seed without --confirm SEED refuses before a request (nothing asked); with it, it seeds", cli)
        _review_unit_checks(fw, d)


def _review_unit_checks(fw, d):
    """(the review of 78304b8a) each fails there"""
    import unit_objects as UO
    import editor_mock as EM
    quiet = lambda line: None
    real = UO.suites_running
    u = EM.EditorMock(fw)
    u.lib_old[200] = "OLD ONE"
    u.lib[70] = ("MACRO", 8, "MINE", {"LEVEL": 33})
    u.projects[1] = json.loads(json.dumps(u.music))
    b = mock_backup(u, os.path.join(d, f"rv-{fw}.json"))
    m = UO.seed(u, d, "RV", log=quiet)
    gate = [lab for lab, lo, hi, dd in EM.layout(fw)].index("GATE")
    attempt(f"review ({fw}): a track parameter whose default is outside -64..127 (GATE 200) is seeded as it is, not as Put's 127",
            lambda: all(t["p"]["GATE"] == 200 for t in u.music["tracks"]) and m["params"][0][gate] == 200)
    def same_fw_known_pattern(u=u, m=m):
        """the seed's phrase stored at version 2 (the Nightly's keep) and the manifest made to say 1: OCP_VER's pattern, on the manifest's own firmware"""
        import base64
        pid = m["phrase"]["id"]
        k = str(68 + pid // 4)
        b = bytearray(base64.b64decode(m["objects"][k]["data"]))
        at = 8 + sum(b[2 * x] | b[2 * x + 1] << 8 for x in range(pid % 4))
        if b[at] != 2:
            return True                                  # (0.15.0's keep writes version 1: the pattern cannot be made here)
        b[at] = 1
        mm = json.loads(json.dumps(m)); mm["objects"][k]["data"] = base64.b64encode(bytes(b)).decode(); mm["objects"][k]["crc"] = zlib_crc(b)
        v = UO.verify(u, mm, log=quiet)
        return not v["ok"] and any(p.startswith(f"object {k}") for p in v["problems"]) and not v["explained"]
    attempt(f"review ({fw}): verify on the seed's own firmware accepts no explained cause: a phrase version 1 -> 2 (OCP_VER's pattern) on the manifest's own firmware is a problem", same_fw_known_pattern)
    attempt(f"review ({fw}): the seed names the preset slots it wrote over (70 held MINE: the backup holds it, the restore puts it back)",
            lambda: m["preset_slots_overwritten"] == [70])
    n0 = len(u.sent)
    v = UO.verify(u, m, log=quiet)
    sent = u.sent[n0:]
    attempt(f"review ({fw}): verify is read only: no load (PROJECT op 0), no write; only {sorted(UO.VERIFY_READS)}",
            lambda: v["ok"] and {c for c, _ in sent} <= UO.VERIFY_READS and not any(c == 9 and a[0] != 2 for c, a in sent)
            and not any(c == 80 and a[0] not in (0, 1) for c, a in sent) and not any(c == 102 and a[0] != 0 for c, a in sent))
    pid = m["phrase"]["id"]
    keep = u.pool[pid]
    u.pool[pid] = (tuple([tuple([1, 62] + list(keep[0][0][2:]))] + list(keep[0][1:])), keep[1]) + tuple(keep[2:])   # (another note, the same LEN)
    attempt(f"review ({fw}): verify compares the phrase's CRC (ARRANGE INFO), not only its LEN",
            lambda: any(p.startswith("the phrase") for p in UO.verify(u, m, log=quiet)["problems"]))
    u.pool[pid] = keep
    UO.wipe_presets(u, log=quiet)
    attempt(f"review ({fw}): wipe-presets erases an OLD-format preset too (library list's oldFormat; op 5)", lambda: not u.lib_old and not u.lib)
    UO.wipe_projects(u, log=quiet)
    r = UO.restore(u, b, log=quiet)
    attempt(f"review ({fw}): restore writes the backup back (BACKUP_PUT in restoreBackup's order) and BACKUP_LIST 0 and 1 equal the file: the OLD preset, slot 70's MINE, project slot B back",
            lambda: r["ok"] and u.lib_old.get(200) == "OLD ONE" and u.lib.get(70, ("", 0, ""))[2] == "MINE" and 1 in u.projects and 0 not in u.projects
            and not UO.backup_matches(u, b))
    UO.wipe_presets(u, log=quiet)
    u.lossy = {6, 18}
    attempt(f"review ({fw}): a restore that does not verify (the unit drops an object) is reported not ok, with the object",
            lambda: (lambda r: not r["ok"] and any(p.startswith("object 18") for p in r["problems"]))(UO.restore(u, b, log=quiet)))
    u.lossy = set()
    attempt(f"review ({fw}): unit_objects.py restore without --confirm RESTORE refuses before a request; with it, the backup comes back",
            lambda: hushed(UO.main, [d, "R", "restore", "--backup", b], open_unit=lambda: u) == 2
            and (setattr(UO, "suites_running", lambda: []), hushed(UO.main, [d, "R", "restore", "--backup", b, "--confirm", "RESTORE"], open_unit=lambda: u))[1] == 0
            and not UO.backup_matches(u, b))
    UO.suites_running = lambda: []

    def refused(backup, prep=None):
        if prep: prep()
        try:
            hushed(UO.preconditions, lambda: u, d, "P", backup=backup)
            return False
        except SystemExit:
            return True
    attempt(f"review ({fw}): the preconditions refuse a missing backup file, a backup without the arrangement objects of a unit that holds them, a failed backup",
            lambda: refused(os.path.join(d, "none.json")) and refused(mock_backup(u, os.path.join(d, "v1.json"), arr=False))
            and refused(None, lambda: setattr(UO, "subprocess", AP_NS(run=lambda *a, **k: AP_NS(returncode=1, stdout="", stderr="node: no port"), DEVNULL=None)))
            and not refused(mock_backup(u, os.path.join(d, "ok.json"))))
    import subprocess as SP
    UO.subprocess = SP
    UO.suites_running = real


def AP_NS(**k):
    import argparse
    return argparse.Namespace(**k)


def _link_checks():
    """(Round 32, the unit's restore that failed three times, and a backup's "Unexpected backup reply") the link's faults as the unit showed them,
    on the mock; each fails on 1e378d73"""
    import unit_objects as UO
    import editor_mock as EM
    quiet = lambda line: None
    pace = (getattr(UO, "PACE_S", 0.0), getattr(UO, "SETTLE_S", 0.0))
    UO.PACE_S = UO.SETTLE_S = 0.0
    try:
        for fw in ("0.15.0", "nightly"):
            d = tempfile.mkdtemp(prefix="uo-")
            for name, faults in (("a lost reply on a data chunk (object 5 at 2560)", [{"kind": "lose_reply", "op": 1, "oid": 5, "off": 2560}]),
                                 ("a dropped frame on a data chunk (object 5 at 2560: usb.c's one frame still pending)", [{"kind": "drop_request", "op": 1, "oid": 5, "off": 2560}]),
                                 ("a lost reply on a commit (object 8, empty: it took effect)", [{"kind": "lose_reply", "op": 2, "oid": 8}]),
                                 ("a dropped commit frame (object 8)", [{"kind": "drop_request", "op": 2, "oid": 8}]),
                                 ("object 1 (604 B: 256, 256, 92) with its chunk at 256 taken twice, the second answer (rc 1) coming late on the chunk at 512",
                                  [{"kind": "dup_frame", "op": 1, "oid": 1, "off": 256}])):
                u = EM.EditorMock(fw)
                u.projects[3] = json.loads(json.dumps(u.music))
                u.music["tracks"][0]["banks"][0][1] = (1, 61, 0, 0, 0, 0, 0, 90, 0, 0, 0, 100)
                b = mock_backup(u, os.path.join(d, "b.json"))
                UO.wipe_presets(u, log=quiet); u.projects.pop(3); u.settings = b"other settings" + bytes(590); u.music["bpm"] = 61
                u.faults = list(faults)

                def run(u=u, b=b):
                    r = UO.restore(u, b, log=quiet)
                    chunks = [a for c, a in u.sent if c == 67 and a[0] == 1]
                    return r["ok"] and not UO.backup_matches(u, b) and not u.faults and 3 in u.projects
                attempt(f"link ({fw}): the restore goes on through {name}: the object written again from its begin, never a chunk twice, the unit equals the backup", run)
            u = EM.EditorMock(fw)
            b = mock_backup(u, os.path.join(d, "b2.json"))
            UO.wipe_presets(u, log=quiet)                    # (object 6, slot 3's bank, now differs from the backup)
            u.fail_commit = {6}

            def gives_up(u=u, b=b):
                try:
                    UO.restore(u, b, log=quiet); return False
                except UO.RestoreFailed as e:
                    return "object 6" in str(e) and e.done == [2, 3, 4, 5]
            attempt(f"link ({fw}): an object the unit never takes (rc 4 every time) stops the restore after its tries, the objects written before it named", gives_up)
    finally:
        UO.PACE_S, UO.SETTLE_S = pace
    p = subprocess.run(["node", os.path.join(HERE, "late_reply_check.mjs")], cwd=REPO, capture_output=True, text=True)
    try:
        got = json.loads(p.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        got = {}
    attempt("link: a BACKUP_GET answered late (the unit's 50 % failure, \"Unexpected backup reply\"): since BUILD.md 7.54 the page's OcLink drops it "
            "too, and so does oc_install.mjs's matched request (tools/hw/bk_request.mjs): the backup completes on both",
            lambda: got == {"oclink": "ok", "matched": "ok"} and "matchedRequest" in open(os.path.join(HERE, "oc_install.mjs")).read())


def _last_a_line(d):
    return [json.loads(x) for x in open(os.path.join(d, "q4-A.log")) if '"case": "a"' in x and "seed_verified" in x][-1]


def q4a_case_checks(Q4, UO, EM, u, d, res):
    """(BUILD.md 7.37, the owner's decision on Q4 case (a)) case a end to end on the mock: views, renders, tolerance; each fails on b253c8cb"""
    line = res.get("line") or {}
    attempt("q4a: the views of every kind are read before and after (slot A, U4 and the seed's U71 U72, the seed's phrase, scene A:1), and the Nightly's "
            "conversion of DUB's ten (an all-zero DUB) is normalised with its source (dub_fields.h), the phrase's version 1 -> 2 and its CRC, nothing else",
            lambda: [x["field"] for x in line["normalised"] if "DUB" in x["field"]] and all("dub_fields.h" in x["source"] for x in line["normalised"] if "DUB" in x["field"])
            and all(x["field"].startswith(("DUB", "global ", "version 1 -> 2", "pool phrase")) for x in line["normalised"])
            and any(x["field"] == "version 1 -> 2" for x in line["normalised"])
            and (lambda v: sorted(v["projects"]) == ["1"] and sorted(v["presets"], key=int) == ["4", "71", "72"] and v["phrases"] and "1:1" in v["scenes"])(
                json.load(open(os.path.join(d, "q4-views-A-after.json")))["views"]))
    rep = line.get("repeatability") or {}
    attempt("q4a: the render tolerance is per rendered object: the larger of twice its own repeatability (the spread of its 4 renders before the Nightly) and "
            "the floor (spectral 0.34, capture.py's known-good pair), per metric; every render within it; the scene named as not rendered",
            lambda: set(rep) == {"project:1", "preset:4", "preset:71", "preset:72"} and QV_FLOOR()["spectral_db"] >= 0.34
            and all(rep[k]["tol"][m] == round(max(QV_FLOOR()[m], 2 * rep[k]["spread"][m]), 3) for k in rep for m in QV_FLOOR())
            and line["renders"] and all(r["ok"] for r in line["renders"]) and len(line["renders"]) == 4
            and any(x.startswith("scene 1:1") for x in line["not_rendered"]))
    attempt("q4a: the Nov 22 stored differences come out end to end on the mock's records in the firmware's layout and are explained: the DUB conversion, "
            "proj_hash and bank_checksum in object 2, G_SLOT in object 0, phrase 1's version (OCP_VER)",
            lambda: (lambda c: {"DUB", "proj_hash", "bank_checksum", "G_SLOT", "OCP_VER phrase 1"} <= c)(
                {r["cause"] for x in line["stored"] for rs in x["objects"].values() for r in rs})
            and all(x["ok"] for x in line["stored"]))
    nightly0 = Q4.nightly

    def after(change):
        Q4.nightly = lambda step, take_backup=True, u=u: (u.set_fw("nightly"), change(u), {"ok": True})[2]
        try:
            hushed(lambda: _expect_exit(Q4.case_a))
            return _last_a_line(d)
        finally:
            Q4.nightly = nightly0
            u.render_gain = 1.0

    def note(u):
        u.projects[0]["tracks"][0]["banks"][0][0] = tuple([1, 61] + list(u.projects[0]["tracks"][0]["banks"][0][0][2:]))
    ln = after(note)
    attempt("q4a: a changed note (slot A track 1 bank 1 step 1, C4 -> C#4 on the install) fails case a: named in the views, its render over the tolerance",
            lambda: not ln["ok"] and any("track 1 bank 1 step 1" in x for x in ln["views_differing"]) and any(not r["ok"] for r in ln["renders"]))
    lg = after(lambda u: setattr(u, "render_gain", 0.7))
    attempt("q4a: a render 3 dB quieter after the install (the views equal, the store as it was) fails case a on its level",
            lambda: not lg["ok"] and lg["views_differing"] == [] and all(x["ok"] for x in lg["stored"])
            and any(not r["ok"] and "level_db" in r.get("over", []) for r in lg["renders"]))
    calls = []
    keep = (Q4.CAPTURE, Q4.backup, Q4.page)
    Q4.CAPTURE = lambda out: types.SimpleNamespace(present=lambda: False)
    Q4.backup = lambda tag: calls.append(("backup", tag))
    Q4.page = lambda step, **k: calls.append(("page", step)) or {"ok": True}
    try:
        try:
            hushed(Q4.case_a); refused = False
        except SystemExit as e:
            refused = "AUDIO4c" in str(e) and not calls
    finally:
        Q4.CAPTURE, Q4.backup, Q4.page = keep
    attempt("q4a: case a without the AUDIO4c is refused before any backup or install (the renders are part of the judgement)", lambda: refused)


def q4a_noseed_checks(Q4, UO, EM):
    """(the review of 4f89939c) case a with --no-seed on a unit holding two projects and music of its own: motion read over MOTION 64 (a lane on
    DUB's old id 107 dropped at the Nightly's load: explained, project.c:534; another event changed: a fail), a non-zero DUB id converting to an
    audible DUB (a fail, with its render reported for the owner), the owner's music put back (no false difference in objects 0 and 84)"""
    import argparse as AP
    import copy
    keep = {k: getattr(Q4, k) for k in ("backup", "page", "nightly", "CAPTURE", "A")}
    import fm1hw as F
    unit0 = F.Unit

    def run(change_before=None, change_on_install=None):
        d = tempfile.mkdtemp(prefix="q4n-")
        u = EM.EditorMock("nightly")
        m0 = copy.deepcopy(u.music)
        p0 = copy.deepcopy(m0)
        p0["tracks"][0]["banks"][0][0] = (1, 60, 0, 0, 0, 0, 0, 100, 0, 0, 0, 100)
        p0["tracks"][0]["banks"][0][4] = (1, 67, 0, 0, 0, 0, 0, 100, 0, 0, 0, 100)
        p0["tracks"][0]["lens"][0] = 16
        p0["tracks"][0]["mev"][0] = [[0, 107, 50], [4, 0, 90]]
        p1 = copy.deepcopy(p0)
        p1["tracks"][0]["banks"][0][0] = (1, 64, 0, 0, 0, 0, 0, 100, 0, 0, 0, 100)
        u.projects[0], u.projects[1] = p0, p1
        if change_before:
            change_before(u)
        n = {"k": 0}
        Q4.A = AP.Namespace(out=d, label="A", case="a", expect="0.16.0", layout=None, yes=True, confirm=[], url="x", nightly_build="b",
                            backup=None, answers=None, minutes=1.0, standard="0.15.0", no_seed=True, no_pause=False)
        Q4.backup = lambda tag, u=u, d=d, n=n: (n.__setitem__("k", n["k"] + 1), mock_backup(u, os.path.join(d, f"backup-{tag}-{n['k']}.json")))[1]
        Q4.page = lambda step, u=u, **k: (u.set_fw("0.15.0") if step == "a1-standard" else None, {"ok": True})[1]
        Q4.nightly = lambda step, take_backup=True, u=u: (u.set_fw("nightly"), change_on_install and change_on_install(u), {"ok": True})[2]
        Q4.CAPTURE = lambda out, u=u: EM.MockCapture(u, out)
        import fm1hw as F
        F.Unit = lambda u=u: u
        try:
            hushed(Q4.case_a); ex = None
        except SystemExit as e:
            ex = str(e)
        return _last_a_line(d), ex
    try:
        ln, ex = run()
        attempt("q4a review: --no-seed, two projects and the unit's own music: the motion lane on id 107 of a converted track dropped at the Nightly's load "
                "is explained (project.c:534), the music put back (objects 0 and 84 as before), case a passes",
                lambda: ln["ok"] and ex is None and any("id 107 dropped" in x["field"] and "project.c:534" in x["source"] for x in ln["normalised"])
                and all(x["ok"] for x in ln["stored"]) and ln["stored"][0]["objects"] == {})

        def ev(u):
            u.projects[0]["tracks"][0]["mev"][0][1] = [4, 0, 91]
        ln, ex = run(change_on_install=ev)
        attempt("q4a review: a motion event changed on the install (step 5, LEVEL 90 -> 91) fails case a, named in the views",
                lambda: not ln["ok"] and any("motion step 5 id 0" in x for x in ln["views_differing"]))

        def dub(u):
            u.projects[1]["tracks"][0]["p"]["SPEED"] = 1                 # (0.15.0's free id 45 at 1: the old LEN 32K)
        ln, ex = run(change_before=dub)
        attempt("q4a review: a non-zero DUB id before converts to an audible DUB (ECHO 100): a difference in the views, its stored bytes unexplained, "
                "and its render reported with the object, the metrics and its engines for the owner to rule on (not passed)",
                lambda: not ln["ok"] and any("slot 2 track 1 DUB fields" in x for x in ln["views_differing"])
                and not all(x["ok"] for x in ln["stored"])
                and any("project slot 2" in r and "MACRO" in r and "owner" in r and "dB (tolerance" in r for r in ln["render_failures"]))
    finally:
        for k, v in keep.items():
            setattr(Q4, k, v)
        F.Unit = unit0


Q4C = os.path.expanduser("~/fm1-hw/captures/r32/gate2/q4c")


def q4a_hidden_checks(Q4, UO, EM):
    """(q4c) hidden by 0.15.0: a Nightly-era slot naming a version 2 phrase, empty on 0.15.0 (v0.15.0 oc_pool.c:266/415, oc_project.c:391), shown
    after the upgrade: explained only when it equals the backup taken before case a's Standard install; the q4c files judged again (a-judge)"""
    import argparse as AP
    import copy
    import fm1hw as F
    keep = {k: getattr(Q4, k) for k in ("backup", "page", "nightly", "CAPTURE", "A")}
    unit0 = F.Unit

    def run(on_install=None, fault=None):
        d = tempfile.mkdtemp(prefix="q4h-")
        u = EM.EditorMock("nightly")                         # (the Nightly-era unit: slot B saved on it, its phrase at version 2)
        m = copy.deepcopy(u.music)
        m["tracks"][0]["banks"][0][0] = (1, 62, 0, 0, 0, 0, 0, 100, 0, 0, 0, 100)
        m["tracks"][0]["lens"][0] = 16
        u.music = m
        u._req(9, [1, 1])
        if fault:
            fault(u)
        n = {"k": 0}
        Q4.A = AP.Namespace(out=d, label="A", case="a", expect="0.16.0", layout=None, yes=True, confirm=["SEED"], url="x", nightly_build="b",
                            backup=None, answers=None, minutes=1.0, standard="0.15.0", no_seed=False, no_pause=False)
        Q4.backup = lambda tag, u=u, d=d, n=n: (n.__setitem__("k", n["k"] + 1), mock_backup(u, os.path.join(d, f"backup-A-{tag}-2026{n['k']:04d}.json")))[1]
        Q4.page = lambda step, u=u, **k: (u.set_fw("0.15.0") if step == "a1-standard" else None, {"ok": True})[1]
        Q4.nightly = lambda step, take_backup=True, u=u: (u.set_fw("nightly"), on_install and on_install(u), {"ok": True})[2]
        Q4.CAPTURE = lambda out, u=u: EM.MockCapture(u, out)
        F.Unit = lambda u=u: u
        try:
            hushed(Q4.case_a); ex = None
        except SystemExit as e:
            ex = str(e)
        return _last_a_line(d), ex, d, u
    try:
        ln, ex, d, u = run()
        attempt("q4a hidden: a Nightly-era slot (B) naming a version 2 phrase, empty on 0.15.0 and shown after the upgrade equal to the pre-a1 backup, "
                "is explained (hidden by 0.15.0: the slot, its object 3, the phrase), case a kept",
                lambda: ln["ok"] and ex is None and ln["hidden_by_015"]["slots"] and list(ln["hidden_by_015"]["slots"]) == ["2"]
                and any(r["cause"] == "hidden by 0.15.0" for x in ln["stored"] for rs in x["objects"].values() for r in rs)
                and any("v0.15.0 oc_pool.c:38" in x["source"] for x in ln["normalised"]))
        saved = sorted(f for f in os.listdir(d) if f.startswith("backup-A-"))
        attempt("q4a hidden: a-judge on the run's own files (no unit) gives the same verdict, exit 0",
                lambda: _a_judge(Q4, d) == 0)

        def step(u):
            u.projects[1]["tracks"][0]["banks"][0][0] = (1, 63, 0, 0, 0, 0, 0, 100, 0, 0, 0, 100)
        ln, ex, d, u = run(on_install=step)
        attempt("q4a hidden: a slot that appears after the upgrade but differs from the pre-a1 backup (a note changed) is not explained: case a fails",
                lambda: not ln["ok"] and any("slot 2" in x for x in ln["hidden_by_015"]["refused"])
                and any(y.startswith("object 3 ") for x in ln["stored"] for y in x["unexplained"]))

        def v1(u):
            u.hide_v1 = {0}                                  # (phrase 1: the Nightly-era slot's, made version 1, listed empty on 0.15.0 anyway)
            u.pool_ver[0] = 1
        ln, ex, d, u = run(fault=v1, on_install=lambda u: setattr(u, "hide_v1", set()))
        attempt("q4a hidden: a version 1 phrase that appears after the upgrade (0.15.0 reads version 1: not a kind it refuses) is not explained: case a fails",
                lambda: not ln["ok"] and "1" not in ln["hidden_by_015"]["phrases"] and any("pool phrase 1" in x for x in ln["views_differing"]))
    finally:
        for k, v in keep.items():
            setattr(Q4, k, v)
        F.Unit = unit0
    if os.path.isdir(Q4C) and os.path.exists(os.path.join(Q4C, "q4-views-Q4-1-a-after.json")):
        import q4_views as QV
        import glob
        lat = lambda t: sorted(glob.glob(os.path.join(Q4C, f"backup-Q4-1-a-{t}-*.json")))[-1]
        va = json.load(open(os.path.join(Q4C, "q4-views-Q4-1-a-after.json")))["views"]
        h = QV.hidden_by_015(lat("before-a1-standard"), lat("a-before-nightly"), lat("a-after-views"), va)
        r = QV.diff_backups(lat("a-before-nightly"), lat("a-after"), hidden=h)
        attempt("q4a hidden: the q4c files (read only): objects 3 and 5 and the version 2 phrases are hidden by 0.15.0, equal to the pre-a1 backup; "
                "the upgrade's stored diff has no unexplained range",
                lambda: sorted(h["slots"]) == ["2", "4"] and {"2", "9", "21", "22"} <= set(h["phrases"]) and r["ok"] and not h["refused"])
        host = os.path.expanduser("~/OrangeCat-work/audition/macro-upgrade-2026-11-28")
        if os.path.isdir(host):
            attempt("q4a nov28: the q4c case a judged again (a-judge, no unit) with the owner's decisions of November 28 (U71's envelope 0.6 dB against "
                    "the host's 0.557, within its repeats' 0.5): KEPT", lambda: _a_judge(Q4, Q4C, "Q4-1-a", host) == 0)
    q4a_nov28_checks()


def _host(d, before, after, rate):
    import capture
    hd = tempfile.mkdtemp(prefix="host-", dir=d)
    capture.write_wav(os.path.join(hd, "U5-0.15.0.wav"), np.stack([before] * 2, axis=1), rate)
    capture.write_wav(os.path.join(hd, "U5-fix.wav"), np.stack([after] * 2, axis=1), rate)
    return hd


def q4a_nov28_checks():
    """(the owner's decisions of November 28) the read view's clamp of id 46 and MACRO VA's start, each explained only as he said; else a fail"""
    import q4_views as QV
    import capture
    z = {i: 0 for i in QV.DUB_IDS}
    P = lambda vals: [{"id": i, "label": "", "value": v} for i, v in vals.items()]

    def clamp(before, after, same):
        c = QV.Cmp()
        c.params("user preset U71 (Get)", P(before), P(after), 116, 116, clamp46=same)
        return c
    ok = clamp(z, {**z, 46: 64}, True)
    attempt("q4a nov28: a preset's Get differing only in id 46, 0 -> 64, its stored record the same: explained (the read view clamps a formerly reserved id, upreset.c:418-420)",
            lambda: not ok.differences and any("upreset.c:418-420" in x["source"] for x in ok.normalised))
    attempt("q4a nov28: the clamp is not explained when the stored record differs, when 46 goes 0 -> 65, or when id 45 differs too",
            lambda: clamp(z, {**z, 46: 64}, False).differences and clamp(z, {**z, 46: 65}, True).differences
            and clamp(z, {**z, 46: 64, 45: 1}, True).differences)
    d = tempfile.mkdtemp(prefix="q4va-")
    rate = 8000
    t = np.arange(int(2.5 * rate)) / rate
    env = np.minimum(1, t / 0.01) * np.exp(-t / 1.0)

    def tone(g, h2):
        return g * 0.1 * env * (np.sin(2 * np.pi * 261.6 * t) + h2 * np.sin(4 * np.pi * 261.6 * t))

    def wav(name, x):
        f = os.path.join(d, name)
        capture.write_wav(f, np.stack([x, x], axis=1), rate)
        return {"file": f, "rate": rate, "rms_dbfs": QV.rms_db(QV.mono(capture.read_wav(f)[0]))}
    lists = {k: [] for k in ("chains", "song", "scenes", "tchain", "cur", "row", "mode", "launch", "groove", "gamt")}
    mus = {"globals": [], "tracks": [], "p_e0": 116, "lists": lists, "pool": {}}

    def view(render, modl=0):
        return {"tag": "t", "music": mus, "projects": {}, "phrases": {}, "scenes": {}, "idle": {"rms_dbfs": -80.0},
                "presets": {"5": {"get": {"used": 1, "engine": 8, "name": "X", "kind": 0, "native": [], "by_label": []}, "p_e0": 116, "render": render,
                                  "track1": {"engine": 8, "preset": 0, "level": 100, "mute": 0, "params": [{"id": 0, "label": "MODL", "value": modl, "def": 0}]}}}}
    tol = {"objects": {"preset:5": {"fit": True, "tol": {"level_db": 0.2, "spectral_db": 0.34, "envelope_db": 5.0}, "why": []}}, "chain_why": []}
    rb, ra = wav("unit-b.wav", tone(1.0, 0.0)), wav("unit-a.wav", tone(0.7, 0.4))

    def judged(host_after, modl=0, host=True):
        hd = tempfile.mkdtemp(prefix="host-", dir=d)
        if host:
            capture.write_wav(os.path.join(hd, "U5-0.15.0.wav"), np.stack([tone(1.0, 0.0)] * 2, axis=1), rate)
            capture.write_wav(os.path.join(hd, "U5-fix.wav"), np.stack([host_after] * 2, axis=1), rate)
        return QV.compare_views(view(rb, modl), view(ra, modl), tol=tol, host_renders=hd)["renders"][0]
    attempt("q4a nov28: a MACRO VA (MODL 0) preset whose render changed across the upgrade as the host's did (3 dB quieter, the same tone change): explained",
            lambda: (lambda r: r["ok"] and "9fc31036" in r.get("explained", ""))(judged(tone(0.7, 0.4))))
    tol_env = {"objects": {"preset:5": {"fit": True, "tol": {"level_db": 0.2, "spectral_db": 0.34, "envelope_db": 0.0}, "why": []}}, "chain_why": []}
    tol_e = lambda e: {"objects": {"preset:5": {"fit": True, "tol": {"level_db": 0.2, "spectral_db": 0.34, "envelope_db": e}, "why": []}}, "chain_why": []}
    rd = lambda tl, host_after: QV.compare_views(view(rb), view(ra), tol=tl, host_renders=_host(d, tone(1.0, 0.0), host_after, rate))["renders"][0]
    attempt("q4a nov28 (the owner, envelope): MACRO VA's cause covers the envelope when the unit's envelope change matches the host's within the repeats' "
            "tolerance (the same change: explained, even with a tolerance under the change itself)",
            lambda: (lambda r: r["ok"] and "envelope" in r["explained"] and r["host"]["gap"]["envelope_db"] <= 0.1)(rd(tol_e(0.1), tone(0.7, 0.4))))
    attempt("q4a nov28 (the owner, envelope): an envelope change the host does not show (the host's attack changed instead of its level) stays a failure",
            lambda: (lambda r: not r["ok"])(rd(tol_e(0.1), tone(0.7, 0.4) * np.minimum(1, t / 0.3))))
    attempt("q4a nov28: MACRO VA's cause fails when the host's change differs (no change on the host), on model 1, or with no host render (named)",
            lambda: not judged(tone(1.0, 0.0))["ok"] and not judged(tone(0.7, 0.4), modl=1)["ok"]
            and (lambda r: not r["ok"] and "r32_render.c" in str(r.get("host")))(judged(None, host=False)))


def _a_judge(Q4, d, label="A", host=None):
    import argparse as AP
    keep = Q4.A
    try:
        Q4.A = AP.Namespace(out=tempfile.mkdtemp(prefix="q4j-"), label=label, case="a-judge", from_dir=d, host_renders=host)
        return hushed(Q4.a_judge, d)
    finally:
        Q4.A = keep


def QV_FLOOR():
    import q4_views
    return q4_views.TOL_FLOOR


def _bk(path, objs):
    import base64
    json.dump({"format": "felucca-backup", "version": 1, "objects": [{"id": k, "size": len(b), "crc": zlib_crc(b) if b else 0,
                                                                      "data": base64.b64encode(bytes(b)).decode()} for k, b in sorted(objs.items())]}, open(path, "w"))
    return path


def q4a_checks():
    """(BUILD.md 7.37, the owner's decision on Q4 case (a)) q4_views: the DUB conversion's port, the stored diff's table of known causes on
    records of the unit's layout (the Nov 22 differences), each unexplained kind failing; each fails on b253c8cb (no q4_views.py)"""
    import q4_views as QV
    z = {i: 0 for i in QV.DUB_IDS}
    attempt("q4a: dub_convert_old's port: an all-zero DUB -> FDBK 55 SEND 127 FILTER 60 ECHO 0 TIML 53 TIMR 67 SPRNG 0 SPEED 64 MODE 65 TAPE 8 (dub_fields.h:101-135)",
            lambda: QV.dub_convert_old(z) == {104: 55, 105: 127, 106: 60, 107: 0, 111: 53, 112: 67, 113: 0, 45: 64, 46: 65, 47: 8})
    old = {104: 70, 105: 90, 106: 30, 107: 40, 45: 1, 46: 0, 47: 0, 111: 0, 112: 0, 113: 0}
    attempt("q4a: dub_convert_old's port: LEN 32K PTRN SLAP SPACE 40 (1 beat: heads 1 and 3) -> ECHO 100, TIME L 67 (1/4), TIME R 96 (3/4 ... 1/2D), FDBK SEND TONE kept",
            lambda: QV.dub_convert_old(old) == {104: 70, 105: 90, 106: 30, 107: 100, 111: 67, 112: 96, 113: 0, 45: 64, 46: 65, 47: 8}
            and not QV.dub_explained(old, QV.dub_convert_old(old)) and QV.dub_explained(z, QV.dub_convert_old(z))
            and not QV.dub_explained({**z, 45: 1}, QV.dub_convert_old({**z, 45: 1})))
    attempt("q4a: (review) DUB's conversion is normalised only for an all-zero DUB before (0.15.0's free ids at 0): a non-zero id 45 converts to ECHO 100 and is a difference",
            lambda: QV.dub_convert_old({**z, 45: 1})[107] == 100 and not QV.dub_explained({**z, 45: 1}, QV.dub_convert_old({**z, 45: 1})))
    rng = np.random.default_rng(22)
    b2 = bytearray(rng.integers(0, 256, 27904, dtype=np.uint8).tobytes())
    for t in range(4):
        for i in QV.DUB_IDS:
            b2[76 + 638 * t + i] = 64
    a2 = bytearray(b2)
    for t in range(4):
        for i, v in QV.dub_convert_old(z).items():
            a2[76 + 638 * t + i] = v + 64
    a2[13216:13220] = bytes(x ^ 0x5A for x in a2[13216:13220])
    a2[27900:27904] = bytes(x ^ 0xA5 for x in a2[27900:27904])
    b0 = bytearray(rng.integers(0, 256, 27904, dtype=np.uint8).tobytes())
    a0 = bytearray(b0); a0[48] ^= 3
    ch = bytearray([30, 0, 40, 0, 0, 0, 0, 0]) + bytearray(rng.integers(0, 256, 70, dtype=np.uint8).tobytes())
    ch[8], ch[38] = 2, 1
    a73 = bytearray(ch); a73[38] = 2
    lib = bytes(rng.integers(0, 256, 3716, dtype=np.uint8).tobytes())
    d = tempfile.mkdtemp(prefix="q4a-")
    before = _bk(os.path.join(d, "b.json"), {0: b0, 2: b2, 3: b2, 18: lib, 73: ch, 64: b"rec"})
    good = {0: a0, 2: a2, 3: b2, 18: lib, 73: a73, 64: b"rec"}

    def run(**ch_):
        objs = dict(good)
        for k, f in ch_.items():
            objs[int(k[1:])] = f(bytearray(objs[int(k[1:])]))
        return QV.diff_backups(before, _bk(os.path.join(d, "a.json"), objs))
    r = run()
    causes = {x["cause"] for rs in r["objects"].values() for x in rs}
    attempt("q4a: the stored diff of Nov 22 (object 2: the DUB conversion per track, proj_hash, bank_checksum; object 0 byte 48 G_SLOT; object 73: phrase 22's "
            "version 1 -> 2) is listed range by range, every range explained with its source: passes",
            lambda: r["ok"] and causes == {"DUB", "proj_hash", "bank_checksum", "G_SLOT", "OCP_VER phrase 22"} and r["explained_phrases"] == [22]
            and all(x["source"] for rs in r["objects"].values() for x in rs) and [x["from"] for x in r["objects"]["0"]] == [48]
            and [(x["from"], x["to"]) for x in r["objects"]["2"]][:3] == [(121, 124), (180, 183), (187, 189)])

    def put(o, v):
        def f(b):
            b[o] = v; return b
        return f
    bad = {"one more byte in object 2 (300)": dict(o2=put(300, 7)), "a DUB byte that is not the conversion (track 1 FDBK 54)": dict(o2=put(76 + 104, 54 + 64)),
           "object 3's proj_hash changed with nothing else": dict(o3=put(13216, 1)), "phrase 22's version 1 -> 3": dict(o73=put(38, 3)),
           "a byte of the preset bank (object 18)": dict(o18=put(5, 1)), "the arrangement record 64 grown a byte": dict(o64=lambda b: b + b"x"),
           "G_SLOT's bytes in object 2 (not object 0)": dict(o2=put(48, 9))}
    for what, kw in bad.items():
        attempt(f"q4a: an unexplained stored difference fails the case: {what}", lambda kw=kw: (lambda r: not r["ok"] and r["unexplained"])(run(**kw)))
    attempt("q4a: render distances: a render against itself shifted 12 ms is within the floors; 3 dB quieter is level 3 dB; a semitone higher is a spectral and an envelope distance",
            lambda: _render_checks(QV))


def _render_checks(QV):
    rate = 8000
    t = np.arange(int(3 * rate)) / rate
    env = (np.sin(2 * np.pi * 2 * t) > 0) * 1.0
    a = 0.05 * env * np.sin(2 * np.pi * 261.6 * t) + np.random.default_rng(1).normal(0, 1e-4, len(t))
    b = np.concatenate([np.zeros(96), a])[:len(a)]
    c = a * 10 ** (-3 / 20)
    e = 0.05 * env * np.sin(2 * np.pi * 277.2 * t)
    d0, d1, d2 = QV.render_distance(a, b, rate, -77.0), QV.render_distance(a, c, rate, -77.0), QV.render_distance(a, e, rate, -77.0)
    return (all(d0[m] <= QV.TOL_FLOOR[m] for m in QV.TOL_FLOOR) and abs(d0["lag_ms"]) == 12 and abs(d1["level_db"] - 3) < 0.05
            and d2["spectral_db"] > 3 * QV.TOL_FLOOR["spectral_db"])


def _expect_exit(fn):
    try:
        fn(); return False
    except SystemExit as e:
        return "NOT kept" in str(e)


def _remote_q4_checks():
    import argparse as AP
    import q4_install as Q4
    import editor_mock as EM
    import fm1hw as F
    try:
        import unit_objects as UO
    except ImportError:                                  # (52e16b13: q4_install.py is checked on its own)
        UO = AP.Namespace(suites_running=None)
    saved = {k: getattr(Q4, k) for k in ("backup", "page", "nightly", "state", "CAPTURE") if hasattr(Q4, k)}
    real_unit, real_suites = F.Unit, UO.suites_running
    try:
        for fw in ("0.15.0", "nightly"):
            d = tempfile.mkdtemp(prefix="q4r-")
            u = EM.EditorMock(fw)
            u.projects[1] = json.loads(json.dumps(u.music))
            Q4.A = AP.Namespace(out=d, label="R", case="b-projects", expect="0.16.0", layout=None, yes=True, confirm=None, url="x", nightly_build="b",
                                backup=None, answers=None, minutes=1.0, standard="0.15.0", no_seed=False, no_pause=False)
            n = {"k": 0}

            def bk(tag, u=u, d=d, n=n):
                n["k"] += 1
                return mock_backup(u, os.path.join(d, f"backup-{tag}-{n['k']}.json"))
            Q4.backup, Q4.state = bk, (lambda tag: {"tag": tag})
            F.Unit = lambda u=u: u
            UO.suites_running = lambda: []

            def refused():
                try:
                    hushed(Q4.projects_wipe); return False
                except SystemExit as e:
                    return "--confirm WIPE" in str(e) and 1 in u.projects
            attempt(f"remote q4 ({fw}): b-projects without --confirm WIPE refuses (no prompt) before its backup, the slots as they were",
                    lambda n=n: refused() and n["k"] == 0)
            Q4.A.confirm = ["WIPE"]
            attempt(f"remote q4 ({fw}): b-projects empties every slot over the editor, no panel step",
                    lambda u=u, d=d: (hushed(Q4.projects_wipe) or True) and not u.projects and "BACKUP_PUT (67) size 0" in open(os.path.join(d, "q4-R.log")).read())

            def case_b(u=u, d=d):
                first = json.load(open(os.path.join(d, "q4-wipe-backups-R.json")))[0]["backup"]
                hushed(Q4.presets_wipe)
                Q4.nightly = lambda step, take_backup=True, u=u: (u.set_fw("nightly"), {"ok": True})[1]
                Q4.A.case = "b"
                try:
                    hushed(Q4.run_case)
                    ex = None
                except SystemExit as e:
                    ex = str(e)
                if fw == "nightly":
                    return ex is None and 1 in u.projects and u.lib.get(3) and not UO.backup_matches(u, first)
                pend = json.load(open(os.path.join(d, "PENDING-RESTORE-R.json")))       # (wiped on 0.15.0, restored only on the firmware it was taken on)
                return (ex and "PENDING RESTORE" in ex and pend["pending_restore"] == first and "0.15.0" in pend["onto_firmware"]
                        and "--confirm RESTORE" in pend["command"] and "taken on" in pend["why"])
            attempt(f"review q4 ({fw}): case b, after the wipes and the Nightly, restores the first wipe's backup on the firmware it was taken on "
                    f"({'restored, the unit equals it' if fw == 'nightly' else 'taken on 0.15.0: PENDING-RESTORE, exit non-zero'})", case_b)
        Q4.nightly = saved["nightly"]                      # (the real one: its confirm word before page())
        for step, fx in (("rev-set", [{"id": 3, "state": 7, "start": 2}]), ("fx-set", [{"id": 2, "state": 7, "start": 2}])):
            calls = []
            Q4.A = AP.Namespace(out=tempfile.mkdtemp(prefix="q4r-"), label="F", case=step, expect="0.16.0-4573e7", layout=None, yes=False, confirm=None,
                                url="x", nightly_build="b", backup=None, answers=None, minutes=1.0, standard="0.15.0", no_seed=False)
            Q4.state = lambda tag, fx=fx: {"describe": {"version": "ORANGE CAT v0.16.0-4573e7"}, "probe": {"fx": {"effects": fx}}}
            Q4.backup = lambda tag, calls=calls: calls.append(("backup", tag))
            Q4.page = lambda st, calls=calls, **k: calls.append(("page", st)) or {"ok": True}

            def word_first(step=step, calls=calls):
                try:
                    hushed(Q4.run_case); return False
                except SystemExit as e:
                    return "--confirm INSTALL" in str(e) and not calls
            attempt(f"merge: {step} without --confirm INSTALL (or --yes) refuses before its backup and the page, nothing asked", word_first)
        Q4.state = lambda tag: {"tag": tag}
        # case a: 0.15.0 Standard, the seed, the Nightly over it (the same store: OC_PJ4 0)
        d = tempfile.mkdtemp(prefix="q4a-")
        u = EM.EditorMock("nightly")                       # (the unit runs the Nightly before a1)
        Q4.A = AP.Namespace(out=d, label="A", case="a", expect="0.16.0", layout=None, yes=True, confirm=["SEED"], url="x", nightly_build="b",
                            backup=None, answers=None, minutes=1.0, standard="0.15.0", no_seed=False, no_pause=False)
        n = {"k": 0}
        Q4.backup = lambda tag, u=u, d=d, n=n: (n.__setitem__("k", n["k"] + 1), mock_backup(u, os.path.join(d, f"backup-{tag}-{n['k']}.json")))[1]
        Q4.page = lambda step, u=u, **k: (u.set_fw("0.15.0") if step == "a1-standard" else None, {"ok": True})[1]
        Q4.nightly = lambda step, take_backup=True, u=u: (u.set_fw("nightly"), {"ok": True})[1]
        F.Unit = lambda u=u: u
        Q4.CAPTURE = lambda out, u=u: EM.MockCapture(u, out)
        res = {}

        def case_a():
            try:
                hushed(Q4.case_a)
                res["exit"] = None
            except SystemExit as e:
                res["exit"] = str(e)
            line = [json.loads(x) for x in open(os.path.join(d, "q4-A.log")) if '"case": "a"' in x and "seed_verified" in x][-1]
            res["line"] = line
            b0 = sorted(f for f in os.listdir(d) if f.startswith("backup-before-a1-standard"))
            return (line["seed_verified"]["ok"] and line["views_differing"] == [] and res["exit"] is None and all(x["ok"] for x in line["stored"]) and line["ok"]
                    and bool(b0) and not UO.backup_matches(u, os.path.join(d, b0[0])) and u.fw == "nightly")
        attempt("remote q4: case a writes the seed on 0.15.0 without a prompt; after the Nightly the seed reads back, every project, preset, phrase and scene "
                "loads and renders as before (q4_views), no stored byte unexplained, and (review) the backup taken before a1 is restored on the Nightly: "
                "the unit equals it (LIST 0 and 1)", case_a)
        q4a_case_checks(Q4, UO, EM, u, d, res)
        q4a_noseed_checks(Q4, UO, EM)
        q4a_hidden_checks(Q4, UO, EM)

        def no_seed_word(u=u, d=d):
            calls = []
            Q4.A.confirm = []
            Q4.backup = lambda tag: calls.append(("backup", tag))
            Q4.page = lambda step, **k: calls.append(("page", step)) or {"ok": True}
            try:
                hushed(Q4.case_a); return False
            except SystemExit as e:
                return "--confirm SEED" in str(e) and not calls
        def changed_on_install(u):
            Q4.nightly = lambda step, take_backup=True, u=u: (u.set_fw("nightly"), u.lib.__setitem__(3, ("MACRO", 8, "USER PAD", {"LEVEL": 91})), {"ok": True})[2]
            return hushed(lambda: _expect_exit(Q4.case_a))
        attempt("remote q4: case a's stored diff: a stored byte the upgrade changed with no known cause (user preset slot 3's LEVEL) fails it, named unexplained",
                lambda: changed_on_install(u) and any("unexplained" in x and any(y.startswith("object 6 ") for y in x["unexplained"])
                                                      for x in _last_a_line(d)["stored"]))

        def pending(fault, d=d):
            """case a stopped by `fault` (set on the mock / the module): a PENDING-RESTORE record, exit non-zero"""
            f = os.path.join(d, "PENDING-RESTORE-A.json")
            if os.path.exists(f): os.remove(f)
            u.set_fw("nightly"); u.fail_commit = set()
            undo = fault()
            try:
                hushed(Q4.case_a); ex = None
            except SystemExit as e:
                ex = str(e)
            finally:
                undo()
                u.fail_commit = set()
                Q4.nightly = lambda step, take_backup=True, u=u: (u.set_fw("nightly"), {"ok": True})[1]
            if not (ex and "PENDING RESTORE" in ex and os.path.exists(f)):
                return None
            rec = json.load(open(f))
            last = open(os.path.join(d, "q4-A.log")).read().strip().splitlines()[-1]
            ok = ("before-a1-standard" in rec["pending_restore"] and "0.16.0" in rec["onto_firmware"] and "--confirm RESTORE" in rec["command"]
                  and "pending_restore" in last)
            return rec if ok else None

        def a2_fails():
            Q4.nightly = lambda step, take_backup=True: {"ok": False, "error": "mock: not found"}
            return lambda: None

        def seed_refused():
            real = UO.seed
            UO.seed = lambda *a, **k: (_ for _ in ()).throw(UO.Refused("unit_objects: mock: the seed refused"))
            return lambda: setattr(UO, "seed", real)

        def restore_breaks():                            # (the settings changed over the install, then refused by the unit at their commit)
            u.fail_commit = {1}
            Q4.nightly = lambda step, take_backup=True, u=u: (u.set_fw("nightly"), setattr(u, "settings", b"changed" + bytes(597)), {"ok": True})[2]
            return lambda: None
        attempt("review q4: case a, the Nightly install failing: PENDING-RESTORE (the before-a1 backup, onto the Nightly, nothing written, the command), exit non-zero",
                lambda: (lambda r: r is not None and r["objects_written_already"] == [])(pending(a2_fails)))
        attempt("review q4: case a, the seed refused: PENDING-RESTORE, exit non-zero", lambda: pending(seed_refused) is not None)
        attempt("review q4: case a, the restore failing part way (object 1 refused at every try): PENDING-RESTORE with the objects already written (2..83), exit non-zero",
                lambda: (lambda r: r is not None and r["objects_written_already"][:3] == [2, 3, 4] and 1 not in r["objects_written_already"])(pending(restore_breaks)))
        attempt("review q4: case a without --confirm SEED refuses before the backup and before the Standard install (every word before the first write)", no_seed_word)

    finally:
        for k, v in saved.items():
            setattr(Q4, k, v)
        F.Unit, UO.suites_running = real_unit, real_suites



# ---------------------------------------------------------------------------------------------------- (Round 32) the quiet PC: watch_checks
class FakeProc:
    """a /proc in a directory: pids with cmdline and stat, /proc/stat's btime, /proc/locks, /proc/net/tcp[6]"""
    HDR = "  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode\n"

    def __init__(self, root):
        self.root = root
        os.makedirs(os.path.join(root, "net"), exist_ok=True)
        open(os.path.join(root, "stat"), "w").write("cpu  1 2 3\nbtime 1795000000\n")
        self.locks, self.tcp = [], []
        self.set_uptime(100000.0)
        self.flush()

    def set_uptime(self, secs):
        open(os.path.join(self.root, "uptime"), "w").write(f"{secs:.2f} 0.00\n")

    def add(self, pid, argv, ppid=1, start=1000, cpu=0, ccpu=0, cwd=None):
        d = os.path.join(self.root, str(pid))
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "cmdline"), "wb").write(b"\0".join(a.encode() for a in argv) + b"\0")
        if cwd and not os.path.lexists(os.path.join(d, "cwd")):
            os.symlink(cwd, os.path.join(d, "cwd"))
        if not hasattr(self, "meta"):
            self.meta = {}
        self.meta[pid] = (argv, ppid, start)
        self.set_cpu(pid, cpu, ccpu)

    def set_cpu(self, pid, cpu, ccpu=0):
        """utime (cpu) and cutime (ccpu: children reaped), in ticks"""
        argv, ppid, start = self.meta[pid]
        tmp = os.path.join(self.root, str(pid), "stat.tmp")
        open(tmp, "w").write(f"{pid} ({os.path.basename(argv[0])[:15]}) S {ppid} {pid} {pid} 0 -1 0 0 0 0 0 {int(cpu)} 0 {int(ccpu)} 0 20 0 1 0 {start} 1000 100\n")
        os.replace(tmp, os.path.join(self.root, str(pid), "stat"))

    def remove(self, pid):
        import shutil
        shutil.rmtree(os.path.join(self.root, str(pid)), ignore_errors=True)

    def lock(self, path, pid):
        st = os.stat(path)
        self.locks.append(f"{len(self.locks) + 1}: FLOCK  ADVISORY  WRITE {pid} {os.major(st.st_dev):02x}:{os.minor(st.st_dev):02x}:{st.st_ino} 0 EOF")
        self.flush()

    def flush(self):
        open(os.path.join(self.root, "locks"), "w").write("".join(x + "\n" for x in self.locks))
        open(os.path.join(self.root, "net", "tcp"), "w").write(self.HDR + "".join(self.tcp))
        open(os.path.join(self.root, "net", "tcp6"), "w").write(self.HDR)


def watch_checks():
    """(Round 32, BUILD.md 7.37, the owner's decisions on Q1's quiet PC) qual_soak.py's main with the guard faked (no unit), on a fake /proc"""
    spec = importlib.util.spec_from_file_location("qual_soak_watch", os.path.join(HERE, "soak", "qual_soak.py"))
    try:
        Q = importlib.util.module_from_spec(spec); spec.loader.exec_module(Q)
    except BaseException as e:                           # noqa: BLE001
        check(False, f"watch: qual_soak.py imports with its watch (raised {e!r:.120})")
        return
    me = os.getpid()
    real_guard, real_run = UG.Guard, UG.run_guarded
    saved = {k: getattr(Q, k, None) for k in ("WATCH_PROC", "WATCH_LOCKS", "WATCH_JUMP", "MARKER_PATH", "WATCH_S")}
    if None in saved.values():
        check(False, "watch: qual_soak.py has WATCH_PROC, WATCH_LOCKS, WATCH_JUMP, MARKER_PATH, WATCH_S (the watch and the marker)")
        return

    class G:
        def __init__(self, tool, out, label, backup=True):
            self.on_restore, self.always, self.backup, self.left, self.u = [], [], None, [], None
            self.verified = {"verify": "ok"}

    V = {"late_halves": 0, "dac_silences": 0, "dub_running_at_end": True, "uses_1_every_row": True, "return_rule_ok": True, "return_first_db": -40,
         "return_last_db": -41, "all_clocks_received": None, "row_errors": 0, "latch_at_end": None}
    RES = {"rows": [], "end": {"answering_at_end": "v", "replies_end": None}, "verdict": V}

    def soak(d, during=None, before=None, raise_=None, marker_pre=None, label="W"):
        """main() with the fake guard; during(fp) is called mid-run (the watch running); -> (rc or SystemExit text, the log's lines, marker seen mid-run, marker after)"""
        fp = FakeProc(os.path.join(d, "proc"))
        locks = tuple(os.path.join(d, n) for n in ("oc-suite.lock.1", "oc-suite.lock.2", "tabby-suite.lock"))
        for f in locks:
            open(f, "w").close()
        fp.add(2511, ["/usr/libexec/jump/jumpconnect", "--service"]); fp.add(2880, ["/usr/libexec/jump/jumpconnect", "--minimized"])
        fp.add(1805, ["/usr/libexec/gnome-remote-desktop-daemon"]); fp.add(300, ["/opt/google/chrome/chrome"], start=500)
        fp.add(302, ["/opt/google/chrome/chrome", "--type=renderer"], ppid=300, start=510); fp.add(303, ["/usr/lib/firefox/firefox"], start=520)
        fp.add(301, ["/usr/bin/vim", "Makefile"])
        Q.WATCH_PROC, Q.WATCH_LOCKS, Q.WATCH_JUMP, Q.MARKER_PATH, Q.WATCH_S = fp.root, locks, os.path.join(d, "jump-state.json"), os.path.join(d, "oc-soak-running"), 0.05
        if os.path.exists(Q.MARKER_PATH):
            os.remove(Q.MARKER_PATH)
        if marker_pre:
            marker_pre(fp, Q.MARKER_PATH)
        if before:
            before(fp, d, locks)
        seen = {}

        def run(g, body):
            time.sleep(0.2)
            seen["marker"] = json.load(open(Q.MARKER_PATH)) if os.path.exists(Q.MARKER_PATH) else None
            if during:
                during(fp, d, locks)
            time.sleep(0.3)
            if raise_:
                raise raise_
            return json.loads(json.dumps(RES))
        UG.Guard, UG.run_guarded = G, run
        out = os.path.join(d, "out")
        sys.argv = ["qual_soak.py", out, label, "--clock", "int", "--fx", "FX", "--minutes", "1"]
        import signal
        term0, hup0 = signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGHUP)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                rc = Q.main()
        except SystemExit as e:
            rc = str(e)
        except KeyboardInterrupt as e:
            rc = f"KeyboardInterrupt {e}"
        finally:
            UG.Guard, UG.run_guarded = real_guard, real_run
            signal.signal(signal.SIGTERM, term0); signal.signal(signal.SIGHUP, hup0)
        lf = os.path.join(out, f"qual-{label}.log")
        lines = [json.loads(x) for x in open(lf)] if os.path.exists(lf) else []
        return rc, lines, seen.get("marker"), os.path.exists(Q.MARKER_PATH) and json.load(open(Q.MARKER_PATH))

    def last(lines):
        return next((o for o in reversed(lines) if "VERDICT" in o), {})

    def invalid_with(kind, name_has, pid=None):
        def ok(r):
            rc, lines, mk, after = r
            v = last(lines)
            evs = v.get("invalid_events") or []
            hit = [e for e in evs if e["kind"] == kind and name_has in (e["name"] + " " + e["cmdline"]) and (pid is None or e["pid"] == pid)]
            return (v.get("VERDICT") == "INVALID" and v.get("PASS_MARK") is None and "PASS_MARK_fails" not in v and "INVALID" in v.get("PASS_MARK_not_judged", "")
                    and hit and all(k in hit[0] for k in ("pid", "cmdline", "start", "t_s", "phase")) and hit[0]["t_s"] > 0 and after is False
                    and any("watch_event" in o for o in lines))
        return ok

    try:
        with tempfile.TemporaryDirectory() as d:
            r = soak(d)
            rc, lines, mk, after = r
            v = last(lines)
            attempt("watch: a quiet run (Jump's two daemons, gnome-remote-desktop idle, a chrome open before the run) gets its normal verdict: "
                    "FAIL here, from PASS_MARK, by the backup compare alone (no backup in the fake), no events",
                    lambda: v.get("VERDICT") == "FAIL" and v.get("PASS_MARK") is False and v.get("PASS_MARK_fails") == ["the backup objects from 1 up not identical"]
                    and not v.get("invalid_events") and rc == 0)
            attempt("watch: the marker written before the run (label, pid, start, expected end in ISO) and removed at the end",
                    lambda: mk and mk["label"] == "W" and mk["pid"] == me and mk["start"] < mk["expected_end"] and "T" in mk["expected_end"] and after is False)
        with tempfile.TemporaryDirectory() as d:
            attempt("watch: judge(): a clean run is PASS; BASE and --preflight-only are NOT JUDGED",
                    lambda: Q.judge({"restore": {"verify": "ok"}, "left": [], "objects_1_up_identical": True}, json.loads(json.dumps(RES)), "FX", "int", [])["VERDICT"] == "PASS"
                    and Q.judge({"restore": {"verify": "ok"}, "left": [], "objects_1_up_identical": True}, json.loads(json.dumps(RES)), "BASE", "int", [])["VERDICT"] == "NOT JUDGED"
                    and Q.judge({}, {"preflight": {"preflight": "DESIGN VALID"}}, "FX", "int", [])["VERDICT"] == "NOT JUDGED")

        def take_lock(n, pid=4242):
            def f(fp, d, locks):
                fp.add(pid, ["flock", "-n", "9"], start=5000); fp.lock(locks[n], pid)
            return f
        for n, nm in ((0, "oc-suite.lock.1"), (2, "tabby-suite.lock")):
            with tempfile.TemporaryDirectory() as d:
                attempt(f"watch: {nm} taken mid-run (read from /proc/locks) -> INVALID with the lock, its pid and when",
                        lambda: invalid_with("lock", nm, 4242)(soak(d, during=take_lock(n))))
        with tempfile.TemporaryDirectory() as d:
            attempt("watch: a `make suite-run` mid-run (Classic Tabby's) -> INVALID with the make",
                    lambda: invalid_with("suite", "make suite-run", 4300)(soak(d, during=lambda fp, d, l: fp.add(4300, ["make", "suite-run"], start=6000))))
        with tempfile.TemporaryDirectory() as d:
            attempt("watch: `ci_step.py test` mid-run -> INVALID",
                    lambda: invalid_with("suite", "ci_step.py test", 4301)(soak(d, during=lambda fp, d, l: fp.add(4301, ["python3", "tools/hw/ci_step.py", "test", "--parallel", "3"], start=6000))))
        with tempfile.TemporaryDirectory() as d:
            attempt("watch: a jumpconnect session process mid-run (not --service / --minimized) -> INVALID",
                    lambda: invalid_with("remote-desktop", "jumpconnect", 4400)(soak(d, during=lambda fp, d, l: fp.add(4400, ["/usr/libexec/jump/jumpconnect", "--session"], start=6000))))
        with tempfile.TemporaryDirectory() as d:
            attempt("watch: Jump's session state file appearing mid-run (jump-display: a session open) -> INVALID",
                    lambda: invalid_with("remote-desktop", "Jump Desktop session")(soak(d, during=lambda fp, d, l: open(os.path.join(d, "jump-state.json"), "w").write("{}"))))

        def rdp(fp, d, l):
            fp.tcp.append("   0: 0100007F:0D3D 0200A8C0:C350 01 00000000:00000000 00:00000000 00000000  1000        0 1 1 0\n"); fp.flush()
        with tempfile.TemporaryDirectory() as d:
            attempt("watch: an RDP client connected to gnome-remote-desktop mid-run (established on 3389) -> INVALID",
                    lambda: invalid_with("remote-desktop", "port 3389")(soak(d, during=rdp)))
        with tempfile.TemporaryDirectory() as d:
            attempt("watch: a chrome started mid-run -> INVALID with its pid and start time (the chrome open before is not named)",
                    lambda: (lambda r: invalid_with("browser", "chrome", 5001)(r) and all(e["pid"] != 300 for e in last(r[1])["invalid_events"]))(
                        soak(d, during=lambda fp, d, l: fp.add(5001, ["/opt/google/chrome/chrome", "https://example.org"], start=7000))))
        with tempfile.TemporaryDirectory() as d:
            attempt("watch: a firefox started mid-run -> INVALID",
                    lambda: invalid_with("browser", "firefox", 5002)(soak(d, during=lambda fp, d, l: fp.add(5002, ["/usr/lib/firefox/firefox"], start=7000))))
        with tempfile.TemporaryDirectory() as d:
            def own(fp, d, l):
                fp.add(5100, ["/usr/bin/chromium", "--headless"], ppid=me, start=7000); fp.add(5101, ["make", "x"], ppid=5100, start=7001)
            attempt("watch: a browser and a make in the soak's own process tree are not counted (normal verdict)",
                    lambda: (lambda r: last(r[1]).get("VERDICT") == "FAIL" and not last(r[1]).get("invalid_events"))(soak(d, during=own)))
        with tempfile.TemporaryDirectory() as d:
            r = soak(d, during=lambda fp, d, l: fp.add(4300, ["make", "suite-run"], start=6000), raise_=RuntimeError("mock: the body raised"))
            attempt("watch: an exception in the run: the marker still removed, exit 1, INVALID still reported",
                    lambda: r[0] == 1 and r[2] and r[3] is False and last(r[1]).get("VERDICT") == "INVALID")
        with tempfile.TemporaryDirectory() as d:
            r = soak(d, raise_=KeyboardInterrupt("SIGTERM"))
            attempt("watch: a SIGTERM / Ctrl-C in the run: the marker removed (the interrupt raised on)", lambda: r[2] and r[3] is False and str(r[0]).startswith("KeyboardInterrupt"))
        with tempfile.TemporaryDirectory() as d:
            def stale(fp, path):
                json.dump({"label": "OLD", "pid": 999999, "pid_start_ticks": 1, "start": "2026-11-22T10:00:00"}, open(path, "w"))
            r = soak(d, marker_pre=stale)
            attempt("watch: a stale marker (its pid gone) is replaced and logged, the run goes on, the marker removed after",
                    lambda: any((o.get("marker_stale_replaced") or {}).get("label") == "OLD" for o in r[1]) and r[2]["label"] == "W" and r[3] is False
                    and last(r[1]).get("VERDICT") == "FAIL")
        with tempfile.TemporaryDirectory() as d:
            def reused(fp, path):
                fp.add(888, ["/usr/bin/bash"], start=4444)
                json.dump({"label": "OLD", "pid": 888, "pid_start_ticks": 1234, "start": "2026-11-22T10:00:00"}, open(path, "w"))
            r = soak(d, marker_pre=reused)
            attempt("watch: a marker whose pid was reused (another start time) is stale: replaced",
                    lambda: any("marker_stale_replaced" in o for o in r[1]) and r[3] is False)
        with tempfile.TemporaryDirectory() as d:
            def live(fp, path):
                fp.add(777, ["python3", "tools/hw/soak/qual_soak.py", "o", "OTHER"], start=3333)
                json.dump({"label": "OTHER", "pid": 777, "pid_start_ticks": 3333, "start": "2026-11-23T10:00:00", "expected_end": "2026-11-23T12:10:00"}, open(path, "w"))
            r = soak(d, marker_pre=live)
            attempt("watch: another live soak's marker refuses the start (nothing run) and is left as it was",
                    lambda: isinstance(r[0], str) and "another soak" in r[0] and r[2] is None and r[3] and r[3]["label"] == "OTHER")
        with tempfile.TemporaryDirectory() as d:
            r = soak(d, before=lambda fp, d, l: fp.add(4500, ["sh", "tests/run_tests.sh", "--fast"], start=900))
            attempt("watch: a suite running at the start refuses the run before the marker and the backup",
                    lambda: isinstance(r[0], str) and "not quiet" in r[0] and r[2] is None and r[3] is False)
        with tempfile.TemporaryDirectory() as d:
            def L(label, block, clock, fx, verdict=None, pm=None, pre=False):
                with open(os.path.join(d, f"qual-{label}.log"), "a") as f:
                    f.write(json.dumps({"image": {}, "label": label, "clock": clock, "fx": fx, "block": block, "preflight_only": pre, "day": "x", "time_of_day": "y"}) + "\n")
                    if verdict or pm is not None:
                        f.write(json.dumps({"restore": {}, "timeouts": {}, **({"VERDICT": verdict} if verdict else {}), "PASS_MARK": pm}) + "\n")
            o1 = Q.order(1)
            L("a", 1, *o1[0], verdict="PASS", pm=True)
            L("b", 1, *o1[1], verdict="INVALID")
            L("p", 1, *o1[1], pre=True, verdict="NOT JUDGED")
            L("c", None, "int", "BASE", verdict="NOT JUDGED")
            n = Q.next_cell(d)
            attempt("watch: --next: the first cell of the drawn order without a PASS or FAIL run is next (its INVALID run redone), its command line; "
                    "the preflight-only and BASE runs not counted",
                    lambda: n["next"]["block"] == 1 and (n["next"]["clock"], n["next"]["fx"]) == tuple(o1[1]) and n["next"]["runs"] == [("b", "INVALID")]
                    and n["next"]["label"].endswith("-2") and "--block 1" in n["next"]["command"] and len(n["cells"]) == 8 and n["cells"][0]["done"]
                    and len(n["not_counted"]) == 2)
            L("b2", 1, *o1[1], pm=False)                  # (a log of before Round 32: no VERDICT, PASS_MARK false: FAIL, done)
            n = Q.next_cell(d)
            attempt("watch: --next: a FAIL is done (investigated, never rerun); then the next cell",
                    lambda: (n["next"]["clock"], n["next"]["fx"]) == tuple(o1[2]) and n["cells"][1]["done"])
            p = subprocess.run([sys.executable, os.path.join(HERE, "soak", "qual_soak.py"), d, "--next"], capture_output=True, text=True)
            attempt("watch: qual_soak.py OUT --next prints the next command", lambda: p.returncode == 0 and "next: $PY tools/hw/soak/qual_soak.py" in p.stdout)
        quiet = lambda r: last(r[1]).get("VERDICT") == "FAIL" and not last(r[1]).get("invalid_events") and r[3] is False
        # ---- found on the unit (shim-ext.log, November 23): the jump-display watcher's queries (each fails on d2da1e1e)
        def watcher_queries(fp, d, l):
            for k in range(4):                           # (every 8 s on the unit; here every 0.12 s, each gone before the next)
                pid = 6100 + k
                fp.add(pid, ["/usr/libexec/jump/jumpconnect", "--sessions", "--json"], ppid=2516, start=7000 + k)
                time.sleep(0.12)
                fp.remove(pid)
            fp.add(6110, ["/usr/libexec/jump/jumpconnect", "--sessions", "--json"], ppid=2516, start=7100)    # (one alive at the end)
        jw = lambda fp, d, l: fp.add(2516, ["/usr/bin/python3", "-I", "/usr/local/lib/jump-display/watcher.py"], start=400)
        with tempfile.TemporaryDirectory() as d:
            attempt("watch (unit, Nov 23): the jump-display watcher's `jumpconnect --sessions --json` queries throughout the run (no session) -> a quiet run, normal verdict",
                    lambda: quiet(soak(d, before=jw, during=watcher_queries)))
        with tempfile.TemporaryDirectory() as d:
            attempt("watch (unit): a jumpconnect query (`--version`, `--status`) from elsewhere is not a session",
                    lambda: quiet(soak(d, during=lambda fp, d, l: (fp.add(6200, ["/usr/libexec/jump/jumpconnect", "--version"], start=7000),
                                                                  fp.add(6201, ["/usr/libexec/jump/jumpconnect", "--status"], start=7000)))))
        with tempfile.TemporaryDirectory() as d:
            attempt("watch (unit): Nov 23 07:56's real session (a jumpconnect child of the --service daemon, no query flag, minutes long) still counts, "
                    "with the watcher's queries beside it",
                    lambda: invalid_with("remote-desktop", "jumpconnect", 6300)(soak(d, before=jw, during=lambda fp, d, l: (
                        fp.add(6300, ["/usr/libexec/jump/jumpconnect"], ppid=2511, start=7000), watcher_queries(fp, d, l)))))

        def young_then_old(fp, d, l):
            fp.set_uptime(70.0 + 1.0)                    # (started 1 s ago: not yet; gone young: never)
            fp.add(6400, ["/usr/libexec/jump/jumpconnect", "--x"], ppid=2511, start=7000)
            fp.add(6401, ["/usr/libexec/jump/jumpconnect", "--y"], ppid=2511, start=7000)
            time.sleep(0.15)
            fp.remove(6401)
            fp.set_uptime(70.0 + 10.0)                   # (6400 now 10 s old: a session)
        with tempfile.TemporaryDirectory() as d:
            attempt(f"watch (unit): a jumpconnect counts once it has lived {5.0:.0f} s; one that exits younger never",
                    lambda: (lambda r: [e["pid"] for e in last(r[1]).get("invalid_events", [])] == [6400])(soak(d, during=young_then_old)))
        # ---- (the owner, November 23: "any outside load marks the run invalid"; each fails on 357ddd94) the outside CPU
        RWm = getattr(Q, "RW", None)
        lw = {k: getattr(RWm, k, None) for k in ("LOAD_TOTAL_S", "LOAD_PROC_S")}

        def burn(spec, secs=12.5, step=0.05):
            """spec: {pid: (cores, children_cores)}: the fake processes' CPU rising at those rates for secs"""
            def f(fp, d, l):
                acc = {p: [0.0, 0.0] for p in spec}
                t_end = time.monotonic() + secs
                while time.monotonic() < t_end:
                    for p, (c, cc) in spec.items():
                        acc[p][0] += c * 100 * step; acc[p][1] += cc * 100 * step
                        fp.set_cpu(p, acc[p][0], acc[p][1])
                    time.sleep(step)
            return f

        def idle_desktop(fp, d, l):                      # (this NUC's quiet minute, November 24: 0.45 .. 0.75 cores, the busiest 0.22)
            fp.add(1867, ["/usr/bin/gnome-shell", "--mode=ubuntu"], start=300); fp.add(5541, ["/usr/libexec/gnome-terminal-server"], start=300)
            fp.add(3536706, ["claude", "--continue"], start=300); fp.add(1398777, ["/usr/libexec/localsearch-3"], start=300)
            fp.add(2516, ["/usr/bin/python3", "-I", "/usr/local/lib/jump-display/watcher.py"], start=400)
            fp.add(6600, ["/usr/libexec/jump/jumpconnect", "--sessions", "--json"], ppid=2516, start=7000)
            fp.add(1500, ["/usr/bin/pipewire"], start=300); fp.add(40, ["kworker/0:1"], ppid=2, start=10)

        def lsoak(d, before, during):
            if None in lw.values():
                raise AssertionError("run_watch has no LOAD_TOTAL_S / LOAD_PROC_S (no outside-load check)")
            RWm.LOAD_TOTAL_S, RWm.LOAD_PROC_S = 10.0, 6.0           # (the review of 5f2c4319: the real windows, span >= 0.8 of them)
            try:
                return soak(d, before=before, during=during)
            finally:
                for k, v in lw.items():
                    setattr(RWm, k, v)
        IDLE = {1867: (0.1, 0), 5541: (0.22, 0), 3536706: (0.08, 0), 1398777: (0.08, 0), 2511: (2.0, 0), 2516: (0.05, 1.0), 6600: (1.0, 0), 1500: (1.0, 0), 40: (2.0, 0)}
        with tempfile.TemporaryDirectory() as d:
            attempt("watch (load): the idle desktop of this NUC (0.48 cores in all, the busiest 0.22) with Jump's daemons, the watcher's queries, "
                    "the audio server and a kernel thread busy -> a quiet run, normal verdict",
                    lambda: quiet(lsoak(d, idle_desktop, burn(IDLE))))

        def session_b(fp, d, l):                         # (Nov 23 12:32 .. 12:57: Session B's module builds, names no pattern knows)
            idle_desktop(fp, d, l)
            fp.add(6700, ["python3", "tools/mod_tool.py", "--module", "x0x303"], start=7000, cwd="/home/userzero/oc-session-b")
            fp.add(6701, ["/usr/libexec/gcc/x86_64-linux-gnu/15/cc1", "-quiet", "x0x303.c"], ppid=6700, start=7001, cwd="/home/userzero/oc-session-b")
            fp.add(6702, ["/usr/libexec/gcc/x86_64-linux-gnu/15/cc1", "-quiet", "arc.c"], ppid=6700, start=7001, cwd="/home/userzero/oc-session-b")
            burn({**IDLE, 6701: (1.0, 0), 6702: (1.0, 0)})(fp, d, l)

        def load_ok(r, what, pid=None):
            v = last(r[1])
            evs = [e for e in v.get("invalid_events") or [] if e["kind"] == "load" and what in e["name"] and (pid is None or e["pid"] == pid)]
            return (v.get("VERDICT") == "INVALID" and evs and evs[0].get("top") and all(k in evs[0]["top"][0] for k in ("pid", "cmdline", "cwd", "cores"))
                    and r[3] is False)
        with tempfile.TemporaryDirectory() as d:
            attempt("watch (load): Session B's two module compiles mid-run (no suite name) -> INVALID, the top processes with pid, cmdline, cwd and cores",
                    lambda: (lambda r: load_ok(r, "outside CPU") and load_ok(r, "one process")
                             and any(t["cwd"] == "/home/userzero/oc-session-b" for e in last(r[1])["invalid_events"] for t in e["top"]))(lsoak(d, None, session_b)))
        with tempfile.TemporaryDirectory() as d:
            def spread(fp, d, l):
                for k in range(4):
                    fp.add(6800 + k, ["/usr/bin/worker", str(k)], start=7000)
                burn({6800 + k: (0.45, 0) for k in range(4)})(fp, d, l)
            attempt("watch (load): four processes at 0.45 core each (each under 0.5, 1.8 in all) -> INVALID by the total",
                    lambda: (lambda r: load_ok(r, "outside CPU") and not any("one process" in e["name"] for e in last(r[1])["invalid_events"]))(lsoak(d, None, spread)))
        with tempfile.TemporaryDirectory() as d:
            attempt("watch (load): one process at 0.8 core (the total under 1.5) -> INVALID by the process",
                    lambda: load_ok(lsoak(d, None, lambda fp, d, l: (fp.add(6900, ["/usr/bin/indexer"], start=7000), burn({6900: (0.8, 0)})(fp, d, l))), "one process", 6900))
        with tempfile.TemporaryDirectory() as d:
            attempt("watch (load): short jobs reaped between two scans (never seen; their parent's cutime at 1.6 cores) -> INVALID",
                    lambda: load_ok(lsoak(d, None, lambda fp, d, l: (fp.add(7000, ["/bin/sh", "./many_jobs.sh"], start=7000), burn({7000: (0.0, 1.6)})(fp, d, l))), "outside CPU", 7000))
        with tempfile.TemporaryDirectory() as d:
            def mine(fp, d, l):
                fp.add(7100, ["/usr/bin/arecord", "-D", "x"], ppid=me, start=7000); fp.add(7101, ["/usr/bin/node", "x.mjs"], ppid=7100, start=7001)
                burn({7100: (1.0, 0), 7101: (1.0, 0)})(fp, d, l)
            attempt("watch (load): the soak's own tree at 2 cores is not outside load", lambda: quiet(lsoak(d, None, mine)))
        # ---- the review of 5f2c4319 (each fails on 5f2c4319): reaped children, the reparent case, the soak's ancestors
        def advance(fp, acc, rates, secs, step=0.05):
            """acc {pid: [utime, cutime]} grown at rates {pid: (cores, children cores)} for secs, written to the fake /proc"""
            t_end = time.monotonic() + secs
            while time.monotonic() < t_end:
                for p, (c, cc) in rates.items():
                    acc[p][0] += c * 100 * step; acc[p][1] += cc * 100 * step
                    fp.set_cpu(p, *acc[p])
                time.sleep(step)

        def reaped(fp, d, l):
            fp.add(7200, ["/bin/sh", "./job.sh"], start=7000); fp.add(7201, ["/usr/bin/worker"], ppid=7200, start=7001)
            acc = {7200: [0.0, 0.0], 7201: [0.0, 0.0]}
            advance(fp, acc, {7201: (0.4, 0)}, 9.0)
            fp.remove(7201); acc[7200][1] += acc[7201][0]; fp.set_cpu(7200, *acc[7200])     # (the child exits; its parent's cutime takes its lifetime)
            advance(fp, acc, {}, 4.0)
        with tempfile.TemporaryDirectory() as d:
            attempt("watch (load, review): a child seen at 0.4 core for 9 s, then exited and reaped (its parent's cutime +3.6 core-s at once): counted once, a quiet run",
                    lambda: quiet(lsoak(d, None, reaped)))

        def reparent(fp, d, l):
            fp.add(7300, ["/usr/lib/systemd/systemd", "--user"], start=500)
            fp.add(7301, ["/bin/sh", "./parent.sh"], ppid=7300, start=7000)
            fp.add(7302, ["/usr/bin/worker", "a"], ppid=7301, start=7001); fp.add(7303, ["/usr/bin/worker", "b"], ppid=7301, start=7001)
            acc = {p: [0.0, 0.0] for p in (7300, 7301, 7302, 7303)}
            advance(fp, acc, {7302: (0.4, 0), 7303: (0.4, 0)}, 9.0)
            for p in (7301, 7302, 7303):                 # (the parent dies with its children within one scan; systemd --user reaps them all)
                fp.remove(p)
            acc[7300][1] += sum(acc[p][0] + acc[p][1] for p in (7301, 7302, 7303)); fp.set_cpu(7300, *acc[7300])
            advance(fp, acc, {}, 4.0)
        with tempfile.TemporaryDirectory() as d:
            attempt("watch (load, review): a parent dying with its two 0.4-core children in one scan, all reaped by systemd --user: their CPU counted once, a quiet run",
                    lambda: quiet(lsoak(d, None, reparent)))

        def ancestors(fp, d, l, own_child=False):
            fp.add(7400, ["/bin/bash", "-c", "qual_soak.py"], start=600); fp.add(me, ["python3", "qual_soak.py"], ppid=7400, start=700)
            acc = {7400: [0.0, 0.0], me: [0.0, 0.0]}
            if not own_child:
                advance(fp, acc, {7400: (0.3, 1.6), me: (1.0, 0)}, 12.5)    # (the shell's own 0.3 not counted; the short jobs it reaps are)
                return
            fp.add(7501, ["/usr/bin/arecord"], ppid=me, start=7000); acc[7501] = [0.0, 0.0]
            advance(fp, acc, {7501: (1.0, 0)}, 8.0)
            fp.remove(7501); acc[7400][1] += acc[7501][0]; fp.set_cpu(7400, *acc[7400])   # (the soak's own child, reaped by its ancestor)
            advance(fp, acc, {}, 4.0)
        with tempfile.TemporaryDirectory() as d:
            attempt("watch (load, review): short jobs reaped by the soak's launching shell (its cutime at 1.6 cores) -> INVALID, that shell named",
                    lambda: load_ok(lsoak(d, None, ancestors), "outside CPU", 7400))
        with tempfile.TemporaryDirectory() as d:
            attempt("watch (load, review): the soak's own child (1 core), reaped by its ancestor: not outside load, a quiet run",
                    lambda: quiet(lsoak(d, None, lambda fp, d, l: ancestors(fp, d, l, own_child=True))))
        # ---- the review of a9486c01 (each fails on 694424ff)

        def children(fp, d, l):
            fp.add(5300, ["/opt/google/chrome/chrome", "--type=renderer", "--lang=en"], ppid=300, start=7000)
            fp.add(5301, ["/opt/google/chrome/chrome", "--type=utility", "--utility-sub-type=network"], ppid=1, start=7001)
            fp.add(5302, ["/usr/lib/firefox/firefox", "-contentproc", "-isForBrowser", "11"], ppid=303, start=7002)
            fp.add(5303, ["/opt/google/chrome/chrome_crashpad_handler"], ppid=300, start=7003)
        with tempfile.TemporaryDirectory() as d:
            attempt("watch (review): a new tab's renderer, a utility process and a firefox content process of browsers open before the run are not launches",
                    lambda: quiet(soak(d, during=children)))
        with tempfile.TemporaryDirectory() as d:
            attempt("watch (review): a chrome child of a browser open before (a new window) is not a launch; a new top-level chrome still is",
                    lambda: (lambda r: [e["pid"] for e in last(r[1]).get("invalid_events", [])] == [5401])(
                        soak(d, during=lambda fp, d, l: (fp.add(5400, ["/opt/google/chrome/chrome", "--new-window"], ppid=300, start=7000),
                                                         fp.add(5401, ["/usr/bin/chromium"], start=7001)))))

        def editors(fp, d, l):
            fp.add(5500, ["vim", "tools/build.py"], start=7000); fp.add(5501, ["less", "tests/run_tests.sh"], start=7001)
            fp.add(5502, ["grep", "-n", "x", "ci_step.py", "test"], start=7002); fp.add(5503, ["python3", "-m", "pydoc", "build.py"], start=7003)
        with tempfile.TemporaryDirectory() as d:
            attempt("watch (review): `vim build.py`, `less run_tests.sh`, `grep .. ci_step.py test` are not suites", lambda: quiet(soak(d, during=editors)))
        with tempfile.TemporaryDirectory() as d:
            attempt("watch (review): `sh tests/run_tests.sh` mid-run -> INVALID",
                    lambda: invalid_with("suite", "run_tests.sh", 5600)(soak(d, during=lambda fp, d, l: fp.add(5600, ["sh", "tests/run_tests.sh", "--fast"], start=7000))))
        with tempfile.TemporaryDirectory() as d:
            attempt("watch (review): `nice -n 19 env OC=1 python3 -u tools/build.py` mid-run -> INVALID",
                    lambda: invalid_with("suite", "build.py", 5601)(soak(d, during=lambda fp, d, l: fp.add(5601, ["nice", "-n", "19", "env", "OC=1", "python3", "-u", "tools/build.py"], start=7000))))
        for n, nm in ((1, "oc-suite.lock.2"), (2, "tabby-suite.lock")):
            with tempfile.TemporaryDirectory() as d:
                attempt(f"watch (review): {nm} touched between two scans (its mtime after the run's start, no lock held at any scan) -> INVALID, and the start mtimes logged",
                        lambda: (lambda r: invalid_with("lock", nm)(r) and any("lock_mtimes_at_start" in o for o in r[1]))(
                            soak(d, during=lambda fp, d, l: open(l[n], "w").close())))

        def hup(fp, d, l):
            import signal
            os.kill(os.getpid(), signal.SIGHUP)
        with tempfile.TemporaryDirectory() as d:
            r = soak(d, during=hup)
            attempt("watch (review): a SIGHUP in the run is handled as SIGTERM: the marker (with the pid) written and removed",
                    lambda: r[2] and r[2]["pid"] == me and r[3] is False and str(r[0]).startswith("KeyboardInterrupt"))
        with tempfile.TemporaryDirectory() as d:
            r = soak(d, during=lambda fp, d, l: fp.add(4300, ["make", "suite-run"], start=6000))
            attempt("watch (review): an INVALID run logs its PASS_MARK fails and the latch for information (not a mark)",
                    lambda: last(r[1]).get("VERDICT") == "INVALID" and last(r[1]).get("PASS_MARK") is None
                    and last(r[1]).get("for_information_PASS_MARK_fails") == ["the backup objects from 1 up not identical"] and "for_information_latch_lost" in last(r[1]))
        with tempfile.TemporaryDirectory() as d:
            attempt("watch (review): gnome-remote-desktop-daemon --system is idle (a quiet run); with a client connected the run is INVALID",
                    lambda: quiet(soak(d, before=lambda fp, d, l: fp.add(1806, ["/usr/libexec/gnome-remote-desktop-daemon", "--system"])))
                    and invalid_with("remote-desktop", "port 3389")(soak(d, before=lambda fp, d, l: fp.add(1806, ["/usr/libexec/gnome-remote-desktop-daemon", "--system"]), during=rdp)))
        with tempfile.TemporaryDirectory() as d:
            attempt("watch (review): the marker is claimed only inside the try whose finally removes it (qual_soak and shimmer_hold)",
                    lambda: all((lambda t: t.index("M.claim(") > t.index("    try:\n") and t.index("M.claim(") < t.index("M.release()"))(
                        (lambda x: x[x.index("st[\"claimed\"] = False"):])(open(os.path.join(HERE, "soak", f)).read()))
                        for f in ("qual_soak.py", "shimmer_hold.py")))
    finally:
        for k, v in saved.items():
            setattr(Q, k, v)
        UG.Guard, UG.run_guarded = real_guard, real_run

def shimmer_checks():
    """(Round 32, BUILD.md 7.37 Q1) soak/shimmer_hold.py on the host: no unit, no PC state read"""
    sys.path.insert(0, os.path.join(HERE, "soak"))
    import qual_soak as Q
    import shimmer_hold as S
    import mido
    fw = fw_tables()
    # qual_soak's load, the part both tools share, on a fake that records every write
    class LoadU(Fake):
        def __init__(self, fw):
            super().__init__(fw); self.sel, self.params, self.glob, self.steps, self.presets = 0, {}, {}, {}, {}

        def info(self):
            return dict(super().info(), nstep=16)

        def preset_number(self, eng, name): return {"VA BASS": 5, "TECHNO RAW": 2}[name]
        def preset(self, t, e, pn): self.presets[t] = (e, pn)
        def mix(self, t, m, level=None): return [t, 0, 64, m]
        def step(self, t, i, notes=(), vel=100, time_=0, flags=0, hits=(0, 0, 0)): self.steps[(t, i)] = tuple(notes)
        def select(self, t): self.sel = t
        def get_global(self, g): return self.glob.get(g, 0)
        def set_global(self, g, v): self.glob[g] = v; return v

        def req(self, cmd, args=(), timeout=3.0):
            if cmd == 3 and args[0] == 0:
                v = UG.r14(list(args[2:4]))
                self.params[(self.sel, args[1])] = v
                return [0, args[1], args[2], args[3]]
            return super().req(cmd, args, timeout)
    lu = LoadU(fw)
    slept = []
    real_sleep = Q.time.sleep
    Q.time.sleep = slept.append
    try:
        ids, div16, mono = Q.resolve_ids(lu, "selfcheck")
        Q.write_load(lu, lu.info(), "SHIMR", div16, mono)
    finally:
        Q.time.sleep = real_sleep
    rev, echo = Q.ID["REV"], Q.ID["DUB"]["ECHO"]
    check(all(lu.params[(t, rev)] == 64 and lu.params[(t, echo)] == 0 for t in range(4)) and lu.glob[Q.ID["G_RTYPE"]] == Q.ID["TYPES"].index("SHIMR") == 2
          and lu.glob[Q.ID["G_BPM"]] == 120 and lu.steps[(0, 0)] == (48,) and lu.steps[(1, 4)] == (36,) and lu.steps[(2, 2)] == (38,) and lu.steps[(3, 0)] == ()
          and lu.params[(0, Q.ID["DUB"]["TIML"])] == 46 and lu.params[(0, Q.ID["VCE"])] == mono,
          "shimmer: qual_soak's load (write_load, shared): REVERB 64 and ECHO 0 on every track, TYPE SHIMR, 120 BPM, the bass line and the lanes, DUB's taps")
    rids = S.reverb_ids(ids)
    check(list(rids) == list(S.REV_LABELS) and rids["TYPE"] == 37 and rids["SIZE"] == 38 and rids["PRE"] == 40 and rids["WIDE"] == 45,
          f"shimmer: the reverb's globals by the firmware's descriptor: {rids}")
    bad = Fake(fw); bad.gp[38]["label"] = "SIZ?"
    try:
        bi = UG.Ids(bad, "selfcheck"); bi.reverb_type()
        S.reverb_ids(bi); refused = False
    except SystemExit as e:
        refused = "refusing" in str(e)
    check(refused, "shimmer: a reverb global with another label refuses to run")
    # the tail: a 1 kHz sine at -20 dBFS reads -20 in the 1 kHz band; noise decaying 20 dB/s reads that slope; the bands sum to the RMS
    rate = 44100
    t = np.arange(int(4.0 * rate)) / rate
    sine = 0.1 * np.sqrt(2) * np.sin(2 * np.pi * 1000 * t)
    b = S.octave_bands(sine[int(1.15 * rate):int(2.15 * rate)], rate)
    check(abs(b["1000"] + 20.0) < 0.3 and max(v for k, v in b.items() if k != "1000") < -40, f"shimmer: octave bands of a -20 dBFS 1 kHz sine: {b}")
    rng = np.random.default_rng(3)
    noise = rng.normal(0, 0.05, len(t))
    seg = noise[int(1.15 * rate):int(2.15 * rate)]
    tot = 10 * np.log10(sum(10 ** (v / 10) for v in S.octave_bands(seg, rate).values()))
    check(abs(tot - 20 * np.log10(np.sqrt(np.mean(seg ** 2)))) < 0.6, f"shimmer: the bands' powers sum to the segment's RMS ({tot:.2f} dB)")
    t_mute = 1.0
    env = np.where(t < t_mute, 1.0, 10 ** (-20 * (t - t_mute) / 20))
    x = np.stack([noise * env, noise * env], axis=1)
    m = S.tail_metrics(x, rate, t_mute)
    d = m["decay_db"]
    check(abs((d["0.5"] - d["1.5"]) - 20) < 1.0 and abs(m["decay_slope_db_s"] + 20) < 1.0 and set(m["bands_db"]) == {str(f) for f in S.BANDS},
          f"shimmer: the decay at 0.5, 1, 1.5 s after the mute of noise falling 20 dB/s: {d}, slope {m['decay_slope_db_s']}")
    # the control: its note 1 s before the mute, off half-way, inside return_capture's first wait; the second wait (the mute) untouched
    ev = []
    w = S.control_wait(lambda s: ev.append(("wait", round(s, 3))), lambda msg: ev.append((msg.type, msg.channel, msg.note, msg.velocity)))
    w(8.0); w(2.0)
    check(ev == [("wait", 7.0), ("note_on", 3, 38, 100), ("wait", 0.5), ("note_off", 3, 38, 0), ("wait", 0.5), ("wait", 2.0)],
          f"shimmer: the control's note (track 4: channel 4, note 38, velocity 100) 1 s before the mute: {ev}")
    # the verdict
    flat = [-30.0, -30.4, -29.8, -30.9, -30.1, -29.6, -30.2]
    falling = [-27.8, -28.5, -29.4, -30.0, -31.2, -32.6, -34.3]
    cases = [((flat, [-25.0, -25.2], [-25.1, -24.9], True), "NOT REPRODUCED", "a flat return and control"),
             ((falling, [-25.0], [-25.3], True), "REAL DROP", "the soak's 6.5 dB falling monotonically"),
             ((flat, [-25.0, -25.0, -25.1], [-29.0, -28.6, -29.2], True), "REAL DROP", "a flat return but the control 4 dB lower"),
             ((falling, [-25.0], [-25.3], False), "INVALID", "a real drop on a PC that was not quiet"),
             ((flat, [-25.0], [-25.0], False), "INVALID", "a flat run on a PC that was not quiet"),
             (([-28.0, -33.0, -27.5, -34.0, -28.2], [-25.0], [-25.0], True), "UNCLEAR", "a return jumping 6 dB down and back"),
             (([-28.0, -29.0, -30.0, -31.5, -31.0], [-25.0], [-25.0], True), "UNCLEAR", "a monotonic fall of 3.0 dB (not more than 3)"),
             ((flat, [-25.0], [], True), "UNCLEAR", "a flat return without the end's control"),
             ((flat[:3] + [-180.0], [-25.0], [-25.0], True), "UNCLEAR", "a return at the floor (digital zero)"),
             ((flat[:3] + [None], [-25.0], [-25.0], True), "UNCLEAR", "a capture missing")]
    for args, want, what in cases:
        v = S.judge(*args, times_min=list(range(0, 10 * len(args[0]), 10)))
        check(v["verdict"] == want and (want != "INVALID" or "not quiet" in v["why"][0]), f"shimmer verdict: {what}: {v['verdict']} ({'; '.join(v['why'])[:120]})")
    v = S.judge(falling, [-25.0], [-25.0], True, times_min=[0, 10, 20, 30, 40, 50, 60])
    check(v["data_verdict"] == "REAL DROP" and v["slope_db_per_h"] < -5.5 and v["fall_db"] == 6.5, f"shimmer verdict: slope {v.get('slope_db_per_h')} dB/h, fall {v.get('fall_db')}")
    src = open(os.path.join(HERE, "soak", "shimmer_hold.py")).read()
    check(S.RW is Q.RW and (S.WATCH_PROC, S.WATCH_LOCKS, S.WATCH_JUMP, S.MARKER_PATH, S.WATCH_S) == ("/proc", Q.RW.LOCKS, Q.RW.JUMP_STATE, "/tmp/oc-soak-running", 2.0)
          and src.index("busy = W.start_check()") < src.index("stale = M.claim(mk)") < src.index("W.start(WATCH_S)") < src.index("res = UG.run_guarded(g, body)")
          < src.index("removed = M.release()") and "finally:\n        st[\"events\"] = W.stop()" in src,
          "shimmer: qual_soak's watch and marker (run_watch.py): the PC checked before the marker, the marker before the guard (the backup), released in the finally")
    check(src.index("Q.governor_line()") < src.index("Q.start_problem(tab, \"REV\", latch0)") < src.index("g.save(bank=Q.BANK)") < src.index("Q.write_load(")
          < src.index("pre = Q.preflight(") < src.index('transport_stop("preflight")') < src.index('ctl0 = controls("control-start")')
          < src.index('transport_stop("hold")') < src.index('ctl1 = controls("control-end")') and "Q.return_capture(u, f\"{A.out}/{A.label}-t{k:02d}\"" in src
          and "Q.PcClock(u.send)" in src,
          "shimmer: the governor read and the REV checks before the save, qual_soak's load, the soak's preflight, the control after it (stopped) and after the hold, qual_soak's capture every period, qual_soak's PcClock for ext")
    p = subprocess.run([sys.executable, os.path.join(HERE, "soak", "shimmer_hold.py"), "--help"], capture_output=True, text=True)
    check(p.returncode == 0 and "REAL DROP" in p.stdout and "NOT REPRODUCED" in p.stdout, "shimmer_hold.py --help")
    for levels, want, during in (((0.03, 0.03, 0.03), "NOT REPRODUCED", None), ((0.03, 0.02, 0.012), "REAL DROP", None),
                                 ((0.03, 0.03, 0.03), "INVALID", (5001, ["/opt/google/chrome/chrome", "https://example.org"])),
                                 ((0.03, 0.02, 0.012), "INVALID", (4300, ["make", "suite-run"]))):
        what = f"a mock run (fake unit, guard, captures, clock and /proc; tail levels {levels}" + (f", {during[1][0]} started mid-run" if during else "") + f"): {want}"
        attempt("shimmer: " + what, lambda levels=levels, want=want, during=during: shimmer_mock_run(S, Q, LoadU, fw, levels, want, during))
    for kw, want, what in ((dict(quiet="falling"), "UNCLEAR", "the tail still falling after 60 s: the control not judgeable"),
                           (dict(ctl_floor=0.03), "UNCLEAR", "a control 4 dB over its floor (not 10): not judgeable"),
                           (dict(clock="ext"), "NOT REPRODUCED", "--clock ext: the PC's clock, every clock counted (B1R1's conditions)")):
        attempt(f"shimmer: a mock run, {what}: {want}", lambda kw=kw, want=want: shimmer_mock_run(S, Q, LoadU, fw, (0.03,) * 3, want, **kw))
    q1_return_checks(Q, LoadU, fw)
    attempt("shimmer: a suite at the start refuses before the marker and the backup", lambda: shimmer_mock_run(S, Q, LoadU, fw, (0.03,) * 3, "refused",
                                                                                                      (4500, ["sh", "tests/run_tests.sh", "--fast"]), before=True))


def mock_run_unit(LoadU, fw, clk, pcs, fx, uses_when_playing=None):
    """(Round 32) a fake unit answering every command shimmer_hold.py and qual_soak.py's body send (on the fake clock `clk`; pcs["clk"]: the
    fake PcClock whose clocks CLOCK_STATS counts); uses_when_playing: {module id: `uses` while the transport plays}"""
    n5_ = lambda v: [(v >> (7 * j)) & 127 for j in range(5)]

    class RunU(LoadU):
        def __init__(self, fw):
            super().__init__(fw); self.fx, self.sent, self.chain = fx, [], 0

        def req(self, cmd, args=(), timeout=3.0):
            a = list(args)
            if cmd == 0 and a[:1] == [7]:
                return [7, 0, 0, 0, 0, 0, 0, 0]
            if cmd == 120:
                raise TimeoutError("no MOD_INFO")
            if cmd == 72 and a == [0, 7]:
                return [14] + n5_(0) + n5_(0) + sum((n5_(v) for v in (2, 1, 3, 2, 0, 1)), []) + n5_(0) * 18
            if cmd == 72:
                return [0]
            if cmd == 103:
                return n5_(pcs["clk"].sent if pcs.get("clk") else 0) + [0] * 12
            if cmd == 74:
                self.chain = {1: self.chain, 2: 1, 3: 0}.get(a[0], self.chain)
                return [a[0], 0, 0, self.chain]
            if cmd == 2 and a[0] == 0:
                return [0, a[1], *v14(self.params.get((self.sel, a[1]), 0))]
            return super().req(cmd, args, timeout)

        def modules(self): return None
        def pack_state(self): return None
        def send(self, m):
            self.sent.append(m)
            if m.type == "note_on":
                self.note_t = clk["t"]
        def stats(self, reset=False): return {"worst_us": 1500, "late": 0}

        def trk_off(self, mask=None):
            return {"arena": 100000, "used": 60000, "peak": 70000, "failures": 0, "state_bytes": [11000, 960, 960, 960], "blocks_waited": 0, "voices": [1, 0, 0, 0]}
        def __getattribute__(self, k):
            if k == "fx":
                fx_ = object.__getattribute__(self, "_fx")
                if not uses_when_playing:
                    return fx_
                d = object.__getattribute__(self, "__dict__")
                ch = d.get("chain") or (pcs.get("clk") is not None and pcs["clk"].t1 is None)
                return [dict(x, uses=uses_when_playing.get(x["id"], x["uses"]) if ch else x["uses"]) for x in fx_]
            return object.__getattribute__(self, k)

        def __setattr__(self, k, v):
            object.__setattr__(self, "_fx" if k == "fx" else k, v)
    u = RunU(fw)
    u.note_t = None
    return u


def shimmer_mock_run(S, Q, LoadU, fw, levels, want, during=None, before=False, clock="int", quiet="settles", ctl_floor=0.0005):
    """shimmer_hold.main on a fake unit (every command the run sends), a fake guard, fake recorders (the tail's level per capture from `levels`;
    the quiet before a control settling at -66 dBFS or still falling 1 dB a second; a control's floor `ctl_floor` before its note, 0.05 after),
    a fake clock (and for ext a fake PcClock): the rows, the controls, the state's parts, the verdict, the marker gone"""
    import capture as C
    fx = [{"id": 1, "kind": 1, "state": 7, "uses": 0}, {"id": 2, "kind": 2, "state": 7, "uses": 0}, {"id": 3, "kind": 3, "state": 7, "uses": 0}]
    n5_ = lambda v: [(v >> (7 * j)) & 127 for j in range(5)]

    clk = {"t": 0.0}
    caps = {"n": 0, "quiet": 0}
    pcs = {}
    u = mock_run_unit(LoadU, fw, clk, pcs, fx)

    class FakePcClock:
        """48 clocks a second of the fake clock, each one received (CLOCK_STATS' pulses = sent)"""
        def __init__(self, send):
            self.gap_max_ms, self.stop_, self.t0, self.t1 = 21.0, threading.Event(), None, None

        def start(self):
            self.t0 = clk["t"]; pcs["clk"] = self

        def stop(self):
            self.t1 = clk["t"]

        @property
        def sent(self):
            return int(((self.t1 if self.t1 is not None else clk["t"]) - self.t0) * 48) if self.t0 is not None else 0

    class Rec:
        def __init__(self, path, source="usb", seconds=None):
            self.src, self.t0, self.path = source, clk["t"], str(path)

        def start(self): return self

        def stop(self):
            rate = 44100 if self.src == "usb" else 48000
            n = int((clk["t"] - self.t0 + 0.3) * rate)
            rng = np.random.default_rng(caps["n"])
            if self.src == "usb":
                caps["n"] += 1
                base = os.path.basename(self.path)
                if "-quiet" in base:
                    caps[base] = caps.get(base, 0) + 1          # (each control's quiet: from the stop, falling 1 dB a second when not settling)
                    x = rng.normal(0, 0.0005 if quiet == "settles" else 0.05 * 10 ** (-caps[base] / 20), n)
                elif "control" in base:
                    t_note = (u.note_t or clk["t"]) - self.t0
                    x = np.where(np.arange(n) / rate < t_note, rng.normal(0, ctl_floor, n), rng.normal(0, 0.05, n))
                else:
                    k = int(base.split("-t")[-1][:2])
                    if during and not before and k == 1:
                        fp.add(during[0], during[1], start=7000)
                    x = rng.normal(0, levels[k], n)
                return np.stack([x, x], axis=1), rate
            return np.stack([rng.normal(0, 0.05, n)] * 2, axis=1), rate

    class FG:
        def __init__(self, tool, out, label, backup=True):
            self.tool, self.u, self.done, self.left, self.on_restore, self.always, self.backup, self.verified = tool, None, [], [], [], [], None, None

        def preflight(self):
            self.u = u; return u

        def save(self, bank=7):
            self.done.append("saved"); return {"saved": True}

        def restore(self):
            for _, f in self.on_restore:
                f()
            self.verified = {"verify": "ok", "mismatches": []}; return True

        def close(self): pass
    real = (Q.time.monotonic, Q.time.sleep, C.Recorder, UG.Guard, S.WATCH_PROC, S.WATCH_LOCKS, S.WATCH_JUMP, S.MARKER_PATH, S.WATCH_S, Q.PcClock)
    with tempfile.TemporaryDirectory() as d:
        fp = FakeProc(os.path.join(d, "proc"))
        me = os.getpid()
        fp.add(me, ["python3", "tools/hw/soak/shimmer_hold.py", d, "M1"], start=2000)
        fp.add(2511, ["/usr/libexec/jump/jumpconnect", "--service"]); fp.add(300, ["/opt/google/chrome/chrome"], start=500)
        if during and before:
            fp.add(during[0], during[1], start=900)
        marker = os.path.join(d, "oc-soak-running")
        try:
            Q.time.monotonic = lambda: clk["t"]
            Q.time.sleep = lambda x: clk.__setitem__("t", clk["t"] + max(x, 0.001))
            C.Recorder, UG.Guard, Q.PcClock = Rec, FG, FakePcClock
            S.WATCH_PROC, S.WATCH_LOCKS, S.WATCH_JUMP, S.MARKER_PATH, S.WATCH_S = fp.root, (), os.path.join(d, "jump-state.json"), marker, 0.05
            with contextlib.redirect_stdout(io.StringIO()):
                try:
                    rc = S.main([d, "M1", "--minutes", "20", "--period-min", "10", "--warmup-s", "120", "--control-reps", "1", "--clock", clock])
                except SystemExit as e:
                    rc = str(e)
        finally:
            Q.time.monotonic, Q.time.sleep, C.Recorder, UG.Guard, S.WATCH_PROC, S.WATCH_LOCKS, S.WATCH_JUMP, S.MARKER_PATH, S.WATCH_S, Q.PcClock = real
            signal.signal(signal.SIGTERM, signal.SIG_DFL)
        if before:
            return (want == "refused" and isinstance(rc, str) and "not quiet" in rc and "run_tests.sh" in rc and not os.path.exists(marker)
                    and u.sent == [] and not u.params)
        lines = [json.loads(x) for x in open(os.path.join(d, "shimmer-M1.log"))]
        rows = [x for x in lines if "k" in x and "return_db" in x]
        ctl = [x for x in lines if str(x.get("name", "")).startswith("control-")]
        out = lines[-1]
        notes = [(m.type, m.channel, m.note) for m in u.sent]
        parts = set(rows[0]["state"]) if rows else set()
        errs = [k for r in rows for k, v in r["state"].items() if isinstance(v, dict) and "error" in v]
        ok = (rc == 0 and len(rows) == 3 and [r["k"] for r in rows] == [0, 1, 2] and len(ctl) == 2 and not errs
              and {"audio_stats", "arena", "effects_blocks", "fx_table", "reverb"} <= parts
              and rows[0]["state"]["reverb"]["TYPE"] == "SHIMR" and rows[0]["state"]["reverb"]["REV send per track"] == [64] * 4
              and rows[0]["state"]["fx_table"]["reverb_modes"]["id"] == 2 and set(rows[0]["bands_db"]) == {str(f) for f in S.BANDS}
              and set(rows[0]["decay_db"]) == {"0.5", "1.0", "1.5"} and notes == [("note_on", 3, 38), ("note_off", 3, 38)] * 2
              and out["verdict"]["verdict"] == want and out["marker_removed"] and not os.path.exists(marker)
              and (not during or (out["invalid_events"] and out["invalid_events"][0]["pid"] == during[0] and out["verdict"]["data_verdict"] != "INVALID"))
              and (bool(during) != out["pc_quiet"]) and u.chain == 0
              and any(x.get("preflight") == "DESIGN VALID" for x in lines)
              and all(c.get("judgeable") == (quiet == "settles" and ctl_floor < 0.005) for c in ctl)
              and (quiet == "settles" or all(c["quiet"]["seconds"] >= 60 and not c["quiet"]["settled"] for c in ctl))
              and (want != "UNCLEAR" or any("not judgeable" in w for w in out["verdict"]["why"]))
              and (clock != "ext" or (out["verdict"]["all_clocks_received"] is True and all("clock" in r and r["clocks_sent"] > 0 for r in rows)
                                      and u.glob.get(2) == 1)))
        if not ok:
            print("     mock run:", rc, len(rows), len(ctl), errs, parts, notes, out.get("verdict", {}).get("verdict"), out.get("verdict", {}).get("why"), out.get("marker_removed"))
        return ok


NOV23_RUNS = ([-29.1, -29.6, -31.25, -32.17, -26.54, -28.91, -30.43, -27.75, -28.04, -31.82, -27.19, -28.16, -29.31],
              [-31.07, -24.65, -28.7, -32.84, -28.95, -32.68, -28.93, -29.08, -31.17, -30.96, -29.86, -29.32, -30.42])


def q1_return_checks(Q, LoadU, fw):
    """(Round 32, BUILD.md 7.37, the owner's decision of November 24 on Q1's return rule: fixed) the rule and qual_soak.py's 13 captures"""
    if not hasattr(Q, "return_rule"):
        check(False, "Q1 return: qual_soak.py has return_rule (BUILD.md 7.37, the owner's decision of November 24)")
        return
    t = [k / 6 for k in range(13)]
    r1, r2 = (Q.return_rule(r, t) for r in NOV23_RUNS)
    check(r1["ok"] and r2["ok"] and (r1["diff_db"], r1["slope_db_per_h"], r2["diff_db"], r2["slope_db_per_h"]) == (1.76, 0.71, -1.73, -0.64),
          f"Q1 return: Nov 23's two shimmer_hold runs pass (diff {r1['diff_db']} / {r2['diff_db']} dB, slope {r1['slope_db_per_h']} / {r2['slope_db_per_h']} dB/h)")
    check((Q.RETURN_DIFF_DB, Q.RETURN_SLOPE_DB_H, Q.RETURN_MEAN_N) == (4.8, 2.6, 3), "Q1 return: the tolerances 4.8 dB and 2.6 dB/h, means of 3 (fixed)")
    base = NOV23_RUNS[0]
    drop = [r - (6.0 if k >= 9 else 0.0) for k, r in enumerate(base)]
    d = Q.return_rule(drop, t)
    check(not d["ok"], f"Q1 return: a sustained 6 dB drop over the last third of Nov 23's run 1 fails (diff {d['diff_db']} dB, slope {d['slope_db_per_h']} dB/h: {d['why']})")
    step = [-30.0 - (6.0 if k >= 9 else 0.0) for k in range(13)]
    d2 = Q.return_rule(step, t)
    check(not d2["ok"] and len(d2["why"]) == 2, f"Q1 return: the same drop on a flat return fails on both the means and the slope ({d2['why']})")
    tilt = [-30.0 - 2.8 * x for x in t]
    d3 = Q.return_rule([v + (0.9 if k % 2 else -0.9) for k, v in enumerate(tilt)], t)
    check(not d3["ok"] and any("slope" in w for w in d3["why"]), f"Q1 return: a steady 2.8 dB/h tilt fails on its slope ({d3['why']})")
    check(not Q.return_rule(base[:12] + [-180.0], t)["ok"], "Q1 return: a capture at the floor fails")
    # (the review of bffb10c5) a capture that failed as qual_soak keeps it: return_db None, its time, its error -> the rule not judgeable
    kept = [{"name": f"cap-s{k:02d}", "return_db": r, "t_min": 10.0 * k} for k, r in enumerate(base)]
    kept[5] = {"name": "cap-s04", "return_db": None, "dac_silences": 0, "usb_holes": 0, "error": "RuntimeError('arecord ended')", "t_min": 50.0}
    m = Q.return_rule(*Q.return_series(kept))
    check(not m["ok"] and m["judgeable"] is False and m["n"] == 13 and any("not judgeable" in w for w in m["why"])
          and any("not judgeable" in w for w in Q.soak_problems({"late_halves": 0, "dac_silences": 0, "dub_running_at_end": True, "uses_1_every_row": True,
                                                                  "return_rule_ok": False, "return_rule": m, "all_clocks_received": None, "row_errors": 0},
                                                                 {"answering_at_end": "v"}, "int", {"verify": "ok"}, [], True)),
          f"Q1 return: a failed capture (as qual_soak keeps it) makes the rule not judgeable for the run, said in PASS_MARK_fails: {m['why']}")
    # (the review) the DAC-silence scan leaves out the deliberate mute and its tail, and keeps everything before it
    rng = np.random.default_rng(5)
    ra_ = 48000
    xa = np.stack([rng.normal(0, 0.1, 10 * ra_)] * 2, axis=1)
    xa[int(8.0 * ra_):] *= 10 ** (-50 / 20)                          # (the mute at 8 s: a tail sinking toward the floor)
    xin = xa.copy(); xin[int(9.0 * ra_):int(9.0 * ra_) + 96] = 0.0; xin[int(9.0 * ra_) - 96:int(9.0 * ra_)] *= 10 ** (45 / 20); xin[int(9.0 * ra_) + 96:int(9.0 * ra_) + 192] *= 10 ** (45 / 20)
    xout = xa.copy(); xout[int(3.0 * ra_):int(3.0 * ra_) + 96] = 0.0
    xu = np.stack([rng.normal(0, 0.1, 10 * 44100)] * 2, axis=1)
    pin, pout, pall = Q.analyse_pair(xin, ra_, xu, 44100, mute_from_s=8.0), Q.analyse_pair(xout, ra_, xu, 44100, mute_from_s=8.0), Q.analyse_pair(xout, ra_, xu, 44100)
    check(pin["dac_silences"] == 0 and Q.analyse_pair(xin, ra_, xu, 44100)["dac_silences"] >= 1 and pout["dac_silences"] >= 1 and pall["dac_silences"] == pout["dac_silences"] and pin["dac_scan_s"] == 7.95,
          f"Q1 DAC silences: a 2 ms gap in the mute (a silence by the old scan) is not counted ({pin['dac_silences']}), one at 3 s still is ({pout['dac_silences']}), the scan to 7.95 s")
    for label, kw, want in (("flat", {}, True), ("6 dB down over the last third", {"drop_from": 9}, False),
                            ("a capture failing (arecord) at 40 minutes: the row kept, the rule not judgeable", {"raise_at": 4}, "unjudgeable"),
                            ("a DAC silence in one capture's playing part: still a fail", {"gap_outside": 6}, "dac")):
        attempt(f"Q1 return: qual_soak.py's run on a fake unit takes 13 captures in 120 minutes; {label}",
                lambda kw=kw, want=want: q1_mock_run(Q, LoadU, fw, want=want, **kw))


def q1_mock_run(Q, LoadU, fw, drop_from=None, want=True, raise_at=None, gap_outside=None):
    """qual_soak.main --fx REV --clock int, 120 minutes on a fake unit, guard, recorders, clock and /proc; the k-th return capture's level from
    Nov 23's run 1 (6 dB lower from capture drop_from on); every capture's AUDIO4c with a 2 ms gap in its mute (not a silence), capture
    gap_outside with one at 3 s too (a silence); capture raise_at's USB recorder failing -> 13 captures, the rule as `want`"""
    import capture as C
    import types
    fx = [{"id": 1, "kind": 1, "state": 7, "uses": 0}, {"id": 2, "kind": 2, "state": 7, "uses": 0}, {"id": 3, "kind": 3, "state": 7, "uses": 0}]
    clk, pcs, ncap = {"t": 0.0}, {}, {"n": 0}
    u = mock_run_unit(LoadU, fw, clk, pcs, fx, uses_when_playing={1: 1, 2: 1})

    class Rec:
        def __init__(self, path, source="usb", seconds=None):
            self.src, self.t0, self.path = source, clk["t"], str(path)

        def start(self): return self

        def stop(self):
            rate = 44100 if self.src == "usb" else 48000
            n = int((clk["t"] - self.t0 + 0.3) * rate)
            rng = np.random.default_rng(len(self.path))
            lev = 0.05
            if self.src == "audio4c" and "-cap-" in os.path.basename(self.path):
                x = rng.normal(0, lev, n)
                x[int(9.0 * rate):] *= 10 ** (-40 / 20)
                x[int(9.0 * rate):int(9.0 * rate) + 96] = 0.0
                if gap_outside is not None and ncap["n"] == gap_outside:
                    x[int(3.0 * rate):int(3.0 * rate) + 96] = 0.0
                return np.stack([x, x], axis=1), rate
            if self.src == "usb" and "-cap-" in os.path.basename(self.path):
                k = ncap["n"]; ncap["n"] += 1
                if k == raise_at:
                    raise RuntimeError("mock: arecord on hw:FM1,0 ended")
                db_ = NOV23_RUNS[0][min(k, 12)] - (6.0 if drop_from is not None and k >= drop_from else 0.0)
                lev = 10 ** (db_ / 20)
            x = rng.normal(0, lev, n)
            return np.stack([x, x], axis=1), rate

    class FG:
        def __init__(self, tool, out, label, backup=True):
            self.tool, self.u, self.done, self.left, self.on_restore, self.always, self.backup, self.verified = tool, None, [], [], [], [], None, None

        def preflight(self):
            self.u = u; return u

        def save(self, bank=7):
            self.done.append("saved"); return {"saved": True}

        def restore(self):
            for _, f in self.on_restore:
                f()
            self.verified = {"verify": "ok", "mismatches": []}; return True

        def close(self): pass

    class Pop:
        def __init__(self, *a, **k): pass
        def terminate(self): pass
        def wait(self, timeout=None): return 0
        def kill(self): pass
    real = (Q.time.monotonic, Q.time.sleep, C.Recorder, UG.Guard, Q.subprocess, Q.WATCH_PROC, Q.WATCH_LOCKS, Q.WATCH_JUMP, Q.MARKER_PATH, Q.WATCH_S, sys.argv)
    term0, hup0 = signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGHUP)
    with tempfile.TemporaryDirectory() as d:
        fp = FakeProc(os.path.join(d, "proc"))
        fp.add(os.getpid(), ["python3", "tools/hw/soak/qual_soak.py", d, "Q1M"], start=2000)
        try:
            Q.time.monotonic = lambda: clk["t"]
            Q.time.sleep = lambda x: clk.__setitem__("t", clk["t"] + max(x, 0.001))
            C.Recorder, UG.Guard = Rec, FG
            Q.subprocess = types.SimpleNamespace(Popen=Pop, run=subprocess.run, TimeoutExpired=subprocess.TimeoutExpired)
            Q.WATCH_PROC, Q.WATCH_LOCKS, Q.WATCH_JUMP, Q.MARKER_PATH, Q.WATCH_S = fp.root, (), os.path.join(d, "jump-state.json"), os.path.join(d, "oc-soak-running"), 0.05
            sys.argv = ["qual_soak.py", d, "Q1M", "--clock", "int", "--fx", "REV", "--sample-s", "2"]
            with contextlib.redirect_stdout(io.StringIO()):
                try:
                    rc = Q.main()
                except SystemExit as e:
                    rc = str(e)
        finally:
            (Q.time.monotonic, Q.time.sleep, C.Recorder, UG.Guard, Q.subprocess, Q.WATCH_PROC, Q.WATCH_LOCKS, Q.WATCH_JUMP, Q.MARKER_PATH, Q.WATCH_S, sys.argv) = real
            signal.signal(signal.SIGTERM, term0); signal.signal(signal.SIGHUP, hup0)
        lines = [json.loads(x) for x in open(os.path.join(d, "qual-Q1M.log"))]
        caps = [x for x in lines if str(x.get("name", "")).startswith("cap-")]
        parts = next((x["pass_mark_parts"] for x in lines if "pass_mark_parts" in x), {})
        out = next((x for x in reversed(lines) if "VERDICT" in x), {})
        rule = parts.get("return_rule") or {}
        fails = out.get("PASS_MARK_fails") or []
        rows = [x for x in lines if "interval_late" in x and "t_min" in x]
        ok = (len(caps) == 13 and ncap["n"] == 13 and parts.get("return_captures") == 13 and rule.get("n") == 13 and len(rows) == 11
              and rule.get("times_h", [None])[0] == 0.0 and 1.95 <= rule["times_h"][-1] <= 2.0
              and all(abs(b - a - 1 / 6) < 0.01 for a, b in zip(rule["times_h"][:12], rule["times_h"][1:12]))
              and parts.get("uses_1_every_row") is True and out.get("VERDICT") in ("PASS", "FAIL") and os.path.exists(os.path.join(d, ".trackerignore"))
              and parts.get("row_errors") == 0)
        if want in (True, False):
            ok = ok and parts.get("return_rule_ok") is want and (any("the return rule" in f for f in fails) is (not want)) and parts.get("dac_silences") == 0
        elif want == "unjudgeable":
            bad = [r for r in rows if (r.get("return") or {}).get("error")]
            ok = (ok and rule.get("judgeable") is False and any("not judgeable" in f for f in fails) and parts.get("return_capture_errors") == 1
                  and len(bad) == 1 and bad[0]["return"]["return_db"] is None and "dub" in bad[0] and bad[0]["t_min"] == 40.0)
        elif want == "dac":
            ok = ok and parts.get("dac_silences", 0) >= 1 and any("DAC silences" in f for f in fails) and parts.get("return_rule_ok") is True
        if not ok:
            print("     q1 mock:", rc, len(caps), ncap, len(rows), rule.get("why"), fails, out.get("VERDICT"), parts.get("dac_silences"), parts.get("row_errors"))
        return ok


# ---------------------------------------------------------------------------------------------------- (Round 32, r32-rect) rectest's sheet
class MockPanel:
    """the OC_HW_TEST surface as firmware/src/oc_hw_test.c answers it (hwt_state's bytes, op by op), over a model of what the candidate's
    UI does with it: pages by index (titles; an index the firmware refuses answers rc 1), the pattern's sheet opened by OCT+ held 700 ms,
    one row a UI frame whatever the knob's count (ui_popup.c sheet_input), the rows' words (seq_tools.c, ui_input.c), Clear pattern's
    question (cf_refused: NOTHING TO CLEAR on an empty bank), and the recorded notes op 6 reads. A fake clock: frames every 20 ms of it"""
    BUTTONS = {"FX": 2, "SCL": 3, "ENV": 4, "LFO": 5, "EDIT": 6, "GLO": 7, "HOME": 8, "SAVE": 9, "ARP": 10, "SEQ": 11, "PLAY": 12, "REC": 13, "OCT-": 0, "OCT+": 1}
    KNOBS = [(0, 1), (1, 1), (6, 1), (2, 1), (3, 1), (4, 1), (5, 1)]          # (surface.log of Nov 27: SELECT ALGORITHM PRESETS K1..K4)
    WORDS = {"Quantize": "NOTES QUANTIZED", "Shift right": "SHIFTED RIGHT", "Shift left": "SHIFTED LEFT", "Reverse": "REVERSED",
             "Copy lane": "LANE COPIED", "Paste lane": "LANE PASTED"}

    def __init__(self, rows, clock, lose=(), skip_detent=None, motion=0):
        self.rows, self.clock, self.lose, self.skip_detent = list(rows), clock, list(lose), skip_detent
        self.titles = {i: f"PAGE {i}" for i in range(100)}
        self.titles.update({22: "LFO 2", 56: "TRACKER", 57: "GRID", 19: "ENV"})
        self.hidden = {30, 31, 57}
        self.page, self.home, self.msg, self.forced = 127, True, "LOADED", set()
        self.enc = [0] * 7
        self.sheet, self.sel, self.confirm = False, 0, None
        self.t_last, self.oct_t0, self.oct_held_fired = clock["t"], None, False
        self.recorded = {}                                # step -> [(note, vel, on, dur, ex)]
        self.steps = {}                                   # step -> notes (the bank's written steps)
        self.motion, self.log, self.page_reqs, self.detents = motion, [], 0, 0
        self.cursor, self.tk_col, self.tk_fx, self.flags = 0, 0, 0, {}  # (TRACKER: KNOB 1 the step, 2 the column, 3 the effect, 4 SLIDE on the cursor's step)

    def say(self, w): self.msg = w

    def frames(self):
        while self.clock["t"] - self.t_last >= 0.02:
            self.t_last += 0.02
            self.frame()

    def frame(self):
        k1, k2, k3, k4 = self.enc[2], self.enc[3], self.enc[4], self.enc[5]; self.enc = [0] * 7
        if not self.sheet and not self.home and self.titles[self.page] == "TRACKER":
            self.cursor = (self.cursor + k1) % 64
            self.tk_col = max(0, min(5, self.tk_col + k2)); self.tk_fx = max(0, min(5, self.tk_fx + k3))
            if k4 and self.tk_col == 5 and self.tk_fx == 4:
                self.flags[self.cursor] = (self.flags.get(self.cursor, 0) | 2) if k4 > 0 else (self.flags.get(self.cursor, 0) & ~2)
        if self.sheet and k2:
            self.sel = max(0, min(len(self.rows) - 1, self.sel + (1 if k2 > 0 else -1)))
        if 1 in self.forced and self.oct_t0 is not None and not self.oct_held_fired and self.clock["t"] - self.oct_t0 > 0.7:
            self.oct_held_fired = True
            if not self.home and self.titles[self.page] == "TRACKER":
                self.sheet, self.sel = True, 0           # (sheet_open: pop.sel = 0)

    def oct_tap(self):
        if self.confirm:
            if self.confirm == "Clear pattern":
                self.recorded.clear(); self.steps.clear(); self.say("PATTERN CLEARED")
            elif self.confirm == "Clear motion":
                self.motion = 0; self.say("MOTION CLEARED")
            self.confirm = None
            return
        if self.sheet:
            r = self.rows[self.sel]; self.sheet = False
            self.log.append(r)
            if r == "Clear pattern":
                if not self.recorded and not self.steps: self.say("NOTHING TO CLEAR")
                else: self.confirm = r
            elif r == "Clear motion":
                if not self.motion: self.say("NOTHING TO CLEAR")
                else: self.confirm = r
            else:
                if r in ("Shift right", "Shift left") and self.recorded:
                    d = 1 if r == "Shift right" else -1
                    self.recorded = {(k + d) % 64: v for k, v in self.recorded.items()}
                self.say(self.WORDS.get(r, r.upper()))

    def state(self, op, rc):
        m = sum(1 << i for i in self.forced)
        out = [op, rc] + [(m >> (7 * j)) & 127 for j in range(6)] + [self.page if not self.home else 127, 8, 0]
        out += [3, 5] + list(self.msg.encode()) + [0]
        out += [self.BUTTONS[l] for l in ("FX", "SCL", "ENV", "LFO", "EDIT", "GLO", "HOME", "SAVE", "ARP", "SEQ", "PLAY", "REC", "OCT-", "OCT+")]
        for e, d in self.KNOBS: out += [e, d]
        fxv = (b"ON" if self.flags.get(self.cursor, 0) & 2 else b"OFF") if self.tk_fx == 4 else b"OFF"
        out += list(("HOME" if self.home else self.titles[self.page]).encode()) + [0] + [self.cursor, self.tk_col, self.tk_fx] + list(fxv) + [0, self.cursor]
        return out

    def req(self, cmd, args=(), timeout=3.0):
        self.frames()
        a = list(args)
        if cmd == 30:
            st = self.steps.get(a[1], ())
            return [a[0], a[1], len(st)] + list(st) + [0] * (4 - len(st)) + [0, self.flags.get(a[1], 0), 100, 0, 0, 0]
        if cmd == 27:
            return [a[0] if a else 0]
        assert cmd == 108, cmd
        for i, (op, arg) in enumerate(self.lose):
            if a[0] == op and (arg is None or a[1:2] == [arg]):
                self.lose.pop(i)
                raise TimeoutError(f"mock: the reply to 108 {a} lost")
        op, rc = a[0], 0
        if op == 1:
            self.forced.add(a[1])
            if a[1] == 1: self.oct_t0, self.oct_held_fired = self.clock["t"], False
        elif op == 2:
            self.forced.discard(a[1])
            if a[1] == 1:
                if not self.oct_held_fired: self.oct_tap()
                self.oct_t0 = None
        elif op == 3:
            self.detents += 1
            if self.skip_detent is not None and self.detents == self.skip_detent:
                pass                                     # (a detent the scan did not take)
            else:
                self.enc[a[1]] += (a[2] | a[3] << 7) - 8192
        elif op == 4:
            self.page_reqs += 1
            if a[1] == 127: self.home = True
            elif a[1] in self.titles and a[1] not in self.hidden: self.home, self.page = False, a[1]
            else: rc = 1
        elif op == 6:
            out = self.state(op, 0)
            ev = self.recorded.get(a[2], []) if a[1] == 0 else []
            out.append(len(ev))
            for n, v, on, du, ex in ev:
                out += [n, v, on & 127, (on >> 7) & 127, on >> 14, du & 127, (du >> 7) & 127, du >> 14, ex]
            return out
        return self.state(op, rc)

    def select(self, t): return [t]
    def get_step(self, t, i): return self.req(30, [t, i])[2:]


def S_harm_fallback(R):
    S_ = R.S
    return S_.harm_set(60, 48) == [3 * S_.hz(60)] and any(abs(3 * S_.hz(60) - 6 * S_.hz(48)) < 0.01 for _ in [0])


def S_hz(note):
    return 440.0 * 2 ** ((note - 69) / 12)


def rect_checks():
    """(Round 32, r32-rect: Q2's bench cells of November 27 on the candidate b00462b6) rectest.py's sheet by its rows' names, the pages by
    their titles, the lost reply asked again, every failed row's why, the extras classified; on MockPanel (oc_hw_test.c's replies)"""
    sys.argv = ["rectest.py"]
    import rectest as R
    import hw_test as HT
    rows = R.sheet_rows()
    check(rows == ["Quantize", "Shift right", "Shift left", "Reverse", "Clear pattern", "Clear motion"],
          f"rect: the pattern's sheet's rows from ui_popup.c SHEET_PATTERN: {rows}")
    seqsrc = open(os.path.join(REPO, "firmware", "src", "seq_tools.c")).read()
    check('{"SHIFTED RIGHT", "SHIFTED LEFT", "REVERSED"}' in seqsrc and all(R.ROW_WORD[k] in open(os.path.join(REPO, "firmware", "src", f)).read()
          for k, f in (("Clear pattern", "ui_input.c"), ("Clear motion", "ui_input.c"), ("Quantize", "note_tools.c"))),
          "rect: the rows' words are the firmware's (seq_tools.c DONE, ui_input.c PATTERN CLEARED / MOTION CLEARED, note_tools.c NOTES QUANTIZED)")
    clk = {"t": 0.0}

    def bench(**kw):
        m = MockPanel(kw.pop("rows", rows), clk, **kw)
        srf = HT.Surface.__new__(HT.Surface); srf.u, srf.map = m, HT.parse(m.req(108, [0]))
        return m, srf
    real_sleep = R.time.sleep
    R.time.sleep = HT.time.sleep = lambda x: clk.__setitem__("t", clk["t"] + max(x, 0.0))
    try:
        # the Nov 27 form on the model: KNOB 2 -10 then +4 moves one row each way: Clear pattern runs Shift right (the notice of rec.log)
        m, srf = bench()
        m.recorded = {0: [(36, 100, 0, 32768, 0)], 9: [(60, 100, 16384, 32768, 0)]}
        srf.page(56); srf.press("OCT+"); R.time.sleep(1.1); srf.release("OCT+"); R.time.sleep(0.25)
        srf.turn("K2", -10); R.time.sleep(0.1); srf.turn("K2", 4); R.time.sleep(0.15); srf.tap("OCT+"); R.time.sleep(0.3); srf.tap("OCT+"); R.time.sleep(0.4)
        check(srf.state()["notice"] == "SHIFTED RIGHT" and m.recorded, "rect: the model reproduces Nov 27: the r11 knob counts ran Shift right for Clear pattern, the take left")
        # the rows by name
        for name, word in (("Shift right", "SHIFTED RIGHT"), ("Shift left", "SHIFTED LEFT"), ("Reverse", "REVERSED"), ("Quantize", "NOTES QUANTIZED")):
            m, srf = bench(); m.recorded = {2: [(48, 100, 0, 1 << 16, 0)]}
            r = R.pattern_sheet(srf, m, name)
            check(r["ok"] and r["notice"] == word and m.log == [name], f"rect: {name} by its name: the sheet ran {m.log}, the screen {r['notice']!r}")
        m, srf = bench(); m.recorded = {0: [(36, 100, 0, 32768, 0)], 9: [(60, 100, 16384, 32768, 0)]}; m.steps = {3: (48,)}
        r = R.clear_take(srf, m, None)
        check(r["ok"] and r["notice"] == "PATTERN CLEARED" and r["left_recorded"] == 0 and r["left_steps"] == [] and m.log == ["Clear pattern"],
              f"rect: Clear pattern by its name, its question answered, the bank read back empty: {r.get('why')} {m.log}")
        m, srf = bench(); m.recorded = {0: [(36, 100, 0, 32768, 0)]}; m.msg = "PATTERN CLEARED"
        r = R.clear_take(srf, m, None)
        check(r["ok"] and r["left_recorded"] == 0, "rect: Clear pattern judged by the bank read back when the notice was already PATTERN CLEARED (rec's second replicate)")
        # refusals: the screen says another row
        m, srf = bench(rows=["Copy lane", "Paste lane"] + rows); m.recorded = {2: [(48, 100, 0, 1 << 16, 0)]}
        r = R.pattern_sheet(srf, m, "Shift right")
        check(not r["ok"] and "LANE PASTED" in r["why"], f"rect: a sheet with other rows (the drum grid's): Shift right refused by the screen's word: {r['why']}")
        m, srf = bench(rows=["Quantize", "Shift right", "Shift left", "Clear pattern", "Reverse", "Clear motion"]); m.recorded = {2: [(48, 100, 0, 1 << 16, 0)]}
        r = R.clear_take(srf, m, None)
        check(not r["ok"] and "Reverse ran" in r["why"] and m.log == ["Reverse"] and m.confirm is None and m.recorded,
              f"rect: Clear pattern landing on Reverse: refused at the first OCT+, nothing more pressed, the take kept and said: {r['why']}")
        m, srf = bench(skip_detent=9); m.recorded = {2: [(48, 100, 0, 1 << 16, 0)]}
        r = R.clear_take(srf, m, None)
        check(not r["ok"] and "NOTHING TO CLEAR" in r["why"] and m.log == ["Clear motion"] and m.recorded,
              f"rect: a detent lost on the way back (Clear motion picked): its question refused, nothing cleared, said: {r['why']}")
        # the pages: by title, kept; a lost reply asked again (the ctl run's 108 [4, 22])
        m, srf = bench(lose=[(4, 22)]); m.recorded = {2: [(48, 100, 0, 1 << 16, 0)]}
        r1 = R.pattern_sheet(srf, m, "Shift right"); n1 = m.page_reqs
        r2 = R.pattern_sheet(srf, m, "Shift left"); n2 = m.page_reqs - n1
        check(r1["ok"] and r2["ok"] and srf.timeouts == 1 and r1["page"] == 56 and n2 == 2,
              f"rect: the reply to 108 [4, 22] lost once: asked again, TRACKER found by its title (56) and kept (the next sheet: {n2} page requests, its own and HOME)")
        m, srf = bench(); m.titles[56] = "PAGE 56"; m.titles[61] = "TRACKER"
        check(R.find_page(srf, "TRACKER") == 61, "rect: TRACKER found where the candidate has it, not at a fixed index")
        m, srf = bench(); m.titles = {i: f"PAGE {i}" for i in range(100)}
        try:
            R.open_page(srf, "TRACKER"); said = ""
        except SystemExit as e:
            said = str(e)
        check("no TRACKER page" in said, "rect: no TRACKER page: refused, said")
        # (the lead's call, BUILD.md 7.37) SLIDE on the cell right before the 60's (step 9), read back from the tracker and the step's flags
        m, srf = bench()
        sl = R.set_slide_tracker(srf, m, R.SLIDE_STEP)
        check(R.SLIDE_STEP == 9 and sl["ok"] and sl["cursor"] == 9 and m.flags == {9: 2} and "set_slide_tracker(s, u, cell)" in open(os.path.join(HERE, "rectest.py")).read(),
              f"rect: SLIDE set on step 9 (the cell before the 60 at 10), read back ON with the step's SLIDE flag: {sl} {m.flags}")
        held = [(t, n, d) for t, nn, d in R.PLAN for n in nn if int(t) == R.SLIDE_STEP and t + d > 10.0]
        check(held == [(9.0, 48, 1.4)] and not [1 for t, nn, d in R.PLAN if int(t) == 8],
              f"rect: the 48 recorded in the SLIDE cell (step 9) and held into step 10 where the 60 is, nothing left in step 8 (recording.c :1151, :1163): {held}")
        check(HT.SAFE_OPS == (0, 1, 2, 4, 6, 7) and 3 not in HT.SAFE_OPS and 5 not in HT.SAFE_OPS, "rect: a knob's turn and say state are never asked twice")
    finally:
        R.time.sleep = HT.time.sleep = real_sleep
    # every failed row says why (Nov 27's rec0: every onset matched, the glide 8 of 8, the clear ran Shift right)
    row = {"take": {"ok": True, "armed_after": 0}, "slide_set": {"ok": True}, "play": {"expected": 56, "matched": 56, "missed": [],
           "slide": {"noonset": {"n": 8, "fail": 0, "cell_fail": 0}, "glide": {"n": 8, "fail": 8, "cell_fail": 1}}},
           "voices_after_release": {"sounding": 0, "gated": 0}, "hung": False, "cleared": {"ok": False, "why": "the screen said 'SHIFTED RIGHT' ..."}}
    w = R.rec_why(row, [], row["play"]["slide"], {"glide": [{"ps": 0, "old_leads_before_db": 12.6, "new_leads_after_db": 0.8, "ok": False}]})
    check(len(w) == 2 and "glide: 8 of 8" in w[0] and "new_leads_after_db" in w[0] and "not cleared" in w[1], f"rect: Nov 27's rec row says why: {w}")
    ok_row = dict(row, play=dict(row["play"], slide={"glide": {"n": 8, "fail": 0, "cell_fail": 0}}), cleared={"ok": True})
    check(R.rec_why(ok_row, [], {}, {}) == [], "rect: a replicate with every part ok has no why")
    src = open(os.path.join(HERE, "rectest.py")).read()
    import re
    appends = re.findall(r'rows\.append\(\{"run": [^\n]*(?:\n[^\n]*?){0,2}\}\)', src)
    check(len(appends) >= 4 and all('"why"' in a for a in appends if '"ok"' in a), f"rect: every ctl row with an ok carries its why ({len(appends)} rows read)")
    # (the owner, November 28, BUILD.md 7.37) the glide by its pitch path; the SLIDE cell from the take; ctl on KICK alone
    check(S_harm_fallback(R), "rect: the octave pair defeats the harmonic check: harm_set(60, 48) finds no partial of the 60 the 48 lacks (its fallback is the 48's 6th)")
    rate = 44100

    def saw(path_fn, dur=0.4, t_note=0.2, extra=None):
        t = np.arange(int(dur * rate)) / rate
        f = np.array([S_hz(path_fn((x - t_note) * 1000)) for x in t])
        ph = 2 * np.pi * np.cumsum(f) / rate
        y = sum(np.sin(k * ph) / k for k in range(1, 11)) * 0.1
        if extra is not None: y = y + extra(t)
        return y
    def lin(ms_oct):
        return lambda ms: 48.0 if ms < 0 else min(60.0, 48.0 + 12.0 * ms / ms_oct)
    g46 = R.glide_path(saw(lin(46.0)), rate, 0.2)
    g80 = R.glide_path(saw(lin(80.0)), rate, 0.2)
    jump2 = R.glide_path(saw(lambda ms: 48.0 if ms < 50 else 60.0), rate, 0.2)
    check(g46["ok"] and abs(g46["ms_per_octave"] - 46) < 4 and g46["target_reached_ms"] <= 52, f"rect glide: a 46 ms octave passes: {g46['ms_per_octave']} ms an octave, the 60 at +{g46['target_reached_ms']} ms")
    check(not g80["ok"] and g80["ms_per_octave"] > 55.2, f"rect glide: an 80 ms octave fails its slope: {g80['ms_per_octave']} ms an octave (allowed {g80['allowed']})")
    check(not jump2["ok"], f"rect glide: the 48 held to +50 ms then the 60 (Nov 27 / rec0: no takeover) fails: slope {jump2['ms_per_octave']}, target {jump2['target_reached_ms']}")
    g37 = R.glide_path(saw(lin(37.5)), rate, 0.2); g56 = R.glide_path(saw(lin(57.0)), rate, 0.2)
    check(g37["ok"] and not g56["ok"], f"rect glide: +/-20 %: 37.5 ms passes ({g37['ms_per_octave']}), 57 ms fails ({g56['ms_per_octave']})")
    nov28 = {"rec1": [{"step": 9, "note": 48, "vel": 100, "onset_steps": 0.004, "length_steps": 1.405}, {"step": 10, "note": 60, "vel": 100, "onset_steps": 0.015, "length_steps": 0.493}],
             "rec0": [{"step": 8, "note": 48, "vel": 100, "onset_steps": 0.999, "length_steps": 1.405}, {"step": 10, "note": 60, "vel": 100, "onset_steps": 0.003, "length_steps": 0.499}]}
    c1, i1, w1 = R.slide_cell(nov28["rec1"]); c0, i0, w0 = R.slide_cell(nov28["rec0"])
    check(c1 == 9 and w1 is None and c0 is None and "cell 8" in w0, f"rect: the SLIDE cell from the take: rec1's 48 in cell 9 -> 9; rec0's 48 at 8.999 -> not judgeable ({w0})")
    src = open(os.path.join(HERE, "rectest.py")).read()
    check("set_slide_tracker(s, u, SLIDE_STEP)" not in src and src.index("cell, sinfo, swhy = slide_cell(ev)") < src.index("slide = set_slide_tracker(s, u, cell)"),
          "rect: SLIDE set on the cell the take recorded the 48 in, never the fixed index")
    check(R.rec_verdict([{"judgeable": False, "ok": None}, {"judgeable": True, "ok": True, "play": {"matched": 56, "expected": 56}}]) == "NOT JUDGEABLE"
          and R.rec_verdict([{"judgeable": True, "ok": True, "play": {"matched": 56, "expected": 56}}] * 2) == "PASS"
          and R.rec_verdict([{"judgeable": True, "ok": False, "play": {"matched": 56, "expected": 56}}]) == "FAIL",
          "rect: rec's verdict: a refused take is NOT JUDGEABLE (never PASS or FAIL)")
    kick = lambda bad: {"KICK": {"step": 2, "n": 7, "bad": bad, "ok": bad <= 0}, "HOLD": {"step": 6, "n": 7, "bad": 7, "ok": False}}
    def ctl_rows(bad=0, neg_ok=True):
        rr = [{"run": "take"}]
        for k in ("P0 as recorded", "P1 after SHIFT RIGHT", "P2 after SHIFT LEFT", "P3 after REVERSE"):
            res = kick(bad if k.startswith("P2") else 0)
            judged = {n: v for n, v in res.items() if n in R.CTL_JUDGED}
            why = [n for n, v in judged.items() if v["bad"]]
            rr.append({"run": k, "ok": not why, "why": why})
        rr.append({"run": "after Clear pattern (negative control)", "ok": neg_ok, "why": [] if neg_ok else ["KICK heard"]})
        return rr
    pr = {"KICK": True, "HOLD": False, "DIVE": False, "RISE": False}
    check(R.CTL_JUDGED == ("KICK",) and R.ctl_verdict(ctl_rows(), pr) == "PASS" and R.ctl_verdict(ctl_rows(bad=1), pr) == "FAIL"
          and R.ctl_verdict(ctl_rows(neg_ok=False), pr) == "FAIL" and R.ctl_verdict(ctl_rows(), dict(pr, KICK=False)).startswith("NOT JUDGEABLE")
          and "hands-on list" in R.CTL_LIMIT and "backlog" in R.CTL_LIMIT and "if n in CTL_JUDGED and h >" in src and "if v[\"bad\"]]" in src,
          "rect ctl: PASS on KICK in every pass and the negative control (HOLD's 7 of 7 not judged); one KICK pass missed or the control heard fails; KICK unproven is not judgeable; the limit printed")
    # (the owner, November 28) ctl's early call: the baseline threshold plus EARLY_MARGIN_DB; the heard call unchanged
    dtf = 0.005
    fpp = int(round(R.PASS_S / dtf))
    def trace(bumps):
        """one pass's deviation: (step, dB, frames) bumps on a 0.5 dB floor, both bands alike"""
        d = np.full(fpp, 0.5)
        for st_, db_, n_ in bumps:
            i = int(st_ * R.STEP_S / dtf); d[i:i + n_] = db_
        return np.stack([d, d])
    ref0 = np.zeros((2, fpp))
    thr0 = 3.80
    # Nov 28 q2bench3 P2 pass 6: three frames at -125 .. -115 ms of KICK's step 2 (step 1's onset) at 3.81, 4.49, 4.2 dB; KICK itself at 2.3 step, 7.5 dB
    p26 = trace([(1.0, 3.81, 1), (1.0 + 0.005 / R.STEP_S, 4.49, 1), (1.0 + 0.010 / R.STEP_S, 4.2, 1), (2.3, 7.5, 6)])
    P = np.stack([trace([]), p26])
    old = R.detect(P, ref0, thr0, dtf, {"KICK": 2}, early_margin=0.0)["KICK"]["passes"][0]
    new = R.detect(P, ref0, thr0, dtf, {"KICK": 2})["KICK"]["passes"][0]
    check(R.EARLY_MARGIN_DB == 1.1 and old["early"] and not new["early"] and new["heard"],
          f"rect ctl early: Nov 28's q2bench3 P2 pass 6 (step 1's onset, three frames 3.81 .. 4.49 dB over a 3.80 dB threshold) was EARLY, now not (margin {R.EARLY_MARGIN_DB} dB), KICK heard")
    pe = np.stack([trace([]), trace([(1.3, 6.16, 6)])])
    e = R.detect(pe, ref0, thr0, dtf, {"KICK": 2})["KICK"]
    check(e["passes"][0]["early"] and not e["passes"][0]["heard"] and not e["ok"],
          "rect ctl early: a KICK truly a step early (the weakest real KICK's 6.16 dB, at 1.3 step) is still EARLY and fails")
    hb = R.detect(np.stack([trace([]), trace([(2.3, 4.2, 3)])]), ref0, thr0, dtf, {"KICK": 2})["KICK"]["passes"][0]
    check(hb["heard"], "rect ctl: the heard call unchanged (three frames over the baseline threshold, no margin)")
    # the extras: inside a played note's span (a held low note re-triggering the detector) or outside
    sent = [{"step": 0.0, "note": 36, "at": 0.0}, {"step": 9.0, "note": 48, "at": 9.0}]
    st = R.STEP_S
    ons = [0.0, 0.1 * st, 0.3 * st, 9.0 * st, 9.5 * st, 10.3 * st, 5.0 * st, 16 * st, 16.2 * st]
    e = R.extra_where(ons, 0.0, sent, 2)
    check(e["inside_played_notes"] == 5 and e["outside"] == 1 and e["outside_at_steps"] == [5.0] and e["inside_by_note"] == {36: 3, 48: 2},
          f"rect: the extras placed: inside a played note's sounding span or outside ({e})")


if __name__ == "__main__":
    sys.exit(main())
