/* SPDX-License-Identifier: GPL-3.0-only
 * Copyright (C) 2026 Kerem Kilic (Ellic Studio)
 * Portions Copyright (C) 2026 Leo Kuroshita (@kurogedelic), Hügelton Instruments */
/* I2S output (ALNK0 -> external codec) and the
 * audio ISR: per half buffer, blocks of CTL samples: mix_block (mix.c: events ->
 * each synth part -> dist -> level / pan -> sends -> buses -> master) -> 24-bit stereo. */
/* registers: hal/fm1_audio.h */
#define HALF_WORDS (HALF_FRAMES * 2u)
#define DAC_TICKS 544u            /* TIMER4 ticks per I2S frame (24 MHz / 44,117.6 Hz) */
#define CPU_AVG (4096u / HALF_FRAMES)   /* halves the load meter averages: ~93 ms whatever the half */
#define OUT_SHIFT 7               /* Q15 -> 24-bit, -6 dBFS ceiling (M0f ran clean at -18 dBFS) */

static int32_t abuf[2u * HALF_WORDS] __attribute__((aligned(32)));

/* diagnostics, kept across resets and UBOOT entry: read with `fm1t memr` */
#define DBG_MAGIC 0x44424731u                       /* "DBG1" */
struct melodee_dbg {
    uint32_t magic, halves, max_us, nested, in_audio, late, timer_irqs, ui_frames;
    uint32_t last_us, cpu_q8, boots;
    uint32_t stage, page, home;           /* where the main loop is (breadcrumbs) */
    uint32_t prev_stage, prev_page, prev_home, prev_rst, prev_frames;   /* as found at boot */
} melodee_dbg __attribute__((section(".noinit")));
static volatile uint32_t audio_halves,audio_max_us;
static uint32_t audio_stats_base;                      /* (0.13.6) audio_halves at the Audio readout's last Reset */
static uint32_t audio_full_last_us,audio_full_max_us,audio_deadline_misses,audio_target_exceeded;
/* Written by the assembly wrapper, observed at the following interrupt. */
volatile uint32_t fm1_audio_irq_start_ticks,fm1_audio_irq_elapsed_ticks;
static uint32_t audio_irq_max_ticks,audio_timer5_max_ticks;
#define AUDIO_DEADLINE_TICKS (HALF_FRAMES*544u)
#define AUDIO_TARGET_TICKS (AUDIO_DEADLINE_TICKS*80u/100u)
static volatile uint32_t t5_nested_ticks;              /* TIMER4 ticks TIMER5 spent nested in this ISR (main.c) */
#ifndef OC_LATE_DIAG
#define OC_LATE_DIAG 0
#endif
#if OC_LATE_DIAG
/* (Release 2, round 3; measurement builds only) what a late half was made of: the gap between this interrupt's entry and the one before
 * (the wrapper's own timestamp, before any C), the render without and with the nested TIMER5, the gap after. Editor: AUDIO_STATS [flags, 9]. */
typedef struct { uint32_t gprev, gnext, pre, us, t5, total; } ld_ent_t;
uint32_t ld_gmin = 0xFFFFFFFFu, ld_gmax, ld_n, ld_late, ld_hist[24];
ld_ent_t ld_ring[8];
static uint32_t ld_prev, ld_gap, ld_pend;
uint32_t ld_head, ld_t5max, ld_t5big;      /* the nested TIMER5 ticks of one half: largest, and the halves above 200 us */
void ld_reset(void)
{
    uint32_t k;
    ld_gmin = 0xFFFFFFFFu; ld_gmax = ld_n = ld_late = 0; ld_head = 0; ld_pend = 0; ld_prev = 0; ld_t5max = ld_t5big = 0;
    for (k = 0; k < 24u; k++) ld_hist[k] = 0;
    for (k = 0; k < 8u; k++) ld_ring[k].gprev = ld_ring[k].gnext = ld_ring[k].pre = ld_ring[k].us = ld_ring[k].t5 = ld_ring[k].total = 0;
}
#endif
static uint32_t audio_cpu_rem;                         /* keep the fractional IIR step: no low-load bias */
#define SCOPE_N 512u
static int16_t scope_buf[SCOPE_N];
static uint32_t scope_w;

