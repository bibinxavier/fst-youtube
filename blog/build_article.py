#!/usr/bin/env python3
"""Check one video article and add it to the queue the WordPress plugin reads.

Usage: python3 blog/build_article.py <key>        checks only
       python3 blog/build_article.py <key> --add  checks, writes <key>.json, adds it to index.json
Reads blog/src/<key>.html and blog/src/<key>.meta.json. Any FAIL blocks the article.
"""
import html, json, os, re, subprocess, sys
D = os.path.dirname(os.path.abspath(__file__)); SITE = "https://freestatisticaltools.com"

def get(u):
    return subprocess.run(["curl", "-sSL", "--fail", "-m", "60", "-A", "Mozilla/5.0", u], capture_output=True, text=True, check=True).stdout

def main():
    key = sys.argv[1]; m = json.load(open(f"{D}/src/{key}.meta.json")); h = open(f"{D}/src/{key}.html").read()
    bad = []; ck = lambda ok, msg: ok or bad.append(msg)
    ip = f"{D}/index.json"; idx = json.load(open(ip)) if os.path.exists(ip) else {"articles": []}
    ck(re.fullmatch(r"[a-z0-9-]{5,120}", key), "key: lower-case letters, digits, hyphens")
    need = "title slug keyword seo_title meta_desc excerpt category tags primary_tool video_id short_id video_title video_date".split()
    for f in need: ck(m.get(f), f"missing {f}")
    if bad: return done(bad)
    kw = m["keyword"].lower(); text = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"\[fst_video[^\]]*\]", " ", h))); words = text.split()
    words_in = lambda s: all(w in s.lower() for w in kw.split())
    ck(len(m["seo_title"]) <= 60, f"seo_title {len(m['seo_title'])} > 60")
    ck(130 <= len(m["meta_desc"]) <= 158, f"meta_desc {len(m['meta_desc'])} not 130-158")
    ck(1000 <= len(words) <= 3500, f"{len(words)} words, need 1000-3500")
    ck(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+){1,7}", m["slug"]), "slug format")
    ck(words_in(m["title"]), "keyword not in title"); ck(words_in(m["seo_title"]), "keyword not in seo_title")
    ck(words_in(m["meta_desc"]), "keyword not in meta_desc"); ck(kw in " ".join(words[:120]).lower(), "keyword not in first 120 words")
    ck(any(words_in(x) for x in re.findall(r"<h2[^>]*>(.*?)</h2>", h, re.S)), "keyword not in any h2")
    ck(f'[fst_video id="{m["video_id"]}"' in h, "tutorial video not embedded"); ck(f'[fst_video id="{m["short_id"]}"' in h, "Short not embedded")
    for c in ("fst-tool", "fst-takeaways", "fst-report", "fst-faq", "fst-cta"): ck(f'class="{c}"' in h, f"missing {c} box")
    ck(not re.search(r"<(script|iframe|style|h1)\b", h, re.I), "script, iframe, style or h1 not allowed")
    for t in "div span p ul ol li table tr td th figure details aside h2 h3 a strong b".split():
        o, c = len(re.findall(rf"<{t}[\s>]", h)), len(re.findall(rf"</{t}>", h)); ck(o == c, f"<{t}> opened {o}, closed {c}")
    tools = {u for u in re.findall(r"<loc>(.*?)</loc>", get(SITE + "/sitemap.xml")) if "/site-patch/" not in u}
    posts, page = [], 1
    while True:
        try: b = json.loads(get(f"{SITE}/blog/wp-json/wp/v2/posts?per_page=100&page={page}&_fields=slug,link"))
        except subprocess.CalledProcessError:
            if page == 1: raise
            break
        posts += b
        if len(b) < 100: break
        page += 1
    pl = {p["link"] for p in posts}
    links = re.findall(r'href="([^"]+)"', h); internal = {l for l in links if l.startswith(SITE)}
    for l in internal: ck(l in tools or l in pl, f"broken or unknown link {l}")
    ck(all(l.startswith("https://") for l in links), "non-https or relative link")
    ck(len(set(links) - internal) <= 2, "more than 2 external links")
    nt, np = len({l for l in internal if l in tools}), len({l for l in internal if l in pl})
    ck(nt >= 3, f"only {nt} tool/page links, need 3"); ck(np >= 2, f"only {np} blog links, need 2")
    ck(SITE + "/get-your-data-analysed/" in internal, "no link to the analysis service")
    ck(m["slug"] not in {p["slug"] for p in posts}, "slug already used on the blog")
    for k in idx["articles"]:
        if k == key: continue
        o = json.load(open(f"{D}/{k}.json")); ck(o["slug"] != m["slug"], f"slug used by {k}"); ck(o["video_id"] != m["video_id"], f"video used by {k}")
        ck(o.get("keyword", "").lower() != kw, f"keyword used by {k}")
    print(f"{len(words)} words, {nt} tool/page links, {np} blog links")
    if done(bad) == 0 and "--add" in sys.argv:
        json.dump({**m, "html": h}, open(f"{D}/{key}.json", "w"), ensure_ascii=False, indent=1)
        if key not in idx["articles"]: idx["articles"].append(key)
        json.dump(idx, open(ip, "w"), indent=1); print("added to queue")
    return 1 if bad else 0

def done(bad):
    for b in bad: print("FAIL", b)
    if not bad: print("OK")
    return 1 if bad else 0
sys.exit(main())
