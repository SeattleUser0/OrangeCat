#!/usr/bin/env python3
# tests/build_switches_test.py: every build switch reaches the compiler (Round 33, the owner: OC_STEREO was missing from tools/build.py's list,
# so `ci_step.py build --switch OC_STEREO=1` built the mono firmware without a word).
#
# A switch is an OC_* or MELODEE_* name the firmware or the module sources test in #if/#ifdef/#ifndef/#elif and either never define or
# define only as a default under "#ifndef NAME". Every one must be in app_flags()'s pass-through list in tools/build.py, or in EXEMPT
# below with the reason it does not reach the target compiler that way. Every switch a doc names as NAME=VALUE (docs/**/*.md) and the
# sources still test is checked the same way. Include guards (*_H) are not switches.
import re, sys, pathlib

R = pathlib.Path(__file__).resolve().parent.parent
NAME = r"(?:OC|MELODEE)_[A-Z0-9_]+"

EXEMPT = {
    # host tests set these with -D (tests/run_tests.sh, the parity runners); never a target build
    "MELODEE_LEGACY_EXTRAS": "host reference tests only (retired TRIO, WHEEL, PHYS)",
    "MELODEE_RECORD_CURSOR": "host comparison of the reference scanner",
    "MELODEE_RECORD_QUEUE": "host comparison of the countdown comparator",
    "MELODEE_MONITOR": "host monitor hook",
    "OC_MODULE_HOST": "a module compiled for the host parity runners",
    "OC_MOD_HOST_XIP": "the host's stand-in for a module's flash address",
    "OC_PACK_HOST": "the host's stand-in pack",
    "OC_FX_TEST_HOOK": "host test hook",
    "OC_KDEF_TEST_HOOK": "host test hook",
    "OC_SCENE_DRAW_ONLY": "host screen tests",
    "OC_FEED_COUNT": "host test counter of the watchdog feeds",
    # values tools/build.py sets by its own route, not as an on/off switch
    "MELODEE_ID": "the identity, from the build mode (tools/build.py)",
    "MELODEE_USB_PID": "the loader's USB id, a constant of loader.c",
    "OC_PACK_HASH": "generated from the pack (build/gen/oc_pack_tables.h)",
    "OC_PACK_LEN": "the host tests' stand-in; the target's comes from the pack",
    "OC_PACK_XIP": "set by tools/build.py for every target build and module",
    "OC_LDR_CUT": "the bench loader, set by tools/build.py only from OC_LDR_CUT=1 (never published)",
    "OC_FW_VERSION": "from the VERSION file through the build (card_install.c's default is the host's)",
    # macros with a default a host test may override; not switches of the target
    "OC_APP_XIP": "address macro", "OC_FEED": "the watchdog feed macro", "OC_MOD_GEO_QUAL": "a qualifier a host test relaxes",
    "OC_MOD_LOW_OK": "a predicate macro", "OC_MOD_XIP_PTR": "address macro", "OC_BORROW": "derived from OC_PJ4_LDR in core.h",
    "OC_BOOT_SAMPLE": "set in fm1_flash.h itself", "MELODEE_DUB": "set in audio_batch.h itself",
    # the owner's decisions
    "OC_TRK_RELEASE": "the owner decided against the automatic release (Round 24): deliberately not passed",
}


def passed():
    src = (R / "tools/build.py").read_text()
    m = re.search(r"\ndef app_flags\(\):(.*?)\n(?=def )", src, re.S)
    assert m, "tools/build.py: app_flags() not found"
    return set(re.findall(rf'"({NAME})"', m.group(1)))


def switches():
    used, defined, defaults = set(), set(), set()
    for p in sorted((R / "firmware").rglob("*.[ch]")) + sorted((R / "tools/module").rglob("*.[ch]")):
        t = p.read_text(errors="ignore")
        for line in t.splitlines():
            if re.match(r"\s*#\s*(if|ifdef|ifndef|elif)\b", line):
                used |= set(re.findall(rf"\b({NAME})\b", line))
        dflt = set(re.findall(rf"#\s*ifndef\s+({NAME})\s*\n\s*#\s*define\s+\1\b", t))
        defaults |= dflt
        defined |= set(re.findall(rf"#\s*define\s+({NAME})", t)) - dflt
    sw = (used - defined) | (defaults & used)
    return {n for n in sw if not n.endswith("_H")}


def documented():
    names = set()
    for p in (R / "docs").rglob("*.md"):
        names |= set(re.findall(rf"\b({NAME})=[0-9A-Za-z]", p.read_text(errors="ignore")))
    return names


def main():
    ok, sw, docs, fl = True, switches(), documented(), passed()
    missing = sorted(n for n in sw if n not in fl and n not in EXEMPT)
    docs_missing = sorted(n for n in (docs & sw) if n not in fl and n not in EXEMPT)
    stale = sorted(n for n in EXEMPT if n not in sw)
    for n in missing:
        print(f"FAIL build switch {n}: tested in the sources, not passed by tools/build.py app_flags() and not exempt"); ok = False
    for n in docs_missing:
        print(f"FAIL documented switch {n}=...: does not reach the compiler"); ok = False
    for n in stale:
        print(f"note: exempt {n} is no longer tested in the sources (remove it from EXEMPT)")
    print(f"{'ok  ' if ok else 'FAIL'} build switches: {len(sw)} in the sources, {len(fl)} passed by tools/build.py, {len(EXEMPT)} exempt with a reason")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
