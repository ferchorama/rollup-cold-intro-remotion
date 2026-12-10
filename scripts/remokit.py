#!/usr/bin/env python3
"""remokit -- Remotion renderer for The Rollup cold open.

The editorial / framing / QC pipeline is unchanged and lives in the original skill
(`rollup-cold-intro`, "the kit"): scan-defects, signals, assemble, vet, frame, caption_fit,
retime, qc, edges. This tool replaces only introkit's `build` (ffmpeg base + PIL overlay) with a
Remotion render, and reuses the kit's own audio stage and AAC remaster unchanged, so every
loudness / speech / end-fade contract and number stays exactly the kit's.

    python scripts/remokit.py build --project P.framed.json --words words_A.json
    python scripts/remokit.py stills --project P.framed.json --words words_A.json --at 0.4,3.2,19.6
    python scripts/remokit.py prep  ...   (props + media only)
    python scripts/remokit.py audio ...   (kit audio stage + AAC remaster only)
    python scripts/remokit.py render ...  (Remotion picture only, needs prep)
    python scripts/remokit.py mux ...     (picture + AAC -> deliverable)

The kit ships inside this skill (./rollup-cold-intro); --kit <folder> overrides it for kit development.
The kit's environment lives in the project being worked on (<work>/.rollup-env/cold-intro),
never inside the kit folder.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
REMOTION_DIR = SKILL / "remotion"


# --------------------------------------------------------------------------- kit + interpreter

#: The kit is bundled: this skill is complete on its own and never looks outside its folder.
#: The folder keeps the name "rollup-cold-intro" on purpose: the kit derives its per-project
#: env slug from it (<work>/.rollup-env/cold-intro), so existing projects keep their toolchain.
BUNDLED_KIT = SKILL / "rollup-cold-intro"


def find_kit(arg: str | None) -> Path:
    c = Path(arg).expanduser() if arg else BUNDLED_KIT
    if (c / "scripts" / "introkit.py").exists():
        return c.resolve()
    sys.exit(f"[remokit] kit not found at {c} (the skill copy is incomplete: re-clone it)")


def _kit_arg(argv: list[str]) -> str | None:
    for k, a in enumerate(argv):
        if a == "--kit" and k + 1 < len(argv):
            return argv[k + 1]
        if a.startswith("--kit="):
            return a.split("=", 1)[1]
    return None


def maybe_reexec(argv: list[str]) -> None:
    """Always run inside the project's kit venv when it exists, whatever interpreter launched us.

    The caption layout is solved with Pillow/FreeType (ink boxes, the claim word's wdth axis). A different
    Pillow draws different type: measured 2026-12-08, system Pillow 11.3 / FreeType 2.13 vs the venv's
    Pillow 13.0 / FreeType 2.14 moved claim words 1-9 px and changed PROGRAMMABLE's wdth 73 -> 72
    (SSIM 0.97 on that page). Pinning the venv keeps the look identical on every machine and re-render."""
    if os.environ.get("REMOKIT_NO_REEXEC"):
        return
    kit = find_kit(_kit_arg(argv))
    # The kit's environment lives in the project, not in the kit folder.
    sys.path.insert(0, str(kit / "scripts"))
    import workenv  # noqa: E402
    try:
        py = workenv.venv_python(workenv.env_home())
    except Exception:
        py = None
    if py is not None and py.exists():
        if os.path.normcase(str(Path(sys.executable).resolve())) == os.path.normcase(str(py.resolve())):
            return
        env = dict(os.environ, REMOKIT_NO_REEXEC="1", INTROKIT_NO_REEXEC="1")
        sys.exit(subprocess.run([str(py), str(Path(__file__).resolve()), *argv], env=env).returncode)
    try:
        import numpy  # noqa: F401
        import PIL  # noqa: F401
    except ImportError:
        sys.exit(f"[remokit] no kit venv at {py} and numpy/Pillow missing: run rollup-cold-intro/setup.ps1 -Work <project>")
    print(f"[remokit] WARN no project venv at {py}: using {sys.executable} (Pillow {PIL.__version__}); caption "
          "metrics can differ from venv builds. Set ROLLUP_WORK_DIR to the project folder.", flush=True)


_IK = None   # the loaded kit module (next_name uses its version ledger)


def load_kit(kit: Path):
    sys.path.insert(0, str(kit / "scripts"))
    os.environ.setdefault("INTROKIT_NO_REEXEC", "1")
    import introkit  # noqa: E402
    global _IK
    _IK = introkit
    return introkit


# --------------------------------------------------------------------------- project

def load_project(ik, a) -> tuple[dict, Path, Path, dict]:
    """Same path resolution as `introkit build` (relative to the project file, bundled assets)."""
    pp = Path(a.project).expanduser().resolve()
    proj = json.loads(pp.read_text(encoding="utf-8"))
    base = pp.parent
    proj = {k: v for k, v in proj.items() if not k.startswith("_comment")}

    def rp(v: str) -> str:
        q = Path(v).expanduser()
        return str((q if q.is_absolute() else base / q).resolve())

    proj["src"] = rp(proj["src"])
    ik.apply_asset_defaults(proj)
    # cue name ('pressure') -> path, exactly as `introkit build --music` resolves it;
    # --music is the per-run override of the project's choice
    proj["music"] = ik.resolve_music(getattr(a, "music", None) or proj.get("music"))
    for k in ("music", "logo", "fonts_dir"):
        if proj.get(k):
            proj[k] = rp(proj[k])
    if proj.get("cards", {}).get("portrait_image"):
        proj["cards"]["portrait_image"] = rp(proj["cards"]["portrait_image"])
    for k, v in list(proj.get("sfx", {}).items()):
        if k.endswith("_format") or k.endswith("_at") or v is None or not isinstance(v, str):
            continue
        proj["sfx"][k] = rp(v)
    if getattr(a, "impact_sfx", False):
        # opt-in: the kit's deep boom on every cut after the first (kit contract, normalised to -21 dB RMS)
        proj.setdefault("sfx", {})["boom"] = str(ik.DEFAULT_ASSETS["sfx"]["boom"])
    proj["_fonts_cli"] = getattr(a, "fonts", None)
    if proj.get("cards", {}).get("portrait_image"):
        # kit rule 016 portrait still is a PIL-path feature; the Remotion title card is drawn over
        # LIVE, darkened footage of the first guest clip by design, so the still is not used here.
        print("[remokit] note: cards.portrait_image is used only by `introkit build`; the Remotion "
              "title card runs over live guest footage (SKILL.md, Title card)")
    out_dir = ik.resolve_out_dir(proj, a.out, base)
    # one scratch folder PER VERSION (props.json, picture.mp4, audio/ and segments would collide
    # when A / B / C are built in parallel, or leak between versions): <out>/work/<name>/
    work = out_dir / "work" / proj["name"]
    work.mkdir(parents=True, exist_ok=True)
    wp = Path(a.words).expanduser() if a.words else out_dir / "work" / "words.json"
    words = json.loads(wp.read_text(encoding="utf-8"))
    return proj, out_dir, work, words


def css(c) -> str:
    return "#%02X%02X%02X" % tuple(int(v) for v in c[:3])


# --------------------------------------------------------------------------- type system + layout

FONT_DIR = SKILL / "assets" / "fonts"


def set_font_dir(arg: str | None) -> None:
    """--fonts DIR: use DIR's copies of the three Remotion faces (same file names) for BOTH the PIL
    layout and the browser, so maxw / face clearance stay solved on the faces actually rendered.
    A face missing from DIR falls back to the bundled one. The kit's PIL faces (Anton / Playfair /
    Barlow, `fonts_dir`) are not Remotion faces and are never read here."""
    global FONT_DIR
    if not arg:
        return
    d = Path(arg).expanduser().resolve()
    if not d.is_dir():
        sys.exit(f"[remokit] --fonts {d}: not a folder")
    have = [fn for fn in (CLAIM_FILE, SERIF_FILE, MONO_FILE) if (d / fn).exists()]
    if not have:
        sys.exit(f"[remokit] --fonts {d}: none of {CLAIM_FILE}, {SERIF_FILE}, {MONO_FILE} found")
    FONT_DIR = d
    print(f"[remokit] fonts from {d} ({', '.join(have)}; others bundled)")


def font_path(fn: str) -> Path:
    p = FONT_DIR / fn
    return p if p.exists() else SKILL / "assets" / "fonts" / fn
CLAIM_FILE = "Archivo[wdth,wght].ttf"        # variable: wght 100-900, wdth 62-125
SERIF_FILE = "InstrumentSerif-Italic.ttf"
MONO_FILE = "JetBrainsMono[wght].ttf"

# The kit's line kinds keep their editorial meaning; the faces are new.
#   anton    -> CLAIM    Archivo Black, expanded (wdth flexes per word to fit, size never shrinks)
#   anton+gold -> HIGHLIGHT  claim knocked out of a solid gold bar
#   playfair -> VOICE    Instrument Serif Italic
#   barlow   -> SUPPORT  Archivo SemiBold, normal width
THEME = {
    "anton": dict(file=CLAIM_FILE, wght=900, wdth=125, gap=0.30, upper=True),
    "playfair": dict(file=SERIF_FILE, wght=None, wdth=None, gap=0.24, upper=False),
    "barlow": dict(file=CLAIM_FILE, wght=620, wdth=100, gap=0.27, upper=True),
}
WDTH_MIN = 72          # never condense a claim below this (legibility)
LEAD = 22              # px between stacked rows


class Layout:
    """introkit's v12 contract (ONE size per family for the whole intro, balanced word-boundary
    wraps inside maxw, block centred on cy or ink anchored to caption_bottom), re-solved for the
    Remotion type system. Long claim words flex the WIDTH axis to fit instead of shrinking."""

    def __init__(self, ik, proj):
        from PIL import ImageFont
        self.ImageFont = ImageFont
        self.proj = proj
        self.cache = {}
        self.W = proj["width"]
        pa = float(proj.get("caption_size_anton") or 190)
        pp = float(proj.get("caption_size_playfair") or 100)
        self.size = {"anton": round(pa * 0.84), "playfair": round(pp * 1.22), "barlow": None}

    def font(self, kind, size, wdth=None):
        th = THEME[kind]
        key = (kind, int(round(size)), wdth)
        if key not in self.cache:
            f = self.ImageFont.truetype(str(font_path(th["file"])), int(round(size)))
            if th["wght"] is not None:
                f.set_variation_by_axes([th["wght"], wdth or th["wdth"]])
            self.cache[key] = f
        return self.cache[key]

    def tok(self, kind, size, text, cap):
        """Token with its own wdth: claims start fully expanded and condense only as far as cap needs."""
        th = THEME[kind]
        wd = th["wdth"]
        if kind == "anton":
            while wd > WDTH_MIN:
                b = self.font(kind, size, wd).getbbox(text)
                if b[2] - b[0] <= cap:
                    break
                wd -= 1
        b = self.font(kind, size, wd).getbbox(text)
        return dict(text=text, kind=kind, size=size, wdth=wd, bbox=b, w=b[2] - b[0])

    def row_w(self, toks):
        w = 0.0
        for k, t in enumerate(toks):
            w += t["w"] + (t["size"] * THEME[t["kind"]]["gap"] if k else 0.0)
        return w

    def wrap(self, toks, cap):
        import itertools
        rows, cur = [], []
        for t in toks:
            if cur and self.row_w(cur + [t]) > cap:
                rows.append(cur)
                cur = [t]
            else:
                cur = cur + [t]
        if cur:
            rows.append(cur)
        n = len(rows)
        if n < 2 or len(toks) < 3:
            return rows
        out, best = rows, max(self.row_w(r) for r in rows)
        for cuts in itertools.combinations(range(1, len(toks)), n - 1):
            parts, prev = [], 0
            for c in cuts:
                parts.append(toks[prev:c])
                prev = c
            parts.append(toks[prev:])
            if any(not p for p in parts) or any(self.row_w(p) > cap for p in parts):
                continue
            w = max(self.row_w(p) for p in parts)
            if w < best - 0.5:
                best, out = w, parts
        return out

    def fit_claim_size(self, shots, words):
        """One claim size for the whole intro: the largest that lets every claim word fit its
        shot's maxw at wdth >= WDTH_MIN (rule 050: one size per family, never per line)."""
        S = self.size["anton"]
        for s in shots:
            if s["kind"] != "clip":
                continue
            wl = words.get(str(s["i"]), [])
            for ln in s.get("lines", []):
                if ln["kind"] != "anton":
                    continue
                for i in ln["words"]:
                    t = wl[i]["w"].upper()
                    while S > 90:
                        b = self.font("anton", S, WDTH_MIN).getbbox(t)
                        if b[2] - b[0] <= s.get("maxw", 900):
                            break
                        S -= 2
        self.size["anton"] = S
        return S

    def shot(self, shot, wl):
        proj, W = self.proj, self.W
        side = shot.get("side", "left")
        cap = shot.get("maxw", 900)
        firsts = set()
        if proj.get("caption_capitalise", True):
            fs = {}
            for ln in shot.get("lines", []):
                for i in ln["words"]:
                    pg = ln.get("page", 0)
                    fs[pg] = min(fs.get(pg, 10 ** 9), i)
            firsts = set(fs.values())

        rows = []
        for ln in shot.get("lines", []):
            kind = ln["kind"]
            size = self.size[kind] or round(float(ln.get("size", 88)) * 0.8)
            gold = set(ln.get("gold", []))
            toks = []
            for i in ln["words"]:
                if i >= len(wl):      # a line index past the shot's word list (e.g. retime kept an index of a word that
                    #                   `vet --write` / cleanup dropped): skip it instead of crashing the build
                    print(f"[remokit] WARN shot {shot.get('i')}: caption index {i} is past its {len(wl)} words; skipped "
                          f"(re-run `introkit retime` or fix lines[].words)", flush=True)
                    continue
                t0 = wl[i]["w"][:1].upper() + wl[i]["w"][1:] if i in firsts else wl[i]["w"]
                t = t0.upper() if THEME[kind]["upper"] else t0
                tk = self.tok(kind, size, t, cap)
                tk["i"] = i
                toks.append(tk)
            for group in self.wrap(toks, cap):
                rows.append(dict(kind=kind, size=size, words=group, gold=gold, page=ln.get("page", 0),
                                 tw=self.row_w(group)))
        out = []
        bottom = shot.get("caption_bottom", proj.get("caption_bottom"))
        for pg in sorted(set(r["page"] for r in rows)):
            stack, y = [], 0.0
            for r in (r for r in rows if r["page"] == pg):
                f = self.font(r["kind"], r["size"], r["words"][0]["wdth"])
                asc, desc = f.getmetrics()
                b3 = max(w["bbox"][3] for w in r["words"])
                stack.append(dict(r=r, asc=asc, desc=desc, y=y, ink_bot=y + b3))
                y += asc + desc + LEAD
            total = y - LEAD
            y0 = (float(bottom) - max(s["ink_bot"] for s in stack)) if bottom else shot.get("cy", 520) - total / 2
            for st in stack:
                r = st["r"]
                x = 96 if side == "left" else W - 96 - r["tw"]
                if shot.get("align") == "center":
                    x = (W - r["tw"]) / 2
                elif shot.get("margin_x") is not None:
                    x = shot["margin_x"] if side == "left" else W - shot["margin_x"] - r["tw"]
                for w in r["words"]:
                    hl = w["i"] in r["gold"] and r["kind"] == "anton"
                    top = y0 + st["y"]
                    b = w["bbox"]
                    th = THEME[r["kind"]]
                    out.append(dict(
                        i=w["i"], text=w["text"], kind=r["kind"], size=r["size"], page=pg,
                        wght=th["wght"], wdth=w["wdth"], gold=hl,
                        colour="#FFFFFF" if r["kind"] != "playfair" else "#F4EEE4",
                        x=round(x, 2), top=round(top, 2), lh=st["asc"] + st["desc"], asc=st["asc"],
                        ink=[round(x + b[0], 1), round(top + b[1], 1), round(x + b[2], 1), round(top + b[3], 1)],
                        t=float(wl[w["i"]]["t"]), e=float(wl[w["i"]].get("e", wl[w["i"]]["t"] + 0.3))))
                    x += w["w"] + r["size"] * th["gap"]
        return out, side


