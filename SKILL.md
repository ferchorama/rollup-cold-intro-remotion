---
name: rollup-cold-intro-remotion
description: Builds The Rollup's 20-34 s cold open with a Remotion render (expanded variable type, colour highlight bars, slice cuts, live title card) on top of the rollup-cold-intro kit's line selection, framing, audio and QC. Use when asked for a Remotion intro, a high-impact or redesigned cold open, or to re-render an existing intro project with the new look.
---

# The Rollup — cold open, Remotion edition

This skill is **complete on its own**: the `rollup-cold-intro` kit ships inside it, in
[`rollup-cold-intro/`](rollup-cold-intro/), and the separate `rollup-cold-intro` skill is not needed.
The skill replaces only the kit's `build` picture stage (ffmpeg plate + PIL caption overlay) with a
Remotion composition, and keeps everything else the kit owns:

| Stage | Who does it | Notes |
|---|---|---|
| scan-defects, signals, line selection, assemble, vet, `frame`, caption_fit, retime | **the kit**, unchanged | read the kit's `SKILL.md` + `RULES.md` first; every editorial rule still applies |
| plates, captions, cuts, cards (picture) | **this skill**, `scripts/remokit.py` + `remotion/` | new design system below |
| dialogue, **steady bed (no duck)**, back-timed ending, -14 LUFS / TP remaster | **the kit's own `stage_audio` + `remaster_aac`**, called by remokit | identical numbers to a kit build |
| mux | remokit | libx264 CRF 15, BT.709 VUI, SAR 1:1, faststart, AAC copied |
| qc, edges, glossary | **the kit**, on the delivered file | gates unchanged |

**The bundled kit.** `remokit` always uses `./rollup-cold-intro` (`--kit DIR` overrides it, for kit
development only). The folder keeps the name `rollup-cold-intro` on purpose: the kit names each project's
toolchain after it (`<work>/.rollup-env/cold-intro/`), so projects keep using the env they already have.
Run every kit command from it, e.g. `python rollup-cold-intro/scripts/introkit.py qc ...`, and set the
project up with `rollup-cold-intro/setup.ps1 -Work <project>` (or `setup.sh`); everything still installs in
the **project's** work folder, never in this skill. Older projects that stored absolute asset paths into a
standalone `.../rollup-cold-intro/assets/...` folder resolve to the bundled assets automatically
(`introkit.remap_asset`; same files, byte-identical).

Bundled-kit changes vs upstream `ferchorama/rollup-intro-skill` @ `4a13d06`: `stage_audio` honours
`music_offset` / `music_hit_at` (back-timing), the steady bed below, a fade clamp when `audio_out` passes
the clip's last frame (was a broadcast crash), `remap_asset`, and `sidekit` no longer bakes page-start
capitals into words.json.

### Version numbers only go up (operator rule, 2026-12-08)

> "To avoid confusion, add the rule of naming always increasing in version number, never decreasing."

