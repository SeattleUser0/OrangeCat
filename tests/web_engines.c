/* SPDX-License-Identifier: GPL-3.0-only
 *
 * Orange Cat: what the unit shows for ONE engine, for the controls guide and the quick guide (web/app/tools/gen_controls.mjs). The firmware's own
 * UI with the engine's module registered (as the unit's loader does it), then the firmware's own answers: the EDIT sheets and their rows
 * (ui_sheets.c sh_make), each cell's label (params.c page_desc), HOME's four knobs, the factory presets with their browse categories.
 * One build per engine: -DDUMP_ENGINE=ENGI_<NAME>, with -DDUMP_UNIT linked to the module's host unit (tests/module_host_<name>_tu.c).
 * tests/web_engines.sh builds and runs them all into build/host/web/engines.json.
 */
#define UI_TEST_NO_MAIN 1
#include "ui_test.c"
#ifdef DUMP_UNIT
extern const fw_api_t *oc_host_fw;
extern const fw_mod_hdr_t OC_MODULE_HDR;
extern const engine_t *oc_host_module_engine(void);
#endif

static void js(const char *s)
{
    putchar('"');
    for (; s && *s; s++) {
        if (*s == '"' || *s == '\\') putchar('\\');
        if ((unsigned char)*s >= 32u) putchar(*s);
    }
    putchar('"');
}

int main(void)
{
    const engine_t *e;
    uint32_t i, k;
    host_tracks_init();
#ifdef DUMP_UNIT
    oc_host_fw = &FW_API;
    {   static fw_mod_hdr_t h;                      /* (static: the registry keeps the header) */
        h = OC_MODULE_HDR;
        if (eng_register(&h, oc_host_module_engine()) != EM_OK) { fprintf(stderr, "web_engines: engine %u not registered\n", (unsigned)DUMP_ENGINE); return 1; }
    }
#endif
    song.sel = 0;
    trk[0].engine = trk[0].eng_req = DUMP_ENGINE;
    trk[0].preset = 0;
    e = ENGINES[DUMP_ENGINE];
    printf("{\"num\":%u,\"name\":", (unsigned)DUMP_ENGINE); js(e->name);
    printf(",\"module\":%d,\"poly\":%u,\"pageTitle\":[", 
#ifdef DUMP_UNIT
           1,
#else
           0,
#endif
           (unsigned)e->poly);
    js(e->page_title[0]); putchar(','); js(e->page_title[1]);
    /* HOME's four knobs: the engine's table when the unit has one (a module's own, as its descriptor publishes it, or oc_knobs.c's), else
     * the engine's own (engine_t.knob) */
    printf("],\"knobs\":[");
    for (k = 0; k < 4u; k++) {
        const char *l = "";
        if (e->pages && e->pages->ui) l = e->pages->ui->kdef[k].label;
        else {                                          /* (ui.c stage_page: oc_knobs.c's table, a module's .knob panel entries, engine_t.knob) */
            int16_t *vp = 0;
            const param_desc_t *d;
            ui.home = 1;
            d = page_desc(stage_page(), k, &vp);
            if (d && d->label && !str_eq(d->label, "-")) l = d->label;
        }
        if (k) putchar(',');
        js(l);
    }
    /* the sheets, in the order EDIT turns them */
    printf("],\"sheets\":[");
    {   static sh_ctx_t c;
        sh_make(&c);
        for (k = 0; k < c.n; k++) {
            uint8_t pg[48];
            uint32_t at, r, rows;
            printf("%s\n {\"name\":", k ? "," : ""); js(c.s[k].name);
            printf(",\"link\":%d,\"rows\":[", c.s[k].op == SH_LINK);
            rows = c.s[k].op == SH_LINK ? 0u : sh_rows(&c, k, pg, sizeof pg, &at);
            for (r = 0; r < rows; r++) {
                const page_t *p = page_at(pg[r]);
                printf("%s\n  {\"title\":", r ? "," : ""); js(p->title);
                printf(",\"module\":%d,\"cells\":[", p->scope == SC_MOD);
                for (i = 0; i < 4u; i++) {
                    int16_t *vp = 0;
                    const param_desc_t *d = p->id[i] == 0xFFu ? 0 : page_desc(p, i, &vp);
                    if (i) putchar(',');
                    if (!d || !d->label || !d->label[0] || str_eq(d->label, "-")) { printf("null"); continue; }
                    printf("{\"label\":"); js(d->label);
                    printf(",\"min\":%d,\"max\":%d,\"fmt\":%d,\"names\":[", d->min, d->max, d->fmt);
                    if (d->fmt == F_ENUM && d->names)
                        for (int32_t v = d->min; v <= d->max; v++) { if (v > d->min) putchar(','); js(d->names[v]); }
                    printf("]}");
                }
                printf("]}");
            }
            printf("]}");
        }
    }
    printf("],\"presets\":[");
    for (i = 0; i < e->npresets; i++) {
        const preset_t *p = eng_preset(e, i);
        printf("%s\n {\"name\":", i ? "," : ""); js(p->name);
        printf(",\"cat\":%u}", (unsigned)preset_cat(DUMP_ENGINE, i));   /* browse.c's own: its table, a module's byte, the engine's default */
    }
    printf("]}\n");
    return 0;
}
