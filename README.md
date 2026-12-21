# Freelance Automation & Shorts Repurposing Kit

A clean, secret-free Python toolkit for turning long-form client-owned videos into captioned vertical Shorts/Reels and generating automated YouTube + Instagram analytics reports.

## Contents

- **`tools/client_clipper.py`** — Downloads a video URL (or reads a local MP4/MKV), transcribes English speech with word timestamps (`faster-whisper`), scores high-retention moments using audio energy spikes + speech density + hook keywords, and exports `1080x1920` vertical MP4 clips with animated 3-word pop-up captions, optional top hook banner, final-3s CTA pill, peak-frame thumbnail JPG, and JSON metadata manifest.
- **`tools/analytics_reporter.py`** — Collects YouTube Data API v3 and Meta Instagram Graph API v21.0 metrics (plus optional Google Sheets webhook push) and outputs an executive Markdown report (`REPORT.md`), spreadsheet-ready CSV (`metrics.csv`), and structured snapshot log (`metrics_history.jsonl`). Supports zero-key `--demo` mode for previews.
- **`tools/make_gift_sample.py`** — One-command helper to generate 1 free 28-second captioned sample Short + a personalized outreach email draft inside `outreach/samples/<slug>/`.
- **`tools/make_gig_covers.py`**, **`tools/make_demo1_video.py`**, **`tools/make_demo2_video.py`**, **`tools/make_ad_music.py`** — Asset & 16:9 demo showcase generators for Fiverr/Upwork listings.
- **`docs/index.html`** — Ready-to-publish 1-page portfolio site for free GitHub Pages (Settings → Pages → Deploy from branch `main` / `/docs`).
- **`outreach/prospects_template.csv`** & **`outreach/READY_TO_SEND_EMAILS.md`** — Qualified mid-sized creator prospects and pre-written gift-first outreach emails.

## Requirements

- Python 3.9+
- `ffmpeg` on `PATH` (or inside the active virtualenv's `bin/` directory)
- Node.js (optional, recommended by `yt-dlp` for YouTube URLs)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Quickstart

### 1. Client Shorts Clipper (`tools/client_clipper.py`)

From a local video file:

```bash
python tools/client_clipper.py \
  --file /path/to/client_podcast.mp4 \
  --client-name "@ClientHandle" \
  --top-banner "THE BIGGEST MISTAKE FOUNDERS MAKE" \
  --clips 3 \
  --length 30 \
  --layout fit \
  --out-dir demos/shorts_output
```

From a video URL (downloads up to `--max-seconds` for fast turnaround):

```bash
python tools/client_clipper.py \
  --url "https://www.youtube.com/watch?v=VIDEO_ID" \
  --client-name "@ClientHandle" \
  --clips 3 \
  --length 30 \
  --max-seconds 600 \
  --out-dir demos/shorts_output
```

Outputs per clip inside `--out-dir`:
- `clip-01.mp4` (`1080x1920`, H.264/AAC, normalized to `-14 LUFS`, `+faststart`)
- `clip-01_thumb.jpg` (frame captured at 45% of clip duration)
- `clip-01.json` (suggested title, transcript, score, duration, thumbnail path)

### 2. YouTube & Instagram Analytics Reporter (`tools/analytics_reporter.py`)

Demo mode (no API keys required):

```bash
python tools/analytics_reporter.py --demo --out-dir demos/analytics_output
```

Live mode (copy `.env.example` to `.env` and fill in your credentials):

```bash
cp .env.example .env
python tools/analytics_reporter.py --live --out-dir demos/analytics_output
```

Outputs inside `--out-dir`:
- `REPORT.md` — Executive summary with deltas, top 5 recent videos, Instagram overview, and automated recommendations.
- `metrics.csv` — Flat row appended per run for Excel or Google Sheets.
- `metrics_history.jsonl` — Machine-readable snapshot history.

## Security Notes

- Never commit `.env` or API tokens (excluded by `.gitignore`).
- Only clip content that you or your client own or have explicit permission to repurpose.
