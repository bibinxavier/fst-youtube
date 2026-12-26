#!/usr/bin/env python3
"""Screen-record a freestatisticaltools.com tool page with Playwright.

Drives the page like a person would: an on-screen cursor glides to each
control, clicks with a ripple, dropdowns are set, the page scrolls smoothly
to each result and the result is outlined. Every step writes a time mark so
the renderer can sync each step to its narration line.

Usage: python3 record.py screen.json out_dir [--format tutorial|short]
screen.json: {"url": ..., "pre": [setup steps, not shown], "steps": [ {"do": "click"|"select"|"scroll"|"highlight"|"wait", ...}, ... ]}
Output: out_dir/clip.mp4 + out_dir/marks.json
"""
import json, sys, os, time, glob, argparse, shutil
from playwright.sync_api import sync_playwright

OVERLAY_JS = r"""
() => {
  if (window.__fst) return;
  const st = document.createElement('style');
  st.textContent = `
   #fstcur{position:fixed;left:0;top:0;width:26px;height:26px;z-index:2147483647;pointer-events:none;
     transition:transform .9s cubic-bezier(.22,.8,.3,1);transform:translate(60vw,40vh)}
   #fstcur svg{filter:drop-shadow(0 2px 3px rgba(0,0,0,.35))}
   .fstrip{position:fixed;width:16px;height:16px;border-radius:50%;border:3px solid #14b8a6;z-index:2147483646;
     pointer-events:none;animation:fstrip .6s ease-out forwards}
   @keyframes fstrip{from{transform:translate(-50%,-50%) scale(.4);opacity:1}to{transform:translate(-50%,-50%) scale(4.5);opacity:0}}
   .fsthl{position:fixed;border:4px solid #f59e0b;border-radius:12px;box-shadow:0 0 0 9999px rgba(15,23,42,.38),0 0 24px rgba(245,158,11,.7);
     z-index:2147483645;pointer-events:none;opacity:0;transition:opacity .5s}`;
  document.head.appendChild(st);
  const c = document.createElement('div'); c.id='fstcur';
  c.innerHTML = '<svg width="26" height="26" viewBox="0 0 24 24"><path d="M3 2l7 19 2.5-7.5L20 11z" fill="#111827" stroke="white" stroke-width="1.6" stroke-linejoin="round"/></svg>';
  document.body.appendChild(c);
  window.__fst = {
    move(x,y){ c.style.transform = `translate(${x-4}px,${y-3}px)`; },
    ripple(x,y){ const r=document.createElement('div'); r.className='fstrip'; r.style.left=x+'px'; r.style.top=y+'px';
      document.body.appendChild(r); setTimeout(()=>r.remove(),700); },
    hl(el){ document.querySelectorAll('.fsthl').forEach(h=>h.remove()); window.__fstEl = el; if(!el) return;
      const h=document.createElement('div'); h.className='fsthl'; document.body.appendChild(h);
      const track=()=>{ if(window.__fstEl!==el || !h.isConnected) return; const b=el.getBoundingClientRect();
        h.style.left=(b.left-8)+'px'; h.style.top=(b.top-8)+'px'; h.style.width=(b.width+16)+'px'; h.style.height=(b.height+16)+'px';
        requestAnimationFrame(track); };
      track(); requestAnimationFrame(()=>h.style.opacity=1); },
  };
}
"""


def find(page, st):
    el = _find(page, st)
    for _ in range(int(st.get("parent", 0))): el = el.locator("xpath=..")
    return el


def _find(page, st):
    """Locate an element by visible text / label / role, robust across tool pages."""
    if "selector" in st: return page.locator(st["selector"]).first
    if st["do"] == "select": return page.get_by_label(st["label"], exact=True).first
    if st["do"] == "click":
        loc = page.get_by_role("button", name=st["text"], exact=True)
        return (loc if loc.count() else page.get_by_text(st["text"], exact=True)).first
    t = st.get("text") or st.get("to")
    for loc in (page.get_by_role("heading", name=t), page.get_by_role("row", name=t), page.get_by_text(t)):
        if loc.count(): return loc.first
    raise RuntimeError(f"not found: {t}")


CHECK_JS = "() => !!(document.body && document.body.innerText.includes('Checking your browser'))"
READY_JS = "document.body && document.querySelector('h1') && !document.body.innerText.includes('Checking your browser')"