Every build (remokit and the kit's own `introkit build`) is named by `introkit.next_version_path`:
`<name>.mp4` is version 1, then `_v2`, `_v3` ... The new number is one above the **highest ever issued** in
the deliverables folder: the files on disk and the ledger `<out>/.versions.json`. Pruned files never free
their number (Eli A, before the rule: `RX`, `RX_v2`, then `RX` again after `RX` was deleted). The number is
reserved when the mux starts, so a failed build burns it. Never edit the ledger down; never rename a
delivered file to a lower number. Before the ledger existed, the kit's `introkit build` overwrote
`<name>.mp4`.

### The bed never ducks (operator rule, 2026-12-08)

> "I want no ducking on the soundtrack, keep a steady volume that allows voices to be heard while
> maintaining tension."

> "Voice should always be louder than music, but music needs to be heard." (operator, 2026-12-09)

**Speakers are levelled first** (`level_speakers`, default true; kit `introkit.level_speakers`): a remote
guest mic can sit 7-16 dB under the studio hosts (Illia A v2: "it is just Illia's voice that is really
low"). Every beat is brought to the loudest beat's active-speech level (+15 / -3 dB at most); a piece more
than 3 dB under that target is lifted to 3 dB under (a voice that drops on the button line); gains change on
30 ms ramps so a step inside one sentence never clicks. Build lines: `level <who> shot N: speech X -> Y dB`.

Default `music_steady: true`: the bed is ONE gain for the whole intro, solved so the **duration-weighted
median** line's active speech sits `bed_gap_db` (default **10 dB**) over it, **every** line at least
`bed_min_gap_db` (6 dB) over it, never quieter than `bed_floor_db` (-32 dB) unless that minimum forces it,
never louder than -26 dB RMS. (Until 2026-12-09 it solved against the single quietest line, so one soft
phrase dropped Illia v2's bed to -40 dB: "music is too soft".) Typical result after levelling: bed -26 dB,
every line 9-18 dB over it. With no duck every gap moves 1:1 with that gain, so the solve is exact in one
step; the build prints `steady bed, no duck: X dB RMS` and the per-shot `level shot` lines show every gap. An explicit
`music_rms_db` wins (no solve); per-shot `duck` keys are ignored. `music_steady: false` brings back the
old B2 per-shot duck (only if the operator asks for it).

## Where your files go

Never inside this skill's folder. Pick the project folder in this order:
1. **A folder the user names** for this job: use it.
2. **Otherwise `process_root`** in `~/.rollup-local.json`, the one per-machine settings file every Rollup
   skill reads (also `ROLLUP_PROCESS_ROOT` as an environment variable).
3. **Still unknown:** ask the user once where guest intro projects should live, then save the answer so no
   later session asks again:
   `python -c "import json,os,sys;p=os.path.expanduser('~/.rollup-local.json');d=json.load(open(p)) if os.path.exists(p) else {};d['process_root']=sys.argv[1];json.dump(d,open(p,'w'),indent=2)" "<their folder>"`

Inside it, one self-contained folder per guest, `<process root>/<Guest>/`, laid out as in
"Project folder" below (sources, transcript, project files, `intros/` deliverables). If the guest's
source video already sits in such a folder, that folder is the project.
Venvs, model caches and toolchains go in the project folder too, never in the skill or the user profile.
Say the folder you used in your reply.

## Read first (this skill is the picture layer only)

Everything editorial lives in the kit. Before choosing a single line, read, in `rollup-cold-intro/`:

| Kit file | What you need from it |
|---|---|
| `SKILL.md` | procedure 1-10, B2 house style, the **seven gates**, framing + sound contracts |
| `RULES.md` | running rules (read before selecting lines and again before QC) |
| `references/line-selection.md` | the hook bar, scoring, stranger test, out-points |
| `references/pipeline.md` | the `sets.json` format (pieces, `*claim*` words, `cards`, `avoid`, `who`) |
| `references/qc.md` | how each gate is measured |
| `references/soundtracks.md` | the eight music cues and how to pick one |

The non-negotiables, so nothing is missed (details in the kit):

- **B2 house style** is the default: music only, no logo / end card / sting, 1 s black tail,
  ~30-34 s total (this skill accepts 20-34 s and `prep` WARNs outside that window).
- **Structure (rule 046):** both hosts present = guest, Andy, Robbie, guest; one host = guest,
  host, guest. The guest always opens; never two consecutive beats by the same speaker. The user
  confirms which hosts are present.
- **Every line** is a complete, stand-alone sentence with hook value >= 4/5 (rule 045); guest
  beats >= 5.0 s; no fillers / stutters / doubled words / pauses > 0.35 s (cut them out with
  `pieces`, up to 10 per beat); in- and out-points from the waveform, never SRT or ASR times
  (rules 027, 044, 054: `end_margin_ms >= 40`). Three versions = three different hook types.
- **Seven gates** on the delivered file: 1 loudness -14 LUFS +-0.5 / TP <= -1.0; 2 every word on
  screen; 3 no type over a face; 4 the person on screen is the speaker; 5 no filler / gap > 0.35 s
  / stray word; 6 re-transcribe + diff + `glossary.py`; 7 hook compliance (price / returns
  claims need a backup line). `introkit qc` measures 1-6 (FORMAT, AUDIO, FRAMING, SPEECH, advisory
  SPEAKER); 7 is editorial and goes in `LINE_SETS.md`.
- **Transcripts:** use the one next to the video for selection; never re-transcribe the whole file.
  SRT times are not cut points. For a chosen window, time words with `introkit transcribe --start S
  --dur D` (Whisper large-v3-turbo, CUDA float16) and the waveform; `assemble` / `vet` / `retime`
  then time every piece on padded-span ASR.
- **Music:** pick a cue per version by story (`--music` on `assemble`, or on `remokit build`).
- **Outputs:** `<guest folder>/intros/<prefix>_<SET>_original_RX.mp4` (kit name + this skill's
  `--suffix`), never overwritten (`_v2` ...); scratch in `intros/work/`; `LINE_SETS.md`,
  `CUTLIST.md` (source timecode `HH:MM:SS:FF` per clip), `QC_REPORT.md` beside the finals.

## Project folder (operator requirement, 2026-12-07)

Every guest is its own self-contained project folder, created **before** anything is
installed or transcribed. Never work in a shared parent such as `Process\` with loose videos.

```
<Process>\<Guest Name>\              e.g. Process\Jane Doe\
├── README.md                        what is where (write it; template below)
├── source\                          the raw recording, never modified
├── transcript\                      full-file transcript + speakers, signals, scan-defects
├── intros\                          DELIVERABLES: finals + LINE_SETS / CUTLIST / QC_REPORT
│   └── work\                        sets.json, project_X / words_X, caches, Remotion scratch
└── .rollup-env\cold-intro\          isolated uv toolchain for THIS guest (delete = uninstall)
```

1. **Folder first.** `mkdir "<Process>\<Guest>\{source,transcript,intros\work}"`, move the
   recording into `source\`. If the operator drops the video in `Process\`, move it; do not
   copy (1+ GB). A file "busy" error means one of your own ffmpeg reads is still open.
2. **Isolated uv venv in the guest folder.** Run the kit setup with the guest folder as the
   work root, and with no `ROLLUP_ENV_HOME` / `ROLLUP_INTRO_HOME` pinning a shared env:
   ```
   $env:ROLLUP_WORK_DIR = '<Process>\<Guest>'
   powershell -ExecutionPolicy Bypass -File <kit>\setup.ps1 -Work '<Process>\<Guest>'
   ```
   uv, a uv-managed CPython 3.11, the venv (CUDA torch on NVIDIA), Whisper large-v3-turbo and
   Real-ESRGAN land in `<Guest>\.rollup-env\cold-intro\`. Set `ROLLUP_WORK_DIR` the same way
   for every later kit / remokit command so they pick this venv up.
3. **Do not download twice, and never share files between guests (operator rule, 2026-12-09).**
   If a usable env (uv `cache\`, `python\`, `hf\` with the Whisper weights, `models\`) exists in
   another guest folder, **copy** those four folders into the new guest's
   `.rollup-env\cold-intro\` (real copies, never hard links or junctions: skip uv's
   `python\cpython-*-none` junction, it is recreated), then run setup with
   `UV_LINK_MODE=copy` so the new venv shares no file with the old guest. Never copy a `venv\`
   (on Windows it stores its base Python's absolute path: "uv trampoline failed"). Check: no
   file in the new env shares an inode with the old one.
4. **Deliverables stay at the top.** The kit defaults finals to `<source folder>\intros`,
   which would be `source\intros\` here. Put an **absolute** `"out_dir": "<Process>\\<Guest>\\intros"`
   in `sets.json` (a relative one resolves against the project file in `intros\work\`).
   Run `transcribe --out "<Guest>\transcript\"` and `scan-defects --json "<Guest>\transcript\defects.json"`.
5. **README.md** in the guest folder: the tree above with one line per folder, the hosts the
   operator confirmed, and the toolchain line (where the venv is, how to uninstall).

## Requirements (one-time per guest folder)

- The kit set up **in the guest folder** (above): remokit re-runs itself inside that venv
  (numpy, Pillow, ffmpeg).
- **Node.js 18+** (`node -v`). The first remokit run does `npm ci` in `remotion/` and Remotion
  fetches its own headless Chrome. Offline / locked-down machine: pass
  `--browser "C:\Program Files\Google\Chrome\Application\chrome.exe"` (or `REMOKIT_BROWSER`).
- Fonts ship in `assets/fonts/` (SIL OFL): Archivo variable, Instrument Serif Italic,
  JetBrains Mono variable. Nothing to install.

## Procedure

0. **Project folder + guest venv** (section above): folder tree, recording in `source\`,
   kit setup with `-Work <guest folder>`, `README.md`, absolute `out_dir` in `sets.json`.
   **Then run `python scripts/srcfix.py check source\<file>.mp4`** (2026-12-07). Some exports stamp
   frames in clusters (4 frames 1 tick apart, then a jump). A player shows them fine, but the kit's
   constant-rate segment cut keeps 1 frame in 4, so the people move at about 7.5 fps while the Remotion captions stay
   smooth. No output gate catches it. On `CLUSTERED`, run `srcfix.py fix`: it re-stamps losslessly
   (PyAV packet copy: pts = each frame's display rank on a clean grid, dts = decode index − B-frame delay, audio untouched;
   verifies every frame decodes and the decoded picture sequence is hash-identical to the source)
   to `<file>_fixedts.mp4`. Point `sets.json` src at that file; the transcript times stay valid.
1. **Kit steps 1–7b exactly as the kit's SKILL.md says** (probe, scan-defects, lines, confirm
   hosts, assemble, vet `--write`, `frame`, caption_fit, retime). You need
   `project_X.framed.json` + `words_X.json`. Line kinds keep their meaning: `playfair` = voice,
   `anton` = claim, `*word*`/`gold` = highlight bar, `barlow` = support.
   - `sets.json` `cards`: `name` (list of lines, e.g. `["ANDY", "TANG"]`), `title` (from the
     chyron), and for the speaker tags `hosts` (`{"andy": "Andy", "robbie": "Robbie"}`; the keys
     match each beat's `who`). Without `hosts` the rule-046 keys `andy` / `robbie` still show
     ANDY / ROBBIE; a bare `who: "host"` needs `cards.host` (or one entry in `hosts`).
   - `frame` reports `NO PLACEMENT` when the face sits against an `avoid` rect: set that shot's
     `crop_x/crop_y/crop_w/crop_h` + `push` + `side` + `maxw` by hand (face at ~0.30 W, crop
     bottom above the chyron) and note it in the QC report.
2. **Look-check (seconds, no full render):**
   ```
   python scripts/remokit.py stills --project P.framed.json --words words_X.json --at 0.2,3.5,8.3,12
   ```
   Stills land in `<out>/work/<name>/remotion/stills/` (one scratch folder per version). Check: type never touches the face, highlight
   bars clear of the face, name tag clear of broadcast furniture.
3. **Build once:**
   ```
   python scripts/remokit.py build --project P.framed.json --words words_X.json
   ```
   prep (frame-exact source segments, layout, scrims, music envelope) → Remotion picture →
   kit audio + AAC remaster → mux. Deliverable: `<guest folder>/intros/<name>_RX.mp4` (via `out_dir`), never
   overwritten (`_RX_v2`, `_RX_v3` …). Report the path as soon as it exists.
4. **QC with the kit, unchanged:** `introkit.py qc --final … --project P.framed.json --words …`,
   then `introkit.py edges …` and `scripts/glossary.py`. All seven kit gates apply.

Full chain for one version (Windows, from the kit folder, `ROLLUP_WORK_DIR` = the guest folder
`G`; `SRC` = `G\source\<video>.mp4`; `W` = `G\intros\work`):
```
python scripts\introkit.py scan-defects --src SRC --json G\transcript\defects.json
python scripts\introkit.py assemble --sets W\sets.json --set A --structure guest,andy,robbie,guest --music dispatch
python scripts\introkit.py vet --project W\project_A.json --words W\words_A.json --write
python scripts\introkit.py frame --project W\project_A.json                 # -> project_A.framed.json
python scripts\caption_fit.py heads/solve ...                               # kit step 7b (optional on this path, see below)
python scripts\introkit.py retime --project W\project_A.framed.json --words W\words_A.json
python <this skill>\scripts\remokit.py stills --project W\project_A.framed.json --words W\words_A.json --at ...
python <this skill>\scripts\remokit.py build  --project W\project_A.framed.json --words W\words_A.json
python scripts\introkit.py qc --final <final> --project W\project_A.framed.json --words W\words_A.json --out W\qc_A.json
python scripts\introkit.py edges --final <final> --project W\project_A.framed.json --words W\words_A.json
python scripts\glossary.py W\words_A.json --project W\project_A.framed.json   # names: cards spelling wins (rule 061)
```
Versions are independent (own `project_X` / `words_X`, own scratch `<out>/work/<name>/`), so
A / B / C can be built in parallel on one GPU.

Caption sizes: remokit solves the claim size itself (one size for the whole intro, rule 050,
largest that fits every shot's `maxw` with the width axis flexing to 72) and scales the voice
from `caption_size_playfair`. `caption_fit.py solve` values are honoured when present; its
`heads` step needs a kit `base.mp4`, so on this path the stills look-check is the clearance check.

Options: `--intensity 0..1.5` (motion strength, default 1), `--grain 0..0.1` (default 0.035,
0 = off), `--impact-sfx` (kit boom on every cut; B2 default is music only), `--suffix`,
`--music CUE`, `--concurrency N|N%`, `--gl` (default `angle` on Windows), `--browser`,
`--fonts DIR` (replacement copies of the three Remotion faces, same file names, used for both
the PIL layout and the browser; missing ones fall back to `assets/fonts/`), `--out`.
Partial runs: `prep`, `render`, `audio`, `mux`.

Calm-plate switches (all off by default; the house look below turns all four on):

| Flag | Removes | Keeps |
|---|---|---|
| `--steady` | the 3 % plate kick on each highlight landing and the music-onset pulse | shot entries, slice cuts, any scripted `push` |
| `--plain-jumps` | the settle-in zoom + light pass on jump cuts inside one speaker's run | each person's first entry, slice cuts between people |
| `--hold-tags` | the speaker tag re-typing on every jump-cut piece; it types on once per same-speaker run and holds | tag on each new speaker |
| `--no-sweep` | the diagonal warm light pass across the plate at shot entry (all shots) | slice cuts, the caption sheen on highlight bars |

### House look (operator-approved default for Rollup deliveries, Andy Tang D11, 2026-12-04)

The operator rejected camera zooms, beat pulses, the diagonal light pass and re-typing tags as
distracting while someone talks. Unless the brief asks for the energetic look, build with:

```
python scripts/remokit.py build --project P.framed.json --words words_X.json --steady --hold-tags --plain-jumps --no-sweep
```

and, in the framed project, before building:

- **One locked crop per speaker run.** Every clip of the same `who` in a run shares one
  `crop_x/crop_y/crop_w/crop_h`, `side` and `maxw`; set `push: null` on **every** clip (guest
  shots too). `frame` picks a crop per shot, which reads as a camera reframe on each jump cut;
  override it. Choose the crop from stills sampled across the whole run so gestures and head
  movement stay inside the frame.
- **Captions on the side away from the face.** With the face in the left third, `side: right`
  and narrow `maxw` (~760) so the text box (`W - 96 - maxw - 48`) clears the face; check with
  `stills`.
- **Operator-supplied crops:** if the operator sends a cropped snapshot, find its exact source
  rect by template matching it against the full frame (pixel-exact, e.g. 608/64/1301x732) and
  use it as given. Do not round it to the project crop.
- **Prove it:** besides the kit QC, measure frame-to-frame change on a static background patch
  per speaker run (should be grain level, ~1-5 on 0-255), and grab the tag area either side of
  every jump cut (it should be identical).
- **Neighbour treatment = the house gradient (operator: "I loved the transparent to black gradient
  you used, make sure that is now the standard", 2026-12-07, reference: Kyle Samani B `_RX_v2`).**
  Wherever a second person must be hidden, the frame goes **clear at the speaker → progressively
  blurred and darker → dark** on the caption side. Never a solid black half, never a single
  sharp→blurred cross-fade, never a linear or sub-320 px ramp. Exact recipe, all defaults (no flags needed):
  `standframe.py` matte `{mode: "defocus", curve: "smooth", feather: 320–560 px from the speaker's
  face margin to 60 px before the neighbour's face, blur: 46, dim: 0.42, layers: 4}`, rendered by remokit/Clip as
  4 stacked plate copies (blur 7 / 17 / 31 / 46 px, brightness ×0.86 / 0.71 / 0.57 / 0.42), each
  fading in over its own band, under the design-system scrim. remokit treats any matte without a
  `mode` as this look. `mode: "black"` exists only for a source where blur still leaves a
  recognisable face (qc framing will say so).
- **Stitch with the default hook overlap: no black frames between the intro and the bumper** (operator, 2026-12-07). The bumper starts on the cut to black and the music's ring-out plays under it; never pass `--hook-overlap 0`. Use the interview's `_fixedts` file if `srcfix.py` repaired it, and only after its frame-hash check passed. The first Annex-B/genpts repair lost 3 head frames, which stitch's frame-count gate caught.
- **Stitch:** the hook comes out of the kit at -14 LUFS; stitch with `stitch.py ... --level off`
  and a subscribe clip already gained to match (e.g. `subscribe_gain-1.27dB.mp4`). Otherwise the
  default `--level segment` turns the hook down ~6 dB.

### Standing rows (operator approval 2026-12-07, Kyle Samani at Breakpoint)

Two or more people standing shoulder to shoulder, one handheld camera, no camera cuts. The kit's
side planner fails here, measured on Kyle Samani (3 people in a row): it framed the **wrong person**
on 3 of 3 middle-host shots (its mouth check picked a neighbour), zoomed to 2.4x (800x450 blown up,
soft) to push neighbours out, drew a full-width matte on one shot and placed none on another. Use
`scripts/standframe.py` **after** `frame` (it overwrites only the crop keys):

```
python scripts/standframe.py --project P.framed.json --row guest,andy,robbie --text-side guest=right,andy=left,robbie=left
```

| Rule | Why |
|---|---|
| **Identity = left-to-right order** of the row (`--row`), confirmed from the audio once (name mentions + diarization + one frame per host monologue) | the order never changes while the camera pans; the mouth check is unreliable at this distance |
| **Zoom 1.25-1.9x, face box ~0.30 H** (chest-up, rule 048 spirit) | sharp picture; 2.4x is visibly soft on 1080p |
| **Neighbour hidden by a DEFOCUS matte** on the caption side (default `matte.mode: "defocus"`). Operator 2026-12-07: "You went too harsh with the black gradient" / "a small area with a transparent grey to black and then half the screen black". The ramp (smootherstep, starts at the speaker's face margin, runs to `nb_pad` before the neighbour's face, **320**–560 px) masks a **progressive defocus**: 4 stacked copies of the plate, blur 7 → 17 → 31 → 46 px and brightness ×0.86 → ×0.42, each fading in over its own band. Operator on B Robbie, 2026-12-07: "the blur gradient looks weird". A single sharp→blurred cross-fade shows a double image (sharp + blurred sleeve) and a fog band at the speaker's nose; progressive blur grows with distance like real depth of field. All of it is drawn under the scrim. The room light carries across the frame and the neighbour becomes an unreadable out-of-focus shape. **Never paint half the frame solid black** (`--matte-mode black` exists only for a source where blur still shows a face) | captions sit on the scrim over a dim defocused room; qc framing confirms no recognisable second face. This replaces the seated "never a matte" rule for standing rows only |
| **Text toward the side the speaker faces** (guest at the end of the row faces in; hosts face the guest) | look-room |
| **One locked crop per run; per piece when the camera drifts** (one crop reaching < 0.85 of the target zoom) | the source camera moves; pieces are already audio jump cuts, so a new locked crop per piece reads as a cut, not a move. Measured: Kyle button 1.39x -> 1.81 / 1.90 / 1.86x |
| `allow_extra_faces: true` in sets.json | partial neighbours at the frame edge are a standing fact (rule 053) |
| Check every run with `stills` before the build; a narrow `maxw` (620 floor) can stack 6 rows into the speaker tag: re-page that shot's `lines` (balanced, no orphan word) | measured on Kyle C shot 9 |

### Known kit false positive: `vet --write` "collapsed repeat (energy)"

On fast fluent speech the energy detector reads syllable bursts as a doubled phrase and `--write`
moves the **in-point into the middle of the line** (measured: "Hyperliquid" cut to 4 frames, "Now when
you send a" and "Our stated" removed) and drops those caption words. When both vet ASR passes show
the clean script, it is a false positive: snapshot the project + words right after `assemble`, run
`vet --write` (keep its measured outs and B5 envelopes), then restore the in-points and the dropped
words from the snapshot, `retime`, and re-run `vet` without `--write`. `vet` does **not** overwrite an
existing `.pre_vet.json`, so never restore from that file after a second run. Confirm every in/out
you keep on the 10 ms envelope (dip at the room floor), not on ASR.

### Music is back-timed: the track's ending is the intro's ending (operator rule, 2026-12-07)

> "It is fundamental that music ends with the end of the intro. The end of the tracks is the climax."
> "You can trim the beginning of the soundtrack, never from the ending."

The kit used to play the bed from 0:00 and cut it off at the intro's length, so the last 5–12 s of
every 34–38 s cue (the climax) was never heard, and the bed was faded out under the end black. Now:
run **`python scripts/backtime.py --project P.framed.json`** after `standframe` and repage, before `build`. It:

- measures the cue's **final hit** (strongest 60 ms level step near the loudest moment of the last
  5 s; SIGNAL cues: pursuit 34.20, broadcast 32.00, dispatch 35.72) and puts it **on the cut to black**
  after the last word;
- sets `music_offset` = hit − cut, so **only the head of the track is trimmed**;
- sizes the final black to run from the hit to the **track's last sample** (about 2.0–2.2 s on the SIGNAL cues;
  B2's 1 s tail gives way to this rule) and sets `music_fade_out: false`, so the track's own decay is the fade;
- sets `music_hit_at` and `duck_hold` = last clip only (both matter only with `music_steady: false`).

`introkit stage_audio` reads `music_offset` (negative = leading silence), and `remokit` passes it to
the beat/onset envelope, so the slice cuts follow the music actually heard. Check every delivered file with
`python scripts/endcheck.py FINAL.mp4 P.framed.json` (lag about 0 ms, last frame = cue length) and
`python scripts/cadence.py FINAL.mp4 0.2 4 X Y W H` on a speaker (about 30 distinct pictures/s).

### Edge lessons (Kyle Samani, 2026-12-07): measured, not guessed

| Symptom | What it really was | What to do |
|---|---|---|
| `qc` speech FAIL "last word clipped −175 ms" on a word whose cut sits in a 20–40 ms dip | the "acoustic end" is the **next** word (a cut filler: "Hyperliquid is \| like"): the dip is shorter than qc's 60 ms window | check the transcript word after the out + the 10 ms envelope; if the suggested out lands at the end of the filler, keep the cut and record it as a measured false positive in QC_REPORT (do not apply the suggestion: it puts the filler back) |
| `qc` framing FAIL "2 faces" on one sampled frame of a matted standing shot | YuNet scoring a **caption key-word pill** (0.46–0.58) inside the black matte | detect on the flagged frame at 1.0 / 0.5 scale; if the second box sits on the caption and a contrast-boosted crop of the matte shows no person, record it as a false positive. Never turn on `allow_extra_faces` to silence it: that flag hides real neighbours |
| B5 / `tail_env` extension pulls in the next word | coarticulated next word with no floor dip | clamp the out to the envelope dip (`python scripts/restore_ins.py --project P --clamp I=OUT`), **then prove it with `cuttest.py`** (next row) |
| a hand-clamped out clips the word (Eli A, 2026-12-08: "How legitimate is a new compa-") | the −36 dB "dip" was the /p/ closure INSIDE "com-p-any"; vet/qc ASR fill in clipped endings (Whisper printed "company" p 0.93 on the clipped cut), so every gate passed | **never keep an out you moved by hand without `python scripts/cuttest.py --project P --words W I=T1,T2,…`**: it transcribes the exact cut with the build's fade and requires the caption's last word at p ≥ 0.95, nothing after it, AND the cut on the envelope dip (within 3 dB of the quietest 10 ms in ±60 ms). Keep the earliest **OK**. LOUD = mid-phoneme ("company" p 1.00 with the cut inside "-ny" at −17 dB), CLIPPED = later, NEXT = earlier |
| head starts on a stop release ("like it \| stress-tested": 10 ms dip at −28 dB, three ASR passes hear "breast" / "fresh") | no clean entry exists | drop or restructure the piece; do not ship a mushy consonant |
| button sounds unfinished ("…you're just seeing the fruits of these come together.") | the transcript line broke where the speaker did **not** stop: the next words follow with no pause and the pitch is still up (mid-sentence) | end on the speaker's real sentence end: the next pause ≥ 0.5 s at the room floor followed by a speaker change or a new thought (B: extended to "…everything magically works together." 1245.90, with a clamp because a sound starts at 1246.00). Read the words AFTER the out in the transcript before locking any button |
| filler gliding into the word ("uh-launches", continuous voicing) | Whisper folds the filler into the word's timing (rule 018) | find the lateral/nasal minimum on the 10 ms envelope, then confirm candidates with **filler-primed** ASR (`initial_prompt="Um, uh, so, like, you know"`, `vad_filter=False`, 0.4 s silence pad): take the first in-point where no filler is heard |
| stray capitals mid-caption ("the casino Funds the research Lab.") | `assemble` used to bake page-start capitals into words.json, then framing (`maxw`) re-flowed the pages | fixed in the bundled `sidekit.py`: words keep the script's case, page starts are capitalised at draw time (`caption_capitalise`, default true; set it false when pages break mid-sentence). On older words.json, restore the case from the sets.json text |

### Broadcast composites: two hosts in boxes beside the guest (Illia Polosukhin, 2026-12-09)

The Rollup's AI SUPERCYCLE stream switches between three layouts: **COMPOSITE** (host boxes on
the left, the guest in a large panel), **GUEST-FULL** and **HOST-FULL** (one person fills the
frame), always with the ON AIR bug, a "Powered by" bug top-right, an EP tag and a chyron
+ ticker along the bottom.

| Rule | Why |
|---|---|
| **Hosts are identified by voiceprint** against a confirmed earlier episode (cosine within ~0.85-0.97, across ~0.25), then by box position; **never by mouth motion** (operator, 2026-12-09) | a mouth check on a badly encoded stream named the wrong host once; it is not a check |
| **Split a beat at every programme cut**, frame-exact (the first frame of the new layout is the next piece's `src_in`), and lock a crop per layout run | one crop cannot hold across a layout switch; the cut inside the piece reads as a broadcast cut anyway |
| **Hand crops with `frame_lock: true` on every shot**: inside a host box (≈3.8x, kept 3-4 px inside the box border); composite guest = the big panel only; full layouts = above the EP tag/chyron and clear of the top-right bug (a full-layout crop that must reach lower starts right of the EP tag and below the bug: e.g. x 424, y 62, 1312x738) | `introkit frame` refuses most of these ("NO PLACEMENT": face too close to the frame or the `avoid` rects) and its auto pick uses a mouth check |
| Caption side/width from the face's 10th-90th percentile x on screen, not its max | one gesture or a second detection widens the max and leaves no room for type |
| Check the mouth stays inside every crop (YuNet mouth landmarks <= 0.92 of crop height) | a host leaning in on a full layout drops his mouth under the chyron edge |
| A caption page that reaches the speaker tag (4 tall lines on a narrow side) means the line is too long for the shot: **trim the line**, do not shrink the type | C: "There's all kinds of different vulnerabilities," collided with ROBBIE / HOST; starting at "AI accelerates…" fixed the tag, the 6 s host cap and a looking-down shot |

### Close-up broadcast sources: placed plate + blur fill (operator, 2026-12-09, Illia v2)

Operator review of Illia v1: "too many unnecessary cuts in the same segment, faces too zoomed in, unfinished
sentences and words, faces centered instead of on the side". The fix, chosen by the operator from a framing
sheet: **widest clean framing, face to one side, the opposite side filled with a gradient blur to keep 16:9.**

- **Beats are whole sentences in one continuous take.** A cut inside a beat is allowed only to remove a filler
  or hesitation ("a, uh, a"; a 1-2 s "um"), or where the broadcast itself switches layout (split the piece on
  that exact frame with `fade_ms: 0` on the first part, so the audio runs straight through). Never stitch half
  sentences. Pick lines from the transcript tagged with the layout (`look/srt_layout.txt`), so a beat sits
  in a layout whose clean region frames well. If a line's last word runs into the next speaker (Andy
  "...quantum hacked today" under a second voice), drop the line rather than clip it.
- **Placed plate** (`shot.place = {x, fill, feather, blur, dim}`, Remotion `PlacedPlate`): `crop_*` is the
  CLEAN source region (no ON AIR / sponsor bug / EP tag / chyron; any aspect), drawn at height-fill zoom
  `H / crop_h` from output x `place.x`; the uncovered side is a blurred (48 px), dimmed (0.5) stretch of the
  same region, joined by a `feather` px (240) gradient seam. Faces at 0.665 W (guest, text left) or 0.335 W
  (hosts, text right); the plate is clamped so the face side never shows a gap; text width = face edge
  (p10/p90 of the face box over the shot) minus margins. One placement per run of pieces from the same take.
  Illia measured: panel 658,59 1244x743 (1.45x), full layouts 424,64 1496x734 (1.47x), Andy's box
  12,59 622x335 (3.22x).
- **Run `scripts/place.py`** after `assemble` (in the project env): it classifies each shot's layout from one
  grey patch, frames it on the clean region, and writes `project_X.framed.json`. Its config is `sets.json`
  `"place"` (layouts, clean regions, classifier thresholds, face x, feather/blur/dim; see the script header).
- **Same face size across a layout switch** (operator, Illia A v2: "the last zoom in the last segment of
  Illia was unnecessary"): when the broadcast cuts from the panel to the guest's own camera mid-sentence, the
  face jumped 600 -> 746 px and read as a punch-in. `place.py` matches it: the bigger side drops to its tall
  clean region (`"<region>_tall"`, e.g. full 424,0 1186x798, allowed only where it stays clean), the smaller
  side tightens to the same face height at the same screen height (Illia A: 686 px both sides). Tolerance
  `match_tol` 6 %.
- **A host beat must be a complete thought** (operator, Illia A v2: Andy's "...Or an AI, yet." "feels
  incomplete"): end on the question or claim the line sets up, not on a tag. Andy now runs to "...this 51%
  attack - are we gonna see that?" (one filler cut). Prefer 6-8 s over a clipped 5 s line.
- **QC artifacts** (contact sheet, waveform) go to `intros/work/qc/`, never beside the finals.
- **No upscaler** on these builds (operator, 2026-12-09: "Do not use upscaler"): pass `--no-upscale`;
  placed-plate shots are never upscaled anyway.

### Every zoomed shot is upscaled (kit rule 037, on the Remotion path since 2026-12-09)

`remokit prep` runs the kit's house Real-ESRGAN (`upscale.process_shot`: realesr-general-x4v3 +
wdn at denoise 0.5, fp16 CUDA) on every clip zoomed past `upscale.MIN_ZOOM` (1.15x): the region its
crop (and push) shows, plus a settle-in margin, from the frame-exact segment, rendered at its
on-screen size. The shot's rects are remapped into the plate, so framing is identical and only
the pixels change (checked on Illia A: same crop, crisper hair/eyes). It caches by segment + crop.
`--no-upscale` or `REMOKIT_NO_UPSCALE=1` turns it off; a missing torch/weights prints a WARN and
ships the plain plate. Before 2026-12-09 remokit silently skipped this rule.

### Join tests on the real mix (Illia, 2026-12-09)

After `vet` and the hand clamps, render the mix alone (`remokit audio --project P --words W`,
writes `work/<name>/audio/mix_master_tp.m4a`; `introkit build --audio-only` only prints levels)
and transcribe it whole (Whisper large-v3-turbo, VAD off, filler-primed prompt). Every word that
is not in the script is a join to test with `cuttest.py --in` / outs: in Illia's first mix that
found a clipped "part" (out 0.3 s early), four lead-ins ("and", "So,", "actually", "so") and a
"you know". The music tail can hide the final words from a whole-mix ASR; test the last out with
`cuttest.py` instead. A cut that stays LOUD at ≤ −45 dB with the last word at p ≥ 0.95 is the room
floor, accept it and note it in QC_REPORT.

**A cut on a loud dip is not an end (Illia A v3, 2026-12-09).** `cuttest` judged "attack" OK at a
-15 dB local dip; QC then measured the out 220 ms before the acoustic end and the /k/ release was gone.
`cuttest` now calls any otherwise-OK cut above `--max-cut-db` (-36 dB) **TAIL**: move later to the room
floor. Re-test every out after any rule change; Illia's re-test found three more (B "privately" -22 dB,
B "effectively" running into "a, uh, a", C "cracking" -33 dB). When a word runs straight into a filler
("effectively a, uh, a place"), keep the first function word and cut to the content word
("effectively a | place"), out and in both on the room floor; judge the in-point on the whole mix,
since a bare first word reads p 0.1 out of context.

`cards.portrait_image` (kit rule 016) belongs to the kit's PIL title card only; the Remotion
title card is drawn over live footage of the first guest clip by design, so remokit prints a
note and ignores it. The kit's PIL faces (`fonts_dir`: Anton / Playfair / Barlow) are likewise
not used here.

## GPU (use it whenever it is faster; rule 049)

| Stage | Device |
|---|---|
| `transcribe` / `assemble` / `vet` / `retime` / `qc` speech ASR | Whisper large-v3-turbo on CUDA float16 (kit `--device auto`) |
| source decode for segments, kit frame / qc | `-hwaccel cuda` (kit self-test, CPU fallback) |
| frame-exact source segments (intermediate) | `h264_nvenc` constant QP 12 when the kit's self-test passed NVENC, else libx264 CRF 12 (`REMOKIT_NO_NVENC=1` forces x264) |
| Remotion picture | Chrome GPU via `--gl angle` (default on Windows; `--gl swiftshader` = CPU); `--concurrency` 4-8 on an 8-core / 12 GB card, lower when several versions render at once |
| deliverable | **libx264 CRF 15** in `mux` (the kit's portable spec, BT.709 VUI, SAR 1:1, faststart), audio copied |

`introkit.py hw` prints which tiers passed. `nvidia-smi` while rendering should show
`chrome.exe` / `ffmpeg.exe` / `python.exe` on the GPU.

## Design system (Remotion edition)

**Kept from the kit:** zoomed face from `frame` (head high, 25 % / 75 % placement), captions on
the opposite side on a **black gradient scrim** (deeper and wider than the kit's), one size per
family for the whole intro, word-boundary wraps inside `maxw`, per-word timing on the spoken
onset, page reveal 40 ms early, face-anchored push-in.

**New:**

| Element | Treatment |
|---|---|
| Claim (`anton`) | **Archivo Black, expanded** (wght 900, wdth 125). Born at wght 160 / narrow, swells to full weight and width while it rises with one overshoot; a key-coloured outline echo blasts outward and dies; hard key-coloured offset shadow. Long words flex the **width axis** (down to 72) to fit `maxw` — the size never shrinks per line (rule 050). |
| Highlight (`gold` word) | Same birth, then a **solid colour bar** slams across behind it (from the outer edge) and the word **knocks out to ink black**; one sheen pass. The plate kicks out 3 % on the landing (off with `--steady`). |
| Voice (`playfair`) | **Instrument Serif Italic**, letters written on one by one out of soft focus, tinted with the shot's key colour. |
| Support (`barlow`) | Archivo SemiBold caps in the key colour, wiped up out of the baseline. |
| Page change | previous page lifts 22 % of a line, blurs and fades in 7 frames, word by word. |
| Colour | Palette `#FF3D8B #2EE6FF #C8FF3A #F2B53A #A07CFF #FF7A2F`. Each clip gets a key + partner colour (cycled by clip order); highlight bars alternate key/partner by page. Gold `#F2B53A` stays the brand accent on cards. |
| Speaker tag | JetBrains Mono, typed on at the top of the text side with a block cursor: guest name + title on the first guest shot (`cards.name` / `cards.title`), host **name** (`cards.hosts[who]`, else ANDY / ROBBIE from the `who` key) + "HOST, THE ROLLUP" on that host's first shot; later shots show the name only. |
| Shot entry | the plate settles from 5.5 % wider (zoom-out only) with one warm light pass (`--no-sweep` drops the pass, `--plain-jumps` drops both on same-speaker jump cuts). The very first shot of the open **tears open from a key-coloured horizontal line (8-frame iris)** instead of the 9-strip slice used on cuts: the kit's FRAMING gate samples frames 0, 3, 6 … of every shot and needs exactly one whole face, which nine flying strips would break. |
| Cuts (the kit's black gaps) | **slice cut**: the outgoing frame (with its captions) splits into 9 uneven strips that fire off in alternating directions with motion blur and coloured leading edges; the incoming first frame slices in to land exactly on the cut. Final tail slices out, then clean black for the music fade. |
| Title card (`card` shots) | live, darkened footage of the first guest clip (its verified framing), name morphing hairline → expanded black letter by letter on the text side, title typed in mono gold. |
| End card (`end`) | logo forged out of blur and light, one sweep, mono tagline. |
| Texture | fine animated monochrome grain (no tint, no grade). |

## Safety invariants (why the impact moves cannot break the kit's gates)

- **Camera moves only zoom OUT** from the crop `frame` verified (`widenRect`): a wider crop
  contains the face box and its margins. No zoom-in, no shake. Shots with a `matte` (second
  person hidden) get no camera moves at all.
- **Type grows away from the face**: claims are born narrower than their final width and never
  exceed their solved ink box; outline echoes scale about the face-side edge; bars are padded
  by ≤ 0.11 em, inside the 48 px `maxw` gap.
- Caption layout is solved in Python with PIL on the **same font files and variation axes** the
  browser renders, so `maxw` and the face clearance hold.
- Picture timeline = the kit's shot list frame for frame (segments are cut with the kit's
  accurate seek and asserted frame-exact); audio is the kit's own mix, muxed by copy.

## Files

| Path | What |
|---|---|
| `scripts/remokit.py` | prep / render / audio / mux / build / stills |
| `scripts/endcheck.py` | delivered-file check of the music ending: cross-correlates the music-only tail with the cue (lag ≈ 0 ms, last frame = cue's last sample, level step at the cut) |
| `scripts/cadence.py` | motion check on a delivered file: distinct pictures/s in a region (≈ 30 = smooth; ≈ 7.5 = clustered-timestamp source, run `srcfix.py`) |
| `scripts/cuttest.py` | ASR + envelope test of candidate outs (or `--in` in-points) on the exact cut: OK / LOUD / CLIPPED / NEXT, keeps the earliest OK |
| `scripts/restore_ins.py` | undo the `vet --write` collapsed-repeat false positive from the post-assemble snapshot (`--from`, `--from-words`), and `--clamp I=OUT`; backs up every file it changes |
| `rollup-cold-intro/` | **the bundled kit** (editorial, audio, QC, setup, music cues, SFX, fonts, YuNet). Its own `SKILL.md`, `RULES.md` and `references/` are the editorial rulebook |
| `scripts/backtime.py` | back-times the bed: final hit on the cut to black, track's last sample on the last frame, head-only trim, no end fade |
| `scripts/srcfix.py` | source timestamp check (clustered PTS = choppy people, smooth text) + lossless re-stamp to `_fixedts.mp4` |
| `scripts/standframe.py` | crop / side / maxw / matte for standing rows (identity by row order, defocus neighbour matte: blurred + dimmed plate behind a 160–560 px smootherstep mask, per-piece crops on camera drift) |
| `remotion/src/` | `Intro` (timeline), `Clip` (plate, scrim, matte), `Captions`, `Tag`, `Cut` + `Slices`, `TitleCard`, `EndCard`, `Grain` — all sized from the composition (`fps` / `width` / `height` from the framed project), no hardcoded 1920×1080 |
| `remotion/tools/stills.mjs` | many stills from one bundle |
| `assets/fonts/` | Archivo, Instrument Serif, JetBrains Mono + OFL licences |
| `references/props.md` | the props contract between remokit and Remotion |

## Troubleshooting

- `error: uv trampoline failed to spawn Python child process` (any kit command) → the project
  folder was copied / moved and the env still points at the old Python. Repair in place, no
  reinstall: `uv venv --python <work>\.rollup-env\cold-intro\python\cpython-3.11.<n>-windows-x86_64-none\python.exe
  --allow-existing --prompt rollup-intro <work>\.rollup-env\cold-intro\venv` (keeps every package).
- `WARN timeline … outside the 20-34 s` → re-pick or trim spans in `sets.json`; never pad.
- `WARN shot N: who='host' with no host name` → add `cards.hosts` / `cards.host` to sets.json.

- `npm` / `npx` not found → install Node 18+; re-run.
- Remotion cannot download Chrome → `--browser <chrome.exe>`.
- Slow render on Windows → `--gl angle --concurrency 50%`.
- A caption looks narrower than expected → that claim word flexed its width axis to fit
  `maxw`; widen `maxw` in `frame` output or accept it (it never shrinks the size).
- Stale picture after editing a project → segments are cached by (src, in, frames); layout
  and props are rebuilt on every run.


## Colour: the gold

This edition keeps the Remotion brand gold **#F2B53A** (`ACCENT` / `PALETTE` in
`util.ts`) for the card rule, end card and the gold highlight. The kit's own PIL path (`captionburn.py`) uses **#E8B23A**. They are deliberately not
unified: the kit's number applies only to renders that do not go through Remotion. Cold opens built
with `remokit.py build` carry #F2B53A.

## Fixing FRAMING gate failures after a build

`qc` can fail FRAMING on a shot the framer accepted (the head moves during the shot). Per-shot fixes
live in the framed project: `allow_top_touch: true` (source-limited headroom; only the top gate is
waived), a smaller `maxw` (caption clears the face), `push: null` plus a ~8 % wider `crop_*` (chin).
A full-frame shot (no `crop_*`, e.g. a host who sits low in the source) cannot be widened: the chin
shortfall is source-limited and is reported, not hidden. Build the fixed version under a new name
(`_v2`), never over the original.
