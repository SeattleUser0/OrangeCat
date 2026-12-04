/* SPDX-License-Identifier: GPL-3.0-only
 * Orange Cat 0.10.0 (module PoC step 5): the module loader. A loadable engine (the sources in tools/module, fw_api.h) is found in the
 * MODULE area of the flash map at boot, checked, and registered in the engine table (engines.c eng_register).
 *
 * Where a module is
 *   (Release 3 step 1: the area is 18 sectors, 0xC2000..0xD3FFF, with a start at every sector; the numbering keeps its origin at 0xC8000; the six sectors below it are the
 *   module area's only after the first boot has moved the record store out of them: smp_modules_low. The text below is the 12 sector area of 0.12.1.)
 *   The module area is 12 sectors, 0xC8000..0xD3FFF. SHAPES' module is 6 sectors, so it has two places it can be linked for, "starts" 0 and 6
 *   (sector index in the area; tools/build.py --module makes one image for each and the .ocm carries both). The installer writes a
 *   replacement BESIDE the old module when another start is free (0.10.1; before that the code said in place while this comment said beside):
 *   the new module is written there, its header page last, read back from the flash and checked as the loader checks it, and only then is
 *   the old module taken out of the table and its start erased. A power cut at any point before the new header page is programmed leaves
 *   the old module; after it, the new one (or, in the instant between the commit and the first erase of the old start, both: the lower
 *   start is used, and both are good). Only when no other start is free is a replacement written IN PLACE: the old module is erased first
 *   and a power cut leaves none (the web page and the card browser say so before they start). The loader looks at both starts.
 *   Flash offset 0xC8000 reads at XIP 0x020C4000 (FM1_XIP: the loader header takes the first 0x4000): that is where start 0 runs.
 *
 * The checks (in this order; the first that fails names the state of the start)
 *   MD_EMPTY    the first word is not FW_MOD_MAGIC (erased, or never written): nothing there, no message
 *   MD_TORN     the header's CRC-32 (hcrc) is wrong: an install cut off, or flash damage; the installer writes the header page LAST, so a
 *               torn install normally leaves no magic at all, and this is the rarer case
 *   MD_REFUSED  fw_module_check said no (another interface identifier, another table address, a table the firmware does not have): the
 *               module was built for another firmware. `why` has fw_module_check's code
 *   MD_BAD_HDR  a field is out of range: link_addr is not where this start runs, length is not a multiple of 4 or does not fit the start,
 *               engine_ptr is outside the code, the engine number is not one a module may supply, state_size is 0 or too big, or the
 *               asset pack the tables come from is not this build's (pack_hash)
 *   MD_BAD_CRC  the CRC-32 of the code (bytes 0x100..length) differs from the header's: a damaged or partly written module
 *   MD_BAD_TAIL (0.10.1) the CRC is right but a sector of the module ends in 80 bytes the update loader would take for one of its update
 *               records (below): an OTA update would erase that sector and with it the module. `why` is the sector, counted from 1. Not
 *               registered. tools/build.py --module moves the code on until no sector does, so this is a module built by something else,
 *               or damage that happened to land there
 *   MD_CRASHED  the last boot died in its first 30 s with this module in use (below): skipped until a power cycle or until it is
 *               installed or removed again
 *   MD_NOSLOT   the engine number is a built-in one and OC_MODULE_WINS is 0 (eng_register: EM_SHADOWED), or two valid modules claim the same number
 *   MD_OK       registered
 * The update loader's record rule (0.10.1)
 *   loader/ldr_core.c erases any data sector between 0x93000 and 0xFC000 whose last 256 bytes, read as 80 bytes, look like one of its update
 *   records: bytes 6..7 are 0x5441 and the first word is not 0 and is the CRC-16 of bytes 2..79. The pack has had the check since 0.8.0
 *   (pk_tail); a module has it now, in three places that apply one rule (oc_pack.c's pk_record_like): tools/build.py --module (moves the
 *   code on 4 bytes at a time until no sector tail of the image matches; no package otherwise), oc_mod_end (reads the tails of the code it
 *   was given, from the flash, before it programs the header: a module that fails is refused, rc 8, MI_TAIL, and never registered) and
 *   oc_mod_check (every sector the module covers, MD_BAD_TAIL). The sectors a module covers are those that start inside its length; the
 *   bytes after its end are erased flash.
 *
 * Two valid modules for one engine number: (0.11.1) the one with the higher header version is registered; on equal versions the one at the higher
 * start (a replacement is written to the free start). The other is erased at that boot (not while lg_incomplete, and an erase error leaves it for the
 * next boot), and until then it is MD_NOSLOT. (The installer never leaves two; a crash between "write the new" and "erase the old" does.)
 * Equal versions are the weak case: a replacement of the SAME version written to start 0 over an old module at start 1, cut before the old erase,
 * leaves the old one in charge at the next boot.
 *
 * The crash mark
 *   A module that crashes the firmware must not keep it from starting. main.c's boot guard (bootguard.failed) counts a boot that died in its first
 *   30 s. The mark is a second word in .noinit: `inuse`, a bit per start, set (oc_mod_note_use, called from the main loop in those 30 s) when a
 *   track plays the engine a registered module supplies. At the next boot: bootguard.failed != 0 and the bit is set -> the module is marked
 *   banned (MD_CRASHED) and not registered; the boot goes on without it. Tracks that used it fall to the engine table's answer for the number
 *   (the built-in SHAPES when it is built in, else the retired slot, as for any engine that is not there). `banned` stays until power is lost (the noinit
 *   RAM is gone) or the start is installed or removed (oc_mod_unban). Neither the bits nor the bans are written to flash.
 *   Beyond the first 30 s (0.10.1): the boot guard does not see a death later than that, so a module that crashes reliably after 30 s would
 *   reboot the unit for ever. oc_modguard also keeps `run` (1 from the first boot until an orderly reset: reset_intended, i.e. UBOOT, an update; a
 *   power loss clears the RAM) and, per start, `unclean`. The reset reason does not tell an orderly reset from a crash on this chip (a fault ends in
 *   fm1_reboot, which is also what a soft reset is), so the firmware's own mark is used: at a boot with `run` still 1 the last session died (the
 *   watchdog, a CPU exception, a hang); each start whose module's engine a track held in it (`inuse`, now set all session, not only in the first 30 s)
 *   has `unclean` + 1, any other start (or a clean end) is back to 0. Three in a row bans the module as above and the screen says
 *   MODULE BANNED SHAPES once (oc_mod_ban_notice). The 30 second rule bans at the first death, as before.
 *
 * The PC guard (hal/fm1_guard.h)
 *   Instruction fetch is allowed in [0x02000120, _etext] and the SRAM code window. A module runs from the module area, beyond _etext. When one is
 *   registered the loader sets fm1_guard_code_end to the last byte of the highest module, before main.c enables the guard; with none the
 *   window is what it was. The window then also holds the flash between (the pack, the library); the hardware has one such window (two PC limit
 *   pairs exist, LIMIT1 is the SRAM code window), so that is the cost of a module: a wild jump into the pack or the library is not caught while one is
 *   registered. (0.10.1) oc_mod_boot rewrites LIMIT0_H at its end (fm1_guard_pc_window), so an install or remove in a running session moves the window at
 *   once; 0.10.0 left the old one until the next reset. (0.11.1) ONE helper (oc_mod_window) writes it from what is registered, on every path that
 *   registers or unregisters a module: oc_mod_boot, oc_mod_park, and the erase-error path of an in-place begin.
 *
 * Host tests: tests/oc_module_test.c (a simulated NOR: every refusal, the crash mark, a good module, two modules).
 *
 * Revisions:
 * (Orange Cat 0.13.7) a module's hot set (engine_t hot) is checked in flash (oc_mod_hot_check: inside its code or the pack's tables, MD_BAD_HDR else) and handed to
 *   eng_register_hot; a set that does not fit the arena is NO ROOM (MD_NOSLOT, why 4)
 * (Orange Cat 0.13.5) the geometry table can be made writable by a host test (OC_MOD_GEO_QUAL); nothing else changed.
 * (Orange Cat 0.13.4) oc_mod_image_check / oc_mod_hdr_matches / oc_mod_pages_check_rd: the checks of an image take a reader, so the card checks the file it is about to write
 * with the code oc_mod_end and the boot check use; oc_mod_tails is oc_pack.c's oc_rule_tails over the flash.
 * (Orange Cat 0.13.4, Hardening 1) oc_mod_end runs the page descriptor check before the commit (it was only in the boot check after it).
 * (Orange Cat 0.10.1) module sector tails against the update loader's record rule
 * (Orange Cat 0.11.0) ED_ENGINES (125) and the Engines table in the web page; module header gains version; lint fix for the host window constant
 * (Orange Cat 0.11.1) every path that takes a module out of the table writes the PC window
 * (Orange Cat 0.12.0) a module's pages as data (fw_pages.h), the Prophet's number is a module slot
 * (Orange Cat 0.12.1) the Prophet as a module at 8 sectors, three module starts, a module of another engine in the way is refused and named
 * (Orange Cat 0.12.2) fuzzers for the library group, the pack and the module loader; the loser of two modules no longer erases the winner's sectors; module link overflow...
 * (Orange Cat 0.16.0) oc_mod_reg widens the PC window to the module inside its critical section: an engine module registered in a running session under a track that is on
 *   the engine (WHEEL's and the Prophet's block hooks run every block) was called by the next audio interrupt while LIMIT0_H was still below it (tests/oc_module_test.c, "PC window")
 * (Orange Cat 0.14.0) WHEEL (engine 7) as a module: 4 sectors (2,920 B built), starts 0 and 1 (sectors 0 and 6): beside SHAPES at 0, beside the Prophet at 4
 *   0.10.0: first version.
 *   0.10.1: the crash count beyond the first 30 s (oc_mod_power_on, oc_mod_ban_notice); the update loader's record rule on the sector tails (MD_BAD_TAIL, MI_TAIL, oc_mod_tails). A replacement is written beside the old
 *           module when another start is free (oc_mod_plan, oc_mod_inplace, mw.inplace); the header comment now says what the code does.
 *   0.11.1: two valid modules of one engine at boot (a cut between the commit of a replacement and the erase of the old one): the higher header version
 *           wins, on equal versions the higher start; the loser is erased at that boot (oc_mod_boot). Before it the lower start won and the next install went in place.
 *           oc_mod_window, the one helper for the PC guard's window (an in-place begin that failed to erase, and an install abandoned without its end, left it wide).
 *           oc_mod_note_engine: the project load marks the module's use as it gives a track the engine (a death before the main loop's first pass is attributed).
 *           oc_mod_reload: every oc_mod_boot from a running session (end of an install, remove) first takes the engine out of the table and parks its voices
 *           (oc_mod_park_voices); the table's two stores are one critical section there (oc_mod_reg, oc_mod_unreg).
 *   0.12.1: three starts (sector 0, 6 and 4; oc_mod_geo): SHAPES takes 6 sectors (starts 0, 1), the Prophet 8 (sectors 0 and 4). A candidate whose span shares a sector with a
 *           usable module of ANOTHER engine is blocked, never erased (oc_mod_plan, oc_mod_blocked_by; MI_NOFREE); the same engine's module is replaced beside or in place as before.
 */
#ifndef FM1_GUARD_CODE_END_DEFINED                             /* hal/fm1_guard.h declares it; a host build has no guard header */
static uint32_t fm1_guard_code_end;
#include "../hal/fm1_guard_pc.h"
#define OC_HOST_ETEXT 34078720u                                 /* a host build's _etext (any value above the image: the lint keeps hex addresses in hal/) */
static uint32_t host_pc_hi, host_pc_sets;                       /* what the device's LIMIT0_H would hold, and how often it was written */
static void fm1_guard_pc_window(void) { host_pc_hi = fm1_guard_pc_hi(fm1_guard_code_end, OC_HOST_ETEXT); host_pc_sets++; }
#endif
/* FL_XIP(off): the XIP address of flash offset off (hal/fm1_flash.h on the device; tests/hostsim.c for a host build) */
/* (Release 3 option A, FLASH_MAP_R3.md 10 and its review 10.9) the modules have two PLACES: the area (18 sectors, 0xC2000..0xD3FFF) and the tail region (OC_MOD_TAIL
 * sectors ending at 0x90FFF, the freed end of the app area). OC_MOD_TAIL is 0 until the stub window's bench gate allows the region: then the build sets 3 (0x8E000..0x90FFF). A start, a span and an
 * erase are always inside ONE place; a sector is the signed number from the area's first sector (0 = 0xC2000; the tail's are -52 .. -50), never an unsigned index. */
#define OC_MOD_AREA_STARTS 18u
#define OC_MOD_STARTS (OC_MOD_AREA_STARTS + OC_MOD_TAIL)       /* (Release 3 step 1) the places a module can start: every sector of the 18 (0.12.1: three, sector 0, 6 and 4 of 0xC8000) */
#define OC_MOD_AREA 18u                                        /* sectors in the area, 0xC2000..0xD3FFF (ST_MODULE_LO); 0.12.1: 12 from 0xC8000 */
#define OC_MOD_BASE_SECTOR 6u                                  /* the area sector of 0xC8000, where the published packages' start numbering begins */
/* start number -> sector from 0xC8000, signed: the numbering a package carries (its start field) and the page shows. The published packages' starts 0, 1, 2 are the sectors 0, 6 and 4
 * from there; 3.. the other sectors of 0xC8000..0xD3FFF (1, 2, 3, 5, 7 .. 11); 12..17 the six below it, numbered downward (-1 .. -6). The area itself starts at 0xC2000, six
 * sectors lower: OC_MOD_START_SECTOR is the sector in the area (0 = 0xC2000), OC_MOD_START_REL the signed one. */
#define OC_MOD_TAIL_REL (-58)                                  /* the tail region's first sector from 0xC8000: flash 0x8E000; starts 18.. are its sectors upward */
_Static_assert(OC_MOD_TAIL == 0u || OC_MOD_TAIL == 3u, "the tail region is 0x8E000..0x90FFF (3 sectors) or absent");
_Static_assert(sizeof oc_modguard.unclean == OC_MOD_STARTS, "the guard record has a count for every start");
static const int8_t oc_mod_sect[OC_MOD_STARTS] = { 0, 6, 4, 1, 2, 3, 5, 7, 8, 9, 10, 11, -1, -2, -3, -4, -5, -6,
#if OC_MOD_TAIL
                                                   OC_MOD_TAIL_REL, OC_MOD_TAIL_REL + 1, OC_MOD_TAIL_REL + 2,
#endif
                                                 };
#define OC_MOD_START_REL(i) ((int32_t)oc_mod_sect[i])
#define OC_MOD_START_SECTOR(i) ((int32_t)(OC_MOD_START_REL(i) + (int32_t)OC_MOD_BASE_SECTOR))   /* signed: the area's are 0..17, the tail's -52..-50 */
#define OC_MOD_TAIL_S0 ((int32_t)OC_MOD_TAIL_REL + (int32_t)OC_MOD_BASE_SECTOR)
/* the place a sector is in: 0 the area, 1 the tail, -1 neither (the pack, the stores, the app: never a module's) */
static int oc_sec_place(int32_t sec)
{
    if (sec >= 0 && sec < (int32_t)OC_MOD_AREA) return 0;
    if (OC_MOD_TAIL && sec >= OC_MOD_TAIL_S0 && sec < OC_MOD_TAIL_S0 + (int32_t)OC_MOD_TAIL) return 1;
    return -1;
}
/* n sectors from sec lie in one place, wholly */
static int oc_span_ok(int32_t sec, uint32_t n)
{
    return n >= 1u && n <= OC_MOD_AREA && oc_sec_place(sec) >= 0 && oc_sec_place(sec + (int32_t)n - 1) == oc_sec_place(sec);
}
/* the sectors from sec to the end of its place (0: no place) */
static uint32_t oc_sec_room(int32_t sec)
{
    int p = oc_sec_place(sec);
    return p == 0 ? (uint32_t)((int32_t)OC_MOD_AREA - sec) : p == 1 ? (uint32_t)(OC_MOD_TAIL_S0 + (int32_t)OC_MOD_TAIL - sec) : 0u;
}
static uint32_t oc_sec_flash(int32_t sec) { return (uint32_t)((int32_t)ST_MODULE_LO + sec * 0x1000); }
_Static_assert((int32_t)ST_MODULE_LO + OC_MOD_TAIL_S0 * 0x1000 == 0x8E000 && (int32_t)ST_MODULE_LO + (OC_MOD_TAIL_S0 + 3) * 0x1000 == 0x91000,
               "the tail region is flash 0x8E000..0x90FFF: it ends at the marker's sector (hal/fm1_flash.h FL_TAIL_LO / FL_TAIL_HI, the loader's LDR_BODY_END)");