# --------------------------------------------------------------------------- media helpers

def scrim_png(path: Path, side: str, W: int, H: int):
    """Design-system scrim, exact maths (peak alpha kept < 245/255)."""
    import numpy as np
    from PIL import Image
    x = np.arange(W, dtype=np.float32) / W
    y = np.arange(H, dtype=np.float32)[:, None] / H
    # design-system scrim, pushed deeper and wider for the brighter type colours (peak still < 245/255)
    ramp = (np.clip((0.74 - x) / 0.74, 0, 1) ** 0.9 if side == "left" else np.clip((x - 0.26) / 0.74, 0, 1) ** 0.9)
    a = ramp[None, :] * 0.94 + 0.30 * np.clip((y - 0.52) / 0.48, 0, 1) ** 1.3
    al = (np.clip(a, 0, 0.95) * 255).astype(np.uint8)
    z = np.zeros_like(al)
    Image.fromarray(np.dstack([z, z, z, al]), "RGBA").save(path, compress_level=3)


def matte_png(path: Path, m: dict, W: int, H: int):
    import numpy as np
    from PIL import Image
    x = np.arange(W, dtype=np.float32)
    f = max(1, int(m.get("feather", 90)))
    x0, x1 = int(m["x0"]), int(m["x1"])
    lft = (x - (x0 - f)) / f if x0 > 0 else np.full(W, 1e9, np.float32)
    rgt = ((x1 + f) - x) / f if x1 < W else np.full(W, 1e9, np.float32)
    t = np.clip(np.minimum(lft, rgt), 0, 1)
    if m.get("curve", "linear") == "smooth":
        # smootherstep (2026-12-07, operator: "too harsh with the black gradient"): a linear ramp shows hard
        # start / end lines (Mach bands); this one is flat at both ends, so the edge cannot be seen
        t = t * t * t * (t * (t * 6 - 15) + 10)
    a = (t * 255).astype(np.uint8)
    al = np.repeat(a[None, :], H, 0)
    z = np.zeros_like(al)
    Image.fromarray(np.dstack([z, z, z, al]), "RGBA").save(path, compress_level=3)


