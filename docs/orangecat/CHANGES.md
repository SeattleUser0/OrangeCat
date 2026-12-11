# Orange Cat: what changed for the user, 0.7.1 to Release 3 (0.17.0)

**Version:** 10  
**Date:** November 30, 2026

This is the list of changes a player can see or that touch the data on the unit, by version, from 0.7.1 up to Release 3, 0.17.0 (the Standard on the installer page; the Nightly is published from branch `linux-hw`). The build and test details are in BUILD.md; its "Release 1" section has the measurements behind the last two entries.

## The Nightly after 0.17.0 (from November 30, 2026)

*Session B's engines and WAVE, merged after Release 3 (BUILD.md 7.45 and the next section). In the Nightly only; the Standard stays 0.17.0.*

**New engines, as modules you can choose on the installer page** (each has its own box; the Nightly's page ticks WAVE, SUPERSAW, FMBELL, MIXTUR, X0X303, AETHER and DDDD, and leaves BRASS and ARC unticked; the room meter counts a ticked one):
- **X0X303**, an acid bass line voice; **SUPERSAW**, the detuned saw stack; **BRASS**, **MIXTUR**, **FMBELL**, **AETHER**, **DDDD** and **ARC**, op1r engines; each with four knobs and its own presets.
- **WAVE**, Orange Cat's own wavetable engine (engine 32), with its sound pages and factory presets.
- **Your own wavetables for WAVE:** the page's "WAVE: your own wavetables" box loads WAV files (Serum's files work) into the FM-1's **sample slot**. Whatever the slot holds, a sample or older tables, is replaced. WAVE's presets USER TABLE A and B play them.
- **WAVE beside DDDD chords:** WAVE on two tracks with DDDD on two no longer clicks when both play chords on the same step. Some WAVE notes of such a step can start up to 2.9 ms later (one audio half); before, the audio itself ran late and clicked.
- **DDDD chords cost less:** one note of a DDDD chord plays the sound for the whole chord; the other notes of the chord no longer do work of their own. The sound is the same, sample for sample, and four DDDD tracks playing chords take about a fifth less of the FM-1's time (BUILD.md 7.57).

**Presets**
- A sound on X0X303, SUPERSAW, BRASS, MIXTUR or WAVE can now be saved as a user preset (before, a sound on an engine numbered 16 or up could not be saved at all). WAVE's user presets keep its whole patch.
- MACRO's FM model gets five keys sounds: FM EPIANO, FM EPIANO 2, FM KEYS A, B and C. WHEEL gets ORGAN BASS (mono). Both are added after the existing presets, so the ones you have keep their places.

**Installer page**
- **Untick a module to remove it:** unticking a module the FM-1 holds (MACRO models, say, to make room for WAVE) removes it as part of the same Install, after the page names it and asks; no separate Remove first. A box that starts unticked never removes anything.

**Known limits**
- **Going back to 0.17.0 or older:** a project that uses one of the new engines is refused by the older firmware as a whole (it stays in storage and opens again on this Nightly). User presets of the new engines show as OLD FORMAT there; the older firmware overwrites one only after you confirm.
- **WAVE plays in stereo.** When the audio is busy it plays fewer voices, so chords on several WAVE tracks can thin out. Up to two WAVE tracks play cleanly; more can thin out or click on busy steps.
- **DUB TAPE may not start beside DDDD chords on all four tracks;** it shows DUB FULL.
- **DDDD chords on all four tracks can click rarely** (about once in three minutes of playing).
- **DUB TAPE can drop out for a moment beside WHEEL on all four tracks.**
- **On Linux the page can miss the FM-1 coming back after a firmware write** ("The FM-1 did not come back after the write"). Reload the page and press Install again: what is already written is left as it is, and the rest is written (tried on the unit, November 30).

## Release 3: Orange Cat 0.17.0 (the Standard, released November 30, 2026)

*Its firmware is the Nightly v0.16.0-b00462's, qualified on the unit (BUILD.md 7.37, 7.45). Drafted from what the Nightlies of Rounds 13 to 31 shipped (docs/orangecat/BUILD.md 7.2x to 7.51) and checked against the owner's Release plan 0.9 as he listed it (Round 31): effects as modules, the 18-sector module area and the tail region, the model picker with VA built in, the new interface as the default with the new main screen and the Melodee screens removed, GRID, the DUB performance view with recorded keys, track OFF with the rising cap, both flash chips, browse showing only installable sounds, the web app and the controls guide.* **The project format revision, scenes v2, Performance Mode and project-owned phrases are not in Release 3** (the owner, Round 31): they move to Release 4. Projects, presets and phrases are stored as in 0.16.0.

**The interface**
- **The new interface is the default:** HOME's pages, the EDIT sheets, the four knobs per engine, HOME as SHIFT. The new main screen, layout 1 with a strip per track, and the old Melodee screens and their code removed.
- **GRID, the melodic step grid:** a SEQ page on pitched tracks for entering steps on the keys: the 16 white keys pick a step (the first black keys pick the page of 16), then the keyboard plays that step's notes in; velocity, accent, slide and the other feel stay in FEEL, the note's sheet and TRACKER.
- **DUB TAPE's performance view:** the DUB page with its keys (KICK, HOLD, DIVE, RISE), recorded as control notes and played back.
- **The web app and the controls guide** (every key, knob and page, following each release).