#ifdef FL_TAIL_LO                                              /* the firmware build includes hal/fm1_flash.h first: the two must agree */
_Static_assert((int32_t)ST_MODULE_LO + OC_MOD_TAIL_S0 * 0x1000 == (int32_t)FL_TAIL_LO, "the tail region starts at FL_TAIL_LO");
#endif
/* the six sectors below 0xC8000 are the module area's only once the first boot has moved the record store out of them (smp_slot.c smp_claim; FLASH_MAP_R3.md 4B):
 * until then they may hold a live record part, so no start there is allowed, read, planned or erased */
#ifndef OC_MOD_LOW_OK
#define OC_MOD_LOW_OK() smp_modules_low()
#endif
static int oc_mod_low(int32_t sec) { return sec >= 0 && sec < (int32_t)OC_MOD_BASE_SECTOR; }     /* one of the six below 0xC8000 */
static int oc_mod_start_ok(uint32_t i) { return oc_sec_place(OC_MOD_START_SECTOR(i)) >= 0 && (!oc_mod_low(OC_MOD_START_SECTOR(i)) || OC_MOD_LOW_OK()); }
#define OC_MOD_MAXLEN (8u * 0x1000u)                           /* the most any module may be (the Prophet's 8 sectors); oc_mod_geo has each engine's own */
/* (0.12.1) What a module of each engine looks like: how many sectors its image may take and which starts it may be linked for (a bit a start number).
 * SHAPES: 6 sectors, starts 0 and 1 (sectors 0 and 6). The Prophet: 8 sectors, starts 0 and 2 (sectors 0 and 4). Spans of different engines overlap, so
 * no SHAPES module can stand beside a Prophet module in a 12 sector area (the planner refuses; see oc_mod_plan). */
typedef struct { uint8_t engine, sectors; uint32_t starts; } oc_mod_geo_t;
#ifndef OC_MOD_GEO_QUAL
#define OC_MOD_GEO_QUAL const                           /* (0.13.5) a host test defines it empty to change the geometries for one case (tests/card_install_test.c) */
#endif
static OC_MOD_GEO_QUAL oc_mod_geo_t oc_mod_geo[] = { { ENGI_SHAPES, 6u, 0x03u }, { ENGI_PROPHET, 8u, 0x05u },
#if OC_MOD_TAIL
                                                     { ENGI_WHEEL, 1u, 0x3FFFFu },  /* (option A, FLASH_MAP_R3.md 10.4) WHEEL re-cut: one sector (2,928 B), any start of the area. Its package carries 18 variants (the .ocm limit), so not the tail's starts */
#else
                                                     { ENGI_WHEEL, 4u, 0x03u },     /* (0.14.0) WHEEL: 4 sectors at sector 0 or 6: beside SHAPES (0) or the Prophet (4) */
#endif
#if OC_CANDIDATES
                                                     { ENGI_SEM, 4u, 0x03u }, { ENGI_HADES, 4u, 0x03u },   /* (0.14.0) the candidates of a measurement build */
#if OC_MOD_TAIL                                              /* (engines-b) the four built as modules, re-cut as WHEEL is: the sectors they need, any start of the area that holds them (oc_mod_allowed's span check) */
                                                     { ENGI_FMBELL, 1u, 0x3FFFFu }, { ENGI_SUPERSAW, 1u, 0x3FFFFu }, { ENGI_DDDD, 2u, 0x3FFFFu },   /* (engines-ship) FMBELL, DDDD, AETHER, ARC too */
                                                     { ENGI_AETHER, 1u, 0x3FFFFu }, { ENGI_BRASS, 4u, 0x3FFFFu }, { ENGI_MIXTUR, 2u, 0x3FFFFu }, { ENGI_ARC, 3u, 0x3FFFFu },
                                                     { ENGI_X0X303, 3u, 0x3FFFFu },
#else
                                                     { ENGI_FMBELL, 1u, 0x03u }, { ENGI_SUPERSAW, 4u, 0x03u }, { ENGI_DDDD, 2u, 0x03u },    /* (0.14.1) op1r's synths: WHEEL's geometry; (engines-ship) FMBELL, DDDD, */
                                                     { ENGI_AETHER, 1u, 0x03u }, { ENGI_BRASS, 4u, 0x03u }, { ENGI_MIXTUR, 4u, 0x03u }, { ENGI_ARC, 3u, 0x03u },   /* AETHER and ARC their own sizes */
                                                     { ENGI_X0X303, 4u, 0x03u },   /* (engines-b) X0X's TB-303, the same */
#endif
#elif OC_ENGINE_MODS                                        /* (engines-b) the four a shipping build takes as modules: the candidates' rows */
#if OC_MOD_TAIL
                                                     { ENGI_X0X303, 3u, 0x3FFFFu }, { ENGI_SUPERSAW, 1u, 0x3FFFFu }, { ENGI_BRASS, 4u, 0x3FFFFu }, { ENGI_MIXTUR, 2u, 0x3FFFFu },
                                                     { ENGI_FMBELL, 1u, 0x3FFFFu }, { ENGI_DDDD, 2u, 0x3FFFFu }, { ENGI_AETHER, 1u, 0x3FFFFu }, { ENGI_ARC, 3u, 0x3FFFFu },   /* (engines-ship) their sizes: 2,324, 4,904, 4,048, 11,888 B (with the page descriptors) */
#else
                                                     { ENGI_X0X303, 4u, 0x03u }, { ENGI_SUPERSAW, 4u, 0x03u }, { ENGI_BRASS, 4u, 0x03u }, { ENGI_MIXTUR, 4u, 0x03u },
                                                     { ENGI_FMBELL, 1u, 0x03u }, { ENGI_DDDD, 2u, 0x03u }, { ENGI_AETHER, 1u, 0x03u }, { ENGI_ARC, 3u, 0x03u },   /* (engines-ship) at sector 0 or 6, their own sizes */
#endif
#endif
#if OC_WAVE                                                  /* (wave-engine) WAVE: its code and starter tables (tools/build.py "wave") */
#if OC_MOD_TAIL
                                                     { ENGI_WAVE, 6u, 0x3FFFFu },   /* (November 30) 6 sectors: 22,568 B with the half frames, 2,008 B of headroom (wave-bank: 7 while 24,572 B left no room) */
#else
                                                     { ENGI_WAVE, 6u, 0x05u },      /* (starts 0 and 2: sectors 0 and 4, as the Prophet) */
#endif
#endif
                                                   };
static OC_MOD_GEO_QUAL oc_mod_geo_t *oc_mod_geo_of(uint32_t engine)
{
    uint32_t k;
    for (k = 0; k < sizeof oc_mod_geo / sizeof oc_mod_geo[0]; k++)
        if (oc_mod_geo[k].engine == engine)
            return &oc_mod_geo[k];
    return 0;
}
static int oc_mod_allowed(uint32_t engine, uint32_t i)      /* may a module of this engine start at start i */
{
    const oc_mod_geo_t *g = oc_mod_geo_of(engine);
    return g && i < OC_MOD_STARTS && ((g->starts >> i) & 1u) && oc_span_ok(OC_MOD_START_SECTOR(i), g->sectors) && oc_mod_start_ok(i);
}
static int oc_mod_fits(uint32_t engine, uint32_t i, uint32_t len)
{
    return oc_mod_allowed(engine, i) && len <= (uint32_t)oc_mod_geo_of(engine)->sectors * 0x1000u;
}
static uint32_t oc_mod_nsec(uint32_t len) { return (len + 0xFFFu) / 0x1000u; }
/* do the sectors [sect(i), +ni) and [sect(j), +nj) share a sector */
static int oc_mod_overlap(uint32_t i, uint32_t ni, uint32_t j, uint32_t nj)
{
    return OC_MOD_START_SECTOR(i) < OC_MOD_START_SECTOR(j) + (int32_t)nj && OC_MOD_START_SECTOR(j) < OC_MOD_START_SECTOR(i) + (int32_t)ni;
}
#define OC_MOD_STATE_MAX 16384u                                /* a sanity limit on state_size (bytes of arena per part) */
enum { MD_EMPTY, MD_TORN, MD_REFUSED, MD_BAD_HDR, MD_BAD_CRC, MD_CRASHED, MD_NOSLOT, MD_OK,
       MD_BAD_TAIL };                                          /* oc_mod.state[i]; MD_BAD_TAIL (0.10.1) is last so the numbers the web page knows stay */

#include "fw_fx.h"                                            /* (Release 3 step 4) the effect module's descriptor (kind 1..3) */
#include "fw_models.h"                                        /* (Release 3, the model picker) the MODELS module's block (kind 4: sound models for an engine, fw_models.h) */
#define OC_FX_ENGINE 0xFFFFu                                   /* oc_mod.engine[i] of an effect module: no engine number, never equal to a track's engine or a table index */
#define OC_FX_TABLE 8u                                         /* the Effects table: modules (banks) registered, keyed by module id */
#define OC_FX_MAX_SECTORS 8u                                   /* the most sectors an effect module may take */
/* (Release 3, the model picker) a kind 4 module goes by the module id FW_MODELS_ID(engine) through the id-keyed install path (oc_fxmod_*: the Effects table, FX_INFO,
 * FX_BEGIN, FX_REMOVE); its span may be the whole area (a pick of many models), an effect module's at most OC_FX_MAX_SECTORS */
#ifndef OC_MOD_XIP_PTR
#define OC_MOD_XIP_PTR(a) ((const void *)(uintptr_t)(a))      /* a module's address as a pointer: the device's XIP window; a host test maps it into its NOR */
#endif
static uint32_t oc_id_max_sectors(uint32_t mid) { return FW_MODELS_ID_P(mid) ? OC_MOD_AREA : OC_FX_MAX_SECTORS; }
static uint32_t oc_kind_max_sectors(uint32_t kind) { return kind == FW_MOD_KIND_MODELS ? OC_MOD_AREA : OC_FX_MAX_SECTORS; }
static void oc_mod_park_voices(uint32_t engine);
typedef struct { uint32_t module_id, version; uint8_t start, kind, nfx, state, why; } oc_fx_t;   /* one registered effect module */
static int oc_fx_find(uint32_t module_id);
static struct {
    uint8_t state[OC_MOD_STARTS];                              /* MD_* */
    uint8_t why[OC_MOD_STARTS];                                /* MD_REFUSED: fw_module_check's code; MD_NOSLOT: eng_register's, negated */
    uint32_t engine[OC_MOD_STARTS];                            /* the engine number the header names (valid once the header is) */
    uint32_t length[OC_MOD_STARTS];
    uint32_t version[OC_MOD_STARTS];                           /* (0.11.0) the header's version word (valid with the engine) */
    uint32_t hot[OC_MOD_STARTS];                               /* (0.13.7) the address of its engine_t's hot set, checked (oc_mod_hot_check), 0 none */
    uint8_t nhot[OC_MOD_STARTS];                               /* (0.13.7) and its length */
    uint8_t kind[OC_MOD_STARTS];                               /* (Release 3 step 4) the header's kind: 0 an engine, 1..3 an effect module */
    uint32_t mid[OC_MOD_STARTS];                               /* the effect module's id (0 for an engine) */
    uint8_t nfx[OC_MOD_STARTS];                                /* effects in its bank */
    uint32_t crc[OC_MOD_STARTS];                               /* (Round 26) the header's code CRC-32 (word 52), set once the code read back with it (oc_mod_check), else 0: MOD_INFO reports it */
    uint32_t hpg[OC_MOD_STARTS];                               /* (Round 26, review) the CRC-32 of the 256 byte header page as stored, less hcrc (bytes 0..55, 60..255: every header word, a MODELS module's pick block at 64..91), set with crc, else 0 */
    oc_fx_t fx[OC_FX_TABLE];                                   /* the Effects table: effect modules registered at boot, keyed by module id; there are no resident effects */
    uint8_t nfxmod;
} oc_mod;
/* the crash mark (core.h declares oc_modguard so that reset_intended can clear its count): survives a reset, not a power loss */
#define OC_MOD_UNCLEAN_MAX 3u                                  /* (0.10.1) sessions in a row that died with the module's engine in use: banned */

/* (Release 3 step 1) the boot scan above ran before smp_slot_boot decided whether the six low sectors are the module area's: when they are, look at them now and rebuild the
 * registry if one holds anything that looks like a module (a header magic); a unit with nothing there does no work */
static void oc_mod_low_rescan(void);
/* the XIP address a start runs at; the header there (device) or in the test's copy of the flash */
static uint32_t oc_mod_flash(uint32_t i) { return oc_sec_flash(OC_MOD_START_SECTOR(i)); }
static uint32_t oc_mod_link(uint32_t i) { return FL_XIP(oc_mod_flash(i)); }
#ifndef OC_MOD_HOST_XIP
static const fw_mod_hdr_t *oc_mod_hdr_ptr(uint32_t i) { return (const fw_mod_hdr_t *)(uintptr_t)oc_mod_link(i); }   /* registered by address: the header is read in place */
#endif

static void oc_mod_guard_init(void)
{
    uint32_t i;
    if (oc_modguard.magic != OC_MODGUARD_MAGIC) {
        oc_modguard.magic = OC_MODGUARD_MAGIC;
        oc_modguard.inuse = 0;
        oc_modguard.banned = 0;
        oc_modguard.run = 0;
        for (i = 0; i < sizeof oc_modguard.unclean; i++) oc_modguard.unclean[i] = 0;
        oc_modguard.notice = 0;
    }
}
/* an install or a removal of start i: the ban and the use mark for it are gone */
static void oc_mod_unban(uint32_t i)
{
    oc_mod_guard_init();
    oc_modguard.banned &= ~(1u << i);
    oc_modguard.inuse &= ~(1u << i);
    oc_modguard.unclean[i] = 0;
    oc_modguard.notice &= ~(1u << i);
}
/* (0.10.1) the update loader's rule on the sectors a module of `len` bytes at start i covers: 0 ok; else the sector, counted from 1, whose last
 * 256 bytes would be taken for an update record; -1 when the flash would not read */
static int oc_mod_tails(uint32_t i, uint32_t len)
{
    uint32_t base = oc_mod_flash(i);                            /* (0.13.4) the rule is oc_pack.c's oc_rule_tails: one copy for the flash and for the card's file */
    return oc_rule_tails(oc_rd_flash, &base, (len + 0xFFFu) / 0x1000u * 0x1000u, (len + 0xFFFu) / 0x1000u);
}
/* (0.12.0) the module's page descriptor, if its engine_t has one (engine_t.pages), checked on the flash bytes (fw_pages_check): the UI follows pointers
 * in it, so one that leaves the image refuses the module. The engine_t is read at the device layout (4 byte pointers); the host builds (8 byte pointers,
 * fake link addresses) skip this and test fw_pages_check on hand-built bytes (tests/mod_pages_test.c). 0 = fine or none. */