def wait_ready(page, t0, cuts):
    """If the site's automatic 'Checking your browser' page is showing, wait for it and note the span to cut."""
    try:
        showing = page.evaluate(CHECK_JS)
    except Exception:
        showing = True  # mid-navigation
    if not showing:
        return
    a = time.time() - t0
    page.wait_for_function(READY_JS, timeout=30000); page.wait_for_load_state("networkidle"); page.wait_for_timeout(600)
    try: page.evaluate(OVERLAY_JS)
    except Exception: pass
    cuts.append((a - 0.3, time.time() - t0))


def smooth_scroll(page, el, block="center"):
    page.evaluate("""([el, block]) => el.scrollIntoView({behavior:'smooth', block})""", [el.element_handle(), block])
    page.wait_for_timeout(1100)


def cursor_to(page, el):
    b = el.bounding_box()
    x, y = b["x"] + b["width"] * 0.5, b["y"] + b["height"] * 0.5
    page.evaluate("([x,y]) => (window.__fst && window.__fst.move(x,y))", [x, y]); page.wait_for_timeout(950)
    return x, y


def record(spec, out_dir, fmt):
    out_dir = os.path.abspath(out_dir); os.makedirs(out_dir, exist_ok=True); vdir = os.path.join(out_dir, "_v")
    shutil.rmtree(vdir, ignore_errors=True)
    if fmt == "short":
        vp, dsf = {"width": 430, "height": 764}, 2.5   # phone-shaped page, sharp text
    else:
        vp, dsf = {"width": 1104, "height": 621}, 1920 / 1104
    size = {"width": int(vp["width"] * dsf) // 2 * 2, "height": int(vp["height"] * dsf) // 2 * 2}
    marks = []
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", args=["--hide-scrollbars"])
        ctx = b.new_context(viewport=vp, device_scale_factor=dsf, color_scheme=spec.get("theme", "light"))
        ctx.add_init_script("document.addEventListener('DOMContentLoaded', () => (" + OVERLAY_JS.strip() + ")());")
        if spec.get("hide"):  # CSS selectors of pop-ups to keep out of the recording (e.g. a timed promo slide-in)
            css = ",".join(spec["hide"]) + "{display:none !important}"
            ctx.add_init_script("document.addEventListener('DOMContentLoaded', () => { const s=document.createElement('style');"
                                " s.textContent=" + json.dumps(css) + "; document.head.appendChild(s); });")
        page = ctx.new_page()
        # Chrome screencast: full device-pixel frames with timestamps
        frames = []; cdp = ctx.new_cdp_session(page)
        def on_frame(ev):
            frames.append((ev["metadata"]["timestamp"], ev["data"]))
            cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})
        cdp.on("Page.screencastFrame", on_frame)
        cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 88, "maxWidth": size["width"], "maxHeight": size["height"], "everyNthFrame": 1})
        t0 = time.time()
        cuts = []
        page.goto(spec["url"], wait_until="networkidle")
        # the site shows a short automatic "Checking your browser" wait page first; let it pass by itself
        page.wait_for_function(READY_JS, timeout=30000)
        page.wait_for_load_state("networkidle"); page.wait_for_timeout(800)
        page.evaluate(OVERLAY_JS)
        page.on("load", lambda: page.evaluate(OVERLAY_JS))
        # dismiss cookie/consent banners politely if present (decline non-essential)
        for txt in ("Decline", "Reject all", "Only necessary"):
            loc = page.get_by_role("button", name=txt)
            if loc.count(): loc.first.click(); break
        page.wait_for_timeout(600)
        # "pre": setup steps done before the first mark (trimmed out of the video), e.g. run the analysis first
        for st in spec.get("pre", []):
            wait_ready(page, t0, cuts)
            if st["do"] == "wait": page.wait_for_timeout(int(st.get("ms", 1500))); continue
            if st["do"] == "wait_text":
                page.wait_for_function("(t) => document.body.innerText.includes(t)", arg=st["text"], timeout=int(st.get("ms", 120000)))
                page.wait_for_timeout(int(st.get("after", 500))); continue
            el = find(page, st)
            if st["do"] == "click": el.click()
            elif st["do"] == "select": el.select_option(label=st["value"])
            page.wait_for_timeout(int(st.get("after", 900)))
        if spec.get("pre"):
            page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(700)
        for st in spec["steps"]:
            wait_ready(page, t0, cuts)
            marks.append(round(time.time() - t0, 3))
            do = st["do"]
            if do == "wait":
                page.wait_for_timeout(int(st.get("ms", 1500))); continue
            if do == "wait_text":  # e.g. until a long computation reports it has finished
                page.wait_for_function("(t) => document.body.innerText.includes(t)", arg=st["text"], timeout=int(st.get("ms", 120000)))
                page.wait_for_timeout(int(st.get("after", 500))); continue
            el = find(page, st)
            if do in ("click", "select"):
                smooth_scroll(page, el); page.evaluate("() => (window.__fst && window.__fst.hl(null))")
                x, y = cursor_to(page, el)
                page.evaluate("([x,y]) => (window.__fst && window.__fst.ripple(x,y))", [x, y]); page.wait_for_timeout(150)
                if do == "click": el.click()
                else:
                    opts = el.evaluate("s => [...s.options].map(o => o.label)")
                    want = st["value"].strip().lower()
                    pick = next((o for o in opts if o.strip().lower() == want), None) or \
                           next((o for o in opts if o.strip().lower().startswith(want)), None)
                    if pick is None: raise RuntimeError(f"option {st['value']!r} not in {opts}")
                    el.select_option(label=pick)
                page.wait_for_timeout(int(st.get("after", 900)))
                wait_ready(page, t0, cuts)
            elif do == "scroll":
                page.evaluate("() => (window.__fst && window.__fst.hl(null))")
                smooth_scroll(page, el, st.get("block", "start")); page.wait_for_timeout(int(st.get("after", 500)))
            elif do == "highlight":
                page.evaluate("(el) => (window.__fst && window.__fst.hl(el))", el.element_handle())
                smooth_scroll(page, el, st.get("block", "center"))
                if st.get("point", True): cursor_to(page, el)
                page.wait_for_timeout(int(st.get("after", 900)))
        marks.append(round(time.time() - t0, 3))
        page.wait_for_timeout(800); cdp.send("Page.stopScreencast"); ctx.close(); b.close()
    # frames -> constant-frame-rate clip (each frame held until the next one)
    import base64
    os.makedirs(vdir); lst = []
    frames.sort(key=lambda f: f[0]); end = t0 + marks[-1] + 0.8
    for i, (ts, data) in enumerate(frames):
        fp = os.path.join(vdir, f"{i:05d}.jpg"); open(fp, "wb").write(base64.b64decode(data))
        nxt = frames[i + 1][0] if i + 1 < len(frames) else end
        lst.append(f"file '{fp}'\nduration {max(0.001, nxt - ts):.4f}")
    lead = max(0.0, frames[0][0] - t0)  # page time before first frame
    open(os.path.join(vdir, "list.txt"), "w").write("\n".join(lst) + f"\nfile '{fp}'\n")
    import subprocess
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", os.path.join(vdir, "list.txt"),
                    "-vf", f"scale={size['width']}:{size['height']}:force_original_aspect_ratio=decrease,pad={size['width']}:{size['height']}:(ow-iw)/2:(oh-ih)/2:white,fps=30",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", os.path.join(out_dir, "clip.mp4")], check=True)
    shutil.rmtree(vdir, ignore_errors=True)
    marks = [round(m - lead, 3) for m in marks]
    cuts = [(max(0, a - lead), b - lead) for a, b in cuts if b - lead > 0]
    if cuts:
        clip = os.path.join(out_dir, "clip.mp4"); tmp = clip + ".tmp.mp4"
        expr = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in cuts)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", clip, "-vf", f"select='not({expr})',setpts=N/30/TB",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", tmp], check=True)
        os.replace(tmp, clip)
        shift = lambda m: m - sum(min(b, m) - a for a, b in cuts if a < m)
        marks = [round(shift(m), 3) for m in marks]
    json.dump({"cuts": cuts}, open(os.path.join(out_dir, "cuts.json"), "w"))
    json.dump({"marks": marks, "size": size}, open(os.path.join(out_dir, "marks.json"), "w"))
    return marks


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("spec"); ap.add_argument("out")
    ap.add_argument("--format", default="tutorial"); a = ap.parse_args()
    spec = json.load(open(a.spec)); spec = spec.get("screen", spec)
    print(record(spec, a.out, a.format))
