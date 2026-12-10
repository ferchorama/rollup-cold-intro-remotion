#!/usr/bin/env python3
"""cuttest.py: hear a cut the way the viewer will, before you keep it.

Transcribes the EXACT dialogue cut (shot in-point -> candidate out, with the build's own out-fade)
with Whisper large-v3-turbo, VAD off and a filler-primed prompt, then judges the last word:

  OK      the shot's last caption word is heard with probability >= --min-p (0.95), nothing after it,
          AND the cut sits on an envelope dip (within 3 dB of the quietest 10 ms frame in +-60 ms)
  LOUD    ASR is happy but the cut is mid-phoneme (Whisper hears "company" at p 1.00 with the
          cut 80 ms inside "-ny" at -17 dB): move to the dip
  CLIPPED the last word is missing or below --min-p (the cut is inside the word)
  NEXT    a word after the caption's last word is heard (the cut lets in the next word or a filler)
  TAIL    ASR is happy and the cut is on a local dip, but the dip is still loud (above --max-cut-db,
          -36 dB): the word's release is still sounding. Illia A v3 2026-12-09: "attack" cut at -15 dB
          read OK and shipped without its final /k/ release (qc: -220 ms); the room floor came 160 ms later.

Why: a dip on the 10 ms envelope is not always a word end. Stop consonants close the mouth INSIDE
a word ("com-p-any": a -36 dB dip 0.3 s before the word ends), and vet/qc ASR fill in a clipped
ending (Whisper still printed "company" at p 0.93 on a cut that dropped "-any"). Keep the EARLIEST OK
candidate. Measured on Eli Ben-Sasson 2026-12-08: company 0.93 -> 1.00, computers 0.38 -> 0.96.

  python scripts/cuttest.py --project P.framed.json --words W.json 5=582.23,582.45,582.53 3=281.58,281.63
  python scripts/cuttest.py --project P.framed.json --words W.json 5          # the shot's current out
  python scripts/cuttest.py --project P.framed.json --in 3=280.06,280.11      # in-points: first 3 words heard

Runs in the kit's project environment (set ROLLUP_WORK_DIR to the project folder), like remokit.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import remokit  # noqa: E402  (bundled-kit lookup + re-exec into the project venv)

SR = 16000
PROMPT = "Um, uh, so, like, you know"


def norm(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())


def reexec_in_project_venv(argv: list[str]) -> None:
    """Whisper lives in the project's kit venv (<work>/.rollup-env/cold-intro/venv): run there."""
    if os.environ.get("CUTTEST_NO_REEXEC"):
        return
    kit = remokit.find_kit(remokit._kit_arg(argv))
    sys.path.insert(0, str(kit / "scripts"))
    import workenv  # noqa: E402
    py = workenv.venv_python(workenv.env_home())
    if py.exists() and os.path.normcase(str(Path(sys.executable).resolve())) == os.path.normcase(str(py.resolve())):
        return
    if not py.exists():
        sys.exit(f"[cuttest] no kit venv at {py}: set ROLLUP_WORK_DIR to the project, or run the kit's setup")
    env = dict(os.environ, CUTTEST_NO_REEXEC="1", REMOKIT_NO_REEXEC="1", INTROKIT_NO_REEXEC="1")
    sys.exit(subprocess.run([str(py), str(Path(__file__).resolve()), *argv], env=env).returncode)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    reexec_in_project_venv(argv)
    import numpy as np

    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--project", required=True)
    ap.add_argument("--words", help="words json: gives the caption's expected last word")
    ap.add_argument("--in", dest="ins", action="store_true", help="test IN-points instead of outs")
    ap.add_argument("--min-p", type=float, default=0.95)
    ap.add_argument("--max-cut-db", type=float, default=-36.0, help="an OK cut must sit at or under this level (else TAIL: the word is still sounding)")
    ap.add_argument("--kit")
    ap.add_argument("tests", nargs="+", metavar="I[=T1,T2,...]")
    a = ap.parse_args(argv)

    ik = remokit.load_kit(remokit.find_kit(a.kit))
    pp = Path(a.project).resolve()
    proj = json.loads(pp.read_text(encoding="utf-8"))
    src = proj["src"] if Path(proj["src"]).is_absolute() else str((pp.parent / proj["src"]).resolve())
    fps = float(proj.get("fps", 30))
    shots = {s.get("i"): s for s in proj["shots"] if s.get("kind") == "clip"}
    words = json.loads(Path(a.words).read_text(encoding="utf-8")) if a.words else {}
    ff = ik._which("ffmpeg", None)
    plan = ik.plan_hw(ff, None, proj, quiet=True)
    dev, ct = plan["whisper"].split("/")
    model = ik.load_whisper(dev, ct, plan["cpu_threads"])

    def pcm(t0: float, t1: float, fade_ms: float) -> "np.ndarray":
        r = subprocess.run([ff, "-v", "error", "-ss", f"{max(0.0, t0 - 1):.3f}", "-i", src, "-ss",
                            f"{min(1.0, t0):.3f}", "-t", f"{t1 - t0:.3f}", "-ac", "1", "-ar", str(SR),
                            "-f", "f32le", "-"], capture_output=True, check=True)
        x = np.frombuffer(r.stdout, np.float32).copy()
        n_in, n_out = int(0.008 * SR), int(fade_ms / 1000 * SR)     # build: 8 ms edge fade + the shot's out-fade
        if len(x) > n_in + n_out:
            x[:n_in] *= np.linspace(0, 1, n_in, dtype=np.float32)
            x[len(x) - n_out:] *= np.linspace(1, 0, n_out, dtype=np.float32)
        pad = np.zeros(int(0.4 * SR), np.float32)
        return np.concatenate([pad, x, pad, pad[: int(0.2 * SR)]])

    def dip(c: float) -> tuple[float, float, bool]:
        """10 ms RMS at the cut vs the quietest 10 ms frame within +-60 ms (48 kHz mono)."""
        # decode [c - 65 ms, c + 65 ms]; 10 ms frames on a 1 ms hop -> frame k covers [c-65+k, c-55+k] ms,
        # so frame 60 is the one CENTRED on the cut [c-5, c+5] ms; frames 0..120 span the +-60 ms window.
        r = subprocess.run([ff, "-v", "error", "-ss", f"{c - 0.065:.4f}", "-i", src, "-t", "0.130", "-ac", "1",
                            "-ar", "48000", "-f", "f32le", "-"], capture_output=True, check=True)
        y = np.frombuffer(r.stdout, np.float32)
        n, hop = 480, 48
        db = [20 * np.log10(np.sqrt(np.mean(y[j:j + n] ** 2)) + 1e-9) for j in range(0, len(y) - n + 1, hop)]
        at = db[min(60, len(db) - 1)]
        lo = min(db)
        return at, lo, at <= lo + 3.0

    def heard(x):
        segs, _ = model.transcribe(x, language="en", vad_filter=False, word_timestamps=True, initial_prompt=PROMPT)
        return [(w.word.strip(), w.probability) for s in segs for w in s.words]

    bad = 0
    for t in a.tests:
        k, _, v = t.partition("=")
        s = shots.get(int(k))
        if s is None:
            sys.exit(f"no clip shot {k}")
        s_in = float(s["src_in"])
        out_now = float(s.get("audio_out") or s_in + s["frames"] / fps)
        cands = [float(c) for c in v.split(",")] if v else [s_in if a.ins else out_now]
        exp = [norm(w["w"]) for w in words.get(str(k), [])]
        fade = float(s.get("fade_out_ms", proj.get("speech_fade_ms", 25)))
        print(f"shot {k} ({s.get('who')}): {'in' if a.ins else 'out'} candidates {cands}"
              + (f"; caption ends '{words[str(k)][-1]['w']}'" if exp else ""))
        ok_first = None
        for c in cands:
            if a.ins:
                ws = heard(pcm(c, out_now, fade))
                first = " ".join(f"{w}({p:.2f})" for w, p in ws[:3])
                verdict = "OK" if exp and ws and norm(ws[0][0]) == exp[0] and ws[0][1] >= a.min_p else "CHECK"
                print(f"  in {c:9.3f}  {verdict:7s} {first} ...")
                continue
            ws = heard(pcm(s_in, c, fade))
            tail = " ".join(f"{w}({p:.2f})" for w, p in ws[-4:])
            verdict = "CHECK"
            if exp:
                hn = [norm(w) for w, _ in ws]
                last = max((j for j, w in enumerate(hn) if w == exp[-1]), default=None)
                if last is not None and any(hn[last + 1:]):     # a heard next word wins: the cut is too late
                    verdict = "NEXT"
                elif last is None or ws[last][1] < a.min_p:
                    verdict = "CLIPPED"
                else:
                    verdict = "OK"
            at, lo, ok_dip = dip(c)
            if verdict == "OK" and not ok_dip:
                verdict = "LOUD"
            if verdict == "OK" and at > a.max_cut_db:
                verdict = "TAIL"
            if verdict == "OK" and ok_first is None:
                ok_first = c
            print(f"  out {c:9.3f}  {verdict:7s} cut {at:6.1f} dB (dip {lo:6.1f})  ... {tail}")
        if not a.ins and exp:
            if ok_first is None:
                bad += 1
                print("  -> no candidate passes: try later points (CLIPPED / TAIL) or earlier ones (NEXT)")
            else:
                print(f"  -> keep {ok_first:.3f} (earliest OK)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
