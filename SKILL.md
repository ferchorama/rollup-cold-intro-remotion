---
name: rollup-cold-intro-remotion
description: Builds The Rollup's 20-34 s cold open with a Remotion render (expanded variable type, colour highlight bars, slice cuts, live title card) on top of the rollup-cold-intro kit's line selection, framing, audio and QC. Use when asked for a Remotion intro, a high-impact or redesigned cold open, or to re-render an existing intro project with the new look.
---

# The Rollup — cold open, Remotion edition

This skill **does not replace** `rollup-cold-intro` (the kit). It replaces only its `build`
picture stage (ffmpeg plate + PIL caption overlay) with a Remotion composition, and keeps
everything else the kit owns:

| Stage | Who does it | Notes |
|---|---|---|
| scan-defects, signals, line selection, assemble, vet, `frame`, caption_fit, retime | **the kit**, unchanged | read the kit's `SKILL.md` + `RULES.md` first; every editorial rule still applies |
| plates, captions, cuts, cards (picture) | **this skill**, `scripts/remokit.py` + `remotion/` | new design system below |
| dialogue, bed, ducks, end fade, -14 LUFS / TP remaster | **the kit's own `stage_audio` + `remaster_aac`**, called by remokit | identical numbers to a kit build |
| mux | remokit | libx264 CRF 15, BT.709 VUI, SAR 1:1, faststart, AAC copied |
| qc, edges, glossary | **the kit**, on the delivered file | gates unchanged |

The kit is found as the sibling folder `../rollup-cold-intro`, or `--kit DIR`, or `$ROLLUP_INTRO_KIT`.

## Read first (this skill is the picture layer only)

Everything editorial lives in the kit. Before choosing a single line, read, in the kit folder:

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
- **Outputs:** `<source folder>/intros/<prefix>_<SET>_original_RX.mp4` (kit name + this skill's
  `--suffix`), never overwritten (`_v2` ...); scratch in `intros/work/`; `LINE_SETS.md`,
  `CUTLIST.md` (source timecode `HH:MM:SS:FF` per clip), `QC_REPORT.md` beside the finals.

## Requirements (one-time)

- The kit set up (`setup.ps1` / `setup.sh`): remokit re-runs itself inside the kit's venv
  (numpy, Pillow, ffmpeg).
- **Node.js 18+** (`node -v`). The first remokit run does `npm ci` in `remotion/` and Remotion
  fetches its own headless Chrome. Offline / locked-down machine: pass
  `--browser "C:\Program Files\Google\Chrome\Application\chrome.exe"` (or `REMOKIT_BROWSER`).
- Fonts ship in `assets/fonts/` (SIL OFL): Archivo variable, Instrument Serif Italic,
  JetBrains Mono variable. Nothing to install.

## Procedure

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
   kit audio + AAC remaster → mux. Deliverable: `<source folder>/intros/<name>_RX.mp4`, never
   overwritten (`_RX_v2`, `_RX_v3` …). Report the path as soon as it exists.
4. **QC with the kit, unchanged:** `introkit.py qc --final … --project P.framed.json --words …`,
   then `introkit.py edges …` and `scripts/glossary.py`. All seven kit gates apply.

Full chain for one version (Windows, from the kit folder; `W` = `<source folder>\intros\work`):
```
python scripts\introkit.py scan-defects --src SRC --json W\defects.json
python scripts\introkit.py assemble --sets W\sets.json --set A --structure guest,andy,robbie,guest --music dispatch
python scripts\introkit.py vet --project W\project_A.json --words W\words_A.json --write
python scripts\introkit.py frame --project W\project_A.json                 # -> project_A.framed.json
python scripts\caption_fit.py heads/solve ...                               # kit step 7b (optional on this path, see below)
python scripts\introkit.py retime --project W\project_A.framed.json --words W\words_A.json
python <this skill>\scripts\remokit.py stills --project W\project_A.framed.json --words W\words_A.json --at ...
python <this skill>\scripts\remokit.py build  --project W\project_A.framed.json --words W\words_A.json
python scripts\introkit.py qc --final <final> --project W\project_A.framed.json --words W\words_A.json --out W\qc_A.json
python scripts\introkit.py edges --final <final> --project W\project_A.framed.json --words W\words_A.json
python scripts\glossary.py W\words_A.json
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
- **Stitch:** the hook comes out of the kit at -14 LUFS; stitch with `stitch.py ... --level off`
  and a subscribe clip already gained to match (e.g. `subscribe_gain-1.27dB.mp4`). Otherwise the
  default `--level segment` turns the hook down ~6 dB.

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