def strip_vignette(grade: str | None) -> str | None:
    """The plate is the full source frame (Remotion crops it), so a vignette here would sit in the
    wrong place; the composition draws none. Contrast / sharpening terms are kept."""
    if not grade:
        return None
    parts = [p for p in grade.split(",") if not p.strip().startswith("vignette")]
    return ",".join(parts) or None


def music_envelope(ik, ff: str, music: str, fps: int, n_frames: int, offset: float = 0.0) -> tuple[list, list]:
    """Per-frame low-end energy (beat) and positive spectral flux (onset), 0..1, from the bed.
    offset = the project's music_offset (back-timed bed), so the visuals follow the music actually heard."""
    import numpy as np
    sr = 22050
    try:
        x = ik.ffseek.extract_pcm(ff, music, sr=sr, channels=1)
        x = np.asarray(x, np.float32).reshape(-1)
        o = int(round(float(offset) * sr))
        x = x[o:] if o >= 0 else np.concatenate([np.zeros(-o, np.float32), x])
    except Exception as exc:  # noqa: BLE001
        print(f"[remokit] WARN music envelope skipped: {exc}")
        return [0.0] * n_frames, [0.0] * n_frames
    hop, win = sr / fps, 2048
    freqs = np.fft.rfftfreq(win, 1 / sr)
    lo = (freqs >= 35) & (freqs <= 180)
    hi = (freqs >= 1500) & (freqs <= 8000)
    bass, flux, prev = [], [], None
    w = np.hanning(win).astype(np.float32)
    for k in range(n_frames):
        a = int(k * hop)
        seg = x[a:a + win]
        if len(seg) < win:
            seg = np.pad(seg, (0, win - len(seg)))
        sp = np.abs(np.fft.rfft(seg * w))
        bass.append(float(np.sqrt(np.mean(sp[lo] ** 2))))
        cur = np.log1p(sp[lo | hi])
        flux.append(0.0 if prev is None else float(np.sum(np.clip(cur - prev, 0, None))))
        prev = cur
    b, o = np.array(bass), np.array(flux)

    def norm(v):
        top = np.percentile(v, 97) if np.any(v > 0) else 1.0
        return np.clip(v / (top + 1e-9), 0, 1)
    b = norm(b)
    o = norm(o)
    o = np.where(o > 0.45, o, 0.0)              # keep only real hits
    dec = np.zeros_like(o)                      # each hit decays over ~5 frames
    for k in range(len(o)):
        dec[k] = max(o[k], (dec[k - 1] * 0.62) if k else 0)
    return [round(float(v), 3) for v in b], [round(float(v), 3) for v in dec]


