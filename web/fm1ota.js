// SPDX-License-Identifier: GPL-3.0-only
// Copyright (C) 2026 Kerem Kilic (Ellic Studio)
// Portions Copyright (C) 2026 Leo Kuroshita (@kurogedelic), Hügelton Instruments
//
// The FM-1 USB-MIDI update protocol over WebMIDI (after tools/fm1_install.py).
// Step 1: the running firmware (official
// or Melodee) reads parts of the package and stages the update loader. Step 2:
// the loader reads the whole image and writes it. Both steps are "the device
// asks, we answer": cmd 0x30 read requests on the logical image.

const HS_QUERY = [0xF0, 0x00, 0x32, 0x45, 0x00, 0x00, 0x00, 0x40, 0x7F, 0xF7];
const UPGRADE = [0xF0, 0x22, 0x24, 0x35, 0x7F, 0xF7];
const MAXDATA = 512;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const IS_OTA = (id) => /^ota-/i.test(id.model);
// the update loaders on the handshake: Melodee's own (firmware/loader/loader.c), which writes the
// app area only, and the official one, which writes the whole package including the boot data and
// reports the name in its update record (firmware/src/ota.c). Each package goes only to its own.
export const MELODEE_LOADER = "ota-FM-1_900";
export const STOCK_LOADER = "ota-FM-1_015";

// errors carry a code the pages translate: notfound, model, stopped, noloader, lost, noreturn,
// mismatch (detail: the identity the device reports), badreq, wrongloader (detail: the loader's
// identity), (Round 27) flash (detail: the JEDEC id the unit refused: FLASH NOT SUPPORTED, nothing written). A step-1 error has lastRead: the last image address the running firmware read.
function fail(code, msg, detail = "") { const e = new Error(msg); e.code = code; e.detail = detail; return e; }

export function pack7(data) {
  const out = []; let acc = 0, nb = 0;
  for (const b of data) {
    acc |= b << nb; nb += 8;
    while (nb >= 7) { out.push(acc & 0x7F); acc >>>= 7; nb -= 7; }
  }
  if (nb) out.push(acc & 0x7F);
  return out;
}

export function unpack7(s) {
  const out = []; let acc = 0, nb = 0;
  for (const b of s) {
    acc |= (b & 0x7F) << nb; nb += 7;
    while (nb >= 8) { out.push(acc & 0xFF); acc >>>= 8; nb -= 8; }
  }
  return out;
}

function response(addr, data, fl = 0) {
  const len = data.length;
  const body = [0x00, 0x59, 0x30, (len + 8) & 0xFF, ((len + 8) >> 8) & 0xFF, 0, fl,
    addr & 0xFF, (addr >>> 8) & 0xFF, (addr >>> 16) & 0xFF, (addr >>> 24) & 0xFF,
    len & 0xFF, (len >> 8) & 0xFF, 0, ...data];
  let s = 0;
  for (let i = 6; i < body.length; i++) s += body[i];
  body.push(~s & 0xFF);
  return [0xF0, ...pack7(body), 0xF7];
}

function parseRequest(pkt) {
  if (pkt[0] !== 0xF0 || pkt[pkt.length - 1] !== 0xF7) return null;
  const u = unpack7(pkt.slice(1, -1));
  if (u.length !== 15 || u[0] !== 0 || u[1] !== 0x59 || u[2] !== 0x30) return null;
  let s = 0;
  for (let i = 6; i < 14; i++) s += u[i];
  if ((~s & 0xFF) !== u[14]) return null;
  return { fl: u[6], addr: (u[7] | (u[8] << 8) | (u[9] << 16) | (u[10] << 24)) >>> 0, len: u[11] | (u[12] << 8) | (u[13] << 16) };
}

function parseIdentity(pkt) {
  const d = unpack7(pkt.slice(1, -1));
  if (d.length !== 34 || d[0] !== 0 || d[1] !== 0x59 || d[2] !== 0x11) return null;
  const txt = String.fromCharCode(...d.slice(6, 33)).replace(/\0+$/, "");
  const m = /^([^_]+)_(\d+)$/.exec(txt);
  return m ? { text: txt, model: m[1], version: parseInt(m[2], 10) } : null;
}