**Install and update**
- **The module area is 18 sectors, with a tail region** for DUB TAPE (21 module starts in all), so the default set fits beside the firmware.
- **The model picker:** MACRO's VA is built in; its other models are a module you pick on the page (the default pick is models 1 to 14).
- The installer page writes only what changed: firmware, the asset pack and every module are compared with what the unit holds (by checksum) and left alone when they match. A second install of the same set writes nothing.
- Effects are modules: **DUB TAPE**, the **FX layer** (GLITCH, TAPE STOP with SCRATCH, SHUFFLE, FREEZE) and the **REVERB MODES** (SPRING, SHIMMER, RESO; ROOM and CLOUD stay built in). The default install ticks DUB TAPE and the FX layer.
- When the ticked set does not fit, the page asks which effect module gives way this time; a unit holding REVERB MODES gets a one-click path to the default set (the page asks, removes it, installs the rest). A ticked module is never removed.
- **Upgrading from 0.15.0 Standard:** the page plans the modules for the firmware it is about to install. Before it writes anything it names what will stop working under the new firmware (0.15.0's own modules, such as PROPHET; a sample longer than the new firmware keeps: keep its WAV and load it again shorter) and asks. If the unit's memory cannot hold the default set, it says so before writing anything and tells you what to free.
- **Both FM-1 flash chips are supported:** Puya P25Q80 (0x856014) and UCUN UC25HQ80 (0xB36014). On any other chip the unit and the page say FLASH NOT SUPPORTED and write nothing. The page refuses a firmware package that does not know the unit's chip.

**Tracks**
- **Track OFF:** select a track, hold GLO and tap OCT+. An OFF track does not sound, gives its memory back, keeps its steps and sound, and its keys and MIDI channel are silent; its row says OFF. Turning it ON again takes effect at once when stopped, at the loop's end when playing (WAIT while its memory comes back). OFF is saved with the project.
- **The rising cap:** while tracks are OFF, a MACRO track playing POLY can use their memory for more voices, within the unit's voice budget (a CHIP sound up to 16, VCF and NOISE up to 9, VA up to 6).
- A muted row says MUTE on the Stage (FROZEN for a frozen phrase).

**Playing and editing**
- PRESETS walks every engine's sounds and lists only what can play: a user or MACRO sound whose engine or model is not installed is hidden (kept, and back when the module is installed). One sound a click, wrapping at both ends.
- One slow knob click no longer counts twice when a contact drops out mid-click (all knobs).
- **SHIFT and REVERSE move everything** in the phrase together: steps, motion, recorded notes and DUB's recorded control notes; undo gives it all back.
- DUB's KICK, HOLD, DIVE and RISE are recorded as control notes and play back. On the DUB page the DUB keys are DUB's even with another layer held (a KICK never mutes a track).
- MACRO's VA model now starts the same way every time. Old projects whose MACRO tracks start on VA can sound slightly different than on 0.15.0, a little quieter with a slightly different tone.

**Known limits of Release 3**
- **The rising cap is not proven with DUB TAPE on the big track.** No run on the unit had a late half with it, but the test load could not hold DUB, with or without the cap.
- **The UC25HQ80 (UCUN) chip is tested in simulation only;** no unit with it has been tried. A UC25HQ80 unit still on an older Orange Cat cannot be updated from the page (it needs the ROM recovery).
- **DUB TAPE steps aside in a very busy mix** (DUB FULL on the screen: it switches itself off when the audio gets close to its limit) and comes back when there is room.
- **The reverb modes are not ticked by default:** a project that uses SPRING, SHIMMER or RESO plays that send dry ("MODULE MISSING: dry") until REVERB MODES is installed.
- CHIP and VA-VCF are not in the default model pick: on a unit with the default pick, presets that use them play the VA sound until a pick with them is installed.

## The two one-way doors

1. **0.9.1, the library migration.** The preset library moved into groups of banks that share a spare sector. The first power-on after the upgrade moves the banks. Firmware older than 0.9.1 cannot read the groups and its first save writes over group sectors, so **a downgrade below 0.9.1 destroys the library**. Back the unit up first (the editor's backup), and restore it after the upgrade. Since 0.11.1 the migration finishes after such a round trip, or says LIBRARY NEEDS WIPE; the presets saved in the group before the downgrade are lost where the old firmware wrote over them.
2. **0.10.0 to 0.11.0, the module header.** A loadable engine (a module) has a 60-byte header: engine, start, length, version, cost and an interface identifier. The header gained its version field in 0.11.0 and the module loader refuses a file whose header or interface identifier does not match the firmware. The interface identifier changed in 0.12.1 (three new table members for the Prophet module), so SHAPES must be built again for it.

The project format and the pool format did not change in any version below.

## By version

**0.7.0 (screen and fonts, size work).** One canvas of 240 x 62 drawn in bands. Text is Melodee Pixel alone (Settings > FONT); the Rubik faces are gone. Icons are 1-bit. Values change at once: the rolling digits are gone (the BPM strip is still sent alone when only the tempo moved).

**0.7.1.** A recorded step's notes can be edited one at a time in the tracker through the note event editor: pitch, velocity and length, deletion, the same undo. CHANCE and SLIDE work on recorded steps.

**0.7.2.** Overwriting a recorded step deletes its events through the step history, so EDIT held undoes it. No other visible change (the stack and flash-map work).

**0.8.0, the asset pack.** The constant tables of SHAPES and MACRO live in a pack in the Prophet bank area. Install it from the card (a .PAK file, OCT+) or from the web editor's Settings tab (Asset pack); erase it there. MACRO and SHAPES need the pack: without it the notice is PACK MISSING.

**0.8.1.** PACK MISSING is said once at power-on when a loaded project's track uses MACRO or SHAPES.

**0.9.0.** DRUM-X, Jiant FM's drum engine, in engine slot 9.

**0.9.1.** The library in groups (see the first door).

**0.10.0, modules.** An engine can be loaded from flash: the module installer (editor commands 120 to 124), the web page and the card. **0.10.1:** module sector tails fit the update loader's rule; a replacement is written beside the old module; a module that crashed the unit is banned (MODULE BANNED); the PC guard window follows the registered modules.

**0.11.0.** Admission at assignment: an engine goes onto a track only if its voice units and arena fit (the cost word in the module header). The Engines table (command 125) in the web page.

**0.11.1.** The migration after a downgrade and an upgrade can finish (or LIBRARY NEEDS WIPE). A save whose read-back fails no longer leaves a record that appears after a reset. Two valid modules of one engine at boot: the higher version wins and the other is erased. The project load marks a module's use before audio renders it.

**0.11.2.** The installer page installs firmware, pack and module in one go.

**0.12.0.** A module's pages are data (the module describes its own panel). The Engines table assigns an engine to a track and Replace takes another engine's file.

**0.12.1 and 0.12.2.** The Prophet is the second module (8 sectors, 31,872 B of 32,768). A module of another engine in the way is refused and named ("ENGINE X INSTALLED AT START N: REMOVE IT FIRST"). A registered Prophet module makes engine 19 selectable and stored Prophet sounds play again. SHAPES and the Prophet do not fit in the module area together. A backup restore and the pack, module and project installers are refused while the transport runs. Hardening: sanitizer fixes, fuzzers, watchdog feeds before long erases.

**0.13.0.** Recorded steps carry RATCH, CHANCE, COND, NUDGE, SLIDE and ACCENT, edited in the FX column as on typed steps, applied to the notes recorded on the step as a group (a chord repeats together). EDIT held undoes them. The old notice NOT ON RECORDED NOTES is gone.

**0.13.1.** DRUM-X lane mutes: ACC held and a lane key on a DRUM-X track mutes the lane (the LANE column shows MUTE). Mutes are not stored; they clear at power-on and on a project load.

**0.13.2.** No visible change. The recorded-step state and the Prophet test job moved to the pool, and the flash image is 2,920 bytes smaller. Two analyzer notes were checked and are not faults.

**0.13.3.** Install set: the card browser lists `*.set.json` files with the value "Set" and OCT+ installs the pack and the module(s) they name, after checking the build and every file first. "SET INSTALLED" says it is done. The card cannot update the firmware; the unit says "Update firmware first" when the set is newer. See SET_FORMAT.md.

**0.13.4.** A ratcheted or flammed chord now plays every repeat, also when the chord before it is still repeating (before, the last notes of the second of two adjacent x4 chords could play once). The card refuses a damaged pack or module file, or a set with one damaged file, before it erases anything, with "Pack file damaged", "Module file damaged", "Module header bad" or "Module pages bad"; the installer page checks the same before it sends the file. Nothing is stored in a new format.

**0.13.5.** A ratcheted chord keeps all its repeats when a note on another track is un-recorded in the same moment (a stale repeat could cut them). The repeats of ratchets and flams use 4.2 KB less memory, so the audio working memory is back to 92,128 bytes. A repeat that falls past the end of the loop plays in the next pass. Install set with two modules goes on from the module that asked the question, not from the first. The installer page and the editor wait up to 10 seconds for the unit to answer the start of a pack or module install, since the unit erases first. Nothing is stored in a new format.

**0.13.6.** The web editor's Settings tab has an "Audio" group: the worst render time in microseconds since the last Reset, the block budget (2,901 us), the late renders, the load, the block size and the blocks counted. It refreshes every second and has a Reset button. Read it with four tracks playing: the worst should be under the budget and Late should be 0. The Nightly build is served with its own editor at `webapp/nightly-editor/` (main's editor does not have the group). The installer's Nightly channel carries a branch build with its pack and modules. A build switch, OC_PACK_BUILTIN (off), puts the SHAPES and MACRO tables back in the image for a test build only.

**0.13.7 (on sonnet-work and the Nightly since October 25).** SHAPES costs what it cost in 0.6.2 again: its sine and wave-shaper tables are read from RAM (2,580 bytes of the audio working memory), not from the asset pack, where two of them landed on the same cache lines and took 1.9 times the render time (RING BELL on four tracks went from late on every other block to clean). This holds for the built-in SHAPES and the SHAPES module alike. An engine module now says which of its tables it reads every sample; a module whose tables do not fit the audio memory is refused with NO ROOM. **The interface identifier changed** (the module services table, version 4): a SHAPES or Prophet module of an earlier build is refused until the module of this build is installed (the built-in SHAPES plays meanwhile). MACRO is unchanged and as heavy as in 0.6.2: its MALLET and GLASS BELL presets (the modal model) take nearly the whole budget on one track, and two ADDITIVE PAD tracks are already too much; use them on one or two tracks.

**0.13.8 (the Nightly of October 25: `sonnet-work · ceccc1c · v0.6.2-ceccc1`).** No change you can hear: 3.3 KB of firmware the 0.13.7 change had cost by accident is back (the image is 506,972 bytes). This is the build to install for the four-track fix: install the Nightly's firmware, then its pack and its SHAPES module (the installer page does all three; a SHAPES module of an earlier build is refused until then, and the built-in SHAPES plays meanwhile).

**0.13.8, the MENU settings and the last project.** Saving or loading project slot 3 or 4 turned Settings > KNOB ACCEL off by itself, and turning the PICKER off made the unit forget, at power-on, which project to load: the two settings and the "last project" mark shared one stored byte. They have their own bytes now. The first start of this firmware moves your KNOB ACCEL and PICKER settings over once; if the old byte held a project mark (you had saved or loaded a project), the unit loads that project at power-on as before and KNOB ACCEL comes back ON (its default); a PICKER OFF set after the mark is kept, otherwise the PICKER comes back ON too. A backup saved before this version restores the same way. **What you may notice once**: if KNOB ACCEL or the PICKER had gone OFF by themselves after a project save to slot 3 or 4, they are ON again; turn them off in Settings if you want them off. The settings record keeps its size and layout otherwise; older firmware still reads the old shared byte (and ignores the new one), so after going back to it the old behaviour returns.

**0.14.0 (branch engine-candidates).** WHEEL, Melodee's tonewheel organ, comes back as an engine module (engine 7, the number it always had): install
`wheel-<version>.ocm` from the installer page or the card and WHEEL is offered again; a project or preset that stored a WHEEL sound plays it again (without
the module it stays silent, as before). Its five presets sound as the retired engine did. The module is 2,920 bytes and stands beside SHAPES or beside the
Prophet. The sine table every engine reads is copied into RAM at power-on (2,052 bytes of the audio working memory). **The interface identifier changed
again** (the module services table, version 5): every module is rebuilt and installed once. Nothing is stored in a new format.

**0.14.0 (branch linux-hw, on sonnet-work and the Nightly of October 25 evening): WHEEL comes back, as a module.** Melodee's tonewheel organ (engine 7: nine drawbars, percussion, key click, drive, the rotary, its five presets) installs from the installer page or the editor's Engines table like the SHAPES module; it takes 4 of the module area's 12 sectors and fits beside SHAPES or beside the Prophet. A project or a sound saved with WHEEL before it was retired plays WHEEL again once the module is installed (silent, with its number kept, until then). Measured on the unit: four tracks of FULL ORGAN with no late render, lighter than the old built-in engine. The firmware also keeps its own sine and soft-clip tables in RAM for every engine (the base hot set); the module interface changed with it (version 5), so the SHAPES and Prophet modules of this build must be installed with it. **Installed modules are refused on this firmware** (interface 5): after installing it, the SHAPES or Prophet module already on the unit reads as refused and the built-in SHAPES plays (the Prophet and WHEEL are silent) until you install the modules of this build again from the installer page (it installs firmware, pack and modules in one go). Also in this build: a project saved to slot 3 or 4 no longer turns KNOB ACCEL off (see 0.13.8, the MENU settings); with four MACRO or SHAPES tracks the delay says FX FULL while the SLICER's STUT runs and comes back when it stops (the tables these engines keep in RAM since 0.13.7 take that room).

**0.14.1 (branch op1r-candidates): module files at half the size.** A module file (.ocm) now holds the engine once, with the list of the places its
addresses sit, instead of one copy for each place in the module area: SHAPES' file goes from 47,980 to 24,564 bytes, the Prophet's from 63,860 to
32,744. The installer page, the editor and the card's installer put the addresses in for the place the unit chooses as they install it, and check that
the result is exactly what the old file held for that place; what is written to the unit is the same bytes as before, and the unit's own checks are
unchanged. **An older installer page, editor, or older firmware's card installer refuses the new files** ("Not a module"): install this build's
firmware first (the installer page does firmware, pack and modules in one go). Nothing stored on the unit changes. Also measured here, not shipped:
three of op1r's OP-1 synths (fmbell, supersaw, dddd) as engine modules of a measurement build (docs/orangecat/ENGINE_CANDIDATES.md, "op1r").

**0.14.1 (branch linux-hw): MACRO's heavy models play fewer notes at once; the tracker's EDIT tap.** Each MACRO model now takes the share of the
voice budget the unit measured it to cost: the bells (MODAL: MALLET, GLASS BELL) and ADDTV (ADDITIVE PAD, ORGAN DRAWBAR) play two notes of a chord on
one track (MALLET played three and broke up even alone), the wave shaper (FOLD PLUCK) three; the cheap models a little more. A chord on those presets
loses a voice by design: the oldest note's voice fades out cleanly. Four of the reference renders changed for this (FOLD PLUCK, ADDITIVE PAD, MALLET,
GLASS BELL). On SEQ > TRACKER, an EDIT tap that turned the picked effect off could also open the EDIT pages; now it only turns the effect off.