# --------------------------------------------------------------------------- prep

_UP = {}


def upscale_plate(ik, a, ff, ffprobe, seg: Path, n: int, fps: int, r0: dict, r1: dict | None,
                  W: int, H: int, src_w: int, src_h: int):
    """Kit rule 037 on the Remotion path (2026-12-09, Illia NEAR: remokit had dropped it, so 3.8x host
    crops shipped as plain scaled webcam pixels). A shot zoomed past upscale.MIN_ZOOM gets the house
    Real-ESRGAN (realesr-general-x4v3 + wdn, denoise 0.5, fp16 CUDA; the kit's upscale.process_shot,
    unchanged) on the region its crop shows, rendered at its ON-SCREEN size, from the frame-exact
    segment (no second seek). Returns (plate, plateW, plateH, rect0, rect1) with the rects mapped into
    the plate, so the framing is identical and only the pixels change; None when not zoomed or
    disabled (--no-upscale / REMOKIT_NO_UPSCALE)."""
    if getattr(a, "no_upscale", False) or os.environ.get("REMOKIT_NO_UPSCALE"):
        return None
    import upscale  # the kit's house Real-ESRGAN path (kit scripts are on sys.path via load_kit)
    rects = [r0] + ([r1] if r1 else [])
    zoom = W / min(float(r["w"]) for r in rects)
    if zoom <= upscale.MIN_ZOOM:
        return None
    if "model" not in _UP:
        ok, why = upscale.available()
        if not ok:
            print(f"[remokit] WARN upscale unavailable ({why}); zoomed shots ship without Real-ESRGAN", flush=True)
            _UP["model"] = None
        else:
            _UP["model"], _UP["dev"] = upscale.load_model(upscale.weights_dir(), upscale.DENOISE, None)
            print(f"[remokit] Real-ESRGAN (general-x4v3 + wdn, denoise {upscale.DENOISE}) on {_UP['dev']}", flush=True)
    if _UP["model"] is None:
        return None
    def ev(v): return int(2 * round(v / 2))
    # margin: real context for the edge pixels AND room for Clip's settle-in (widenRect, up to ~5.5 % wider at a
    # speaker's first entry), so the upscaled plate moves exactly like the full-frame segment would
    m = 8 + int(0.04 * max(max(float(r["w"]) for r in rects), max(float(r["h"]) for r in rects)))
    x0 = max(0, ev(min(float(r["x"]) for r in rects) - m)); y0 = max(0, ev(min(float(r["y"]) for r in rects) - m))
    x1 = min(src_w, ev(max(float(r["x"]) + float(r["w"]) for r in rects) + m))
    y1 = min(src_h, ev(max(float(r["y"]) + float(r["h"]) for r in rects) + m))
    Uw, Uh = x1 - x0, y1 - y0
    k = min(4.0, zoom)                                        # plate pixels per source pixel = on-screen density
    ow, oh = ev(Uw * k), ev(Uh * k)
    key = hashlib.sha1(json.dumps([seg.name, x0, y0, Uw, Uh, ow, oh, upscale.DENOISE]).encode()).hexdigest()[:12]
    dst = seg.with_name(f"up_{key}.mp4")
    if not dst.exists():
        enc = seg_encoder(_UP.get("hw"))
        job = dict(ff=ff, before=[], after=[], src=str(seg), U=(x0, y0, Uw, Uh), out_wh=(ow, oh), n=n, fps=fps,
                   vf="format=yuv420p", enc=[*enc, "-g", "10", *ik.BT709], dst=str(dst))
        upscale.process_shot(job, model=_UP["model"], device=_UP["dev"])
        got = ik.count_frames(ffprobe, dst)
        if got != n:
            dst.unlink(missing_ok=True)
            sys.exit(f"[remokit] upscaled plate {dst.name} has {got} frames, expected {n}")
    def mp(r):
        return None if not r else dict(x=(float(r["x"]) - x0) * k, y=(float(r["y"]) - y0) * k,
                                       w=float(r["w"]) * k, h=float(r["h"]) * k)
    print(f"[remokit] upscaled {seg.name}: {Uw}x{Uh} @ {x0},{y0} -> {ow}x{oh} (zoom {zoom:.2f}x)", flush=True)
    return dst, ow, oh, mp(r0), mp(r1)