/* (0.13.4) ctx: {a reader, its context, the module's link address}: an address of the module's own space is read from the image at the offset from its link address */
typedef struct { oc_rd_t rd; void *ctx; uint32_t link; } oc_mod_rdctx_t;
static int oc_mod_rd(void *ctx, uint32_t addr, void *buf, uint32_t n)
{
    const oc_mod_rdctx_t *b = ctx;
    return b->rd(b->ctx, addr - b->link, buf, n);
}
static int oc_mod_pages_check_rd(oc_rd_t rd, void *rctx, uint32_t link, const fw_mod_hdr_t *h)
{
    oc_mod_rdctx_t c;
    uint32_t p;
    uint8_t w[4];
    if (sizeof(void *) != 4u)
        return 0;
    c.rd = rd; c.ctx = rctx; c.link = link;
    if (h->engine_ptr + offsetof(engine_t, pages) + 4u > link + h->length ||
        oc_mod_rd(&c, h->engine_ptr + (uint32_t)offsetof(engine_t, pages), w, 4u))
        return FWP_ADDR;
    p = fwp_u32(w);
    if (!p)
        return 0;
    return fw_pages_check(oc_mod_rd, &c, p, link + FW_MOD_CODE_OFF, link + h->length);
}
/* (0.13.7) the module's hot set (core.h engine_t hot, nhot), read from the flash through rd: none, or at most ENG_HOT_MAX entries inside the code, word
 * aligned, each a table of 1 .. 16 KB inside the module's own code or the asset pack's tables. 0 good (*hot, *nhot set), else FWP_ADDR. Device builds only, as the
 * page descriptor's check (a host build's engine_t has other offsets): there a module has no hot set */
#define OC_MOD_HOT_MAX_BYTES 16384u
static int oc_mod_hot_check_rd(oc_rd_t rd, void *rctx, uint32_t link, const fw_mod_hdr_t *h, uint32_t *hot, uint8_t *nhot)
{
    oc_mod_rdctx_t c;
    uint8_t w[4], n;
    uint32_t lo = link + FW_MOD_CODE_OFF, hi = link + h->length, plo = FL_XIP(OC_PACK_LO) + OC_PACK_HDR, phi = FL_XIP(OC_PACK_LO) + OC_PACK_LEN;
    *hot = 0; *nhot = 0;
    if (sizeof(void *) != 4u)
        return 0;
    c.rd = rd; c.ctx = rctx; c.link = link;
    if (h->engine_ptr + sizeof(engine_t) > hi ||
        oc_mod_rd(&c, h->engine_ptr + (uint32_t)offsetof(engine_t, nhot), &n, 1u) ||
        oc_mod_rd(&c, h->engine_ptr + (uint32_t)offsetof(engine_t, hot), w, 4u))
        return FWP_ADDR;
    if (!n)
        return 0;
    uint32_t p = fwp_u32(w);
    if (n > ENG_HOT_MAX || (p & 3u) || p < lo || p > hi || n * (uint32_t)sizeof(eng_hot_t) > hi - p)
        return FWP_ADDR;
    for (uint32_t k = 0; k < n; k++) {
        uint8_t e[8];
        if (oc_mod_rd(&c, p + k * (uint32_t)sizeof(eng_hot_t), e, 8u))
            return FWP_ADDR;
        uint32_t src = fwp_u32(e), bytes = fwp_u32(e + 4);
        if (!bytes || bytes > OC_MOD_HOT_MAX_BYTES ||
            !((src >= lo && src <= hi && bytes <= hi - src) || (src >= plo && src <= phi && bytes <= phi - src)))
            return FWP_ADDR;
    }
    *hot = p; *nhot = n;
    return 0;
}
static int oc_mod_hot_check(uint32_t i, const fw_mod_hdr_t *h)
{
    uint32_t base = oc_mod_flash(i);
    return oc_mod_hot_check_rd(oc_rd_flash, &base, oc_mod_link(i), h, &oc_mod.hot[i], &oc_mod.nhot[i]);
}
static int oc_mod_pages_check(uint32_t i, const fw_mod_hdr_t *h)
{
    uint32_t base = oc_mod_flash(i);
    return oc_mod_pages_check_rd(oc_rd_flash, &base, oc_mod_link(i), h);
}
/* (Release 3, r3-pages; every touch of this file is marked "r3-pages") the module's picture and knobs, into the registry (oc_modui.c) once the engine is registered */
#include "oc_modui.c"                                           /* r3-pages touch 1 of 4 */
static void oc_mod_ui_publish(uint32_t i, const fw_mod_hdr_t *h)   /* r3-pages touch 2 of 4 */
{
    uint32_t base = oc_mod_flash(i), p, link = oc_mod_link(i);
    oc_mod_rdctx_t c;
    uint8_t w[4];
    if (sizeof(void *) != 4u)
        return;                                                 /* (a host build: tests/mod_ui_test.c calls modui_publish on wire bytes) */
    c.rd = oc_rd_flash; c.ctx = &base; c.link = link;
    if (oc_mod_rd(&c, h->engine_ptr + (uint32_t)offsetof(engine_t, pages), w, 4u) || !(p = fwp_u32(w)))
        return;
    (void)modui_publish(h->engine & 0xFFu, oc_mod_rd, &c, p, link + FW_MOD_CODE_OFF, link + h->length, (const uint8_t *)(uintptr_t)link, link);
}
/* (Release 3 step 4) the effect module's descriptor at engine_ptr, read from the flash through the module's own address space; 0 good (*id, *version, *n set) */
static int oc_fx_desc_check_rd(oc_rd_t rd, void *rctx, uint32_t link, const fw_mod_hdr_t *h, uint32_t *id, uint32_t *version, uint8_t *n)
{
    oc_mod_rdctx_t c;
    uint32_t nn = 0;
    int rc;
    c.rd = rd; c.ctx = rctx; c.link = link;
    rc = fx_desc_check(oc_mod_rd, &c, h->engine_ptr, link + FW_MOD_CODE_OFF, link + h->length, FW_MOD_KIND(h), id, version, &nn);
    if (n) *n = (uint8_t)nn;
    return rc;
}
static int oc_fx_desc_check(uint32_t i, const fw_mod_hdr_t *h, uint32_t *id, uint32_t *version, uint8_t *n)
{
    uint32_t base = oc_mod_flash(i);
    return oc_fx_desc_check_rd(oc_rd_flash, &base, oc_mod_link(i), h, id, version, n);
}
/* (Release 3, the model picker) the models block at engine_ptr (fw_models_check), then the header's state_size against what the models need and what the engine's
 * block holds (eng_models_max); 0 good: *id the module id (FW_MODELS_ID of the engine), *n the models present */
static int oc_models_check_rd(oc_rd_t rd, void *rctx, uint32_t link, const fw_mod_hdr_t *h, uint32_t *id, uint8_t *n)
{
    oc_mod_rdctx_t c;
    uint32_t e = FW_MOD_ENGINE(h), cnt = 0, need = 0, have = 0;
    c.rd = rd; c.ctx = rctx; c.link = link;
    if (!eng_models_max(e)) return 1;
    if (fw_models_check(oc_mod_rd, &c, h->engine_ptr, link + FW_MOD_CODE_OFF, link + h->length, e, PL_MDL_ABI_ID, &cnt, &need, &have)) return 1;
    if (h->state_size < need || h->state_size > eng_models_max(e)) return 1;
    if (id) *id = FW_MODELS_ID(e);
    if (n) *n = (uint8_t)have;
    return 0;
}
static int oc_models_check(uint32_t i, const fw_mod_hdr_t *h, uint32_t *id, uint8_t *n)
{
    uint32_t base = oc_mod_flash(i);
    return oc_models_check_rd(oc_rd_flash, &base, oc_mod_link(i), h, id, n);
}
/* the header at start i read from the flash (st_read), its checks, then the code's CRC and the sector tails: the state */
static uint32_t oc_mod_check(uint32_t i, fw_mod_hdr_t *h)
{
    uint8_t buf[256];
    uint32_t crc = 0xFFFFFFFFu, off, len, link = oc_mod_link(i);
    int rc;
    memset(h, 0, sizeof *h);
    oc_mod.crc[i] = oc_mod.hpg[i] = 0;
    if (!oc_mod_start_ok(i))
        return MD_EMPTY;                                        /* (Release 3) a sector the record store may still hold a part in: not looked at as a module */
    if (st_read(oc_mod_flash(i), h, sizeof *h))
        return MD_EMPTY;                                        /* a flash that will not read: nothing there for this boot */
    if (h->magic != FW_MOD_MAGIC)
        return MD_EMPTY;
    if (ocs_crc32((const uint8_t *)h, FW_MOD_HDR_BYTES - 4u) != h->hcrc)
        return MD_TORN;
    if ((rc = fw_module_check(h)) != FW_MOD_OK) {
        oc_mod.why[i] = (uint8_t)rc;
        return MD_REFUSED;
    }
    len = h->length;
    if (FW_MOD_KIND(h) != FW_MOD_KIND_ENGINE) {                 /* (Release 3 step 4) an effect module: no engine slot, no geometry row; its span is its length (a models module's up to the area) */
        if (h->link_addr != link || len <= FW_MOD_CODE_OFF || (len & 3u) || oc_mod_nsec(len) > oc_kind_max_sectors(FW_MOD_KIND(h)) ||
            !oc_span_ok(OC_MOD_START_SECTOR(i), oc_mod_nsec(len)) || h->engine_ptr < link + FW_MOD_CODE_OFF || h->engine_ptr >= link + len ||
            (h->engine_ptr & 3u) || h->state_size > OC_MOD_STATE_MAX || h->pack_hash != OC_PACK_HASH)
            return MD_BAD_HDR;
    } else
    if (h->link_addr != link || len <= FW_MOD_CODE_OFF || (len & 3u) ||
        h->engine_ptr < link + FW_MOD_CODE_OFF || h->engine_ptr >= link + len || (h->engine_ptr & 3u) ||
        !eng_module_slot(h->engine) || !oc_mod_fits(h->engine, i, len) || h->state_size == 0 || h->state_size > OC_MOD_STATE_MAX ||
        h->pack_hash != OC_PACK_HASH)
        return MD_BAD_HDR;
    for (off = FW_MOD_CODE_OFF; off < len; off += sizeof buf) {
        uint32_t n = len - off > sizeof buf ? sizeof buf : len - off;
        if (st_read(oc_mod_flash(i) + off, buf, n))
            return MD_BAD_CRC;
        crc = ocs_crc_add(crc, buf, n);
        SMP_FEED();
    }
    if (~crc != h->crc)
        return MD_BAD_CRC;
    if (st_read(oc_mod_flash(i), buf, 256u))
        return MD_BAD_CRC;
    oc_mod.crc[i] = h->crc;                                     /* (Round 26) what is stored, as read back: the page compares it with its own image's word 52 ... */
    oc_mod.hpg[i] = ~ocs_crc_add(ocs_crc_add(0xFFFFFFFFu, buf, 56u), buf + 60, 196u);   /* ... and the header page, which word 52 does not cover (the cost and state words, the
                                                                 * pick block): bytes 0..55 and 60..255. Not hcrc's 56..59: a CRC over data followed by its own CRC is the same for
                                                                 * every data, so with hcrc in it every sealed page of zeros after 60 would give one value */
    if (FW_MOD_KIND(h) == FW_MOD_KIND_MODELS) {                  /* (Release 3, the model picker) the models block, every descriptor in the image; the state size */
        if (oc_models_check(i, h, &oc_mod.mid[i], &oc_mod.nfx[i]))
            return MD_BAD_HDR;
    } else if (FW_MOD_KIND(h) != FW_MOD_KIND_ENGINE) {          /* (Release 3 step 4) the descriptor, every pointer in the image */
        if (oc_fx_desc_check(i, h, &oc_mod.mid[i], 0, &oc_mod.nfx[i]))
            return MD_BAD_HDR;
    } else {
    if (oc_mod_pages_check(i, h))
        return MD_BAD_HDR;                                      /* (0.12.0) a page descriptor that leaves the image */
    if (oc_mod_hot_check(i, h))
        return MD_BAD_HDR;                                      /* (0.13.7) a hot set that leaves the image and the pack */
    }
    rc = oc_mod_tails(i, len);
    if (rc < 0)
        return MD_BAD_CRC;
    if (rc > 0) {
        oc_mod.why[i] = (uint8_t)rc;
        return MD_BAD_TAIL;
    }
    return MD_OK;
}

/* (0.11.1) The two stores of the engine table (ENGINES[e], eng_mod[e]) are ONE critical section in a running session (oc_mod_live, set by oc_mod_reload and
 * oc_mod_park's callers: the installer), so that CPU1 and the audio ISR never see the table and the header disagree. At power-on (persist_boot, before audio)
 * the interrupt state is left alone. */
static uint8_t oc_mod_live;
static int oc_mod_reg(uint32_t i, const fw_mod_hdr_t *h, const engine_t *engine)
{
    int rc;
    if (oc_mod_live) fm1_irq_off();
    /* (0.16.0) the PC guard's window reaches the module BEFORE interrupts come back: a track already on this engine (an install under it) has the next audio
     * interrupt call the module's block hook at once (voice.c track_render_audio: every block, voices or not; WHEEL's wheel_block), and oc_mod_boot writes the
     * window only at its end, after the later starts are read again (milliseconds). Found on the unit: WHEEL installed under a track on engine 7 took the CPU
     * exception there. (Round 23) widened BEFORE the table's entry is stored, so no reader of the table can ever be ahead of the window, whatever runs on the
     * other core: traced, CPU1 runs engine code only inside a job the audio interrupt submits and joins (audio.c drains the last one before it returns), so
     * with interrupts off here none was out; the order no longer depends on that. A registration that fails leaves the window wider until oc_mod_boot's end
     * (oc_mod_window sets it from what is registered, as before): wider is harmless, the bytes are a checked module's. At power-on the guard is not armed. */
    if (fm1_guard_code_end < oc_mod_link(i) + oc_mod.length[i] - 1u) {
        fm1_guard_code_end = oc_mod_link(i) + oc_mod.length[i] - 1u;
        fm1_guard_pc_window();
    }
    rc = eng_register_hot(h, engine, (const eng_hot_t *)(uintptr_t)oc_mod.hot[i], oc_mod.nhot[i]);   /* (0.13.7) the hot set as oc_mod_check found it */
    if (oc_mod_live) fm1_irq_on();
    return rc;
}
static void oc_mod_unreg(uint32_t e)
{
    modui_retire(e);                                            /* r3-pages touch 3 of 4: the picture and knobs first (before the flash goes), under their own guard */
    if (oc_mod_live) fm1_irq_off();
    eng_unregister(e);
    if (oc_mod_live) fm1_irq_on();
}
/* (0.11.1) The PC guard's window follows what is REGISTERED: the last byte of the highest registered module, 0 with none (then the window is _etext).
 * ONE helper for every path that registers or unregisters a module (oc_mod_boot, oc_mod_park, the error paths of oc_mod_begin), so that no path leaves
 * a window wider than the table. A start counts when its state is MD_OK and the engine it names is registered (a parked module keeps its state until
 * its start is erased). */
static void oc_mod_window(void)
{
    uint32_t i, end = 0;
    for (i = 0; i < OC_MOD_STARTS; i++) {
        uint32_t e = oc_mod.engine[i], last;
        if (oc_mod.state[i] != MD_OK || (oc_mod.kind[i] ? oc_fx_find(oc_mod.mid[i]) < 0 : (e >= NENGINES || !eng_mod[e])))
            continue;
        last = oc_mod_link(i) + oc_mod.length[i] - 1u;
        if (end < last)
            end = last;
    }
    fm1_guard_code_end = end;
    fm1_guard_pc_window();
}

