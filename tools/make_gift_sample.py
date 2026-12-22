"""One-command free gift-sample Short + outreach email generator.

Wraps tools/client_clipper.py to cut 1 crisp 28s captioned 9:16 Short from a
prospect's long YouTube video and write a personalized 3-line email draft.

Example:
  python tools/make_gift_sample.py \
    --url "https://www.youtube.com/watch?v=VIDEO_ID" \
    --name "Sarah" \
    --handle "@SarahBuilds" \
    --topic "bootstrapping SaaS"
"""
import argparse
import os
import re
import subprocess
import sys

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLIPPER = os.path.join(KIT_ROOT, "tools", "client_clipper.py")


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lstrip("@")).strip("_").lower()
    return s or "prospect"


def main() -> None:
    ap = argparse.ArgumentParser(description="Cut 1 free 28s gift Short + outreach email draft.")
    ap.add_argument("--url", required=True, help="Prospect YouTube video URL")
    ap.add_argument("--name", required=True, help="Creator first name or channel name")
    ap.add_argument("--handle", required=True, help="Creator @handle for final-3s CTA pill")
    ap.add_argument("--topic", required=True, help="Short phrase describing the video topic")
    ap.add_argument("--banner", default="", help="Optional short top context banner text")
    ap.add_argument("--max-seconds", type=int, default=600, help="Download cap in seconds (default 600s for speed)")
    ap.add_argument("--mode", choices=["fit", "fill"], default="fit", help="9:16 framing mode")
    args = ap.parse_args()

    slug = slugify(args.handle or args.name)
    out_dir = os.path.join(KIT_ROOT, "outreach", "samples", slug)
    os.makedirs(out_dir, exist_ok=True)

    cmd = [
        sys.executable, CLIPPER,
        "--url", args.url,
        "--out-dir", out_dir,
        "--clips", "1",
        "--length", "28",
        "--client-name", args.handle,
        "--layout", args.mode,
        "--max-seconds", str(args.max_seconds),
    ]
    if args.banner:
        cmd.extend(["--top-banner", args.banner])

    print("[GIFT] Cutting 1 sample Short into {} ...".format(out_dir))
    subprocess.run(cmd, check=True)

    mp4_path = os.path.join(out_dir, "clip-01.mp4")
    email_path = os.path.join(out_dir, "EMAIL_DRAFT.txt")
    email_body = (
        "Subject: Made a free 28s Short from your latest video\n\n"
        "Hi {name},\n\n"
        "Enjoyed your recent video on {topic} -- I noticed you aren't cutting your long episodes "
        "into vertical Shorts consistently yet, so I made one quick 28s captioned clip you're free "
        "to post anywhere (no strings attached): [PASTE_GOOGLE_DRIVE_LINK_TO_clip-01.mp4]\n\n"
        "If you ever want 20-30 of these delivered every month on autopilot, just reply and I'll "
        "send simple pricing. Either way, keep up the great videos!\n\n"
        "Best,\n"
        "Yash | AutoReel Labs\n"
        "https://nadegod-ng.github.io/freelance-automation-kit/\n"
    ).format(name=args.name, topic=args.topic)

    with open(email_path, "w", encoding="utf-8") as f:
        f.write(email_body)

    print("\n[DONE] Gift sample ready:")
    print("  Video : {}".format(mp4_path))
    print("  Email : {}".format(email_path))
    print("\nNext: upload clip-01.mp4 to Google Drive (Anyone with link -> Viewer), paste link into EMAIL_DRAFT.txt, and send!")


if __name__ == "__main__":
    main()