def cmd_prep(ik, a, proj, out_dir, work, words) -> Path:
    from PIL import Image
    ff = ik._which("ffmpeg", a.ffmpeg)
    ffprobe = ik._which("ffprobe", a.ffprobe)
    fps, W, H = int(proj.get("fps", 30)), int(proj["width"]), int(proj["height"])
    rw = work / "remotion"
    pub = rw / "public"
    for d in ("seg", "fonts", "img"):
        (pub / d).mkdir(parents=True, exist_ok=True)

    # the Remotion type system ships its own faces (assets/fonts, SIL OFL)
    fonts = {}
    for k, fn in (("claim", CLAIM_FILE), ("serif", SERIF_FILE), ("mono", MONO_FILE)):
        p = font_path(fn)
        dst = pub / "fonts" / fn
        if not dst.exists() or dst.stat().st_size != p.stat().st_size or dst.stat().st_mtime < p.stat().st_mtime:
            shutil.copy2(p, dst)
        fonts[k] = f"fonts/{fn}"

    src_w, src_h = ik._src_wh(ffprobe, proj["src"])
    grade = strip_vignette(proj.get("grade"))
    lay = Layout(ik, proj)
    S = lay.fit_claim_size(proj["shots"], words)
    print(f"[remokit] type: claim {S}px (wdth flex {WDTH_MIN}-125), voice {lay.size['playfair']}px")
    cards = proj.get("cards", {})
    guest_name = " ".join(str(x) for x in cards.get("name", [])).upper() or "GUEST"
    seen = set()
    for side in ("left", "right"):
        scrim_png(pub / "img" / f"scrim_{side}.png", side, W, H)

    shots_out, f0, clip_n, dip_n = [], 0, 0, 0
    clip_idx = [k for k, s in enumerate(proj["shots"]) if s["kind"] == "clip"]
    last_clip = clip_idx[-1] if clip_idx else -1
    for k, s in enumerate(proj["shots"]):
        n = int(s["frames"])
        if s["kind"] == "clip":
            key = hashlib.sha1(json.dumps([proj["src"], s["src_in"], n, fps, grade]).encode()).hexdigest()[:12]
            dst = pub / "seg" / f"s{s['i']:02d}_{key}.mp4"
            if not dst.exists():
                before, after = ik.ffseek.video_seek_args(s["src_in"], n / fps + 0.5)
                vf = "setsar=1" + (f",{grade}" if grade else "")
                enc = seg_encoder(proj.get("_hw"))
                head = [*before, "-i", proj["src"], *after, "-vf", vf, "-frames:v", str(n), "-r", str(fps), "-an"]
                tail = ["-g", "10", "-pix_fmt", "yuv420p", *ik.BT709, str(dst)]
                p = None
                if enc[1] != "libx264":
                    try:
                        p = ik.run_decode([ff, "-y", "-hide_banner", "-loglevel", "error"], [*head, *enc, *tail], proj.get("_hw"))
                    except (Exception, SystemExit) as exc:  # noqa: BLE001
                        print(f"[remokit] nvenc segment failed ({exc}); libx264", flush=True)
                if p is None or p.returncode:
                    ik.run_decode([ff, "-y", "-hide_banner", "-loglevel", "error"],
                                  [*head, "-c:v", "libx264", "-crf", "12", "-preset", "veryfast", *tail], proj.get("_hw"))
                got = ik.count_frames(ffprobe, dst)
                if got != n:
                    dst.unlink(missing_ok=True)
                    sys.exit(f"[remokit] shot {s['i']}: segment has {got} frames, expected {n}")
            r0 = ik.shot_rect(proj, s)
            r1 = s.get("push")
            if not r1 and s.get("punch"):           # legacy centre punch -> centre-anchored end crop
                z = 1 + float(s["punch"])
                r1 = dict(x=r0["x"] + r0["w"] * (1 - 1 / z) / 2, y=r0["y"] + r0["h"] * (1 - 1 / z) / 2,
                          w=r0["w"] / z, h=r0["h"] / z)
                print(f"[remokit] shot {s['i']}: legacy centre punch (run `introkit frame` for a face-anchored push)")
            plate, pw, ph = dst, src_w, src_h
            _UP.setdefault("hw", proj.get("_hw"))
            up = None if s.get("place") else upscale_plate(ik, a, ff, ffprobe, dst, n, fps, r0, r1, W, H, src_w, src_h)
            if up:
                plate, pw, ph, r0, r1 = up
            wl = words[str(s["i"])]
            ws, side = lay.shot(s, wl)
            if not ws:
                print(f"[remokit] WARN shot {s['i']}: no caption words (gate 2 needs every word on screen)")
            pages = {}
            for w in ws:
                pages[w["page"]] = min(pages.get(w["page"], 1e9), w["t"])
            matte = None
            if s.get("matte"):
                m = s["matte"]
                mp = pub / "img" / f"matte_{int(m['x0'])}_{int(m['x1'])}_{int(m.get('feather', 90))}_{m.get('curve', 'linear')}.png"
                if not mp.exists():
                    matte_png(mp, m, W, H)
                matte = f"img/{mp.name}"
            # progressive defocus (2026-12-07, operator on B Robbie: "the blur gradient looks weird"): one sharp->blurred
            # cross-fade shows a double image (sharp + blurred sleeve) in the ramp. N stacked layers, each blurrier and
            # darker than the last and each fading in over its own band of the ramp, grow the blur with distance like
            # real depth of field, so no pixel is a mix of a sharp and a fully blurred picture.
            layers = []
            if s.get("matte") and s["matte"].get("mode", "defocus") == "defocus":   # house standard (2026-12-07)
                m = s["matte"]
                N = int(m.get("layers", 4))
                F = float(m.get("feather", 320))
                Rb, Dm = float(m.get("blur", 46)), float(m.get("dim", 0.42))
                right = int(m["x0"]) > 0
                for k in range(1, N + 1):
                    if right:
                        core = (m["x0"] - F) + k / N * F
                        fk = min(2 * F / N, core - (m["x0"] - F))
                        mk = {"x0": int(round(core)), "x1": W, "feather": max(1, int(round(fk))), "curve": "smooth"}
                    else:
                        core = (m["x1"] + F) - k / N * F
                        fk = min(2 * F / N, (m["x1"] + F) - core)
                        mk = {"x0": 0, "x1": int(round(core)), "feather": max(1, int(round(fk))), "curve": "smooth"}
                    lp = pub / "img" / f"matte_{mk['x0']}_{mk['x1']}_{mk['feather']}_smooth.png"
                    if not lp.exists():
                        matte_png(lp, mk, W, H)
                    layers.append(dict(mask=f"img/{lp.name}", blur=round(Rb * (k / N) ** 1.4, 1),
                                       dim=round(1 - (1 - Dm) * k / N, 3)))
            cap = s.get("maxw", 900)
            tb = [0, 96 + cap + 48] if side == "left" else [W - 96 - cap - 48, W]
            shots_out.append(dict(
                kind="clip", i=s["i"], **{"from": f0}, frames=n, beat=s.get("beat", ""),
                video=f"seg/{plate.name}", srcW=pw, srcH=ph,
                rect0={q: float(r0[q]) for q in "xywh"},
                rect1=({q: float(r1[q]) for q in "xywh"} if r1 else None),
                ease=s.get("push_ease", "inout"), side=side,
                scrim=f"img/scrim_{side}.png", matte=matte, hasMatte=bool(matte),
                # defocus matte (2026-12-07, operator: "a small area with a transparent grey to black and then half the
                # screen black"): the matte png is used as an ALPHA MASK over a blurred + dimmed copy of the plate,
                # not as a black overlay, so the room light carries across and the neighbour is an unreadable soft shape
                matteMode=(s.get("matte") or {}).get("mode", "defocus"),   # house standard; "black" only when asked
                matteBlur=float((s.get("matte") or {}).get("blur", 46)),
                matteDim=float((s.get("matte") or {}).get("dim", 0.42)),
                matteLayers=layers,
                firstWord=float(wl[0]["t"]) if wl else 0.0,
                words=ws, pages=[{"page": p, "start": t} for p, t in sorted(pages.items())],
                textBox=tb, place=(dict(x=float(s["place"]["x"]), fill=s["place"].get("fill", "left"),
                                         feather=float(s["place"].get("feather", 220)),
                                         blur=float(s["place"].get("blur", 48)), dim=float(s["place"].get("dim", 0.5)))
                                    if s.get("place") else None),
                maskBelow=(float(s["mask_below"]) if s.get("mask_below") is not None else None), index=clip_n, last=(k == last_clip),
                tag=speaker_tag(s, guest_name, cards, seen)))
            clip_n += 1
        elif s["kind"] == "black":
            final = all(x["kind"] == "black" for x in proj["shots"][k:]) or k == len(proj["shots"]) - 1
            prev = next((x["i"] for x in reversed(proj["shots"][:k]) if x["kind"] == "clip"), None)
            nxt = proj["shots"][k + 1]["i"] if k + 1 < len(proj["shots"]) and proj["shots"][k + 1]["kind"] == "clip" else None
            prev_kind = proj["shots"][k - 1]["kind"] if k else None
            shots_out.append(dict(kind="black", i=s["i"], **{"from": f0}, frames=n, index=dip_n, final=final,
                                  prev=prev if prev_kind == "clip" else None, next=nxt))
            dip_n += 1
        elif s["kind"] == "card":
            shots_out.append(card_props(proj, s, f0, lay))
        elif s["kind"] == "end":
            logo = proj.get("logo")
            lim = Image.open(logo)
            dst = pub / "img" / Path(logo).name
            if not dst.exists():
                shutil.copy2(logo, dst)
            cards = proj.get("cards", {})
            shots_out.append(dict(kind="end", i=s["i"], **{"from": f0}, frames=n, logo=f"img/{dst.name}",
                                  logoW=int(cards.get("logo_w", 780)), logoH=int(round(lim.height * cards.get("logo_w", 780) / lim.width)),
                                  tagline=cards.get("tagline", "")))
        else:
            sys.exit(f"[remokit] unknown shot kind {s['kind']}")
        f0 += n

    if getattr(a, "hold_tags", False):
        hold_tag_runs(shots_out)
    if getattr(a, "plain_jumps", False):
        # a clip straight after a clip of the same speaker (a jump cut inside a beat) is a plain cut:
        # no settle-in, no light pass. The first shot of each person keeps its entry; slice cuts stay.
        for prev, cur in zip(shots_out, shots_out[1:]):
            if (prev.get("kind") == "clip" and cur.get("kind") == "clip"
                    and (prev.get("tag") or {}).get("name") == (cur.get("tag") or {}).get("name")):
                cur["plainCut"] = True
    beat, onset = music_envelope(ik, ff, proj["music"], fps, f0, proj.get("music_offset", 0.0)) if proj.get("music") else ([0.0] * f0, [0.0] * f0)
    props = dict(name=proj["name"], fps=fps, width=W, height=H, durationInFrames=f0, shots=shots_out,
                 beat=beat, onset=onset, fonts=fonts, grain=float(a.grain), intensity=float(a.intensity),
                 steady=bool(getattr(a, "steady", False)), noSweep=bool(getattr(a, "no_sweep", False)))
    pj = rw / "props.json"
    pj.write_text(json.dumps(props), encoding="utf-8")
    print(f"[remokit] prep -> {pj}  ({f0} frames, {f0 / fps:.3f} s, {clip_n} clips)")
    if not 20.0 <= f0 / fps <= 34.0:
        print(f"[remokit] WARN timeline {f0 / fps:.2f} s is outside the 20-34 s cold-open window "
              "(B2 house style: 30-34 s); re-pick spans in sets.json, do not pad")
    return pj


