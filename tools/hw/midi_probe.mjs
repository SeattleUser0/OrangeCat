// SPDX-License-Identifier: GPL-3.0-only
// Copyright (C) 2026 Kerem Kilic (Ellic Studio)
//
// (Round 32, r32-ret, the review of 3de43aca) cdp_install.mjs --midi-probe: what Chrome's Web MIDI shows while the page installs, beside what the kernel has.
// On the unit (q4b a1-standard) the page's MIDIAccess never listed the update loader nor 0.15.0 after the restart, and a fresh browser did. Whether a second
// requestMIDIAccess in the same page lists a port the first one does not (renderer side) or Chrome never heard of the device (its MidiManager, hot-plug on
// Linux) is not known: this records it, once a second for the whole install, into OUT/midi-probe.jsonl:
//  - every MIDIAccess the page itself was granted ("page" accesses, in order): its inputs and outputs (id, name, state, connection);
//  - a fresh requestMIDIAccess made by the probe that second (listed, then dropped) and one probe access held from the probe's start ("held");
//  - every statechange event on all of those (port id, name, type, state, connection, which access);
//  - the kernel's view: /proc/asound/seq/clients (else `aconnect -l`), read only, and /proc/asound/cards; (q2bench, the probe's second round) with each port's
//    sequencer subscriptions ("Connecting To" / "Connected From": whether Chrome's input client 128 reads the FM-1's port after it re-enumerated);
//  - (q2bench) the bytes: every MIDI message delivered to a handler the page set (input.onmidimessage: the page's Link, OcLink, BackupConnection) and every
//    send() of the page, with the port's id and name, the time, the length and the first bytes ("messages"; at most MSG_CAP a look, the rest counted).
//    The handler is wrapped (the page's own function is called with the same event, the getter gives the page's function back); send() the same.
// It changes nothing the page does: requestMIDIAccess is wrapped only to keep a reference to what it returns (the same object, the same errors), and the
// listeners are added with addEventListener (the page's onstatechange stays its own). The probe never opens a port and never sends.
import { appendFileSync, readFileSync } from "fs";
import { execFileSync } from "child_process";

// injected with Page.addScriptToEvaluateOnNewDocument, before the page's own script
export const MSG_CAP = 400;
export const PAGE_SCRIPT = `(() => {
  if (!navigator.requestMIDIAccess || window.__ocMidiProbe) return;
  const P = window.__ocMidiProbe = { page: [], held: null, events: [], orig: navigator.requestMIDIAccess.bind(navigator) };
  const watch = (acc, label) => {
    try {
      acc.addEventListener("statechange", (e) => { const p = e.port || {};
        P.events.push({ t: Date.now(), access: label, id: p.id, name: p.name, type: p.type, state: p.state, connection: p.connection }); });
    } catch (_) {}
    return acc;
  };
  navigator.requestMIDIAccess = function (...a) {
    return P.orig(...a).then((acc) => { if (!P.page.includes(acc)) { P.page.push(acc); watch(acc, "page" + P.page.length); } return acc; });
  };
  P.watch = watch;
  P.messages = []; P.dropped = 0;
  const note = (port, dir, data) => {
    if (P.messages.length >= ${MSG_CAP}) { P.dropped++; return; }
    const d = Array.from(data || []);
    P.messages.push({ t: Date.now(), dir, id: port.id, name: port.name, len: d.length, head: d.slice(0, 12) });
  };
  try {
    const ip = window.MIDIInput && MIDIInput.prototype, dsc = ip && Object.getOwnPropertyDescriptor(ip, "onmidimessage");
    if (dsc && dsc.set && dsc.get) Object.defineProperty(ip, "onmidimessage", { configurable: true, enumerable: dsc.enumerable,
      get() { const h = dsc.get.call(this); return h && h.__ocPage ? h.__ocPage : h; },
      set(fn) {
        if (typeof fn !== "function") return dsc.set.call(this, fn);
        const port = this, w = function (e) { note(port, "in", e && e.data); return fn.call(this, e); };
        w.__ocPage = fn; dsc.set.call(this, w);
      } });
    const op = window.MIDIOutput && MIDIOutput.prototype, send = op && op.send;
    if (send) op.send = function (data, ...rest) { note(this, "out", data); return send.call(this, data, ...rest); };
  } catch (_) {}
})();`;

