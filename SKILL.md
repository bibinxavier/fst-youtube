---
name: fst-youtube-channel
description: Runs the FreeStatisticalTools YouTube channel each day - researches a topic, writes and renders one narrated tutorial and one Short with live screen recordings of freestatisticaltools.com, SEO metadata and thumbnails, then uploads them to YouTube on a scheduled go-live time (review window) and cross-posts public videos to Instagram, Facebook, LinkedIn, X and Threads. Use for the daily video run or any FST YouTube production task.
---

# FreeStatisticalTools daily video run

Goal: every day, one tutorial (2-4 min, 16:9) and one Short (35-60 s, 9:16) that teach one tool on
freestatisticaltools.com and send viewers to it. Bibin reviews the queue during a window before anything goes public.

Pipeline code is in `pipeline/` next to this file. Copy it to a working folder and run `bash pipeline/setup.sh` first
(installs the free Kokoro voice, Playwright; about 1 minute).

## 1. Pick today's topic (content calendar)

`pipeline/plan/content_plan.json` holds the calendar; `pipeline/plan/published.json` logs what is done.
- Today's slot comes from `weekly` by weekday (IST): Mon/Wed/Fri/Sun `standard` (one tool), Tue `process` (PROCESS macro
  series), Thu `sem` (alternate `plssem` and `cbsem` episodes, the one used less recently first), Sat `deep` (a
  comprehensive tutorial).
- Topic = the first item in that slot's list whose `key` (or tool `name` for standard) is not in published.json.
  When a series or the deep list is finished, use `standard` for that day.
- Standard slot only: Search Console may promote one of the next ten tools with clearly more impressions; its top
  queries become the title keyword, first description line and tags.
- Short format: rotate `short_formats` (rule, mistake, read, apa, when). The Short is cut from today's topic and links
  to today's tutorial.
- After a successful upload, append {date, slot, key, tutorial id, short id} to published.json and push to main.

## 2. Research (15 minutes, no more)

- Open the tool page in a browser (or read it): note the exact button and dropdown labels, which example data loads, and
  the real output numbers with the example data. Every number in a video must come from the tool's own output.
- YouTube search for the main phrase (Composio YouTube search or web search): look at the titles and thumbnails of the
  top 5 results. Plan a title and thumbnail that are clearer and more specific than all of them. Do not copy anyone.
- If the page shows something wrong or inconsistent, note it for Bibin in the run summary; do not put it in the video.

## 3. Write the two scripts

SEM, PROCESS and bibliometrics tools load their examples with "Load example data", "Try it with sample data" (`?sample=1`) or
"Try it with demo data"; open the page first and use the exact labels you see.

Copy `pipeline/scripts/tutorial_independent_t_test.json` and `short_independent_t_test.json` as templates.
Scene types: title, bullets, stats, table, chart, quote, cta, screen. Every scene has `say` (narration lines).
`screen` scenes record the live tool: steps are click (button text), select (label + value), scroll, highlight
(text, optional `parent`), wait; step k starts on narration line k (+1 if there is an extra lead-in line).

Every tutorial follows this structure (one chapter each, in this order):
1. **Hook (0:00-0:15)** - the viewer's real problem in their words ("Your supervisor asked for ... and SPSS costs ..."),
   and what they will be able to do by the end. No "in this video", no greeting.
2. **What it is and why it is used** - the question the test answers, one concrete research example from a thesis or
   paper, and when to choose it over its closest alternative.
3. **Assumptions** - each assumption in plain words, how to check it (name the free tool on the site that checks it,
   e.g. Shapiro-Wilk, Levene, Mardia), and what to do if it fails (the alternative test, linked by name).
4. **Do it free on freestatisticaltools.com (live demonstration)** - a `screen` scene: load data, set every option,
   run. Say explicitly, once per video: free, runs in your browser, no login or sign-up, data never leaves your device.
5. **Interpretation** - a `screen` scene highlighting each output in turn and saying what it means, which number to
   report, effect size and its benchmarks, and the APA-style sentence the tool writes (copy button). Add one common
   mistake students make with this output.
6. **CTA** - the exact tool URL on screen, "free, browser-based, no login", and for thesis help the analysis service.

Value rule: a viewer must be able to run, interpret and report the analysis from this video alone. Use the tool's real
example data and real numbers; explain why each step matters, not only which button to press.

Series episodes (PROCESS, PLS-SEM, CB-SEM): same structure, focused on the episode's `focus`. Open with where this
episode fits in the series ("Part 5 of the PLS-SEM series"), end by naming the next part. Title pattern:
"<series item title> | Free, No Login". Add each episode to a YouTube playlist per series (YOUTUBE playlist tools;
create "PROCESS Macro Models", "PLS-SEM Step by Step", "CB-SEM Step by Step", "Complete Tutorials" once if missing).

Deep dives (Saturday): 12-20 minutes covering every item in `focus`, one chapter per step, several `screen` scenes
(one per stage of the analysis) with explanation scenes between them. Recap screen at the end with the thresholds
used (e.g. loadings >= 0.70, AVE >= 0.50, HTMT < 0.85). Allow 45 minutes of rendering.

Shorts: one valuable takeaway (a rule, a mistake, how to read one number, the APA line), 35-60 s, hook in the first
line, a live demo moment, CTA "free, no login, freestatisticaltools dot com".

Narration: plain spoken English, short sentences, numbers written as words, "freestatisticaltools dot com".
Vary openings and wording from previous days.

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
LinkedIn: post ONLY as the company Page(s) listed in pipeline/plan/social.json (author urn:li:organization:<id>),
NEVER as Bibin's personal profile (no urn:li:person author, ever). Post the YouTube link with the caption (LinkedIn
shows a playable preview). If social.json lists no LinkedIn Page, skip LinkedIn.
Facebook: post to the Page in social.json, never to a personal timeline.
Methods that work (tested 2026-12-19):
- Instagram Reel: INSTAGRAM_POST_IG_USER_MEDIA {ig_user_id: "29819696430994037", media_type: "REELS",
  video_url: raw GitHub media URL of the mp4, cover_url: raw URL of the cover jpg, caption (write # as %23),
  share_to_feed: true}, then INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH {creation_id, max_wait_seconds: 160}
  (video processing takes 45-75 s; one workbench cell per video because of the 180 s limit).
- Facebook Page video: FACEBOOK_CREATE_VIDEO_POST {page_id, file_url: raw GitHub mp4 URL, title, description,
  published: true}. Vertical Shorts appear as Facebook Reels; longer videos take a few minutes to appear.

## 6. Report

Send Bibin one message (push notification) with: the two titles, the thumbnail chosen, the go-live times, each
platform caption, anything odd found on the tool page, and: "To stop or edit anything before it goes live, open
YouTube Studio > Content: set the video to Private (remove the schedule) or delete it."

Never: publish without a scheduled review window, invent numbers, use other creators' footage or words, post the same
caption twice, or change account settings.