#if OC_HW_TEST
static void hwt_tone(int32_t *out, uint32_t n);        /* (Orange Cat 0.13.8) say state's tones (oc_hw_test.c), test builds only */
#endif
static void audio_block(int32_t *out, uint32_t n)       /* mix (mix.c), then Q15 -> 24 bit */
{
    uint32_t i;
    cs_blk_begin();                                     /* (0.14.2, OC_CORE_STATS builds) */
    mix_block(out, n);
#if OC_HW_TEST
    hwt_tone(out, n);
#endif
    AP_START(output_start);
#if MELODEE_USB_AUDIO
    /* USB capture copies the finished master or optional stems; computer playback follows capture.
     * TIMER5 serves the endpoints nested in this render (main.c): only this short copy goes without IRQs,
     * stream resets and alternate changes included, not the synth and mixer work */
    fm1_irq_off();
    if (usb.up && usb.config && !usb.suspended)
        ua_audio(out, track_capture_on ? track_capture : 0, n, song.master_q12);
    fm1_irq_on();
#endif
    if (mix_frz_after) mix_frz_after(n);                /* (Orange Cat 0.4.20) a freeze's take: its frames this block
                                                         * (card_freeze.c frz_after). (0.5.3: the drive test's WAVs at
                                                         * the DAC and its recorder are gone: card_play.c) */
    click_render(out, n);
    for (i = 0; i < n; i++) {
        if (i & 1u)
            scope_buf[scope_w++ & (SCOPE_N - 1u)] = (int16_t)out[2u * i];
        out[2u * i] *= 1 << OUT_SHIFT;
        out[2u * i + 1u] *= 1 << OUT_SHIFT;
#if defined(MELODEE_BENCH_SILENT) && MELODEE_BENCH_SILENT
        /* Bench builds silence only the physical output. Full engine/mixer work,
         * scope and USB capture still run; never use track mutes for timing. */
        out[2u * i] = out[2u * i + 1u] = 0;
#endif
    }
    AP_END(AP_OUTPUT,output_start);
    cs_blk_end();                                       /* (0.14.2, OC_CORE_STATS builds: the block's serial tail ends here) */
}

/* Overload: two halves in a row above 85 % (the render plus TIMER5 nested in it), fade one voice over the
 * next block, and one more each half while it lasts. Keep each part's
 * lowest POLY note and MONO / LEGATO / UNISON lead, as the shared budget does. */
static volatile uint8_t shed_req;
static uint8_t shed_over;                              /* bit k: the half k halves ago was over 85 % */
#define SHED_TICKS ((HALF_FRAMES * 1000000u / FS) * 85u / 100u * FM1_TICKS_PER_US)   /* 85 % of a half */
#define VC_ON_TICKS ((HALF_FRAMES * 1000000u / FS) * 80u / 100u * FM1_TICKS_PER_US)    /* (0.15.0) the cost caps on (voice.c voice_cost_half) */
#define VC_KEEP_TICKS ((HALF_FRAMES * 1000000u / FS) * 70u / 100u * FM1_TICKS_PER_US)  /* .. and kept */
static uint32_t shed_count;
#if MELODEE_AUDIO_BENCH
static uint32_t audio_bench_shed_requests;
#endif
static uint32_t shed_part[NPART];

/* end of a half: all = its ticks, TIMER5 nested in it included -> the time the DMA sees, in us (Release 2, round 4: it was the render
 * alone, the nested TIMER5 taken out, and a half could be late with that under the deadline by up to 400 us). The deadline sees both;
 * shed after 2 overloaded halves in a row (out of line: keeps the ISR's render loops as they were) */
