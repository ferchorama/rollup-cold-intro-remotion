#!/usr/bin/env python3
"""restore_ins.py: undo the kit's `vet --write` false positive, and clamp out-points.

1. RESTORE (after `vet --write`, before `frame`). On fast fluent speech the energy detector reads
   syllable bursts as a "collapsed repeat" and moves a shot's IN-point into the line, dropping its
   first caption words. When both vet ASR passes show the clean script, put back the in-point,
   words and caption lines from the snapshot taken right after `assemble`. vet's measured outs are
   kept: audio_out, tail_env and the picture end (src_in + frames / fps).

     python scripts/restore_ins.py --project P.json --words W.json \
         --from P.assembled.json --from-words W.assembled.json [--shots 2,3]

   With no --shots, every shot whose src_in differs from the snapshot is restored.

2. CLAMP. Pull an out back to a measured point (e.g. a B5 tail_env that took in the next word):
   sets audio_out, drops tail_env, frames = ceil((OUT - src_in) * fps).

     python scripts/restore_ins.py --project P.json --clamp 5=582.53 --clamp 7=985.78

   ALWAYS test a clamp with scripts/cuttest.py first. A dip on the 10 ms envelope can be the
   closure of a stop consonant INSIDE a word (/p/ in "com-p-any": a -36 dB dip, 0.3 s before the
   word ends), and vet/qc ASR fill in a clipped ending (Whisper still prints "company" at 0.93).

Then: `introkit retime --shots ...` and re-run `vet` WITHOUT --write. A copy of each file is saved
as <name>.pre_restore[_N].json before it is changed; nothing is ever overwritten.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
from pathlib import Path


def backup(p: Path) -> Path:
    b = p.with_name(p.stem + ".pre_restore.json")
    n = 2
    while b.exists():
        b = p.with_name(f"{p.stem}.pre_restore_{n}.json")
        n += 1
    shutil.copy2(p, b)
    return b


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def save(p: Path, d) -> None:
    p.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")


def frames_for(t_end: float, src_in: float, fps: float) -> int:
    return math.ceil(round((t_end - src_in) * fps, 6))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--project", required=True)
    ap.add_argument("--words")
    ap.add_argument("--from", dest="snap", help="project snapshot taken right after `assemble`")
    ap.add_argument("--from-words", dest="snap_words", help="words snapshot taken right after `assemble`")
    ap.add_argument("--shots", help="comma list of shot ids to restore (default: every moved in-point)")
    ap.add_argument("--clamp", action="append", default=[], metavar="I=OUT", help="set shot I's audio out to OUT s")
    a = ap.parse_args(argv)

    pp = Path(a.project)
    proj = load(pp)
    fps = float(proj.get("fps", 30))
    by_i = {s.get("i"): s for s in proj["shots"] if s.get("kind") == "clip"}
    changed_p, changed_w = False, False

    if a.snap:
        if not (a.words and a.snap_words):
            sys.exit("restore needs --words and --from-words too (the dropped caption words come back from there)")
        wp = Path(a.words)
        words, snap_w = load(wp), load(Path(a.snap_words))
        snap = {s.get("i"): s for s in load(Path(a.snap))["shots"] if s.get("kind") == "clip"}
        want = {int(x) for x in a.shots.split(",")} if a.shots else None
        for i, s in by_i.items():
            o = snap.get(i)
            if o is None or (want is not None and i not in want):
                continue
            if want is None and abs(float(o["src_in"]) - float(s["src_in"])) < 1e-6:
                continue
            end_pic = float(s["src_in"]) + s["frames"] / fps          # keep vet's picture end ...
            if s.get("audio_out") is not None:                        # ... and never end the picture before the audio
                end_pic = max(end_pic, float(s["audio_out"]))
            old_in = float(s["src_in"])
            s["src_in"] = float(o["src_in"])
            s["frames"] = frames_for(end_pic, s["src_in"], fps)
            if "lines" in o:
                s["lines"] = o["lines"]
            if str(i) in snap_w:
                words[str(i)] = snap_w[str(i)]
            print(f"shot {i}: in {old_in:.3f} -> {s['src_in']:.3f}, {s['frames']} frames, "
                  f"{len(words.get(str(i), []))} words restored; out kept at "
                  f"{s.get('audio_out', end_pic):.3f}")
            changed_p = changed_w = True
        if changed_w:
            print("backup:", backup(wp).name)
            save(wp, words)

    for c in a.clamp:
        k, _, v = c.partition("=")
        i, out = int(k), float(v)
        s = by_i.get(i)
        if s is None:
            sys.exit(f"--clamp {c}: no clip shot {i}")
        if out <= float(s["src_in"]):
            sys.exit(f"--clamp {c}: out is before the shot's in-point {s['src_in']}")
        had_env = s.pop("tail_env", None) is not None
        old = s.get("audio_out")
        s["audio_out"] = out
        s["frames"] = frames_for(out, float(s["src_in"]), fps)
        print(f"shot {i}: out {old} -> {out:.3f}{' (tail_env dropped)' if had_env else ''}, {s['frames']} frames")
        changed_p = True

    if not changed_p:
        print("nothing to change")
        return 0
    print("backup:", backup(pp).name)
    save(pp, proj)
    ids = sorted({int(c.partition('=')[0]) for c in a.clamp})
    if ids:
        print("verify each clamp on the exact cut: python scripts/cuttest.py --project", a.project,
              *(f"{i}={by_i[i]['audio_out']}" for i in ids))
    print("next: introkit retime --shots <ids>, then `vet` without --write")
    return 0


if __name__ == "__main__":
    sys.exit(main())
