# Props contract (remokit prep → Remotion)

`<out>/work/<name>/remotion/props.json`, served with `<out>/work/<name>/remotion/public/` as Remotion's public dir.
Types live in `remotion/src/types.ts`; this is the summary.

```
IntroProps { name, fps, width, height, durationInFrames,
             shots: Shot[], beat[frame] 0..1, onset[frame] 0..1,
             fonts {claim, serif, mono}, grain, intensity }

ClipShot  { kind "clip", i, from, frames, video "seg/sNN_<hash>.mp4" (full source frame, frame-exact),
            srcW, srcH, rect0 {x,y,w,h} (start crop), rect1 (push end crop | null), ease,
            side, scrim, matte, hasMatte, firstWord, words[], pages[{page,start}],
            textBox [x0,x1], index (clip order), last, tag {name, role} }
            (tag.name = guest cards.name / host cards.hosts[who]; role = title or "HOST, THE ROLLUP" on first shot)
Word      { i, text, kind anton|playfair|barlow, size, wght, wdth, colour, gold,
            page, x (pen), top, lh, asc, ink [x0,y0,x1,y1], t, e }
BlackShot { kind "black", i, from, frames, index, final, prev (clip i | null), next (clip i | null) }
CardShot  { kind "card", i, from, frames, name[], nameSize, nameWdth[], title, venue, plate, side }
EndShot   { kind "end", i, from, frames, logo, logoW, logoH, tagline }
```

- `from` / `frames` are the kit's shot list, cumulative; the composition length equals the
  kit's audio length to the frame.
- Crops are in **source pixels** exactly as `introkit frame` wrote them (`shot_rect` +
  `push`); Remotion eases rect0 → rect1 with the kit's cosine and only ever widens it.
- `beat` = low-end energy of the music bed, `onset` = decayed spectral-flux hits; both drive
  only zoom-out micro-pulses.

- `fps` / `width` / `height` come from the framed project; every component sizes itself from
  them (`useVideoConfig` / props), nothing assumes 1920×1080.