static __attribute__((noinline)) uint32_t shed_check(uint32_t all)
{
    shed_over = (uint8_t)(shed_over << 1 | (all > SHED_TICKS));
    if ((shed_over & 3u) == 3u)
        shed_req = 1;
    return all / FM1_TICKS_PER_US;
}

static void shed_voice(void)
{
    uint32_t p, i;
    voice_t *best = 0;
    for (p = 0; p < NPART; p++)
        for (i = 0; i < NVOICE; i++) {
            voice_t *v = &trk[p].v[i];
            if (v->active && !v->gate && v->stage != 4u && (!best || v->env < best->env))
                best = v;
        }
    if (best) {
        voice_kill(best);
        shed_count++;
        shed_part[((uintptr_t)best - (uintptr_t)trk) / sizeof(track_t)]++;
        return;
    }
    for (p = 0; p < NPART; p++) {
        const track_t *t = &trk[p];
        uint32_t mode = trk_vmode(t), low = mode == V_POLY ? lowest_held(t) : 0u;
        for (i = 0; i < NVOICE; i++) {
            voice_t *v = &trk[p].v[i];
            if (v->active && v->gate && v->stage != 4u &&
                ((mode == V_POLY && i != low) || (mode != V_POLY && i > 0u))) {
                if (!best || v->age < best->age)
                    best = v;
            }
        }
    }
    if (best) {
        voice_kill(best);
        shed_count++;
        shed_part[((uintptr_t)best - (uintptr_t)trk) / sizeof(track_t)]++;
    }
}