// one MIDI in/out pair with a SysEx queue
class Link {
  constructor(input, output) {
    this.input = input; this.output = output; this.q = []; this.waiter = null;
    input.onmidimessage = (ev) => {
      if (ev.data[0] !== 0xF0) return;
      this.q.push(Array.from(ev.data));
      if (this.waiter) { const w = this.waiter; this.waiter = null; w(); }
    };
  }
  get lost() { return this.input.state === "disconnected" || this.output.state === "disconnected"; }
  // false when the port is gone (unplugged): WebMIDI throws on a disconnected output
  send(bytes) {
    try { this.output.send(bytes); return true; } catch (_) { return false; }
  }
  drain() { this.q.length = 0; }
  async read(ms) {
    if (!this.q.length) {
      let tm;
      await Promise.race([new Promise((r) => { this.waiter = r; }), new Promise((r) => { tm = setTimeout(r, ms); })]);
      clearTimeout(tm);
      this.waiter = null;
    }
    return this.q.shift() || null;
  }
  close() { this.input.onmidimessage = null; }
}

async function handshake(link, tries = 3) {
  link.drain();
  for (let t = 0; t < tries; t++) {
    if (!link.send(HS_QUERY)) return null;
    const end = Date.now() + 1000;
    while (Date.now() < end) {
      const p = await link.read(end - Date.now());
      if (!p) break;
      const id = parseIdentity(p);
      if (id) return id;
    }
  }
  return null;
}

// (Round 32, BUILD.md 7.51 addendum) the wait for the new firmware after a finished write, both paths (install, resume). Upgrading 0.15.0 Standard to the Release 3 Nightly
// the unit answered 132 s after the write (the page gave up at 90 s). Before usb_start nothing answers; persist_boot (project.c) runs first: the library group (up_lg_boot,
// at worst the 0.9.1 migration, 66 erases and 352 programs; done long before on a 0.15.0 unit), the settings repair (one save), the record store's move out of the slot's
// 16 sectors and the six low ones (smp_slot.c smp_claim: at worst 56 parts written once, 22 old copies erased; with ota_boot_cleanup's 5 sectors about 84 erases and 913
// programs), up_boot (the group's table again, reads). pjp_boot is under OC_PJ4_LDR, 0 in this build: not run. In all about 151 erases and 1,282 programs: 5.7 s at the
// Puya maxima (FLASH_CHIPS.md), 140 s at the driver's limits (500 ms, 50 ms). So flash work does not explain the 132 s (host re-enumeration is seconds): most of it is
// firmware time nobody has measured yet. 300 s is a margin over the one measurement, not a derived bound. Before it the page never says "power-cycle"; after it the
// page says so (step "late") and looks LATE_BACK_MS more, so a unit that comes back then still gets its modules in the same press; after that the press ends (noreturn)
// and nothing is written to a unit that appears later until Install is pressed again.
export const FIRST_START_MS = 300000;
export const LATE_BACK_MS = 10 * 60000;
// (Round 32, r32-ret, found on the unit: q4b a1-standard) a press keeps the MIDIAccess it was granted, and Chrome did not add a port a device brought after that: the
// resume (begun with the update loader's port "Orange Cat FM-1 Update") wrote the whole image, the kernel had 0.15.0's "Orange Cat FM-1" 7 s after the write, and the
// page looked at the old access's ports for 15 minutes (the same in 3 of 3 resumes; the "132 s" of the 7.51 addendum was the driver's fresh browser, the unit was back in
// 7 s). Whether a second requestMIDIAccess in the same page lists such a port is not measured yet (tools/hw/cdp_install.mjs --midi-probe records it). A wait
// looks again on every statechange of its access (Chrome's own signal: a port added or back) and once a second; only after REACCESS_MS of looks that matched
// nothing and no port connecting does it ask for a fresh access (reaccess: the page's navigator.requestMIDIAccess), the fallback; later steps use that access.
// Every port a look opened and did not keep is closed again, and so are those of an access that is replaced (Link.close only drops the handler).
export const REACCESS_MS = 10000;
const closePort = async (p) => { try { if (p && typeof p.close === "function") await p.close(); } catch (_) { /* gone already */ } };
export class Updater {
  constructor(access, log, reaccess = null) {
    this.access = access;
    this.log = log || (() => {});
    this.reaccess = reaccess;
  }
  // a fresh MIDIAccess (the ports present now) when the page gave a way to get one; the old one is kept if it fails
  async refresh() {
    if (!this.reaccess) return false;
    let a = null;
    try { a = await this.reaccess(); } catch (_) { /* the access as it was */ }
    if (!a || !a.inputs || !a.outputs || a === this.access) return false;
    for (const p of [...this.access.inputs.values(), ...this.access.outputs.values()]) await closePort(p);
    this.access = a;
    return true;
  }
  now() { return Date.now(); }          // (the tests run the waits on a clock of their own)
  pause(ms) { return sleep(ms); }
  // after a finished write: the new firmware, FIRST_START_MS (step "reboot" said at the start), then step "late" and LATE_BACK_MS more; null if it never answers
  async waitBack(filter, step) {
    const back = await this.waitFor(filter, FIRST_START_MS);
    if (back) return back;
    step("late", Math.round(FIRST_START_MS / 60000));   // (the minutes waited: the page's text says them)
    return this.waitFor(filter, LATE_BACK_MS);
  }