def seg_encoder(plan: dict | None) -> list[str]:
    """Encoder for the frame-exact source segments (an INTERMEDIATE Remotion decodes; the
    deliverable is always re-encoded libx264 CRF 15 in mux). NVENC when the kit's 1 s self-test
    passed it (rule 049: prefer the GPU), near-lossless constant QP; else libx264 CRF 12."""
    if (plan or {}).get("preview_encoder") == "h264_nvenc" and not os.environ.get("REMOKIT_NO_NVENC"):
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq", "-rc", "constqp", "-qp", "12", "-bf", "0"]
    return ["-c:v", "libx264", "-crf", "12", "-preset", "veryfast"]


def hold_tag_runs(shots_out: list) -> None:
    """--hold-tags: consecutive clip shots (jump cuts, no black between) with the same tag name share
    one tag. It types on once at the run's first shot (keeping that shot's role line) and holds,
    fading only at the run's end, instead of re-typing on every piece."""
    k = 0
    while k < len(shots_out):
        s = shots_out[k]
        name = (s.get("tag") or {}).get("name") if s.get("kind") == "clip" else None
        if not name:
            k += 1
            continue
        j = k
        while (j + 1 < len(shots_out) and shots_out[j + 1].get("kind") == "clip"
               and (shots_out[j + 1].get("tag") or {}).get("name") == name):
            j += 1
        start = s["from"]
        total = shots_out[j]["from"] + shots_out[j]["frames"] - start
        for m in range(k, j + 1):
            shots_out[m]["tag"] = dict(s["tag"])
            shots_out[m]["tagFrom"] = shots_out[m]["from"] - start
            shots_out[m]["tagTotal"] = total
            shots_out[m]["tagIndex"] = s["index"]   # one accent colour for the whole run
        k = j + 1


def speaker_tag(s, guest_name, cards, seen) -> dict:
    """Mono name tag on the text side: guest name (+ title on the first guest shot), host name."""
    who = str(s.get("who") or s.get("speaker") or "guest").lower()
    if who == "guest":
        first = "guest" not in seen
        seen.add("guest")
        return dict(name=guest_name, role=str(cards.get("title", "")).upper() if first else "")
    first = who not in seen
    seen.add(who)
    return dict(name=host_name(s, who, cards), role="HOST, THE ROLLUP" if first else "")