// evaluated once a second (awaitPromise, returnByValue): {page: [{inputs, outputs}], held, fresh, events}
export const SNAPSHOT_EXPR = `(async () => {
  const P = window.__ocMidiProbe;
  if (!P) return { error: "no probe in the page (no Web MIDI?)" };
  const list = (acc) => acc ? { inputs: [...acc.inputs.values()].map(one), outputs: [...acc.outputs.values()].map(one) } : null;
  const one = (p) => ({ id: p.id, name: p.name, state: p.state, connection: p.connection });
  let fresh = null, error = null;
  try {
    if (!P.held) P.held = P.watch(await P.orig({ sysex: true }), "held");
    fresh = list(await P.orig({ sysex: true }));
  } catch (e) { error = String(e && e.message || e); }
  const events = P.events.splice(0), messages = P.messages.splice(0), dropped = P.dropped; P.dropped = 0;
  return { page: P.page.map(list), held: list(P.held), fresh, events, messages, dropped, ...(error ? { error } : {}) };
})()`;

// /proc/asound/seq/clients: "Client  24 : \\"Orange Cat FM-1\\" [Kernel]" followed by its "  Port   0 : \\"Orange Cat FM-1 MIDI 1\\" (RWeX)" lines
export function parseSeqClients(text) {
  const clients = [];
  for (const line of String(text || "").split("\n")) {
    let m = /^Client\s+(\d+)\s*:\s*"([^"]*)"\s*\[([^\]]*)\]/.exec(line);
    if (m) { clients.push({ client: +m[1], name: m[2], kind: m[3], ports: [] }); continue; }
    m = /^\s+Port\s+(\d+)\s*:\s*"([^"]*)"\s*\(([^)]*)\)/.exec(line);
    if (m && clients.length) { clients[clients.length - 1].ports.push({ port: +m[1], name: m[2], caps: m[3] }); continue; }
    m = /^\s+(Connecting To|Connected From):\s*(.*)$/.exec(line);   // "    Connected From: 128:0, 142:0" (an address may carry "[real:0]" or "[ex]")
    const c = clients[clients.length - 1], p = c && c.ports[c.ports.length - 1];
    if (m && p) p[m[1] === "Connecting To" ? "to" : "from"] = m[2].split(",").map((x) => (/(\d+:\d+)/.exec(x) || [])[1]).filter(Boolean);
  }
  return clients;
}
// `aconnect -l` (input side): "client 24: 'Orange Cat FM-1' [type=kernel,card=1]" and "    0 'Orange Cat FM-1 MIDI 1'"
export function parseAconnect(text) {
  const clients = [];
  for (const line of String(text || "").split("\n")) {
    let m = /^client\s+(\d+):\s*'([^']*)'\s*\[([^\]]*)\]/.exec(line);
    if (m) { clients.push({ client: +m[1], name: m[2], kind: m[3], ports: [] }); continue; }
    m = /^\s+(\d+)\s+'([^']*)'/.exec(line);
    if (m && clients.length) clients[clients.length - 1].ports.push({ port: +m[1], name: m[2] });
  }
  return clients;
}
// the kernel's view, read only; read(path) and run(cmd, args) are given by the tests
export function kernelView(read = (p) => readFileSync(p, "utf8"), run = (c, a) => execFileSync(c, a, { encoding: "utf8", timeout: 2000 })) {
  const v = {};
  try { v.seq = parseSeqClients(read("/proc/asound/seq/clients")); v.from = "/proc/asound/seq/clients"; }
  catch (_) { try { v.seq = parseAconnect(run("aconnect", ["-l"])); v.from = "aconnect -l"; } catch (e) { v.seq = null; v.error = String(e && e.message || e); } }
  try { v.cards = read("/proc/asound/cards").split("\n").filter((l) => /^\s*\d+\s*\[/.test(l)).map((l) => l.trim()); } catch (_) { v.cards = null; }
  return v;
}

// the loop: every `every` ms one line {at, browser, ...snapshot, kernel}; stop() ends it (awaits the look in flight). ev: the page's Runtime.evaluate
export function startProbe({ ev, file, browser, every = 1000, kernel = kernelView, now = () => new Date().toISOString(), append = appendFileSync }) {
  let stopped = false, timer = null, inFlight = Promise.resolve();
  const look = async () => {
    let snap;
    try { snap = await Promise.race([ev(SNAPSHOT_EXPR), new Promise((_, j) => setTimeout(() => j(new Error("no answer in 5 s")), 5000))]); } catch (e) { snap = { error: "evaluate: " + String(e && e.message || e) }; }
    append(file, JSON.stringify({ at: now(), browser, ...(snap || { error: "no value" }), kernel: kernel() }) + "\n");
  };
  const tick = () => { if (stopped) return; inFlight = look().finally(() => { if (!stopped) timer = setTimeout(tick, every); }); };
  tick();
  return async () => { stopped = true; clearTimeout(timer); await inFlight; };
}