void fm1_alnk0_irq(void)                       /* via isr_alnk0 (hal/fm1_isr.S) */
{
    uint8_t p;
    uint32_t t0;
    AP_START(half_start);
    if(fm1_audio_irq_elapsed_ticks>audio_irq_max_ticks)audio_irq_max_ticks=fm1_audio_irq_elapsed_ticks;
    melodee_dbg.in_audio = 1;                   /* first: TIMER5 nests from here on (main.c) */
    p = fm1_audio_pending();
#if MELODEE_AUDIO_PROFILE
    /* The wrapper publishes its duration after this C body returns. Consume
     * the preceding half once; resets discard the pending sample. */
    if(audio_profile_irq_pending)audio_profile_irq(fm1_audio_irq_elapsed_ticks);
    audio_profile_irq_pending=(p&FM1_AUDIO_HALF)!=0;
#endif
    t0 = fm1_ticks();
#if OC_LATE_DIAG
    if (p & FM1_AUDIO_HALF) {
        uint32_t st = fm1_audio_irq_start_ticks;
        ld_gap = ld_prev ? st - ld_prev : 0u;
        if (ld_prev) {
            uint32_t g = ld_gap / FM1_TICKS_PER_US, b = g < 2800u ? 0u : (g - 2800u) / 16u;
            if (ld_gap < ld_gmin) ld_gmin = ld_gap;
            if (ld_gap > ld_gmax) ld_gmax = ld_gap;
            ld_hist[b < 23u ? b : 23u]++; ld_n++;
            if (ld_pend) { ld_ring[(ld_head - 1u) & 7u].gnext = ld_gap; ld_pend = 0; }
        }
        ld_prev = st;
    }
#endif
    t5_nested_ticks = 0;
    fm1_audio_ack_aux(p);
    if (p & FM1_AUDIO_HALF) {
        uint32_t half = fm1_audio_free_half(), b, us;
        int32_t *o = &abuf[half * HALF_WORDS];
        if (shed_req) {
            shed_req = 0;
#if MELODEE_AUDIO_BENCH
            if(audio_bench_active())audio_bench_shed_requests++;
            else
#endif
            if (settings_safety)                        /* GLO > WEIGHTS 2 SAFETY OFF: overload cuts nothing */
                shed_voice();
        }
#if MELODEE_DUAL_CORE
        audio_worker_check();                   /* a CPU1 that misread or faulted: render alone from here */
#endif
        for (b = 0; b < HALF_FRAMES; b += CTL) {
            /* A fixed one-half lookback makes input available before its
             * block renders; four CTL blocks follow audio time, not CPU time.
             * MIDI-to-output latency is two halves (~5.8 ms), independent of
             * synth load. Queued later events wait for their own block. */
            midi_render_time = t0 - (HALF_FRAMES - b) * DAC_TICKS;
            midi_render_timed = 1;
#ifdef FM1_INPUT_LAT
            kb_out_tick = t0 + (HALF_FRAMES + b) * DAC_TICKS;   /* when this block plays (seq.c kb_lat) */
#endif
            audio_block(o + 2u * b, CTL);
        }
        jfx_bus_drain();                        /* (Release 2) the last block's buses joined: nothing is out when the main loop runs (it may write the flash),
                                                 * and the half's time below includes the wait */
        midi_render_timed = 0;
        fm1_audio_ack_half();
        audio_halves++;
#if OC_CORE_STATS
        cs_half_end(fm1_ticks() - t0);                  /* (0.14.2) the cores' half (core_stats.h) */
#endif
        {
            uint32_t all = fm1_ticks() - t0;
            us = shed_check(all);
            voice_cost_half(all > VC_ON_TICKS, all > VC_KEEP_TICKS);   /* (0.15.0) the cost caps */
#if OC_CORE_STATS
            cs_wv_all = all;                            /* (Round 34) for cs_wave_half below, with the half's late test */
#endif
        }
        if (us > audio_max_us)
            audio_max_us = us;
        {
            uint32_t load = song.cpu_q8 * (CPU_AVG - 1u) + (us * 256u) / (HALF_FRAMES * 1000000u / FS) + audio_cpu_rem;
            song.cpu_q8 = load / CPU_AVG;
            audio_cpu_rem = load % CPU_AVG;
        }
        {   int late = fm1_audio_free_half() != half;
            if (late)
                melodee_dbg.late++;                     /* the DMA moved on while we rendered */
#if OC_CORE_STATS
            cs_wave_half(cs_wv_all, cs_wv_all > VC_ON_TICKS, (uint32_t)late);   /* (Round 34) the half by its WAVE starts (core_stats.h) */
#endif
#if OC_LATE_DIAG
            if (t5_nested_ticks > ld_t5max) ld_t5max = t5_nested_ticks;
            if (t5_nested_ticks > 200u * FM1_TICKS_PER_US) ld_t5big++;
            if (late) {
                ld_ent_t *e = &ld_ring[ld_head & 7u];
                e->gprev = ld_gap; e->gnext = 0; e->pre = t0 - fm1_audio_irq_start_ticks; e->us = us; e->t5 = t5_nested_ticks; e->total = fm1_ticks() - t0;
                ld_head++; ld_pend = 1; ld_late++;
            }
#endif
            fx_ins_late_half(late, us);    /* (Release 2) the governor under the voice caps' third column: a half is late, or within 100 us of the deadline (the gate's margin) */
        }
        melodee_dbg.halves++;
        melodee_dbg.last_us = us;
        if (us > melodee_dbg.max_us)
            melodee_dbg.max_us = us;
        melodee_dbg.cpu_q8 = song.cpu_q8;
    }
    uint32_t complete=fm1_ticks()-t0;
    if(p&FM1_AUDIO_HALF){
        audio_full_last_us=(complete+FM1_TICKS_PER_US-1u)/FM1_TICKS_PER_US;
        if(audio_full_last_us>audio_full_max_us)audio_full_max_us=audio_full_last_us;
        audio_deadline_misses+=complete>AUDIO_DEADLINE_TICKS;
        audio_target_exceeded+=complete>AUDIO_TARGET_TICKS;
    }
    AP_END(AP_HALF,half_start);
    melodee_dbg.in_audio = 0;
}
extern void isr_alnk0(void);

static void audio_init(void)                   /* codec and ALNK0 bring-up (fm1_audio.h) */
{
    uint32_t i;
    for (i = 0; i < 2u * HALF_WORDS; i++)
        abuf[i] = 0;
    fm1_audio_init(abuf, HALF_WORDS, isr_alnk0, 3);
}