HOST_NAMES = {"andy": "ANDY", "robbie": "ROBBIE", "rob": "ROBBIE", "robby": "ROBBIE"}


def host_name(s, who: str, cards: dict) -> str:
    """Host NAME for the tag (SKILL.md: host name + "HOST, THE ROLLUP"), never the literal role.
    Order: the shot's `name`, then `cards.hosts[who]` (sets.json / project), then the kit's
    rule-046 host keys (andy, robbie). A bare `who: "host"` (one-host structure) takes
    `cards.host` or the only entry in `cards.hosts`; failing that it warns and shows HOST."""
    if s.get("name"):
        return str(s["name"]).upper()
    hosts = {str(k).lower(): str(v) for k, v in (cards.get("hosts") or {}).items()}
    if who in hosts:
        return hosts[who].upper()
    if who == "host":
        if cards.get("host"):
            return str(cards["host"]).upper()
        if len(hosts) == 1:
            return next(iter(hosts.values())).upper()
        print(f"[remokit] WARN shot {s.get('i')}: who='host' with no host name; set cards.host "
              "(or cards.hosts) in sets.json, or use who 'andy' / 'robbie' (rule 046)")
        return "HOST"
    return HOST_NAMES.get(who, who.upper())


def card_props(proj, s, f0, lay) -> dict:
    """Title card over LIVE guest footage: the first guest clip, its verified framing, darkened."""
    cards = proj.get("cards", {})
    clips = [x for x in proj["shots"] if x["kind"] == "clip"]
    guest = next((x for x in clips if str(x.get("who", x.get("speaker", "guest"))).lower() == "guest"), clips[0] if clips else None)
    side = guest.get("side", "left") if guest else "left"
    cap = min(float(guest.get("maxw", 900)) if guest else 900, 1100)
    name = [str(x).upper() for x in cards.get("name", [])] or ["GUEST"]
    size, wd = 260, {}
    while size > 120:
        ok = True
        for ln in name:
            t = lay.tok("anton", size, ln, cap)
            if t["w"] > cap:
                ok = False
                break
            wd[ln] = t["wdth"]
        if ok:
            break
        size -= 4
    return dict(kind="card", i=s["i"], **{"from": f0}, frames=int(s["frames"]), name=name, nameSize=size,
                nameWdth=[wd.get(ln, 100) for ln in name], title=str(cards.get("title", "")).upper(),
                venue=cards.get("venue"), plate=guest["i"] if guest else None, side=side)


# --------------------------------------------------------------------------- audio / render / mux

def cmd_audio(ik, a, proj, out_dir, work) -> Path:
    ff = ik._which("ffmpeg", a.ffmpeg)
    master = ik.stage_audio(proj, ff, work)
    aac = ik.remaster_aac(ff, master) if proj.get("remaster_aac", True) else master
    print(f"[remokit] audio -> {aac}")
    return aac


def npx() -> str:
    p = shutil.which("npx.cmd" if os.name == "nt" else "npx") or shutil.which("npx")
    if not p:
        sys.exit("[remokit] Node.js (npx) not found: install Node 18+ (https://nodejs.org) and re-run")
    return p


def ensure_node_modules():
    if (REMOTION_DIR / "node_modules" / "remotion").exists():
        return
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm") or shutil.which("npm")
    if not npm:
        sys.exit("[remokit] npm not found: install Node 18+ and re-run")
    print("[remokit] installing Remotion (one time) ...", flush=True)
    lock = (REMOTION_DIR / "package-lock.json").exists()
    r = subprocess.run([npm, "ci" if lock else "install", "--no-audit", "--no-fund"], cwd=REMOTION_DIR)
    if r.returncode and lock:            # a lockfile from another OS can miss this platform's binaries
        r = subprocess.run([npm, "install", "--no-audit", "--no-fund"], cwd=REMOTION_DIR)
    if r.returncode:
        sys.exit("[remokit] npm install failed")


def remotion_common(a, props: Path) -> list[str]:
    args = [f"--props={props}", f"--public-dir={props.parent / 'public'}"]
    if a.browser or os.environ.get("REMOKIT_BROWSER"):
        args.append(f"--browser-executable={a.browser or os.environ['REMOKIT_BROWSER']}")
    gl = gl_backend(a)
    if gl:
        args.append(f"--gl={gl}")
    return args


def gl_backend(a) -> str | None:
    """--gl wins; on Windows default to ANGLE (Chrome's GPU backend: the blur / clip-path /
    blend-mode heavy composition renders on the graphics card instead of SwiftShader).
    REMOKIT_GL overrides; `--gl swiftshader` forces CPU."""
    if a.gl:
        return a.gl
    if os.environ.get("REMOKIT_GL"):
        return os.environ["REMOKIT_GL"]
    return "angle" if os.name == "nt" else None


def cmd_render(ik, a, work) -> Path:
    ensure_node_modules()
    props = work / "remotion" / "props.json"
    if not props.exists():
        sys.exit("[remokit] run `prep` first (no props.json)")
    out = work / "remotion" / "picture.mp4"
    cmd = [npx(), "remotion", "render", "src/index.ts", "ColdOpen", str(out), *remotion_common(a, props),
           "--codec=h264", "--crf=10", "--pixel-format=yuv420p", "--color-space=bt709", "--muted",
           "--image-format=jpeg", "--jpeg-quality=95"]
    if a.concurrency:
        cmd.append(f"--concurrency={a.concurrency}")
    print("[remokit] remotion render ...", " ".join(c for c in cmd if c.startswith(("--gl", "--concurrency"))), flush=True)
    import time
    t0 = time.time()
    r = subprocess.run(cmd, cwd=REMOTION_DIR)
    if r.returncode:
        sys.exit("[remokit] remotion render failed")
    print(f"[remokit] picture rendered in {time.time() - t0:.1f} s", flush=True)
    return out


def cmd_stills(ik, a, proj, work):
    """Look-check stills from ONE bundle (remotion still re-bundles per call)."""
    ensure_node_modules()
    props = work / "remotion" / "props.json"
    fps = int(proj.get("fps", 30))
    sd = work / "remotion" / "stills"
    frames = ",".join(str(int(round(float(tok) * fps))) for tok in a.at.split(","))
    node = shutil.which("node")
    if not node:
        sys.exit("[remokit] node not found")
    br = a.browser or os.environ.get("REMOKIT_BROWSER") or ""
    r = subprocess.run([node, "tools/stills.mjs", str(props), str(props.parent / "public"), str(sd), frames, br,
                        gl_backend(a) or ""], cwd=REMOTION_DIR)
    if r.returncode:
        sys.exit("[remokit] stills failed")