/* the Effects table: the index of the registered effect module with this id, or -1 */
static int oc_fx_find(uint32_t module_id)
{
    uint32_t k;
    for (k = 0; k < oc_mod.nfxmod; k++)
        if (oc_mod.fx[k].module_id == module_id && oc_mod.fx[k].state == MD_OK)
            return (int)k;
    return -1;
}
/* persist_boot, after oc_pack_boot: look at every start, register what is good. `crashed`: the last boot died in its first 30 s
 * (bootguard.failed). Safe to call again (the installer does, after an install or a removal): the registry is rebuilt. */
static int oc_mod_erase_start(uint32_t i);
static int oc_mod_erase_loser(uint32_t i);
static void oc_fxmod_kernel_reg(uint32_t i);
static void oc_fxmod_note_use(uint32_t mid);
static uint32_t oc_models_count(uint32_t i)             /* (the model picker) the length of the models table at start i (fw_models.h n), read from the flash */
{
    fw_mod_hdr_t h;
    uint32_t n = 0;
    if (st_read(oc_mod_flash(i), &h, sizeof h) || st_read(oc_mod_flash(i) + (h.engine_ptr - oc_mod_link(i)) + 16u, &n, sizeof n)) return 0;
    return n;
}
/* (the model picker) every MODELS module out of its engine's glue and that engine's voices parked: before the area is read again (oc_mod_reload) and before
 * any erase that touches such a module's sectors (oc_models_guard), so nothing calls into flash that is about to change. engine 0xFFFF: all of them */
static void oc_models_park(uint32_t engine)
{
    uint32_t e;
    for (e = 0; e < NENGINES; e++) {
        if (!eng_models_max(e) || (engine != 0xFFFFu && e != engine)) continue;
        if (oc_mod_live) fm1_irq_off();
        eng_models_clear(e);
        if (oc_mod_live) fm1_irq_on();
        oc_mod_park_voices(e);
    }
}
static void oc_mod_reload(void);
static uint32_t oc_models_guard(int32_t first, uint32_t n)       /* the MODELS modules taken out of their engine (their count) */
{
    uint32_t i, parked = 0;
    for (i = 0; i < OC_MOD_STARTS; i++) {
        if (oc_mod.state[i] != MD_OK || oc_mod.kind[i] != FW_MOD_KIND_MODELS) continue;
        {   int32_t s0 = OC_MOD_START_SECTOR(i), n0 = (int32_t)oc_mod_nsec(oc_mod.length[i]);
            if (first < s0 + n0 && s0 < first + (int32_t)n) { oc_mod_live = 1; oc_models_park(oc_mod.mid[i] & 0xFFu); oc_mod_live = 0; parked++; }
        }
    }
    return parked;
}
#if MELODEE_DUB && OC_FX_MODK
static uint32_t oc_fxk_start;                                   /* (round 18) the start of the module whose kernel the insert host holds (valid while fx_modk_ok) */
#endif
#ifdef OC_FX2_HOST
static uint32_t oc_fx2_start;                                   /* (Release 3 step 8a) the start of the module whose kernels the send host (jfx.c: the reverb's modes) holds (valid while fx2_modk_ok()) */
static void oc_fx2mod_reg(uint32_t i);
#endif
#ifdef OC_FX3_HOST
static void oc_fx3mod_reg(uint32_t i);                          /* (Release 3 step 8b) the master host (jfx_perform.c: the FX layer's ring effects); the start of the module whose kernels it holds is its fx3_mod_start (valid while fx3_modk_ok()) */
#endif
static void oc_mod_boot(uint32_t crashed)
{
    uint32_t models_at = 0;                                     /* starts of MODELS modules to hand to their engine after the window */
    uint32_t i, e, loser = 0;
    oc_mod_guard_init();
#if MELODEE_DUB && OC_FX_MODK
    uint32_t fxk_was = fx_modk_ok ? oc_fxk_start + 1u : 0u;     /* (round 18) the start the registered kernel runs from, +1: kept when the same module stands there after the rebuild (an engine module's install or removal is not DUB's business) */
#endif
#ifdef OC_FX2_HOST
    uint32_t fx2_was = fx2_modk_ok() ? oc_fx2_start + 1u : 0u; /* (step 8a) the same for the send host's kernels: kept when the same module stands at the same start after the rebuild */
#endif
#ifdef OC_FX3_HOST
    uint32_t fx3_was = fx3_modk_ok() ? fx3_mod_start + 1u : 0u; /* (step 8b) .. and the master host's */
#endif
    for (e = 0; e < NENGINES; e++)
        if (eng_mod[e])
            oc_mod_unreg(e);
    memset(&oc_mod, 0, sizeof oc_mod);
    if (crashed) {
        oc_modguard.notice |= oc_modguard.inuse & ~oc_modguard.banned;
        oc_modguard.banned |= oc_modguard.inuse;                /* the module(s) in use when it died */
    }
    oc_modguard.inuse = 0;
    for (i = 0; i < OC_MOD_STARTS; i++) {                       /* what every start holds */
        fw_mod_hdr_t h;
        uint32_t st = oc_mod_check(i, &h);
        oc_mod.state[i] = (uint8_t)st;
        if (st == MD_EMPTY)
            continue;
        oc_mod.kind[i] = fw_mod_word_ok(h.engine) ? (uint8_t)FW_MOD_KIND(&h) : 0u;
        oc_mod.engine[i] = oc_mod.kind[i] ? OC_FX_ENGINE : h.engine;
        oc_mod.length[i] = h.length;
        oc_mod.version[i] = h.version;
        if (!oc_mod.kind[i]) oc_mod.mid[i] = 0;
        if (st == MD_OK && (oc_modguard.banned & (1u << i)))
            oc_mod.state[i] = MD_CRASHED;
    }
    for (i = 0; i < OC_MOD_STARTS; i++) {
        uint32_t j;
        fw_mod_hdr_t h;
        if (oc_mod.state[i] != MD_OK)
            continue;
        /* (0.11.1) two valid modules of one engine (a cut between the commit of a replacement and the erase of the old one): the higher header
         * version wins; on equal versions the higher start (a replacement is written to the free start). The loser is not registered and is erased below. */
        for (j = 0; j < OC_MOD_STARTS; j++)
            if (j != i && oc_mod.state[j] == MD_OK && oc_mod.engine[j] == oc_mod.engine[i] && oc_mod.mid[j] == oc_mod.mid[i] &&
                (oc_mod.version[j] > oc_mod.version[i] || (oc_mod.version[j] == oc_mod.version[i] && j > i)))
                break;
        if (j < OC_MOD_STARTS) {
            oc_mod.state[i] = MD_NOSLOT;
            oc_mod.why[i] = (uint8_t)-EM_SLOT;
            loser |= 1u << i;
            continue;
        }
        (void)oc_mod_check(i, &h);
        if (oc_mod.kind[i]) {                                   /* (Release 3 step 4) an effect module: the Effects table, never the engine table */
            if (oc_mod.nfxmod >= OC_FX_TABLE) { oc_mod.state[i] = MD_NOSLOT; oc_mod.why[i] = (uint8_t)-EM_SLOT; continue; }
            oc_mod.fx[oc_mod.nfxmod].module_id = oc_mod.mid[i]; oc_mod.fx[oc_mod.nfxmod].version = oc_mod.version[i];
            oc_mod.fx[oc_mod.nfxmod].start = (uint8_t)i; oc_mod.fx[oc_mod.nfxmod].kind = oc_mod.kind[i]; oc_mod.fx[oc_mod.nfxmod].nfx = oc_mod.nfx[i];
            oc_mod.fx[oc_mod.nfxmod].state = MD_OK; oc_mod.fx[oc_mod.nfxmod].why = 0;
            if (oc_mod.kind[i] == FW_MOD_KIND_MODELS) models_at |= 1u << i;   /* (the model picker) the engine's glue reads the module's tables from here on, registered after the PC window below (review of the picker: the DUB kernel is, for the same reason) */
            oc_mod.nfxmod++;
            continue;
        }
        {   int rc = eng_mod[h.engine] ? EM_SLOT : oc_mod_reg(i, oc_mod_hdr_ptr(i), (const engine_t *)(uintptr_t)h.engine_ptr);
            if (rc != EM_OK) {
                oc_mod.state[i] = MD_NOSLOT;
                oc_mod.why[i] = (uint8_t)-rc;
                continue;
            }
        }
        oc_mod_ui_publish(i, oc_mod_hdr_ptr(i));                /* r3-pages touch 4 of 4 */
    }
#if MELODEE_DUB && OC_FX_MODK
    {   int fi = oc_fx_find(FX_MODK_ID);                        /* (Release 3 step 6, round 18) the insert host's kernel: kept while the flash under it has not been touched (the erase guard lets go of it first) and the same module stands */
        if (fx_modk_ok && !(fi >= 0 && (uint32_t)oc_mod.fx[fi].start + 1u == fxk_was)) {
            if (oc_mod_live) fm1_irq_off();
            fx_modk_clear();
            if (oc_mod_live) fm1_irq_on();
        }
    }
#endif
#ifdef OC_FX2_HOST
    {   int fi = oc_fx_find(FX2_MODULE_ID);                     /* (step 8a) the send host's kernels: let go of when the module no longer stands where they point (a banned or refused module is not in the table: the resident copy plays (OC_REV_RESIDENT 1; the image since Round 25 has none: the modes are not run)) */
        if (fx2_modk_ok() && !(fi >= 0 && (uint32_t)oc_mod.fx[fi].start + 1u == fx2_was)) {
            if (oc_mod_live) fm1_irq_off();
            fx2_modk_clear();
            if (oc_mod_live) fm1_irq_on();
        }
    }
#endif
#ifdef OC_FX3_HOST
    {   int fi = oc_fx_find(FX3_MODULE_ID);                     /* (step 8b) the master host's kernels: let go of when the module no longer stands where they point (a banned or refused module is not in the table: the resident copy plays (OC_PERF_RESIDENT 1; the image since Round 25 has none: the keys do nothing)) */
        if (fx3_modk_ok() && !(fi >= 0 && (uint32_t)oc_mod.fx[fi].start + 1u == fx3_was)) {
            if (oc_mod_live) fm1_irq_off();
            fx3_modk_clear();
            if (oc_mod_live) fm1_irq_on();
        }
    }
#endif
    oc_mod_window();                                            /* (0.10.1) a running session too: the window follows the registered modules (0.11.1: the one helper) */
    {   uint32_t mi;                                              /* (the model picker) the MODELS modules, now that the window covers their code */
        for (mi = 0; mi < OC_MOD_STARTS; mi++) {
            if (!((models_at >> mi) & 1u)) continue;
            {   const fw_mod_hdr_t *mh = oc_mod_hdr_ptr(mi);
                int fxi = oc_fx_find(oc_mod.mid[mi]), rc;
                if (oc_mod_live) fm1_irq_off();
                rc = eng_models_set(FW_MOD_ENGINE(mh), (const void *const *)OC_MOD_XIP_PTR(mh->engine_ptr + FW_MODELS_AT), oc_models_count(mi),
                                    (const void *const *)OC_MOD_XIP_PTR(mh->engine_ptr + FW_MODELS_BANKS_AT));
                if (oc_mod_live) fm1_irq_on();
                if (rc != EM_OK) { oc_mod.state[mi] = MD_NOSLOT; oc_mod.why[mi] = (uint8_t)-rc; if (fxi >= 0) oc_mod.fx[fxi].state = MD_NOSLOT; }
            }
        }
    }
#if MELODEE_DUB && OC_FX_MODK
    {   int fi = oc_fx_find(FX_MODK_ID);                        /* AFTER the window: the kernel's first call may come from the next audio interrupt, into code above the old window's end */
        if (!fx_modk_ok && fi >= 0) oc_fxmod_kernel_reg(oc_mod.fx[fi].start);
        if (fx_modk_ok && fx_mod_bound) oc_fxmod_note_use(FX_MODK_ID);   /* the crash mark was zeroed above and the bound instances note only when they bind: taken again, now that the table is rebuilt (a note from an interrupt during the rebuild found no module) */
    }
#endif
#ifdef OC_FX2_HOST
    {   int fi = oc_fx_find(FX2_MODULE_ID);                     /* (step 8a) AFTER the window, as DUB's: the next bus job may call the module */
        if (!fx2_modk_ok() && fi >= 0) oc_fx2mod_reg(oc_mod.fx[fi].start);
        if (fx2_modk_ok()) fx2_marked = 0;                      /* the crash mark was zeroed above: taken again at the next bus start that runs a module mode */
    }
#endif
#ifdef OC_FX3_HOST
    {   int fi = oc_fx_find(FX3_MODULE_ID);                     /* (step 8b) AFTER the window, as DUB's and the reverb's: the next block may call the module */
        if (!fx3_modk_ok() && fi >= 0) oc_fx3mod_reg(oc_mod.fx[fi].start);
        if (fx3_modk_ok()) fx3_marked = 0;                      /* the crash mark was zeroed above: taken again before the module's next call */
    }
#endif
    /* (0.11.1) the loser of two valid modules is erased now, lazily: only when its rival is the registered one and no old preset pair may still lie in
     * the area (lg_incomplete); an erase that fails leaves it for the next boot (it stays NOSLOT, so the next install still finds one usable module here) */
    if (loser && !lg_incomplete) {
        for (i = 0; i < OC_MOD_STARTS; i++)
            if ((loser & (1u << i)) && (oc_mod.kind[i] ? oc_fx_find(oc_mod.mid[i]) >= 0 : eng_mod[oc_mod.engine[i]] != 0))
                (void)oc_mod_erase_loser(i);
    }
}
static void oc_mod_low_rescan(void)
{
    uint32_t i, magic;
    if (!OC_MOD_LOW_OK()) return;
    for (i = 0; i < OC_MOD_STARTS; i++)
        if (oc_mod_low(OC_MOD_START_SECTOR(i)) && !st_read(oc_mod_flash(i), &magic, sizeof magic) && magic == FW_MOD_MAGIC) { oc_mod_boot(0); return; }
}
/* (0.10.1) The boot: once at power-on and after every reset (project.c persist_boot), the session's accounting first, then oc_mod_boot.
 * `run` says whether the last session ended in an orderly reset (reset_intended clears it). If it did not, the session died (the watchdog, a CPU
 * exception, a hang: nothing else writes through this path), and every start whose module's engine was in use in it (the `inuse` bits, kept
 * in .noinit) has one more unclean session in a row; one that was not in use, or a clean end, starts its count again. OC_MOD_UNCLEAN_MAX in a
 * row bans the module as the 30 second rule does (until power is lost, or the start is installed or removed) and the screen says so once. The
 * 30 second rule (bootguard.failed, `crashed`) is unchanged and bans at the first death. */
