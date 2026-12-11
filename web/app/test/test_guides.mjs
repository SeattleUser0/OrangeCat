// SPDX-License-Identifier: GPL-3.0-only
// Orange Cat guides against the firmware's tables (lib/fw_engines.js, lib/fw_tables.js): every engine that ships has its section in the
// controls guide and in the quick guide (docs/orangecat/GUIDE.md) with the knobs the firmware shows, and neither names a control or a
// page the firmware does not have. A name is any word in capitals: it must be a word of the tables, or of the short list below.
import { readFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { ok } from "./t.mjs";
import { SRC, engineProblems, outputs, knownLimits } from "../tools/gen_controls.mjs";
import { ENGINE_UI } from "../lib/fw_engines.js";
import { FW } from "../lib/fw_tables.js";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "..");
/* capitals that are not a screen's or a panel's name: units, file and bus names, the panel's printed buttons and knobs, the products */
const PLAIN = ("FM USB MIDI WAV TAPE EDIT HOME SEQ GLO FX ARP SCL ENV LFO REC PLAY SAVE OCT SELECT PRESETS ALGORITHM KNOB MENU ESC " +
  "BASIC PROJECT USER PICTURE CHORD DUB HOLD DIVE RISE KICK CUT THROW MODULE MISSING VA AUTOSAVE TILT " +
  "CONTROLS OCT- OCT+ FM-1 MODES BLACK RECORDED").split(" ");

const words = (s) => (String(s).match(/[A-Z0-9][A-Z0-9+#&-]*/g) || []).filter((w) => /[A-Z]{2}/.test(w));
const strings = (x, out) => {
  if (typeof x === "string") out.push(x);
  else if (x && typeof x === "object") for (const [k, v] of Object.entries(x)) { out.push(k); strings(v, out); }
  return out;
};
export async function run() {
  const vocab = new Set([...PLAIN, ...strings([FW, ENGINE_UI], []).flatMap((s) => words(s.toUpperCase()))]);
  const unknown = (text) => [...new Set(words(text).filter((w) => !vocab.has(w)))];

  const names = ENGINE_UI.map((e) => e.name);
  /* what ships: the built-in engines (lib/fw_tables.js) and every engine module the installer offers (make_site.py ENGINE_OPTIONAL; SHAPES,
   * WHEEL and PROPHET come to it by their own boxes). A new one there that tests/web_engines.sh does not dump fails here */
  const site = readFileSync(join(ROOT, "web", "make_site.py"), "utf8");
  const offered = [...(site.match(/^ENGINE_OPTIONAL = \{([\s\S]*?)\}/m)?.[1] || "").matchAll(/"([A-Z0-9-]+)"/g)].map((m) => m[1]);
  const ships = [...new Set([...FW.engines.filter((e) => e.inBuild).map((e) => e.name), ...offered, "SHAPES", "WHEEL", "PROPHET"])];
  const missing = ships.filter((n) => !names.includes(n));
  ok(offered.length >= 9 && !missing.length, `guides: all ${ships.length} engines that ship have their pages in lib/fw_engines.js (tests/web_engines.sh)` + (missing.length ? ` (missing: ${missing.join(", ")})` : ""));

  const ep = engineProblems();
  ok(!ep.length, "guides: every engine has its section in the controls guide, with every knob and no other" + (ep.length ? ` (${ep.slice(0, 4).join("; ")})` : ""));
  const added = engineProblems([...ENGINE_UI, { name: "NEWSYNTH", knobs: [], sheets: [], presets: [] }]);
  ok(added.some((p) => p.includes("NEWSYNTH has no section")), "guides: an engine added without a section fails");

  const quick = readFileSync(join(ROOT, "docs", "orangecat", "GUIDE.md"), "utf8");
  const sections = new Map(quick.split(/^### /m).slice(1).map((s) => [s.split("\n")[0].trim(), s.split(/^## /m)[0]]));
  const bad = [];
  for (const e of ENGINE_UI) {
    const s = sections.get(e.name);
    const home = s && s.match(/^HOME: (.*)\.$/m);
    if (!s) bad.push(`${e.name}: no section`);
    else if (!home || home[1].replace(/\*\*/g, "") !== e.knobs.filter(Boolean).join(", ")) bad.push(`${e.name}: its HOME line is not ${e.knobs.join(", ")}`);
  }
  for (const n of sections.keys()) if (!names.includes(n)) bad.push(`${n}: not an engine of the firmware`);
  ok(!bad.length, "guides: the quick guide has a paragraph for every engine, with the HOME knobs the firmware shows" + (bad.length ? ` (${bad.slice(0, 4).join("; ")})` : ""));

  const q = unknown(quick);
  ok(!q.length, "guides: the quick guide names no control or page the firmware's tables do not have" + (q.length ? ` (${q.slice(0, 8).join(", ")})` : ""));
  const hand = strings([SRC.engines, SRC.enginesText, SRC.before.filter((b) => b.id === "standard"), SRC.after.filter((b) => ["dubrec", "install"].includes(b.id))], []);
  const c = unknown(hand.filter((s) => s !== s.toLowerCase()).join("\n"));
  ok(!c.length, "guides: the controls guide's engine, DUB and install sentences name nothing the tables do not have" + (c.length ? ` (${c.slice(0, 8).join(", ")})` : ""));
  ok(unknown("Turn FLANGE on the WOBBLER page").length === 2, "guides: a made-up control or page name is caught");

  const md = outputs().md;
  const limits = knownLimits();
  ok(limits.length > 0 && limits.every((l) => md.includes("- " + l)), `guides: the ${limits.length} known limits are CHANGES.md's Nightly notes, word for word`);
}