def next_name(out_dir: Path, stem: str) -> Path:
    """Version numbers only go up, never reused after a prune: the kit's ledgered next_version_path."""
    return _IK.next_version_path(out_dir, stem)


def cmd_mux(ik, a, proj, out_dir, work, picture: Path, aac: Path) -> Path:
    ff = ik._which("ffmpeg", a.ffmpeg)
    ffprobe = ik._which("ffprobe", a.ffprobe)
    fps, W, H = int(proj.get("fps", 30)), proj["width"], proj["height"]
    final = next_name(out_dir, proj["name"] + a.suffix)
    ik.run([ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(picture), "-i", str(aac),
            "-map", "0:v", "-map", "1:a", "-vf", "setsar=1,format=yuv420p",
            "-c:v", "libx264", "-threads", "0", "-preset", "medium", "-crf", "15",
            "-profile:v", "high", "-level", "4.1", "-pix_fmt", "yuv420p", *ik.BT709,
            "-bsf:v", ik.H264_VUI, "-aspect", f"{W}:{H}", "-r", str(fps), "-g", "60",
            "-movflags", "+faststart",
            *(["-c:a", "copy"] if str(aac).endswith(".m4a") else ["-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-ac", "2"]),
            "-t", f"{sum(int(x['frames']) for x in proj['shots']) / fps:.6f}", str(final)])
    want = sum(int(s["frames"]) for s in proj["shots"])
    got = ik.count_frames(ffprobe, final)
    if got != want:
        print(f"[remokit] WARN {final.name}: {got} frames, timeline has {want}")
    try:
        met = ik.ffseek.file_metrics(ff, ffprobe, final)
        L = met["loudness"]
        print(f"[remokit] {final.name}: {met.get('duration') or 0:.3f} s  {L['I']:.2f} LUFS  TP {L['TP']:.2f} dBTP")
        (work / "remotion" / "build_metrics.json").write_text(json.dumps(met, indent=2), encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        print(f"[remokit] WARN metrics: {exc}")
    print("[remokit] done ->", final)
    return final


# --------------------------------------------------------------------------- cli

def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    maybe_reexec(argv)
    ap = argparse.ArgumentParser(prog="remokit", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["build", "prep", "audio", "render", "mux", "stills"])
    ap.add_argument("--project", required=True, help="project_X.framed.json (after introkit frame / caption_fit / retime)")
    ap.add_argument("--words", help="words_X.json (default <out>/work/words.json)")
    ap.add_argument("--kit", help="kit folder override (default: the bundled ./rollup-cold-intro)")
    ap.add_argument("--out", help="deliverables folder (default as introkit: <source folder>/intros)")
    ap.add_argument("--intensity", type=float, default=1.0, help="motion intensity 0..1.5 (default 1.0)")
    ap.add_argument("--grain", type=float, default=0.035, help="film grain amount, 0 = off (default 0.035)")
    ap.add_argument("--steady", action="store_true",
                    help="keep the plate still once a shot has settled: no highlight kick, no music-onset pulse "
                         "(shot entries, slice cuts and the scripted push are kept)")
    ap.add_argument("--no-sweep", action="store_true",
                    help="no diagonal light pass across the plate at a shot's entry (slice cuts and caption sheen are kept)")
    ap.add_argument("--hold-tags", action="store_true",
                    help="speaker tag types on once per run of same-speaker jump cuts and holds, instead of re-typing on every piece")
    ap.add_argument("--plain-jumps", action="store_true",
                    help="jump cuts within one speaker's run are plain cuts (no settle-in, no light pass); "
                         "each person's first entry and the slice cuts between people are kept")
    ap.add_argument("--impact-sfx", action="store_true", help="add the kit's deep boom on every cut (opt-in; B2 is music only)")
    ap.add_argument("--no-upscale", action="store_true",
                    help="skip the house Real-ESRGAN pass on zoomed shots (kit rule 037; default ON above 1.15x)")
    ap.add_argument("--suffix", default="_RX", help="file-name suffix of the deliverable (default _RX)")
    ap.add_argument("--music", metavar="CUE",
                    help="soundtrack for this run: a cue key (see `rollup-cold-intro/scripts/music.py "
                         "--list`), a cue file name, or a path. Overrides the project's music")
    ap.add_argument("--at", default="0.5", help="stills: comma-separated timeline seconds")
    ap.add_argument("--concurrency", help="Remotion render concurrency (e.g. 8 or 50%%)")
    ap.add_argument("--browser", help="Chrome / Chromium executable for Remotion (else its own headless shell)")
    ap.add_argument("--gl", help="Remotion --gl backend (angle, egl, swiftshader, ...; default angle on Windows)")
    ap.add_argument("--fonts", help="folder with replacement Remotion faces (same file names as assets/fonts)")
    ap.add_argument("--ffmpeg")
    ap.add_argument("--ffprobe")
    a = ap.parse_args(argv)
    set_font_dir(a.fonts)

    ik = load_kit(find_kit(a.kit))
    proj, out_dir, work, words = load_project(ik, a)
    ff = ik._which("ffmpeg", a.ffmpeg)
    proj["_hw"] = ik.plan_hw(ff, None, proj, quiet=True) if hasattr(ik, "plan_hw") else None
    print("[remokit] out ->", out_dir)

    if a.cmd in ("prep", "build", "stills"):     # segments are cached, so re-prep is cheap
        cmd_prep(ik, a, proj, out_dir, work, words)
    if a.cmd == "prep":
        return
    if a.cmd == "stills":
        cmd_stills(ik, a, proj, work)
        return
    if a.cmd == "audio":
        cmd_audio(ik, a, proj, out_dir, work)
        return
    if a.cmd == "render":
        cmd_render(ik, a, work)
        return
    if a.cmd == "mux":
        pic = work / "remotion" / "picture.mp4"
        aac = work / "audio" / "mix_master_tp.m4a"
        if not aac.exists():
            aac = work / "audio" / "mix_master.wav"
        cmd_mux(ik, a, proj, out_dir, work, pic, aac)
        return
    # build: picture first (slowest), then the kit's audio, then mux
    pic = cmd_render(ik, a, work)
    aac = cmd_audio(ik, a, proj, out_dir, work)
    final = cmd_mux(ik, a, proj, out_dir, work, pic, aac)
    print(f"[remokit] next: python {find_kit(a.kit) / 'scripts' / 'introkit.py'} qc --final \"{final}\" --project \"{a.project}\""
          + (f" --words \"{a.words}\"" if a.words else ""))


if __name__ == "__main__":
    main()
