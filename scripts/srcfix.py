"""Source timestamp check + lossless repair (Kyle Samani, 2026-12-07).

Some exports (seen: MainConcept export re-wrapped by h264_nvenc) carry every frame but stamp them in
CLUSTERS: 4 frames 1 tick apart, then a 4-frame jump. Players show every frame in decode order and
look normal; anything that resamples to a constant rate (the kit's `-r 30` segment cut, ffmpeg
`fps=`) keeps one frame per cluster and repeats it -> people move at ~7.5 fps while captions (drawn by
Remotion) stay smooth. Every QC gate measures the OUTPUT, so nothing flags it.

check:  srcfix.py check SRC          -> exit 1 when timestamps are clustered / irregular
fix:    srcfix.py fix SRC [--rate 30000/1001]
        -> SRC_fixedts.mp4 next to it (needs PyAV). Video packets copied (no re-encode); each gets
           pts = its DISPLAY RANK among the source pts x one frame, dts = decode index - reorder
           delay (the source's own B-frame layout), audio copied untouched.
        Verifies: every frame decodes (decoded count == packet count), the decoded picture sequence
        is hash-identical to the source's, timestamps start at 0 on a clean grid.

        Do NOT restamp via Annex B + `-fflags +genpts -r`: that stamps pts = dts (decode order), so
        with B-frames the first frames land before 0 and the mp4 edit list hides them (Kyle Samani:
        3 frames lost at the head, caught only by stitch.py's frame-count gate, 2026-12-07).
"""
import argparse, json, subprocess, sys
from fractions import Fraction
from pathlib import Path


def probe_pts(src: str, start: float, dur: float) -> list[float]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-read_intervals",
                          f"{start}%+{dur}", "-show_entries", "packet=pts_time", "-of", "csv=p=0", src],
                         capture_output=True, text=True).stdout.split()
    return sorted(float(x) for x in out if x not in ("", "N/A"))


def rate_of(src: str) -> Fraction:
    s = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                   "stream=r_frame_rate,duration", "-of", "json", src],
                                  capture_output=True, text=True).stdout)["streams"][0]
    return Fraction(s["r_frame_rate"]), float(s.get("duration") or 0)


def check(src: str) -> bool:
    rate, dur = rate_of(src)
    step = 1 / float(rate)
    bad_total = n_total = 0
    for t in [max(0.0, dur * k / 6) for k in range(1, 6)] or [0.0]:
        p = probe_pts(src, t, 4)
        d = [b - a for a, b in zip(p, p[1:])]
        bad = sum(1 for x in d if x < 0.5 * step or x > 1.5 * step)
        bad_total += bad
        n_total += len(d)
        print(f"  t={t:7.1f}s  {len(d)} gaps, {bad} off-grid ({100 * bad / max(1, len(d)):.0f}%)")
    frac = bad_total / max(1, n_total)
    ok = frac < 0.02
    print(f"{'OK' if ok else 'CLUSTERED'}: {100 * frac:.0f}% of frame gaps off the {float(rate):.3f} fps grid"
          + ("" if ok else "  -> run: srcfix.py fix SRC"))
    return ok


def repeats_and_order(src: str, t0: float) -> tuple[int, float, int]:
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t0), "-t", "3", "-i", src, "-vf",
                          "scale=480:270,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, 270, 480).astype(np.int16)
    d1 = np.abs(fr[1:] - fr[:-1]).mean(axis=(1, 2))
    d2 = np.abs(fr[2:] - fr[:-2]).mean(axis=(1, 2))
    closer = ((d1[:-1] <= d2 + 0.05) & (d1[1:] <= d2 + 0.05)).mean()
    return int((d1 < 0.05).sum()), float(closer), len(fr)


def _md5s(f: Path) -> list[str]:
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-map", "0:v:0", "-fps_mode", "passthrough",
                          "-f", "framemd5", "-"], capture_output=True, text=True).stdout
    return [l.rsplit(",", 1)[1].strip() for l in out.splitlines() if l and not l.startswith("#")]


def fix(src: str, rate: str) -> Path:
    import av
    s = Path(src)
    out = s.with_name(s.stem + "_fixedts.mp4")
    if out.exists():
        out = s.with_name(s.stem + "_fixedts2.mp4")  # never overwrite an earlier repair
    fr = Fraction(rate)
    tb, step = Fraction(1, fr.numerator), fr.denominator  # 30000/1001 -> tb 1/30000, 1001 ticks
    with av.open(str(s)) as c:
        pts = [p.pts for p in c.demux(c.streams.video[0]) if p.pts is not None]
    rank = {v: i for i, v in enumerate(sorted(pts))}
    if len(rank) != len(pts):
        sys.exit("duplicate source pts: display order is ambiguous, not repairable losslessly")
    delay = max(0, max(i - rank[v] for i, v in enumerate(pts)))
    with av.open(str(s)) as c, av.open(str(out), "w", options={"movflags": "+faststart"}) as o:
        vi = c.streams.video[0]
        ai = c.streams.audio[0] if c.streams.audio else None
        vo = o.add_stream_from_template(vi)
        vo.time_base = tb
        ao = o.add_stream_from_template(ai) if ai else None
        k = 0
        for p in c.demux(*[x for x in (vi, ai) if x]):
            if p.pts is None and p.dts is None:
                continue
            if p.stream is vi:
                p.pts, p.dts, p.duration = rank[p.pts] * step, (k - delay) * step, step
                p.time_base, p.stream = tb, vo
                k += 1
            else:
                p.stream = ao
            o.mux(p)
    a, b = _md5s(s), _md5s(out)
    print(f"frames: {len(pts)} packets, source decodes {len(a)}, fixed decodes {len(b)}, reorder delay {delay}")
    ok = len(b) == len(pts) and a == b
    print(f"{'OK' if ok else 'MISMATCH'}: decoded picture sequence {'hash-identical' if a == b else 'DIFFERS'}")
    _, dur = rate_of(str(out))
    for t in (dur * 0.25, dur * 0.5, dur * 0.9):
        r, c2, n = repeats_and_order(str(out), t)
        print(f"  t={t:7.1f}s  {n} frames, {r} exact repeats, neighbour-closer {100 * c2:.0f}%")
    if not ok:
        sys.exit(f"repair did not verify; {out} left for inspection, do not use it")
    print(f"-> {out}  (point sets.json src at it; the original is untouched)")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["check", "fix"])
    ap.add_argument("src")
    ap.add_argument("--rate", default=None, help="frame rate for the re-stamp (default: the stream's r_frame_rate)")
    a = ap.parse_args()
    if a.cmd == "check":
        sys.exit(0 if check(a.src) else 1)
    r = a.rate or str(rate_of(a.src)[0])
    fix(a.src, r)
