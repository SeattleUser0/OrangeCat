/* SPDX-License-Identifier: GPL-3.0-only
 * Copyright (C) 2026 Kerem Kilic (Ellic Studio) */
/* (Round 34, the WAVE late-halves diagnosis; OC_CORE_STATS builds) the halves by their WAVE voice starts (core_stats.h cs_wave_half,
 * AUDIO_STATS [flags, 8], schema 16): voice.c voice_start counts the starts of a WAVE voice (a chord on four tracks: one a note), not
 * another engine's; the half's end bins them (0, 1-2, 3-4, 5-8, 9+) with its over-80 % and late tests and its longest time, and the
 * half after a half with starts into the after bins; the readout's fields; flag 1 starts them over. */
#define OC_CORE_STATS 1
#define MELODEE_RAM_AUDIO 1
#define MELODEE_DUAL_CORE 1
static int audio_worker_online=1;
static int audio_worker_submit(void (*fn)(void *),void *ctx){(void)fn;(void)ctx;return 0;}
static int audio_worker_join(void){return 1;}
/* core_stats.h's TIMER4 header, first, under another name for its fm1_delay_ms (hostsim.c has its own); FM1_TICKS_PER_US as on the unit */
#define fm1_delay_ms fm1_hal_delay_ms
#include "../firmware/hal/fm1_time.h"
#undef fm1_delay_ms
#define main hostsim_main
#include "hostsim.c"
#undef main
#include <assert.h>

static uint32_t preset_of(uint32_t e, const char *name)
{
    for (uint32_t i = 0; i < ENGINES[e]->npresets; i++)
        if (!strcmp(eng_preset(ENGINES[e], i)->name, name))
            return i;
    assert(!"preset");
    return 0;
}
static void fresh(uint32_t e, uint32_t pi)
{
    memset(trk,0,sizeof trk);memset(&song,0,sizeof song);
    memset(resource,0,sizeof resource);
    host_tracks_init();
    vc_on=0;vc_over=0;vc_hold=0;voice_fx_on=0;
    for(unsigned p=0;p<NPART;p++){
        host_preset(&trk[p],e,pi);
        trk[p].p[P_VOICE]=V_POLY;
    }
}
static uint32_t F[CS_WV_FIELDS];
static void fields(int reset) { cs_wave_fields(F, reset); }
#define BIN(k, j) F[3u + 4u * (k) + (j)]                 /* bin k: 0 halves, 1 over, 2 late, 3 max us */
#define AFTER(k, j) F[3u + 4u * (CS_WV_BINS + (k)) + (j)]

