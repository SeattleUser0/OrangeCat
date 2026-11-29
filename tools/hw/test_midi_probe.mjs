// SPDX-License-Identifier: GPL-3.0-only
// Copyright (C) 2026 Kerem Kilic (Ellic Studio)
//
// (Round 32, r32-ret) tools/hw/midi_probe.mjs, the plumbing of cdp_install.mjs --midi-probe, against a mock Web MIDI (no Chrome, no unit):
//  1. the page script keeps what requestMIDIAccess returns (the same object, the same rejection), adds listeners without touching onstatechange;
//  2. a snapshot lists the page's accesses, the held and a fresh probe access (id, name, state, connection) and drains the statechange events; no port opened, nothing sent;
//  3. the kernel's view from /proc/asound/seq/clients, else `aconnect -l`;
//  4. the loop writes one JSON line a look into the file and stops; cdp_install.mjs takes --midi-probe as a flag and injects the script before the page loads.
import assert from "node:assert/strict";
import vm from "node:vm";
import { mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve } from "node:path";
import { PAGE_SCRIPT, SNAPSHOT_EXPR, parseSeqClients, parseAconnect, kernelView, startProbe } from "./midi_probe.mjs";

// Web MIDI's port classes: onmidimessage an accessor of MIDIInput.prototype (as Blink has it), send() a method of MIDIOutput.prototype
class MIDIInput { get onmidimessage() { return this._h || null; } set onmidimessage(f) { this._h = f; } deliver(d) { if (this._h) this._h({ data: Uint8Array.from(d) }); } }
class MIDIOutput { send(d) { this.sent.push(Array.from(d)); } }
// a browser: the ports present; every access lists them when granted; fire() sends a statechange to every access (and the page's onstatechange)
const browser = () => {
  const b = { present: [{ id: "app", name: "Orange Cat FM-1 MIDI 1" }], accesses: [], touched: [], deny: false };
  const port = (p, type) => Object.assign(type === "input" ? new MIDIInput() : new MIDIOutput(), { id: p.id + "-" + type, name: p.name, type, state: "connected", connection: "closed", sent: [],
    open() { b.touched.push("open " + p.id); }, close() { b.touched.push("close " + p.id); } });
  b.request = async () => {
    if (b.deny) throw new Error("SecurityError");
    const a = { inputs: new Map(), outputs: new Map(), fns: [], onstatechange: null, addEventListener(k, fn) { if (k === "statechange") this.fns.push(fn); } };
    for (const p of b.present) { a.inputs.set(p.id + "-in", port(p, "input")); a.outputs.set(p.id + "-out", port(p, "output")); }
    b.accesses.push(a); return a;
  };
  b.fire = (state) => { for (const a of b.accesses) { const p = [...a.inputs.values()][0]; p.state = state; const e = { port: p }; a.fns.forEach((f) => f(e)); if (a.onstatechange) a.onstatechange(e); } };
  return b;
};