  // every in/out pair with the same port name that answers the handshake
  async find(filter) {
    const outs = [...this.access.outputs.values()];
    for (const input of this.access.inputs.values()) {
      if (input.state === "disconnected") continue;
      if (!/fm-1|orange cat|melodee|felucca|ota|composite|sinco|usb-midi/i.test(input.name || "")) continue;   // never probe other gear
      const output = outs.find((o) => o.name === input.name && o.state !== "disconnected");
      if (!output) continue;
      try { await input.open(); await output.open(); } catch (_) { continue; }
      const link = new Link(input, output);
      const id = await handshake(link, 2);
      if (id && (!filter || filter(id))) return { link, id, name: input.name };
      link.close();
      await closePort(input); await closePort(output);   // (r32-ret) not kept: not left open for the next look to open again
    }
    return null;
  }

  // statechange is the main signal (a look at once, and no fresh access while ports connect); a fresh access only after REACCESS_MS of empty looks without one
  async waitFor(filter, ms) {
    const end = this.now() + ms;
    let since = this.now(), connected = false, wake = null, on = null;
    const listen = (a) => {
      on = (e) => { if (e && e.port && e.port.state === "connected") connected = true; if (wake) { const w = wake; wake = null; w(); } };
      try { if (a.addEventListener) a.addEventListener("statechange", on); else on = null; } catch (_) { on = null; }
    };
    const unlisten = (a) => { try { if (on && a.removeEventListener) a.removeEventListener("statechange", on); } catch (_) { /* */ } on = null; };
    listen(this.access);
    try {
      while (this.now() < end) {
        const dev = await this.find(filter);
        if (dev) return dev;
        await Promise.race([this.pause(1000), new Promise((r) => { wake = r; })]);
        wake = null;
        if (connected) { connected = false; since = this.now(); continue; }
        if (this.now() - since >= REACCESS_MS) {
          const old = this.access;
          if (await this.refresh()) { unlisten(old); listen(this.access); }
          since = this.now();
        }
      }
      return null;
    } finally { unlisten(this.access); }
  }

  // serve read requests until the device asks for one of the finish addresses; stops early
  // when the port disappears (lost: true) instead of waiting out idleMs
  async serve(link, image, finishAddr, idleMs, onProgress) {
    let served = 0, last = Date.now(), lastRead = -1;
    for (;;) {
      const pkt = await link.read(1000);
      if (!pkt) {
        if (link.lost) return { served, finished: false, lost: true, lastRead };
        if (Date.now() - last > idleMs) return { served, finished: false, lastRead };
        continue;
      }
      const r = parseRequest(pkt);
      if (!r) continue;
      last = Date.now();
      if (r.addr >= 0xEE000000 && r.addr < 0xEF000000) {   // (Round 27, FLASH_CHIPS.md: ota.c OTA_NOFLASH | id) the unit's flash part is not one its firmware or loader knows
        const id = (r.addr & 0xFFFFFF).toString(16).toUpperCase().padStart(6, "0");
        throw fail("flash", `FLASH NOT SUPPORTED: the FM-1's flash chip (JEDEC ${id}) is not one this firmware knows; nothing was written`, id);
      }
      if (r.addr === 0xE0000000 || r.addr === 0xF0000000) {
        link.send(response(r.addr, [...new TextEncoder().encode("success"), 0]));
        if (r.addr === finishAddr) return { served, finished: true };
        continue;
      }
      if (r.len > MAXDATA || r.addr + r.len > image.length) throw fail("badreq", `bad request ${r.addr.toString(16)}+${r.len}`);
      lastRead = r.addr;
      await sleep(10);
      if (!link.send(response(r.addr, Array.from(image.subarray(r.addr, r.addr + r.len)), r.fl))) {
        return { served, finished: false, lost: true, lastRead };
      }
      served++;
      if (onProgress) onProgress(served, r.addr);
    }
  }

