# fst-youtube

Automated video pipeline for the Free Statistical Tools Tutorials YouTube channel, promoting
[freestatisticaltools.com](https://freestatisticaltools.com).

- `SKILL.md`: the daily run (topic, research, scripts, render, SEO, thumbnails, upload with a review window, cross-posts)
- `pipeline/`: renderer (free Kokoro voice), live screen recorder, thumbnail maker, SEO checks, content plan
- `pipeline/vendor/`: title, SEO and humanizer tools from [youtube-agent-skill](https://github.com/pedrambuilds/youtube-agent-skill) (MIT)
- `videos/`: finished files are attached to GitHub releases so the platforms can fetch them

Setup: `bash pipeline/setup.sh`
