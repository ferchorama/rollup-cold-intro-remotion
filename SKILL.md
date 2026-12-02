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
   - `frame` reports `NO PLACEMENT` when the face sits against an `avoid` rect: set that shot's
     `crop_x/crop_y/crop_w/crop_h` + `push` + `side` + `maxw` by hand (face at ~0.30 W, crop
     bottom above the chyron) and note it in the QC report.
2. **Look-check (seconds, no full render):**
   ```
   python scripts/remokit.py stills --project P.framed.json --words words_X.json --at 0.2,3.5,8.3,12
   ```
   Stills land in `<out>/work/remotion/stills/`. Check: type never touches the face, highlight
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

Options: `--intensity 0..1.5` (motion strength, default 1), `--grain 0..0.1` (default 0.035,
0 = off), `--impact-sfx` (kit boom on every cut; B2 default is music only), `--suffix`,
`--concurrency`, `--gl angle` (Windows GPU), `--out`.
Partial runs: `prep`, `render`, `audio`, `mux`.

## Design system (Remotion edition)

**Kept from the kit:** zoomed face from `frame` (head high, 25 % / 75 % placement), captions on
the opposite side on a **black gradient scrim** (deeper and wider than the kit's), one size per
family for the whole intro, word-boundary wraps inside `maxw`, per-word timing on the spoken
onset, page reveal 40 ms early, face-anchored push-in.

**New:**

| Element | Treatment |
|---|---|
| Claim (`anton`) | **Archivo Black, expanded** (wght 900, wdth 125). Born at wght 160 / narrow, swells to full weight and width while it rises with one overshoot; a key-coloured outline echo blasts outward and dies; hard key-coloured offset shadow. Long words flex the **width axis** (down to 72) to fit `maxw` — the size never shrinks per line (rule 050). |
| Highlight (`gold` word) | Same birth, then a **solid colour bar** slams across behind it (from the outer edge) and the word **knocks out to ink black**; one sheen pass. The plate kicks out 3 % on the landing. |
| Voice (`playfair`) | **Instrument Serif Italic**, letters written on one by one out of soft focus, tinted with the shot's key colour. |
| Support (`barlow`) | Archivo SemiBold caps in the key colour, wiped up out of the baseline. |
| Page change | previous page lifts 22 % of a line, blurs and fades in 7 frames, word by word. |
| Colour | Palette `#FF3D8B #2EE6FF #C8FF3A #F2B53A #A07CFF #FF7A2F`. Each clip gets a key + partner colour (cycled by clip order); highlight bars alternate key/partner by page. Gold `#F2B53A` stays the brand accent on cards. |
| Speaker tag | JetBrains Mono, typed on at the top of the text side with a block cursor: guest name + title on the first guest shot, host name + "HOST, THE ROLLUP" on first host shot. |
| Shot entry | the plate settles from 5.5 % wider (zoom-out only) with one warm light pass. The very first shot of the open assembles from 9 sliced strips. |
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
| `remotion/src/` | `Intro` (timeline), `Clip` (plate, scrim, matte), `Captions`, `Tag`, `Cut` + `Slices`, `TitleCard`, `EndCard`, `Grain` |
| `remotion/tools/stills.mjs` | many stills from one bundle |
| `assets/fonts/` | Archivo, Instrument Serif, JetBrains Mono + OFL licences |
| `references/props.md` | the props contract between remokit and Remotion |

## Troubleshooting

- `npm` / `npx` not found → install Node 18+; re-run.
- Remotion cannot download Chrome → `--browser <chrome.exe>`.
- Slow render on Windows → `--gl angle --concurrency 50%`.
- A caption looks narrower than expected → that claim word flexed its width axis to fit
  `maxw`; widen `maxw` in `frame` output or accept it (it never shrinks the size).
- Stale picture after editing a project → segments are cached by (src, in, frames); layout
  and props are rebuilt on every run.
