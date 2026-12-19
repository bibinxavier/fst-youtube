---
name: fst-youtube-channel
description: Runs the FreeStatisticalTools YouTube channel each day - researches a topic, writes and renders one narrated tutorial and one Short with live screen recordings of freestatisticaltools.com, SEO metadata and thumbnails, then uploads them to YouTube on a scheduled go-live time (review window) and cross-posts public videos to Instagram, Facebook, LinkedIn, X and Threads. Use for the daily video run or any FST YouTube production task.
---

# FreeStatisticalTools daily video run

Goal: every day, one tutorial (2-4 min, 16:9) and one Short (35-60 s, 9:16) that teach one tool on
freestatisticaltools.com and send viewers to it. Bibin reviews the queue during a window before anything goes public.

Pipeline code is in `pipeline/` next to this file. Copy it to a working folder and run `bash pipeline/setup.sh` first
(installs the free Kokoro voice, Playwright; about 1 minute).

## 1. Pick today's topic

- History: list what was already published (YOUTUBE_LIST_CHANNEL_VIDEOS, mine=true; ignore "Deleted video" entries). The next tool is the first entry in `pipeline/plan/content_plan.json` not yet covered.
- Demand check (Composio `google_search_console`, last 28 days, page filter = each candidate tool URL): if a tool among
  the next ten has clearly more impressions, take that one instead. Note the top 3 queries for that page: they are the
  real search phrases and become the title, first description line and tags.
- Short format: rotate `short_formats` in the plan (rule, mistake, read, apa, when), the next one after yesterday's.

## 2. Research (15 minutes, no more)

- Open the tool page in a browser (or read it): note the exact button and dropdown labels, which example data loads, and
  the real output numbers with the example data. Every number in a video must come from the tool's own output.
- YouTube search for the main phrase (Composio YouTube search or web search): look at the titles and thumbnails of the
  top 5 results. Plan a title and thumbnail that are clearer and more specific than all of them. Do not copy anyone.
- If the page shows something wrong or inconsistent, note it for Bibin in the run summary; do not put it in the video.

## 3. Write the two scripts

Copy `pipeline/scripts/tutorial_independent_t_test.json` and `short_independent_t_test.json` as templates.
Scene types: title, bullets, stats, table, chart, quote, cta, screen. Every scene has `say` (narration lines).
`screen` scenes record the live tool: steps are click (button text), select (label + value), scroll, highlight
(text, optional `parent`), wait; step k starts on narration line k (+1 if there is an extra lead-in line).