**0.14.2 (branch drum-kits): DRUM-X drum kits, after Skiff 2.0.** Each of the eight sounds of a DRUM-X kit has its own LEVEL,
TUNE (12 semitones either way), DECAY and PAN (C, L, R, with a stop at the centre), and four sound settings of Jiant FM's: LAYER,
PUNCH, ATK+ and BEND; the kit has TONE, FDBK, HANDS (the clap) and DUCK (the kick pumps the other tracks). EDIT > LANES, LANES 2
and LANES 3 set them for the sound you pick by striking its key or with the grid's lane keys. ACC + OCT+ on the grid turns every
muted lane back on; the grid's sheet (OCT+ held) copies a lane's pattern onto another lane. **SAVE > USER keeps the whole kit**:
the factory kits become your editable copies when you save them. **What changes for your data:** a DRUM-X sound saved before
0.14.2 kept no kit and always played the first kit (DRUM-X) with its knobs, whatever kit it was saved from; it still does (load it,
pick the kit again, save). A project still names the sound, not the kit: save a kit you changed to SAVE > USER before saving the
project, or the project loads the kit as it was. A sound saved with a kit plays on an older firmware as an old one did (the first
kit with its knobs) and keeps its kit there. The web editor's Sound tab shows the kit as a table and edits it. Every factory kit
sounds exactly as before.
**0.14.2 (branch linux-hw): backups keep your arrangements.** A complete backup now holds every project's chains, song and scenes, the
phrase pool and the arrangement of the music playing, and a restore brings them back exactly as they were; before, each project came back
with a new project's chains. A backup made this way needs this firmware (or later) to be restored; backups made before still restore as
they did. **External clock:** when the clock cable or the computer's clock drops out for more than half a second the unit still stops
(nothing left sounding), and now it starts again by itself when the clock comes back, on the beat.

