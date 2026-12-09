"""standframe - framing for STANDING multi-person shots (a row of people, one handheld camera).

The kit's side planner (`introkit frame`) is built for seated singles. On a standing row (three people
shoulder to shoulder, e.g. Breakpoint walk-and-talks) it either zooms to ~2.4x to push the neighbours out
(soft picture) or lets its mouth check pick the wrong person. This tool replaces only the per-shot crop
keys of a framed project:

  * identity by LEFT-TO-RIGHT ORDER of the row (`--row guest,andy,robbie`): with all faces detected the
    rank is the identity; with fewer, the face nearest the previous position of the target is kept;
  * ONE LOCKED CROP PER SPEAKER RUN (house look): every piece of one beat shares crop, side, maxw,
    matte; push = null; the crop contains the target's face (+ hair / chin / side margins) on every
    sampled frame of the whole run, so the handheld drift stays inside;
  * MODERATE ZOOM (face box ~--face of output height, zoom clamped --zmin..--zmax): chest-up, sharp;
  * face on a third (0.30 W text right / 0.70 W text left), text toward the side the speaker faces
    (`--text-side guest=right,andy=left,robbie=left`);
  * the neighbour on the caption side is hidden by a FEATHERED MATTE (remokit `matte {x0,x1,feather}`,
    output px) that starts past the speaker's shoulder: the type sits on clean black, QC ignores a face
    behind a matte, and no hard box edge is drawn;
  * maxw from the speaker's face edge (96 px outer margin + 48 px gap), clamped --maxw-min..--maxw-max.

usage:
  python standframe.py --project P.framed.json [--row guest,andy,robbie] [--face 0.30] [--write OUT]
Writes OUT (default: in place, keeping P.preframe-stand.json) and OUT.stand.txt (report).
Needs opencv (cv2.FaceDetectorYN) + numpy + ffmpeg: run it with the kit venv's python.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
KIT_MODEL_REL = Path("assets/models/face_detection_yunet_2023mar.onnx")


def find_model(kit: Path | None) -> Path:
    for base in [kit, HERE.parent / "rollup-cold-intro"]:
        if base and (base / KIT_MODEL_REL).exists():
            return base / KIT_MODEL_REL
    sys.exit("standframe: YuNet model not found; pass --kit <rollup-cold-intro folder>")


def sample_faces(src: str, t0: float, dur: float, fps_s: float, scale: float, det, SW: int, SH: int):
    """Decode [t0, t0+dur] at fps_s, downscaled; return [(t, [(x,y,w,h,score) in SOURCE px])]."""
    w, h = int(SW * scale) // 2 * 2, int(SH * scale) // 2 * 2
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{max(0.0, t0):.3f}", "-i", src, "-t", f"{dur:.3f}",
           "-vf", f"fps={fps_s},scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (w * h * 3)
    det.setInputSize((w, h))
    out = []
    for k in range(n):
        img = np.frombuffer(raw, np.uint8, w * h * 3, k * w * h * 3).reshape(h, w, 3)
        _, faces = det.detect(img)
        fs = []
        if faces is not None:
            for f in faces:
                x, y, fw, fh, sc = f[0] / scale, f[1] / scale, f[2] / scale, f[3] / scale, float(f[14])
                fs.append((x, y, fw, fh, sc))
        out.append((t0 + k / fps_s, fs))
    return out


def pick_target(samples, rank: int, n_row: int):
    """Follow one person through samples. rank = index in the row (0 = leftmost)."""
    picks, prev = [], None
    for t, fs in samples:
        big = max((f[3] for f in fs), default=0)
        fs = sorted([f for f in fs if f[4] >= 0.6 and f[3] >= 0.45 * big], key=lambda f: f[0])
        if not fs:
            picks.append((t, None, []))
            continue
        if len(fs) == n_row:
            me = fs[rank]
        elif prev is not None:
            me = min(fs, key=lambda f: abs(f[0] + f[2] / 2 - prev))
        elif rank == 0:
            me = fs[0]
        elif rank == n_row - 1:
            me = fs[-1]
        else:
            continue_ = None
            picks.append((t, continue_, fs))
            continue
        prev = me[0] + me[2] / 2
        picks.append((t, me, [f for f in fs if f is not me]))
    # second pass: fill leading gaps (middle person before the first full-row frame)
    first = next((p[1] for p in picks if p[1] is not None), None)
    if first is not None:
        prev = first[0] + first[2] / 2
        fixed = []
        for t, me, others in picks:
            if me is None and others:
                me = min(others, key=lambda f: abs(f[0] + f[2] / 2 - prev))
                others = [f for f in others if f is not me]
            if me is not None:
                prev = me[0] + me[2] / 2
            fixed.append((t, me, others))
        picks = fixed
    return picks


def even(v: float) -> int:
    return int(2 * round(v / 2))


def plan_run(picks, side: str, SW: int, SH: int, W: int, H: int, a) -> dict:
    me = [p[1] for p in picks if p[1] is not None]
    if len(me) < max(3, 0.5 * len(picks)):
        return {"error": f"target found on {len(me)}/{len(picks)} samples"}
    fx0 = min(f[0] for f in me); fx1 = max(f[0] + f[2] for f in me)
    fy0 = min(f[1] for f in me); fy1 = max(f[1] + f[3] for f in me)
    fh = float(np.median([f[3] for f in me])); fw = float(np.median([f[2] for f in me]))
    fcx = float(np.median([f[0] + f[2] / 2 for f in me]))
    head = fy0 - a.hair * fh                     # top of hair over the whole run
    chin = fy1 + a.chin * fh
    sx0, sx1 = fx0 - a.side * fw, fx1 + a.side * fw
    notes = []
    z = float(np.clip(a.face * H / fh, a.zmin, a.zmax))
    ztarget = z
    for _ in range(40):
        cw, ch = even(W / z), even(H / z)
        cy = head - a.top * ch
        cy = float(np.clip(cy, 0, SH - ch))
        place = 0.30 if side == "right" else 0.70
        cx = float(np.clip(fcx - place * cw, 0, SW - cw))
        ok_v = cy <= head + 1 and chin <= cy + ch
        ok_h = cx + a.edge * cw <= sx0 and sx1 <= cx + (1 - a.edge) * cw
        if ok_v and ok_h:
            break
        z = z * 0.97
        if z < a.zmin:
            notes.append("zoom floor reached; margins source-limited")
            z = a.zmin
            cw, ch = even(W / z), even(H / z)
            cy = float(np.clip(head - a.top * ch, 0, SH - ch)); cx = float(np.clip(fcx - place * cw, 0, SW - cw))
            break
    cx, cy = even(cx), even(cy)
    k = W / cw

    def ox(x):
        return (x - cx) * k
    # speaker extents in output px (face box + side margin; shoulders get the feather zone)
    spk_l, spk_r = ox(sx0), ox(sx1)
    # neighbours on the caption side, any sample
    others = [f for p in picks for f in p[2]]
    if side == "right":
        nb = [ox(f[0]) for f in others if f[0] > fx1 and ox(f[0]) < W]
    else:
        nb = [ox(f[0] + f[2]) for f in others if f[0] + f[2] < fx0 and ox(f[0] + f[2]) > 0]
    matte = None
    # defocus (default, 2026-12-07): the matte masks a blurred + dimmed plate instead of painting black
    mstyle = ({"mode": "defocus", "blur": a.matte_blur, "dim": a.matte_dim} if a.matte_mode == "defocus" else {"mode": "black"})
    if nb:
        # Normal case: the feather ends a shoulder (0.35 face widths) past the face margin and the dark
        # core starts nb_pad before the neighbour's face. Close neighbour (room < 80 px): a squeezed
        # feather leaves the neighbour's arm / sleeve in view at the matte edge (Kyle Samani A, Robbie),
        # so the core moves up to the speaker instead and an 80 px feather ends at the face margin.
        # 2026-12-07 soft matte (operator: "too harsh with the black gradient"): the smootherstep ramp starts
        # AT the speaker's face margin (its first ~15% is nearly clear, so the face is untouched) and runs all the
        # way to nb_pad before the neighbour's face, as wide as the room allows (--feather max, --feather-min
        # floor). A close neighbour no longer gets the 80 px near-hard edge: the floor pushes the core into the
        # neighbour side, where the smootherstep top is ~flat-dark.
        if side == "right":
            edge = min(nb) - a.nb_pad
            start = spk_r
            f = int(np.clip(edge - start, a.feather_min, a.feather))
            x0 = int(max(edge, start + f) if edge - start < a.feather_min else edge)
            if edge - start < a.feather_min:
                notes.append(f"neighbour close to the speaker ({edge - start:.0f}px): soft ramp floor {f}px")
            matte = {"x0": x0, "x1": W, "feather": f, "curve": "smooth", **mstyle}
        else:
            edge = max(nb) + a.nb_pad
            start = spk_l
            f = int(np.clip(start - edge, a.feather_min, a.feather))
            x1 = int(min(edge, start - f) if start - edge < a.feather_min else edge)
            if start - edge < a.feather_min:
                notes.append(f"neighbour close to the speaker ({start - edge:.0f}px): soft ramp floor {f}px")
            matte = {"x0": 0, "x1": x1, "feather": f, "curve": "smooth", **mstyle}
    if side == "right":
        maxw = W - 96 - (spk_r + 48)
    else:
        maxw = spk_l - 48 - 96
    maxw = int(np.clip(maxw, a.maxw_min, a.maxw_max))
    return dict(crop_x=cx, crop_y=cy, crop_w=cw, crop_h=ch, zoom=round(k, 3), ztarget=round(ztarget, 3), side=side, maxw=maxw,
                matte=matte, face_h_out=round(fh * k), head_top_out=round((head - cy) * k),
                chin_out=round((chin - cy) * k), face_x_out=round(ox(fcx)), spk=(round(spk_l), round(spk_r)),
                samples=len(picks), found=len(me), notes=notes)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True)
    ap.add_argument("--write", default=None)
    ap.add_argument("--kit", default=None)
    ap.add_argument("--row", default="guest,andy,robbie", help="who, left to right")
    ap.add_argument("--text-side", default="guest=right,andy=left,robbie=left")
    ap.add_argument("--face", type=float, default=0.30, help="target face-box height / output height")
    ap.add_argument("--zmin", type=float, default=1.25)
    ap.add_argument("--zmax", type=float, default=1.90)
    ap.add_argument("--hair", type=float, default=0.55, help="hair above the face box, x face height")
    ap.add_argument("--chin", type=float, default=0.15)
    ap.add_argument("--side", type=float, default=0.15, help="side margin, x face width")
    ap.add_argument("--top", type=float, default=0.05, help="headroom above the hair, x crop height")
    ap.add_argument("--edge", type=float, default=0.06, help="min distance face-to-crop edge, x crop width")
    ap.add_argument("--feather", type=int, default=560, help="max soft-matte ramp, output px (was 220 linear)")
    ap.add_argument("--matte-mode", choices=["defocus", "black"], default="defocus",
                    help="defocus = blurred + dimmed neighbour (default); black = the old solid matte")
    ap.add_argument("--matte-blur", type=float, default=46.0, help="defocus blur radius, output px")
    ap.add_argument("--matte-dim", type=float, default=0.42, help="defocus brightness multiplier (0..1)")
    ap.add_argument("--feather-min", type=int, default=320, help="soft-matte ramp floor for a close neighbour (was 80, then 160); progressive defocus makes a wide ramp safe")
    ap.add_argument("--nb-pad", type=int, default=60, help="matte core starts this far before the neighbour face")
    ap.add_argument("--maxw-min", type=int, default=620)
    ap.add_argument("--maxw-max", type=int, default=900)
    ap.add_argument("--fps", type=float, default=10.0, help="face sampling rate")
    ap.add_argument("--split", type=float, default=0.85, help="per-piece crops when a run only reaches this share of its target zoom")
    a = ap.parse_args()

    import cv2
    pp = Path(a.project)
    proj = json.loads(pp.read_text(encoding="utf-8"))
    src = proj["src"]
    SW, SH = (int(v) for v in subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", src],
        capture_output=True, text=True, check=True).stdout.strip().split(","))
    W, H = int(proj.get("width", 1920)), int(proj.get("height", 1080))
    fps = float(proj.get("fps", 30))
    row = [r.strip() for r in a.row.split(",")]
    tside = dict(kv.split("=") for kv in a.text_side.split(","))
    det = cv2.FaceDetectorYN.create(str(find_model(Path(a.kit) if a.kit else None)), "", (320, 320), 0.6, 0.3, 50)

    # speaker runs = consecutive clips of one beat number ("1a", "1b" -> beat 1)
    runs, cur, key = [], [], None
    for s in proj["shots"]:
        if s.get("kind") != "clip":
            continue
        m = re.match(r"\s*(\d+)", str(s.get("beat", "")))
        k = (m.group(1) if m else s["i"], s.get("who"))
        if k != key and cur:
            runs.append(cur); cur = []
        cur.append(s); key = k
    if cur:
        runs.append(cur)

    log = [f"standframe {pp.name}: source {SW}x{SH}, output {W}x{H}, row {row}, face {a.face}, zoom {a.zmin}-{a.zmax}"]
    for run in runs:
        who = str(run[0].get("who", "")).lower()
        if who not in row:
            log.append(f"run shots {[s['i'] for s in run]}: who '{who}' not in --row, left unchanged"); continue
        per = [pick_target(sample_faces(src, s["src_in"], s["frames"] / fps, a.fps, 0.5, det, SW, SH),
                           row.index(who), len(row)) for s in run]
        side = tside.get(who, "right")
        P = plan_run([p for pp_ in per for p in pp_], side, SW, SH, W, H, a)
        groups = [(run, P)]
        # The source camera itself moves (handheld): one locked crop for a drifting run backs the zoom off
        # and floats the speaker. The pieces of a run are already audio jump cuts, so a fresh locked crop
        # per piece reads as a cut, not a camera move.
        if len(run) > 1 and "error" not in P and P["zoom"] < a.split * P["ztarget"]:
            parts = [plan_run(pp_, side, SW, SH, W, H, a) for pp_ in per]
            if all("error" not in q for q in parts):
                log.append(f"run shots {[s['i'] for s in run]} ({who}): camera drift, one crop only reaches "
                           f"{P['zoom']}x of {P['ztarget']}x -> one locked crop PER PIECE")
                groups = [([s], q) for s, q in zip(run, parts)]
        for grp, P in groups:
          ids = [s["i"] for s in grp]
          if "error" in P:
            log.append(f"run shots {ids} ({who}): NOT FRAMED - {P['error']}"); continue
          for s in grp:
              s.update(crop_x=P["crop_x"], crop_y=P["crop_y"], crop_w=P["crop_w"], crop_h=P["crop_h"],
                       side=P["side"], maxw=P["maxw"], push=None, frame_lock=True)
              s.pop("punch", None)
              if P["matte"]:
                  s["matte"] = P["matte"]
              else:
                  s.pop("matte", None)
              s["framing"] = {"tool": "standframe", "zoom": P["zoom"], "face_h_out": P["face_h_out"],
                              "head_top_out": P["head_top_out"], "chin_out": P["chin_out"], "notes": P["notes"]}
          m = P["matte"]
          log.append(f"run shots {ids} ({who}): crop {P['crop_x']},{P['crop_y']} {P['crop_w']}x{P['crop_h']} zoom {P['zoom']}x "
                     f"face_h {P['face_h_out']}px x={P['face_x_out']} head top {P['head_top_out']}px chin {P['chin_out']}px "
                     f"text {side} maxw {P['maxw']} matte {('%d-%d f%d' % (m['x0'], m['x1'], m['feather'])) if m else 'none'} "
                     f"target {P['found']}/{P['samples']}" + ("".join(f"\n     - {n}" for n in P["notes"])))
    out = Path(a.write) if a.write else pp
    if out == pp:
        shutil.copy2(pp, pp.with_name(pp.stem + ".preframe-stand.json"))
    out.write_text(json.dumps(proj, indent=1, ensure_ascii=False), encoding="utf-8")
    out.with_suffix(".stand.txt").write_text("\n".join(log) + "\n", encoding="utf-8")
    print("\n".join(log))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
