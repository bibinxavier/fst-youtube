#!/usr/bin/env python3
"""FreeStatisticalTools narrated video renderer (v2).

Script JSON -> narrated, animated MP4.
 - Free offline neural voice (Kokoro, Apache-2.0) speaks each line in "say".
 - Visuals are timed to the narration: items appear as they are spoken,
   numbers count up, bars grow, APA text types out.
 - Word-highlight captions (big for Shorts, subtitle bar for tutorials).
 - Original generated music under the voice; site watermark on every frame.

Usage: python3 render2.py script.json out.mp4 [--voice am_michael]
"""
import json, os, sys, re, subprocess, wave, math, argparse
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
FD = "/usr/share/fonts/opentype/inter/"
FONTS = {"black": FD + "Inter-Black.otf", "bold": FD + "Inter-Bold.otf", "semi": FD + "Inter-SemiBold.otf",
         "reg": FD + "Inter-Regular.otf"}
C = {"bg": (11, 17, 32), "panel": (27, 38, 59), "text": (241, 245, 249), "muted": (148, 163, 184),
     "accent": (45, 212, 191), "accent2": (251, 191, 36), "pink": (244, 114, 182), "line": (51, 65, 85)}
SITE = "freestatisticaltools.com"
FPS = 30
COVER_SECS = 0.6  # Shorts: first frames show the designed cover
SR = 24000
_fc = {}


def font(k, s):
    key = (k, int(s))
    if key not in _fc: _fc[key] = ImageFont.truetype(FONTS[k], int(s))
    return _fc[key]


def ease(x):  # easeOutCubic
    x = min(1, max(0, x)); return 1 - (1 - x) ** 3


