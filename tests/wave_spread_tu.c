/* SPDX-License-Identifier: GPL-3.0-only
 * Copyright 2026 Jeremiah Conner.
 *
 * Orange Cat (Round 34): the WAVE module's unit for tests/wave_spread_test.c: tests/module_host_wave_tu.c with WV_HOST_TAP (each voice's block handed to the
 * test after its kernel ran) and the start-build limit a variable (wv_host_builds; the module's own is the constant WV_BUILDS 12).
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
struct track;
extern void wv_tap(const struct track *t, uint32_t vi, const int32_t *pre, const int32_t *out, const int32_t *right, uint32_t n, const void *m);
#define WV_HOST_TAP(t, vi, pre, out, right, n, m) wv_tap((t), (vi), (pre), (out), (right), (n), (m))
uint32_t wv_host_builds = 12u;
#include "module_host_wave_tu.c"
