// SPDX-License-Identifier: GPL-3.0-only
// Where the unit's loader puts a module: a port of firmware/src/oc_module.c's planner (oc_mod_plan for an engine module, oc_fxmod_plan for an effect or models module),
// so the installer page's room meter says what the unit will do, not 18 minus what is installed. tests: web/test_place.mjs runs this against the C planner
// (tests/plan_oracle.c, the loader's own functions) over random and edge unit states and fails on any disagreement.
//
// A unit state is 18 starts (the loader's start table: start numbers 0..17, their sectors from 0xC8000 are OC_SECT) plus lowOk (the six sectors below 0xC8000, starts 12..17,
// are the module area's only once the unit says so) and nfxmod (the Effects table's entries in use). A start: {state, kind, mid, engine, length}; state 7 = ok.
// (everything is inside one function: the page's script is these library files joined, so no helper name may be a global)
export const PLACE = (() => {
// (option A, FLASH_MAP_R3.md 10) two places: the area (starts 0..17) and, on a unit that has it, the tail region (starts 18..20: sectors -58..-56 from 0xC8000, flash 0x8E000..0x90FFF;
// OC_TAIL sectors from OC_TAIL_REL: round 23 gave the firmware the fourth sector, 0x8D000).
// A state has 18 starts or 21 (s.starts.length); a span and every overlap are inside one place; an effect or models module tries the tail first (oc_module.c OC_FX_ORDER).
const OC_TAIL = 3, OC_TAIL_REL = -58, OC_TAIL_S0 = OC_TAIL_REL + 6;
const OC_SECT = [0, 6, 4, 1, 2, 3, 5, 7, 8, 9, 10, 11, -1, -2, -3, -4, -5, -6, ...Array.from({ length: OC_TAIL }, (_, k) => OC_TAIL_REL + k)];
const OC_STARTS = 18, OC_AREA = 18, OC_BASE = 6, OC_FX_TABLE = 8, OC_FX_MAX = 8;
const OC_FX_ENGINE = 0xFFFF;
const ENG_GEO = { 14: { sectors: 6, starts: 0x03 }, 19: { sectors: 8, starts: 0x05 }, 7: { sectors: 4, starts: 0x03 },   // SHAPES, the Prophet, WHEEL (oc_mod_geo)
  23: { sectors: 4, starts: 0x03 }, 25: { sectors: 4, starts: 0x03 }, 28: { sectors: 4, starts: 0x03 }, 29: { sectors: 4, starts: 0x03 }, 32: { sectors: 6, starts: 0x05 },   // (wave-engine) WAVE   // (engines-b, OC_ENGINE_MODS) X0X303, SUPERSAW, BRASS, MIXTUR
  24: { sectors: 1, starts: 0x03 }, 26: { sectors: 2, starts: 0x03 }, 27: { sectors: 1, starts: 0x03 }, 30: { sectors: 3, starts: 0x03 } };   // (engines-ship) FMBELL, DDDD, AETHER, ARC
const ENG_GEO_TAIL = { ...ENG_GEO, 7: { sectors: 1, starts: 0x3FFFF },     // (option A) a unit with the tail region: WHEEL re-cut to one sector, any start of the area
  23: { sectors: 3, starts: 0x3FFFF }, 25: { sectors: 1, starts: 0x3FFFF }, 28: { sectors: 4, starts: 0x3FFFF }, 29: { sectors: 2, starts: 0x3FFFF }, 32: { sectors: 6, starts: 0x3FFFF },   // (engines-b) the four re-cut as WHEEL is
  24: { sectors: 1, starts: 0x3FFFF }, 26: { sectors: 2, starts: 0x3FFFF }, 27: { sectors: 1, starts: 0x3FFFF }, 30: { sectors: 3, starts: 0x3FFFF } };   // (engines-ship) FMBELL, DDDD, AETHER, ARC
const geoOf = (s, engine) => (s.starts.length > OC_STARTS ? ENG_GEO_TAIL : ENG_GEO)[engine];
const MD = { EMPTY: 0, CRASHED: 5, NOSLOT: 6, OK: 7 };
const sec = (i) => OC_SECT[i] + OC_BASE;
const nsec = (len) => Math.floor((len + 0xFFF) / 0x1000);
const usable = (s, i) => s.starts[i].state === MD.OK || s.starts[i].state === MD.CRASHED || s.starts[i].state === MD.NOSLOT;
const nst = (s) => s.starts.length;
const place = (s, v) => v >= 0 && v < OC_AREA ? 0 : nst(s) > OC_STARTS && v >= OC_TAIL_S0 && v < OC_TAIL_S0 + OC_TAIL ? 1 : -1;
const spanOk = (s, c, n) => n >= 1 && n <= OC_AREA && place(s, sec(c)) >= 0 && place(s, sec(c) + n - 1) === place(s, sec(c));
const low = (v) => v >= 0 && v < OC_BASE;
const startOk = (s, i) => place(s, sec(i)) >= 0 && (!low(sec(i)) || !!s.lowOk);
const fxOrder = (s, k) => { const t = nst(s) - OC_STARTS; return k < t ? OC_STARTS + k : k - t; };
const overlap = (i, ni, j, nj) => sec(i) < sec(j) + nj && sec(j) < sec(i) + ni;
const reach = (s, j) => { const g = geoOf(s, s.starts[j].engine); const n = g ? g.sectors : nsec(s.starts[j].length); return n || 1; };
const has = (s, i, engine) => usable(s, i) && s.starts[i].engine === engine;
const fxHas = (s, i, mid) => usable(s, i) && !!s.starts[i].kind && s.starts[i].mid === mid;
const idMax = (mid) => ((mid & ~0xFF) >>> 0) === 0x4D00 ? OC_AREA : OC_FX_MAX;

function planEngine(s, engine) {
  const g = geoOf(s, engine);
  if (!g) return -1;
  const allowed = (c) => c < nst(s) && ((g.starts >> c) & 1) && spanOk(s, c, g.sectors) && startOk(s, c);
  const blocker = (c) => { for (let j = 0; j < nst(s); j++) if (usable(s, j) && s.starts[j].engine !== engine && overlap(c, g.sectors, j, reach(s, j))) return j; return -1; };
  const own = (c) => { for (let j = 0; j < nst(s); j++) if (has(s, j, engine) && overlap(c, g.sectors, j, reach(s, j))) return true; return false; };
  if (nst(s) > OC_STARTS) { const c = besideBest(s, g.sectors, (k) => k, (c) => allowed(c) && blocker(c) < 0 && !own(c)); if (c >= 0) return c; }
  else {
  for (let c = 0; c < nst(s); c++) if (allowed(c) && blocker(c) < 0 && !own(c) && s.starts[c].state === MD.EMPTY) return c;
  for (let c = 0; c < nst(s); c++) if (allowed(c) && blocker(c) < 0 && !own(c) && !usable(s, c)) return c;
  }
  for (let c = 0; c < nst(s); c++) if (allowed(c) && has(s, c, engine)) return c;
  for (let c = 0; c < nst(s); c++) if (allowed(c) && blocker(c) < 0) return c;
  return -1;
}
// (option A) the placement rule of a unit with the tail region (oc_module.c oc_plan_score): of the candidates that stand beside everything, the one that leaves the longest
// free run, then the fewest free runs, then the lowest sector (the tail's first, then the area upward)
function score(s, c, n) {
  const bit = (v) => { const p = place(s, v); return p === 0 ? 1 << v : p === 1 ? 1 << (OC_AREA + v - OC_TAIL_S0) : 0; };
  let occ = s.lowOk ? 0 : (1 << OC_BASE) - 1, run = 0, longest = 0, runs = 0;
  for (let j = 0; j < nst(s); j++) if (usable(s, j)) for (let q = 0; q < reach(s, j); q++) occ |= bit(sec(j) + q);
  for (let q = 0; q < n; q++) occ |= bit(sec(c) + q);
  for (let q = 0; q < OC_AREA + OC_TAIL; q++) {
    if (q === OC_AREA) run = 0;
    if (occ >> q & 1) { run = 0; continue; }
    if (!run++) runs++;
    if (run > longest) longest = run;
  }
  return longest << 8 | (255 - runs);
}
// the planner's first two passes on a unit with the tail: order(k) is the start tried k-th, ok(c) the beside test
function besideBest(s, n, order, ok) {
  for (let pass = 0; pass < 2; pass++) {
    let best = -1, bs = 0;
    for (let k = 0; k < nst(s); k++) { const c = order(k); if (ok(c) && (pass ? !usable(s, c) : s.starts[c].state === MD.EMPTY)) { const sc = score(s, c, n); if (sc > bs || (sc === bs && best >= 0 && sec(c) < sec(best))) { bs = sc; best = c; } } }
    if (best >= 0) return best;
  }
  return -1;
}
function planFx(s, mid, sectors) {
  const max = idMax(mid);
  const room = () => { for (let i = 0; i < nst(s); i++) if (usable(s, i) && s.starts[i].kind && s.starts[i].mid === mid) return true; return s.nfxmod < OC_FX_TABLE; };
  if (!mid || !room()) return -1;
  const allowed = (c) => c < nst(s) && sectors >= 1 && sectors <= max && spanOk(s, c, sectors) && startOk(s, c);
  const blocker = (c) => { for (let j = 0; j < nst(s); j++) if (usable(s, j) && !(s.starts[j].kind && s.starts[j].mid === mid) && overlap(c, sectors, j, reach(s, j))) return j; return -1; };
  const own = (c) => { for (let j = 0; j < nst(s); j++) if (fxHas(s, j, mid) && overlap(c, sectors, j, reach(s, j))) return true; return false; };
  if (nst(s) > OC_STARTS) { const c = besideBest(s, sectors, (k) => fxOrder(s, k), (c) => allowed(c) && blocker(c) < 0 && !own(c)); if (c >= 0) return c; }
  else {
  for (let k = 0; k < nst(s); k++) { const c = fxOrder(s, k); if (allowed(c) && blocker(c) < 0 && !own(c) && s.starts[c].state === MD.EMPTY) return c; }
  for (let k = 0; k < nst(s); k++) { const c = fxOrder(s, k); if (allowed(c) && blocker(c) < 0 && !own(c) && !usable(s, c)) return c; }
  }
  for (let k = 0; k < nst(s); k++) { const c = fxOrder(s, k); if (allowed(c) && fxHas(s, c, mid)) return c; }
  for (let k = 0; k < nst(s); k++) { const c = fxOrder(s, k); if (allowed(c) && blocker(c) < 0) return c; }
  return -1;
}
const emptyState = (lowOk = true, tail = 0) => ({ lowOk, nfxmod: 0, starts: Array.from({ length: OC_STARTS + (tail ? OC_TAIL : 0) }, () => ({ state: 0, kind: 0, mid: 0, engine: 0, length: 0 })) });
const cloneState = (s) => ({ lowOk: s.lowOk, nfxmod: s.nfxmod, starts: s.starts.map((x) => ({ ...x })) });
const countFx = (s) => new Set(s.starts.filter((x, i) => x.state === MD.OK && x.kind).map((x) => x.mid)).size;

// a module of the set: {engine} (SHAPES 14, WHEEL 7, the Prophet 19) or {mid, sectors} (an effect module, the models module 0x4D08). -> the start the loader's planner names, or -1
const plan = (s, m) => m.engine != null ? planEngine(s, m.engine) : planFx(s, m.mid, m.sectors);
const sectorsOf = (s, m) => m.engine != null ? geoOf(s, m.engine).sectors : m.sectors;
// the state after the module is written at start c: its span is its own (anything that overlapped it, a module of the same identity placed beside or in place, junk, is gone), the
// older module of the same identity is erased once the new one reads back good
function apply(s, m, c) {
  const t = cloneState(s), n = sectorsOf(s, m);
  const same = (x) => m.engine != null ? x.state !== MD.EMPTY && !x.kind && x.engine === m.engine : x.state !== MD.EMPTY && x.kind && x.mid === m.mid;
  for (let j = 0; j < nst(s); j++) {
    const x = t.starts[j];
    if (same(x) || (x.state !== MD.OK && x.state !== MD.CRASHED && x.state !== MD.NOSLOT && x.state !== MD.EMPTY && overlap(c, n, j, 1))) t.starts[j] = { state: 0, kind: 0, mid: 0, engine: 0, length: 0 };
  }
  t.starts[c] = m.engine != null ? { state: MD.OK, kind: 0, mid: 0, engine: m.engine, length: n * 0x1000 } : { state: MD.OK, kind: 1, mid: m.mid, engine: OC_FX_ENGINE, length: n * 0x1000 };
  t.nfxmod = countFx(t);
  return t;
}
// the whole set in the page's order: {ok, steps: [{mod, start}], failAt: index or -1, final}
function simulate(s, mods) {
  let t = cloneState(s);
  const steps = [];
  for (let k = 0; k < mods.length; k++) {
    const c = plan(t, mods[k]);
    if (c < 0) return { ok: false, steps, failAt: k, final: t };
    steps.push({ mod: mods[k], start: c });
    t = apply(t, mods[k], c);
  }
  return { ok: true, steps, failAt: -1, final: t };
}
// the sectors of the longest run a new module of the models id could take now (what is left for a pick), and its free sectors
function biggestRun(s, mid = 0x4D08) {
  let best = 0;
  for (let n = 1; n <= OC_AREA; n++) if (planFx(s, mid, n) >= 0) best = n; else if (n > best + 1) break;
  return best;
}
// a unit state from what the page reads (fm1oc.js probeUnit/listUnit): mod {starts[{state, engine, length}], lowOk, sectorOf}, fx {effects[{id, kind, state, start, sectors, resident}]}.
// null when the unit has not been read (no MOD_INFO): the meter then says so and Install reads the unit first.
// (Round 23 review) a unit with THIS page's tail region: exactly the 21 starts of OC_SECT, and the unit's own table (when MOD_INFO carries it) equal to it. Any other count
// above 18 (a hand build with another tail) is NOT a tail unit for the page: it is planned as the area alone, the old way, and nothing is ever taken off it.
function isTailUnit(mod) {
  if (!mod || !mod.starts || mod.starts.length !== OC_SECT.length) return false;
  return !mod.sectorOf || (mod.sectorOf.length === OC_SECT.length && mod.sectorOf.every((v, i) => v === OC_SECT[i]));
}
function fromUnit(unit) {
  if (!unit || !unit.mod || !unit.mod.starts) return null;
  const tail = isTailUnit(unit.mod) ? 1 : 0;                                // (option A) a unit with the tail region reports 21 starts, and (when it sends its table) the page's own sectors
  const s = emptyState(!!unit.mod.lowOk, tail), fx = unit.fx && unit.fx.effects ? unit.fx.effects : [];
  unit.mod.starts.slice(0, s.starts.length).forEach((x, i) => { s.starts[i] = { state: x.state, kind: 0, mid: 0, engine: x.engine === 127 ? OC_FX_ENGINE : x.engine, length: x.length || 0 }; });
  for (const e of fx) {
    if (e.resident || e.start == null || e.start >= s.starts.length) continue;
    const x = s.starts[e.start];
    x.kind = e.kind || 1; x.mid = e.id >>> 0; x.engine = OC_FX_ENGINE; if (!x.length) x.length = (e.sectors || 1) * 0x1000;
  }
  s.nfxmod = fx.filter((e) => !e.resident).length;
  return s;
}
// (Round 33, the owner's rule: unticking an installed module removes it as part of the Install) list: [{engine} | {mid}, name?], the modules the player unticked. heldOf: those of
// them the unit (as fromUnit reads it) holds at a usable start, each with its start(s): [{...m, starts}]. without: the unit as it reads once they are removed (MOD_REMOVE /
// FX_REMOVE erase every start of that engine or id): their starts empty, their Effects table rows and module Engines rows gone, so the meter and the planner see the room they free.
function untickStarts(unit, list) {
  const s = fromUnit(unit);
  if (!s || !list || !list.length) return [];
  const same = (x, m) => m.engine != null ? !x.kind && x.engine === m.engine : !!x.kind && x.mid === (m.mid >>> 0);
  return list.map((m) => ({ ...m, starts: s.starts.map((_, j) => j).filter((j) => usable(s, j) && same(s.starts[j], m)) })).filter((m) => m.starts.length);
}
const heldOf = (unit, list) => untickStarts(unit, list);
function without(unit, list) {
  const held = untickStarts(unit, list), at = new Set(held.flatMap((m) => m.starts));
  if (!at.size) return unit;
  const mod = { ...unit.mod, starts: unit.mod.starts.map((x, j) => (at.has(j) ? { ...x, state: MD.EMPTY, why: 0, engine: 0, length: 0 } : x)) };
  if (mod.crcs) { mod.crcs = mod.crcs.map((c, j) => (at.has(j) ? 0 : c)); if (mod.pages) mod.pages = mod.pages.map((c, j) => (at.has(j) ? 0 : c)); }
  const fx = unit.fx && unit.fx.effects ? { ...unit.fx, effects: unit.fx.effects.filter((e) => e.resident || !at.has(e.start)) } : unit.fx;
  const engines = unit.engines && unit.engines.engines ? { ...unit.engines, engines: unit.engines.engines.map((x) => (x.src === 2 && x.start != null && at.has(x.start) ? { ...x, src: 0, state: 0, start: null } : x)) } : unit.engines;
  return { ...unit, mod, fx, engines };
}
// (Round 31, found on the unit: 0.15.0 Standard -> the Nightly refused by the meter) the unit as a firmware of THIS page's layout (the 18 area starts and, `tail`, the tail
// region; FLASH_MAP_R3.md 10) will read it once the page has installed that firmware over an older one. What the older firmware said is read for what it is: its starts sit at
// the same sectors (OC_SECT; 0.15.0 reports 3 of them, sectors 0, 6 and 4), so a module the older firmware lists stays where it is. A module of another interface (the unit's
// MOD_INFO iface against the build's, `iface`: every module an older build wrote, 0.15.0's 4-sector WHEEL and its SHAPES among them) is refused by the new firmware
// (oc_module.c MD_REFUSED): junk the planner may write over, never "already installed" (listed in mod.predicted.junk, with the starts the older firmware could not read in
// mod.predicted.unread: the page names them all before the firmware is written); with the same interface the modules stay as they are. A start the older firmware did not
// report (0.15.0's 3..17, the tail) is planned as empty: the new firmware treats anything there without its magic and CRC as empty (10.4).
// (the review) The six low sectors: the new firmware's first boot makes them the module area's only when the record store has room to move what lives there (smp_slot.c
// smp_claim; "with no room nothing moves"). `lowOk` is what the caller KNOWS of that (the older firmware's own lowOk, or its sample slot claimed: then nothing of the store lives
// there); unknown is false, the safe plan. -> a unit object as fromUnit takes it, mod.predicted: {nstarts, sectors, lowOk (the older firmware's), lowAssumed, junk, unread}.
function afterFirmware(unit, { tail = true, iface = null, lowOk = false } = {}) {
  if (!unit || !unit.mod || !unit.mod.starts) return unit;
  const n = OC_STARTS + (tail ? OC_TAIL : 0), old = unit.mod.starts, keep = iface != null && (unit.mod.iface >>> 0) === (iface >>> 0);
  const at = (i) => (i < old.length && (!unit.mod.sectorOf || unit.mod.sectorOf[i] === OC_SECT[i]) ? old[i] : null);
  const fxAt = (i) => (unit.fx && unit.fx.effects ? unit.fx.effects.find((e) => !e.resident && e.start === i) : null) || null;
  const junk = [], unread = [];
  const starts = Array.from({ length: n }, (_, i) => {
    const x = at(i);
    if (!x || !x.state) return { state: MD.EMPTY, why: 0, engine: 0, length: 0 };
    const ok = x.state === MD.OK || x.state === MD.CRASHED || x.state === MD.NOSLOT;
    if (!ok) unread.push({ start: i, length: x.length || 0 });
    else if (!keep) { const e = fxAt(i); junk.push(e ? { start: i, kind: e.kind || 1, mid: e.id >>> 0 } : { start: i, engine: x.engine }); }
    return keep || !ok ? { ...x } : { state: 2, why: 0, engine: x.engine, length: x.length };   // 2: MD_REFUSED (another interface)
  });
  const fx = keep && unit.fx ? { effects: unit.fx.effects.filter((e) => e.resident || (e.start != null && at(e.start))) } : null;
  const low = !!unit.mod.lowOk || !!lowOk;
  const mod = { ...unit.mod, nstarts: n, sectors: OC_AREA, lowOk: low, starts, sectorOf: OC_SECT.slice(0, n),
                predicted: { nstarts: old.length, sectors: unit.mod.sectors, lowOk: !!unit.mod.lowOk, lowAssumed: low, junk, unread } };
  if (!keep) { delete mod.crcs; delete mod.pages; }
  delete mod.fw; delete mod.tail;
  return { ...unit, mod, engines: keep ? unit.engines : null, fx };
}
// the page's words for a failed plan (the module that does not fit, what is left)
function whyNot(s, mods, r) {
  const m = mods[r.failAt], t = r.final, name = m.name || (m.engine != null ? "engine " + m.engine : "0x" + (m.mid >>> 0).toString(16).toUpperCase());
  const run = m.engine == null ? biggestRun(t, m.mid) : 0;
  return m.engine == null ? name + " needs " + m.sectors + " sectors in one run; the biggest run the unit's loader can use is " + run + "." : name + " has no start the unit's loader allows.";
}
// (option A, FLASH_MAP_R3.md 10.5: the page's half of the rule) The goal's order on a unit with the tail region: the engines with fixed starts first (SHAPES, the Prophet),
// then the models pick, then the small modules (WHEEL re-cut, the effect modules), each group in the page's own order. -> the indices of mods in that order; a unit without
// the tail (18 starts) keeps the page's order as it always was.
const hasTail = (s) => nst(s) > OC_STARTS;
const rank = (m) => m.engine != null ? (m.engine === 7 ? 2 : 0) : idMax(m.mid) === OC_AREA ? 1 : 2;
function goalOrder(s, mods) {
  const idx = mods.map((_, i) => i);
  return hasTail(s) ? idx.sort((a, b) => rank(mods[a]) - rank(mods[b]) || a - b) : idx;
}
const placeName = (s, c) => place(s, sec(c)) === 1 ? "tail" : "area";
// (the same) How the set goes on the unit. mods: the set in the page's order, {engine} or {mid, sectors}, with `current` on a module the unit already holds as this file
// (it is not written again when the unit stays as it stands). ->
//   {how: "asis", order, plan}        the set (less the current ones) fits on the unit as it stands, in the order
//   {how: "rearrange", order, plan, remove}   (a unit with the tail only) it does not fit as the unit stands, but it does when the set's own modules that the unit holds
//                                     (remove: those of mods, in the order) are taken off and every module of the set is put on again in the goal's order
//   {how: "blocked", order, plan, blockers}   (the same) it would fit only without modules that are not of the set: blockers [{start, engine, kind, mid}], which the page names
//                                     and never removes (found by putting each of them back in turn: the ones the set cannot stand beside)
//   {how: "none", order, plan}        no place: plan is the failed plan of the unit as it stands (whyNot's input)
// plan is simulate()'s answer for the modules in `mods` of it (plan.mods: the modules simulated, in order).
// (round 25, the owner's decision B) opts.removable: [{engine} | {mid}], modules that are not of the set which the page MAY take off for good when that is what makes the set fit
// (the page passes its build's effect modules: a unit holding the reverb module gets the default set in one click). Only when the set's own rearrange alone does not fit; a
// "rearrange" answer then carries drop [{start, engine, kind, mid}] (taken off, NOT put back: the page's question names them), the fewest of them (each is put back in turn,
// lowest start first, and stays when the set still fits), and remove may be empty (the set fits as the unit stands once they are off: nothing of the set is moved). A module
// that is not in removable is never dropped; a module of the set is never dropped (it is in `remove` and is put back).
// the first order of `order`'s positions (lexicographic, the goal's order itself skipped: it was tried) whose modules, less the current ones, all have a place on s in turn:
// {order, steps, final} or null. Depth-first, as described in arrange.
function otherOrder(s, mods, order, stats = null) {   // stats (the tests): {plans} counts the planner's calls
  const failed = new Set(), isGoal = (pre) => pre.every((x, k) => x === order[k]);
  const sameId = (x, m) => m.engine != null ? !x.kind && x.engine === m.engine : !!x.kind && x.mid === m.mid;
  const cap = (s.lowOk ? OC_AREA : OC_AREA - OC_BASE) + (nst(s) > OC_STARTS ? OC_TAIL : 0);
  // a bound that never cuts an order that fits: the modules still to place and the usable ones that stay (not of a module still to place: those are erased once it is
  // written) are disjoint at the end (the planner stands each beside every usable module), so together they fit in the place's sectors
  const roomy = (t, left) => {
    const go = left.map((i) => mods[i]).filter((m) => !m.current);
    let need = go.reduce((n, m) => n + sectorsOf(t, m), 0);
    const held = new Set();                                                          // (only the placeable sectors a staying module holds: never counted twice)
    for (let j = 0; j < nst(t); j++) if (usable(t, j) && !go.some((m) => sameId(t.starts[j], m)))
      for (let q = 0; q < reach(t, j); q++) { const v = sec(j) + q; if (place(t, v) >= 0 && (!low(v) || t.lowOk)) held.add(v); }
    // and the Effects table: the effect / models ids that stay and the ones still to place are at most OC_FX_TABLE (planFx's room)
    const ids = new Set(go.filter((m) => m.engine == null).map((m) => m.mid));
    for (let j = 0; j < nst(t); j++) if (usable(t, j) && t.starts[j].kind) ids.add(t.starts[j].mid);
    return need + held.size <= cap && ids.size <= OC_FX_TABLE;
  };
  const go = (t, pre, left, steps, placed) => {
    if (!left.length) return isGoal(pre) ? null : { order: pre, steps, final: t };   // (the goal's order: already refused)
    const k0 = left.join() + "|" + placed.slice().sort().join();                    // (the unit state is the start state and what was placed where)
    if (failed.has(k0) || !roomy(t, left)) return null;
    for (let k = 0; k < left.length; k++) {
      const i = left[k], m = mods[i], rest = [...left.slice(0, k), ...left.slice(k + 1)];
      let r;
      if (m.current) r = go(t, [...pre, i], rest, steps, placed);
      else { const c = plan(t, m); if (stats) stats.plans++; if (c < 0) continue; r = go(apply(t, m, c), [...pre, i], rest, [...steps, { mod: m, start: c }], [...placed, i + "@" + c]); }
      if (r) return r;
    }
    if (!isGoal(pre)) failed.add(k0);   // (a prefix of the goal's order holds the goal's order, which is skipped, not failed)
    return null;
  };
  return go(cloneState(s), [], order.slice(), [], []);
}
function arrange(s, mods, opts = {}) {
  const order = goalOrder(s, mods), all = order.map((i) => mods[i]), todo = all.filter((m) => !m.current);
  const run = (t, list) => ({ ...simulate(t, list), mods: list });
  const asis = run(s, todo);
  if (asis.ok) return { how: "asis", order, plan: asis };
  if (!hasTail(s)) return { how: "none", order, plan: asis };
  // (Round 32, found on the unit: 0.15.0 Standard -> the Nightly, the default set refused, "the biggest run ... is 6") a start that holds junk (a module the firmware refuses: 0.15.0's
  // view of the Nightly's SHAPES at start 1, or 0.15.0's own SHAPES under the new firmware) is not taken by the planner while an empty start stands beside everything (its pass 0):
  // SHAPES goes to start 0 (sectors 6..11), the area is two runs of six and the pick has none. In another order the set fits as the unit stands (the pick first takes sectors -6..2,
  // start 0 is then in its way, SHAPES takes the junk start 1). So before anything is taken off: every other order of the set (the goal's order first, then the rest in
  // lexicographic order of its positions, at most 7 modules), the first that places all of it as the unit stands. Nothing is removed or moved for it; each module still goes where
  // the unit's own planner names (runSet installs in this order).
  // (the review of a98b00b0) a depth-first search, not every order simulated whole: a branch stops at the first module that has no place, each prefix carries its unit state,
  // and a (modules left, unit state) already found to fail is not tried again. The orders are visited in the same sequence, so the first that fits is the same one.
  if (all.length <= 7) {
    const alt = otherOrder(s, mods, order);
    if (alt) return { how: "asis", order: alt.order, plan: { ok: true, steps: alt.steps, failAt: -1, final: alt.final, mods: alt.order.map((i) => mods[i]).filter((m) => !m.current) } };
  }
  const same = (x, m) => m.engine != null ? !x.kind && x.engine === m.engine : !!x.kind && x.mid === m.mid;
  const own = (j) => usable(s, j) && all.some((m) => same(s.starts[j], m));
  const foreign = s.starts.map((_, j) => j).filter((j) => usable(s, j) && !own(j));
  const strip = (off) => {                             // the unit without the modules at the starts of `off`
    const t = cloneState(s), gone = new Set();
    for (const j of off) { if (s.starts[j].kind) gone.add(s.starts[j].mid); t.starts[j] = { state: 0, kind: 0, mid: 0, engine: 0, length: 0 }; }
    t.nfxmod = Math.max(0, s.nfxmod - gone.size);
    return t;
  };
  const ownAt = s.starts.map((_, j) => j).filter(own);
  const cleared = (keep) => strip([...ownAt, ...foreign.filter((j) => !keep.has(j))]);   // the unit without the set's own modules, and without the foreign ones that are not in keep
  const removeOf = () => all.filter((m) => s.starts.some((x, j) => usable(s, j) && same(x, m)));
  const re = run(cleared(new Set(foreign)), all);
  if (re.ok) return { how: "rearrange", order, plan: re, remove: removeOf(), drop: [] };
  const may = (opts.removable || []), droppable = foreign.filter((j) => may.some((m) => same(s.starts[j], m)));
  if (droppable.length) {
    const fewest = (fits) => { const off = new Set(droppable); for (const j of droppable) { off.delete(j); if (!fits(off)) off.add(j); } return droppable.filter((j) => off.has(j)); };
    const info = (j) => ({ start: j, engine: s.starts[j].engine, kind: s.starts[j].kind, mid: s.starts[j].mid });
    // the set as the unit stands once some of them are off (nothing of the set moves), then the set's own rearrange with some of them off
    if (simulate(strip(droppable), todo).ok) {
      const off = fewest((o) => simulate(strip([...o]), todo).ok);
      return { how: "rearrange", order, plan: run(strip(off), todo), remove: [], drop: off.map(info) };
    }
    const keepOf = (o) => new Set(foreign.filter((j) => !o.has(j)));
    if (simulate(cleared(keepOf(new Set(droppable))), all).ok) {
      const off = fewest((o) => simulate(cleared(keepOf(o)), all).ok);
      return { how: "rearrange", order, plan: run(cleared(keepOf(new Set(off))), all), remove: removeOf(), drop: off.map(info) };
    }
  }
  if (!foreign.length || !simulate(cleared(new Set()), all).ok) return { how: "none", order, plan: asis };
  const keep = new Set();
  for (const j of foreign) { keep.add(j); if (!simulate(cleared(keep), all).ok) keep.delete(j); }
  return { how: "blocked", order, plan: asis, blockers: foreign.filter((j) => !keep.has(j)).map((j) => ({ start: j, engine: s.starts[j].engine, kind: s.starts[j].kind, mid: s.starts[j].mid })) };
}
return { plan, planEngine, planFx, apply, simulate, fromUnit, heldOf, without, afterFirmware, otherOrder, emptyState, cloneState, biggestRun, whyNot, goalOrder, arrange, hasTail, isTailUnit, placeName, sectorsOf, OC_SECT, OC_STARTS, OC_AREA, OC_BASE, OC_TAIL, OC_TAIL_REL, OC_FX_ENGINE, ENG_GEO, ENG_GEO_TAIL };
})();
