#!/usr/bin/env python3
"""Click-worthy YouTube thumbnails for FreeStatisticalTools videos (1280x720, < 2 MB).

Three layouts so YouTube's "Test & compare" (or you) can pick a winner:
  A "versus"  : two big labels split by VS (e.g. STUDENT vs WELCH)
  B "number"  : one huge result/number with a circled callout (e.g. p = .266)
  C "mistake" : bold claim + red X / green check panel

Usage: python3 thumbs_fst.py spec.json out_dir
spec: {"headline": "WHICH T-TEST?", "kicker": "FREE TOOL", "a": "STUDENT", "b": "WELCH",
       "number": "p = .266", "number_label": "Welch p-value", "wrong": "Student", "right": "Welch",
       "screenshot": "optional path to a frame from the screen recording"}
"""
import json, os, sys, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FD = "/usr/share/fonts/opentype/inter/"
W, H = 1280, 720
NAVY, YEL, TEAL, RED, GRN, WHITE = (11, 17, 32), (255, 214, 0), (45, 212, 191), (239, 68, 68), (34, 197, 94), (255, 255, 255)


def F(w, s): return ImageFont.truetype(FD + {"x": "Inter-Black.otf", "b": "Inter-Bold.otf"}[w], s)


def bg(spec, tint=(20, 70, 80)):
    im = Image.new("RGB", (W, H), NAVY)
    if spec.get("screenshot") and os.path.exists(spec["screenshot"]):
        sh = Image.open(spec["screenshot"]).convert("RGB")
        sh = sh.resize((W, int(sh.height * W / sh.width))).crop((0, 0, W, H)).filter(ImageFilter.GaussianBlur(6))
        im = Image.blend(im, sh, 0.22)
    glow = Image.new("RGB", (W // 4, H // 4), (0, 0, 0)); d = ImageDraw.Draw(glow)
    d.ellipse([W // 8, -H // 8, W // 3, H // 6], fill=tint)
    glow = glow.filter(ImageFilter.GaussianBlur(40)).resize((W, H))
    return Image.blend(im, Image.eval(glow, lambda v: v), 0.5)


def stroke_text(d, xy, text, f, fill, sw=8, anchor="la"):
    d.text(xy, text, font=f, fill=fill, stroke_width=sw, stroke_fill=(0, 0, 0), anchor=anchor)


def fit(d, text, weight, maxw, start):
    s = start
    while s > 30 and d.textlength(text, font=F(weight, s)) > maxw: s -= 4
    return F(weight, s)


def badge(d, spec):
    k = spec.get("kicker", "FREE TOOL")
    f = F("x", 34); tw = d.textlength(k, font=f)
    d.rounded_rectangle([40, 36, 40 + tw + 40, 96], 14, fill=YEL)
    d.text((60, 44), k, font=f, fill=NAVY)
    u = "freestatisticaltools.com"; f2 = F("b", 26)
    d.rounded_rectangle([W - d.textlength(u, font=f2) - 64, H - 64, W - 24, H - 20], 12, fill=(0, 0, 0))
    d.text((W - d.textlength(u, font=f2) - 44, H - 60), u, font=f2, fill=TEAL)


def versus(spec):
    im = bg(spec); d = ImageDraw.Draw(im)
    # two panels
    d.rounded_rectangle([40, 170, 610, 560], 30, fill=(30, 58, 138)); d.rounded_rectangle([670, 170, 1240, 560], 30, fill=(127, 29, 29))
    for (x0, txt) in ((40, spec["a"]), (670, spec["b"])):
        f = fit(d, txt, "x", 430, 120); stroke_text(d, (x0 + (255 if x0 < 600 else 315), 365), txt, f, WHITE, 6, "mm")
    d.ellipse([570, 295, 710, 435], fill=YEL); d.text((640, 365), "VS", font=F("x", 64), fill=NAVY, anchor="mm")
    hv = spec.get("headline_versus", spec["headline"]); f = fit(d, hv, "x", 1000, 92); stroke_text(d, (W // 2, 618), hv, f, YEL, 8, "mm")
    badge(d, spec); return im


def number(spec):
    spec = dict(spec, headline=spec.get("headline_number", spec.get("headline_versus", spec["headline"])))
    im = bg(spec, (80, 40, 20)); d = ImageDraw.Draw(im)
    f = fit(d, spec["headline"], "x", 700, 110)
    lines = spec["headline"].split(" ", 1) if d.textlength(spec["headline"], font=F("x", 110)) > 700 else [spec["headline"]]
    y = 170
    for ln in lines:
        f = fit(d, ln, "x", 640, 120); stroke_text(d, (50, y), ln, f, WHITE, 8); y += f.size + 20
    # big number card with red circle
    cx, cy = 980, 380
    d.rounded_rectangle([760, 230, 1220, 530], 34, fill=WHITE)
    nf = fit(d, spec["number"], "x", 400, 110); d.text((cx + 10, cy - 10), spec["number"], font=nf, fill=NAVY, anchor="mm")
    d.text((cx + 10, 490), spec.get("number_label", ""), font=F("b", 30), fill=(100, 116, 139), anchor="mm")
    for k in range(3):
        d.ellipse([740 - k * 3, 205 - k * 3, 1240 + k * 3, 555 + k * 3], outline=RED, width=7)
    # arrow
    d.line([(560, 640), (735, 500)], fill=RED, width=22)
    d.polygon([(765, 476), (700, 482), (745, 535)], fill=RED)
    badge(d, spec); return im


def mistake(spec):
    im = bg(spec, (90, 20, 30)); d = ImageDraw.Draw(im)
    f = fit(d, spec["headline"], "x", 1180, 110); stroke_text(d, (W // 2, 175), spec["headline"], f, YEL, 9, "mm")
    for (x0, txt, col, mark) in ((60, spec["wrong"], RED, "✗"), (680, spec["right"], GRN, "✓")):
        d.rounded_rectangle([x0, 280, x0 + 540, 600], 30, fill=(15, 23, 42), outline=col, width=10)
        mf = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 150)
        d.text((x0 + 270, 380), mark, font=mf, fill=col, anchor="mm")
        tf = fit(d, txt, "x", 480, 80); stroke_text(d, (x0 + 270, 530), txt, tf, WHITE, 5, "mm")
    badge(d, spec); return im


def save(im, path):
    q = 92
    while True:
        im.save(path, "JPEG", quality=q, optimize=False)
        if os.path.getsize(path) < 1_900_000 or q < 60: return path
        q -= 6


if __name__ == "__main__":
    spec = json.load(open(sys.argv[1])); spec = spec.get("thumbnail", spec); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
    made = []
    if spec.get("a") and spec.get("b"): made.append(save(versus(spec), os.path.join(out, "thumb_A_versus.jpg")))
    if spec.get("number"): made.append(save(number(spec), os.path.join(out, "thumb_B_number.jpg")))
    if spec.get("wrong") and spec.get("right"): made.append(save(mistake(spec), os.path.join(out, "thumb_C_mistake.jpg")))
    for m in made: print(m, os.path.getsize(m) // 1024, "KB")
