/* SPDX-License-Identifier: GPL-3.0-only
 * Copyright 2026 Jeremiah Conner.
 *
 * Orange Cat (Round 34): WAVE's start-build limit (eng_wave.c WV_BUILDS, the owner's rule of December 3) on the host. Chords on the same block on three and
 * four WAVE tracks (WAVE KEYS, S&H SWARM, WAVE PAD; and the three mixed) are rendered twice, with no limit (every frame built at the note's first block,
 * as before) and with the module's (12 a half), each voice's own samples taken after its kernel (WV_HOST_TAP). Checks: every note plays the same samples as
 * without the limit, shifted by the blocks it waited, up to its release (the release comes at its time: a note that waited is that much shorter); no note
 * waits more than a half (4 blocks); without the limit none waits; with one track's chord alone (8 builds) none waits either (the limit only when hit); with
 * three and four tracks some do. Mono and stereo builds (the right lane compared too). (Round 35) Every scenario again with four chords: a note that
 * retriggers a voice whose earlier note waited may differ (counted apart, blocks "inherited"); every other note matches, and with chords a block apart all do.
 * (Round 36) The other engines' note starts take room: one WAVE chord with an engine-0 track's chord on its block waits, with theirs 8 blocks later it does not.
 *
 *   build/host/wave_spread_test
 */
#define REGRESS_MODULE_HOST 1
#include "regress.c"
extern const fw_api_t *oc_host_fw;
extern const fw_mod_hdr_t OC_MODULE_HDR;
extern const engine_t *oc_host_module_engine(void);
extern uint32_t wv_host_builds;

#define SP_NT 4u
#define SP_NV 8u
#define SP_NB 640u                       /* blocks a scenario: room for four chords (sp_chords 1 or 4) */
#define SP_EVERY 150u                    /* a chord every 150 blocks (109 ms) .. */
#define SP_HOLD 90u                      /* .. held 90 (65 ms) */
#define SP_NN 4u
static int32_t lane_l[2][SP_NT][SP_NV][SP_NB][CTL], lane_r[2][SP_NT][SP_NV][SP_NB][CTL];
static uint8_t ren[2][SP_NT][SP_NV][SP_NB], held[2][SP_NT][SP_NV][SP_NB];   /* held: the voice's gate on as it rendered (a voice given up has it off) */
static uint32_t run_i, blk_i, sp_chords = 1u;
static uint32_t sp_oth, sp_oth_off;      /* (Round 36) tracks after the WAVE ones on a built-in engine (0), their chords sp_oth_off blocks after the WAVE tracks' first */
static int32_t modv[2][SP_NT][SP_NV][SP_NB][5];
void wv_tap(const struct track *t, uint32_t vi, const int32_t *pre, const int32_t *out, const int32_t *right, uint32_t n, const void *mv)
{
    const vmod_t *m = (const vmod_t *)mv;
    uint32_t ti = (uint32_t)((const track_t *)t - trk), k;
    if (ti >= SP_NT || vi >= SP_NV || blk_i >= SP_NB) return;
    for (k = 0; k < n; k++) {
        lane_l[run_i][ti][vi][blk_i][k] = out[k] - pre[k];
        lane_r[run_i][ti][vi][blk_i][k] = right ? right[k] : 0;
    }
    ren[run_i][ti][vi][blk_i] = 1;
    held[run_i][ti][vi][blk_i] = trk[ti].v[vi].gate && trk[ti].v[vi].stage != 4u && trk[ti].v[vi].active;
    { int32_t *q = modv[run_i][ti][vi][blk_i]; q[0] = m->amp0; q[1] = m->amp1; q[2] = (int32_t)m->inc; q[3] = m->cutoff; q[4] = m->shape; }
}
typedef struct { uint32_t t, start, off, vi[2]; uint8_t reused[2]; } note_t;   /* reused: the voice was still sounding an earlier note (a retrigger) */
static note_t notes[2][64];
static uint32_t nnotes[2];
static int bad;
static void check(const char *what, int ok)
{
    printf("wave spread: %-128s %s\n", what, ok ? "ok" : "FAIL");
    bad += !ok;
}
/* one render: ntr tracks, track k preset pre[k], its chords at block 20 + SP_EVERY * c + off[k] */
static void render(uint32_t run, uint32_t ntr, const uint32_t *pre, const uint32_t *off)
{
    static const uint8_t CH[SP_NN] = {48, 52, 55, 59};
    int32_t out[2 * CTL];
    uint32_t b, k, c, i, v;
    run_i = run;
    memset(lane_l[run], 0, sizeof lane_l[run]);
    memset(lane_r[run], 0, sizeof lane_r[run]);
    memset(ren[run], 0, sizeof ren[run]);
    memset(held[run], 0, sizeof held[run]);
    nnotes[run] = 0;
    memset(trk, 0, sizeof trk);
    memset(&song, 0, sizeof song);
    host_tracks_init();
    for (k = 0; k < ntr; k++) host_preset(&trk[k], ENGI_WAVE, pre[k]);
    for (k = ntr; k < ntr + sp_oth && k < NPART; k++) host_preset(&trk[k], 0u, 0u);
    if (getenv("SP_DEBUG") && run == 0)
        for (k = 0; k < ntr; k++)
            printf("  track %u: LD_AMP %d LD_FLT %d LD_SHP %d LD_PIT %d LRATE %d ED_FLT %d ED_SHP %d ED_PIT %d GLIDE %d mod.on %d\n", k, trk[k].p[P_LD_AMP], trk[k].p[P_LD_FLT],
                   trk[k].p[P_LD_SHP], trk[k].p[P_LD_PIT], trk[k].p[P_LRATE], trk[k].p[P_ED_FLT], trk[k].p[P_ED_SHP], trk[k].p[P_ED_PIT], trk[k].p[P_GLIDE], mod.on);
    for (b = 0; b < SP_NB; b++) {
        for (k = 0; k < ntr; k++)
            for (c = 0; c < sp_chords; c++) {
                uint32_t at = 20u + SP_EVERY * c + off[k];
                if (b == at)
                    for (i = 0; i < SP_NN; i++) {
                        uint32_t age[SP_NV];
                        uint8_t was[SP_NV];
                        for (v = 0; v < SP_NV; v++) { age[v] = trk[k].v[v].active ? trk[k].v[v].age : 0u; was[v] = trk[k].v[v].active != 0; }
                        input_on(&trk[k], CH[i] + 12u * (k & 1u), 100);
                        for (v = 0; v < SP_NV; v++)
                            if (trk[k].v[v].active && trk[k].v[v].age != age[v] && nnotes[run] < 64u) {
                                note_t *x = &notes[run][nnotes[run]++];
                                x->t = k; x->start = b; x->off = at + SP_HOLD; x->vi[run] = v; x->reused[run] = was[v];
                            }
                    }
                if (b == at + SP_HOLD)
                    for (i = 0; i < SP_NN; i++) input_off(&trk[k], CH[i] + 12u * (k & 1u));
            }
        for (k = ntr; k < ntr + sp_oth && k < NPART; k++)
            for (c = 0; c < sp_chords; c++) {
                uint32_t at = 20u + SP_EVERY * c + sp_oth_off;
                if (b == at) for (i = 0; i < SP_NN; i++) input_on(&trk[k], CH[i] + 7u, 100);
                if (b == at + SP_HOLD) for (i = 0; i < SP_NN; i++) input_off(&trk[k], CH[i] + 7u);
            }
        blk_i = b;
        mix_block(out, CTL);
    }
}
/* the limited run (1) against the free one (0): each note's samples shifted by its wait, up to its release; its wait; -1 when the notes do not pair up */
/* (Round 35, Session B's review) a note that retriggers a voice whose earlier note waited inherits that voice's history (its envelope a little behind,
 * a free-running voice LFO's phase: S&H SWARM's steps fall elsewhere): it may differ, and is counted apart (inherit); any other note must match */
