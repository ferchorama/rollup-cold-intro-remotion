# rollup-cold-intro-remotion

The Rollup cold open, rendered with Remotion. Start with `SKILL.md`.

Self-contained: the editorial / audio / QC kit ships inside, in `rollup-cold-intro/`.
No other skill is needed. Toolchains still install in each project's work folder
(`<work>/.rollup-env/cold-intro/`), never here.

```bash
# once per project: rollup-cold-intro/setup.ps1 -Work <project>   (or setup.sh)
# kit steps (rollup-cold-intro/scripts/introkit.py): assemble -> vet --write -> frame -> caption_fit -> retime
python scripts/cuttest.py  --project project_A.framed.json --words words_A.json 5=582.45,582.53   # any hand-moved out
python scripts/backtime.py --project project_A.framed.json
python scripts/remokit.py stills --project project_A.framed.json --words words_A.json --at 0.3,4,9
python scripts/remokit.py build  --project project_A.framed.json --words words_A.json --steady --hold-tags --plain-jumps --no-sweep
python rollup-cold-intro/scripts/introkit.py qc --final <out>/NAME_RX.mp4 --project project_A.framed.json --words words_A.json
```

Needs Node.js 18+. `remotion/` installs itself on first run.