**0.14.2 (branch web-app): the web app, and the arrangement from a computer.** A new page, `webapp/app/` beside the installer and the
editor, manages the unit: the asset pack and the engine modules (the Engines table, the set), each track's sound (the engine's picture,
its four knobs in the knob cozies' colors, the eight values, presets and favorites, the library), the steps, the arrangement (the
phrases, chains, the song, scenes; drag to reorder; a list of what will change before it is written), projects (read, save to a slot,
load, export and import files) and the complete backup. The firmware gains one command (102) that reads and writes the chains, the song
and the scenes of the music loaded; it is refused while the sequencer plays, and a write keeps where each track is. **Worth knowing about
backups (true before this version too):** a complete backup carries every project's sounds, steps, recorded notes and motion, but not
their chains, songs or scenes, nor the phrase pool; restored, each project comes back with a new project's chains. The app's backup adds
the chains of the music loaded and writes them back after a restore when the unit's phrases are still the same. Nothing is stored in a
new format.

**0.14.3 (branch linux-hw): the second core plays MACRO, DRUM-X, SHAPES and WHEEL.** The FM-1 has two processor cores. Until now
only the engines nobody on Orange Cat uses (FM6, CZ-1, SID) and the Prophet module had their voices played by the second core;
MACRO, DRUM-X, SHAPES and WHEEL always ran on the first, beside the effects, the sequencer and the screen. Now every engine's voices
are shared between the two cores by what each costs (measured on the unit, voice by voice). What you hear is the same, sample for
sample; what changes is how much fits. Measured with a chord on every step: two MALLET tracks, which broke up before, play cleanly
(with the effects on, nearly so); three MALLET tracks with the effects off go from late on nearly every block to a few late blocks;
four VA BASS tracks with the effects on, and four DRUM-X tracks with PAN and TUNE set, go from occasionally late to clean. The SHAPES and WHEEL modules of this build must be installed with it (the module interface
is version 6; older modules still load and play on the first core).

