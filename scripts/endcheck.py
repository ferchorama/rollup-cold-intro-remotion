"""Verify a delivered intro ends on the track's end: cross-correlate the final's music-only tail with the cue.
usage: endcheck.py FINAL.mp4 framed_project.json"""
import json, subprocess, sys
from pathlib import Path

import numpy as np


def kit_asset(p: str) -> str:
    """Absolute path into any copy of rollup-cold-intro/assets/ -> the bundled kit's copy (old projects)."""
    parts = str(p).replace("\\", "/").split("/")
    for k in range(len(parts) - 1, 0, -1):
        if parts[k] == "assets" and parts[k - 1] == "rollup-cold-intro":
            cand = Path(__file__).resolve().parent.parent.joinpath("rollup-cold-intro", "assets", *parts[k + 1:])
            return str(cand) if cand.exists() else str(p)
    return str(p)

SR = 16000
final, pj = sys.argv[1], sys.argv[2]
p = json.load(open(pj, encoding="utf-8"))
bt = p["backtime"]
dec = lambda f: np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                                             capture_output=True).stdout, np.float32)
y, x = dec(final), dec(kit_asset(p["music"]))
total = len(y) / SR
cut = bt["cut"]
# music-only region: from the cut to 0.3 s before the end
a, b = int((cut + 0.02) * SR), int((total - 0.3) * SR)
seg = y[a:b]
expect = int((cut + 0.02 + p["music_offset"]) * SR)            # where that region should sit in the cue
best, lag = -1, 0
for d in range(-int(0.25 * SR), int(0.25 * SR), 8):
    ref = x[expect + d: expect + d + len(seg)]
    if len(ref) < len(seg):
        continue
    c = float(np.dot(seg, ref) / (np.linalg.norm(seg) * np.linalg.norm(ref) + 1e-9))
    if c > best:
        best, lag = c, d
db = lambda s: 20 * np.log10(np.sqrt(np.mean(s ** 2)) + 1e-9)
pre = db(y[int((cut - 0.12) * SR):int((cut - 0.02) * SR)])
post = db(y[int(cut * SR):int((cut + 0.10) * SR)])
end = db(y[int((total - 0.08) * SR):int((total - 0.03) * SR)])
print(f"{final.split(chr(92))[-1]}: {total:.3f}s | tail matches cue at lag {lag / SR * 1000:+.1f} ms (corr {best:.2f}) | "
      f"track position at last frame {total + p['music_offset'] + lag / SR:.3f}s of {bt['seconds']}s "
      f"(audible end {bt['end']}s) | at the cut {pre:.0f} -> {post:.0f} dB | last 50 ms {end:.0f} dB")
