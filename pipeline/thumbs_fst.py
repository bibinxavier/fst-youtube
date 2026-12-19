#!/usr/bin/env python3
"""Click-worthy YouTube thumbnails for FreeStatisticalTools videos (1280x720 JPEG, < 2 MB).

Every thumbnail carries the TEST NAME in a bold banner (search + series recognition), a 2-4 word hook,
a result visual with a callout, category colours (each tool category has its own gradient so the
channel grid looks like a series) and the site name.

Layouts (one file each, so you can compare or A/B test in Studio):
  A "result"  : hook + white result card (big number) circled in red with an arrow
  B "versus"  : hook as two options side by side with a VS badge
  C "chart"   : hook + bar chart of two/three group means with error bars

Usage: python3 thumbs_fst.py script.json out_dir
"thumbnail": {"test": "Independent T-Test", "category": "Compare means", "hook": "STUDENT OR WELCH?",
  "number": "p = .266", "number_label": "Welch t-test", "verdict": "not significant", "a": "STUDENT", "b": "WELCH",
  "groups": [{"name": "Female", "mean": 66.1, "ci": 2.7}, {"name": "Male", "mean": 63.25, "ci": 4.4}]}
"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FD = "/usr/share/fonts/opentype/inter/"
W, H = 1280, 720
YEL, WHITE, BLACK, RED, INK = (255, 221, 0), (255, 255, 255), (0, 0, 0), (239, 35, 60), (15, 23, 42)
PALETTE = {  # category -> (gradient start, gradient end, accent)
    "Compare means": ((29, 78, 216), (109, 40, 217), YEL),
    "Nonparametric tests": ((8, 145, 178), (14, 116, 144), YEL),
    "Correlation and regression": ((234, 88, 12), (190, 18, 60), YEL),
    "Categorical data": ((22, 163, 74), (13, 148, 136), YEL),
    "Reliability and agreement": ((5, 150, 105), (6, 95, 70), YEL),
    "Multivariate analysis": ((126, 34, 206), (219, 39, 119), YEL),
    "Structural equation modeling": ((190, 24, 93), (91, 33, 182), YEL),
    "Bayesian statistics": ((67, 56, 202), (8, 47, 73), YEL),
    "Describe and explore": ((2, 132, 199), (30, 64, 175), YEL),
    "Data prep": ((71, 85, 105), (30, 41, 59), YEL),
    "Econometrics and time series": ((180, 83, 9), (120, 53, 15), YEL),
    "Panel data and causal inference": ((159, 18, 57), (76, 5, 25), YEL),
    "Marketing research": ((219, 39, 119), (234, 88, 12), YEL),
    "Marketing analytics": ((234, 88, 12), (202, 138, 4), WHITE),
    "Survival, clinical and meta-analysis": ((13, 148, 136), (21, 94, 117), YEL),
    "Study planning and sample size": ((37, 99, 235), (13, 148, 136), YEL),
}


def F(s, w="x"): return ImageFont.truetype(FD + {"x": "Inter-Black.otf", "b": "Inter-Bold.otf"}[w], int(s))


def fit(d, text, maxw, start, w="x"):
    s = start
    while s > 24 and d.textlength(text, font=F(s, w)) > maxw: s -= 3
    return F(s, w)


def gradient(c0, c1):
    import numpy as np
    xs = np.linspace(0, 1, W)[None, :] * 0.7 + np.linspace(0, 1, H)[:, None] * 0.3
    arr = np.stack([c0[i] + (c1[i] - c0[i]) * xs for i in range(3)], -1).astype("uint8")
    g = Image.fromarray(arr)
    glow = Image.new("L", (W // 4, H // 4), 0); ImageDraw.Draw(glow).ellipse([175, 15, 335, 175], fill=120)
    glow = glow.filter(ImageFilter.GaussianBlur(22)).resize((W, H), Image.BILINEAR)
    g = Image.composite(Image.new("RGB", (W, H), WHITE), g, glow.point(lambda v: int(v * 0.35)))
    d = ImageDraw.Draw(g); dot = tuple(min(255, c + 28) for c in c1)
    for x in range(0, W, 28):
        for y in range(0, H, 28): d.point((x, y), fill=dot)
    return g


def shadowed(base, im, xy, blur=18, off=(10, 14), alpha=150):
    sh = Image.new("RGBA", (im.width + 80, im.height + 80), (0, 0, 0, 0))
    sh.paste((0, 0, 0, alpha), (40, 40), im.getchannel("A")); sh = sh.filter(ImageFilter.GaussianBlur(blur))
    base.alpha_composite(sh, (xy[0] - 40 + off[0], xy[1] - 40 + off[1])); base.alpha_composite(im, xy)


def text_stroke(d, xy, text, f, fill, sw=9, anchor="la"):
    d.text(xy, text, font=f, fill=fill, stroke_width=sw, stroke_fill=BLACK, anchor=anchor)


def frame(spec):
    c0, c1, acc = PALETTE.get(spec.get("category"), PALETTE["Compare means"])
    im = gradient(c0, c1).convert("RGBA"); d = ImageDraw.Draw(im)
    name = spec["test"].upper(); f = fit(d, name, 760, 64); tw = d.textlength(name, font=f)
    d.rounded_rectangle([34, 30, 34 + tw + 56, 30 + f.size + 40], 18, fill=INK)
    d.rounded_rectangle([34, 30, 46, 30 + f.size + 40], 6, fill=acc)
    d.text((70, 30 + 18), name, font=f, fill=WHITE)
    x = 36
    for chip in spec.get("chips", ["FREE", "NO SPSS"]):
        cf = F(30); cw = d.textlength(chip, font=cf)
        d.rounded_rectangle([x, H - 78, x + cw + 36, H - 30], 14, fill=acc)
        d.text((x + 18, H - 74), chip, font=cf, fill=INK); x += cw + 52
    u = "freestatisticaltools.com"; uf = F(28, "b"); uw = d.textlength(u, font=uf)
    d.rounded_rectangle([W - uw - 66, H - 78, W - 30, H - 30], 14, fill=INK)
    d.text((W - uw - 48, H - 72), u, font=uf, fill=WHITE)
    return im, d, acc


def hook_left(im, d, spec, acc, maxw=600, top=165):
    words = spec["hook"].split(); lines, cur = [], ""
    for w_ in words:
        t = (cur + " " + w_).strip()
        if cur and d.textlength(t, font=F(118)) > maxw: lines.append(cur); cur = w_
        else: cur = t
    lines.append(cur); y = top
    for i, ln in enumerate(lines[:3]):
        f = fit(d, ln, maxw, 132); text_stroke(d, (40, y), ln, f, acc if i == len(lines) - 1 else WHITE, 10)
        y += int(f.size * 1.08)


def layout_result(spec):
    im, d, acc = frame(spec); hook_left(im, d, spec, acc)
    card = Image.new("RGBA", (470, 300), (0, 0, 0, 0)); cd = ImageDraw.Draw(card)
    cd.rounded_rectangle([0, 0, 469, 299], 30, fill=WHITE)
    cd.text((235, 58), spec.get("number_label", "Result"), font=F(36, "b"), fill=(100, 116, 139), anchor="mm")
    nf = fit(cd, spec["number"], 420, 128); cd.text((235, 160), spec["number"], font=nf, fill=INK, anchor="mm")
    if spec.get("verdict"):
        vf = F(34, "b"); vw = cd.textlength(spec["verdict"], font=vf)
        cd.rounded_rectangle([235 - vw / 2 - 22, 228, 235 + vw / 2 + 22, 278], 24, fill=(254, 226, 226))
        cd.text((235, 253), spec["verdict"], font=vf, fill=RED, anchor="mm")
    card = card.rotate(-4, resample=Image.BICUBIC, expand=True); shadowed(im, card, (720, 170)); d = ImageDraw.Draw(im)
    for k in range(4): d.ellipse([690 - k * 2, 150 - k * 2, 1240 + k * 2, 530 + k * 2], outline=RED, width=6)
    d.line([(640, 640), (712, 500)], fill=RED, width=24); d.polygon([(732, 444), (668, 462), (716, 510)], fill=RED)
    return im


def layout_versus(spec):
    im, d, acc = frame(spec)
    f = fit(d, spec["hook"], 1180, 104); text_stroke(d, (W // 2, 205), spec["hook"], f, acc, 10, "mm")
    for (x0, txt, col) in ((60, spec["a"], (30, 41, 59)), (690, spec["b"], WHITE)):
        panel = Image.new("RGBA", (530, 280), (0, 0, 0, 0)); pd = ImageDraw.Draw(panel)
        pd.rounded_rectangle([0, 0, 529, 279], 34, fill=col)
        tf = fit(pd, txt, 460, 110); pd.text((265, 140), txt, font=tf, fill=WHITE if col != WHITE else INK, anchor="mm")
        shadowed(im, panel, (x0, 290))
    d = ImageDraw.Draw(im)
    d.ellipse([560, 345, 720, 505], fill=RED, outline=WHITE, width=8); d.text((640, 425), "VS", font=F(66), fill=WHITE, anchor="mm")
    return im


def layout_chart(spec):
    im, d, acc = frame(spec); hook_left(im, d, spec, acc, maxw=560)
    g = spec["groups"]; card = Image.new("RGBA", (560, 420), (0, 0, 0, 0)); cd = ImageDraw.Draw(card)
    cd.rounded_rectangle([0, 0, 559, 419], 30, fill=WHITE)
    top = max(x["mean"] + x.get("ci", 0) for x in g) * 1.15; base, ch = 350, 270
    cols = [(37, 99, 235), (245, 158, 11), (219, 39, 119)]; slot = 480 / len(g)
    for i, x in enumerate(g):
        cx = 40 + slot * (i + .5); h = ch * x["mean"] / top; e = ch * x.get("ci", 0) / top
        cd.rounded_rectangle([cx - slot * .3, base - h, cx + slot * .3, base], 16, fill=cols[i % 3])
        cd.line([cx, base - h - e, cx, base - h + e], fill=INK, width=6)
        for yy in (base - h - e, base - h + e): cd.line([cx - 24, yy, cx + 24, yy], fill=INK, width=6)
        cd.text((cx, base + 36), x["name"], font=F(34, "b"), fill=INK, anchor="mm")
        cd.text((cx, base - h - e - 30), f"{x['mean']:.2f}", font=F(40), fill=INK, anchor="mm")
    card = card.rotate(3, resample=Image.BICUBIC, expand=True); shadowed(im, card, (680, 130))
    return im


def save(im, path):
    im = im.convert("RGB"); q = 92
    while True:
        im.save(path, "JPEG", quality=q)
        if os.path.getsize(path) < 1_900_000 or q < 60: return path
        q -= 6


if __name__ == "__main__":
    spec = json.load(open(sys.argv[1])); spec = spec.get("thumbnail", spec); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
    made = []
    if spec.get("number"): made.append(save(layout_result(spec), os.path.join(out, "thumb_A_result.jpg")))
    if spec.get("a") and spec.get("b"): made.append(save(layout_versus(spec), os.path.join(out, "thumb_B_versus.jpg")))
    if spec.get("groups"): made.append(save(layout_chart(spec), os.path.join(out, "thumb_C_chart.jpg")))
    for m in made: print(m, os.path.getsize(m) // 1024, "KB")
