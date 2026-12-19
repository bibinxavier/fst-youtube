#!/usr/bin/env python3
"""FreeStatisticalTools thumbnails v3 (1280x720 JPEG, < 2 MB), drawn at 2x and downscaled for crisp edges.

Design rules: one focal point, <= 4 big words, test name always visible, an expressive mascot (original
bar-chart character), depth (dark stage + neon glow + perspective floor grid + tilted card), category colour.

Layouts: A result card + shocked mascot, B versus + confused mascot, C chart + happy mascot.
Spec ("thumbnail" in the script JSON): test, category, hook, number, number_label, verdict, a, b, groups[{name,mean,ci}]
"""
import json, os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

S = 2; W, H = 1280 * S, 720 * S
FD = "/usr/share/fonts/opentype/inter/"
YEL, WHITE, BLACK, RED, INK = (255, 214, 10), (255, 255, 255), (0, 0, 0), (255, 45, 70), (12, 16, 32)
CAT = {  # neon accent per category
    "Compare means": (64, 120, 255), "Nonparametric tests": (0, 200, 220), "Correlation and regression": (255, 120, 30),
    "Categorical data": (40, 210, 110), "Reliability and agreement": (20, 220, 160), "Multivariate analysis": (190, 80, 255),
    "Structural equation modeling": (255, 60, 170), "Bayesian statistics": (120, 110, 255), "Describe and explore": (0, 170, 255),
    "Data prep": (150, 170, 200), "Econometrics and time series": (255, 160, 40), "Panel data and causal inference": (255, 70, 110),
    "Marketing research": (255, 80, 160), "Marketing analytics": (255, 150, 0), "Survival, clinical and meta-analysis": (0, 210, 190),
    "Study planning and sample size": (80, 160, 255)}


def F(px, w="x"): return ImageFont.truetype(FD + {"x": "Inter-Black.otf", "b": "Inter-Bold.otf", "eb": "Inter-ExtraBold.otf"}[w], int(px * S))


def fit(d, text, maxw, start, w="x"):
    s = start
    while s > 20 and d.textlength(text, font=F(s, w)) > maxw * S: s -= 2
    return F(s, w)


def P(*v): return tuple(int(x * S) for x in v)


