// SPDX-License-Identifier: GPL-3.0-only
// The installer page's placement (web/fm1place.js) against the unit loader's own planner (firmware/src/oc_module.c oc_mod_plan, oc_fxmod_plan, built as
// build/host/plan_oracle from tests/plan_oracle.c): the same unit state and the same module must give the same start, on every case, or this test fails.
// Cases: random unit states (any state, kind, id, engine and length at any of the 18 starts, with and without the six low sectors, any Effects table fill),
// the edges (an empty area, the full area, one sector left, a run left in the low sectors only, the tail region of the area, the models module's 18-sector span),
// and the states a sequence of installs reaches (the page's order, simulate()).
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { PLACE } from "./fm1place.js";
const { ENG_GEO, OC_STARTS, OC_FX_ENGINE, emptyState, plan, simulate } = PLACE;

// (option A) PLACE_TAIL=3: the same against a loader built with the tail region (21 starts, two places; the library's OC_TAIL, 3 sectors: any other value is refused,
// so a stale PLACE_TAIL=4 fails here and does not quietly test the unit without a tail)
if (process.env.PLACE_TAIL && process.env.PLACE_TAIL !== "0" && process.env.PLACE_TAIL !== String(PLACE.OC_TAIL)) { console.log("place: PLACE_TAIL=" + process.env.PLACE_TAIL + ", the tail region is " + PLACE.OC_TAIL + " sectors (or 0)"); process.exit(1); }
const TAIL = process.env.PLACE_TAIL === String(PLACE.OC_TAIL) ? PLACE.OC_TAIL : 0, NST = 18 + TAIL;
let oracle = process.env.PLAN_ORACLE || "";
if (!oracle || !existsSync(oracle)) {                                  // built here from the loader's own source (tests/plan_oracle.c includes firmware/src/oc_module.c)
  oracle = join(mkdtempSync(join(tmpdir(), "oc-place-")), "plan_oracle");
  const b = spawnSync(process.env.CC || "cc", ["-O1", "-w", "-Ibuild/gen", "-Ifirmware/src", "-DOC_MODULE_WINS=1", "-DMELODEE_MACRO_PICK=1", "-DOC_ENGINE_MODS=1", "-DOC_WAVE=1", ...(TAIL ? ["-DOC_MOD_TAIL=" + TAIL + "u"] : []), "tests/plan_oracle.c", "-lm", "-o", oracle], { encoding: "utf8" });
  if (b.status !== 0) { console.log("place: the oracle did not build\n" + b.stderr); process.exit(1); }
}
if (OC_STARTS !== 18 || !ENG_GEO || !ENG_GEO[14] || OC_FX_ENGINE !== 0xFFFF) { console.log("place: the library's constants are missing"); process.exit(1); }
let seed = 0x1F2E3D4C;
const rnd = (n) => { seed ^= seed << 13; seed >>>= 0; seed ^= seed >>> 17; seed ^= seed << 5; seed >>>= 0; return seed % n; };
const pick = (a) => a[rnd(a.length)];
const MIDS = [0x1001, 0x1002, 0x1003, 0x2000, 0x4D08, 0x4D07, 0x4D00, 0x3000, 0x7777, 0x5001];
const ENGS = [14, 7, 19, 8, 9, 3, 0];
const QUERIES = () => {
  const q = [];
  for (const e of [14, 7, 19, 8, 23, 25, 28, 29, 32, 24, 26, 27, 30]) q.push({ engine: e });   // (engines-b) the four optional engines asked too
  for (const mid of [0x1001, 0x4D08, 0x2000, 0x7777]) for (const n of [1, 3, 4, 5, 6, 8, 9, 12, 18]) q.push({ mid, sectors: n });
  return q;
};
const cases = [];
const add = (s) => cases.push(s);
const randState = (dense) => {
  const s = emptyState(rnd(3) !== 0, TAIL);
  for (let i = 0; i < NST; i++) {
    const r = rnd(10);
    if (r < (dense ? 2 : 6)) continue;                                   // empty
    const st = r < 9 ? 7 : pick([1, 2, 3, 4, 5, 6, 8]);
    if (rnd(2)) { const g = pick([14, 7, 19, 23, 25, 28, 29, 32, 24, 26, 27, 30]);   /* (engines-b) and the four of OC_ENGINE_MODS */ s.starts[i] = { state: st, kind: 0, mid: 0, engine: g, length: ENG_GEO[g].sectors * 0x1000 - rnd(300) }; }
    else if (rnd(8) === 0) s.starts[i] = { state: st, kind: 0, mid: 0, engine: pick(ENGS), length: 1 + rnd(0x9000) };
    else s.starts[i] = { state: st, kind: 1 + rnd(3), mid: pick(MIDS), engine: OC_FX_ENGINE, length: 1 + rnd(0x9000) };
  }
  s.nfxmod = rnd(5) === 0 ? rnd(10) : new Set(s.starts.filter((x) => x.state === 7 && x.kind).map((x) => x.mid)).size;
  return s;
};
for (let k = 0; k < 6000; k++) add(randState(k % 3 === 0));
// edges
for (const low of [true, false]) {
  add(emptyState(low, TAIL));
  const full = emptyState(low, TAIL);
  for (let i = 0; i < NST; i++) full.starts[i] = { state: 7, kind: 1, mid: 0x2000 + i, engine: OC_FX_ENGINE, length: 0x1000 };
  full.nfxmod = 8; add(full);                                                // every start held by a one sector module of another id
  for (let leave = 0; leave < NST; leave++) {                          // one start left empty
    const f = JSON.parse(JSON.stringify(full)); f.starts[leave] = { state: 0, kind: 0, mid: 0, engine: 0, length: 0 }; f.nfxmod = 7; add(f);
    const g = JSON.parse(JSON.stringify(f)); g.nfxmod = 8; add(g);
  }
  for (const eng of [[14], [7], [19], [14, 7], [14, 7, 0x1001], [14, 7, 0x1001, 0x1002]]) {   // the page's own sets, alone and together, installed by the planner
    let s = emptyState(low, TAIL);
    for (const e of eng) { const m = e > 100 ? { mid: e, sectors: 3 } : { engine: e }; const c = plan(s, m); if (c < 0) break; s = PLACE.apply(s, m, c); add(s); }
  }
}
// the states the page's install sequences reach: random sets in the page's order, every prefix
for (let k = 0; k < 600; k++) {
  let s = emptyState(rnd(4) !== 0, TAIL);
  const mods = [];
  if (rnd(2)) mods.push({ engine: 14 }); if (rnd(2)) mods.push({ engine: 7 }); for (const e of [23, 25, 28, 29, 32, 24, 26, 27, 30]) if (rnd(4) === 0) mods.push({ engine: e });   // (engines-b) the optional engines, after the stage, as the page orders them if (rnd(3)) mods.push({ mid: 0x1001, sectors: 3 }); if (rnd(4) === 0) mods.push({ mid: 0x1002, sectors: 1 + rnd(2) });
  mods.push({ mid: 0x4D08, sectors: 1 + rnd(14) });
  if (rnd(3) === 0) s = randState(false);
  for (const m of mods) { add(s); const c = plan(s, m); if (c < 0) break; s = PLACE.apply(s, m, c); }
  add(s);
}
const q = QUERIES();
const line = (s) => (s.lowOk ? 1 : 0) + " " + s.nfxmod + " " + s.starts.map((x) => [x.state, x.kind, x.mid, x.engine, x.length].join(" ")).join(" ") + " " + q.map((m) => m.engine != null ? "e " + m.engine : "f " + m.mid + " " + m.sectors).join(" ") + "\n";
const r = spawnSync(oracle, [], { input: cases.map(line).join(""), encoding: "utf8", maxBuffer: 1 << 28 });
if (r.status !== 0) { console.log("place: the oracle failed", r.status, r.stderr); process.exit(1); }
const out = r.stdout.trim().split("\n");
let bad = 0, n = 0;
if (out.length !== cases.length) { console.log("place: " + out.length + " answers for " + cases.length + " cases"); process.exit(1); }
cases.forEach((s, k) => {
  const c = out[k].trim().split(/\s+/).map(Number);
  q.forEach((m, i) => { n++; const mine = plan(s, m); if (mine !== c[i]) { if (bad++ < 10) console.log("DISAGREE", JSON.stringify(m), "page", mine, "loader", c[i], "state", line(s).slice(0, 200)); } });
});
const spread = new Set(out.flatMap((l) => l.trim().split(/\s+/))).size;
if (spread < 8) { console.log("place: the answers do not vary (" + spread + " distinct): the cases are empty"); process.exit(1); }
console.log("place: " + cases.length + " unit states x " + q.length + " modules = " + n + " plans, " + bad + " disagree");
// the sequence model (simulate) must agree with itself on the prefix states above; and the review's case: SHAPES 0, WHEEL 1, DUB, then a 5 sector pick
{
  const s = emptyState(true, TAIL);
  const r = simulate(s, [{ engine: 14 }, { engine: 7 }, { mid: 0x1001, sectors: 3 }, { mid: 0x4D08, sectors: 5 }]);
  const ok = TAIL ? r.ok && r.steps[2].start === 18 : !r.ok && r.failAt === 3;   // (with the tail: DUB TAPE goes there and the 5 sector pick has its run)     // review defect 1: "5 left" by subtraction, but no 5 sector run exists in the page's order
  console.log("place: review case (SHAPES, WHEEL, DUB TAPE, a 5 sector pick in the page's order) " + (ok ? (TAIL ? "placed: DUB TAPE in the tail ok" : "refused as the loader refuses it ok") : "FAIL: " + JSON.stringify(r.steps)));
  if (!ok) bad++;
  const r2 = simulate(s, [{ engine: 14 }, { mid: 0x4D08, sectors: 9 }]);
  console.log("place: SHAPES alone then a 9 sector pick: " + (r2.ok ? "places at start " + r2.steps[1].start : "refused (the default pick has no run)"));
  if (TAIL) {
    // (option A, FLASH_MAP_R3.md 10.5) the goal was SHAPES (6), the default pick (14 models, 9 sectors), WHEEL re-cut (1), a 2 sector effect module, DUB TAPE (3) and a 1 sector
    // reverb mode: 22 sectors, which the four sector tail held exactly. Round 23 gave the firmware the tail's first sector: 21 sectors (18 + 3), so the full set is ONE SHORT.
    // What fits: SHAPES, the pick, WHEEL (16 of the area's 18), DUB TAPE (the whole tail), and ONE of the two small modules in the area's last two sectors.
    const S = { engine: 14 }, P = { mid: 0x4D08, sectors: 9 }, W = { engine: 7 }, F = { mid: 0x1002, sectors: 2 }, D = { mid: 0x1001, sectors: 3 }, R = { mid: 0x1003, sectors: 1 };
    const nsecOf = (m) => m.engine != null ? PLACE.ENG_GEO_TAIL[m.engine].sectors : m.sectors;
    const T0 = PLACE.OC_TAIL_REL, T1 = T0 + PLACE.OC_TAIL - 1, room = PLACE.OC_AREA + PLACE.OC_TAIL;
    const cover = (g) => {                                         // the sectors the placed modules hold, or null: every one in the area (-6 .. 11) or the tail (T0 .. T1), nobody else's
      const c = new Set(); let inside = true;
      g.steps.forEach((x) => { for (let q = 0; q < nsecOf(x.mod); q++) { const v = PLACE.OC_SECT[x.start] + q; if (c.has(v) || !((v >= -6 && v <= 11) || (v >= T0 && v <= T1))) inside = false; c.add(v); } });
      return inside ? c : null;
    };
    const starts = (g) => g.steps.map((x) => x.start).join(" ");
    const fits = (name, set, want, used) => {
      const g = simulate(emptyState(true, TAIL), set), c = g.ok ? cover(g) : null, ok = g.ok && !!c && c.size === used && used === set.reduce((n, m) => n + nsecOf(m), 0) && starts(g) === want;
      console.log("place: " + name + ": " + (ok ? "all placed, " + used + " of " + room + " sectors, starts " + starts(g) + " ok" : "FAIL at " + g.failAt + " [" + starts(g) + "]" + (c ? " " + c.size + " sectors" : "")));
      if (!ok) bad++;
    };
    if (T0 !== -58 || T1 !== -56 || room !== 21) { console.log("place: the tail is not sectors -58 .. -56 (21 sectors with the area)"); bad++; }
    fits("the goal set less the reverb mode (SHAPES, a 9 sector pick, WHEEL, a 2 sector effect, DUB TAPE 3)", [S, P, W, F, D], "1 17 5 2 18", 21);
    fits("the goal set less the 2 sector effect (SHAPES, a 9 sector pick, WHEEL, DUB TAPE 3, a 1 sector reverb mode)", [S, P, W, D, R], "1 17 5 18 2", 20);
    // the limit, on record: the full goal set is 22 sectors on 21. In the goal's order the first five place as above and the sixth (1 sector) finds nothing: short by exactly one.
    // And no order of the six places them all (720 orders), so it is the room, not the order
    {
      const goal = [S, P, W, F, D, R], need = goal.reduce((n, m) => n + nsecOf(m), 0), g = simulate(emptyState(true, TAIL), goal), c = cover(g);
      const perm = (a) => a.length <= 1 ? [a] : a.flatMap((x, i) => perm([...a.slice(0, i), ...a.slice(i + 1)]).map((q) => [x, ...q]));
      const any = perm(goal).filter((o) => simulate(emptyState(true, TAIL), o).ok).length;
      const left = c ? room - c.size : -1, okf = need === 22 && room === 21 && need - room === 1 && !g.ok && g.failAt === 5 && starts(g) === "1 17 5 2 18" && left === 0 && nsecOf(goal[g.failAt]) - left === 1 && any === 0;
      console.log("place: the full goal set (22 sectors: SHAPES 6, the pick 9, WHEEL 1, 2, DUB TAPE 3, 1) on " + room + ": " +
        (okf ? "refused at the last module (the 1 sector reverb mode): 21 placed, 0 free, one sector short; no order of the six fits ok" : "FAIL: " + JSON.stringify({ ok: g.ok, failAt: g.failAt, starts: starts(g), left, need, any })));
      if (!okf) bad++;
      // (the four sector tail placed all six at starts 1 17 5 2 18 21: start 21 is gone)
      if (PLACE.OC_SECT.length !== 21 || emptyState(true, TAIL).starts.length !== 21) { console.log("place: FAIL: a unit with the tail has 21 starts"); bad++; }
    }
    // DUB TAPE fills the tail exactly: its only tail start is the first (-58); a small module that took a tail sector first would leave it no run of three there
    {
      const e = emptyState(true, TAIL), d = plan(e, D), u = emptyState(true, TAIL);
      u.starts[19] = { state: 7, kind: 1, mid: 0x1003, engine: OC_FX_ENGINE, length: 4096 }; u.nfxmod = 1;
      const d2 = plan(u, D), okd = d === 18 && PLACE.OC_SECT[d] === -58 && d2 >= 0 && d2 < 18;
      console.log("place: DUB TAPE (3 sectors) on an empty unit: " + (okd ? "start 18 (sector -58, the whole tail); with a module on the tail's second sector it goes to the area (start " + d2 + ") ok" : "FAIL: " + d + " " + d2));
      if (!okd) bad++;
    }
    const goal = [S, P, W, F, D];
    // the same set in the old order (the pick last) does not fit: the page must install SHAPES, the models, then the small ones
    const old = simulate(emptyState(true, TAIL), [goal[0], goal[2], goal[3], goal[4], goal[1]]);
    console.log("place: the set that fits with the pick last: " + (old.ok ? "placed" : "refused at the pick (the order matters)"));
    if (old.ok || old.failAt !== 4) bad++;
    // a unit as the Nightly leaves it today (SHAPES at start 0, WHEEL at start 1, DUB TAPE at start 14): the pick has no run until the modules are put on again in the goal's order
    let u = emptyState(true, TAIL);
    u.starts[0] = { state: 7, kind: 0, mid: 0, engine: 14, length: 24160 }; u.starts[1] = { state: 7, kind: 0, mid: 0, engine: 7, length: 2928 };
    u.starts[14] = { state: 7, kind: 1, mid: 0x1001, engine: OC_FX_ENGINE, length: 3 * 4096 }; u.nfxmod = 1;
    const today = simulate(u, [{ mid: 0x4D08, sectors: 9 }]);
    console.log("place: a unit as the Nightly leaves it, then the 9 sector pick: " + (today.ok ? "placed at start " + today.steps[0].start : "refused: the modules must be put on again in the goal's order (the page's rearrange)"));
    if (today.ok) bad++;                                             // (if this ever places, the note in FLASH_MAP_R3.md 10.5 is stale)
  }
}
// (round 23, FLASH_MAP_R3.md 10.5: the page's half of the rule) the goal's order and the rearrange (PLACE.goalOrder, PLACE.arrange: what fm1oc.js runSet and the page's meter do)
{
  const S = { engine: 14, name: "SHAPES" }, P = { mid: 0x4D08, sectors: 9, name: "MACRO models" }, W = { engine: 7, name: "WHEEL" }, F = { mid: 0x1002, sectors: 2, name: "FX" }, D = { mid: 0x1001, sectors: 3, name: "DUB TAPE" }, R = { mid: 0x1003, sectors: 1, name: "REVERB" };
  const page = [W, S, F, D, P];                                         // the page's file order: WHEEL, SHAPES, the effect modules, the pick last
  const say = (what, ok, more = "") => { console.log("place: " + what + ": " + (ok ? "ok" : "FAIL") + (more ? " " + more : "")); if (!ok) bad++; };
  const nightly = () => {
    const u = emptyState(true, TAIL);
    u.starts[0] = { state: 7, kind: 0, mid: 0, engine: 14, length: 24160 }; u.starts[1] = { state: 7, kind: 0, mid: 0, engine: 7, length: 2928 };
    u.starts[14] = { state: 7, kind: 1, mid: 0x1001, engine: OC_FX_ENGINE, length: 3 * 4096 }; u.nfxmod = 1;
    return u;
  };
  const st = (a) => a.plan.steps.map((x) => x.start).join(" ");
  if (!TAIL) {
    // a unit with 18 starts: the page's order as it always was, and never a rearrange or a named blocker, whatever the unit holds
    const o = PLACE.goalOrder(emptyState(true, 0), page), a = PLACE.arrange(nightly(), [{ ...W, current: true }, { ...S, current: true }, { ...D, current: true }, P]);
    say("a unit with 18 starts keeps the page's order and is never rearranged (" + a.how + ")", o.join() === "0,1,2,3,4" && a.how === "none" && !a.remove && !a.blockers && a.order.join() === "0,1,2,3");
  } else {
    const o = PLACE.goalOrder(emptyState(true, TAIL), page);
    say("the goal's order of the page's set (WHEEL, SHAPES, FX, DUB TAPE, the pick) is SHAPES, the pick, WHEEL, FX, DUB TAPE", o.join() === "1,4,0,2,3");
    const e = PLACE.arrange(emptyState(true, TAIL), page);
    say("an empty unit takes the set as it stands, in the goal's order (starts " + st(e) + ")", e.how === "asis" && st(e) === "1 17 5 2 18");
    // the Nightly's unit: SHAPES and DUB TAPE current, the published WHEEL to be replaced: no run for the pick; with the set's own modules off and on again, all five place
    const a = PLACE.arrange(nightly(), [W, { ...S, current: true }, F, { ...D, current: true }, P]);
    say("the Nightly's unit: the set fits after a rearrange (take off " + (a.remove || []).map((m) => m.name).join(", ") + "; then starts " + st(a) + ")",
      a.how === "rearrange" && a.remove.map((m) => m.name).join() === "SHAPES,WHEEL,DUB TAPE" && st(a) === "1 17 5 2 18" && a.plan.ok);
    // only the pick is of the set: SHAPES (start 0) and DUB TAPE (start 14) are in the way and are named; WHEEL may stay
    const b = PLACE.arrange(nightly(), [P]);
    say("the Nightly's unit, the pick alone: blocked by the modules at starts " + (b.blockers || []).map((x) => x.start).join(", ") + ", which are not of the set", b.how === "blocked" && b.blockers.map((x) => x.start).join() === "0,14" && !b.remove);
    // the limits, on record. The full goal set is one sector short on any unit, so a rearrange cannot help; and a unit whose six low sectors are not the area's yet
    // (12 + 3 sectors) has no place for SHAPES beside the 9 sector pick
    const full = PLACE.arrange(nightly(), [W, S, F, D, R, P]);
    say("the Nightly's unit, the full goal set (22 sectors on 21): no place even after a rearrange", full.how === "none");
    const lo = nightly(); lo.lowOk = false; lo.starts[14] = { state: 0, kind: 0, mid: 0, engine: 0, length: 0 }; lo.nfxmod = 0;
    const l = PLACE.arrange(lo, [W, S, P]);
    say("a unit whose low six sectors are not usable: SHAPES, WHEEL and the 9 sector pick have no place (12 usable sectors in the area), rearranged or not", l.how === "none");
    const l2 = PLACE.arrange(lo, [W, S, { mid: 0x4D08, sectors: 5, name: "MACRO models" }]);
    say("... the same unit takes a 5 sector pick (" + l2.how + ")", l2.how === "asis" || l2.how === "rearrange");
    // (round 25, the owner's decision B) a unit holding the reverb module beside the default set (SHAPES 1, WHEEL 5, the models 17, DUB TAPE 18, the reverb at start 2): the
    // default set with the FX layer fits once the reverb module is off; it is dropped only when it is in opts.removable, the fewest that make the set fit, and never one of the set
    const held = () => {
      const u = emptyState(true, TAIL);
      u.starts[1] = { state: 7, kind: 0, mid: 0, engine: 14, length: 24160 }; u.starts[5] = { state: 7, kind: 0, mid: 0, engine: 7, length: 2928 };
      u.starts[17] = { state: 7, kind: 4, mid: 0x4D08, engine: OC_FX_ENGINE, length: 9 * 4096 }; u.starts[18] = { state: 7, kind: 1, mid: 0x1001, engine: OC_FX_ENGINE, length: 3 * 4096 };
      u.starts[2] = { state: 7, kind: 2, mid: 0x1003, engine: OC_FX_ENGINE, length: 4096 }; u.nfxmod = 3;
      return u;
    };
    const set5 = [{ ...W, current: true }, { ...S, current: true }, { ...D, current: true }, F, P], RM = [{ mid: 0x1001 }, { mid: 0x1002 }, { mid: 0x1003 }];
    const kept = PLACE.arrange(held(), set5);
    say("the reverb module's unit, nothing removable: the reverb module is named (" + kept.how + ")", kept.how === "blocked" && kept.blockers.map((x) => x.start).join() === "2");
    const dr = PLACE.arrange(held(), set5, { removable: RM });
    say("... the build's effect modules removable: the reverb module is dropped, nothing of the set moves (starts " + st(dr) + ")",
      dr.how === "rearrange" && dr.remove.length === 0 && dr.drop.map((x) => x.start).join() === "2" && st(dr) === "17 2" && dr.plan.ok);
    const fo = PLACE.arrange(held(), set5, { removable: [{ mid: 0x1002 }] });
    say("... a removable list without the reverb module's id: named, not dropped (" + fo.how + ")", fo.how === "blocked");
    const n2 = nightly(); n2.starts[9] = { state: 7, kind: 2, mid: 0x1003, engine: OC_FX_ENGINE, length: 4096 }; n2.nfxmod = 2;
    const both = PLACE.arrange(n2, [W, { ...S, current: true }, F, { ...D, current: true }, P], { removable: RM });
    say("the Nightly's unit with the reverb module too: the reverb module dropped and the set's own rearranged (take off " + (both.remove || []).map((m) => m.name).join(", ") + ")",
      both.how === "rearrange" && both.remove.map((m) => m.name).join() === "SHAPES,WHEEL,DUB TAPE" && both.drop.map((x) => x.start).join() === "9" && st(both) === "1 17 5 2 18");
    const tick6 = PLACE.arrange(held(), [{ ...W, current: true }, { ...S, current: true }, { ...D, current: true }, F, { ...R, current: true }, P], { removable: RM });
    say("the reverb module ticked as well (22 sectors): never dropped, no place (" + tick6.how + ")", tick6.how === "none" && !tick6.drop);
    // (decision A) the 22 sector set less each effect module in turn (the one the owner chose to give way) places on an empty unit
    for (const [name, less] of [["FX", [W, S, D, R, P]], ["REVERB", [W, S, F, D, P]], ["DUB TAPE", [W, S, F, R, P]]]) {
      const g = PLACE.arrange(emptyState(true, TAIL), less);
      say("the 22 sector set, " + name + " giving way: placed as an empty unit stands (starts " + st(g) + ")", g.how === "asis" && g.plan.ok);
    }
  }
}
{ /* (Round 23 review) a tail unit for the page is exactly its own 21 starts: any other count above 18, or another table, is planned as the area alone and never rearranged */
  const st = (n) => Array.from({ length: n }, () => ({ state: 0, engine: 127, length: 0 }));
  const chk = (ok, what) => { if (!ok) { bad++; console.log("FAIL " + what); } };
  chk(PLACE.isTailUnit({ starts: st(21) }) && PLACE.isTailUnit({ starts: st(21), sectorOf: PLACE.OC_SECT.slice() }), "21 starts, with or without the unit's own table: a tail unit");
  chk(!PLACE.isTailUnit({ starts: st(18) }) && !PLACE.isTailUnit({ starts: st(22) }) && !PLACE.isTailUnit({ starts: st(19) }), "18, 19 and 22 starts are not");
  chk(!PLACE.isTailUnit({ starts: st(21), sectorOf: PLACE.OC_SECT.map((v, i) => (i === 18 ? -59 : v)) }), "21 starts with another table (a tail at -59) is not");
  chk(PLACE.fromUnit({ mod: { starts: st(22), lowOk: true } }).starts.length === 18, "a unit reporting 22 starts is planned as the 18 of the area");
  console.log("place: the tail unit test (21 starts and the page's own table)");
}
{ /* (Round 35, the owner's nine: web/make_site.py NIGHTLY_DEFAULT) the Nightly's default set on a unit with the tail region, at the library's own sizes (engines-ship: FMBELL 1,
   * AETHER 1, DDDD 2). The set in the page's order (placeMods: the ticked engines in the list's order, then the effect modules): DUB TAPE 3 + FX LAYER 2 + WAVE 6 + SUPERSAW 1 +
   * FMBELL 1 + MIXTUR 2 + X0X303 3 + AETHER 1 + DDDD 2 = 21 of 21 sectors */
  const chk = (ok, what) => { console.log("place: Nightly default set: " + what + (ok ? " ok" : " FAIL")); if (!ok) bad++; };
  const E = (engine, name) => ({ engine, name }), F = (mid, sectors, name) => ({ mid, sectors, name });
  const SET = [E(32, "WAVE"), E(25, "SUPERSAW"), E(24, "FMBELL"), E(29, "MIXTUR"), E(23, "X0X303"), E(27, "AETHER"), E(26, "DDDD"), F(1, 3, "DUB TAPE"), F(3, 2, "FX LAYER")];
  const NE = 7;
  const need = SET.reduce((n, m) => n + PLACE.sectorsOf(emptyState(true, 3), m), 0);
  chk(need === 21, "21 sectors (" + need + ")");
  const order = PLACE.goalOrder(emptyState(true, 3), SET);
  chk(order.slice(0, NE).every((i) => SET[i].engine != null) && order.slice(NE).every((i) => SET[i].engine == null), "the goal's order: the engines, then the effect modules");
  const a = PLACE.arrange(emptyState(true, 3), SET), names = (g) => g.plan.steps.map((x) => x.mod.name + "@" + x.start).join(" ");
  chk(a.how === "asis" && a.plan.ok && a.plan.steps.length === SET.length, "placed on an empty tail unit (" + a.how + ": " + (a.plan.ok ? names(a) : "fails at " + a.plan.failAt) + ")");
  { // every order of the seven engines in the list (the page keeps the list's order): each places (arrange tries others only for sets of 7 or fewer; this one is 9)
    const perms = (xs) => xs.length < 2 ? [xs] : xs.flatMap((x, i) => perms([...xs.slice(0, i), ...xs.slice(i + 1)]).map((r) => [x, ...r]));
    const all = perms(SET.slice(0, NE)), fails = all.filter((es) => !PLACE.arrange(emptyState(true, 3), [...es, ...SET.slice(NE)]).plan.ok);
    chk(all.length === 5040 && fails.length === 0, "every one of the " + all.length + " engine orders places (" + fails.length + " do not)");
  }
  const low = PLACE.arrange(emptyState(false, 3), SET);
  chk(low.how === "none", "the same unit without the six low sectors (15 + 3): no place (" + low.how + ")");
  // a unit coming from Standard: SHAPES, WHEEL, a 9 sector models pick, DUB TAPE and the FX layer (the 21 sectors full). Their boxes start unticked on the Nightly, which is
  // not an untick (nothing removed, nothing asked): the set does not fit beside them, and arrange names them as what is in the way ("blocked"), never takes them off
  const fromStd = (drop) => {
    let u = emptyState(true, 3);
    for (const m of [{ engine: 14 }, { mid: 0x4D08, sectors: 9 }, { engine: 7 }, { mid: 1, sectors: 3 }, { mid: 3, sectors: 2 }]) {
      const c = plan(u, m); u = PLACE.apply(u, m, c);
    }
    for (const d of drop) u = { ...u, starts: u.starts.map((x) => (x.state === 7 && (d.engine != null ? x.engine === d.engine : x.kind && x.mid === d.mid)) ? { ...x, state: 0, engine: 0, kind: 0, mid: 0 } : x) };
    return u;
  };
  const heldOf = (u) => SET.map((m) => ({ ...m, current: m.engine == null && u.starts.some((x) => x.state === 7 && x.kind && x.mid === m.mid) }));
  let u = fromStd([]);
  const b = PLACE.arrange(u, heldOf(u), { removable: [{ mid: 2 }] }), who = (b.blockers || []).map((x) => x.kind ? x.mid : x.engine).sort((p, q) => p - q).join();
  chk(b.how === "blocked" && who === "7,14," + 0x4D08, "a unit from Standard (SHAPES, WHEEL, the models, DUB TAPE, FX LAYER): blocked by " + who + " (" + b.how + "), nothing dropped");
  // .. and once SHAPES, WHEEL and the models are removed (the page's one question: makeRoom; DUB TAPE and the FX layer stay where Standard put them): the seven engines place
  // beside them, as the unit stands (no rearrange: nothing more asked)
  u = fromStd([{ engine: 14 }, { engine: 7 }, { mid: 0x4D08 }]);
  const c = PLACE.arrange(u, heldOf(u), { removable: [{ mid: 2 }] });
  chk(c.how === "asis" && c.plan && c.plan.ok, "from Standard with SHAPES, WHEEL and the models removed: placed (" + c.how + (c.plan && c.plan.ok ? ": " + names(c) : "") + ")");
}
process.exit(bad ? 1 : 0);
