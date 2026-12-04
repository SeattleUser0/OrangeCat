/* SPDX-License-Identifier: GPL-3.0-only
 * Copyright 2026 Jeremiah Conner.
 * The engine: op1r's fmbell, synth_sdk/plugins/fmbell/fmbell.c (https://github.com/Hundekraft/op1r-src, commit bf808cfa, a fork of pcppcp/op1r-src),
 * by pcppcp (its plugin.json's author; the file has no copyright line of its own), GPL-3.0-or-later with the OP-1 firmware permission (op1r's
 * NOTICE), taken here under GPL-3.0. The copy in tools/module/op1r/plugins/fmbell/ is op1r's file up to its screen code (the OP-1's display,
 * left out), with one line marked Orange Cat (its sine, below).
 *
 * Orange Cat, the engine candidates gate (docs/orangecat/ENGINE_CANDIDATES.md, "op1r"): fmbell (a two-operator FM bell and e-piano: a modulator at a
 * ratio of 0.5 to 8 in half steps, its index decaying per block, feedback on the modulator) as a loadable module translation unit, built to
 * measure it (stage 0: feasibility). The proposed engine number is 24 (core.h ENGI_FMBELL; registrable in an OC_CANDIDATES build; engines-ship: in a shipping build too, OC_ENGINE_MODS).
 *
 * The plugin runs through tools/module/op1r/op1_glue.h (what op1r's firmware gives a plugin and what the glue puts there: its header). Here:
 *   - EDIT 1 (FM: RAT INDX DCAY FDBK) are op1r's four knobs (params[0..3], x 258); fmbell has no second page, so EDIT 2 is empty;
 *   - its one sine line reads OP1_SINE (the base hot set's SINE, interpolated) instead of op1r's 8192-point table: the line marked Orange Cat;
 *   - its voice (fm_voice_t: the firmware's word, two phases, the index envelope, the feedback sample, the gate) is op1r's 36 bytes over voice_t's
 *     ph[2] and s[8]; the part's state is the glue's (op1g_part_t: the voices' 128-sample blocks): fmbell keeps no file-scope state of its own
 *     outside its screen;
 *   - presets: 0 is the plugin.json's defaults (8192, 16000, 8000, 0 -> 32, 62, 31, 0); 1 to 3 are Orange Cat's (fmbell has none of its own);
 *   - voices: OP1_VOICES 6 (poly 6); units the firmware's default for an engine without a units hook (2 a voice).
 * Per sample it reads no table but SINE (the base hot set): no hot set of its own (nhot 0).
 */
#define OC_MODULE 1
#define OC_MODULE_VERSION 0x00000100u    /* 0.1.0: a measurement, not a release */
#include "build_options.h"
#include <stdint.h>
#ifdef OC_MODULE_HOST
#define memcpy oc_mod_memcpy
#define memset oc_mod_memset
#endif
void *memcpy(void *d, const void *s, __SIZE_TYPE__ n);
void *memset(void *d, int c, __SIZE_TYPE__ n);
#include "melodee_tables.h"
#include "core.h"
#include "dsp.c"
#include "fw_api.h"
#ifdef OC_MODULE_HOST
extern const fw_api_t *oc_host_fw;
#define OC_FW() (oc_host_fw)
#else
#define OC_FW() ((const fw_api_t *)FW_API_ADDR)
#endif
#include "oc_pack.h"
static inline const void *const *oc_base_hot(void) { return OC_FW()->base_hot; }
#define trk (OC_FW()->trk)
void *memcpy(void *d, const void *s, __SIZE_TYPE__ n) { return OC_FW()->mem_copy(d, s, (uint32_t)n); }
void *memset(void *d, int c, __SIZE_TYPE__ n) { return OC_FW()->mem_set(d, c, (uint32_t)n); }

#define OP1G_LEVEL_SLOT 7                  /* (engines-b) P_E7 is its LEVL (op1_glue.h): 64 the plugin's own level */
#include "op1r/op1_glue.h"
#include "op1r/plugins/fmbell/fmbell.c"
_Static_assert(sizeof(fm_voice_t) <= OP1_VOICE_SIZE, "fmbell's voice is op1r's 0x24 bytes");
OP1G_ENGINE_FUNCS(ENGINE_fmbell)

