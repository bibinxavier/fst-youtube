# Video articles: one blog article per daily video pair

Each day's tutorial becomes one article on https://freestatisticaltools.com/blog with the tutorial at the top and that
day's Short inside it. Articles start with the video of 2026-12-27. Earlier videos are a backlog: leave them alone
unless Bibin asks for them.

How it goes live: this repo holds finished articles in `blog/<key>.json`, listed in `blog/index.json`. The WordPress
plugin "FST Video Articles" (source in `blog/plugin/`) checks hourly, waits until the tutorial is public on YouTube,
creates a scheduled post, and WordPress publishes it after the review time set in Tools > Video Articles. No WordPress
password is used or needed. This repo is public: never put private details in it.

## Steps
1. In `pipeline/plan/published.json` find entries dated 2026-12-27 or later with no article in `blog/index.json`
   (match `video_id`). Take the oldest one. If there is none, stop quietly.
2. Read its two scripts in `pipeline/scripts/` (`tutorial_*`, `short_*`). They hold the narration, options and numbers.
3. Open the tool page with Playwright, load the same example data, run the same options, and copy the full output.
   Every number in the article must come from that output. If it differs from the script, use the page and note it.
4. Read the existing blog post on the same topic (public API: /blog/wp-json/wp/v2/posts?search=...). The new article must
   answer a different search: a hands-on walkthrough of one real analysis ("how to run X online", "X example with
   output", "PROCESS Model 4 example"), not a second general guide. Link to the existing guide in the first section.
5. Write `blog/src/<key>.html` and `blog/src/<key>.meta.json`; key = `<date>-<topic>`. Copy the structure and CSS
   classes of `2026-12-27-exploratory-factor-analysis`, but vary headings, order and wording so articles do not look
   mass-produced. 1,000-2,500 words (deep dives up to 3,500). Must have: tool box, direct answer in the first
   paragraph, tutorial video, key takeaways, the example, assumptions, numbered steps with exact button labels, real
   output tables, interpretation, APA paragraph, the Short where it helps, what to do next, mistakes, 3-5 FAQs, CTA.
6. Links: 3-8 tool pages, 2-4 related blog posts, and https://freestatisticaltools.com/get-your-data-analysed/ once.
   Use descriptive anchor text and only URLs that exist. Never link to /site-patch/.
7. SEO fields: seo_title up to 60 characters, meta_desc 130-158, natural `keyword`, category = an existing blog category
   slug, 3-5 tags, video_date = go-live time in UTC. No invented citations, reviews, credentials or statistics.
8. Run `python3 blog/build_article.py <key>`. Fix every FAIL, reread the article once against the tool output, then run
   it with `--add`. Commit only `blog/` files to main and push (pull --rebase first).