static void oc_mod_power_on(uint32_t crashed)
{
    uint32_t i, dead;
    oc_mod_guard_init();
    dead = oc_modguard.run;
    oc_modguard.run = 1;
    for (i = 0; i < OC_MOD_STARTS; i++) {
        if (dead && (oc_modguard.inuse & (1u << i))) {
            if (oc_modguard.unclean[i] < 255u)
                oc_modguard.unclean[i]++;
        } else {
            oc_modguard.unclean[i] = 0;
        }
        if (oc_modguard.unclean[i] >= OC_MOD_UNCLEAN_MAX) {
            if (!(oc_modguard.banned & (1u << i)))
                oc_modguard.notice |= (1u << i);
            oc_modguard.banned |= 1u << i;
            oc_modguard.unclean[i] = 0;
        }
    }
    oc_mod_boot(crashed);
}
/* "MODULE BANNED SHAPES", once, for a module banned at this boot (main.c after the project is loaded) */
static void oc_mod_ban_notice(void)
{
    uint32_t i;
    for (i = 0; i < OC_MOD_STARTS; i++) {
        if (!(oc_modguard.notice & (1u << i)))
            continue;
        oc_modguard.notice &= ~(1u << i);
        ui_say("MODULE BANNED ", oc_mod.kind[i] == FW_MOD_KIND_MODELS ? "MODELS" : oc_mod.kind[i] ? "EFFECT" : oc_mod.engine[i] == ENGI_SHAPES ? "SHAPES" : oc_mod.engine[i] == ENGI_PROPHET ? "PROPHET" : "ENGINE");
        return;
    }
}
/* (0.11.1) set the use bit of the registered module that supplies `engine`. The project load calls it for every track as it gives the track its engine
 * (project_restore_runtime), so a death before the main loop's first pass (oc_mod_note_use) is still attributed to the module. */
static void oc_mod_note_engine(uint32_t engine, uint32_t model)    /* model: the track's P_E0 (MACRO's model id; 0 = VA, built in) */
{
    uint32_t i;
    for (i = 0; i < OC_MOD_STARTS; i++)
        if (oc_mod.state[i] == MD_OK && ((oc_mod.engine[i] == engine && engine < NENGINES && eng_mod[engine] == oc_mod_hdr_ptr(i)) ||
                                         (oc_mod.kind[i] == FW_MOD_KIND_MODELS && oc_mod.mid[i] == FW_MODELS_ID(engine) && model != 0)))   /* (the model picker) a MACRO track on a model other than the built-in VA plays the module's (review: a VA track does not mark it, so an unrelated crash cannot ban the module) */
            oc_modguard.inuse |= 1u << i;
}
/* main loop, all session (0.10.1; the first 30 s before): set the use bit of every registered module a track is playing */
static void oc_mod_note_use(void)
{
    uint32_t i, t;
    for (i = 0; i < OC_MOD_STARTS; i++) {
        if (oc_mod.state[i] != MD_OK)
            continue;
        for (t = 0; t < NTRK; t++)
            if (trk[t].engine == oc_mod.engine[i] || (oc_mod.kind[i] == FW_MOD_KIND_MODELS && trk[t].engine == (oc_mod.mid[i] & 0xFFu) && eng_track_ext(&trk[t])))
                oc_modguard.inuse |= 1u << i;
    }
}

/* ------------------------------------------------------------------------- installing (Orange Cat 0.10.0, step 6) ---
 * The web editor's ED_MOD_* (editor.c) or a .ocm on the card (card_browse.c) puts a module in the area; only while the transport is stopped, as
 * every flash write. The page reads ED_MOD_INFO for the engine it has, which names the start to use (oc_mod_plan), takes that variant's image
 * from the .ocm, and sends it:
 *   oc_mod_begin(engine, start, len)   the start must be oc_mod_plan's. Beside (the start is free): its 6 sectors are erased and nothing else is
 *                                      touched; the old module, if any, goes on playing and stays registered. In place (no other start is free and
 *                                      this one holds the engine's old module): the engine is taken out of the table and its tracks' voices and
 *                                      state are cleared (oc_mod_park), then the 6 sectors of the start are erased (and those of any other module
 *                                      for the same engine); from here the old module is gone: a cut leaves none (the built-in engine, if built
 *                                      in, or silence; the project keeps its engine numbers).
 *   oc_mod_write(off, data, n)         the code in order from FW_MOD_CODE_OFF, in 256 byte pages
 *   oc_mod_end(page)                   the 256 byte header page, checked against what was written (its CRC against the stream, the link address
 *                                      against the start, every field as at boot), programmed LAST (the commit). Then the area is read again as at
 *                                      boot and the module registered. Beside, the new start is first read back and checked as the loader checks
 *                                      it; if it fails it is erased and the old module stays (rc 7). If it passes, the old module is taken out of
 *                                      the table (oc_mod_park), its start erased (the header sector first), and the new one registered.
 *   oc_mod_remove(engine)              the engine taken out as above and its start(s) erased (engine 127: the whole area)
 * Where a module goes (oc_mod_plan, 0.10.1): the first empty start; else the first that holds something this firmware cannot use (another
 * firmware's module, damage, a cut-off install, a sector tail the update loader would erase); else, with no start free, the start that holds a
 * module for the same engine (an install in place: the old module is erased first); else none (rc 5). A start is "free" when it holds no usable
 * module, whatever it holds otherwise. oc_mod_inplace(engine, start) says whether an install at that start is in place. */
static struct {
    uint8_t writing;
    uint8_t start;
    uint8_t inplace;                                     /* (0.10.1) this install replaced the engine's old module where it stood */
    uint32_t engine, len, done, crc;
    uint32_t mid;                                        /* (Release 3 step 4) an install by module id: the id, and fx set */
    uint8_t fx, sectors;
} mw;
enum { MI_OK = 0, MI_REFUSED = -1, MI_FLASH = -2, MI_PAIRS = -4, MI_NOFREE = -5, MI_BAD = -7, MI_TAIL = -8 };   /* MI_TAIL (0.10.1): a sector tail the update loader would erase */

static int oc_mod_has(uint32_t i, uint32_t engine)      /* start i holds a usable module of this engine, registered or not */
{
    return (oc_mod.state[i] == MD_OK || oc_mod.state[i] == MD_CRASHED || oc_mod.state[i] == MD_NOSLOT) && oc_mod.engine[i] == engine;
}
/* start i holds a module this firmware can run (usable), whatever its state is for the engine */
static int oc_mod_usable(uint32_t i)
{
    return oc_mod.state[i] == MD_OK || oc_mod.state[i] == MD_CRASHED || oc_mod.state[i] == MD_NOSLOT;
}
/* (0.12.1) The planner. A module of `engine` goes to one of the starts its geometry allows (oc_mod_geo). A candidate is
 *   BLOCKED when its span (the engine's sectors from the start) shares a sector with a usable module of ANOTHER engine: that module is never erased by an
 *            install; the user removes it first (oc_mod_blocker names it; the editor, the installer page and the card browser say
 *            "ENGINE X INSTALLED AT START N: REMOVE IT FIRST"). A module that is not usable (damaged, torn, for another firmware, a bad tail) does not block;
 *   OWN-OVERLAPPING when its span shares a sector with a usable module of the SAME engine: the install would have to erase that module first (in place);
 *   else it is BESIDE: written where nothing usable stands, the old module going on playing until the new one reads back good.
 * The choice: the first beside candidate with an empty start; else the first beside candidate that holds junk; else (in place) the candidate that holds
 * the engine's own module, else the first not blocked; else none. Examples in a 12 sector area: SHAPES at 0 -> a SHAPES replacement goes to 6 (beside);
 * a Prophet at 0 or 4 -> a Prophet replacement is always in place (8 sectors of 12 leave no room beside); SHAPES and a Prophet never fit together. */
/* (0.13.3) can modules of these two engines stand in the area together: some allowed start of each leaves their spans disjoint. SHAPES (6 sectors) and the Prophet
 * (8) never can in 12; the card browser's "Install set" asks before it writes anything */
static int oc_mod_pair_fits(uint32_t a, uint32_t b)
{
    OC_MOD_GEO_QUAL oc_mod_geo_t *ga = oc_mod_geo_of(a), *gb = oc_mod_geo_of(b);
    uint32_t i, j;
    if (!ga || !gb) return 0;
    for (i = 0; i < OC_MOD_STARTS; i++)
        for (j = 0; j < OC_MOD_STARTS; j++)
            if (oc_mod_allowed(a, i) && oc_mod_allowed(b, j) && !oc_mod_overlap(i, ga->sectors, j, gb->sectors)) return 1;
    return 0;
}
/* the sectors a usable module at start j holds for itself: its engine's geometry (a SHAPES module of one sector still keeps the six: a replacement of it
 * may take them), not just the sectors its length reaches */
static uint32_t oc_mod_reach(uint32_t j)
{
    const oc_mod_geo_t *g = oc_mod_geo_of(oc_mod.engine[j]);
    uint32_t n = g ? g->sectors : oc_mod_nsec(oc_mod.length[j]);
    return n ? n : 1u;
}
#if OC_MOD_TAIL
/* (option A, FLASH_MAP_R3.md 10.5) the placement rule of a build with the tail region. Room is not enough: the default pick of models needs 9 sectors in ONE run beside
 * SHAPES, so where a module lands matters. Of the candidates that stand beside everything (the planner's first two passes) the planner takes the one that leaves the
 * LONGEST free run on the unit, then the one that leaves the FEWEST free runs, then the LOWEST sector (the tail's are the lowest, then the area upward from 0xC2000). A sector is free when no usable module's reach covers
 * it and it may be used (the low six only once they are the area's); a run lies in one place. web/fm1place.js is the same rule (web/test_place.mjs holds them equal). */
static uint32_t oc_plan_bit(int32_t sec)
{
    int p = oc_sec_place(sec);
    return p == 0 ? 1u << sec : p == 1 ? 1u << (OC_MOD_AREA + (uint32_t)(sec - OC_MOD_TAIL_S0)) : 0u;
}
static uint32_t oc_plan_score(uint32_t c, uint32_t n)
{
    uint32_t occ = OC_MOD_LOW_OK() ? 0u : (1u << OC_MOD_BASE_SECTOR) - 1u, j, q, run = 0, longest = 0, runs = 0;
    for (j = 0; j < OC_MOD_STARTS; j++)
        if (oc_mod_usable(j))
            for (q = 0; q < oc_mod_reach(j); q++) occ |= oc_plan_bit(OC_MOD_START_SECTOR(j) + (int32_t)q);
    for (q = 0; q < n; q++) occ |= oc_plan_bit(OC_MOD_START_SECTOR(c) + (int32_t)q);
    for (q = 0; q < OC_MOD_AREA + OC_MOD_TAIL; q++) {
        if (q == OC_MOD_AREA) run = 0;                             /* a run does not cross from the area into the tail */
        if (occ >> q & 1u) { run = 0; continue; }
        if (!run++) runs++;
        if (run > longest) longest = run;
    }
    return longest << 8 | (255u - runs);
}
#endif
static int oc_mod_blocker(uint32_t engine, uint32_t c)                       /* the start that blocks an install at c, or -1 */
{
    uint32_t j, ns = oc_mod_geo_of(engine)->sectors;
    for (j = 0; j < OC_MOD_STARTS; j++)
        if (oc_mod_usable(j) && oc_mod.engine[j] != engine && oc_mod_overlap(c, ns, j, oc_mod_reach(j)))
            return (int)j;
    return -1;
}
static int oc_mod_own_overlap(uint32_t engine, uint32_t c)                  /* an install at c shares a sector with a usable module of this engine */
{
    uint32_t j, ns = oc_mod_geo_of(engine)->sectors;
    for (j = 0; j < OC_MOD_STARTS; j++)
        if (oc_mod_has(j, engine) && oc_mod_overlap(c, ns, j, oc_mod_reach(j)))
            return 1;
    return 0;
}
/* the start that stands in the way of this engine, or -1: only when no start can take it (oc_mod_plan < 0) and a usable module of another engine is why */
static int oc_mod_blocked_by(uint32_t engine)
{
    uint32_t c;
    int b = -1;
    if (!eng_module_slot(engine) || !oc_mod_geo_of(engine))
        return -1;
    for (c = 0; c < OC_MOD_STARTS; c++) {
        if (!oc_mod_allowed(engine, c))
            continue;
        if (oc_mod_blocker(engine, c) < 0)
            return -1;                                  /* a candidate is not blocked: nothing stands in the way */
        if (b < 0)
            b = oc_mod_blocker(engine, c);
    }
    return b;
}
/* the start an install of `engine` goes to, or -1 (0.10.1: a free start first, so a replacement is written beside the old module) */
static int oc_mod_plan(uint32_t engine)
{
    uint32_t c;
    if (!eng_module_slot(engine) || !oc_mod_geo_of(engine))
        return -1;
#if OC_MOD_TAIL
    {                                                              /* beside, by the placement rule (oc_plan_score): an empty start first, then one that holds junk */
        uint32_t pass, sc, bs = 0, ns = oc_mod_geo_of(engine)->sectors;
        int best = -1;
        for (pass = 0; pass < 2u && best < 0; pass++)
            for (c = 0; c < OC_MOD_STARTS; c++)
                if (oc_mod_allowed(engine, c) && oc_mod_blocker(engine, c) < 0 && !oc_mod_own_overlap(engine, c) && (pass ? !oc_mod_usable(c) : oc_mod.state[c] == MD_EMPTY)
                    && ((sc = oc_plan_score(c, ns)) > bs || (sc == bs && best >= 0 && OC_MOD_START_SECTOR(c) < OC_MOD_START_SECTOR(best)))) { bs = sc; best = (int)c; }
        if (best >= 0) return best;
    }
#else
    for (c = 0; c < OC_MOD_STARTS; c++)
        if (oc_mod_allowed(engine, c) && oc_mod_blocker(engine, c) < 0 && !oc_mod_own_overlap(engine, c) && oc_mod.state[c] == MD_EMPTY) return (int)c;
    for (c = 0; c < OC_MOD_STARTS; c++)
        if (oc_mod_allowed(engine, c) && oc_mod_blocker(engine, c) < 0 && !oc_mod_own_overlap(engine, c) && !oc_mod_usable(c)) return (int)c;
#endif
    for (c = 0; c < OC_MOD_STARTS; c++)
        if (oc_mod_allowed(engine, c) && oc_mod_has(c, engine)) return (int)c;          /* in place, where the old module stands */
    for (c = 0; c < OC_MOD_STARTS; c++)
        if (oc_mod_allowed(engine, c) && oc_mod_blocker(engine, c) < 0) return (int)c;  /* in place, over a module that overlaps the span */
    return -1;
}
/* an install of `engine` at `start` replaces its old module where it stands (the old one is erased first; a cut leaves none) */
static int oc_mod_inplace(uint32_t engine, uint32_t start)
{
    return start < OC_MOD_STARTS && oc_mod_geo_of(engine) && oc_mod_own_overlap(engine, start);
}
/* the engine out of the table; the voices and the arena state of the tracks that play it cleared: nothing calls into the module after this */
static void oc_mod_park_voices(uint32_t engine)
{
    uint32_t t, i;
    for (t = 0; t < NTRK; t++) {
        if (trk[t].engine != engine) continue;
        for (i = 0; i < NVOICE; i++) {
            voice_t *v = &trk[t].v[i];
            v->active = v->gate = 0;
            v->stage = 0;
            v->env = v->env_out = 0;
        }
        eng_state_clear(t);
    }
}
static void oc_mod_park(uint32_t engine)
{
    oc_mod_live = 1;                                             /* (only the installer parks: a running session) */
    if (engine < NENGINES && eng_mod[engine])
        oc_mod_unreg(engine);
    oc_mod_live = 0;
    oc_mod_park_voices(engine);
    oc_mod_window();                                             /* (0.11.1) the engine is out of the table: the window follows at once, not at the next boot */
}
/* (0.11.1) oc_mod_boot from a running session (an install, a remove): every engine a module may supply is taken out of the table and its voices and arena
 * state cleared FIRST, then the area is read again (milliseconds of SPI). Without it a track on the engine renders the built-in slot meanwhile and
 * then the module, under live voices. The window is written last (oc_mod_boot's end), so it is never narrower than the code that may still run. */