// 1, 2
{
  const b = browser();
  const ctx = vm.createContext({ navigator: { requestMIDIAccess: b.request }, Date, Promise, String, JSON, MIDIInput, MIDIOutput, Object, Array });
  ctx.window = ctx;
  vm.runInContext(PAGE_SCRIPT, ctx);
  vm.runInContext(PAGE_SCRIPT, ctx);                                       // twice (a reload in the same document): wrapped once
  const mine = await vm.runInContext("navigator.requestMIDIAccess({ sysex: true })", ctx);
  assert.equal(mine, b.accesses[0], "the page gets the very object Chrome returned");
  let pageSaw = 0; mine.onstatechange = () => { pageSaw++; };
  const snap = async () => JSON.parse(JSON.stringify(await vm.runInContext(SNAPSHOT_EXPR, ctx)));
  let s = await snap();
  assert.equal(s.page.length, 1, "one page access");
  assert.deepEqual(s.page[0].inputs, [{ id: "app-input", name: "Orange Cat FM-1 MIDI 1", state: "connected", connection: "closed" }]);
  assert.ok(s.held && s.fresh && s.fresh.inputs.length === 1, "the held and a fresh probe access listed");
  assert.equal(s.page.length, 1, "the probe's own accesses are not counted as the page's");
  b.fire("disconnected");
  s = await snap();
  assert.equal(pageSaw, 1, "the page's onstatechange is still its own");
  assert.deepEqual(s.events.map((e) => e.access + " " + e.state).sort(), ["held disconnected", "page1 disconnected"], "statechange on the page's and the held access: " + JSON.stringify(s.events));
  assert.equal(s.page[0].inputs[0].state, "disconnected");
  assert.equal((await snap()).events.length, 0, "events drained");
  b.present.push({ id: "upd", name: "Orange Cat FM-1 Update MIDI 1" });      // a new device: only a fresh access lists it (this mock adds nothing to old ones)
  s = await snap();
  assert.ok(s.fresh.inputs.some((p) => p.name === "Orange Cat FM-1 Update MIDI 1") && !s.page[0].inputs.some((p) => /Update/.test(p.name)), "the fresh list beside the page's: " + JSON.stringify(s));
  assert.deepEqual(b.touched, [], "no port opened, closed or sent to by the probe");
  // the bytes: the page's handler gets the very event, its getter gives the page's function back; the page's sends go out as they were
  const inp = mine.inputs.get("app-in"), outp = mine.outputs.get("app-out"), got = [];
  const handler = (e) => got.push(e);
  inp.onmidimessage = handler;
  assert.equal(inp.onmidimessage, handler, "the getter gives the page's own handler");
  inp.deliver([0xF0, 0x00, 0x59, 0x11, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 0xF7]);
  outp.send([0xF0, 0x00, 0x32, 0x45, 0x00, 0x00, 0x00, 0x40, 0x7F, 0xF7]);
  assert.equal(got.length, 1, "the page's handler called once"); assert.equal(got[0].data[2], 0x59);
  assert.deepEqual(outp.sent, [[0xF0, 0x00, 0x32, 0x45, 0x00, 0x00, 0x00, 0x40, 0x7F, 0xF7]], "the send went out unchanged");
  s = await snap();
  assert.deepEqual(s.messages.map((m) => [m.dir, m.id, m.name, m.len, m.head.length]), [["in", "app-input", "Orange Cat FM-1 MIDI 1", 15, 12], ["out", "app-output", "Orange Cat FM-1 MIDI 1", 10, 10]], "both logged: " + JSON.stringify(s.messages));
  inp.onmidimessage = null;
  assert.equal(inp.onmidimessage, null, "a handler set to null is null");
  inp.deliver([0xF0, 0xF7]);
  assert.equal((await snap()).messages.length, 0, "no handler: nothing delivered, nothing logged");
  inp.onmidimessage = handler;
  for (let i = 0; i < 450; i++) inp.deliver([0xF0, i & 0x7F, 0xF7]);
  s = await snap();
  assert.ok(s.messages.length === 400 && s.dropped === 50 && got.length === 451, "at most 400 a look, the rest counted, every one still delivered: " + s.messages.length + " " + s.dropped);
  b.deny = true;
  await assert.rejects(vm.runInContext("navigator.requestMIDIAccess({ sysex: true })", ctx), /SecurityError/, "a refusal reaches the page as it was");
  assert.ok((await snap()).error, "the probe's own refusal is logged, not thrown");
}

