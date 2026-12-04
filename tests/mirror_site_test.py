#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""web-r3 round 3 (Session D), audit I5 and I6.
I6: web/mirror_site.py copies the set manifest of every module choice an entry lists (derived from the entry's own .ocm names, as
    make_site.py names the sets), so a module added to the build (WHEEL) is not dropped at the next Nightly deploy.
I5: make_site.FX_NAMES (module id -> name) equals docs/orangecat/MODULE_IDS.md, and the DUB row equals DUBK_MODULE_ID in the firmware; (Release 3 step 8a) the
    REVERB MODES row equals FX2_MODULE_ID and is the one optional effect module."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web"))
import make_site       # noqa: E402
import mirror_site     # noqa: E402

fails = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


entry = {"ocm": ["orangecat-shapes-0.16.0-abc.ocm", "orangecat-prophet-0.16.0-abc.ocm", "orangecat-wheel-0.16.0-abc.ocm",
                 {"url": "orangecat-dub-0.16.0-abc.ocm", "kind": 1, "module_id": 1}]}
check(mirror_site.set_choices(entry) == ["pack", "shapes", "prophet", "wheel", "dub"], "set choices: pack, then every module of the entry (wheel included), effect modules too")
check(mirror_site.set_choices({}) == ["pack"], "set choices: an entry with no module has the pack set only")

# the mirror takes exactly the sets make_site writes: the same rule on the same names
src = (ROOT / "web" / "make_site.py").read_text()
check('re.fullmatch(r"orangecat-([a-z0-9]+)-.*\\.ocm", fname)' in src, "make_site.py still names its sets by orangecat-NAME-*.ocm (the rule mirror_site.set_choices follows)")

# I5
ids = {}
for line in (ROOT / "docs" / "orangecat" / "MODULE_IDS.md").read_text().splitlines():
    m = re.match(r"\|\s*(\d+)\s*\|\s*([A-Z0-9 ]+?)\s*\|", line)
    if m:
        ids[int(m[1])] = m[2]
check(ids == make_site.FX_NAMES, f"MODULE_IDS.md == make_site.FX_NAMES ({ids})")
h = (ROOT / "firmware" / "src" / "dub_kern.h").read_text()
m = re.search(r"#define DUBK_MODULE_ID (\d+)u", h)
check(bool(m) and ids.get(int(m[1])) == "DUB TAPE", "the DUB row is DUBK_MODULE_ID of dub_kern.h")
# (Release 3 step 8a) the reverb bank's row is the send host's module id, and the installer page offers it unticked
m = re.search(r"#define FX2_MODULE_ID (\d+)u", (ROOT / "firmware" / "src" / "fx_send.h").read_text())
check(bool(m) and ids.get(int(m[1])) == "REVERB MODES", "the REVERB MODES row is FX2_MODULE_ID of fx_send.h")
check(bool(m) and make_site.FX_OPTIONAL == {int(m[1])}, "make_site.FX_OPTIONAL is the reverb bank alone: offered, not ticked by default (DUB TAPE is not optional)")
# (Release 3 step 8b) the FX layer bank's row is the master host's module id, and the installer page lists it with DUB TAPE (ticked: not optional)
m = re.search(r"#define FX3_MODULE_ID (\d+)u", (ROOT / "firmware" / "src" / "fx_master.h").read_text())
check(bool(m) and ids.get(int(m[1])) == "FX LAYER" and int(m[1]) not in make_site.FX_OPTIONAL, "the FX LAYER row is FX3_MODULE_ID of fx_master.h, and it is not optional (ticked by default on the installer page)")
# B2 I7: Orange Cat's site run is installer_only: no manual is published, and the pages that link a manual do not (nav of the installer, the editor)
# (engines-ship) the engine modules the site offers unticked (make_site.ENGINE_OPTIONAL) are the ones a shipping firmware registers (core.h ENG_MODS_SHIP), named as the
# modules name themselves (tools/build.py MODULES), and the page's planner (web/fm1place.js ENG_GEO_TAIL) asks the sectors oc_module.c's tail rows give them
core_h = (ROOT / "firmware" / "src" / "core.h").read_text()
num = {m[1]: int(m[2]) for m in re.finditer(r"#define ENGI_([A-Z0-9_]+) (\d+)u", core_h)}
ship = re.search(r"#define ENG_MODS_SHIP\(e\)(.*?)\n(?!\s+\|\|)", core_h, re.S)[1]
ship_ids = {num[n] for n in re.findall(r"ENGI_([A-Z0-9_]+)", ship)}
check(set(make_site.ENGINE_OPTIONAL) == ship_ids, f"make_site.ENGINE_OPTIONAL {sorted(make_site.ENGINE_OPTIONAL)} is core.h ENG_MODS_SHIP {sorted(ship_ids)}")
sys.path.insert(0, str(ROOT / "tools"))
import build as _build  # noqa: E402
names = {spec["name"] for spec in _build.MODULES.values() if spec.get("kind", 0) == 0}
check(all(n in names for n in make_site.ENGINE_OPTIONAL.values()), "every optional engine's name is a module's own name (tools/build.py MODULES)")
oc_mod = re.sub(r"/\*.*?\*/", "", (ROOT / "firmware" / "src" / "oc_module.c").read_text(), flags=re.S)
mods = re.search(r"#elif OC_ENGINE_MODS(.*?)#else", oc_mod, re.S)[1] + re.search(r"#if OC_WAVE.*?#if OC_MOD_TAIL(.*?)#else", oc_mod, re.S)[1]
tail = {num[m[1]]: int(m[2]) for m in re.finditer(r"\{\s*ENGI_([A-Z0-9_]+),\s*(\d+)u,\s*0x3FFFFu\s*\}", mods)}
place = (ROOT / "web" / "fm1place.js").read_text()
geo_tail = {int(m[1]): int(m[2]) for m in re.finditer(r"(\d+): \{ sectors: (\d+), starts: 0x3FFFF \}", place.split("const ENG_GEO_TAIL")[1].split("};")[0])}
check(set(tail) == ship_ids and all(geo_tail.get(e) == n for e, n in tail.items()), f"oc_module.c's tail rows {tail} are fm1place.js ENG_GEO_TAIL's for every shipped engine module")
os_src = (ROOT / "tools" / "orangecat_site.py").read_text()
check("installer_only=True" in os_src, "orangecat_site.py publishes with installer_only=True (no manual, no Melodee redirect page)")
for page in ("web/index_pkg.html", "web/editor.html"):
    t = (ROOT / page).read_text()
    check("../manual/" not in t and "webapp/manual" not in t, f"{page}: no link to an unpublished manual")
    if page.endswith("index_pkg.html"):            # (the editor's footer credits the upstream source: "based on")
        check("keremimo" not in t, f"{page}: no link to the Melodee repository")
sys.exit(1 if fails else 0)