# ---------- stage ----------
def stage(acc):
    y, x = np.mgrid[0:H // 4, 0:W // 4].astype(np.float32)
    base = np.zeros((H // 4, W // 4, 3), np.float32) + np.array([10, 14, 30], np.float32)
    def glow(cx, cy, r, col, k):
        d = np.sqrt((x - cx / 4) ** 2 + (y - cy / 4) ** 2) / (r / 4)
        return np.exp(-d ** 2)[..., None] * np.array(col, np.float32) * k
    base += glow(W * 0.74, H * 0.42, W * 0.32, acc, 0.75) + glow(W * 0.05, H * 0.0, W * 0.3, acc, 0.25)
    im = Image.fromarray(np.clip(base, 0, 255).astype("uint8")).resize((W, H), Image.BICUBIC)
    # perspective floor grid
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(g)
    hz = int(H * 0.62); vx = W * 0.72; col = acc + (70,)
    for i in range(-18, 19):
        d.line([(vx, hz), (vx + i * W * 0.12, H)], fill=col, width=S)
    for k in range(1, 9):
        yy = hz + (H - hz) * (k / 8) ** 1.8; d.line([(0, yy), (W, yy)], fill=col, width=S)
    fade = Image.linear_gradient("L").resize((W, H)).point(lambda v: int(v * 0.9))
    g.putalpha(Image.composite(g.getchannel("A"), Image.new("L", (W, H), 0), fade))
    im = im.convert("RGBA"); im.alpha_composite(g)
    return im


def shadow(base, sprite, xy, blur=24, off=(14, 20), a=170):
    sh = Image.new("RGBA", (sprite.width + 160, sprite.height + 160), (0, 0, 0, 0))
    sh.paste((0, 0, 0, a), (80, 80), sprite.getchannel("A")); sh = sh.filter(ImageFilter.GaussianBlur(blur * S // 2))
    base.alpha_composite(sh, (xy[0] - 80 + off[0] * S, xy[1] - 80 + off[1] * S)); base.alpha_composite(sprite, xy)


def neon_glow(base, sprite, xy, col, blur=30):
    g = Image.new("RGBA", (sprite.width + 200, sprite.height + 200), (0, 0, 0, 0))
    g.paste(col + (210,), (100, 100), sprite.getchannel("A")); g = g.filter(ImageFilter.GaussianBlur(blur * S // 2))
    base.alpha_composite(g, (xy[0] - 100, xy[1] - 100))


def perspective(img, tilt=0.10):
    w, h = img.size; dx = w * tilt
    src = [(0, 0), (w, 0), (w, h), (0, h)]; dst = [(0, h * tilt * 0.5), (w - dx * 0.2, 0), (w, h), (dx * 0.15, h - h * tilt * 0.3)]
    A = []; B = []
    for (x, y), (u, v) in zip(dst, src):
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]; B += [u, v]
    coeffs = np.linalg.solve(np.array(A, float), np.array(B, float))
    return img.transform((w, h), Image.PERSPECTIVE, coeffs, Image.BICUBIC)


# ---------- mascot: original bar-chart character ----------
def mascot(mood, col, h=330):
    w = int(h * 0.62); im = Image.new("RGBA", P(w + 120, h + 60), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    bx0, by0, bx1, by1 = P(60, 30, 60 + w, 30 + h)
    d.rounded_rectangle([bx0, by0, bx1, by1], 46 * S, fill=col, outline=BLACK, width=7 * S)
    d.rounded_rectangle([bx0 + 16 * S, by0 + 16 * S, bx0 + 40 * S, by1 - 60 * S], 12 * S, fill=tuple(min(255, c + 60) for c in col))  # shine
    ex = [(60 + w * 0.33), (60 + w * 0.70)]; ey = 30 + h * 0.30; r = w * 0.17
    look = {"shocked": (6, -2), "confused": (-6, -6), "happy": (4, 2)}[mood]
    for cx in ex:
        d.ellipse(P(cx - r, ey - r, cx + r, ey + r), fill=WHITE, outline=BLACK, width=5 * S)
        pr = r * 0.48; d.ellipse(P(cx - pr + look[0], ey - pr + look[1], cx + pr + look[0], ey + pr + look[1]), fill=BLACK)
        d.ellipse(P(cx - pr * .2 + look[0], ey - pr * .6 + look[1], cx + pr * .25 + look[0], ey - pr * .1 + look[1]), fill=WHITE)
    by = ey - r - 22
    if mood == "shocked":
        for cx in ex: d.arc(P(cx - r, by - 14, cx + r, by + 26), 200, 340, fill=BLACK, width=7 * S)
        mx, my = 60 + w / 2, 30 + h * 0.62; d.ellipse(P(mx - 30, my - 38, mx + 30, my + 38), fill=BLACK)
        d.ellipse(P(mx - 16, my + 8, mx + 16, my + 32), fill=(255, 90, 110))
    elif mood == "confused":
        d.line(P(ex[0] - r, by + 4, ex[0] + r, by + 16), fill=BLACK, width=7 * S)
        d.line(P(ex[1] - r, by + 16, ex[1] + r, by - 6), fill=BLACK, width=7 * S)
        mx, my = 60 + w / 2, 30 + h * 0.64
        d.line(P(mx - 40, my, mx - 14, my - 10, mx + 14, my + 6, mx + 40, my - 6), fill=BLACK, width=7 * S, joint="curve")
        qf = F(96); d.text(P(60 + w + 10, -10), "?", font=qf, fill=YEL, stroke_width=6 * S, stroke_fill=BLACK)
    else:
        for cx in ex: d.arc(P(cx - r, by - 6, cx + r, by + 30), 200, 340, fill=BLACK, width=7 * S)
        mx, my = 60 + w / 2, 30 + h * 0.56
        d.chord(P(mx - 52, my - 30, mx + 52, my + 50), 0, 180, fill=BLACK); d.chord(P(mx - 30, my + 18, mx + 30, my + 50), 0, 180, fill=(255, 90, 110))
    return im


# ---------- common pieces ----------
def test_tag(base, d, spec, acc):
    name = spec["test"].upper(); f = fit(d, name, 720, 58); tw = d.textlength(name, font=f)
    tag = Image.new("RGBA", (int(tw + 70 * S), int(f.size + 44 * S)), (0, 0, 0, 0)); td = ImageDraw.Draw(tag)
    td.rounded_rectangle([0, 0, tag.width - 1, tag.height - 1], 18 * S, fill=WHITE)
    td.rounded_rectangle([0, 0, 16 * S, tag.height - 1], 8 * S, fill=acc)
    td.text((38 * S, 20 * S), name, font=f, fill=INK)
    shadow(base, tag, P(40, 36), blur=10, off=(6, 8))


def hook(base, spec, xy=(40, 150), maxw=640, max_size=150):
    d = ImageDraw.Draw(base); words = spec["hook"].split(); lines, cur = [], ""
    for w_ in words:
        t = (cur + " " + w_).strip()
        if cur and d.textlength(t, font=F(max_size)) > maxw * S: lines.append(cur); cur = w_
        else: cur = t
    lines.append(cur); x, y = P(*xy)
    for i, ln in enumerate(lines[:3]):
        f = fit(d, ln, maxw, max_size)
        txt = Image.new("RGBA", (int(d.textlength(ln, font=f) + 60 * S), int(f.size * 1.3)), (0, 0, 0, 0))
        ImageDraw.Draw(txt).text((20 * S, 0), ln, font=f, fill=YEL if i == len(lines) - 1 else WHITE, stroke_width=11 * S, stroke_fill=BLACK)
        shadow(base, txt, (x - 20 * S, y), blur=8, off=(8, 10), a=200); y += int(f.size * 1.02)
    return y


def sticker(base, text="FREE TOOL", xy=(1010, 30)):
    f = F(40); d = ImageDraw.Draw(base); tw = d.textlength(text, font=f)
    st = Image.new("RGBA", (int(tw + 60 * S), int(f.size + 40 * S)), (0, 0, 0, 0)); sd = ImageDraw.Draw(st)
    sd.rounded_rectangle([0, 0, st.width - 1, st.height - 1], 16 * S, fill=YEL, outline=BLACK, width=5 * S)
    sd.text((30 * S, 18 * S), text, font=f, fill=BLACK)
    st = st.rotate(8, expand=True, resample=Image.BICUBIC); shadow(base, st, P(*xy), blur=8, off=(6, 8))


def site(base):
    d = ImageDraw.Draw(base); f = F(26, "b"); u = "freestatisticaltools.com"
    d.text(P(44, 672), u, font=f, fill=(225, 232, 245))


def scribble_circle(d, box, col=RED, width=9):
    x0, y0, x1, y1 = box; cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    for k, (dr, rot) in enumerate([(0, -0.05), (10, 0.06)]):
        pts = []
        for t in np.linspace(0.15, 2 * math.pi + 0.55, 90):
            px, py = (rx + dr) * math.cos(t), (ry + dr * .6) * math.sin(t)
            pts.append((cx + px * math.cos(rot) - py * math.sin(rot), cy + px * math.sin(rot) + py * math.cos(rot)))
        d.line([(p[0] * S, p[1] * S) for p in pts], fill=col, width=width * S, joint="curve")


def arrow(d, p0, p1, col=RED, width=22):
    (x0, y0), (x1, y1) = p0, p1; ang = math.atan2(y1 - y0, x1 - x0); L = 44
    d.line(P(x0, y0, x1 - math.cos(ang) * L * .6, y1 - math.sin(ang) * L * .6), fill=col, width=width * S)
    pts = [(x1, y1), (x1 - L * math.cos(ang - 0.5), y1 - L * math.sin(ang - 0.5)), (x1 - L * math.cos(ang + 0.5), y1 - L * math.sin(ang + 0.5))]
    d.polygon([(a * S, b * S) for a, b in pts], fill=col)


# ---------- layouts ----------
def layout_result(spec):
    acc = CAT.get(spec.get("category"), CAT["Compare means"]); im = stage(acc); d = ImageDraw.Draw(im)
    test_tag(im, d, spec, acc); hook(im, spec, (40, 150), 600)
    card = Image.new("RGBA", P(470, 310), (0, 0, 0, 0)); cd = ImageDraw.Draw(card)
    cd.rounded_rectangle([0, 0, card.width - 1, card.height - 1], 34 * S, fill=WHITE)
    cd.text(P(235, 60), spec.get("number_label", "Result"), font=F(38, "b"), fill=(100, 116, 139), anchor="mm")
    nf = fit(cd, spec["number"], 420, 132); cd.text(P(235, 165), spec["number"], font=nf, fill=INK, anchor="mm")
    if spec.get("verdict"):
        vf = F(34, "b"); vw = cd.textlength(spec["verdict"], font=vf) / S
        cd.rounded_rectangle(P(235 - vw / 2 - 24, 232, 235 + vw / 2 + 24, 284), 26 * S, fill=(255, 228, 230))
        cd.text(P(235, 258), spec["verdict"], font=vf, fill=RED, anchor="mm")
    card = perspective(card.rotate(-3, expand=True, resample=Image.BICUBIC), 0.08)
    neon_glow(im, card, P(690, 150), acc); shadow(im, card, P(690, 150))
    d = ImageDraw.Draw(im); scribble_circle(d, (668, 150, 1196, 492))
    m = mascot("shocked", YEL, 250); shadow(im, m, P(1060, 420), blur=14)
    sticker(im); site(im); return im


def layout_versus(spec):
    acc = CAT.get(spec.get("category"), CAT["Compare means"]); im = stage(acc); d = ImageDraw.Draw(im)
    test_tag(im, d, spec, acc)
    f = fit(d, spec["hook"], 1180, 112)
    t = Image.new("RGBA", (int(d.textlength(spec["hook"], font=f) + 60 * S), int(f.size * 1.3)), (0, 0, 0, 0))
    ImageDraw.Draw(t).text((20 * S, 0), spec["hook"], font=f, fill=YEL, stroke_width=11 * S, stroke_fill=BLACK)
    shadow(im, t, (W // 2 - t.width // 2, P(0, 140)[1]), blur=8, a=200)
    for (x0, txt, bg, fg, rot) in ((70, spec["a"], WHITE, INK, 4), (700, spec["b"], acc, WHITE, -4)):
        p = Image.new("RGBA", P(470, 230), (0, 0, 0, 0)); pd = ImageDraw.Draw(p)
        pd.rounded_rectangle([0, 0, p.width - 1, p.height - 1], 34 * S, fill=bg, outline=BLACK, width=6 * S)
        tf = fit(pd, txt, 400, 108); pd.text((p.width // 2, p.height // 2), txt, font=tf, fill=fg, anchor="mm")
        p = p.rotate(rot, expand=True, resample=Image.BICUBIC); shadow(im, p, P(x0, 262))
    d = ImageDraw.Draw(im); d.ellipse(P(560, 312, 720, 472), fill=RED, outline=BLACK, width=7 * S)
    d.text(P(640, 392), "VS", font=F(70), fill=WHITE, anchor="mm", stroke_width=3 * S, stroke_fill=BLACK)
    m = mascot("confused", YEL, 180); shadow(im, m, P(575, 505), blur=12)
    sticker(im); site(im); return im


def layout_chart(spec):
    acc = CAT.get(spec.get("category"), CAT["Compare means"]); im = stage(acc); d = ImageDraw.Draw(im)
    test_tag(im, d, spec, acc); hook(im, spec, (40, 150), 500, 140)
    g = spec["groups"]; card = Image.new("RGBA", P(520, 400), (0, 0, 0, 0)); cd = ImageDraw.Draw(card)
    cd.rounded_rectangle([0, 0, card.width - 1, card.height - 1], 34 * S, fill=WHITE)
    lo = 0; hi = max(x["mean"] + x.get("ci", 0) for x in g) * 1.2
    base, ch, slot = 320, 250, 440 / len(g); cols = [acc, (255, 170, 0), (255, 60, 170)]
    for i, x in enumerate(g):
        cx = 40 + slot * (i + .5); h = ch * (x["mean"] - lo) / (hi - lo); e = ch * x.get("ci", 0) / (hi - lo)
        cd.rounded_rectangle(P(cx - slot * .28, base - h, cx + slot * .28, base), 18 * S, fill=cols[i % 3], outline=BLACK, width=4 * S)
        cd.line(P(cx, base - h - e, cx, base - h + e), fill=INK, width=6 * S)
        for yy in (base - h - e, base - h + e): cd.line(P(cx - 22, yy, cx + 22, yy), fill=INK, width=6 * S)
        cd.text(P(cx, base + 38), x["name"], font=F(36, "b"), fill=INK, anchor="mm")
        cd.text(P(cx, base - h - e - 30), f"{x['mean']:.2f}", font=F(38), fill=INK, anchor="mm")
    card = perspective(card.rotate(3, expand=True, resample=Image.BICUBIC), 0.07)
    neon_glow(im, card, P(720, 150), acc); shadow(im, card, P(720, 150))
    m = mascot("happy", YEL, 230); shadow(im, m, P(560, 440), blur=14)
    sticker(im, xy=(1010, 30)); site(im); return im


def layout_short(spec):
    """Vertical 1080x1920 cover for Shorts: test tag, big hook, result card, mascot."""
    global W, H
    W0, H0 = W, H; W, H = 1080 * S, 1920 * S
    try:
        acc = CAT.get(spec.get("category"), CAT["Compare means"]); im = stage(acc); d = ImageDraw.Draw(im)
        name = spec["test"].upper(); f = fit(d, name, 900, 76); tw = d.textlength(name, font=f)
        tag = Image.new("RGBA", (int(tw + 80 * S), int(f.size + 50 * S)), (0, 0, 0, 0)); td = ImageDraw.Draw(tag)
        td.rounded_rectangle([0, 0, tag.width - 1, tag.height - 1], 22 * S, fill=WHITE)
        td.rounded_rectangle([0, 0, 18 * S, tag.height - 1], 9 * S, fill=acc); td.text((44 * S, 22 * S), name, font=f, fill=INK)
        shadow(im, tag, ((W - tag.width) // 2, 150 * S), blur=10, off=(6, 8))
        words = spec["hook"].split(); lines, cur = [], ""
        for w_ in words:
            t = (cur + " " + w_).strip()
            if cur and d.textlength(t, font=F(170)) > 960 * S: lines.append(cur); cur = w_
            else: cur = t
        lines.append(cur); y = 330 * S
        for i, ln in enumerate(lines[:3]):
            ff = fit(d, ln, 960, 190)
            txt = Image.new("RGBA", (int(d.textlength(ln, font=ff) + 60 * S), int(ff.size * 1.3)), (0, 0, 0, 0))
            ImageDraw.Draw(txt).text((20 * S, 0), ln, font=ff, fill=YEL if i == len(lines) - 1 else WHITE, stroke_width=13 * S, stroke_fill=BLACK)
            shadow(im, txt, ((W - txt.width) // 2, y), blur=8, off=(8, 10), a=200); y += int(ff.size * 1.02)
        if spec.get("number"):
            card = Image.new("RGBA", P(760, 470), (0, 0, 0, 0)); cd = ImageDraw.Draw(card)
            cd.rounded_rectangle([0, 0, card.width - 1, card.height - 1], 44 * S, fill=WHITE)
            cd.text(P(380, 80), spec.get("number_label", "Result"), font=F(54, "b"), fill=(100, 116, 139), anchor="mm")
            nf = fit(cd, spec["number"], 680, 200); cd.text(P(380, 240), spec["number"], font=nf, fill=INK, anchor="mm")
            if spec.get("verdict"):
                vf = F(52, "b"); vw = cd.textlength(spec["verdict"], font=vf) / S
                cd.rounded_rectangle(P(380 - vw / 2 - 34, 350, 380 + vw / 2 + 34, 426), 38 * S, fill=(255, 228, 230))
                cd.text(P(380, 388), spec["verdict"], font=vf, fill=RED, anchor="mm")
            card = card.rotate(-3, expand=True, resample=Image.BICUBIC)
            cx = (W - card.width) // 2; cy = y + 70 * S
            neon_glow(im, card, (cx, cy), acc); shadow(im, card, (cx, cy))
            d = ImageDraw.Draw(im); scribble_circle(d, (cx / S - 40, cy / S - 30, cx / S + card.width / S + 40, cy / S + card.height / S + 30))
        m = mascot("shocked", YEL, 380); shadow(im, m, (W - m.width - 40 * S, H - m.height - 150 * S), blur=14)
        sticker(im, xy=(70, 1610))
        d = ImageDraw.Draw(im); d.text(P(70, 1800), "freestatisticaltools.com", font=F(40, "b"), fill=(225, 232, 245))
        return im.convert("RGB").resize((1080, 1920), Image.LANCZOS)
    finally:
        W, H = W0, H0


def save(im, path):
    if im.size != (1080, 1920): im = im.convert("RGB").resize((1280, 720), Image.LANCZOS)
    im = im.convert("RGB"); q = 93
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
    if spec.get("number"): made.append(save(layout_short(spec), os.path.join(out, "thumb_S_short_vertical.jpg")))
    for m_ in made: print(m_, os.path.getsize(m_) // 1024, "KB")