  // full install: running firmware -> loader -> new firmware; loader: the identity of the
  // package's own loader (MELODEE_LOADER, STOCK_LOADER), any other one gets nothing
  async install(image, product, onStep, loader) {
    const step = onStep || (() => {});
    const dev = await this.find((id) => !IS_OTA(id));
    if (!dev) throw fail("notfound", "FM-1 not found (USB cable, and no other app using it?)");
    const [model] = product.split("_");
    if (dev.id.model !== model) { dev.link.close(); throw fail("model", `the device is ${dev.id.text}, the package is for ${product}`); }
    step("start", dev.id.text);
    dev.link.send(UPGRADE);
    await this.pause(2000);
    const s1 = await this.serve(dev.link, image, 0xE0000000, 8000, (n) => step("verify", n));
    dev.link.close();
    if (!s1.finished) {
      const e = fail(s1.lost ? "lost" : "stopped", `the device ${s1.lost ? "was disconnected" : "stopped"} after ${s1.served} requests: nothing was written`);
      e.lastRead = s1.lastRead;
      throw e;
    }
    step("loader");
    await this.pause(3000);
    const ota = await this.waitFor((id) => id.model === "ota-" + model, 30000);
    if (!ota) throw fail("noloader", "the update loader did not appear. Replug the USB cable and press Install again: the device stays in update mode until it is finished.");
    if (ota.id.text !== loader) {
      ota.link.close();
      throw fail("wrongloader", `the device started ${ota.id.text}, this package goes only to ${loader}: nothing was sent to it`, ota.id.text);
    }
    const s2 = await this.write(ota, image, step);
    if (!s2.finished) throw fail(s2.lost ? "lost" : "stopped", `the loader ${s2.lost ? "was disconnected" : "stopped"} after ${s2.served} requests. Reconnect and press Install again. With boot-protected firmware, power on holding OCT− alone if needed; three short key-light flashes mean update mode.`);
    step("reboot");
    await this.pause(3000);
    const back = await this.waitBack((id) => !IS_OTA(id), step);
    if (!back) throw fail("noreturn", "the device did not come back after the write");
    back.link.close();
    if (back.id.text !== product) throw fail("mismatch", `installed, but the device reports ${back.id.text}`, back.id.text);
    step("done", back.id.text);
    return back.id.text;
  }

  // step 2 with the loader found by find()/waitFor()
  async write(ota, image, step) {
    ota.link.send(UPGRADE);
    await this.pause(2000);
    const s2 = await this.serve(ota.link, image, 0xF0000000, 180000, (n) => step("write", n));
    ota.link.close();
    await closePort(ota.link.input); await closePort(ota.link.output);   // (r32-ret) the loader's pair: it is gone after the write
    return s2;
  }

  // resume: the device is already in update mode -> true when the write finished. Only the
  // package's own loader (identity `loader`) is written to; false if it is not there.
  async resume(image, onStep, product, loader) {
    const model = product && product.split("_")[0];
    const ota = await this.find((id) => id.text === loader);
    if (!ota) return false;
    const step = onStep || (() => {});
    const result = await this.write(ota, image, step);
    if (!result.finished) return false;
    if (product) {
      step("reboot");
      await this.pause(3000);
      const back = await this.waitBack((id) => id.model === model, step);
      if (!back) throw fail("noreturn", "The FM-1 did not return after resuming the write.");
      back.link.close();
      if (back.id.text !== product) throw fail("mismatch", "The FM-1 reports a different firmware after resuming.", back.id.text);
      step("done", back.id.text);
    }
    return true;
  }
}
