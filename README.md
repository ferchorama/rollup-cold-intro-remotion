# rollup-cold-intro-remotion

The Rollup cold open, rendered with Remotion. Start with `SKILL.md`.

```bash
# kit steps first (in ../rollup-cold-intro): assemble -> vet --write -> frame -> caption_fit -> retime
python scripts/remokit.py stills --project project_A.framed.json --words words_A.json --at 0.3,4,9
python scripts/remokit.py build  --project project_A.framed.json --words words_A.json
python ../rollup-cold-intro/scripts/introkit.py qc --final <out>/NAME_RX.mp4 --project project_A.framed.json --words words_A.json
```

Needs Node.js 18+ and the kit's setup. `remotion/` installs itself on first run.