Rules:
- Tutorial: hook in the first 5 seconds (the viewer's problem in their words, no "in this video"), when to use it,
  live setup, live results walkthrough, one decision rule or common mistake, assumptions, CTA to the tool page.
- Short: hook line first, one idea only, a live demo in the middle, CTA "free on freestatisticaltools dot com".
- Narration: plain spoken English, short sentences. Write numbers as words ("point two four three"), say
  "freestatisticaltools dot com". Vary openings and structure from previous days: no fixed template feel.
- Every video promotes the site: CTA scene with the exact tool URL, URL in the first description line, link to the
  paid analysis service (https://freestatisticaltools.com/) at the end of the description.
- `youtube`: title at most 60 characters with the main search phrase first (formulas: `python3 pipeline/vendor/yt-title/titlecheck.py formulas`,
  but only claims the video keeps); description whose first 150 characters contain the 3 `keywords`; a "Chapters" line
  (filled in automatically); 8-15 tags; categoryId "27"; 3 hashtags. The Short's description links the tutorial.
- `thumbnail` (tutorial only): `test` (the test name, always shown in the top banner), `category` (from the plan; sets
  the colour scheme), `hook` (2-4 huge words that add to the title, true to the video), and the visuals: `number` +
  `number_label` + `verdict` (result card), `a`/`b` (versus), `groups` with mean and CI half-width (chart). Use only
  numbers from the tool's real output.
  Look at all three results (A result card + shocked mascot, B versus + confused mascot, C chart + happy mascot) and
  pick the one whose message is clearest at phone size. Charts always start at zero; never exaggerate a difference.

## 4. Render and check

Covers come first, because the Short opens on its cover (set `"cover_image": "out/thumbs/thumb_S_short_vertical.jpg"`
in the Short's script). The Short's script needs its own `thumbnail` block (same fields) or reuse the tutorial's.

```bash
cd pipeline
python3 thumbs_fst.py scripts/<tutorial>.json out/thumbs      # A/B/C 16:9 covers for the tutorial
python3 thumbs_fst.py scripts/<short>.json out/thumbs_short   # S = 9:16 cover for the Short
python3 render2.py scripts/<tutorial>.json out/tutorial.mp4
python3 render2.py scripts/<short>.json out/short.mp4
python3 seo_pack.py scripts/<tutorial>.json out/tutorial.mp4
python3 seo_pack.py scripts/<short>.json out/short.mp4
```

Then look before you queue anything:
- The recorder cuts the site's "Checking your browser" wait page automatically (see cuts.json next to each recording);
  still confirm no frame shows it.
- Frames every ~10 s of both videos (`ffmpeg -ss T -i out/x.mp4 -frames:v 1 f.png`, view them): no overflowing text,
  highlights on the right rows, captions readable, numbers match the tool.
- Thumbnails: view all three, pick the strongest one that is readable at phone size and honest.
- Fix every `--` line seo_pack prints (title length, keywords, chapters, tags) and re-run until clean.
- The Short must be under 3 minutes and vertical; the tutorial between 2 and 6 minutes.

## 5. Upload with the review window (never publish immediately)

Files reach YouTube like this (this workspace cannot reach Composio storage directly):
1. Push the day's files to the `media` branch of github.com/bibinxavier/fst-youtube as a fresh orphan commit
   (force-push, so old videos do not pile up): `today/<tutorial>.mp4`, `today/<short>.mp4`, `today/thumb.jpg`.
2. In COMPOSIO_REMOTE_WORKBENCH: download each file from
   `https://raw.githubusercontent.com/bibinxavier/fst-youtube/media/today/<file>` and stage it with `upload_local_file`
   (gives an `s3key`). Check the downloaded size equals the local size.
3. Upload with **YOUTUBE_MULTIPART_UPLOAD_VIDEO** (privacyStatus "private"). Do NOT use YOUTUBE_UPLOAD_VIDEO: its uploads
   ended in "Processing abandoned". Upload the tutorial first, then the Short with the tutorial's link in its description.
4. Set the go-live time with `proxy_execute("PUT", "https://www.googleapis.com/youtube/v3/videos", "youtube",
   query_params={"part": "status"}, body={"id": ID, "status": {"privacyStatus": "private", "publishAt": ISO_UTC,
   "selfDeclaredMadeForKids": False, "embeddable": True, "license": "youtube"}})`.
   Short: 13:00 Asia/Kolkata (07:30Z). Tutorial: 18:30 Asia/Kolkata (13:00Z).
5. Covers, for BOTH videos: YOUTUBE_UPDATE_THUMBNAIL with the raw GitHub URL of the chosen 16:9 cover (tutorial) and of
   `thumb_S_short_vertical.jpg` (Short). Push both covers to the media branch with the videos. If refused (channel not
   phone-verified), say so in the report and carry on; the Short still shows its cover as its opening frame.
6. After 2 minutes, YOUTUBE_LIST_CHANNEL_VIDEOS (mine=true): both videos must show their title and thumbnails.
   "Deleted video" means processing failed: re-upload once with the multipart tool, then report.

Cross-posting (Instagram Reels, Facebook Page, LinkedIn, X, Threads) runs in the evening task, only for videos that are
public on YouTube by then, so stopping a video on YouTube also stops its cross-posts. Use the Composio toolkit for each
platform with the staged file URL; captions: Instagram/Threads 1-3 lines + "link in bio", LinkedIn 3-5 lines for
researchers with the tool URL, X under 280 characters with the tool URL. Skip any platform that is not connected.

## 6. Report

Send Bibin one message (push notification) with: the two titles, the thumbnail chosen, the go-live times, each
platform caption, anything odd found on the tool page, and: "To stop or edit anything before it goes live, open
YouTube Studio > Content: set the video to Private (remove the schedule) or delete it."

Never: publish without a scheduled review window, invent numbers, use other creators' footage or words, post the same
caption twice, or change account settings.