static void oc_mod_reload(void)
{
    uint32_t e;
    oc_mod_live = 1;
    for (e = 0; e < NENGINES; e++) {
        if (!eng_module_slot(e)) continue;
        if (eng_mod[e])
            oc_mod_unreg(e);
        oc_mod_park_voices(e);
    }
    oc_models_park(0xFFFFu);                                     /* (the model picker) the MODELS modules out of their engines' glue, those tracks' voices parked */
    oc_mod_boot(0);
    oc_mod_live = 0;
}
/* (Release 3 step 6, round 18) the insert host holds pointers into the registered DUB module's flash (fx_modk): before ANY erase of that module's sectors (a removal, an in-place reinstall,
 * a loser's erase, a clear of the area) the host lets go of it, so nothing calls into the flash that is about to change; its tracks play dry until a module registers
 * and take the new module's kernel at the registration that ends the install (oc_mod_boot -> oc_fxmod_kernel_reg) */
static void oc_fxmod_kernel_guard(int32_t first, uint32_t n)
{
#if MELODEE_DUB && OC_FX_MODK
    uint32_t i;
    int hit = 1;
    if (!fx_modk_ok) return;
    for (i = 0; i < OC_MOD_STARTS; i++)
        if (oc_mod.state[i] == MD_OK && oc_mod.kind[i] && oc_mod.mid[i] == FX_MODK_ID) {
            int32_t s0 = OC_MOD_START_SECTOR(i), n0 = (int32_t)oc_mod_nsec(oc_mod.length[i]);
            hit = first < s0 + n0 && s0 < first + (int32_t)n;
            break;
        }
    if (!hit) return;
    fm1_irq_off();                                              /* always: this is reached from oc_fxmod_begin / oc_fxmod_remove / oc_mod_end with oc_mod_live 0, in a running session (a module is registered only then: at power-on the kernel is not, so no erase gets here and the interrupts are not enabled early) */
    fx_modk_clear();
    fm1_irq_on();
#else
    (void)first; (void)n;
#endif
}
/* (Release 3 step 8a) the same for the send host: the reverb's module modes run code in the registered module's flash; before any erase of its sectors the host lets go (the resident copy plays (OC_REV_RESIDENT 1; the image since Round 25 has none: the modes are not run)
 * from the next bus job on, on the same state and tank: nothing that sounds changes). The audio interrupt is masked for the store: no bus job is out between interrupts (audio.c drains it) */
static uint32_t oc_fx2mod_guard(int32_t first, uint32_t n)   /* 1: the kernels were let go of (Round 24 review: a refused or failed erase then reads the area again) */
{
#ifdef OC_FX2_HOST
    uint32_t i;
    int hit = 1;
    if (!fx2_modk_ok()) return 0;
    for (i = 0; i < OC_MOD_STARTS; i++)
        if (oc_mod.state[i] == MD_OK && oc_mod.kind[i] && oc_mod.mid[i] == FX2_MODULE_ID) {
            int32_t s0 = OC_MOD_START_SECTOR(i), n0 = (int32_t)oc_mod_nsec(oc_mod.length[i]);
            hit = first < s0 + n0 && s0 < first + (int32_t)n;
            break;
        }
    if (!hit) return 0;
    fm1_irq_off();
    fx2_modk_clear();
    fm1_irq_on();
    return 1;
#else
    (void)first; (void)n;
    return 0;
#endif
}
/* (Release 3 step 8b) the same for the master host: the FX layer's ring effects run code in the registered module's flash; before any erase of its sectors the host lets go (the resident copy
 * plays from the next block on, on the same state and buffer). The audio interrupt, the kernels' only caller, is masked for the store */
static uint32_t oc_fx3mod_guard(int32_t first, uint32_t n)   /* 1: the kernels were let go of (Round 24 review: a refused or failed erase then reads the area again) */
{
#ifdef OC_FX3_HOST
    uint32_t i;
    int hit = 1;
    if (!fx3_modk_ok()) return 0;
    for (i = 0; i < OC_MOD_STARTS; i++)
        if (oc_mod.state[i] == MD_OK && oc_mod.kind[i] && oc_mod.mid[i] == FX3_MODULE_ID) {
            int32_t s0 = OC_MOD_START_SECTOR(i), n0 = (int32_t)oc_mod_nsec(oc_mod.length[i]);
            hit = first < s0 + n0 && s0 < first + (int32_t)n;
            break;
        }
    if (!hit) return 0;
    fm1_irq_off();
    fx3_modk_clear();
    fm1_irq_on();
    return 1;
#else
    (void)first; (void)n;
    return 0;
#endif
}
/* sectors of the area erased in order from `first` (the header sector first), the watchdog fed between. 0 or the flash's error */
static int oc_mod_erase_span(int32_t first, uint32_t n)
{
    uint32_t s;
    uint32_t parked;
    if (!n) return 0;
    if (!oc_span_ok(first, n)) return -1;                       /* (option A, review 10.9 blocker 2) a span outside a place or across a place's end: refused, nothing erased (never clipped, never a silent 0) */
    oc_fxmod_kernel_guard(first, n);
    parked = oc_fx2mod_guard(first, n);                         /* (step 8a) the reverb module's modes */
    parked |= oc_fx3mod_guard(first, n);                        /* (step 8b) the FX layer module's effects */
    if (oc_mod_live) parked = 0;                                /* (Round 24 review) an erase from inside oc_mod_boot's own pass (a loser's): that pass registers what is good at its end, never a second pass from here */
    parked |= oc_models_guard(first, n);                         /* (the model picker) a MODELS module in the span: out of its engine first */
    for (s = 0; s < n; s++) {
        int rc;
        if (oc_mod_low(first + (int32_t)s) && !OC_MOD_LOW_OK()) { if (parked) oc_mod_reload(); return -1; }   /* (Release 3) never a sector that may hold a live record part: refused, not skipped */
        SMP_FEED();
        if ((rc = st_erase(oc_sec_flash(first + (int32_t)s))) != 0) { if (parked) oc_mod_reload(); return rc; }   /* (review of the picker) the models were taken out of MACRO: read the area again, so a module that is still good is registered again (a failed erase left MACRO on VA until the next boot) */
    }
    return 0;
}
/* (0.12.1) start i taken out: a usable module's sectors (all those its engine's geometry gives it, as the six before: stale code left behind is not kept
 * around), the header sector only for anything else (its length is not to be trusted, and the sectors after it may belong to a module that stands in
 * the same span). A start without a magic is empty whatever the rest holds. */
static int oc_mod_erase_start(uint32_t i)
{
    uint32_t n = oc_mod_usable(i) && oc_mod.kind[i] ? oc_mod_nsec(oc_mod.length[i]) : oc_mod_usable(i) && oc_mod_geo_of(oc_mod.engine[i]) ? oc_mod_geo_of(oc_mod.engine[i])->sectors : 1u;
    int rc;
    if (n > oc_sec_room(OC_MOD_START_SECTOR(i))) n = oc_sec_room(OC_MOD_START_SECTOR(i));        /* to the end of its place */
    if ((rc = oc_mod_erase_span(OC_MOD_START_SECTOR(i), n)) != 0) return rc;
    oc_mod_unban(i);
    oc_mod.state[i] = MD_EMPTY;
    return 0;
}
/* (0.12.2, found by tests/fuzz_oc_module.c) the loser of two valid modules of one engine, erased lazily at boot: its sectors EXCEPT those a registered module
 * stands in (two Prophet starts, sector 0 and sector 4, share the sectors 4 to 7: the erase of the loser at start 0 took the winner's header sector with it).
 * The loser's own header sector goes first (from that erase it is no module); a sector that belongs to the winner is not touched. */
static int oc_mod_erase_loser(uint32_t i)
{
    uint32_t n = oc_mod.kind[i] ? oc_mod_nsec(oc_mod.length[i]) : oc_mod_geo_of(oc_mod.engine[i]) ? oc_mod_geo_of(oc_mod.engine[i])->sectors : 1u, q, j;
    int rc;
    for (q = 0; q < n && q < oc_sec_room(OC_MOD_START_SECTOR(i)); q++) {
        int32_t sec = OC_MOD_START_SECTOR(i) + (int32_t)q;
        int keep = 0;
        for (j = 0; j < OC_MOD_STARTS; j++) {
            const oc_mod_geo_t *g = oc_mod.state[j] == MD_OK && j != i && !oc_mod.kind[j] ? oc_mod_geo_of(oc_mod.engine[j]) : 0;
            if (g && sec >= OC_MOD_START_SECTOR(j) && sec < OC_MOD_START_SECTOR(j) + (int32_t)g->sectors)
                keep = 1;
            if (oc_mod.state[j] == MD_OK && j != i && oc_mod.kind[j] && sec >= OC_MOD_START_SECTOR(j) && sec < OC_MOD_START_SECTOR(j) + (int32_t)oc_mod_nsec(oc_mod.length[j]))
                keep = 1;
        }
        if (keep)
            continue;
        if ((rc = oc_mod_erase_span(sec, 1u)) != 0)
            return rc;
    }
    oc_mod_unban(i);
    oc_mod.state[i] = MD_EMPTY;
    return 0;
}
/* 0 ok; -1 refused (not the planned start, a bad length, an engine a module may not supply); -4 the move of the old preset pairs has not finished
 * (an old pair may still be in the area); -5 no start free; else flash */
static int oc_mod_begin(uint32_t engine, uint32_t start, uint32_t len)
{
    int plan, rc;
    uint32_t i;
    mw.writing = 0;
    mw.fx = 0;
    if (!eng_module_slot(engine) || start >= OC_MOD_STARTS || len <= FW_MOD_CODE_OFF || (len & 3u) || !oc_mod_fits(engine, start, len))
        return MI_REFUSED;
    if (lg_incomplete)
        return MI_PAIRS;
    plan = oc_mod_plan(engine);
    if (plan < 0)
        return MI_NOFREE;                                /* (0.12.1) a usable module of another engine is in the way: oc_mod_blocked_by names it (ED_MOD_INFO) */
    if ((uint32_t)plan != start)
        return MI_REFUSED;
    mw.inplace = (uint8_t)oc_mod_inplace(engine, start);
    if (mw.inplace) {                                    /* in place: the old module out first, then every usable module of this engine */
        oc_mod_park(engine);
        for (i = 0; i < OC_MOD_STARTS; i++)
            if (i != start && oc_mod_has(i, engine))        /* (the old module at the start asked for is erased with the new span below, header sector first) */
                if ((rc = oc_mod_erase_start(i)) != 0) { oc_mod_window(); return rc; }   /* (0.11.1: this set the end to 0 and never wrote the window) */
    }
    if ((rc = oc_mod_erase_span(OC_MOD_START_SECTOR(start), oc_mod_geo_of(engine)->sectors)) != 0) {  /* (0.12.1) the new module's own sectors; beside, the old module stays registered and playable */
        if (mw.inplace) oc_mod_window();
        return rc;
    }
    oc_mod_unban(start);
    oc_mod.state[start] = MD_EMPTY;
    mw.writing = 1; mw.start = (uint8_t)start; mw.engine = engine; mw.len = len;
    mw.done = FW_MOD_CODE_OFF; mw.crc = 0xFFFFFFFFu;
    return MI_OK;
}
/* the code in order: n bytes at off (where the last write ended; the first at FW_MOD_CODE_OFF). 0 ok; -1 refused; else flash */
static int oc_mod_write(uint32_t off, const void *src, uint32_t n)
{
    const uint8_t *p = src;
    if (!mw.writing || off != mw.done || n > mw.len - mw.done)
        return MI_REFUSED;
    while (n) {
        uint32_t k = 256u - (off & 0xFFu);
        int rc;
        if (k > n) k = n;
        if ((rc = st_prog(oc_mod_flash(mw.start) + off, p, k)) != 0) { mw.writing = 0; return rc; }
        mw.crc = ocs_crc_add(mw.crc, p, k);
        p += k; off += k; n -= k;
        mw.done = off;
    }
    return MI_OK;
}
/* (0.13.4) the header page of an image (the 256 bytes that are programmed last) against what was written: the engine, the start it is for, its length (the CRC-32
 * of the code is compared by the callers). One copy for oc_mod_end (the code as it was programmed) and for the card's check of a file before anything is erased. 1 ok. */
static int oc_mod_hdr_matches(const uint8_t *pg, uint32_t engine, uint32_t start, uint32_t len)
{
    const fw_mod_hdr_t *h = (const fw_mod_hdr_t *)pg;
    return h->magic == FW_MOD_MAGIC && ocs_crc32(pg, FW_MOD_HDR_BYTES - 4u) == h->hcrc && fw_module_check(h) == FW_MOD_OK &&
           h->length == len && h->engine == engine && h->link_addr == oc_mod_link(start) &&
           h->engine_ptr >= h->link_addr + FW_MOD_CODE_OFF && h->engine_ptr < h->link_addr + h->length && !(h->engine_ptr & 3u) &&
           h->state_size != 0 && h->state_size <= OC_MOD_STATE_MAX && h->pack_hash == OC_PACK_HASH;
}
enum { MC_OK = 0, MC_HDR = -1, MC_CRC = -2, MC_PAGES = -3, MC_TAIL = -8, MC_READ = -9 };   /* oc_mod_image_check (MI_TAIL's -8 is the same verdict) */
/* (0.13.4) a whole module image (the header page, then the code to `len`) as rd gives it, for `engine` at `start`, checked as oc_mod_end and the boot check will:
 * the placement and length, the header page against the image (link address of the start, length, engine, state size, the pack hash, hcrc, fw_module_check),
 * the code's CRC-32, the page descriptor (device builds), the sector tails. 0 ok, else MC_*. Writes nothing. */
static int oc_mod_image_check(oc_rd_t rd, void *ctx, uint32_t engine, uint32_t start, uint32_t len)
{
    _Alignas(4) uint8_t pg[256];
    uint8_t buf[256];
    uint32_t crc = 0xFFFFFFFFu, off;
    int t;
    if (!eng_module_slot(engine) || start >= OC_MOD_STARTS || len <= FW_MOD_CODE_OFF || (len & 3u) || !oc_mod_fits(engine, start, len))
        return MC_HDR;
    if (rd(ctx, 0, pg, sizeof pg))
        return MC_READ;
    for (off = FW_MOD_CODE_OFF; off < len; off += sizeof buf) {
        uint32_t n = len - off > sizeof buf ? sizeof buf : len - off;
        if (rd(ctx, off, buf, n))
            return MC_READ;
        crc = ocs_crc_add(crc, buf, n);
        SMP_FEED();
    }
    if (!oc_mod_hdr_matches(pg, engine, start, len))
        return MC_HDR;
    if (((const fw_mod_hdr_t *)pg)->crc != ~crc)
        return MC_CRC;
    if (oc_mod_pages_check_rd(rd, ctx, oc_mod_link(start), (const fw_mod_hdr_t *)pg))
        return MC_PAGES;
    t = oc_rule_tails(rd, ctx, len, (len + 0xFFFu) / 0x1000u);
    return t < 0 ? MC_READ : t > 0 ? MC_TAIL : 0;
}
static int oc_fxmod_end(const void *page256);
/* the header page (256 bytes) when all the code is in: 0 ok; -1 refused (the header does not match what was written, the start or the firmware);
 * -7 programmed but the area does not read as a module; -8 a sector tail would be taken for an update record (0.10.1; no header is programmed); else flash */