static const preset_t FMBELL_PRESETS[] = {
    /* bass */
    {"FM BASS" PC_BASS, {0, 90, 90, 40, 0, 0, 0, 105}, {0, 72, 64, 20}, 0, 1},   /* ratio 0.5, feedback, MONO */
    /* lead */
    {"FM LEAD" PC_LEAD, {12, 80, 0, 46, 0, 0, 0, 105}, {0, 70, 110, 30}, 0, 1},   /* (round 2) ratio 1, feedback, MONO; round 3 (kept November 25): feedback a little down, the index up */
    /* keys */
    {"E PIANO" PC_KEYS, {12, 40, 60, 0, 0, 0, 0, 83}, {0, 84, 36, 52}, 0, 0},   /* ratio 1, a faster index decay */
    /* pad */
    {"FM PAD" PC_PAD, {24, 40, 10, 10, 0, 0, 0, 73}, {60, 90, 110, 90}, 0, 0},   /* (round 2, kept November 23) ratio 2, a slow index decay: a soft pad */
    /* pluck */
    {"FM BELL" PC_PLUCK, {32, 62, 31, 0, 0, 0, 0, 84}, {0, 96, 0, 84}, 0, 0},   /* the plugin's defaults */
    {"GLASS" PC_PLUCK, {60, 30, 20, 10, 0, 0, 0, 78}, {0, 108, 20, 92}, 0, 0},   /* ratio 4 */
    /* texture */
    {"FM NOISE" PC_FX, {100, 127, 0, 127, 0, 0, 0, 67}, {20, 80, 100, 70}, 0, 0},   /* (round 2, kept November 23) ratio 6.5, full index and feedback: noise */
};
/* (engines-ship) the page descriptor (fw_pages_t version 3): the rows, the pid table, HOME's four macro knobs (tools/module/cand_pages.h) */
#include "cand_pages.h"
static const engine_t ENG_FMBELL;
static const page_t FMBELL_ROWS[] = {CAND_ROW("FM", 0, 1, 2, 3), CAND_ROW("OUT", 7, 0xFF, 0xFF, 0xFF)};
/* (engines-ship) HOME's four knobs: the four the unit's EDIT knobs reach today (engine_t.knob), one control each */
static const fw_kdef_t FMBELL_KDEF[4] = {
    CAND_MACRO("RAT", CAND_T(0, CAND_LIN, 127), CAND_T0, CAND_T0, CAND_T0),
    CAND_MACRO("INDX", CAND_T(1, CAND_LIN, 127), CAND_T0, CAND_T0, CAND_T0),
    CAND_MACRO("DCAY", CAND_T(2, CAND_LIN, 127), CAND_T0, CAND_T0, CAND_T0),
    CAND_MACRO("FDBK", CAND_T(3, CAND_LIN, 127), CAND_T0, CAND_T0, CAND_T0),
};
CAND_PAGES(FMBELL, ENG_FMBELL, FMBELL_ROWS, 8, FMBELL_KDEF)
static const engine_t ENG_FMBELL = {
    .name = "FMBELL", .page_title = {"FM", "OUT"},
    .edit = {
        {"RAT", F_INT, 0, 127, 32, 0, 0},       /* op1r's knob 0: the ratio, 0.5 + (x >> 3) / 2 (16 steps) */
        {"INDX", F_PCT, 0, 127, 62, 0, 0},
        {"DCAY", F_PCT, 0, 127, 31, 0, 0},
        {"FDBK", F_PCT, 0, 127, 0, 0, 0},
        {"-", F_INT, 0, 0, 0, 0, 0}, {"-", F_INT, 0, 0, 0, 0, 0}, {"-", F_INT, 0, 0, 0, 0, 0},
        {"LEVL", F_INT, 0, 127, 64, 0, 0},     /* (engines-b) the module's level: (v / 64)^3, 64 the plugin's own */
    },
    .pages = &FMBELL_PAGES,
    .presets = FMBELL_PRESETS, .npresets = NELEM(FMBELL_PRESETS),
    .knob = {P_E0, P_E1, P_E2, P_E3}, .poly = OP1_VOICES,
    .note_on = op1g_eng_note_on, .render = op1g_eng_render, .keep = 0,
};

#ifdef OC_MODULE_HOST
const fw_mod_hdr_t OC_MODULE_HDR = {
    FW_MOD_MAGIC, FW_API_IFACE, sizeof(fw_api_t), FW_API_VERSION_BASE, FW_API_ADDR,
    ENGI_FMBELL, sizeof(op1g_part_t), 0, 0, OC_PACK_HASH,
    FW_MOD_COST_CATS, OC_MODULE_VERSION, 0, 0, 0,   /* (the host's cost word as tools/build.py writes it from tools/module/fmbell.cost) */
};
const fw_api_t *oc_host_fw;
const engine_t *oc_host_module_engine(void) { return &ENG_FMBELL; }
#else
extern char _modstart[];
__attribute__((section(".modhdr"), used)) const fw_mod_hdr_t OC_MODULE_HDR = {
    FW_MOD_MAGIC, FW_API_IFACE, sizeof(fw_api_t), FW_API_VERSION_BASE, FW_API_ADDR,
    ENGI_FMBELL, sizeof(op1g_part_t), (uint32_t)(uintptr_t)&ENG_FMBELL, (uint32_t)(uintptr_t)_modstart, OC_PACK_HASH,
    0, OC_MODULE_VERSION, 0, 0, 0,
};
#endif