static uint32_t dwait[64];
static int compare(uint32_t *waited_max, uint32_t *waited_n, uint32_t *compared, uint32_t *mismatch, uint32_t *inherit)
{
    uint32_t i, k;
    *waited_max = *waited_n = *compared = *mismatch = *inherit = 0;
    if (nnotes[0] != nnotes[1]) return -1;
    for (i = 0; i < nnotes[0]; i++) {
        note_t *a = &notes[0][i], *b = &notes[1][i];
        uint32_t va = a->vi[0], vb = b->vi[1], d0 = 0, d1 = 0, s;
        if (a->t != b->t || a->start != b->start) return -1;
        while (a->start + d0 < SP_NB && !ren[0][a->t][va][a->start + d0]) d0++;
        while (b->start + d1 < SP_NB && !ren[1][b->t][vb][b->start + d1]) d1++;
        if (d0) return -2;                                           /* without the limit a note plays at once */
        dwait[i] = d1;
        if (d1 > *waited_max) *waited_max = d1;
        *waited_n += d1 > 0;
        for (s = 0; b->start + d1 + s < b->off && b->start + d1 + s < SP_NB; s++) {   /* up to the release (the same block in both) */
            uint32_t ba = a->start + s, bb = b->start + d1 + s;
            if (!ren[0][a->t][va][ba] || !ren[1][b->t][vb][bb] || !held[0][a->t][va][ba] || !held[1][b->t][vb][bb]) break;   /* (given up, or taken by another note: the shared voice budget) */
            for (k = 0; k < CTL; k++)
                if (lane_l[0][a->t][va][ba][k] != lane_l[1][b->t][vb][bb][k] || lane_r[0][a->t][va][ba][k] != lane_r[1][b->t][vb][bb][k]) {
                    if (getenv("SP_DEBUG") && *mismatch < 12u)
                    {   const int32_t *q0 = modv[0][a->t][va][ba], *q1 = modv[1][b->t][vb][bb];
                        printf("  note %u track %u start %u waited %u: block %u of the note differs at sample %u (%d vs %d) amp %d>%d vs %d>%d inc %d vs %d cut %d vs %d shape %d vs %d\n", i, a->t, a->start, d1, s, k,
                               lane_l[0][a->t][va][ba][k], lane_l[1][b->t][vb][bb][k], q0[0], q0[1], q1[0], q1[1], q0[2], q1[2], q0[3], q1[3], q0[4], q1[4]); }
                    {   int inh = 0;
                        if (b->reused[1])
                            for (uint32_t j = i; j-- > 0;)
                                if (notes[1][j].t == b->t && notes[1][j].vi[1] == vb) { inh = dwait[j] > 0; break; }
                        if (inh) (*inherit)++; else (*mismatch)++;
                    }
                    break;
                }
            (*compared)++;
        }
    }
    return 0;
}
static uint32_t preset_named(const engine_t *em, const char *name)
{
    for (uint32_t i = 0; i < em->npresets; i++)
        if (!strcmp(eng_preset(em, i)->name, name)) return i;
    printf("wave spread: no preset %s\n", name);
    bad++;
    return 0;
}
int main(void)
{
    const engine_t *em;
    fw_mod_hdr_t h;
    char what[256];
    oc_host_fw = &FW_API;
    em = oc_host_module_engine();
    h = OC_MODULE_HDR;
    check("WAVE registers", eng_register(&h, em) == EM_OK);
    {
        const uint32_t K = preset_named(em, "WAVE KEYS"), W = preset_named(em, "S&H SWARM"), P = preset_named(em, "WAVE PAD");
        static const struct { const char *name; uint32_t ntr, pre[SP_NT], off[SP_NT]; int waits, apart; uint32_t oth, oth_off, lim; } SC[] = {
            {"one track, KEYS: a four-note chord alone", 1, {0}, {0}, 0},
            {"three tracks, KEYS, chords on the same block", 3, {0}, {0, 0, 0}, 1},
            {"three tracks, SWARM, chords on the same block", 3, {1, 1, 1}, {0, 0, 0}, 1},
            {"three tracks, PAD, chords on the same block", 3, {2, 2, 2}, {0, 0, 0}, 1},
            {"four tracks, KEYS, chords on the same block", 4, {0}, {0, 0, 0, 0}, 1},
            {"four tracks, PAD, chords on the same block", 4, {2, 2, 2, 2}, {0, 0, 0, 0}, 1},
            {"four tracks, KEYS SWARM PAD KEYS, chords a block apart", 4, {0, 1, 2, 0}, {0, 1, 2, 3}, 1, 1},
            /* (Round 36) the other engines' starts take room: one KEYS chord (8 builds) and one track of engine 0 (4 starts), the limit 10 in this pair (one KEYS
             * chord alone, 8, does not wait at 10): theirs on its block, it waits; theirs a half and more later (8 blocks), it does not. (Two such tracks would
             * pass the shared voice budget: WAVE's voices given up, nothing left to wait) */
            {"one KEYS track (limit 10) and one track of engine 0, chords on the same block", 1, {0}, {0}, 1, 0, 1, 0, 10},
            {"one KEYS track (limit 10) and one track of engine 0, theirs 8 blocks later", 1, {0}, {0}, 0, 0, 1, 8, 10},
            {"one KEYS track (limit 10): its chord alone", 1, {0}, {0}, 0, 0, 0, 0, 10},
        };
        const uint32_t map[3] = {K, W, P};
        for (uint32_t s = 0, nc = 1; s < NELEM(SC); s += nc == 4u, nc = nc == 4u ? 1u : 4u) {   /* every scenario with one chord, then four */
            uint32_t pre[SP_NT], wmax, wn, cmp, mis, inh, k;
            int r;
            char name[128];
            sp_chords = nc;
            snprintf(name, sizeof name, "%s%s", SC[s].name, nc == 4u ? ", four chords" : "");
            for (k = 0; k < SP_NT; k++) pre[k] = map[SC[s].pre[k]];
            sp_oth = SC[s].oth; sp_oth_off = SC[s].oth_off;
            wv_host_builds = 255u; render(0, SC[s].ntr, pre, SC[s].off);
            wv_host_builds = SC[s].lim ? SC[s].lim : 12u; render(1, SC[s].ntr, pre, SC[s].off);
            r = compare(&wmax, &wn, &cmp, &mis, &inh);
            printf("wave spread: %-70s notes %2u, waited %2u (most %u blocks), blocks compared %5u, differing %u, inherited (retrigger) blocks %u\n", name, nnotes[1], wn, wmax, cmp, mis, inh);
            snprintf(what, sizeof what, "%s: the same notes, each the same samples shifted by its wait (%u blocks compared)%s", name, cmp,
                     SC[s].apart ? ", none differing" : inh ? " (a retrigger of a voice whose note waited may differ)" : "");
            check(what, r == 0 && mis == 0 && (!SC[s].apart || inh == 0) && cmp >= nnotes[1] * 10u);
            snprintf(what, sizeof what, "%s: %s, none more than a half (4 blocks)", name, SC[s].waits ? "some notes wait" : "no note waits");
            check(what, r == 0 && wmax <= 4u && (SC[s].waits ? wn > 0u : wn == 0u));
        }
    }
    printf(bad ? "wave spread: FAILED\n" : "wave spread: all passed\n");
    return bad != 0;
}