**0.15.0, Release 1: four heavy tracks hold, by giving up voices.** When the unit measures that it is close to running out of time
(two blocks in a row over 80 % of the time a block has), it limits how many voices of the three costliest engines sound at once,
across all tracks, until a second passes under 70 %. MALLET and GLASS BELL (MACRO's bells): three notes at once across the tracks, one while the shared effects (send delay, reverb) run.
The Prophet: six at once, three while the effects run. A new note takes the place of the oldest note
of the same engine already let go, else the oldest held one, keeping each track's lowest held note as long as it can; the note
given up fades out in a few milliseconds (a bell's in under half of one), and a note of the same step that has not sounded yet is dropped
with no fade at all. With one, two or three of those tracks, or with lighter sounds, the unit seldom comes close
and nothing changes. Measured on the unit with the chord on every step on four tracks: four MALLET tracks went from late on nearly
every block to none, four Prophet tracks the same with the effects on (one late block in 20 seconds with them off). The Prophet's share of the two cores is now set from its measurement. The editor
link counts the requests it gets and the replies it sends (for finding a lost reply); nothing you see changes. The version is 0.15.0:
the unit shows `v0.15.0-` and the build's commit. Nothing is stored in a new format; your projects, sounds and backups are as they were.

**0.16.0, Release 2 (the Nightly from linux-hw; Standard stays 0.15.0).** In plain words, what a player sees:

- **The shared effects stop making the unit wait (stage 2).** The send delay, reverb and chorus used to be computed on the second core while the first core stood still waiting for them. Now the first core goes on with the next block's work. What you hear changes in one way: **the effects' return arrives 32 samples (0.73 ms) later than the dry sound**, in every mode. The delay's echoes and the chorus are shifted back by the same amount, so they land exactly where they did; the reverb cannot be heard as a delay at 0.73 ms. With the effects on, the unit has 200 to 290 microseconds a half more room: VA BASS, DRUM-X, SHAPES and the Prophet with sends run 10 to 17 percent lighter.
- **The voice caps, again.** Four MALLET or GLASS BELL tracks with the shared effects on now sound two notes at once across the tracks (was one); the Prophet four (was three). With the effects off nothing changes (three and six). A note that is stolen fades out in a few milliseconds; a note of the same step that has not sounded yet is dropped with no fade.
- **The key and LED scan takes about a third less of the processor.** The LEDs are about 5 percent brighter. This could not be judged by eye on the bench: **try the keys and the LEDs by hand on this build.**
- **The shared DELAY takes only the memory its TIME needs.** A short TIME uses a quarter of what it used. Moving TIME across 185, 371 or 557 ms (and the 742 ms and 1.5 s rate stages) restarts the delay, and the echoes in it are lost, as the rate stages already did.
- **The CPU meter and Worst count the time the audio really takes** (the keypad and USB work inside it included), so they read about 10 points higher than before. Nothing got slower.
- **DUB TAPE, a tape-style dub echo on each of the four tracks.** Pages **DUB** (FDBK SEND TONE SPACE), **DUB 2** (THRW CUT KICK) and **DUB SETUP** (LEN PTRN SPRP) under FX; MIDI CC 12 to 18 for the seven. LEN is OFF by default, so nothing changes until you turn it on; the first turn up from OFF is 32K, then 8K, 16K, 24K, 48K, 64K. PTRN is the heads (SLAP SINGLE SKANK TRIPLE GALLOP SPREAD); SPRP a spring in the loop or on the wet; SPACE steps through 14 synced divisions, then the spring's mix. A long pattern at a short LEN drops to a darker quarter-rate line by itself, and its echoes land about half a millisecond earlier than at the half rate. Switching the spring on or off on the wet makes a small step (about -31 dBFS); the loop spring does not. A frozen phrase's take bypasses the echo.
- **DUB steps aside sooner, and SHAPES is a module (round 14).** DUB TAPE now backs off at the first half that uses more than 85 % of its time (ramped out, DUB FULL), not after two late halves, and comes back after 8 s, 2 s of quiet and only if the mix leaves room for it. Four busy tracks with DUB played all their notes on the unit; a mix that is heavy before DUB is switched on can still lose two or three halves once. SHAPES is no longer in the firmware (24,024 B smaller): it comes as its module, ticked by default on the installer page; a track whose engine module is missing keeps its music, plays nothing and says MODULE MISSING.
- **The module area is 18 sectors (Release 3 step 1, Nightly R3-a).** Room for more and bigger modules (the effects of Release 3 come next). The sample slot gives up its top six sectors: it is 16 sectors now and holds a sample of at most 60,896 bytes (samples are not in use yet). The first start after the upgrade moves any saved music out of those six sectors first; if the store has no room for that, the six stay the store's and no module is installed there until a later start finds room. Modules you already have keep working and the installer page installs them as before. **Going back to an older firmware does not see modules installed in the new part of the module area; install them again.** A project with a SHAPES track keeps its preset and settings while the SHAPES module is not installed (it showed MODULE MISSING and lost the preset number before).
- **DUB TAPE's known limit.** One DUB track holds in a lighter mix. In a heavy mix (four tracks with the shared reverb and delay up) it backs off and shows DUB FULL, and the moment it backs off can cost one or two late halves (an audible glitch). It comes back by itself when the load drops (it waits 8 seconds, then 16 and 32 if it backs off again). Four DUB tracks at once is the edge: with four VA BASS tracks and ROOM, four echoes at 16K or two at 24K hold, and with more the others play dry with DUB FULL. The memory is first come, first served; the shared effects are served before the echoes. If the second core is lost the echoes are released. **With an external clock (USB or DIN) DUB has less room still and backs off sooner on a busy mix:** the clock path costs the unit a little more than its own clock does, so the busy mix that holds on the internal clock can show DUB FULL on the external one.
- **The new interface (steps 1 to 6 of UI_BUILD.md, on in this build).** HOME draws a picture of the selected track's engine and its **four knobs** are the engine's four macros (a macro moves several parameters together; a saved project stores the sound as it sounds with the macros at the middle). **EDIT** opens sheets (tabs along the top, a second row and a box for the value) in place of the long parameter lists, with the FX link and undo as before. **HOME held** shows the **SHIFT map** (after 0.7 s; a quick hold and let go opens the MENU); SHIFT with each knob, PRESETS, EDIT and OCT are the shortcuts it lists. **NOTES** has its own knobs (pitch, start, length, velocity), **FEEL** shows 16 tiles of chance, condition, ratchet and nudge per step, DRUM-X has a **LANES** table, and the mixer's bars use the knobs' colors. MENU > HOME PAGE puts the old TRACKS page back. Copy and paste of a sound and of notes is built and **off** in this build. Everything old is still reachable.
- **Music made on a fresh unit is saved without asking.** Autosave used to save only a project that already had a slot, so a new unit's music was lost at power-off. Now music that holds notes and has no slot goes into the first free project slot after 5 seconds stopped and untouched, named AUTOSAVE, and the screen says which slot (AUTOSAVED B). With no slot free the screen says NOT SAVED: HOLD SAVE when the music changes and when the transport stops. Erasing a slot does not bring its music back.
- **The installer page.** The Nightly sits beside Standard at the top, each with its version string and a line on what it is; the page remembers your last choice. One Install button writes everything ticked for the chosen build (the boxes are ticked by default and the page says what it will write). A unit on stock M-VAVE firmware takes the Nightly in one run, as it takes Standard. The asset pack is now 40,845 bytes (it carries the pictures); a Nightly pack goes only with the Nightly firmware.
- **A synced DELAY no longer works overtime when the unit follows an external clock.** With the send DELAY's TIME on a note division and the unit following another device's MIDI clock (USB or the DIN input), the measured tempo moves by a few samples every few pulses, and the delay restarted a short crossfade of its echo each time, which took about 200 microseconds of the worst half (and a little more with WIDE up). The delay now keeps its time until the tempo has really moved (about 0.2 percent); a change of TIME, a change of tempo by a BPM or more and every free TIME act at once. The unit's own clock is unchanged. This helps everyone who syncs, with or without DUB.
- **Qualification.** The load: VA BASS, DRUM-X TECHNO RAW, VA BASS, DRUM-X TECHNO RAW, a chord every step, the sends at 64, REVERB ROOM, 120 BPM. Two hours on the unit's own clock with DUB on track 1 (LEN 32K, SLAP, 1/8): 0 late halves, 0 DAC silences, DUB running to the end. Two hours following the PC's USB MIDI clock with DUB off: 0 late halves, 0 DAC silences, every clock received (345,617). With an external clock and DUB on, DUB backs off on this busy a mix (see its known limit). The knob macros, all four turned on four tracks, cost about 7 percent of a block's time and no late halves.
- **A track's first note no longer cuts DUB and the shared effects out, and is no longer lost (round 10).** A track that had not sounded since the project was loaded (a muted track, a track just added) took its engine's working memory at its first note. With DUB TAPE at 32K and the three sends up the memory was full: that note was dropped, and DUB, the delay, the reverb and the chorus all fell silent for half a second and came back. This is what you heard as DUB cutting out when VA BASS joined on track 2, and as a missed note. Now every track in use takes its engine's memory when the project loads or when you change its engine, before the effects take theirs; a note that arrives in the one block where the memory is not yet there waits that block and plays. What you may notice: with four tracks the effects have about 45 KB less to share from the start, so a long DUB line beside a long delay can say DUB FULL at the load rather than cut out later; changing a track's engine to a heavier one while the others play can still make the effects give way for half a second at the change. A standing sequencer check now runs on every release (every onset of a known pattern counted on the unit's output, on every engine, with DUB on and off, under a light and a heavy load): on this build 1,536 of 1,536 onsets outside the overloaded heavy cell sounded. The static under the REVERB and under DUB's spring was measured on Standard 0.15.0, the stage 2 Nightly and this build on both the analog and the USB output: the floors are the same on all three to within 0.3 dB (REVERB ROOM lifts the floor between a quiet note's harmonics by 6 dB, SPRING by 10, the CHORUS send by 22 to 25 on every build, DUB's spring by under 1); nothing in this build raised it, so nothing was changed there.
- **The hiss under the reverb is lower (round 11).** The reverbs' internal 16-bit lines held a quiet note too coarsely, which came out as a broadband hiss between its harmonics. They are held finer now: under a quiet note SPRING's floor over the dry one went from +10 dB to +4, ROOM's from +6 to +4 (measured on the unit); tails, decay and tone are the same to 0.1 dB, and a very loud sustained ROOM send up to -3 dBFS is unchanged. The CHORUS send's 22 to 25 dB is the effect's own smear of the harmonics (a double-precision copy of it does the same), not noise, and is unchanged.
- **The interface's fixes (ui-fix, round 11).** The FX button now steps through every effect page, DUB first (DUB, DUB 2, DUB SETUP, DIST, AUTO PAN, FX, DELAY .. MASTER, round); on CHAIN, PRESETS picks the chain; the SHAPES picture moves with its knobs; the SHIFT map is gone: HOME held about 0.7 s opens the MENU, and HOME with a knob, PRESETS, EDIT or OCT within that time is the shortcut; every note is edited the same way (START converts a typed note, a key on a recorded step replaces it, the tracker moves a recorded step, LEN and START work on every note; a project with an orphaned recorded note loads mended); a step's SLIDE is a legato glide in every voice mode (POLY, MONO, LEGATO, UNISON), for typed steps and for recorded notes that overlap, an octave in about 46 ms, settable on NOTES (ENV held + KNOB 4), FEEL's TYPE and the tracker's FX column, on recorded steps too. **Found in the review and fixed before this build shipped:** a project load, a boot and the editor's restore deleted the recorded notes of every pattern bank but the current one (ui-fix 7's reconcile ran against banks not yet restored); an accent on a slid-into step was lost in POLY; a 1-step loop collapsed a recorded chord into one voice.
- **The editor protocol's step command carries the feel (v8).** STEP_SET and TRACK_STEP take and report a step's trig condition, nudge and ratchet (three optional bytes after the chance); the web editor reads them. Before this only the device's own pages could set them. A write of a recorded cell from the editor drops the cell's recorded notes first (both commands; one did).
- **The sequencer test, extended (round 11).** The on-unit check now covers ratchets, flams, trig conditions, chance, nudge, slides in every voice mode, chords where one note changes while two hold, recorded notes played in over MIDI, and the external clock; the results are in BUILD.md 7.22.
- **NOTES' START and the edit memory (the Nightly after f5057c).** Editing a note with a mix of four MACRO tracks no longer says NO EDIT MEMORY: an edit keeps a list of the notes in use, not a copy of all 1,024 slots. START moves any note (typed, a chord's, recorded) a sixteenth of a step a detent anywhere in the loop; LEN, range moves, copies, paste, pattern doubling and quantize use the same smaller undo.
- **PRESETS moves one sound a click (the Nightly after 7b29d7).** Turning PRESETS through the sounds (HOME, the PRESETS page, the browser), the scale list and the user slots moves exactly one entry a detent at any speed; MENU > KNOB ACCEL no longer applies to them. Value knobs keep their speed-up.
- **DUB TAPE is a dub echo (the Nightly after 7b29d7).** Pages DUB SETUP (SYNC, TIM L, TIM R, PING), DUB (FDBK, SEND, FILTER, ECHO), DUB 2 (SPRNG, DRIVE, WOW, SPEED); two taps with their own times (on the beat or in milliseconds), a ping-pong, a spring on the return, tape drive, wow and a speed bend. LEN, PTRN and the spring placement are gone; THRW, CUT and KICK are MIDI-only triggers (CC 16 to 18, not saved). A project saved before loads as the nearest new settings (the sound is close, not the same). SYNC and PING, DRIVE and WOW share a stored value each and cannot be automation lanes (Release 3's wider ids unpack them); DRIVE has 16 steps and WOW 12.
- **Known limit, DUB in the heaviest mix:** four busy tracks with chords and the three sends plus DUB run past the deadline on the unit; the governor takes the echo out within a second and some onsets of that mix are lost (about 4 to 8 in 100 in the sequencer test). Two tracks with DUB are clean.
- **Smaller things.** The installer page sends a pack write again when a reply is lost, as it already did for modules. The version is 0.16.0: the unit shows `v0.16.0-` and the build's commit. Your projects, sounds and backups from 0.15.0 load as they were; a project saved with DUB on and opened on 0.15.0 plays without it. Old projects converted from before 0.6 keep inert automation on the DUB lanes (delete it if it plays). About 0.7 KB of main memory and 0.3 KB of the data bank are taken on every unit for the effects and engines, DUB used or not.
- **The insert host and DUB TAPE's kernel are two parts now (Release 3 step 5, branch r17-step5; nothing you can hear or see).** The code that runs an effect on a track (its states, the 8 / 16 / 32 s governor, the memory, the capture and the wet through the sends) is a generic insert host; DUB TAPE's echo is the kernel it calls, through a descriptor that lists its parameters, its memory and its cost. DUB sounds and behaves exactly as before, sample for sample (a differential test against the build before the change renders every DUB page, trigger, rate stage, governor case and a Release 2 project's values through both and compares every output sample), and a project saved by Release 2 loads its DUB values as it did. The interface identifier is unchanged. This is the cut that lets DUB become an installable module in the next step; the unit's behaviour, the pages and the editor's replies are the same.

## Known limits of Release 1

- **Four MALLET or GLASS BELL tracks steal voices:** while the unit is near its limit, three bell notes sound at once across those
  tracks, and one with the shared effects (send delay, reverb) on; the others fade out. Fewer bell tracks keep their chords.
- **Four DRUM-X tracks with PAN and TUNE set on every lane can run late** (a short dropout) when every lane plays.
- **CLOUD (the reverb mode) on a full mix is tight:** with four busy tracks it can run late; ROOM, SPRING and the others are lighter.
- **An editor reply is occasionally lost** (a few in two hours of constant use). The web app then shows ocLost on the page; doing the
  same thing again works.
- **DUB TAPE is a module only (Release 3, round 20).** The echo's code is no longer in the firmware: it is the DUB module (orangecat-dub, 3 sectors of the module area), which the installer page's effect modules box (ticked) installs with the other modules of the Nightly, and the card and the editor install like any other. With the module installed every track's DUB plays as before, sample for sample (a differential test renders a 60 s timeline of every DUB page, trigger, rate stage and governor case, a Release 2 project's values, and the heavy mixes through the module and through the last firmware that had the echo built in, and compares every output sample). **Without the module a track with DUB on plays dry** (no echo, no memory taken, the performance keys do nothing): the DUB page says MODULE MISSING, so does the boot notice after a project load, and the stored DUB values stay in the project and load unchanged. Install the module and the echo starts at once; remove it and the tracks go dry (the echo tail is cut at that moment). The firmware is smaller by the echo's code (FX_MODULES_PLAN.md 15.9). The performance view's HOLD, DIVE, RISE and ECHO 0 (CUT recorded as ECHO 0) are in the module.
- **An upgrade no longer rewrites your project, and Release 3's module groundwork is in (round 16).** A project saved while the SLOT field said something else was rewritten once after the first load following an update (the music was the same); the autosave now writes only when the music changed. Also in this build: Session C's ui-fix2 (drum cells keep the sounds you did not touch, K2 moves a typed note by its nudge, the template asks before it loads, RATCH, FLAM, COND and NUDGE are kept), Release 3's module format version 3 (every module is installed again once; the installer page does it) and the installer's listing of effect modules (none ship yet).
