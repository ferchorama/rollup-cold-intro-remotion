"""Back-time the music bed so the track's END (its climax) is the intro's end (operator rule 2026-12-07:
"It is fundamental that music ends with the end of the intro. The end of the tracks is the climax").

Measures the cue (never guessed):
  final hit  = the strongest level step (60 ms after vs 60 ms before, 10 ms grid) from 0.25 s before
               to the end of the loudest 100 ms window in the track's last 5 s (the climax transient).
               Checked by hand on the SIGNAL cues: pursuit 34.20, broadcast 32.00, dispatch 35.72
  track end  = the cue's LAST SAMPLE. Operator rule 2026-12-07: "You can trim the beginning of the
               soundtrack, never from the ending." The --floor decay point is reported only.
Then edits the FRAMED project (run after standframe / repage, before `remokit build`):
  music_offset     = hit - cut       (the hit lands on the cut to black after the last word)
  final black tail = ceil((track end - hit) * fps) frames, never under --min-tail (house 1 s)
                     -> the whole ending plays; the track's last sample is on the last frame
  music_hit_at     = cut             (duck fully released at the hit: introkit stage_audio)
  duck_hold        = [last clip start, last word end]
  music_fade_out   = false   (no fade: the track's own ending is the fade)
usage: backtime.py --project P.framed.json [--floor -50] [--min-tail 1.0] [--dry-run]
"""
import argparse, json, math, subprocess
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

SR = 48000


def analyse(music: str, floor_db: float) -> dict:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", music, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32)
    n = len(x) / SR
    h = SR // 100                                                     # 10 ms hop
    rms = np.array([np.sqrt(np.mean(x[i:i + h] ** 2)) + 1e-9 for i in range(0, len(x) - h, h)])
    db = 20 * np.log10(rms)
    k0 = max(0, len(db) - 500)                                        # last 5 s
    w = 10                                                            # 100 ms windows
    loud = np.convolve(rms[k0:] ** 2, np.ones(w) / w, mode="valid")
    kl = k0 + int(np.argmax(loud))                                    # start of the loudest 100 ms
    # step detector: mean level 60 ms after minus 60 ms before (a single 10 ms diff is noise on a dense mix)
    st = 6
    a, b = max(st, kl - 25), min(len(db) - st, kl + w)
    step = np.array([db[k:k + st].mean() - db[k - st:k].mean() for k in range(a, b)])
    kh = a + int(np.argmax(step))                                     # the climax transient
    after = np.where(db[kh:] > floor_db)[0]
    ke = kh + (int(after[-1]) + 1 if len(after) else 0)
    return {"seconds": round(n, 3), "hit": round(kh / 100, 3), "end": round(ke / 100, 3),
            "hit_db": round(float(db[kh:kh + w].max()), 1)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True)
    ap.add_argument("--floor", type=float, default=-50.0, help="dBFS: the decay counts as ended below this")
    ap.add_argument("--min-tail", type=float, default=1.0, help="never shorter than the house black tail (s)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    pp = Path(a.project)
    p = json.loads(pp.read_text(encoding="utf-8"))
    fps = float(p.get("fps", 30))
    shots = p["shots"]
    if not p.get("music"):
        raise SystemExit("[backtime] project has no music")
    if shots[-1]["kind"] != "black":
        raise SystemExit("[backtime] last shot is not the black tail (end card builds keep the sting rule)")
    m = analyse(kit_asset(p["music"]), a.floor)
    t, last = 0, None
    for s in shots[:-1]:
        if s["kind"] == "clip":
            last = (s, t)
        t += int(s["frames"])
    s, f0 = last
    cut = t / fps                                                     # start of the final black = picture cut
    clip_start = f0 / fps
    word_end = clip_start + (float(s.get("audio_out") or (s["src_in"] + s["frames"] / fps)) - float(s["src_in"]))
    decay = m["seconds"] - m["hit"]            # to the LAST SAMPLE: the head may be trimmed, the ending never
    tail = max(int(math.ceil(a.min_tail * fps - 1e-6)), int(math.ceil(decay * fps - 1e-6)))
    total = cut + tail / fps
    off = m["hit"] - cut
    if off < 0:
        raise SystemExit(f"[backtime] cue too short: hit at {m['hit']}s but the cut is at {cut:.3f}s")
    rep = (f"[backtime] {Path(p['music']).name}: {m['seconds']}s, final hit {m['hit']}s ({m['hit_db']} dB), "
           f"decay below {a.floor:g} dBFS at {m['end']}s, last sample {m['seconds']}s ({decay:.2f}s after the hit)\n"
           f"[backtime] last word ends {word_end:.3f}s, cut to black {cut:.3f}s -> music_offset {off:.3f}s, "
           f"tail {int(shots[-1]['frames'])} -> {tail} frames, total {total:.3f}s; track position at the last "
           f"frame {off + total:.3f}s (track end {m['seconds']}s)")
    print(rep)
    if a.dry_run:
        return
    shots[-1]["frames"] = tail
    p.update(music_offset=round(off, 4), music_hit_at=round(cut, 4),
             duck_hold=[round(clip_start, 3), round(word_end, 3)],
             music_fade_out=False,
             backtime={"tool": "backtime.py", **m, "cut": round(cut, 3), "tail_frames": tail})
    pp.write_text(json.dumps(p, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
