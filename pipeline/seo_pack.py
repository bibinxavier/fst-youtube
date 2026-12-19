#!/usr/bin/env python3
"""Build and check YouTube metadata (title, description with chapters, tags) for a rendered video.

Usage: python3 seo_pack.py script.json video.mp4  -> writes video.youtube.json and prints check results
Chapters come from the renderer's scene timings (video.mp4.meta.json); scenes can set "chapter".
Checks use the MIT-licensed youtube-agent-skill tools in vendor/ (titlecheck, seocheck, humanizer).
"""
import json, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); V = os.path.join(HERE, "vendor")


def ts(sec):
    sec = int(round(sec)); return f"{sec // 60}:{sec % 60:02d}"


def chapters(meta, min_len=10):
    sc = [s for s in meta["scenes"] if s["label"]]
    out = []
    for s in sc:
        if out and s["start"] - out[-1][0] < min_len:  # merge too-short chapters
            continue
        out.append([s["start"], s["label"]])
    out[0][0] = 0
    if len(out) < 3: return []
    clean = lambda l: re.sub(r"^Step \d+ · ", "", l)
    return [f"{ts(t)} {clean(l)}" for t, l in out]


def run(args):
    r = subprocess.run([sys.executable] + args, capture_output=True, text=True); return (r.stdout + r.stderr).strip()


def main(script_path, video):
    spec = json.load(open(script_path)); yt = dict(spec["youtube"]); meta = json.load(open(video + ".meta.json"))
    if spec["format"] == "tutorial":
        ch = chapters(meta)
        desc = yt["description"]
        block = "Chapters\n" + "\n".join(ch)
        if "Chapters" in desc:  # replace the "Chapters" line and any old timestamp lines under it, keep everything else
            desc = re.sub(r"Chapters[^\n]*(\n(\d+:\d\d)[^\n]*)*", lambda m: block, desc, count=1)
        else:
            desc = desc.rstrip() + "\n\n" + block
        yt["description"] = desc
    tmp = tempfile.mkdtemp()
    open(os.path.join(tmp, "d.txt"), "w").write(yt["description"])
    open(os.path.join(tmp, "t.txt"), "w").write(yt["title"] + "\n")
    open(os.path.join(tmp, "g.txt"), "w").write(", ".join(yt.get("tags", [])))
    length = ts(meta["duration"])
    report = {
        "title": run([os.path.join(V, "yt-title/titlecheck.py"), "check", os.path.join(tmp, "t.txt")]),
        "description": run([os.path.join(V, "yt-seo/seocheck.py"), "description", os.path.join(tmp, "d.txt"), "--length", length,
                            "--words", ", ".join(yt.get("keywords", [])[:3]) or yt["title"]]),
        "tags": run([os.path.join(V, "yt-seo/seocheck.py"), "tags", os.path.join(tmp, "g.txt")]),
        "humanizer": run([os.path.join(V, "yt-human/humanizer.py"), "score", os.path.join(tmp, "d.txt")]),
    }
    yt["duration"] = length
    json.dump(yt, open(video.rsplit(".", 1)[0] + ".youtube.json", "w"), indent=2, ensure_ascii=False)
    for k, v in report.items(): print(f"== {k}\n{v}\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
