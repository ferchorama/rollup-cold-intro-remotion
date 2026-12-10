#!/usr/bin/env python3
"""place.py: placed-plate framing for close-up broadcast sources (operator, 2026-12-09, Illia NEAR v2).

The stream's cameras are already close-ups and broadcast graphics (ON AIR, sponsor bug, EP tag, chyron)
box every crop, so zooming until the face sits on a third pushed faces to 1.5-3.8x ("faces too zoomed in",
"faces centred instead of on the side"). The operator chose: the widest CLEAN region at its minimum
(height-fill) zoom, the face on one third, the uncovered side a blurred fill (Remotion `PlacedPlate`).

For every clip shot of `project_X.json` (after `assemble`) this writes `project_X.framed.json` with
  crop_x/y/w/h  = the clean source region of the shot's layout (any aspect)
  place         = {x, fill, feather, blur, dim}: plate output x, side that gets the blurred fill
  side / maxw   = caption side (guest left, hosts right) and width from the face box (p10/p90 over the shot)
  frame_lock    = true (introkit frame never moves it)
then
  * one placement per run of pieces from the same take (no jump in a filler cut),
  * face-size match across a broadcast layout switch inside one beat: when the on-screen face changes by
    more than `match_tol`, the bigger side drops to its tall clean region (`<region>_tall`) and the
    smaller side tightens to the same face height, face kept at the same screen height (Illia A v2:
    panel 599 px -> full 747 px read as "an unnecessary zoom"; matched at 687 px).

Config lives in sets.json under "place":
  "place": {"layouts": {"C": "panel", "I": "full", "R": "full"},
            "clean": {"panel": [x,y,w,h], "full": [...], "full_tall": [...], "andy": [...]},
            "who_clean": {"andy": "andy"},
            "classifier": {"rect": [x,y,w,h], "full_guest": {"mean_gt": 170, "std_lt": 25},
                           "full_host": {"mean_lt": 120}},
            "guest_face_x": 0.665, "host_face_x": 0.335, "feather": 240, "blur": 48, "dim": 0.5,
            "match_tol": 0.06}
The classifier reads one grey patch (the composite's left column): bright + flat = guest full layout (I),
dark = host full layout (R), else the composite (C). Measure it once per show format.

  python scripts/place.py --sets sets.json --project project_A.json --source "<video>"
Runs in the kit's project environment (ROLLUP_WORK_DIR), like remokit.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np

W, H = 1920, 1080
HERE = Path(__file__).resolve().parent
YUNET = HERE.parent / "rollup-cold-intro" / "assets" / "models" / "face_detection_yunet_2023mar.onnx"


def main() -> None:
    import cv2
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sets", required=True)
    ap.add_argument("--project", required=True)
    ap.add_argument("--source", help="source video (default: the project's src)")
    ap.add_argument("--out", help="default: project_X.framed.json beside the project")
    a = ap.parse_args()
    cfg = json.loads(Path(a.sets).read_text(encoding="utf-8"))["place"]
    pp = Path(a.project)
    p = json.loads(pp.read_text(encoding="utf-8"))
    src = a.source or p["src"]
    cap = cv2.VideoCapture(src)
    det = cv2.FaceDetectorYN.create(str(YUNET), "", (W, H), 0.6)
    cl = cfg["classifier"]

    def frame(t):
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, f = cap.read()
        if not ok:
            raise SystemExit(f"place: cannot read {src} at {t:.2f}s")
        return f

    def layout(f):
        x, y, w, h = cl["rect"]
        q = cv2.resize(f[y:y + h, x:x + w], (56, 28)).astype(np.float32)
        m, s = float(q.mean()), float(q.std())
        if m > cl["full_guest"]["mean_gt"] and s < cl["full_guest"]["std_lt"]:
            return "I"
        if m < cl["full_host"]["mean_lt"]:
            return "R"
        return "C"

    def faces(s, rect):
        rx, ry, rw, rh = rect
        rows = []
        a0, b0 = s["src_in"], s["src_in"] + s["frames"] / p.get("fps", 30)
        for t in np.arange(a0 + 0.03, b0 - 0.02, 0.15):
            _, fs = det.detect(frame(t))
            fs = [q for q in (fs if fs is not None else []) if rx <= q[0] + q[2] / 2 <= rx + rw
                  and ry <= q[1] + q[3] / 2 <= ry + rh and q[4] > 0.7]
            if fs:
                q = max(fs, key=lambda q: q[3])
                rows.append([q[0], q[1], q[0] + q[2], q[1] + q[3]])
        if not rows:
            raise SystemExit(f"place: no face in shot {s['i']} inside {rect}")
        return np.array(rows, float)

    def plan(s, key, R):
        rx, ry, rw, rh = cfg["clean"][key] if isinstance(key, str) else key
        z = H / rh
        pw = rw * z
        guest = s["who"] == "guest"
        cx = float(np.median((R[:, 0] + R[:, 2]) / 2))
        target = (cfg["guest_face_x"] if guest else cfg["host_face_x"]) * W
        px = target - (cx - rx) * z
        px = max(px, W - pw) if guest else min(px, 0.0)   # never a gap on the face side
        return dict(rect=[rx, ry, rw, rh], z=z, px=float(round(px)), pw=pw, guest=guest,
                    lo=float(np.percentile(R[:, 0], 10)), hi=float(np.percentile(R[:, 2], 90)),
                    fh=float(np.median(R[:, 3] - R[:, 1])), cy=float(np.median((R[:, 1] + R[:, 3]) / 2)))

    shots = [s for s in p["shots"] if s["kind"] == "clip"]
    P = {}
    for s in shots:
        lay = layout(frame(s["src_in"] + 0.1))
        key = cfg.get("who_clean", {}).get(s["who"]) or cfg["layouts"][lay]
        R = faces(s, cfg["clean"][key])
        P[s["i"]] = dict(plan(s, key, R), key=key, lay=lay, R=R)

    # runs = consecutive pieces of one speaker (a beat); groups = same clean region inside a run
    runs = []
    for s in shots:
        if runs and runs[-1][-1]["who"] == s["who"] and runs[-1][-1]["i"] + 1 == s["i"]:
            runs[-1].append(s)
        else:
            runs.append([s])
    for run in runs:
        groups = []
        for s in run:
            if groups and P[groups[-1][-1]["i"]]["key"] == P[s["i"]]["key"]:
                groups[-1].append(s)
            else:
                groups.append([s])
        # face-size match across a layout switch inside the beat
        if len(groups) == 2:
            g1, g2 = groups
            f1 = np.mean([P[s["i"]]["fh"] * P[s["i"]]["z"] for s in g1])
            f2 = np.mean([P[s["i"]]["fh"] * P[s["i"]]["z"] for s in g2])
            if abs(f1 / f2 - 1) > cfg.get("match_tol", 0.06):
                big, small = (g1, g2) if f1 > f2 else (g2, g1)
                tall = cfg["clean"].get(P[big[0]["i"]]["key"] + "_tall")
                if tall:
                    for s in big:
                        P[s["i"]].update(plan(s, tall, P[s["i"]]["R"]))
                fb = np.mean([P[s["i"]]["fh"] * P[s["i"]]["z"] for s in big])
                ytar = np.mean([(P[s["i"]]["cy"] - P[s["i"]]["rect"][1]) * P[s["i"]]["z"] for s in big])
                for s in small:
                    q = P[s["i"]]
                    rx, ry, rw, rh = q["rect"]
                    z = fb / q["fh"]
                    nh = H / z
                    if nh <= rh:                                # tighten inside the clean region
                        ny = min(max(q["cy"] - ytar / z, ry), ry + rh - nh)
                        q.update(plan(s, [rx, round(ny), rw, round(nh)], q["R"]))
                print(f"place: beat {[s['i'] for s in run]}: face {f1:.0f} -> {f2:.0f} px across a layout switch; "
                      f"matched at {np.mean([P[s['i']]['fh'] * P[s['i']]['z'] for s in run]):.0f} px")
        for g in groups:                                        # one placement per take
            px = round(float(np.mean([P[s["i"]]["px"] for s in g])))
            for s in g:
                P[s["i"]]["px"] = px

    for s in shots:
        q = P[s["i"]]
        rx, ry, rw, rh = q["rect"]
        flo = q["px"] + (q["lo"] - rx) * q["z"]
        fhi = q["px"] + (q["hi"] - rx) * q["z"]
        cap_w = (flo - 96 - 48 - 40) if q["guest"] else (W - fhi - 96 - 48 - 40)
        fill = "left" if q["px"] > 0.5 else ("right" if q["px"] + q["pw"] < W - 0.5 else "none")
        s.update(crop_x=int(rx), crop_y=int(ry), crop_w=int(rw), crop_h=int(rh), frame_lock=True, push=None,
                 side="left" if q["guest"] else "right", maxw=int(max(560, min(900, cap_w))),
                 place={"x": q["px"], "fill": fill, "feather": cfg.get("feather", 240),
                        "blur": cfg.get("blur", 48), "dim": cfg.get("dim", 0.5)})
        print(f"place: shot {s['i']:2d} {s['who']:6s} {q['lay']} {q['key'] if isinstance(q['key'], str) else 'tight'}"
              f" zoom {q['z']:.2f} face {q['fh'] * q['z']:.0f}px at x {q['px'] + (np.median((q['R'][:, 0] + q['R'][:, 2]) / 2) - rx) * q['z']:.0f}"
              f"  fill {fill} text {s['side']} maxw {s['maxw']}")
    out = Path(a.out) if a.out else pp.with_name(pp.stem + ".framed.json")
    out.write_text(json.dumps(p, indent=2), encoding="utf-8")
    print(f"place: wrote {out}")


if __name__ == "__main__":
    os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
    main()
