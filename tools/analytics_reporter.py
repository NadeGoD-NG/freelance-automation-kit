"""Client-ready YouTube & Instagram analytics reporter.

Supports:
  --demo : Generates realistic sample metrics for @AlexTechTalks with zero API keys.
  --live : Reads .env credentials for YouTube Data API v3, Meta Graph API v21.0,
           and optional Google Sheets webhook push.

Writes REPORT.md, metrics.csv, and metrics_history.jsonl into --out-dir.
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
import requests

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_COLUMNS = [
    "timestamp_utc",
    "mode",
    "channel_handle",
    "yt_subscribers",
    "yt_total_views",
    "yt_video_count",
    "yt_delta_subs",
    "yt_delta_views",
    "ig_followers",
    "ig_media_count",
    "ig_avg_reach",
    "ig_avg_views",
    "top_video_id",
    "top_video_views",
]


def load_env_file(env_path):
    """Load simple KEY=VALUE lines from .env without overriding existing environment variables."""
    if not os.path.isfile(env_path):
        return
    with open(env_path, encoding="utf-8-sig") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k:
                os.environ.setdefault(k, v)


def parse_iso_duration_seconds(iso_str):
    """Convert ISO-8601 duration (e.g. PT1M25S) into integer seconds."""
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso_str or "")
    if not m:
        return 0
    h, mn, s = (int(x or 0) for x in m.groups())
    return h * 3600 + mn * 60 + s


def build_demo_snapshot(now_utc):
    """Return realistic 7-day sample metrics for @AlexTechTalks (no API keys required)."""
    return {
        "timestamp_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": "demo",
        "youtube": {
            "handle": "@AlexTechTalks",
            "subscribers": 48250,
            "total_views": 3421890,
            "video_count": 214,
            "watch_hours_7d": 1284.5,
            "avg_view_pct_7d": 68.4,
            "recent_videos": [
                {
                    "id": "demo_vid_01",
                    "title": "Why 90% of AI Agents Fail in Production (3 Fixes)",
                    "published_at": (now_utc - dt.timedelta(days=1)).strftime("%Y-%m-%d"),
                    "duration_s": 58,
                    "views": 18420,
                    "likes": 912,
                    "comments": 74,
                },
                {
                    "id": "demo_vid_02",
                    "title": "I Replaced 4 Hours of Spreadsheet Work With One Script",
                    "published_at": (now_utc - dt.timedelta(days=2)).strftime("%Y-%m-%d"),
                    "duration_s": 44,
                    "views": 12780,
                    "likes": 640,
                    "comments": 51,
                },
                {
                    "id": "demo_vid_03",
                    "title": "The Hidden API Limit Nobody Warns Beginners About",
                    "published_at": (now_utc - dt.timedelta(days=3)).strftime("%Y-%m-%d"),
                    "duration_s": 37,
                    "views": 9340,
                    "likes": 418,
                    "comments": 33,
                },
                {
                    "id": "demo_vid_04",
                    "title": "Full Walkthrough: Automating Weekly Client Reports",
                    "published_at": (now_utc - dt.timedelta(days=5)).strftime("%Y-%m-%d"),
                    "duration_s": 612,
                    "views": 5410,
                    "likes": 286,
                    "comments": 42,
                },
                {
                    "id": "demo_vid_05",
                    "title": "Stop Doing Manual Podcast Clipping (Use This Flow)",
                    "published_at": (now_utc - dt.timedelta(days=6)).strftime("%Y-%m-%d"),
                    "duration_s": 52,
                    "views": 4190,
                    "likes": 195,
                    "comments": 19,
                },
            ],
        },
        "instagram": {
            "username": "alextechtalks",
            "followers": 19400,
            "media_count": 138,
            "recent_reels": [
                {
                    "id": "ig_demo_01",
                    "timestamp": (now_utc - dt.timedelta(days=1)).strftime("%Y-%m-%d"),
                    "views": 11240,
                    "reach": 8410,
                    "likes": 530,
                    "comments": 29,
                    "shares": 148,
                    "saves": 312,
                    "caption": "3 fixes before you deploy an AI agent",
                },
                {
                    "id": "ig_demo_02",
                    "timestamp": (now_utc - dt.timedelta(days=3)).strftime("%Y-%m-%d"),
                    "views": 7860,
                    "reach": 5920,
                    "likes": 344,
                    "comments": 18,
                    "shares": 91,
                    "saves": 205,
                    "caption": "One Python script instead of 4 hours in Sheets",
                },
                {
                    "id": "ig_demo_03",
                    "timestamp": (now_utc - dt.timedelta(days=5)).strftime("%Y-%m-%d"),
                    "views": 5310,
                    "reach": 4180,
                    "likes": 219,
                    "comments": 11,
                    "shares": 44,
                    "saves": 127,
                    "caption": "API rate limits explained in 35 seconds",
                },
            ],
        },
        "prior_baseline": {
            "yt_subscribers": 47910,
            "yt_total_views": 3371750,
            "ig_followers": 19180,
        },
    }


def fetch_youtube_live():
    """Fetch YouTube Data API v3 channel stats and recent uploads."""
    api_key = (os.environ.get("YOUTUBE_API_KEY") or "").strip()
    channel_id = (os.environ.get("YOUTUBE_CHANNEL_ID") or "").strip()
    if not (api_key and channel_id):
        return {"error": "Set YOUTUBE_API_KEY and YOUTUBE_CHANNEL_ID in .env for YouTube live metrics."}

    ch_r = requests.get(
        "https://www.googleapis.com/youtube/v3/channels",
        params={"part": "snippet,contentDetails,statistics", "id": channel_id, "key": api_key},
        timeout=15,
    )
    if not ch_r.ok:
        return {"error": f"YouTube channels API HTTP {ch_r.status_code}"}
    items = ch_r.json().get("items") or []
    if not items:
        return {"error": f"No YouTube channel found for id {channel_id}"}
    item = items[0]
    snippet = item.get("snippet") or {}
    stats = item.get("statistics") or {}
    uploads_pl = (item.get("contentDetails") or {}).get("relatedPlaylists", {}).get("uploads")

    recent_videos = []
    if uploads_pl:
        pl_r = requests.get(
            "https://www.googleapis.com/youtube/v3/playlistItems",
            params={"part": "contentDetails", "playlistId": uploads_pl, "maxResults": 10, "key": api_key},
            timeout=15,
        )
        if pl_r.ok:
            vid_ids = [it["contentDetails"]["videoId"] for it in pl_r.json().get("items", [])]
            if vid_ids:
                vr = requests.get(
                    "https://www.googleapis.com/youtube/v3/videos",
                    params={"part": "snippet,contentDetails,statistics", "id": ",".join(vid_ids), "key": api_key},
                    timeout=15,
                )
                if vr.ok:
                    for v in vr.json().get("items", []):
                        sn = v.get("snippet") or {}
                        st = v.get("statistics") or {}
                        recent_videos.append({
                            "id": v["id"],
                            "title": sn.get("title", ""),
                            "published_at": (sn.get("publishedAt") or "")[:10],
                            "duration_s": parse_iso_duration_seconds((v.get("contentDetails") or {}).get("duration")),
                            "views": int(st.get("viewCount") or 0),
                            "likes": int(st.get("likeCount") or 0),
                            "comments": int(st.get("commentCount") or 0),
                        })

    handle = snippet.get("customUrl") or snippet.get("title") or channel_id
    return {
        "handle": handle,
        "subscribers": int(stats.get("subscriberCount") or 0),
        "total_views": int(stats.get("viewCount") or 0),
        "video_count": int(stats.get("videoCount") or 0),
        "watch_hours_7d": None,
        "avg_view_pct_7d": None,
        "recent_videos": recent_videos,
    }


def fetch_instagram_live():
    """Fetch Instagram Creator/Business metrics via Meta Graph API v21.0."""
    token = (os.environ.get("IG_GRAPH_ACCESS_TOKEN") or "").strip()
    ig_user_id = (os.environ.get("IG_USER_ID") or "").strip()
    if not (token and ig_user_id):
        return {"error": "Set IG_GRAPH_ACCESS_TOKEN and IG_USER_ID in .env for Instagram live metrics."}

    if token.startswith("EAA"):
        base = "https://graph.facebook.com/v21.0"
        node = ig_user_id
    else:
        base = "https://graph.instagram.com/v21.0"
        node = "me"

    me_r = requests.get(
        f"{base}/{node}",
        params={"fields": "id,username,followers_count,media_count", "access_token": token},
        timeout=15,
    )
    if not me_r.ok:
        return {"error": f"Instagram Graph API HTTP {me_r.status_code}"}
    me = me_r.json()

    media_r = requests.get(
        f"{base}/{node}/media",
        params={"fields": "id,caption,timestamp,like_count,comments_count", "limit": 8, "access_token": token},
        timeout=15,
    )
    media_items = media_r.json().get("data", []) if media_r.ok else []
    reels = []
    for m in media_items:
        mid = m.get("id")
        ins = {}
        if mid:
            ir = requests.get(
                f"{base}/{mid}/insights",
                params={"metric": "views,reach,saved,shares", "access_token": token},
                timeout=15,
            )
            if not ir.ok:
                ir = requests.get(
                    f"{base}/{mid}/insights",
                    params={"metric": "reach,saved,shares", "access_token": token},
                    timeout=15,
                )
            if ir.ok:
                for row in ir.json().get("data", []):
                    vals = row.get("values") or [{}]
                    ins[row.get("name")] = int(vals[0].get("value") or 0)
        caption = (m.get("caption") or "").splitlines()
        reels.append({
            "id": mid,
            "timestamp": (m.get("timestamp") or "")[:10],
            "views": ins.get("views", 0),
            "reach": ins.get("reach", 0),
            "likes": int(m.get("like_count") or 0),
            "comments": int(m.get("comments_count") or 0),
            "shares": ins.get("shares", 0),
            "saves": ins.get("saved", 0),
            "caption": caption[0][:60] if caption else "",
        })

    return {
        "username": me.get("username", ""),
        "followers": int(me.get("followers_count") or 0),
        "media_count": int(me.get("media_count") or 0),
        "recent_reels": reels,
    }


def load_previous_snapshot(jsonl_path):
    """Read last JSON object from metrics_history.jsonl, if present."""
    if not os.path.isfile(jsonl_path):
        return None
    last = None
    with open(jsonl_path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                last = line
    if not last:
        return None
    try:
        return json.loads(last)
    except Exception:
        return None


def compute_deltas(snapshot, prev):
    """Compute subscriber, view, and follower deltas against previous run or demo baseline."""
    yt = snapshot.get("youtube") or {}
    ig = snapshot.get("instagram") or {}
    if prev and "youtube" in prev and "error" not in prev["youtube"] and "error" not in yt:
        ds = int(yt.get("subscribers") or 0) - int(prev["youtube"].get("subscribers") or 0)
        dv = int(yt.get("total_views") or 0) - int(prev["youtube"].get("total_views") or 0)
    elif snapshot.get("prior_baseline") and "error" not in yt:
        pb = snapshot["prior_baseline"]
        ds = int(yt.get("subscribers") or 0) - int(pb.get("yt_subscribers") or 0)
        dv = int(yt.get("total_views") or 0) - int(pb.get("yt_total_views") or 0)
    else:
        ds, dv = 0, 0

    if prev and "instagram" in prev and "error" not in prev["instagram"] and "error" not in ig:
        df = int(ig.get("followers") or 0) - int(prev["instagram"].get("followers") or 0)
    elif snapshot.get("prior_baseline") and "error" not in ig:
        df = int(ig.get("followers") or 0) - int(snapshot["prior_baseline"].get("ig_followers") or 0)
    else:
        df = 0
    return {"yt_subs": ds, "yt_views": dv, "ig_followers": df}


def build_recommendations(snapshot):
    """Generate concise data-driven insights and next-step actions."""
    recs = []
    yt = snapshot.get("youtube") or {}
    ig = snapshot.get("instagram") or {}
    vids = yt.get("recent_videos") or []
    if vids:
        ordered = sorted(vids, key=lambda v: v.get("views", 0), reverse=True)
        top = ordered[0]
        avg_views = sum(v.get("views", 0) for v in vids) / max(1, len(vids))
        recs.append(
            f"Top recent YouTube upload **{top['id']}** hit `{top['views']:,}` views vs `{avg_views:,.0f}` avg — produce 2 follow-up angles on the same topic."
        )
        shorts = [v for v in vids if v.get("duration_s", 0) <= 65]
        longs = [v for v in vids if v.get("duration_s", 0) >= 180]
        if shorts and longs:
            recs.append(
                f"Link your top `{len(shorts)}` recent Short(s) to long-form video **{longs[0]['id']}** via Related Video to convert short-form reach into watch hours."
            )
    reels = ig.get("recent_reels") or []
    if reels:
        best_reel = max(reels, key=lambda r: r.get("saves", 0) + r.get("shares", 0))
        recs.append(
            f"Highest-intent Instagram Reel **{best_reel['id']}** generated `{best_reel.get('saves', 0)}` saves and `{best_reel.get('shares', 0)}` shares — pin or reshare to Stories with a link sticker."
        )
    if not recs:
        recs.append("Connect live YouTube and Instagram credentials in `.env` to unlock automated topic recommendations.")
    return recs


def write_report_md(path, snapshot, deltas, recs):
    """Write executive Markdown report."""
    yt = snapshot.get("youtube") or {}
    ig = snapshot.get("instagram") or {}
    mode_label = "DEMO DATA" if snapshot.get("mode") == "demo" else "LIVE"
    lines = [
        f"# Social Media Performance Report ({mode_label})",
        "",
        f"**Generated:** `{snapshot['timestamp_utc']}`",
        "",
        "## Executive Summary",
        "",
    ]
    if "error" in yt:
        lines.append(f"- **YouTube:** {yt['error']}")
    else:
        lines.append(
            f"- **YouTube ({yt.get('handle', 'N/A')}):** `{yt['subscribers']:,}` subscribers (`{deltas['yt_subs']:+d}`) | "
            f"`{yt['total_views']:,}` total views (`{deltas['yt_views']:+d}`) | `{yt['video_count']}` videos"
        )
        if yt.get("watch_hours_7d") is not None:
            lines.append(
                f"- **7-Day Watch Quality:** `{yt['watch_hours_7d']:,.1f}h` watch time | `{yt.get('avg_view_pct_7d', 0)}%` average view percentage"
            )
    if "error" in ig:
        lines.append(f"- **Instagram:** {ig['error']}")
    else:
        reels = ig.get("recent_reels") or []
        avg_reach = int(round(sum(r.get("reach", 0) for r in reels) / len(reels))) if reels else 0
        avg_views = int(round(sum(r.get("views", 0) for r in reels) / len(reels))) if reels else 0
        lines.append(
            f"- **Instagram (@{ig.get('username', 'N/A')}):** `{ig['followers']:,}` followers (`{deltas['ig_followers']:+d}`) | "
            f"`{ig['media_count']}` posts | avg recent Reel `{avg_views:,}` views / `{avg_reach:,}` reach"
        )

    vids = yt.get("recent_videos") or []
    if vids:
        lines.extend([
            "",
            "## Top 5 Recent YouTube Uploads",
            "",
            "| Date | Video ID | Length | Views | Likes | Comments | Title |",
            "|---|---|---:|---:|---:|---:|---|",
        ])
        for v in sorted(vids, key=lambda x: x.get("views", 0), reverse=True)[:5]:
            title_clean = v.get("title", "").replace("|", "/")
            lines.append(
                f"| {v.get('published_at', '')} | `{v['id']}` | {v.get('duration_s', 0)}s | "
                f"{v.get('views', 0):,} | {v.get('likes', 0):,} | {v.get('comments', 0):,} | {title_clean} |"
            )

    reels = ig.get("recent_reels") or []
    if reels:
        lines.extend([
            "",
            "## Recent Instagram Reels",
            "",
            "| Date | Reel ID | Views | Reach | Likes | Shares | Saves | Caption |",
            "|---|---|---:|---:|---:|---:|---:|---|",
        ])
        for r in reels[:5]:
            cap_clean = r.get("caption", "").replace("|", "/")
            lines.append(
                f"| {r.get('timestamp', '')} | `{r['id']}` | {r.get('views', 0):,} | {r.get('reach', 0):,} | "
                f"{r.get('likes', 0):,} | {r.get('shares', 0):,} | {r.get('saves', 0):,} | {cap_clean} |"
            )

    lines.extend(["", "## Insights & Action Recommendations", ""])
    for i, rec in enumerate(recs, 1):
        lines.append(f"{i}. {rec}")
    lines.append("")

    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def append_csv(path, snapshot, deltas):
    """Append a flat spreadsheet-ready summary row to metrics.csv."""
    yt = snapshot.get("youtube") or {}
    ig = snapshot.get("instagram") or {}
    vids = yt.get("recent_videos") or []
    top_v = max(vids, key=lambda x: x.get("views", 0)) if vids else {}
    reels = ig.get("recent_reels") or []
    avg_reach = int(round(sum(r.get("reach", 0) for r in reels) / len(reels))) if reels else 0
    avg_views = int(round(sum(r.get("views", 0) for r in reels) / len(reels))) if reels else 0

    row = {
        "timestamp_utc": snapshot["timestamp_utc"],
        "mode": snapshot["mode"],
        "channel_handle": yt.get("handle", "") if "error" not in yt else "",
        "yt_subscribers": yt.get("subscribers", 0) if "error" not in yt else 0,
        "yt_total_views": yt.get("total_views", 0) if "error" not in yt else 0,
        "yt_video_count": yt.get("video_count", 0) if "error" not in yt else 0,
        "yt_delta_subs": deltas["yt_subs"],
        "yt_delta_views": deltas["yt_views"],
        "ig_followers": ig.get("followers", 0) if "error" not in ig else 0,
        "ig_media_count": ig.get("media_count", 0) if "error" not in ig else 0,
        "ig_avg_reach": avg_reach,
        "ig_avg_views": avg_views,
        "top_video_id": top_v.get("id", ""),
        "top_video_views": top_v.get("views", 0),
    }
    exists = os.path.isfile(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        if not exists:
            writer.writeheader()
        writer.writerow(row)
    return row


def push_sheets_webhook(row):
    """Optionally POST the flat summary row to a Google Sheets Apps Script webhook."""
    webhook = (os.environ.get("GOOGLE_SHEETS_WEBHOOK_URL") or "").strip()
    if not webhook:
        return False
    try:
        res = requests.post(webhook, json=row, timeout=15)
        print(f"Google Sheets webhook status: HTTP {res.status_code}")
        return res.ok
    except Exception as e:
        print(f"Google Sheets webhook failed: {e}")
        return False


def main():
    ap = argparse.ArgumentParser(description="Generate YouTube & Instagram analytics reports (Markdown, CSV, JSONL).")
    mode_group = ap.add_mutually_exclusive_group(required=True)
    mode_group.add_argument("--demo", action="store_true", help="Use realistic sample data (@AlexTechTalks) with no API keys.")
    mode_group.add_argument("--live", action="store_true", help="Pull live metrics using credentials in .env.")
    ap.add_argument("--out-dir", default="demos/analytics_output", help="Output folder (default: demos/analytics_output).")
    args = ap.parse_args()

    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    now_utc = dt.datetime.now(dt.timezone.utc)

    if args.demo:
        snapshot = build_demo_snapshot(now_utc)
    else:
        load_env_file(os.path.join(KIT_ROOT, ".env"))
        snapshot = {
            "timestamp_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "mode": "live",
            "youtube": fetch_youtube_live(),
            "instagram": fetch_instagram_live(),
        }

    jsonl_path = os.path.join(out_dir, "metrics_history.jsonl")
    csv_path = os.path.join(out_dir, "metrics.csv")
    md_path = os.path.join(out_dir, "REPORT.md")

    prev = load_previous_snapshot(jsonl_path)
    deltas = compute_deltas(snapshot, prev)
    recs = build_recommendations(snapshot)

    record = dict(snapshot)
    record["deltas"] = deltas
    record["recommendations"] = recs
    with open(jsonl_path, "a", encoding="utf-8") as jf:
        jf.write(json.dumps(record, ensure_ascii=False) + "\n")

    row = append_csv(csv_path, snapshot, deltas)
    write_report_md(md_path, snapshot, deltas, recs)
    if args.live:
        push_sheets_webhook(row)

    print(f"Wrote {md_path}")
    print(f"Updated {csv_path}")
    print(f"Appended {jsonl_path}")


if __name__ == "__main__":
    main()