int main(void)
{
#if OC_WAVE
    static fw_mod_hdr_t wave_hdr = { .cost = FW_MOD_COST_STEREO };
    uint32_t va=preset_of(ENGI_MACRO,"VA BASS");
    const engine_t *was = ENGINES[ENGI_WAVE];
    wave_hdr.state_size = eng_state_size(ENGI_MACRO);    /* (the stand-in as voice_cap_test: MACRO's VA renders for WAVE's voices) */

    /* another engine's starts are not counted */
    fresh(ENGI_MACRO,va);
    cs_wave_reset(); cs_wv_starts = 0;
    for(unsigned p=0;p<NPART;p++)trk_note_on(&trk[p],48u+p,100);
    assert(cs_wv_starts==0u);

    /* a three-note chord on four WAVE tracks: twelve starts, one half in bin 9+ */
    fresh(ENGI_MACRO,va);
    for(unsigned p=0;p<NPART;p++)trk[p].engine=trk[p].eng_req=ENGI_WAVE;
    ENGINES[ENGI_WAVE]=ENGINES[ENGI_MACRO];
    eng_mod[ENGI_WAVE]=&wave_hdr;
    assert(voice_class(&trk[0])==VC_WAVE);
    for(unsigned p=0;p<NPART;p++)for(unsigned n=0;n<3u;n++)trk_note_on(&trk[p],48u+4u*n+p,100);
    assert(cs_wv_starts==12u);
    cs_wave_half(100u*FM1_TICKS_PER_US,1,1);              /* 9+: over 80 % and late */
    assert(cs_wv_starts==0u);
    cs_wave_half(50u*FM1_TICKS_PER_US,0,0);               /* none: bin 0, and the half after the 9+ half */
    trk_note_on(&trk[0],70u,100);                         /* one start: 1-2 */
    cs_wave_half(70u*FM1_TICKS_PER_US,1,0);
    for(unsigned p=0;p<3u;p++)trk_note_on(&trk[p],72u,100);   /* three: 3-4 (and the half after the 1-2 half) */
    cs_wave_half(80u*FM1_TICKS_PER_US,0,1);
    cs_wv_starts=5u;cs_wave_half(60u*FM1_TICKS_PER_US,0,0);   /* five: 5-8 (after the 3-4 half) */
    cs_wv_starts=8u;cs_wave_half(61u*FM1_TICKS_PER_US,0,0);   /* eight: 5-8 (after a 5-8 half) */
    cs_wv_starts=2u;cs_wave_half(30u*FM1_TICKS_PER_US,0,0);   /* two: 1-2 (after a 5-8 half) */
    cs_wv_starts=9u;cs_wave_half(90u*FM1_TICKS_PER_US,1,1);   /* nine: 9+ (after the 1-2 half) */
    fields(0);
    assert(F[0]==5u && F[1]==12u+1u+3u+5u+8u+2u+9u && F[2]==12u);
    assert(BIN(0,0)==1u && BIN(0,1)==0u && BIN(0,2)==0u && BIN(0,3)==50u);
    assert(BIN(1,0)==2u && BIN(1,1)==1u && BIN(1,2)==0u && BIN(1,3)==70u);
    assert(BIN(2,0)==1u && BIN(2,1)==0u && BIN(2,2)==1u && BIN(2,3)==80u);
    assert(BIN(3,0)==2u && BIN(3,1)==0u && BIN(3,2)==0u && BIN(3,3)==61u);
    assert(BIN(4,0)==2u && BIN(4,1)==2u && BIN(4,2)==2u && BIN(4,3)==100u);
    assert(AFTER(0,0)==0u);                                /* (never: only halves with starts have an after) */
    assert(AFTER(4,0)==1u && AFTER(4,3)==50u);             /* after the 9+ half: the empty one */
    assert(AFTER(1,0)==2u && AFTER(1,2)==2u && AFTER(1,3)==90u);   /* after the 1-2 halves: the 3-4 one (late) and the 9+ one (over, late) */
    assert(AFTER(1,1)==1u);
    assert(AFTER(2,0)==1u && AFTER(2,3)==60u);             /* after the 3-4 half: five */
    assert(AFTER(3,0)==2u && AFTER(3,3)==61u);             /* after the 5-8 halves: eight, then two (30) */

    /* flag 1: this reply as it stood, then everything over (the half before is forgotten too: no after for the next) */
    fields(1);
    assert(F[1]==40u && BIN(4,0)==2u);
    fields(0);
    for(unsigned k=1;k<CS_WV_FIELDS;k++)assert(F[k]==0u);
    assert(F[0]==5u);
    cs_wave_half(10u*FM1_TICKS_PER_US,0,0);
    fields(0);
    assert(BIN(0,0)==1u && BIN(0,3)==10u);
    for(unsigned k=0;k<CS_WV_BINS;k++)assert(AFTER(k,0)==0u);

    eng_mod[ENGI_WAVE]=0;ENGINES[ENGI_WAVE]=was;
    printf("WAVE starts by half (Round 34, OC_CORE_STATS): counted at voice_start for WAVE only; bins 0, 1-2, 3-4, 5-8, 9+ and the half after; readout fields; reset: OK\n");
#else
    printf("WAVE starts by half: no OC_WAVE in this build: skipped\n");
#endif
    return 0;
}