// 3
{
  // (as the NUC's kernel prints it: "[In/Out]" after the caps, the subscriptions under their port)
  const clients = "Client info\n  cur  clients : 4\n\nClient   0 : \"System\" [Kernel Legacy]\n  Port   0 : \"Timer\" (Rwe-) [In/Out]\n    Connecting To: 142:0\n" +
    "Client  20 : \"Orange Cat FM-1\" [Kernel Legacy]\n  Port   0 : \"Orange Cat FM-1 MIDI 1\" (RWeX) [In/Out]\n    Connecting To: 128:0[real:0], 142:0\n    Connected From: 129:11\n" +
    "  Input pool :\n    Pool size          : 200\n";
  assert.deepEqual(parseSeqClients(clients)[1], { client: 20, name: "Orange Cat FM-1", kind: "Kernel Legacy", ports: [{ port: 0, name: "Orange Cat FM-1 MIDI 1", caps: "RWeX", to: ["128:0", "142:0"], from: ["129:11"] }] });
  assert.deepEqual(parseSeqClients(clients)[0].ports[0].to, ["142:0"]);
  const acon = "client 0: 'System' [type=kernel]\n    0 'Timer           '\nclient 24: 'Orange Cat FM-1 Update' [type=kernel,card=1]\n    0 'Orange Cat FM-1 Update MIDI 1'\n";
  assert.deepEqual(parseAconnect(acon)[1], { client: 24, name: "Orange Cat FM-1 Update", kind: "type=kernel,card=1", ports: [{ port: 0, name: "Orange Cat FM-1 Update MIDI 1" }] });
  const cards = " 0 [PCH            ]: HDA-Intel - HDA Intel PCH\n                      HDA Intel PCH at 0x1\n 1 [FM1            ]: USB-Audio - Orange Cat FM-1\n";
  let v = kernelView((p) => (p.endsWith("clients") ? clients : cards), () => { throw new Error("not run"); });
  assert.equal(v.from, "/proc/asound/seq/clients"); assert.equal(v.seq.length, 2); assert.equal(v.cards.length, 2);
  v = kernelView((p) => { if (p.endsWith("clients")) throw new Error("ENOENT"); return cards; }, (c, a) => { assert.deepEqual([c, a], ["aconnect", ["-l"]]); return acon; });
  assert.equal(v.from, "aconnect -l"); assert.equal(v.seq[1].name, "Orange Cat FM-1 Update");
  v = kernelView(() => { throw new Error("ENOENT"); }, () => { throw new Error("no aconnect"); });
  assert.ok(v.seq === null && v.error && v.cards === null, "nothing to read: said, not thrown");
}

// 4
{
  const file = resolve(mkdtempSync(tmpdir() + "/oc-probe-"), "midi-probe.jsonl");
  let n = 0;
  const ev = async (e) => { assert.equal(e, SNAPSHOT_EXPR); if (++n === 2) throw new Error("context gone"); return { page: [], held: null, fresh: null, events: [] }; };
  const stop = startProbe({ ev, file, browser: 3, every: 5, kernel: () => ({ seq: [], from: "mock" }) });
  await new Promise((r) => setTimeout(r, 60));
  await stop();
  const lines = readFileSync(file, "utf8").trim().split("\n").map((l) => JSON.parse(l));
  const count = lines.length;
  assert.ok(count >= 3, "a line a look: " + count);
  assert.ok(lines.every((l) => l.browser === 3 && l.at && l.kernel.from === "mock"));
  assert.match(lines[1].error, /evaluate: context gone/, "a failed look is a line with its error");
  await new Promise((r) => setTimeout(r, 30));
  assert.equal(readFileSync(file, "utf8").trim().split("\n").length, count, "nothing after stop");
  const cdp = readFileSync(new URL("cdp_install.mjs", import.meta.url), "utf8");
  assert.match(cdp, /\["decline", "ask", "midi-probe", "probe-reload"\]\.includes\(k\)/, "--midi-probe is a flag (takes no value)");
  const inject = cdp.indexOf("Page.addScriptToEvaluateOnNewDocument"), nav = cdp.indexOf('send("Page.navigate"');
  assert.ok(inject > 0 && inject < nav, "the probe's script is in before the page loads");
  assert.ok(/const closeBrowser = async \(\) => \{\n  if \(stopProbe\)/.test(cdp), "the probe stops before its browser closes");
}
console.log("midi probe: the page's accesses kept as they are, the snapshot, the kernel's view, the loop and its file, cdp_install's wiring: passed");
