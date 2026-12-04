# Orange Cat: which of Melodee's engines the firmware is built with (build doc phase 3).
# Sourced by .github/workflows/build.yml in both the build step and the test step, so the image and the
# target checks (tests/target_budget.py) agree. 0 unhooks an engine (firmware/src/core.h); unset keeps it.
# The host tests themselves compile with the defaults (every engine), whatever is set here.
#
# Revisions:
# (the new interface 0.7, branch ui-build) the six finished switches of docs/orangecat/UI_BUILD.md on, so a CI build of this branch is the interface build:
#   OC_HOME_PIC (step 1, with the scene trailer in the pack), OC_EDIT_SHEETS (2), OC_SHIFT_MAP (3), OC_STEP_PAGES (4), OC_LANES (5), OC_MIXER (6): all six were removed in step 9 (always on).
#   Steps 10 and 11 (OC_CLIP, OC_CLIP_SEL) stay off here until they are turned on on purpose. The old code paths stay in the image (step 9 is the owner's).
# (Orange Cat 0.9.0) DRUM-X, Jiant FM's drum engine, in engine slot 9; the loadable-engine interface identifier.
# (Orange Cat 0.10.0) the engine table in RAM, module registration
#   0.10.0: OC_MODULE_WINS=1: a valid module takes the slot of an engine that is also built in (the proof of concept's SHAPES module); the
#          built-in SHAPES stays in the image as the fallback when the module is skipped.
#   0.9.0: DRUM-X in (MELODEE_DRUMX=1, engine 9: Jiant FM's drum engine, eng_drumx.c and drumx_voice.c).
#   0.5.3: the MELODEE_TRIO switch itself gone (TRIO was the early test voice; it is Melodee's retired engine again).
#   0.5.1: SHAPES in (engine 14: a Braids-style macro oscillator, eng_shapes.c).
#   0.5.0: MACRO in (engine 8: fourteen sound models, eng_macro.c). TRIO out again (MELODEE_TRIO=0): MACRO replaces it as
#          the power-on sounds and the fallback.
#   0.1.5: DRUM unhooked (MELODEE_DRUM=0). All of Melodee's engines are now out; TRIO is the only one left.
#   0.1.4: PROPHET unhooked (MELODEE_P5=0); the fallback engine is TRIO.
#   0.1.3: FM6 unhooked; the fallback engine (core.h ENGI_FALLBACK) is Prophet while it is in.
#   0.1.2: TRIO back on (MELODEE_TRIO=1) as the small test voice, before FM6 (the fallback engine) goes.
#   0.1.1: CZ-1 unhooked.
#   0.1.0: SID unhooked.
export MELODEE_SID=0
export MELODEE_CZ=0
export MELODEE_MACRO=1
export MELODEE_MACRO_PICK=1   # (Release 3, the model picker) MACRO carries VA alone; the other models come from the MODELS module the installer page packs (docs/candidates/model_picker.md)
export MELODEE_SHAPES=0   # (round 14, the owner approved it) SHAPES ships only as its module (engine 14); a unit coming from a build with SHAPES inside gets it back by installing the module
export MELODEE_DRUMX=1
export MELODEE_FM6=0
export MELODEE_P5=0
export MELODEE_DRUM=0
export OC_MODULE_WINS=1
export OC_ONE_AUTH=1   # (ui-fix 7, branch ui-fix) one authority for every note; waits for Session A's on-unit sequencer test before a merge
export OC_SLIDE=1      # (ui-fix 8, branch ui-fix) slide and legato; the same
export OC_REC_CLEAR=1  # (ui-fix2 2, branch ui-fix2) REC held, stopped: the clears with a countdown; waits for Session A's on-unit sequencer test before a merge
export OC_MGRID=1   # (melodic-grid) SEQ > GRID, the melodic step grid; waits for Session A's on-unit check before a Nightly
export OC_PROJECT_PAGE=1  # (ui-fix2 3, branch ui-fix2) the plain project page: SAVE opens it, the slot in use marked, LOAD warns of unsaved changes
export OC_SLIDE_TIME=1  # (ui-fix2 4, branch ui-fix2) SLIDE TIME per track; waits for Session A's on-unit sequencer test before a merge
export OC_START_NUDGE=0  # (ui-fix2 5, branch ui-fix2) OFF in round 13: it was Session C's way round the 'NO EDIT MEMORY' of START on a typed note; round 12 fixed the cause (BUILD 7.23) and the owner asked that START move a note freely within the loop (nudge stops at half a step). Code and tests stay (the switch builds).
export OC_WAVE=1   # (wave-engine) WAVE, engine 32, a module (core.h); FW_API_VERSION 7 (AP_WAVE)
export OC_STEREO=1   # (Round 34, the owner: "WAVE ships with stereo on") a module with FW_MOD_COST_STEREO renders a right lane (core.h, docs/candidates/wave_stereo.md); FW_API_VERSION 8; WAVE's voices under the cost caps (voice.c VC_WAVE)
export OC_ENGINE_MODS=1   # (engines-b, the owner's choice of November 21) X0X303 (23), SUPERSAW (25), BRASS (28), MIXTUR (29) take modules: the installer page offers them unticked (core.h); (engines-ship) and FMBELL (24), DDDD (26), AETHER (27), ARC (30)
export OC_MOD_TAIL=3   # (Round 23, option A on: FLASH_MAP_R3.md 10; the bench gate passed) the tail region: 3 sectors at 0x8E000, 21 starts, the window from the tail, WHEEL re-cut to one sector
