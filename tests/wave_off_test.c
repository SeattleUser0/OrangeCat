/* SPDX-License-Identifier: GPL-3.0-only
 * Copyright 2026 Jeremiah Conner.
 *
 * Orange Cat (Round 35): a track turned OFF gives its engine's state back and keeps it given back, with the WAVE module on it (the unit, Round 35 m1:
 * two WAVE tracks OFF held their 11,552 B again a block after the release, the DDDD track did not). WAVE asks for its part from its units hook
 * (the voice budget's estimate, voice.c voices_busy, every track every block) and, from the audio interrupt, the firmware's resource_get takes it.
 * Two WAVE KEYS tracks play chords; both OFF while track 3 goes on playing: their state 0 at once after the fade and for 400 blocks more; ON again: taken back.
 *
 *   build/host/wave_off_test
 */
#define REGRESS_MODULE_HOST 1
#include "regress.c"
extern const fw_api_t *oc_host_fw;
extern const fw_mod_hdr_t OC_MODULE_HDR;
extern const engine_t *oc_host_module_engine(void);
static int bad;
static void check(const char *what, int ok) { printf("wave off: %-100s %s\n", what, ok ? "ok" : "FAIL"); bad += !ok; }
static void run(uint32_t n) { int32_t out[2 * CTL]; while (n--) mix_block(out, CTL); }
int main(void)
{
    static const uint8_t CH[4] = {48, 52, 55, 59};
    const engine_t *em;
    fw_mod_hdr_t h;
    uint32_t k, i, pre = 0, held_off = 0, max_off = 0;
    char what[160];
    oc_host_fw = &FW_API;
    em = oc_host_module_engine();
    h = OC_MODULE_HDR;
    check("WAVE registers", eng_register(&h, em) == EM_OK);
    for (i = 0; i < em->npresets; i++) if (!strcmp(eng_preset(em, i)->name, "WAVE KEYS")) pre = i;
    memset(trk, 0, sizeof trk);
    memset(&song, 0, sizeof song);
    host_tracks_init();
    for (k = 0; k < 2u; k++) host_preset(&trk[k], ENGI_WAVE, pre);
    run(4);
    for (k = 0; k < 2u; k++) for (i = 0; i < 4u; i++) input_on(&trk[k], CH[i] + 12u * k, 100);
    run(40);
    snprintf(what, sizeof what, "two WAVE tracks playing hold their state (%u, %u B)", resource[RES_ENGINE0].size, resource[RES_ENGINE0 + 1].size);
    check(what, resource[RES_ENGINE0].size && resource[RES_ENGINE0 + 1].size);
    for (k = 0; k < 2u; k++) track_off_req(k, 1);
    run(XF_BLOCKS + 2u);
    snprintf(what, sizeof what, "OFF: the state given back after the fade (%u, %u B)", resource[RES_ENGINE0].size, resource[RES_ENGINE0 + 1].size);
    check(what, !resource[RES_ENGINE0].size && !resource[RES_ENGINE0 + 1].size);
    for (i = 0; i < 400u; i++) {
        run(1);
        for (k = 0; k < 2u; k++) if (resource[RES_ENGINE0 + k].size) { held_off++; if (resource[RES_ENGINE0 + k].size > max_off) max_off = resource[RES_ENGINE0 + k].size; }
        if (i == 100u) for (k = 0; k < 2u; k++) for (uint32_t j = 0; j < 4u; j++) input_on(&trk[k], CH[j] + 12u * k, 100);   /* (notes while OFF start nothing, take nothing) */
        if (i % 50u == 10u) for (uint32_t j = 0; j < 4u; j++) input_on(&trk[2], CH[j], 100);   /* track 3 (ON, the host's engine) plays: its voices are admitted by the budget, which asks every track's units */
        if (i % 50u == 40u) for (uint32_t j = 0; j < 4u; j++) input_off(&trk[2], CH[j]);
    }
    snprintf(what, sizeof what, "OFF for 400 blocks, its notes at block 100, track 3 playing chords: no state taken again (track-blocks holding: %u, most %u B)", held_off, max_off);
    check(what, held_off == 0);
    for (k = 0; k < 2u; k++) track_off_req(k, 0);
    run(4);
    snprintf(what, sizeof what, "ON again: the state taken back (%u, %u B)", resource[RES_ENGINE0].size, resource[RES_ENGINE0 + 1].size);
    check(what, resource[RES_ENGINE0].size && resource[RES_ENGINE0 + 1].size);
    printf(bad ? "wave off: FAILED\n" : "wave off: all passed\n");
    return bad != 0;
}
