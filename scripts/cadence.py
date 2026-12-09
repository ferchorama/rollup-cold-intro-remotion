"""Picture cadence: mean abs diff between consecutive frames in a region. ~0 = repeated frame.
usage: cadence.py FILE START DUR X Y W H [fps]"""
import subprocess, sys
import numpy as np

if len(sys.argv) < 8 or sys.argv[1] in ("-h", "--help"):
    sys.exit(__doc__)
f, t0, dur, x, y, w, h = sys.argv[1], *map(float, sys.argv[2:4]), *map(int, sys.argv[4:8])
fps = sys.argv[8] if len(sys.argv) > 8 else None
vf = f"crop={w}:{h}:{x}:{y},scale={w//4}:{h//4},format=gray"
cmd = ["ffmpeg", "-v", "error", "-ss", str(t0), "-t", str(dur), "-i", f, "-vf", vf, "-f", "rawvideo", "-"]
raw = subprocess.run(cmd, capture_output=True).stdout
fr = np.frombuffer(raw, np.uint8).reshape(-1, h // 4, w // 4).astype(np.int16)
d = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))
rep = d < 0.15
print(f"{len(fr)} frames, {rep.sum()} repeats ({100*rep.mean():.0f}%), unique-picture rate "
      f"~{(len(fr)-rep.sum())/dur:.1f}/s")
print("pattern:", "".join("." if r else "#" for r in rep[:90]))