static int oc_mod_end(const void *page256)
{
    uint8_t pg[256];
    const fw_mod_hdr_t *h = (const fw_mod_hdr_t *)pg;
    int rc;
    if (mw.fx) return oc_fxmod_end(page256);               /* (Release 3 step 4) an install by module id */
    memcpy(pg, page256, sizeof pg);
    if (!mw.writing || mw.done != mw.len)
        { mw.writing = 0; return MI_REFUSED; }
    mw.writing = 0;
    if (!oc_mod_hdr_matches(pg, mw.engine, mw.start, mw.len) || h->crc != ~mw.crc)
        return MI_REFUSED;
    if (oc_mod_tails(mw.start, mw.len) != 0)                               /* (0.10.1) the code as the flash has it: no sector tail like an update record */
        return MI_TAIL;
    if (oc_mod_pages_check(mw.start, h))                                   /* (0.13.4) the page descriptor (device builds) on the code as written, BEFORE the commit: a module the boot check would refuse gets no header, so it is never half-registered and a beside install has nothing to erase afterwards */
        return MI_REFUSED;
    if (oc_mod_hot_check(mw.start, h))                                     /* (0.13.7) and its hot set, for the same reason */
        return MI_REFUSED;
    if ((rc = st_prog(oc_mod_flash(mw.start), pg, sizeof pg)) != 0)       /* the commit, last */
        return rc;
    if (!mw.inplace) {                                                     /* beside (0.10.1): the old module goes only after the new one reads back good */
        fw_mod_hdr_t nh;
        uint32_t i, st = oc_mod_check(mw.start, &nh), old = 0;
        if (st != MD_OK && st != MD_NOSLOT) {
            (void)oc_mod_erase_span(OC_MOD_START_SECTOR(mw.start), oc_mod_geo_of(mw.engine)->sectors);   /* the new one is junk: out of the way, the old module untouched */
            oc_mod_reload();
            return MI_BAD;
        }
        for (i = 0; i < OC_MOD_STARTS; i++)
            if (i != mw.start && oc_mod_has(i, mw.engine)) old |= 1u << i;
        if (old) {
            oc_mod_park(mw.engine);                                        /* nothing calls into the old module from here */
            for (i = 0; i < OC_MOD_STARTS && !rc; i++)
                if (old & (1u << i)) rc = oc_mod_erase_start(i);           /* its header sector first: from the first erase the new module is the only valid one */
        }
        oc_mod_reload();                                                    /* registered as at boot: the new one */
        if (rc) return rc;                                                 /* the new module is in; the old one could not be erased (both valid: the next boot keeps the newer and erases the other) */
        return oc_mod.state[mw.start] == MD_OK ? MI_OK : MI_BAD;
    }
    oc_mod_reload();                                                        /* read as at boot: the module is registered when it is good */
    return oc_mod.state[mw.start] == MD_OK || oc_mod.state[mw.start] == MD_NOSLOT ? MI_OK : MI_BAD;
}
/* the module(s) of this engine out and their sectors erased (engine 127: both starts whatever they hold). 0 ok; -4; else flash */
static int oc_mod_remove(uint32_t engine)
{
    uint32_t i;
    int rc = 0;
    if (lg_incomplete)
        return MI_PAIRS;
    mw.writing = 0;
    if (engine != 127u && !eng_module_slot(engine))
        return MI_REFUSED;
    if (engine == 127u) { for (i = 0; i < NENGINES; i++) if (eng_mod[i]) oc_mod_park(i); }
    else oc_mod_park(engine);
    if (engine == 127u) {                                /* (0.12.1) the whole area, sector by sector: whatever the starts hold or do not */
        rc = OC_MOD_LOW_OK() ? oc_mod_erase_span(0, OC_MOD_AREA) : oc_mod_erase_span((int32_t)OC_MOD_BASE_SECTOR, OC_MOD_AREA - OC_MOD_BASE_SECTOR);
        if (OC_MOD_TAIL && !rc) rc = oc_mod_erase_span(OC_MOD_TAIL_S0, OC_MOD_TAIL);   /* (option A) and the tail region */
        for (i = 0; i < OC_MOD_STARTS; i++) { oc_mod_unban(i); oc_mod.state[i] = MD_EMPTY; }
    } else {
        for (i = 0; i < OC_MOD_STARTS && !rc; i++)
            if (oc_mod_has(i, engine))
                rc = oc_mod_erase_start(i);
    }
    oc_mod_reload();
    return rc;
}

/* ------------------------------------------------------------- effect modules by module id (Release 3 step 4) ---
 * An effect module (header kind 1..3) is keyed by the module id in its fx_desc_t, never by an engine number. It has no geometry row: its span is
 * ceil(length / 4096) sectors (at most OC_FX_MAX_SECTORS), at any of the 18 starts whose span lies in the area (the six below 0xC8000 only when smp_modules_low()).
 * The planner is oc_mod_plan's rule with the span from the length: the first start where nothing usable stands (a module of any other id or engine is never
 * erased by an install), an empty start before one that holds junk, a replacement of the same id BESIDE the old one, in place only when no start is free.
 *   oc_fxmod_plan(id, sectors)      the start, or -1
 *   oc_fxmod_inplace(id, sectors, start)
 *   oc_fxmod_begin(id, start, len)  then oc_mod_write (the same state machine) and oc_mod_end (which calls oc_fxmod_end when mw.fx): header last, read back
 *   oc_fxmod_remove(id)             the module's sectors erased, the Effects table rebuilt
 * The crash mark (oc_modguard) is one bit a start as for engines; oc_fxmod_note_use(id) sets it when a track's slot runs the module's kernel (step 5, nothing calls it yet). */
static int oc_fx_has(uint32_t i, uint32_t mid)          /* start i holds a usable effect module with this id */
{
    return oc_mod_usable(i) && oc_mod.kind[i] && oc_mod.mid[i] == mid;
}
static uint32_t oc_fx_reach(uint32_t j) { uint32_t n = oc_mod_reach(j); return n; }
static int oc_fx_allowed_max(uint32_t sectors, uint32_t c, uint32_t max)
{
    return c < OC_MOD_STARTS && sectors >= 1u && sectors <= max && oc_span_ok(OC_MOD_START_SECTOR(c), sectors) && oc_mod_start_ok(c);
}
static int oc_fx_allowed(uint32_t sectors, uint32_t c) { return oc_fx_allowed_max(sectors, c, OC_FX_MAX_SECTORS); }
static int oc_fx_blocker(uint32_t mid, uint32_t sectors, uint32_t c)
{
    uint32_t j;
    for (j = 0; j < OC_MOD_STARTS; j++)
        if (oc_mod_usable(j) && !(oc_mod.kind[j] && oc_mod.mid[j] == mid) && oc_mod_overlap(c, sectors, j, oc_fx_reach(j)))
            return (int)j;
    return -1;
}
static int oc_fx_own_overlap(uint32_t mid, uint32_t sectors, uint32_t c)
{
    uint32_t j;
    for (j = 0; j < OC_MOD_STARTS; j++)
        if (oc_fx_has(j, mid) && oc_mod_overlap(c, sectors, j, oc_fx_reach(j)))
            return 1;
    return 0;
}
/* the Effects table has OC_FX_TABLE entries: a module of a new id needs one free (found by the review: a ninth id was committed to flash and then registered over, or beside, a working one) */
static int oc_fx_room(uint32_t mid)
{
    uint32_t i;
    for (i = 0; i < OC_MOD_STARTS; i++)
        if (oc_mod_usable(i) && oc_mod.kind[i] && oc_mod.mid[i] == mid) return 1;     /* a replacement of an id the table holds (or will hold) */
    return oc_mod.nfxmod < OC_FX_TABLE;                                            /* a new id needs a free entry */
}
/* (option A) the order an effect or models module tries the starts in: the tail region's first (a module that fits there leaves the area its long runs: the default pick of
 * models needs 9 sectors in one piece), then the area's by start number as before. With no tail it is the start number */
#define OC_FX_ORDER(k) ((k) < OC_MOD_TAIL ? OC_MOD_AREA_STARTS + (k) : (k) - OC_MOD_TAIL)
static int oc_fxmod_plan(uint32_t mid, uint32_t sectors)
{
    uint32_t c, k;
    uint32_t max = oc_id_max_sectors(mid);
    if (!mid || !oc_fx_room(mid)) return -1;
#if OC_MOD_TAIL
    {                                                              /* beside, by the placement rule (oc_plan_score) */
        uint32_t pass, sc, bs = 0;
        int best = -1;
        for (pass = 0; pass < 2u && best < 0; pass++)
            for (k = 0; k < OC_MOD_STARTS && (c = OC_FX_ORDER(k), 1); k++)
                if (oc_fx_allowed_max(sectors, c, max) && oc_fx_blocker(mid, sectors, c) < 0 && !oc_fx_own_overlap(mid, sectors, c)
                    && (pass ? !oc_mod_usable(c) : oc_mod.state[c] == MD_EMPTY)
                    && ((sc = oc_plan_score(c, sectors)) > bs || (sc == bs && best >= 0 && OC_MOD_START_SECTOR(c) < OC_MOD_START_SECTOR(best)))) { bs = sc; best = (int)c; }
        if (best >= 0) return best;
    }
#else
    for (k = 0; k < OC_MOD_STARTS && (c = OC_FX_ORDER(k), 1); k++)
        if (oc_fx_allowed_max(sectors, c, max) && oc_fx_blocker(mid, sectors, c) < 0 && !oc_fx_own_overlap(mid, sectors, c) && oc_mod.state[c] == MD_EMPTY) return (int)c;
    for (k = 0; k < OC_MOD_STARTS && (c = OC_FX_ORDER(k), 1); k++)
        if (oc_fx_allowed_max(sectors, c, max) && oc_fx_blocker(mid, sectors, c) < 0 && !oc_fx_own_overlap(mid, sectors, c) && !oc_mod_usable(c)) return (int)c;
#endif
    for (k = 0; k < OC_MOD_STARTS && (c = OC_FX_ORDER(k), 1); k++)
        if (oc_fx_allowed_max(sectors, c, max) && oc_fx_has(c, mid)) return (int)c;              /* in place, where the old module stands */
    for (k = 0; k < OC_MOD_STARTS && (c = OC_FX_ORDER(k), 1); k++)
        if (oc_fx_allowed_max(sectors, c, max) && oc_fx_blocker(mid, sectors, c) < 0) return (int)c;   /* in place, over a module of the same id that overlaps the span */
    return -1;
}
static int oc_fxmod_inplace(uint32_t mid, uint32_t sectors, uint32_t start)
{
    return start < OC_MOD_STARTS && oc_fx_own_overlap(mid, sectors, start);
}
/* the start whose usable module stands in the way when no start can take the span, or -1 */
static int oc_fxmod_blocked_by(uint32_t mid, uint32_t sectors)
{
    uint32_t c;
    int b = -1;
    for (c = 0; c < OC_MOD_STARTS; c++) {
        if (!oc_fx_allowed_max(sectors, c, oc_id_max_sectors(mid))) continue;
        if (oc_fx_blocker(mid, sectors, c) < 0) return -1;
        if (b < 0) b = oc_fx_blocker(mid, sectors, c);
    }
    return b;
}
static void oc_fxmod_note_use(uint32_t mid)
{
    uint32_t i;
    for (i = 0; i < OC_MOD_STARTS; i++)
        if (oc_mod.state[i] == MD_OK && oc_mod.kind[i] && oc_mod.mid[i] == mid)
            oc_modguard.inuse |= 1u << i;
}
#ifdef OC_FX2_HOST
/* (Release 3 step 8a) the send host takes the registered bank of module FX2_MODULE_ID (kind 2: SPRING, SHIMMER, RESO; the reverb bus, jfx.c). oc_fx2mod_commit is the part that does not depend
 * on the device's 4 byte pointers (a host test drives it): the PC guard's window first, then the host takes the calls (all or none), then the answer: a refusal is the Effects row's `why` =
 * 0x40 + the host's code (FX2M_VER, FX2M_RANGE), which FX_TABLE sends; the module stays listed and the resident copy plays (OC_REV_RESIDENT 1; the image since Round 25 has none: the modes are not run) */
static int oc_fx2mod_commit(uint32_t i, uint32_t mid, uint32_t version, uint32_t n, const fx2_reg_t *r)
{
    uint32_t x;
    int rc;
    if (fm1_guard_code_end < oc_mod_link(i) + oc_mod.length[i] - 1u) oc_mod_window();
    if (oc_mod_live) fm1_irq_off();
    rc = fx2_modk_set(mid, version, n, r);
    if (!rc) { oc_fx2_start = i; fx2_modk_note = oc_fxmod_note_use; }
    if (oc_mod_live) fm1_irq_on();
    for (x = 0; x < oc_mod.nfxmod; x++)
        if (oc_mod.fx[x].start == i) oc_mod.fx[x].why = (uint8_t)(rc ? 0x40u + (uint32_t)rc : 0u);
    oc_mod.why[i] = (uint8_t)(rc ? 0x40u + (uint32_t)rc : 0u);
    return rc;
}
/* the device's part: the bank read in place out of the module's flash (already checked by fx_desc_check at the scan: every pointer inside the image, the caps blocks, the call tables) */
static void oc_fx2mod_reg(uint32_t i)
{
    const fx_desc_wire_t *d;
    const fx_entry_wire_t *e;
    fx2_reg_t r[FX_BANK_MAX];
    uint32_t k, n = 0;
    if (sizeof(void *) != 4u || oc_mod.mid[i] != FX2_MODULE_ID || oc_mod.kind[i] != FW_MOD_KIND_SEND)
        return;
    d = (const fx_desc_wire_t *)(uintptr_t)oc_mod_hdr_ptr(i)->engine_ptr;
    e = (const fx_entry_wire_t *)(uintptr_t)d->entries;
    for (k = 0; k < d->n && k < FX_BANK_MAX; k++) {
        const fx_caps_t *c;
        if (!e[k].pages) continue;                              /* an entry with no kernel */
        c = (const fx_caps_t *)(uintptr_t)e[k].pages;
        r[n].effect_id = e[k].effect_id; r[n].caps = c; r[n].calls = (const fx2_kcalls_t *)(uintptr_t)c->kernel;
        n++;
    }
    if (n) (void)oc_fx2mod_commit(i, d->module_id, d->version, n, r);
}
#endif
#ifdef OC_FX3_HOST
/* (Release 3 step 8b) the master host takes the registered bank of module FX3_MODULE_ID (kind 3: GLITCH, TAPE STOP, SHUFFLE, FREEZE; the FX layer, jfx_perform.c), as the send host takes the
 * reverb's. oc_fx3mod_commit is the part that does not depend on the device's 4 byte pointers (a host test drives it): the PC guard's window first, then the host takes the calls (all or none),
 * then the answer: a refusal is the Effects row's `why` = 0x40 + the host's code (FX3M_VER, FX3M_RANGE), which FX_TABLE sends; the module stays listed and the resident copy plays (OC_PERF_RESIDENT 1; the image since Round 25 has none: the keys do nothing) */