def wrap(d, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines


_md = ImageDraw.Draw(Image.new("RGB", (10, 10)))


def text_sprite(text, f, fill, maxw, gap=1.22, align="left"):
    lines = wrap(_md, text, f, maxw)
    lh = int(f.size * gap); w = int(max(_md.textlength(l, font=f) for l in lines)) + 4
    im = Image.new("RGBA", (w, lh * len(lines) + int(f.size * 0.3)), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        x = (w - d.textlength(l, font=f)) / 2 if align == "center" else 0
        d.text((x, i * lh), l, font=f, fill=fill)
    return im


# ---------------- voice ----------------

class Voice:
    def __init__(self, voice):
        from kokoro_onnx import Kokoro
        self.k = Kokoro(os.path.join(HERE, "models/kokoro-v1.0.onnx"), os.path.join(HERE, "models/voices-v1.0.bin"))
        self.voice = voice; self.lang = "en-gb" if voice[0] == "b" else "en-us"

    def say(self, text, speed=1.05):
        spoken = text.replace("p <", "p less than").replace("p >", "p greater than").replace("≈", "about")
        s, sr = self.k.create(spoken, voice=self.voice, speed=speed, lang=self.lang)
        if sr != SR:
            idx = np.linspace(0, len(s) - 1, int(len(s) * SR / sr)); s = np.interp(idx, np.arange(len(s)), s)
        return s.astype(np.float32)


def music(seconds, seed=0):
    rng = np.random.default_rng(seed)
    prog = [[57, 60, 64, 67], [53, 57, 60, 64], [48, 52, 55, 59], [55, 59, 62, 65]]
    rest = prog[1:]; rng.shuffle(rest); prog = [prog[0]] + rest
    bar = 3.2; n = int(seconds * SR); t = np.arange(n) / SR; out = np.zeros(n)
    hz = lambda k: 440 * 2 ** ((k - 69) / 12)
    for b in range(int(np.ceil(seconds / bar))):
        s0 = int(b * bar * SR); s1 = min(n, int((b + 1) * bar * SR) + SR // 2)
        if s0 >= n: break
        tt = t[s0:s1] - b * bar; ch = prog[b % 4]
        env = np.minimum(1, tt / 0.8) * np.exp(-np.maximum(0, tt - bar) * 3)
        for k in ch:
            out[s0:s1] += env * np.sin(2 * np.pi * hz(k) * tt) * 0.05
        out[s0:s1] += np.sin(2 * np.pi * hz(ch[0] - 12) * tt) * np.exp(-tt * 1.5) * 0.12  # bass
        for q in range(8):  # pluck
            st = s0 + int(q * bar / 8 * SR); en = min(n, st + int(0.5 * SR))
            if st >= n: break
            ta = t[st:en] - t[st]; k = ch[(q * 3) % 4] + 12
            out[st:en] += np.sin(2 * np.pi * hz(k) * ta) * np.exp(-ta * 7) * 0.06
        for q in range(4):  # soft tick
            st = s0 + int(q * bar / 4 * SR); en = min(n, st + int(0.04 * SR))
            if st >= n: break
            out[st:en] += rng.normal(0, 1, en - st) * np.exp(-np.arange(en - st) / (SR * 0.008)) * 0.03
    f = int(1.5 * SR); out[:f] *= np.linspace(0, 1, f); out[-f:] *= np.linspace(1, 0, f)
    return (out / (np.abs(out).max() + 1e-9)).astype(np.float32)


# ---------------- layout + animation ----------------

class El:
    """An element: static sprite or dynamic draw fn, appearing at time t0."""
    def __init__(self, x, y, t0, sprite=None, draw=None, anim="up", dur=0.45, w=0, h=0):
        self.x, self.y, self.t0, self.sprite, self.draw, self.anim, self.dur = x, y, t0, sprite, draw, anim, dur
        self.w = sprite.width if sprite else w; self.h = sprite.height if sprite else h
        self.settle = t0 + dur  # dynamic elements set their own settle time


class Scene:
    def __init__(self, cv, sc, lines):
        self.cv, self.sc = cv, sc
        self.lines = lines  # [(start, end, text)] relative to scene start
        self.els = []
        self.dur = (lines[-1][1] if lines else 2.5) + 0.6

    def at(self, i):  # start time of narration line i (clamped)
        if not self.lines: return 0.2
        return self.lines[min(max(i, 0), len(self.lines) - 1)][0]


class Canvas:
    def __init__(self, fmt):
        self.fmt = fmt; self.short = fmt == "short"
        self.W, self.H = (1080, 1920) if self.short else (1920, 1080)
        self.s = 1.0; self.m = 80
        self.maxw = self.W - 2 * self.m
        self.top = 260 if self.short else 110
        self.cap_y = int(self.H * 0.70) if self.short else self.H - 190
        self.bg = self._bg()

    def _bg(self):
        W, H = self.W, self.H
        im = Image.new("RGB", (W // 4, H // 4), C["bg"]); d = ImageDraw.Draw(im)
        d.ellipse([-W // 16, -H // 16, W // 6, H // 7], fill=(20, 70, 80))
        d.ellipse([W // 6, H // 6, W // 3, H // 3], fill=(45, 35, 75))
        im = im.filter(ImageFilter.GaussianBlur(W // 30)).resize((W, H), Image.BILINEAR)
        d = ImageDraw.Draw(im)
        for x in range(0, W, 48):
            for y in range(0, H, 48):
                d.point((x, y), fill=(40, 52, 75))
        wf = font("semi", 30); tw = d.textlength(SITE, font=wf)
        wy = self.H - 120 if self.short else self.H - 58
        d.text((W - tw - self.m, wy), SITE, font=wf, fill=(120, 135, 160))
        return im


def heading(cv, S, text, y, t0=0.0):
    sp = text_sprite(text, font("bold", 86 if cv.short else 64), C["text"], cv.maxw)
    S.els.append(El(cv.m, y, t0, sp)); return y + sp.height + 40


def build(cv, sc, lines):
    S = Scene(cv, sc, lines); m = cv.m; y = cv.top; typ = sc["type"]
    off = lambda n: sc["lead"] if "lead" in sc else (1 if len(lines) > n else 0)

    if typ == "title":
        if sc.get("kicker"):
            sp = text_sprite(sc["kicker"].upper(), font("bold", 40), C["accent"], cv.maxw)
            S.els.append(El(m, y, 0.05, sp, anim="left")); y += sp.height + 30
        sp = text_sprite(sc["title"], font("black", 104 if cv.short else 96), C["text"], cv.maxw, 1.1)
        S.els.append(El(m, y, 0.2, sp, anim="pop", dur=0.55)); y += sp.height + 30
        # underline swipe
        def ul(d, im, t, y=y):
            p = ease((t - 0.6) / 0.6); d.rounded_rectangle([m, y, m + max(8, int(360 * p)), y + 12], 6, fill=C["accent"])
        e = El(m, y, 0.6, draw=ul, w=360, h=12); e.settle = 1.3; S.els.append(e); y += 50
        if sc.get("subtitle"):
            sp = text_sprite(sc["subtitle"], font("reg", 46), C["muted"], cv.maxw)
            S.els.append(El(m, y, S.at(1) if len(lines) > 1 else 0.9, sp))

    elif typ == "bullets":
        y = heading(cv, S, sc["heading"], y)
        items = sc["items"]; o = off(len(items)); numbered = sc.get("numbered", False)
        bf = font("semi", 60 if cv.short else 46)
        for i, it in enumerate(items):
            sp = text_sprite(it, bf, C["text"], cv.maxw - 110)
            h = max(sp.height, 76) + (24 if cv.short else 0); card = Image.new("RGBA", (cv.maxw, h + 36), (0, 0, 0, 0)); d = ImageDraw.Draw(card)
            d.rounded_rectangle([0, 0, cv.maxw - 1, h + 35], 22, fill=C["panel"] + (235,))
            col = [C["accent"], C["accent2"], C["pink"]][i % 3]
            d.ellipse([18, 18, 18 + 64, 18 + 64], fill=col)
            lab = str(i + 1) if numbered else "✓"
            lf = font("black", 38) if numbered else ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 38)
            tw = d.textlength(lab, font=lf); d.text((50 - tw / 2, 26), lab, font=lf, fill=C["bg"])
            card.alpha_composite(sp, (110, 20 + (h - sp.height) // 2 + 4))
            S.els.append(El(m, y, S.at(i + o), card, anim="left")); y += card.height + 24

    elif typ == "stats":
        y = heading(cv, S, sc["heading"], y)
        cards = sc["cards"]; o = off(len(cards)); cols = 1 if cv.short else len(cards)
        gap = 30; cw = (cv.maxw - gap * (cols - 1)) // cols; ch = 250
        for i, c in enumerate(cards):
            cx = m + (i % cols) * (cw + gap); cy = y + (i // cols) * (ch + gap); t0 = S.at(i + o)
            mnum = re.search(r"-?\d*\.?\d+", c["value"])
            def draw(d, im, t, c=c, cx=cx, cy=cy, t0=t0, mnum=mnum, col=[C["accent"], C["accent2"], C["pink"]][i % 3]):
                d.rounded_rectangle([cx, cy, cx + cw, cy + ch], 26, fill=C["panel"])
                d.rounded_rectangle([cx, cy, cx + 12, cy + ch], 6, fill=col)
                d.text((cx + 44, cy + 30), c["label"], font=font("semi", 42 if cv.short else 38), fill=C["muted"])
                p = ease((t - t0) / 0.9); val = c["value"]
                if mnum and p < 1:
                    s = mnum.group(); dec = len(s.split(".")[1]) if "." in s else 0
                    v = float(s) * p; num = f"{v:.{dec}f}"
                    if s.startswith("."): num = num.lstrip("0") or "0"
                    val = c["value"][:mnum.start()] + num + c["value"][mnum.end():]
                vf = font("black", 92); d.text((cx + 44, cy + 92), val, font=vf, fill=col)
                if c.get("note") and p > 0.9:
                    tw = d.textlength(c["value"], font=vf)
                    nf = font("bold", 34); nx = cx + 70 + tw
                    nw = d.textlength(c["note"], font=nf)
                    d.rounded_rectangle([nx, cy + 140, nx + nw + 36, cy + 194], 27, fill=C["accent2"])
                    d.text((nx + 18, cy + 146), c["note"], font=nf, fill=C["bg"])
            e = El(cx, cy, t0, draw=draw, w=cw, h=ch); e.settle = t0 + 1.0; S.els.append(e)
        y = y + ((len(cards) - 1) // cols + 1) * (ch + gap) + 10
        if sc.get("caption"):
            S.els.append(El(m, y, S.at(len(lines) - 1), text_sprite(sc["caption"], font("reg", 42), C["muted"], cv.maxw)))

    elif typ == "table":
        y = heading(cv, S, sc["heading"], y)
        hdr, rows = sc["columns"], sc["rows"]; fs = 40 if not cv.short else 36
        widths = sc.get("widths") or [1 / len(hdr)] * len(hdr); xs = np.cumsum([0] + [w * cv.maxw for w in widths])
        rh = int(fs * 2.2)
        def row_sprite(vals, f, fill, bgc):
            im = Image.new("RGBA", (cv.maxw, rh), bgc); d = ImageDraw.Draw(im)
            for j, v in enumerate(vals): d.text((xs[j] + 24, rh * 0.24), str(v), font=f, fill=fill)
            return im
        S.els.append(El(m, y, 0.1, row_sprite(hdr, font("bold", fs), C["accent"], C["panel"] + (255,)))); y += rh
        o = off(len(rows))
        for i, r in enumerate(rows):
            sp = row_sprite(r, font("semi", fs), C["text"], (20, 30, 48, 230)); ImageDraw.Draw(sp).line([0, rh - 2, cv.maxw, rh - 2], fill=C["line"], width=2)
            S.els.append(El(m, y, S.at(i + o), sp, anim="left")); y += rh
        if sc.get("caption"):
            S.els.append(El(m, y + 36, S.at(len(lines) - 1), text_sprite(sc["caption"], font("reg", 42), C["muted"], cv.maxw)))

    elif typ == "chart":
        from scipy import stats as st
        y = heading(cv, S, sc["heading"], y)
        g = sc["groups"]; ci = [st.t.ppf(.975, x["n"] - 1) * x["sd"] / math.sqrt(x["n"]) for x in g]
        top = max(x["mean"] + c for x, c in zip(g, ci)) * 1.15
        ch = int(cv.H * (0.40 if cv.short else 0.50)); x0 = m + 90; cw = cv.maxw - 90; t0 = S.at(0) + 0.3
        cols = [C["accent"], C["accent2"], C["pink"]]
        def draw(d, im, t):
            base = y + ch
            for k in range(6):
                v = top * k / 5; yy = base - ch * v / top
                d.line([x0, yy, x0 + cw, yy], fill=(40, 52, 75), width=2)
                d.text((m, yy - 18), f"{v:.0f}", font=font("reg", 30), fill=C["muted"])
            n = len(g); slot = cw / n; bw = slot * 0.45
            for i, (x, c) in enumerate(zip(g, ci)):
                p = ease((t - t0 - i * 0.35) / 1.1); cx = x0 + slot * (i + .5)
                hgt = ch * x["mean"] / top * p
                d.rounded_rectangle([cx - bw / 2, base - hgt, cx + bw / 2, base], 14, fill=cols[i % 3])
                d.text((cx - d.textlength(x["name"], font=font("semi", 38)) / 2, base + 16), x["name"], font=font("semi", 38), fill=C["text"])
                if p >= 1:
                    q = ease((t - t0 - i * 0.35 - 1.1) / 0.5); yc = base - hgt; e = ch * c / top * q
                    d.line([cx, yc - e, cx, yc + e], fill="white", width=5)
                    for yy in (yc - e, yc + e): d.line([cx - 22, yy, cx + 22, yy], fill="white", width=5)
                    lab = f"M = {x['mean']:.2f}"; lf = font("bold", 40)
                    d.text((cx - d.textlength(lab, font=lf) / 2, yc - e - 60), lab, font=lf, fill="white")
        e = El(m, y, t0, draw=draw, w=cv.maxw, h=ch + 70); e.settle = t0 + 0.35 * len(g) + 1.8; S.els.append(e)
        if sc.get("caption"):
            S.els.append(El(m, y + ch + 90, S.at(len(lines) - 1), text_sprite(sc["caption"], font("reg", 42), C["muted"], cv.maxw)))

    elif typ == "quote":
        y = heading(cv, S, sc["heading"], y)
        qf = font("reg", 46 if not cv.short else 44); pad = 44
        ql = wrap(_md, sc["text"], qf, cv.maxw - 2 * pad - 12); lh = int(qf.size * 1.4); h = len(ql) * lh + 2 * pad
        t0 = S.at(off(1)); tdur = max(2.0, (S.lines[-1][1] if S.lines else 4) - t0 - 0.5); total = sum(len(l) for l in ql)
        def draw(d, im, t):
            d.rounded_rectangle([m, y, m + cv.maxw, y + h], 24, fill=C["panel"]); d.rectangle([m, y, m + 12, y + h], fill=C["accent"])
            n = int(total * min(1, max(0, (t - t0) / tdur))); yy = y + pad
            for l in ql:
                s = l[:max(0, n)]; n -= len(l); d.text((m + pad + 12, yy), s, font=qf, fill=C["text"])
                if 0 < len(s) < len(l): d.rectangle([m + pad + 14 + d.textlength(s, font=qf), yy + 6, m + pad + 18 + d.textlength(s, font=qf), yy + qf.size + 6], fill=C["accent"])
                yy += lh
        e = El(m, y, t0, draw=draw, w=cv.maxw, h=h, anim="fade"); e.settle = t0 + tdur + 0.1; S.els.append(e)
        if sc.get("caption"):
            S.els.append(El(m, y + h + 40, S.at(len(lines) - 1), text_sprite(sc["caption"], font("reg", 42), C["muted"], cv.maxw)))

    elif typ == "cta":
        y = int(cv.H * (0.26 if cv.short else 0.22))
        sp = text_sprite(sc.get("title", "Try it free"), font("black", 92), C["text"], cv.maxw, 1.1)
        S.els.append(El(m, y, 0.1, sp, anim="pop")); y += sp.height + 50
        uf = font("bold", 50 if cv.short else 56)
        ul = wrap(_md, sc["url"].replace("/", " /"), uf, cv.maxw - 80); ul = [l.replace(" /", "/") for l in ul]; uh = len(ul) * 66 + 60
        def draw(d, im, t, y=y):
            pulse = 1 + 0.03 * math.sin(max(0, t - 0.6) * 5) if t > 0.6 else 1
            w = cv.maxw * pulse; x = m + (cv.maxw - w) / 2
            d.rounded_rectangle([x, y, x + w, y + uh], 30, fill=C["accent"])
            for i, l in enumerate(ul): d.text((m + 40, y + 30 + i * 66), l, font=uf, fill=C["bg"])
        e = El(m, y, 0.5, draw=draw, w=cv.maxw, h=uh, anim="pop"); e.settle = 1e9; S.els.append(e); y += uh + 40
        if sc.get("subtitle"):
            S.els.append(El(m, y, S.at(1) if len(lines) > 1 else 1.0, text_sprite(sc["subtitle"], font("reg", 44), C["muted"], cv.maxw)))
    elif typ == "screen":
        S.clip = sc["_fitted"]; S.clip_box = sc["_box"]; S.chrome = sc["_chrome"]
    return S


# ---------------- screen recordings ----------------

def browser_chrome(cv, url, chip=None):
    """Browser-window frame sprite; returns (sprite, video box inside it)."""
    if cv.short:
        vw = 1000; vh = int(vw * 1910 / 1074) // 2 * 2; bar = 0; x, y = (cv.W - vw) // 2, 50
    else:
        vw, vh, bar = 1664, 936, 56; x, y = (cv.W - vw) // 2, 34
    im = Image.new("RGBA", (cv.W, cv.H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([x - 4, y - 4, x + vw + 4, y + bar + vh + 4], 22, fill=(0, 0, 0, 90))
    d.rounded_rectangle([x, y, x + vw, y + bar + vh], 18, fill=(30, 41, 59))
    if bar:
        for i, col in enumerate([(248, 113, 113), (251, 191, 36), (74, 222, 128)]):
            d.ellipse([x + 22 + i * 26, y + 20, x + 38 + i * 26, y + 36], fill=col)
        d.rounded_rectangle([x + 120, y + 11, x + 120 + 760, y + 45], 17, fill=(15, 23, 42))
        d.text((x + 140, y + 15), "🔒 " if False else url.replace("https://", ""), font=font("reg", 22), fill=C["muted"])
        if chip:
            cf = font("bold", 24); tw = d.textlength(chip, font=cf)
            d.rounded_rectangle([x + vw - tw - 50, y + 11, x + vw - 16, y + 45], 17, fill=C["accent"])
            d.text((x + vw - tw - 33, y + 14), chip, font=cf, fill=C["bg"])
    return im, (x, y + bar, vw, vh)


def fit_clip(clip, marks, lines, scene_dur, box, out):
    """Retime a recording so step k starts on narration line k(+lead); hold or speed up each step."""
    steps = len(marks) - 1; lead = max(0, len(lines) - steps)
    starts = [lines[min(k + lead, len(lines) - 1)][0] for k in range(steps)]
    segs = [(max(0.0, marks[0] - 0.6), marks[0], 0.0, starts[0])]  # loaded page (skip the blank load), over the lead lines
    for k in range(steps):
        tgt_end = starts[k + 1] if k + 1 < steps else scene_dur
        segs.append((marks[k], marks[k + 1], starts[k], tgt_end))
    fc, labs = [], []
    for i, (a, b, ta, tb) in enumerate(segs):
        sd, td = max(0.04, b - a), max(0.1, tb - ta)
        speed = max(1.0, sd / td); play = sd / speed; hold = max(0.0, td - play)
        fc.append(f"[0:v]trim=start={a:.3f}:end={b:.3f},setpts=(PTS-STARTPTS)/{speed:.4f},"
                  f"tpad=stop_mode=clone:stop_duration={hold:.3f}[s{i}]"); labs.append(f"[s{i}]")
    fc.append("".join(labs) + f"concat=n={len(labs)}:v=1:a=0,scale={box[2]}:{box[3]}:flags=lanczos,fps={FPS}[v]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", clip, "-filter_complex", ";".join(fc), "-map", "[v]",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", out], check=True)


class ClipReader:
    def __init__(self, path, w, h):
        self.w, self.h = w, h; self.last = None
        self.p = subprocess.Popen(["ffmpeg", "-loglevel", "quiet", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                  stdout=subprocess.PIPE)
    def next(self):
        buf = self.p.stdout.read(self.w * self.h * 3)
        if len(buf) == self.w * self.h * 3: self.last = Image.frombytes("RGB", (self.w, self.h), buf)
        return self.last


# ---------------- captions ----------------

def caption_layer(cv, d, t, lines, pill=False):
    for (s, e, text) in lines:
        if s <= t < e + 0.15: break
    else: return
    words = text.split(); n = len(words)
    w_t = np.cumsum([len(w) + 1 for w in words]); w_t = s + (e - s) * w_t / w_t[-1]
    cur = int(np.searchsorted(w_t, t))
    if cv.short:
        k = 4; a = (min(cur, n - 1) // k) * k; chunk = words[a:a + k]
        f = font("black", 74); sp = " "
        lines_ = wrap(_md, " ".join(chunk), f, cv.maxw)
        yy = cv.cap_y; wi = a
        if pill:
            d.rounded_rectangle([60, yy - 30, cv.W - 60, yy + 90 * len(lines_) + 20], 30, fill=(11, 17, 32, 215))
        for l in lines_:
            ws = l.split(); tw = d.textlength(l, font=f); x = (cv.W - tw) / 2
            for w in ws:
                col = C["accent2"] if wi == cur else C["text"]
                for dx, dy in [(-4, 0), (4, 0), (0, -4), (0, 4), (3, 3), (-3, -3)]:
                    d.text((x + dx, yy + dy), w, font=f, fill=(0, 0, 0))
                d.text((x, yy), w, font=f, fill=col); x += d.textlength(w + sp, font=f); wi += 1
            yy += 90
    else:
        f = font("semi", 40); ls = wrap(_md, text, f, cv.W - 500)
        # show the wrapped line containing the current word
        idx, acc = 0, 0
        for i, l in enumerate(ls):
            acc += len(l.split())
            if cur < acc: idx = i; break
        else: idx = len(ls) - 1
        l = ls[idx]; tw = d.textlength(l, font=f); x = (cv.W - tw) / 2; y = cv.cap_y + 40
        d.rounded_rectangle([x - 28, y - 14, x + tw + 28, y + 62], 16, fill=(0, 0, 0, 170))
        start = sum(len(z.split()) for z in ls[:idx]); wi = start
        for w in l.split():
            d.text((x, y), w, font=f, fill=C["accent2"] if wi == cur else C["text"]); x += d.textlength(w + " ", font=f); wi += 1


# ---------------- main render ----------------

def render(spec, out, voice_name):
    cv = Canvas(spec["format"]); V = Voice(spec.get("voice", voice_name))
    GAP = 0.28
    scenes, voice_track = [], []
    t_global = 0.0
    for sc in spec["scenes"]:
        says = sc.get("say", [])
        if isinstance(says, str): says = [says]
        lines, t, chunks = [], 0.35, []
        for s in says:
            a = V.say(s); d = len(a) / SR
            lines.append((t, t + d, s)); chunks.append((t, a)); t += d + GAP
        if sc["type"] == "screen":
            import record as REC
            scr = dict(sc["screen"]); base = os.environ.get("FST_BASE_URL")
            if base: scr["url"] = base.rstrip("/") + "/" + scr["url"].split("/", 3)[-1]
            rdir = out + f".rec{len(scenes)}"; marks = REC.record(scr, rdir, cv.fmt)
            chrome, box = browser_chrome(cv, sc["screen"]["url"], sc.get("chip"))
            sdur = (lines[-1][1] if lines else 3) + 0.6
            fitted = os.path.join(rdir, "fitted.mp4"); fit_clip(os.path.join(rdir, "clip.mp4"), marks, lines, sdur, box, fitted)
            sc = dict(sc, _fitted=fitted, _box=box, _chrome=chrome)
        S = build(cv, sc, lines); S.start = t_global; scenes.append(S)
        for (tt, a) in chunks: voice_track.append((t_global + tt, a))
        t_global += S.dur
    total = t_global + 0.5
    json.dump({"duration": total, "scenes": [{"start": round(S.start, 2), "type": S.sc["type"],
               "label": S.sc.get("chapter") or S.sc.get("chip") or S.sc.get("heading") or S.sc.get("title") or ""}
               for S in scenes]}, open(out + ".meta.json", "w"), indent=1)
    # audio mix
    n = int(total * SR); vo = np.zeros(n, np.float32)
    for (tt, a) in voice_track:
        i = int(tt * SR); vo[i:i + len(a)] += a[:n - i]
    mu = music(total, spec.get("seed", 0))[:n]
    env = np.convolve((np.abs(vo) > 0.02).astype(np.float32), np.ones(SR // 4) / (SR // 4), "same")
    mix = vo * 0.95 + mu * (0.16 - 0.08 * np.clip(env * 3, 0, 1))
    mix = np.clip(mix / max(1e-6, np.abs(mix).max()) * 0.92, -1, 1)
    wav = out + ".wav"
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype(np.int16).tobytes())
    # video
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{cv.W}x{cv.H}",
                           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out],
                          stdin=subprocess.PIPE)
    nf = int(total * FPS)
    cover = None
    if spec.get("cover_image") and os.path.exists(spec["cover_image"]):
        cover = Image.open(spec["cover_image"]).convert("RGBA").resize((cv.W, cv.H), Image.LANCZOS)
    for S in scenes:
        S.cache = Image.new("RGBA", (cv.W, cv.H), (0, 0, 0, 0)); S.baked = set()
    for fi in range(nf):
        T = fi / FPS
        S = next((s for s in scenes if s.start <= T < s.start + s.dur), scenes[-1]); t = T - S.start
        frame = cv.bg.copy().convert("RGBA")
        if S.sc["type"] == "screen":
            if not hasattr(S, "reader"): S.reader = ClipReader(S.clip, S.clip_box[2], S.clip_box[3])
            frame.alpha_composite(S.chrome)
            vf = S.reader.next()
            if vf is not None: frame.paste(vf, (S.clip_box[0], S.clip_box[1]))
        # bake settled static sprites into the scene cache
        for k, e in enumerate(S.els):
            if k not in S.baked and e.sprite is not None and t >= e.settle:
                S.cache.alpha_composite(e.sprite, (int(e.x), int(e.y))); S.baked.add(k)
        layer = S.cache.copy(); d = ImageDraw.Draw(layer)
        for k, e in enumerate(S.els):
            if k in S.baked or t < e.t0: continue
            p = ease((t - e.t0) / e.dur)
            if e.sprite is not None:
                sp = e.sprite; x, y = e.x, e.y
                if e.anim == "up": y += (1 - p) * 50
                elif e.anim == "left": x -= (1 - p) * 70
                elif e.anim == "pop" and p < 1:
                    sc_ = 0.85 + 0.15 * p; sp = sp.resize((max(1, int(sp.width * sc_)), max(1, int(sp.height * sc_))))
                    x += (e.sprite.width - sp.width) / 2; y += (e.sprite.height - sp.height) / 2
                if p < 1:
                    a = sp.getchannel("A").point(lambda v: int(v * p)); sp = sp.copy(); sp.putalpha(a)
                layer.alpha_composite(sp, (int(x), int(y)))
            else:
                if p < 1:
                    tmp = Image.new("RGBA", (cv.W, cv.H), (0, 0, 0, 0)); e.draw(ImageDraw.Draw(tmp), tmp, t)
                    tmp.putalpha(tmp.getchannel("A").point(lambda v: int(v * p))); layer.alpha_composite(tmp)
                else:
                    e.draw(d, layer, t)
        frame.alpha_composite(layer)
        if T < COVER_SECS and cover is not None:  # Shorts open on the designed cover
            frame = cover.copy()
        d = ImageDraw.Draw(frame)
        if not (T < COVER_SECS and cover is not None):
            caption_layer(cv, d, t, S.lines, pill=S.sc["type"] == "screen")
        # progress bar + scene fades
        d.rectangle([0, 0, int(cv.W * T / total), 10], fill=C["accent"])
        fr = frame.convert("RGB")
        fade = min(1, t / 0.25, (S.dur - t) / 0.25) if S is not scenes[0] or t > 0.25 else min(1, t / 0.25)
        if T < COVER_SECS and cover is not None: fade = 1
        if fade < 1: fr = Image.blend(Image.new("RGB", fr.size, C["bg"]), fr, max(0, fade))
        ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait(); os.remove(wav)
    for S in scenes:
        if hasattr(S, "reader"): S.reader.p.kill()
    return total


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("script"); ap.add_argument("out")
    ap.add_argument("--voice", default="am_michael"); a = ap.parse_args()
    print(f"wrote {a.out} ({render(json.load(open(a.script)), a.out, a.voice):.1f}s)")
