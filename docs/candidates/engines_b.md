# Session B: more engines and better presets (engines-b)

**Version:** 0.1, November 21, 2026. Session B (engines and sounds), host work only: nothing flashed, no hardware. Branch `engines-b` from linux-hw
52e16b13 (worktree `~/oc-engines-b`); the presets on `engines-b-presets` (worktree `~/oc-engines-b2`), to be put on engines-b after its suite.
The WAVE study is its own branch and page: `wave-study`, docs/candidates/wave.md.

## 1. Shrub: the licence, and what it is used for

Shrub (shrub.audio, Steve Duda's free Serum-style firmware for the FM-1, Xfer Inc.) says on its pages and in its guide: "SHRUB is copyright 2026 Xfer
Inc. All rights reserved." It is free to use, but no source is published (no repository, no licence file) and no open licence is named. **So it is
not open source and not GPL-3.0-compatible: it is used only as a reference for what runs on this chip, from its public guide and the press about
it. No code, no wavetable and no preset data of it is used or read.** What its guide says it does on the FM-1 (the bar the owner points to): up to 8
notes from a 16-voice pool, unison up to 8 an oscillator, 2048-sample frames thinned to at most 64 a table, 64 built-in tables and 3 x 16 user
tables, 76 filter types in ONE filter shared by all notes (paraphonic), ENV 1 per note and ENV 2-3 shared, 4 shared LFOs, 2 chaos sources, a
16-slot matrix, 4 macros, 7 effect slots, a voice taken when the CPU will not fit a note. docs/candidates/wave.md section 1 reads those trade-offs.

## 2. The eight October candidates on today's linux-hw

Brought up from op1r-candidates (October 26) as files, not commits (that branch also holds the hub's twenty and the retired engines, which this round
does not take): op1r's aether, brassophone, mixtur, arc (proposed 27..30) and X0X's TB-303 (47, the hub's number). fmbell, supersaw and dddd (24..26)
were on linux-hw already. Every one builds for the device as a module (no .data or .bss, interface identifier unchanged) and on the host, and **every
preset renders the October golden line bit for bit** on today's voice path. Proposed numbers stay behind `OC_CANDIDATES` (a measurement build: never a
release); the candidates' table is 48 long for the 303 (32..46 unassigned, silent slots) and the one engine mask (`eng_hs.refused`) is 64 bits.

**The numbers.** Image: the module at start 0 with its header page (tools/engine_gate.py). Host: the candidates' harness (tests/module_host_cand_test.c,
`CAND_BENCH=1`: the whole voice path, four voices of a chord or what the preset's voice mode keeps, least of 9 runs of 2 s, the idle mix subtracted),
ns a voice-sample. **Unit**: measured where hw/LOG.md has it (Flash 28: fmbell, supersaw, dddd); else an estimate, host ns x 6.3 to 8 (the ratio of the
engines the unit has measured through this harness: SEM 6.3 to 7.3, FMBELL 6.8, SUPERSAW 8.0; HADES is 3.3 to 3.6 and dddd's part 10, so the full spread
is 3.3 to 11): us a voice per 128-frame half buffer (2,901 us). MACRO's unit is 92 us.

| Engine | What it is | Image | State / track | Hot set | Loop cost (its render) | Host ns | Unit us a voice | Units proposed |
|---|---|---|---|---|---|---|---|---|
| X0X303 (47) | Open303's path as X0X runs it: the TeeBeeFilter, accent, slide, 2x oversampled, float; one voice | 12,260 B, 3 sectors | 760 B | none | bass303_render 5,442 (8 divides) | 116 to 196 (mono) | **380 to 1,500** (estimate; X0X runs it on the FM-1 as its groovebox's bass) | the part's cost; one voice: 4 to 8 |
| SUPERSAW (25) | two detuned saws morphing to a pulse, a sine sub, drive, low-pass | 2,460 B, 1 sector | 2,332 B | none | ss_render 71 + the glue's copy-out | 14.6 to 15.7 | **125 (measured)** | 2 (holds) |
| BRASS (28) | a sine through an envelope-driven phase warp, envelope bend, a vibrato that fades in | 15,404 B, 4 sectors | 2,332 B | **12,548 B** (its warp table at every fourth column and op1r's sine) | brass_render 141 | 25.4 to 26.9 | 160 to 215 | 2 |
| MIXTUR (29) | four phase-locked dividers (undertones 1..24), two resonant formant band-passes | 4,392 B, 2 sectors | 2,356 B | none | mx_render 440 | 16.4 to 16.7 | 105 to 135 | 2 |
| FMBELL (24) | two-operator FM, index decay, feedback | 1,620 B, 1 | 2,332 B | none | fm_render 47 | 14.5 to 14.9 | **100 (measured)** | 2 |
| DDDD (26) | a paraphonic noise wall: one per part, the lowest voice renders it | 4,288 B, 2 | **10,780 B** | none | dd_render 380 | 14 to 28 (the part's / 4) | **620 the part (measured)** | the part's cost (4 a track: FW_MOD_COST_PART) |
| ARC (30) | two coupled Van der Pol oscillators, hiss, strike, carbon | 11,212 B, 3 | 4,396 B | none | arc_render 1,461 | 26.0 to 27.7 | 165 to 220 | 3 |
| AETHER (27) | the tilt theremin: a sine with even harmonics and a drive; the accelerometer is a TILT control | 2,696 B, 1 | 2,748 B | none | ae_render 100 | 15.1 (poly) | 95 to 120 | 2 |

Sizes are this round's (the four built in section 4 carry a descriptor and presets: SUPERSAW 1,672 -> 2,460, MIXTUR 3,668 -> 4,392, BRASS 14,648 -> 15,404,
X0X303 11,920 -> 12,260 B). The hot-set rule (ADDING_AN_ENGINE.md 4, the Prophet lesson): only BRASS reads tables per sample (its warp table and
op1r's sine, both too large or too collision-prone for flash), and its sample loop reads the copies' addresses from stack spills: the compiler hoists the
three-load chain out of the loop (read in the disassembly), so it already reads them once a block. No change was needed. The rest read only the
firmware's base hot set (SINE, TANH_Q15) or nothing.

## 3. The ranking: what each adds, and what it costs

Against what Orange Cat already has (MACRO's 25 Plaits models, SHAPES' Braids shapes, the Prophet's 200 programs, WHEEL's organ, DRUM-X's kits):

1. **X0X303: adds the most.** No engine here does a 303: MACRO's VA and VCF models make a bass, not the accent, the slide and the squelch of Open303's
   filter and envelopes. Costs the most: by far the heaviest loop of all (5,442, five times the Prophet's), float, one voice, 3 sectors; a one- or
   two-track engine until the unit says otherwise. (October's other 303, Clipper's ACID (33), is about a third of its cost and takes voice.c's pitch and
   cutoff modulation; it is not in this list. If the unit shows X0X303 too heavy, ACID is the fallback.)
2. **SUPERSAW: much for little.** The trance and hoover saw stack with a morph to pulse, a sub and drive; MACRO's SWARM and SHAPES' SAW SWARM are
   near but not this sound. 1 sector, 125 us a voice measured, never late at four tracks (Flash 28).
3. **BRASS: a sound nothing here has.** An expressive brass lead and section from a phase-warped sine, the envelope opening the timbre and bending the
   pitch, a vibrato that comes in on the held note. The cost is the 12.5 KB hot set in the arena (once, while registered) and 4 sectors.
4. **MIXTUR: unique and cheap.** Subharmonic undertones locked to one phase (the Trautonium's and the Subharmonicon's idea) through two formant
   band-passes: organ-like and vocal chords below the key. 2 sectors, light, every sample equal to op1r's render.
5. FMBELL: the lightest, but MACRO's FM model (in the default pick) and its DX models (the larger pick) cover two-operator FM bells and keys.
6. DDDD: a texture engine only (a drone wall), 10.8 KB a track and 620 us a part.
7. ARC: unusual reeds and beating tones, but the second-heaviest loop (1,461) for a narrow sound.
8. AETHER: without the OP-1's accelerometer it is a sine lead with a TILT knob: the least it can be.

**Built first: X0X303, SUPERSAW, BRASS, MIXTUR** (section 4). The other four stay as brought up: modules a measurement build can install, with their
October presets.

## 4. What was built for the top four

- **Pages and four macro knobs** (fw_pages_t version 3, `tools/module/cand_pages.h`, one descriptor for a P_E-backed candidate): the panel is the engine's
  own edit[] (no copy), a pid table onto P_E0..P_E7, rows mirroring EDIT 1 and EDIT 2, and fw_ui_t with four macro knobs (kind 2), no picture yet.
  **What the unit shows:** params.c shows a module's own rows only for the engines of `MODPAGE_ENG` (SHAPES, the Prophet) and reads them from a native
  block; these engines have none, so the unit keeps showing them on its EDIT 1 and EDIT 2 pages, named by engine_t, and the rows are the same pages as
  data. The knobs are live: the loader's registry (oc_modui.c) resolves them at registration, and HOME uses them when MENU > HOME PAGE PICTURE is on.
- **The knobs** (targets only the engine's own P_E values, as the registry requires; a knob never switches a wave or a divider):

  | Engine | K1 | K2 | K3 | K4 |
  |---|---|---|---|---|
  | SUPERSAW | WIDTH (detune, sub a little down) | MRPH (saw to pulse) | SUB | DRIVE (and a little sub) |
  | MIXTUR | VOWEL (F1 down, F2 up) | BRITE (F2, F1 a little) | RES | SIZE (F1 and F2 together) |
  | BRASS | BRITE (the warp's start) | SWEEP (how far the envelope opens it) | VIB (depth, rate a little) | BLARE (start and sweep: a harder blow) |
  | X0X303 | CUT | RES | ENV (depth and decay) | ACID (drive, accent, a little resonance) |

  The four-knob audit (tests/knob_audit.py's distance: 24 log bands, mean absolute dB change at either end, >= 1.5 audible) on every preset of the four:
  every knob clear or audible on every preset but four cells: BRASS VIB on BRASS, BRASS STAB and TUBA (vibrato is pitch motion, which the band distance
  hears poorly; listen) and BRASS BRITE on BLARE (that preset's full sweep dominates its start).
- **Level** (section 6): a LEVL control on P_E7 for the three op1r modules (op1_glue.h `OP1G_LEVEL_SLOT`: (v / 64)^3, exact at 64, a soft knee above
  unity), a gain of 6 for X0X303.
- **Room** (tail build, as WHEEL's re-cut): SUPERSAW 1 sector, MIXTUR 2, X0X303 3, BRASS 4, any start of the area that holds them.
- **Tests**: module_host_cand_test checks each descriptor in the device's layout through the loader's own fw_pages_check_ex and fw_ui_check, publishes
  the knobs through modui_publish and checks every target resolves to its own P_E slot; tests/cand_image_pages_test.c runs the same checks on the
  linked images in build/module; a test job of their own (module_host_candidates_b). Golden lines regenerated for the four (deliberately: the levels
  and the new presets).

**The module area is full.** Release 3's default set (SHAPES 6, the 9-sector model pick, WHEEL 1, DUB TAPE 3 in the tail, the FX layer 2) fills all
21 sectors (FLASH_MAP_R3.md 10.10). So any of these needs the owner to give room on the installer page: all four take 10 sectors; SUPERSAW, MIXTUR and
X0X303 together 6, which is exactly SHAPES' room, or the model pick cut from 9 sectors.

## 5. On the unit (for Session A: nothing run here)

The unit rows are blank for the five new ones. `tools/hw/fm1hw.py table --set op1r` knows FMBELL, SUPERSAW and DDDD only; the others need rows in its
sets (tools/hw is Session A's). Per preset, one track, then 1 to 4 tracks of the heaviest: X0X303 SQUELCH (expected the heaviest of all: watch late
renders from one track), BRASS BRASS SECTION (four voices), MIXTUR MIX ORGAN, SUPERSAW SAW PAD (measured before at 2,323 us at four tracks, 0 late).
An OC_CANDIDATES build: `tools/hw/ci_step.py build --switch OC_CANDIDATES=1`.

## 6. Presets: starter sets, by render analysis

**The method.** Every preset of every engine that ships (MACRO, SHAPES, the Prophet, WHEEL, DRUM-X) and of the four modules was rendered on the host
through the firmware's whole voice and mix path with a phrase for its role (a bass line of eighths, a legato lead line, a held pad of two chords, chord
stabs for keys, a sixteenth arpeggio for plucks, a drum pattern; the role from browse.c's category letters), and measured: level (RMS over the active
frames), peak, clipping, DC, spectral centroid, the share below 150 Hz, attack and decay of the first note, sustain. The scratch tools are in
`~/OrangeCat-work/old/aud/` (preset_audition.c, aud_analyse.py, design.py, knobs.py). **The level targets** are the shipping engines' own medians by role
(dBFS RMS): bass -12, lead -13.5, pad -14.5, keys -16.5, pluck -15.5, texture -15, drum -13.5.

**What the analysis found.** The shipping engines sit about -15 dBFS; **the four candidates sat 6 to 20 dB under them** (X0X303 -34, MIXTUR -30, BRASS
-29, SUPERSAW's mono lead and bass -21, -22): not finished-sounding beside the others. Hence LEVL and the 303's gain. Within the shipping engines the
outliers are MACRO LOW STRING (-25.2 dB) and HI-HAT (-25.3), SNARE (-20.2), CHORD STAB (-22.0), FOLD PLUCK (-20.5); the Prophet's quietest program is at
-32.4. No preset of any engine clips.

**Auditions: `~/OrangeCat-work/audition/engines-b-2026-11-21/`** (host renders, 16-bit stereo WAV): `modules/` the four modules' presets as they now are,
`shipping/` the shipping engines' starter picks, `proposals/` new presets proposed for shipping engines (not in the code: for the owner's ears first).

### The four modules (in the code, levelled)

| Engine | Bass | Lead | Pad | Keys | Pluck | Texture |
|---|---|---|---|---|---|---|
| SUPERSAW | DRIVE BAS, SUB BASS (new) | SQR LEAD, TRANCE LEAD (new) | SUPERSAW, SAW PAD | SAW KEYS (new) | SAW PLUCK (new; -21 dB: a single voice, quieter than the role) | HOOVER (new) |
| MIXTUR | (does not fit: the formant band-passes take the lows) | MIX LEAD (new) | VOWEL O, MIX ORGAN (new) | MIXTUR, SUBHARM (both decay: keys) | (does not fit: too thin at a pluck's length) | DRONE CHOIR (new); BIRDS kept but quiet (-30 dB chirps) |
| BRASS | TUBA (new) | BRASS, MUTED, BLARE, HORN LD (-16 to -18 dB: one voice swells to the soft knee) | BRASS SECTION (new), SOFT HORN (new) | BRASS STAB (new) | (does not fit) | - |
| X0X303 | 303, SQUELCH, SQR ACID, RAT 303, DEEP 303 (new) (-18 to -21 dB: a 303's crest; louder clips its accents) | (dropped: a 303 lead sat 10 dB under) | - | - | 303 PLUCK (new) | (dropped: as the lead) |

### The shipping engines (picked, not changed)

| Engine | Bass | Lead | Pad | Keys | Pluck | Texture | Percussion |
|---|---|---|---|---|---|---|---|
| MACRO (the default pick; VA plays with no module) | VA BASS | VA SYNC LEAD | SWARM PAD, CHORD MINOR | **gap**: CHORD STAB is the only one in the default pick (-22 dB); proposals FM KEYS, FM EPIANO | PLUCKED STRING, HARP | NOISE SWEEP, GRAIN SWEEP | KICK 909, SNARE, HI-HAT (the last two quiet) |
| SHAPES | SUB BASS | SYNC LEAD | TRIPLE SAW PAD | FM KEYS | PLUCK | FOF CHOIR | KICK, SNARE |
| PROPHET | Fat Poly Bass, Tight Bass | Synchrotrill | Vocal Pad, Cars Strings | Vintage Wurly | Sticky Plucks | End Credits | Timpanally |
| WHEEL | **gap**: proposal ORGAN BASS | ROCK DRIVE | FULL ORGAN, GOSPEL | JAZZ PERC | - | SOFT FLUTE | - |
| DRUM-X | | | | | | | 909 CLUB, 808 BOOM, TECHNO RAW, BREAKS, DUB ROOTS, ACOUSTIC |

MACRO's MODAL presets (MALLET, GLASS BELL) are left out on purpose: one MODAL track alone is late half the time (ADDING_AN_ENGINE.md 3). MACRO's keys
with the larger pick: DX EPIANO, PD KEYS. The Prophet's names are Sequential's factory names; "named plainly" would mean labels such as PROPHET BASS,
for the owner to decide (a name change is a preset change).

### Proposed for the shipping engines (not in the code; values for whoever adds them after the owner listens)

| Engine | Name | Values {E0..E7}, {A D S R}, mono | Level |
|---|---|---|---|
| MACRO | FM KEYS | {2, 90, 60, 30, 0, 0, 80, 30}, {0, 58, 20, 30}, poly (FM BELL with a keys envelope) | -16.6 dB |
| MACRO | FM EPIANO | {2, 24, 40, 40, 0, 0, 60, 20}, {0, 60, 25, 40}, poly (warmer) | -15.3 dB |
| WHEEL | ORGAN BASS | {1, 8, -4, -8, 0, 40, 20, 0}, {0, 64, 127, 20}, mono (the sub drawbars, no top, no rotor) | -13.7 dB, 93 % below 150 Hz |

## 7. For Session A

- **What merges:** engines-b (after its full SAN=1 suite, section 8) and engines-b-presets on it. Everything new is behind `OC_CANDIDATES` or is a
  module that only a measurement build registers; the shipping build's engine table, NENGINES 20 and the interface identifiers (tools/gen_fw_api_id.py: FW_API_ID 0xCAF53177 and the four ABI ids, compared with linux-hw 52e16b13: identical) do not move.
  The only change a shipping build compiles is the 64-bit `eng_hs.refused` (a wider mask: the same bits below 32).
(**Superseded by section 10 and 12:** with `OC_ENGINE_MODS`, on in tools/orangecat_engines.sh since the owner's picks, a shipping build's table is 30 long;
the interface identifiers still do not move.)
- **Ready for Session A: yes for review and a measurement build; no for a release** (proposed numbers, no unit rows yet).
- **Decisions in this round one might decide otherwise:** the TB-303 kept the hub's 47 (NENGINES 48 in a candidates build) instead of a number in
  23..31; LEVL took P_E7, the slot no op1r plugin reads; the 303's level is a constant, its eight slots all X0X's pots; the descriptors' rows are data the
  unit does not show (EDIT 1 and 2 show the same controls); no pictures yet.

## 8. For Session A: the branches, and the four modules as installer choices (the orchestrator's request, November 21)

**Branches** (on origin once the full SAN=1 suite of engines-b has passed):
- `engines-b` (from linux-hw 52e16b13): the five candidates brought up, the descriptors and four knobs of the top four, their tail re-cut, the tests.
- `engines-b-presets` (on engines-b, a fast-forward): LEVL and the 303's gain, the presets, this page. The MACRO and WHEEL proposals of section 6 are
  **not** in it: they wait for the owner's picks from the auditions.
- `wave-study` (separate, from linux-hw 52e16b13): docs/candidates/wave.md and its measurement prototype; no engine. Its section 9 holds six questions
  for the owner.

**The four modules as installer choices, unticked by default: X0X303, SUPERSAW, MIXTUR, BRASS.** (Written before the owner asked for it; **built since on
engines-b-presets: section 10**, which answers the three points below.) What that takes:
1. **A firmware that registers them.** Their numbers (25, 28, 29, 47) are proposals behind `OC_CANDIDATES`; a shipping build (NENGINES 20) refuses
   them, and refuses a project that stored one. Offering them on the page means committing their numbers (NENGINES 48 with 30..46 retired slots, or
   renumbering the four into 20..23 before any is committed: 20 is a preset namespace, so 21..24 with SEM/HADES/RHODES' proposals moved) and accepting
   that engines past 15 hold no user preset or favorite (upreset.c, favorites.c), as ENGINE_CANDIDATES.md "Engine numbers" says.
2. **The site carrying their .ocm**: workflow rev 22 leaves op1r's .ocm out of the Nightly and the site; the four would be put back in.
3. **An "optional" flag for engine modules**: web/make_site.py has one for effect modules only (`FX_OPTIONAL`, `e["optional"]`, the reverb modes'
   box); engine module entries are bare URLs. The same flag on these four entries, and the page's room meter counting them only when ticked.
Room, once ticked (section 4): all four 10 sectors; the default set already fills 21 of 21, so the page will say what to leave out (SHAPES' 6 sectors
hold SUPERSAW 1 + MIXTUR 2 + X0X303 3).

## 9. The owner's audition, applied (November 21)

**The four modules, in his order** (bass, lead, keys, pad, pluck, texture; the maybes after; the cuts removed). Unreleased modules, so their indices
moved freely; golden lines regenerated.

| Engine | Presets (0 ..) | Maybes (after) | Cut |
|---|---|---|---|
| X0X303 | 303, DEEP 303, RAT 303, 303 PLUCK | SQR ACID | SQUELCH |
| SUPERSAW | DRIVE BAS, SUB BASS, SQR LEAD, SUPERSAW, SAW PLUCK, HOOVER | TRANCE LEAD, SAW KEYS, SAW PAD | - |
| MIXTUR | MIXTUR, MIX ORGAN, VOWEL O, DRONE CHOIR, BIRDS | MIX LEAD, SUBHARM | - |
| BRASS | TUBA, HORN LD, BRASS STAB, BRASS SECTION, SOFT HORN | BRASS, MUTED, BLARE | - |

**MACRO and WHEEL, factory presets added** (appended: shipping engines, no index moves), each rendering byte for byte the file the owner heard:
MACRO 47 FM EPIANO, 48 FM EPIANO 2, 49 FM KEYS A, 50 FM KEYS B, 51 FM KEYS C (the FM model: the default pick; browse.c category K; five golden lines added,
regress 435 renders unchanged and no health failure; the four-knob audit clear on all five, >= 4 dB); WHEEL 5 ORGAN BASS (the module and the reference
build's built-in WHEEL render it alike; its test counts six). JAZZ PERC and ROCK DRIVE were WHEEL's already. PERC BASS (a proposal) cut.

## 10. The four as installer modules, unticked (November 21)

- **Firmware**: `OC_ENGINE_MODS` (core.h; on in tools/orangecat_engines.sh): a shipping build's engine table is 30 long, 20..29 retired slots but X0X303
  (23), SUPERSAW (25), BRASS (28) and MIXTUR (29), each offered only while its module is registered. **X0X303 moved from 47 to 23** (the Rhodes proposal's
  slot; the Rhodes, never registrable, to 47) so the table grows by 10 entries, not 28 (about 90 B of RAM). A project holding one is saved
  (proj_candidate_tracks). Limits as any engine past 15: no user preset slot, no favorite (upreset.c, favorites.c). An older firmware refuses a project
  that holds one (an engine past its table).
- **The site**: web/make_site.py `ENGINE_OPTIONAL` lists the four `{url, kind: 0, engine, name, sectors, optional: true}`. Workflow rev 30 builds the
  three new modules and puts the four in the Nightly; the Standard site leaves them out until a release takes them (as each effect module so far).
- **The page**: one box an engine, unticked by default (`eng-opt-<n>`); a ticked one is counted by the room meter, the placement and Install (after the
  stage's engine module); when the ticked set does not fit, the give-way question offers the ticked engines beside the ticked effect modules, and the
  meter names the one chosen. web/fm1place.js carries the four's geometry, proved against the C planner (web/test_place.mjs, now drawing and planning
  the four: 349,008 plans without the tail and 362,868 with it, 0 disagree). web/test_installer_page.mjs d2b: unticked by default, not installed; ticked,
  installed after the stage's module. **Not tested on the page:** the give-way question with an engine ticked (the page test has no models master for it).
- **Room**: Release 3's default set fills 21 of 21 sectors, so ticking any of the four asks what gives way: X0X303 3, SUPERSAW 1, BRASS 4, MIXTUR 2.

## 11. The second audition (`~/OrangeCat-work/audition/engines-b-2026-11-21-round2/`, values in its values.tsv)

**The nine maybes, what made each weaker than its kept neighbours, and the rework** (levels by the render analysis; the original values stay in the
code until the owner chooses):

| Maybe | Weaker because (the render analysis, the knob audit) | Rework |
|---|---|---|
| X0X303 SQR ACID | the darkest of the 303s (centroid 193 Hz, 303's 267) and peaks 4 dB under theirs: hollow beside 303 and DEEP 303 | CUT 100, RES 105, ENV 110: centroid 281 Hz, -20.3 dB |
| SUPERSAW SAW PAD | almost SUPERSAW itself (398 / 377 Hz, both -14.6 dB): only its slow swell differs; all four knobs under 3 dB | DTUN 127, MRPH 30, no sub or drive, slower: wider and brighter than SUPERSAW; knobs clear |
| SUPERSAW TRANCE LEAD | sound as measured, a thin mono stack (detune 60) beside SQR LEAD: character, not a fault | DTUN 95, MRPH 15, DRIV 70, no sub |
| SUPERSAW SAW KEYS | 1 dB under the keys' level, dark for keys (493 Hz), WIDTH and DRIVE weak | brighter and driven (MRPH 45, DRIV 45), LEVL 100: -18.4 dB (a chord meets the soft knee) |
| MIXTUR SUBHARM | a second MIXTUR: the same role, envelope and level (-19.1 / -19.4 dB) | a slow pad (A 40, S 110, more Q): -14.9 dB |
| MIXTUR MIX LEAD | static (its level holds flat, +0.1 dB) and resonant-bright (1,161 Hz) | less Q (35), lower formants, a third undertone for body: 785 Hz |
| BRASS BRASS, MUTED, BLARE | poly leads that swell 490 to 505 ms on every note, sluggish on a line beside HORN LD (5 ms); on BLARE, BRITE does nothing (0.6 dB) | MONO, attack 0 (BLARE 14), BLARE's start and sweep lowered: BRITE now clear (5.3 dB). **SWEEP stays weak on all mono brass leads** (BLARE 0.6): the sweep follows the envelope, which a legato line does not retrigger; detached notes move it |

**The next batch, levelled** (FMBELL, DDDD and ARC gained LEVL on P_E7, their renders at 64 unchanged; AETHER has no free control, P_E7 is its TILT):

| Engine | Existing presets | Proposed (new) | Notes |
|---|---|---|---|
| FMBELL | FM BELL, GLASS (plucks: bells that ring), E PIANO (keys), FM BASS (bass, -15.5 dB: one voice) | FM LEAD, FM PAD, FM NOISE | - |
| DDDD | WALL, CRACKLE, SCREAM, STUTTER (textures; STUTTER -20.5 dB: its gating) | none kept | METAL HIT (a pluck from the wall: -24 dB, gone in 10 ms) and LOW DRONE (not low: 7 kHz) dropped: a wall is texture |
| ARC | ARC, BEATING (pads), REED (lead), SCREAM (texture) | ARC BASS, ARC KEYS | - |
| AETHER | AETHER, THEREMIN (leads), REEDY (pad), SIREN (texture) | none | the leads and SIREN 4 to 7 dB under (peaks near -18 dBFS): a level for them needs a module gain REEDY cannot take, or a control in place of one of op1r's |

## 12. Listed for Session A (November 22)

**Branches on origin:** `engines-b` and `engines-b-presets`, both at 00072d9b (engines-b-presets is a fast-forward of engines-b; this page's last
commit is on engines-b-presets only). `wave-study` (docs/candidates/wave.md) is on origin too. **Full SAN=1 suite through tools/suite_lock.sh, CI's
test-step environment, at 00072d9b: ALL HOST TESTS PASSED in 15,883 s.**

**The first suite at the presets head failed (nine jobs); fixed at 00072d9b.** All nine came from `OC_ENGINE_MODS` raising NENGINES to 30:
- **A firmware bug:** NENG_SHOWN was counted from NENGINES, so the browser's list held 23 entries for an ENGINE_ORDER of 13, the rest padded with engine 0
  (ANALOG, retired). It counts from NENGINES_SHIPPED now, and engines.c asserts it is ENGINE_ORDER's length in every build.
- **A display bug:** G_ENGSEL's names ended at 19, so a track on 23..29 read as PROPHET (the value clamped). N_ENGNAME has a name for every slot now ("-"
  for the module slots without their module, as WHEEL's 7), asserted. The editor's SET already took any engine below NENGINES.
- **Stale tests and generated files:** the 20-engine assertions (fw_api, engine table, retirement), the Rhodes' 23 (47 now), WHEEL's quoted image (2,956 B
  with ORGAN BASS); the editor's mock (30 engines, the five FM keys presets), MODULE_SLOTS and web/app/lib/modules.js (the four), gen_fw_tables.mjs (it
  dropped the four's geometry rows: it keeps them when tools/orangecat_engines.sh turns OC_ENGINE_MODS on); layout.js, fw_tables.js, editor_proto.js and
  docs/orangecat/CONTROLS.md regenerated.

**What Session A should know before merging:**
- A shipping build now has a 30-entry engine table (about 90 B of RAM) and G_ENGSEL spans 0..29; the editor protocol's INFO says 30 engines. FW_API_ID
  0xCAF53177 and the ABI ids are unchanged.
- The four take module slots 23, 25, 28 and 29 (X0X303, SUPERSAW, BRASS, MIXTUR). The installer page offers them as boxes, **unticked by default**, and the room meter
  names what gives way (Release 3's set fills 21 of 21 sectors: X0X303 3, SUPERSAW 1, BRASS 4, MIXTUR 2). Workflow rev 30 puts their .ocm in the Nightly.
- Presets per the owner's audition (section 9): MACRO 47..51 (FM EPIANO, FM EPIANO 2, FM KEYS A/B/C) and WHEEL ORGAN BASS are factory presets.
- **Not run here (Session A's, on the unit):** each of the four registered and played, the installer's give-way question with an engine ticked, the
  unit's cost rows (section 5).
- **Ready for Session A: yes** (review, merge, unit timing); a release waits for the unit rows.


## 13. The owner's second audition, applied, and round 3 (November 23)

**In the code (commit 5507b066), in his order:** bass, lead, keys, pad, pluck, texture, then the maybes. The values are the audition's
(`~/OrangeCat-work/audition/engines-b-2026-11-21-round2/values.tsv`), and each of those presets renders byte for byte the file he heard (28 of 28, compared from the
preset index with no overrides). The golden lines moved only for presets whose values changed.

| Engine | Presets (0 ..) | Maybes (after) | Cut |
|---|---|---|---|
| X0X303 | 303, DEEP 303, RAT 303, SQR ACID (rework), 303 PLUCK | - | - |
| SUPERSAW | DRIVE BAS, SUB BASS, SQR LEAD, TRANCE LEAD (rework), SAW KEYS (rework), SUPERSAW, SAW PAD (rework), SAW PLUCK, HOOVER | - | - |
| MIXTUR | MIX LEAD (rework), MIXTUR, MIX ORGAN, VOWEL O, SUBHARM (rework), DRONE CHOIR, BIRDS | - | - |
| BRASS | TUBA, HORN LD, BRASS (rework: MONO, attack 0), BRASS STAB, BRASS SECTION, SOFT HORN | - | MUTED, BLARE |
| FMBELL | FM BASS, E PIANO, FM PAD (new), FM BELL, GLASS, FM NOISE (new) | FM LEAD | - |
| ARC | ARC BASS (new), REED, ARC KEYS (new), ARC, BEATING, SCREAM | - | - |
| AETHER | THEREMIN, REEDY | AETHER, SIREN | - |
| DDDD | WALL, CRACKLE, SCREAM, STUTTER | - | - |

Every round-2 sound was marked: none is left unmarked. The four kept next-batch engines' existing presets carry their audition levels (LEVL).

**Sizes after** (tools/build.py --module): X0X303 12,232 B of its 3 sectors (56 B left), SUPERSAW 2,428 B (1 sector), BRASS 15,316 B (4), MIXTUR 4,356 B
(2): the same sectors as before, so section 10's room numbers stand. The candidates: FMBELL 2,044 B, ARC 11,600 B, AETHER 3,208 B (with LEVL, below), DDDD
4,624 B.

**AETHER: LEVL in place of VOL (commit e4ca5b07).** AETHER had no level control, so its leads sat 4 to 7 dB under the role. P_E7 is the stand-in's TILT,
and op1r's VOL (the volume tilt, P_E3) does nothing here because the stand-in's X is 0. P_E3 is now the glue's LEVL; op1_glue.h reads the slot the module
names (OP1G_LEVEL_SLOT: 7 for the others, 3 for AETHER). The four presets hold 64 there and render byte for byte as before.

**Round 3** (`~/OrangeCat-work/audition/round3-2026-11-23/`, stereo, with its README): FM LEAD, AETHER and SIREN reworked once, beside WAVE's four (wave_engine.md 5).
The code keeps the values he heard until he picks. FM LEAD: feedback 46 (from 50) and index 80 (from 70), so less buzz (782 Hz, from 2,582) but still bright.
AETHER: timbre 120 and LEVL 82, apart from THEREMIN (which it rendered almost exactly like) and at the leads' level. **SIREN is a fixed tone as a factory
preset:** it needs TILT to move, and a factory preset (preset_t) cannot route the track's LFO to E8. Round 3 renders it with that route (a user preset can
hold it) so he can hear what it would take; keeping it means a slow sweep inside AETHER (a module change) or a modulation route in factory presets (a
firmware change), else a cut.

**The browser and duplicate names (SCREAM on ARC and DDDD; GLASS on FMBELL).** Read from ui_browser.c, not rendered: a host harness for the browser
with two modules registered needed most of the UI's stubs, and was left. The card (the sound under the cursor) shows the name and, under it, the engine's
name in the engine's own shade; the two rows above and below show the name only, tinted by engine. The list goes engine by engine (ENGINE_ORDER), so the
two SCREAMs are never neighbours in ALL or in a category list. A neighbour row reading SCREAM differs from the card's only by its tint. All three of these
engines are candidates (OC_CANDIDATES builds only), not in a shipping build. WAVE's GLASS KEYS and GLASS PAD are names of their own.
**Found:** a module engine's factory presets have no category letters (browse.c PRESET_CAT is the firmware's, for its own engines), so the browser's
category lists file every WAVE, X0X303, SUPERSAW, BRASS and MIXTUR factory preset under OTHER. The PRESETS knob walks each bank in the order above; LIST
by category does not find them. A fix needs the module to give its categories (a descriptor field, so an interface change) or the firmware to guess
them by name as it does for user presets (cat_guess); not done here.

**Full SAN=1 suite through tools/suite_lock.sh, CI's test-step environment, at c0cd4775 (November 23): ALL HOST TESTS PASSED in 16,906 s** (296 jobs).
wave-engine, which merges this branch, needed one WAVE fix first (an overflow on S&H SWARM; wave_engine.md 5) and passed at 328294e5.

## 14. Module factory presets under their roles in the browser (November 24)

Every module engine's factory presets were filed under OTHER: browse.c's `PRESET_CAT` holds letter strings for the firmware's own engines only.

**The options weighed** (bytes are a module's, the interface is FW_API_ID, which wave-engine and linux-hw share: 0xCAF53177):

| Option | Module bytes | Interface | Notes |
|---|---|---|---|
| a byte in preset_t (its 2 bytes of padding) | 0 | moves | preset_t's text is hashed: every module refused by the other side's firmware until both are rebuilt and installed together |
| a category range table in the module header | ~6 | header grows | FW_MOD_HDR_BYTES and the loader change; the bank must be in category order |
| letter strings for the module engines in browse.c | 0 (firmware ~1 B a preset) | stays | the firmware must change with every module bank |
| **the byte after each name's NUL, flagged in the header's cost word** | **~2..4 a preset** | **stays** | **chosen** |

**Built:** a module writes `0x80 | CAT_*` after each name (`{"SUB WOBBLE" PC_BASS, ...}`, core.h `PC_*`; `PC_NONE` for none) and declares it with bit 22 of
its header's cost word (fw_api.h `FW_MOD_COST_CATS`; a line `cats` in tools/module/<name>.cost), as the stereo lane's bit 23 does. browse.c `preset_cat`
reads the byte only from a module with the bit, and such a module gives every preset its byte, so no name is read past its end (the case is under
AddressSanitizer: tests/wave_patch_test.c caught WAVE's user tables before PC_NONE). A firmware before this ignores the bit and stops at the NUL; a module
before this has no bit and stays OTHER. User presets saved from these sounds take the category too (cat_guess finds the factory name).

**The roles** are the auditions'; the browser has no TEXTURE category, so texture is FX (where the firmware's engines file such sounds):
X0X303 `BBBBU`, SUPERSAW `BBLLKPPUF`, BRASS `BLLKPP`, MIXTUR `LKPPPFF`, FMBELL `BKPUUFL`, ARC `BLKPPF`, AETHER `LPLF`, DDDD `FFFF` (and WAVE on
wave-engine). Pinned by a line `module/<NAME>/categories` in tests/golden_modules.txt (tests/module_host_cand_test.c). Renders unchanged. Cost: 12..28 B
a module (X0X303 12,248 B of 12,288; SUPERSAW 2,456; BRASS 15,344; MIXTUR 4,380; FMBELL 2,056; ARC 11,620; AETHER 3,036; DDDD 4,636).
**Not tagged here:** WHEEL, SEM and HADES (other sessions' banks; SEM and HADES read `????????`): each needs only its roles, `PC_*` on its names and
`cats` in its .cost file.

## 15. Round 3 kept, and AETHER's SWEP (November 25)

**The owner kept all seven round 3 reworks.** The three here (WAVE's four: wave_engine.md 8) hold the values he heard, in their roles' places, and each
renders sample for sample the round 3 file from its preset index with no overrides:

| Engine | Bank (0 ..) | Kept from round 3 | Categories |
|---|---|---|---|
| FMBELL | FM BASS, **FM LEAD**, E PIANO, FM PAD, FM BELL, GLASS, FM NOISE | FM LEAD: FDBK 46, INDX 80, LEVL 105 | `BLKPUUF` |
| AETHER | THEREMIN, **AETHER**, REEDY, **SIREN** | AETHER: TIMB 120, LEVL 82; SIREN: LEVL 74, SWEP 30 | `LLPF` |

**SIREN as a factory preset: AETHER's SWEP (commit 8bfa8bf6).** Round 3 moved SIREN's TILT with the track LFO through the matrix, which a factory preset
(preset_t) cannot store. AETHER now sweeps TILT itself. **It needed a control:** all eight were taken, and anything hidden in a value outside a control's
range would be invisible on the screen and lost on the first edit. The one taken is **DEAD** (P_E4, op1r's dead zone around home). It is now **SWEP**:
- 0 is off, and TILT is as before;
- 1..127 is a triangle on TILT at full depth, at the track LFO's RATE of the same number (melodee_tables.h `LFO_INC`). It restarts at phase 0 on a fresh
  phrase.

Why DEAD: it acts only while TILT moves. On the OP-1 it swallowed a hand's jitter; here TILT moves only by the knob or the matrix, where a dead zone does
little. It is held at op1r's unset 2.5 degrees. The other candidates for the slot are all used by the kept presets: RATE (THEREMIN's vibrato rate 40),
FULL (SIREN's 30), VIB, LEVL and the EDIT 1 four.

**How it matches the matrix, step for step:**
- The engine's `block` callback runs once a block, after the track LFO's tick, as the matrix's values are applied.
- The offset comes a block late, from the LFO of the block before (mod.c `mod_begin`).
- A note-on reads TILT unmodulated (it is the note's home), as the matrix's note-ons do.
- A fresh phrase is the firmware's own: voice.c zeroes the track LFO's fade there, and the module reads that.

So SIREN at SWEP 30 renders the round 3 file byte for byte. A new check in tests/module_host_cand_test.c pins it: SIREN renders the same as with SWEP 0
and the track LFO (TRI, RATE 30, TRIG NOTE) on E8 at AMT 63.
- **The others are bit for bit:** THEREMIN and REEDY keep their golden lines. REEDY held DEAD 20, which did nothing with TILT still; its row now holds 0.
- **No firmware or interface change:** interface 1400ceef.
- **AETHER 3,780 B** (was 3,036; 512 B of it the rate table), state 2,760 B, in its 4 sectors.

**For the Release 4 list: factory presets carrying modulation routes.** A preset_t holds the eight values, the envelope, ENV -> FILTER and MONO; the
LFO's settings and the matrix's four slots are a user preset's only. Carrying them in a factory preset changes preset_t, whose text is in FW_API_ID, so
every module is refused until firmware and modules are rebuilt together: a release's change, not a round's. SWEP is AETHER's answer until then. (No
Release 4 list exists in docs/ yet, on this branch or linux-hw: Session A, please carry this item into it.)

## 16. For Session A: pushed with Release 3 merged (November 30)

Sections 14 and 15 reach Session A through wave-engine (wave_engine.md 9: the merge with linux-hw d5e8ee41, the WAVE render check). engines-b-presets is
pushed too (179dab6e, the same work without WAVE).

- **SIREN** sweeps with AETHER's own SWEP (section 15). Rendered from the code, it is byte for byte the round 3 file. With SWEP 0, THEREMIN, REEDY and
  AETHER render as before: THEREMIN and REEDY keep their golden lines, and AETHER is the round 3 file byte for byte.
- **Browse**: every factory preset of the Session B modules names its role (the lines `module/<NAME>/categories`). WHEEL, SEM and HADES are still untagged
  (section 14).
- **Sizes** (tools/build.py --module, interface 1400ceef; a sector is 4,096 B):

  | Module | Bytes | Sectors used | Slot |
  |---|---|---|---|
  | X0X303 | 12,248 | 3 (40 B left) | 3 |
  | SUPERSAW | 2,456 | 1 | 1 |
  | BRASS | 15,344 | 4 | 4 |
  | MIXTUR | 4,380 | 2 | 2 |
  | FMBELL | 2,056 | 1 | 4 |
  | ARC | 11,620 | 3 | 4 |
  | AETHER | 3,780 | 1 | 4 |
  | DDDD | 4,636 | 2 | 4 |
  | WAVE | 22,568 | 6 (2,008 B of headroom) | 6 (7 before November 30; wave_engine.md 9) |

## 17. FMBELL, DDDD, AETHER and ARC ship as modules (December 3, branch engines-ship)

Until now these four were candidates: only an OC_CANDIDATES build registered them, the Nightly left FMBELL and DDDD out, CI did not build AETHER or ARC, and the
build gave them WHEEL's 4 sectors. Branch engines-ship (from linux-hw 8dbd67f3) ships them as X0X303, SUPERSAW, BRASS and MIXTUR do:

- **Firmware:** OC_ENGINE_MODS (already on in tools/orangecat_engines.sh) now registers eight engine modules: core.h ENG_MODS_SHIP adds FMBELL 24, DDDD 26, AETHER 27
  and ARC 30. Each slot is retired and not offered until its module is registered (as WHEEL). ARC's 30 makes a build with OC_ENGINE_MODS but without OC_WAVE 31
  engines long (was 30); the build set has OC_WAVE, so its table stays 33 and nothing the interface hashes changes (interface 1400ceef). ENGINE_ORDER shows the
  four after MIXTUR, before WAVE. A project with one of them is saved (proj_candidate_tracks).
- **Sizes:** oc_module.c's geometry rows, tools/build.py's MODULES rows and the page's planner (web/fm1place.js ENG_GEO, ENG_GEO_TAIL) give each its own size, any
  start of the area that holds it in the tail build:

  | Module | Engine | Bytes | Sectors | State a track |
  |---|---|---|---|---|
  | FMBELL | 24 | 2,324 | 1 | 2,332 B |
  | DDDD | 26 | 4,904 | 2 | 10,780 B |
  | AETHER | 27 | 4,048 | 1 | 2,760 B |
  | ARC | 30 | 11,888 | 3 | 4,396 B |

  Seven sectors for all four (X0X303 3, SUPERSAW 1, BRASS 4, MIXTUR 2 and WAVE 6 unchanged). The bytes include each one's page descriptor (below);
  AETHER fills its sector to 48 B, so anything it gains takes it to 2.
- **CI and the Nightly** (.github/workflows/build.yml rev 31): AETHER and ARC are built beside the others; the four .ocm join the Nightly. web/make_site.py
  ENGINE_OPTIONAL lists them, so the installer page offers each in a box of its own, unticked. The Standard site leaves them out until a release takes them.
- **Page descriptors:** like the shipping four, each now carries a fw_pages_t version 3 (tools/module/cand_pages.h): its EDIT 1 and EDIT 2
  rows and four HOME macro knobs, one control each, the four the unit's EDIT knobs reach today (FMBELL RAT INDX DCAY FDBK; DDDD SRC FDBK DSTR HAND;
  AETHER RNG TIMB VIB TILT, through CAND_PAGES_K since its fourth knob is P_E7; ARC CURR CARB HISS STRK). 268 B each. The first full suite caught
  their absence (cand_image_pages_test).
- **Browse roles:** their presets already name their roles (section 14): FMBELL BLKPUUF, DDDD FFFF, ARC BLKPPF, AETHER LLPF.
- **The web app and editor:** fw_tables.js regenerated (the four in the module slots and the geometry), the controls guide made again (its tables id only);
  web/app/lib/modules.js, editor_proto.js and editor.html name the four.
- **Tests:** run_tests.sh runs each of the eight as a shipping build's module (registration, the presets against the goldens, pages and knobs, saved in a
  project); cand_slot_test saves tracks on all eight; tests/mirror_site_test.py checks that make_site's optional engines are ENG_MODS_SHIP's and that
  fm1place.js asks the sectors oc_module.c gives.
- **For Session A:** the review, the on-unit run (DDDD's 10,780 B state (Round 36: 10,772 then) is the largest of the four), and the default set.