static int oc_fx3mod_commit(uint32_t i, uint32_t mid, uint32_t version, uint32_t n, const fx3_reg_t *r)
{
    uint32_t x;
    int rc;
    if (fm1_guard_code_end < oc_mod_link(i) + oc_mod.length[i] - 1u) oc_mod_window();
    if (oc_mod_live) fm1_irq_off();
    rc = fx3_modk_set(mid, version, n, r);
    if (!rc) { fx3_mod_start = (uint8_t)i; fx3_modk_note = oc_fxmod_note_use; }
    if (oc_mod_live) fm1_irq_on();
    for (x = 0; x < oc_mod.nfxmod; x++)
        if (oc_mod.fx[x].start == i) oc_mod.fx[x].why = (uint8_t)(rc ? 0x40u + (uint32_t)rc : 0u);
    oc_mod.why[i] = (uint8_t)(rc ? 0x40u + (uint32_t)rc : 0u);
    return rc;
}
/* the device's part: the bank read in place out of the module's flash (already checked by fx_desc_check at the scan: every pointer inside the image, the caps blocks, the call tables) */
static void oc_fx3mod_reg(uint32_t i)
{
    const fx_desc_wire_t *d;
    const fx_entry_wire_t *e;
    fx3_reg_t r[FX_BANK_MAX];
    uint32_t k, n = 0;
    if (sizeof(void *) != 4u || oc_mod.mid[i] != FX3_MODULE_ID || oc_mod.kind[i] != FW_MOD_KIND_MASTER)
        return;
    d = (const fx_desc_wire_t *)(uintptr_t)oc_mod_hdr_ptr(i)->engine_ptr;
    e = (const fx_entry_wire_t *)(uintptr_t)d->entries;
    for (k = 0; k < d->n && k < FX_BANK_MAX; k++) {
        const fx_caps_t *c;
        if (!e[k].pages) continue;                              /* an entry with no kernel */
        c = (const fx_caps_t *)(uintptr_t)e[k].pages;
        r[n].effect_id = e[k].effect_id; r[n].caps = c; r[n].calls = (const fx3_kcalls_t *)(uintptr_t)c->kernel;
        n++;
    }
    if (n) (void)oc_fx3mod_commit(i, d->module_id, d->version, n, r);
}
#endif
/* 0 ok; -1 refused (a bad length, id 0, not the planned start); -4 old preset pairs not moved; -5 no start free; else flash */
/* (Release 3 step 6) the insert host runs DUB TAPE's module kernel (the only DUB kernel since round 20): the module of id FX_MODK_ID, its entry's caps block (already checked by fx_desc_check), the call table and the
 * rows, read from the flash in place (4 byte pointers: the device; a host build has no module code to run and the tests register the host build of the module with fx_modk_set directly). The Effects
 * row's `why` says 0x40 + the host's answer when the host refused the kernel (FXM_VER, FXM_RANGE): the module is listed and stays, the tracks play dry. */
/* the part of the registration that does not depend on the device's 4 byte pointers (so a host test can drive it): the PC guard's window first (the next audio interrupt may call the kernel
 * at once, into code above the old window's end), then the insert host takes the kernel, then the answer: a refusal is the Effects row's `why` = 0x40 + the host's code, which is also
 * what FX_TABLE sends (oc_mod.why[start]); the module stays listed and the tracks play dry */
static int oc_fxmod_kernel_commit(uint32_t i, const fx_desc_wire_t *d, const fx_entry_wire_t *e, const fx_caps_t *c, const fx_kcalls_t *k, const fx_prow_t *rows)
{
#if MELODEE_DUB && OC_FX_MODK
    uint32_t x;
    int rc;
    if (fm1_guard_code_end < oc_mod_link(i) + oc_mod.length[i] - 1u) oc_mod_window();   /* (a no-op after oc_mod_boot's own call; here for any caller) */
    if (oc_mod_live) fm1_irq_off();
    rc = fx_modk_set(d->module_id, d->version, e->effect_id, c, k, rows);
    if (!rc) { oc_fxk_start = i; fx_modk_note = oc_fxmod_note_use; }
    if (oc_mod_live) fm1_irq_on();
    for (x = 0; x < oc_mod.nfxmod; x++)
        if (oc_mod.fx[x].start == i) oc_mod.fx[x].why = (uint8_t)(rc ? 0x40u + (uint32_t)rc : 0u);
    oc_mod.why[i] = (uint8_t)(rc ? 0x40u + (uint32_t)rc : 0u);
    return rc;
#else
    (void)i; (void)d; (void)e; (void)c; (void)k; (void)rows;
    return 0;
#endif
}
static void oc_fxmod_kernel_reg(uint32_t i)
{
#if MELODEE_DUB && OC_FX_MODK
    const fx_desc_wire_t *d;
    const fx_entry_wire_t *e;
    const fx_caps_t *c;
    if (sizeof(void *) != 4u || oc_mod.mid[i] != FX_MODK_ID)
        return;
    d = (const fx_desc_wire_t *)(uintptr_t)oc_mod_hdr_ptr(i)->engine_ptr;
    e = (const fx_entry_wire_t *)(uintptr_t)d->entries;
    if (!e->pages)
        return;                                                 /* a module with no kernel */
    c = (const fx_caps_t *)(uintptr_t)e->pages;
    (void)oc_fxmod_kernel_commit(i, d, e, c, (const fx_kcalls_t *)(uintptr_t)c->kernel, (const fx_prow_t *)(uintptr_t)c->rows);
#else
    (void)i;
#endif
}
static int oc_fxmod_begin(uint32_t mid, uint32_t start, uint32_t len)
{
    int plan, rc;
    uint32_t i, ns = oc_mod_nsec(len);
    mw.writing = 0;
    mw.fx = 0;
    if (!mid || start >= OC_MOD_STARTS || len <= FW_MOD_CODE_OFF || (len & 3u) || ns > oc_id_max_sectors(mid) || !oc_fx_allowed_max(ns, start, oc_id_max_sectors(mid)))
        return MI_REFUSED;
    if (lg_incomplete)
        return MI_PAIRS;
    plan = oc_fxmod_plan(mid, ns);
    if (plan < 0)
        return MI_NOFREE;
    if ((uint32_t)plan != start)
        return MI_REFUSED;
    mw.inplace = (uint8_t)oc_fxmod_inplace(mid, ns, start);
    if (mw.inplace) {                                    /* in place: every usable module of this id out first (nothing is registered to park: the Effects table is rebuilt at the end) */
        for (i = 0; i < OC_MOD_STARTS; i++)
            if (oc_fx_has(i, mid))
                if ((rc = oc_mod_erase_start(i)) != 0) { oc_mod_window(); return rc; }
    }
    if ((rc = oc_mod_erase_span(OC_MOD_START_SECTOR(start), ns)) != 0) {
        if (mw.inplace) oc_mod_window();
        return rc;
    }
    oc_mod_unban(start);
    oc_mod.state[start] = MD_EMPTY;
    mw.writing = 1; mw.start = (uint8_t)start; mw.engine = OC_FX_ENGINE; mw.mid = mid; mw.sectors = (uint8_t)ns; mw.fx = 1; mw.len = len;
    mw.done = FW_MOD_CODE_OFF; mw.crc = 0xFFFFFFFFu;
    return MI_OK;
}
/* the header page of an effect module against what was written: magic, hcrc, the interface, the kind, the length, the start's link address, the pointers, the pack hash */
static int oc_fxmod_hdr_matches(const uint8_t *pg, uint32_t start, uint32_t len)
{
    const fw_mod_hdr_t *h = (const fw_mod_hdr_t *)pg;
    return h->magic == FW_MOD_MAGIC && ocs_crc32(pg, FW_MOD_HDR_BYTES - 4u) == h->hcrc && fw_module_check(h) == FW_MOD_OK && FW_MOD_KIND(h) != FW_MOD_KIND_ENGINE &&
           h->length == len && h->link_addr == oc_mod_link(start) &&
           h->engine_ptr >= h->link_addr + FW_MOD_CODE_OFF && h->engine_ptr < h->link_addr + h->length && !(h->engine_ptr & 3u) &&
           h->state_size <= OC_MOD_STATE_MAX && h->pack_hash == OC_PACK_HASH;
}
static int oc_fxmod_end(const void *page256)
{
    uint8_t pg[256];
    const fw_mod_hdr_t *h = (const fw_mod_hdr_t *)pg;
    int rc;
    memcpy(pg, page256, sizeof pg);
    if (!mw.writing || mw.done != mw.len)
        { mw.writing = 0; return MI_REFUSED; }
    mw.writing = 0;
    if (!oc_fxmod_hdr_matches(pg, mw.start, mw.len) || h->crc != ~mw.crc)
        return MI_REFUSED;
    if (oc_mod_tails(mw.start, mw.len) != 0)
        return MI_TAIL;
    {   /* the descriptor, on the code as written (the header page is not in the flash yet: the code part is, the descriptor lies in it) and its id must be the one asked for */
        uint32_t id = 0, base = oc_mod_flash(mw.start);
        if (FW_MOD_KIND(h) == FW_MOD_KIND_MODELS ? oc_models_check_rd(oc_rd_flash, &base, oc_mod_link(mw.start), h, &id, 0)
                                                  : oc_fx_desc_check_rd(oc_rd_flash, &base, oc_mod_link(mw.start), h, &id, 0, 0))
            return MI_REFUSED;
        if (id != mw.mid)
            return MI_REFUSED;
    }
    if ((rc = st_prog(oc_mod_flash(mw.start), pg, sizeof pg)) != 0)       /* the commit, last */
        return rc;
    if (!mw.inplace) {                                                     /* beside: the old module goes only after the new one reads back good */
        fw_mod_hdr_t nh;
        uint32_t i, st = oc_mod_check(mw.start, &nh), old = 0;
        if (st != MD_OK && st != MD_NOSLOT) {
            (void)oc_mod_erase_span(OC_MOD_START_SECTOR(mw.start), mw.sectors);
            oc_mod_reload();
            return MI_BAD;
        }
        for (i = 0; i < OC_MOD_STARTS; i++)
            if (i != mw.start && oc_fx_has(i, mw.mid)) old |= 1u << i;
        for (i = 0; i < OC_MOD_STARTS && !rc; i++)
            if (old & (1u << i)) rc = oc_mod_erase_start(i);               /* its header sector first: from the first erase the new module is the only valid one */
        oc_mod_reload();
        if (rc) return rc;
        return oc_mod.state[mw.start] == MD_OK ? MI_OK : MI_BAD;
    }
    oc_mod_reload();
    return oc_mod.state[mw.start] == MD_OK || oc_mod.state[mw.start] == MD_NOSLOT ? MI_OK : MI_BAD;
}
/* the module(s) with this id out and their sectors erased. 0 ok; -4; -1 refused (id 0); else flash */
static int oc_fxmod_remove(uint32_t mid)
{
    uint32_t i;
    int rc = 0;
    if (lg_incomplete)
        return MI_PAIRS;
    mw.writing = 0;
    if (!mid) return MI_REFUSED;
    for (i = 0; i < OC_MOD_STARTS && !rc; i++)
        if (oc_fx_has(i, mid))
            rc = oc_mod_erase_start(i);
    oc_mod_reload();
    return rc;
}
/* (Release 3 step 4) an effect module's whole image (the header page, then the code to `len`) as rd gives it, for `start`, checked as oc_fxmod_end and the boot check will:
 * the span (ceil(len / 4096) <= OC_FX_MAX_SECTORS sectors from the start, inside the area), the header page (oc_fxmod_hdr_matches: magic, hcrc, fw_module_check with the kind,
 * length, link address of the start, pointers, the pack hash), the code's CRC-32, the descriptor (fx_desc_check through the image's own address space) and the sector tails.
 * *mid: 0 on entry, the descriptor's module id is put there; not 0, the descriptor's id must be that one. 0 ok, else MC_* (MC_HDR for a bad descriptor too, as the boot's
 * MD_BAD_HDR). The card's installer runs it on the file before anything is erased. Writes nothing. */
static int oc_fxmod_image_check(oc_rd_t rd, void *ctx, uint32_t start, uint32_t len, uint32_t *mid)
{
    _Alignas(4) uint8_t pg[256];
    uint8_t buf[256];
    uint32_t crc = 0xFFFFFFFFu, off, id = 0, ns = oc_mod_nsec(len), kind;
    int t;
    if (start >= OC_MOD_STARTS || len <= FW_MOD_CODE_OFF || (len & 3u) || ns > OC_MOD_AREA || !oc_fx_allowed_max(ns, start, OC_MOD_AREA))
        return MC_HDR;
    if (rd(ctx, 0, pg, sizeof pg))
        return MC_READ;
    kind = ((const fw_mod_hdr_t *)pg)->engine >> 8;
    if (ns > oc_kind_max_sectors(kind))                         /* (the model picker) a models module may take the area, an effect module 8 sectors */
        return MC_HDR;
    for (off = FW_MOD_CODE_OFF; off < len; off += sizeof buf) {
        uint32_t n = len - off > sizeof buf ? sizeof buf : len - off;
        if (rd(ctx, off, buf, n))
            return MC_READ;
        crc = ocs_crc_add(crc, buf, n);
        SMP_FEED();
    }
    if (!oc_fxmod_hdr_matches(pg, start, len))
        return MC_HDR;
    if (((const fw_mod_hdr_t *)pg)->crc != ~crc)
        return MC_CRC;
    if ((kind == FW_MOD_KIND_MODELS ? oc_models_check_rd(rd, ctx, oc_mod_link(start), (const fw_mod_hdr_t *)pg, &id, 0)
                                    : oc_fx_desc_check_rd(rd, ctx, oc_mod_link(start), (const fw_mod_hdr_t *)pg, &id, 0, 0)) || !id || (*mid && id != *mid))
        return MC_HDR;
    *mid = id;
    t = oc_rule_tails(rd, ctx, len, ns);
    return t < 0 ? MC_READ : t > 0 ? MC_TAIL : 0;
}
/* (Release 3 step 4) can the modules of a set be installed one after the other, in this order: each one's start planned by the loader's own planner (oc_mod_plan for an
 * engine word of kind 0, oc_fxmod_plan(id, sectors) for an effect module) on the area as the installs before it leave it (the planned start taken by the new module, the
 * old modules of the same engine or id gone), every start's state put back afterwards. word[k]: the package's engine word; mid[k], ns[k]: an effect module's id and
 * sectors (unused for an engine); plan[k] (may be 0): the start each one would be written to. 1 they fit, 0 not (the card says "Modules don't fit" before anything is
 * written). */
static int oc_mod_set_fits(const uint32_t *word, const uint32_t *mid, const uint8_t *ns, uint32_t n, int8_t *plan_out)
{
    uint8_t st[OC_MOD_STARTS], kd[OC_MOD_STARTS];
    uint32_t en[OC_MOD_STARTS], ln[OC_MOD_STARTS], md[OC_MOD_STARTS], k, i;
    int ok = 1;
    memcpy(st, oc_mod.state, sizeof st); memcpy(kd, oc_mod.kind, sizeof kd); memcpy(en, oc_mod.engine, sizeof en);
    memcpy(ln, oc_mod.length, sizeof ln); memcpy(md, oc_mod.mid, sizeof md);
    for (k = 0; k < n && ok; k++) {
        uint32_t fx = (word[k] >> 8) & 0xFFu;
        int plan = fx ? oc_fxmod_plan(mid[k], ns[k]) : oc_mod_plan(word[k]);
        if (plan < 0) { ok = 0; break; }
        if (plan_out) plan_out[k] = (int8_t)plan;
        for (i = 0; i < OC_MOD_STARTS; i++)                    /* what the install leaves: the old modules of this engine or id erased */
            if (i != (uint32_t)plan && (fx ? oc_fx_has(i, mid[k]) : oc_mod_has(i, word[k] & 0xFFu)))
                oc_mod.state[i] = MD_EMPTY;
        oc_mod.state[plan] = MD_OK; oc_mod.kind[plan] = (uint8_t)fx; oc_mod.mid[plan] = fx ? mid[k] : 0u;
        oc_mod.engine[plan] = fx ? OC_FX_ENGINE : word[k] & 0xFFu;
        oc_mod.length[plan] = fx ? (uint32_t)ns[k] * 0x1000u : (oc_mod_geo_of(word[k]) ? (uint32_t)oc_mod_geo_of(word[k])->sectors * 0x1000u : 0x1000u);
    }
    memcpy(oc_mod.state, st, sizeof st); memcpy(oc_mod.kind, kd, sizeof kd); memcpy(oc_mod.engine, en, sizeof en);
    memcpy(oc_mod.length, ln, sizeof ln); memcpy(oc_mod.mid, md, sizeof md);
    return ok;
}
