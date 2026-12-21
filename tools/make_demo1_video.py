"""Generate Demo 1 (demos/demo1_analytics.mp4) lip-synced spokesperson ad.

Composites 3 consistent Google Flow Omni 1.2 Flash lip-synced speaking clips
(omni_speak_a/b/c.mp4) with Veo 3.1 motion backdrops (veo_hero/sync/cta.mp4),
live semi-translucent UI overlays built from demos/analytics_output/REPORT.md
and metrics.csv, and a softly ducked 116 BPM background music bed.
"""
import csv
import os
import shutil
import subprocess
import sys
import tempfile
from typing import Dict, List, Optional, Tuple

import av
from PIL import Image, ImageDraw, ImageFont

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PATH = os.path.join(KIT_ROOT, "demos", "demo1_analytics.mp4")
METRICS_CSV = os.path.join(KIT_ROOT, "demos", "analytics_output", "metrics.csv")

# Photorealistic lip-synced human spokesperson clips (Google Flow Omni 1.2 Flash)
HUMAN_A = os.path.join(KIT_ROOT, "assets", "human_speak_a.mp4")
HUMAN_B = os.path.join(KIT_ROOT, "assets", "human_speak_b.mp4")
HUMAN_C = os.path.join(KIT_ROOT, "assets", "human_speak_c.mp4")

# Motion backdrops (Veo 3.1 Lite) + static fallbacks (Nano Banana)
VEO_HERO = os.path.join(KIT_ROOT, "assets", "veo_hero.mp4")
VEO_SYNC = os.path.join(KIT_ROOT, "assets", "veo_sync.mp4")
VEO_CTA = os.path.join(KIT_ROOT, "assets", "veo_cta.mp4")
BG_HERO_IMG = os.path.join(KIT_ROOT, "assets", "ad_bg_hero.jpg")
BG_CTA_IMG = os.path.join(KIT_ROOT, "assets", "ad_bg_cta.jpg")

W, H = 1280, 720
FPS = 24  # Exact native fps of Omni 1.2 Flash & Veo 3.1 clips for zero lip-sync drift
ACT_DUR = 8.0
OUTRO_HOLD = 1.25
TOTAL_DUR = ACT_DUR * 3.0 + OUTRO_HOLD  # 25.25s
XFADE = 0.28

# Brand palette
BG_TOP = (10, 20, 42)
BG_BOT = (17, 36, 62)
CARD_BG = (10, 19, 36)
CARD_ALT = (17, 31, 56)
CARD_BORDER = (45, 76, 114)
CYAN = (0, 212, 255)
GOLD = (255, 215, 70)
GREEN = (92, 242, 165)
WHITE = (255, 255, 255)
BODY = (228, 238, 250)
MUTED = (160, 184, 214)
DARK_INK = (8, 18, 34)

BOLD_FONTS = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
REG_FONTS = [
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]
MONO_FONTS = [
    "/System/Library/Fonts/Menlo.ttc",
    "/System/Library/Fonts/Supplemental/Courier New Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
]


def _load_font(candidates: List[str], size: int) -> ImageFont.FreeTypeFont:
    for fp in candidates:
        if os.path.isfile(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:
        raise RuntimeError("ffmpeg not found in PATH or imageio_ffmpeg") from exc


def load_csv_latest() -> Dict[str, str]:
    fallback = {
        "timestamp_utc": "2026-12-21T19:47:32Z",
        "channel_handle": "@AlexTechTalks",
        "yt_subscribers": "48250",
        "yt_total_views": "3421890",
        "yt_delta_subs": "340",
        "yt_delta_views": "50140",
        "ig_followers": "19400",
        "ig_avg_views": "8137",
        "ig_avg_reach": "6170",
        "top_video_views": "18420",
    }
    if not os.path.isfile(METRICS_CSV):
        return fallback
    with open(METRICS_CSV, "r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return fallback
    row = rows[-1]
    for k, v in fallback.items():
        if not row.get(k):
            row[k] = v
    return row


def fmt_int(val: str) -> str:
    try:
        return "{:,}".format(int(float(val)))
    except Exception:
        return str(val)


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def load_video_frames(mp4_path: str, fallback_img: Optional[str] = None) -> List[Image.Image]:
    if os.path.isfile(mp4_path):
        frames: List[Image.Image] = []
        with av.open(mp4_path) as c:
            for frame in c.decode(video=0):
                im = frame.to_image().convert("RGB")
                if im.size != (W, H):
                    im = im.resize((W, H), Image.Resampling.LANCZOS)
                frames.append(im)
        if frames:
            print("[VIDEO] Loaded {} ({} frames)".format(os.path.basename(mp4_path), len(frames)))
            return frames
    if fallback_img and os.path.isfile(fallback_img):
        return [Image.open(fallback_img).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)]
    img = Image.new("RGB", (W, H), BG_TOP)
    return [img]


def sample_frame(frames: List[Image.Image], t: float, hold_end: bool = True) -> Image.Image:
    n = len(frames)
    if n == 1:
        return frames[0]
    idx = int(round(max(0.0, t) * FPS))
    if hold_end:
        idx = min(n - 1, idx)
    else:
        idx = idx % n
    return frames[idx]


def darken_frame(im: Image.Image, alpha: int) -> Image.Image:
    if alpha <= 0:
        return im.copy()
    tint = Image.new("RGBA", im.size, (5, 10, 24, alpha))
    return Image.alpha_composite(im.convert("RGBA"), tint).convert("RGB")


def composite_glass(base_rgb: Image.Image, overlay_rgba: Image.Image) -> Image.Image:
    return Image.alpha_composite(base_rgb.convert("RGBA"), overlay_rgba).convert("RGB")


def _rounded_mask(w: int, h: int, radius: int) -> Image.Image:
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w, h], radius=radius, fill=255)
    return mask


def draw_pill(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    bg_color: Tuple[int, ...],
    fg_rgb: Tuple[int, int, int],
    pad_x: int = 16,
    pad_y: int = 7,
    outline: Optional[Tuple[int, ...]] = None,
    radius: int = 15,
) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    rect = [x, y, x + tw + pad_x * 2, y + th + pad_y * 2]
    draw.rounded_rectangle(rect, radius=radius, fill=bg_color, outline=outline, width=2 if outline else 0)
    draw.text((x + pad_x, y + pad_y - bbox[1]), text, font=font, fill=fg_rgb)
    return rect[2]


def draw_check_icon(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    size: int,
    box_color: Tuple[int, ...],
    tick_color: Tuple[int, int, int],
) -> None:
    draw.rounded_rectangle([x, y, x + size, y + size], radius=max(6, size // 4), fill=box_color)
    p1 = (x + int(size * 0.24), y + int(size * 0.54))
    p2 = (x + int(size * 0.43), y + int(size * 0.74))
    p3 = (x + int(size * 0.76), y + int(size * 0.29))
    draw.line([p1, p2, p3], fill=tick_color, width=max(3, size // 9))


def draw_header(draw: ImageDraw.ImageDraw, fonts: Dict[str, ImageFont.FreeTypeFont], left_pill: str, right_text: str) -> None:
    draw_pill(draw, 44, 28, left_pill, fonts["pill"], CYAN + (255,), DARK_INK, pad_x=16, pad_y=7)
    bbox = draw.textbbox((0, 0), right_text, font=fonts["small_b"])
    rw = bbox[2] - bbox[0]
    draw.rounded_rectangle([W - 44 - rw - 24, 28, W - 44, 60], radius=12, fill=(9, 17, 34, 195))
    draw.text((W - 44 - rw - 12, 35), right_text, font=fonts["small_b"], fill=BODY)


def draw_progress_bar(draw: ImageDraw.ImageDraw, global_t: float) -> None:
    frac = max(0.0, min(1.0, global_t / max(0.001, TOTAL_DUR)))
    draw.rectangle([0, H - 5, W, H], fill=(22, 38, 66))
    draw.rectangle([0, H - 5, int(W * frac), H], fill=CYAN)


def paste_presenter_card(
    base_rgb: Image.Image,
    char_frame: Image.Image,
    box: Tuple[int, int, int, int],
    fonts: Dict[str, ImageFont.FreeTypeFont],
    badge_text: str,
    crop_x0: int = 135,
) -> Image.Image:
    """Paste cropped lip-synced 3D presenter into a sleek glowing left portrait card."""
    px0, py0, px1, py1 = box
    pw, ph = px1 - px0, py1 - py0
    crop_w = int(round(H * (pw / float(ph))))
    x0 = max(0, min(W - crop_w, crop_x0))
    crop = char_frame.crop((x0, 0, x0 + crop_w, H)).resize((pw, ph), Image.Resampling.LANCZOS)

    mask = _rounded_mask(pw, ph, 20)
    rgba = base_rgb.convert("RGBA")
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([px0 + 7, py0 + 9, px1 + 7, py1 + 9], radius=20, fill=(2, 6, 16, 170))
    rgba = Image.alpha_composite(rgba, shadow)
    rgba.paste(crop, (px0, py0), mask)

    border_ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(border_ov)
    bd.rounded_rectangle([px0, py0, px1, py1], radius=20, outline=CYAN + (235,), width=3)
    draw_pill(bd, px0 + 18, py1 - 48, badge_text, fonts["pill_xs"], (9, 18, 36, 225), GOLD, pad_x=13, pad_y=6, outline=GOLD + (210,))
    return Image.alpha_composite(rgba, border_ov).convert("RGB")


# ---------------------------------------------------------------------------
# ACT 1 (0.0s - 8.0s): Full-screen lip-synced presenter (omni_speak_a.mp4)
#   0.0 - 3.2s: Right floating hook card ("STOP TRACKING STATS BY HAND.")
#   3.2 - 8.0s: Right floating live mini-terminal running analytics_reporter.py
# ---------------------------------------------------------------------------
def _draw_act1_hook_card(draw: ImageDraw.ImageDraw, fonts: Dict[str, ImageFont.FreeTypeFont], dx: int) -> None:
    cx0, cy0, cx1, cy1 = 682 + dx, 110, W - 44 + dx, 540
    draw.rounded_rectangle([cx0 + 8, cy0 + 10, cx1 + 8, cy1 + 10], radius=22, fill=(2, 6, 16, 160))
    draw.rounded_rectangle([cx0, cy0, cx1, cy1], radius=22, fill=(9, 18, 35, 214), outline=CYAN + (235,), width=2)

    draw_pill(draw, cx0 + 28, cy0 + 28, "PYTHON AUTOMATION", fonts["pill_sm"], CYAN + (255,), DARK_INK, pad_x=16, pad_y=7)
    draw.text((cx0 + 28, cy0 + 88), "STOP TRACKING", font=fonts["hook_h"], fill=WHITE)
    draw.text((cx0 + 28, cy0 + 144), "STATS BY HAND.", font=fonts["hook_h"], fill=GOLD)

    draw.line([(cx0 + 28, cy0 + 224), (cx1 - 28, cy0 + 224)], fill=CARD_BORDER + (220,), width=2)
    draw.text((cx0 + 28, cy0 + 244), "One custom script replaces hours of work:", font=fonts["small_b"], fill=BODY)

    bx = draw_pill(draw, cx0 + 28, cy0 + 288, "YouTube", fonts["pill_sm"], (22, 46, 78, 240), CYAN, pad_x=15, pad_y=8, outline=CYAN + (225,))
    bx = draw_pill(draw, bx + 12, cy0 + 288, "Instagram", fonts["pill_sm"], (48, 36, 20, 240), GOLD, pad_x=15, pad_y=8, outline=GOLD + (225,))
    draw_pill(draw, bx + 12, cy0 + 288, "Google Sheets", fonts["pill_sm"], (16, 48, 40, 240), GREEN, pad_x=15, pad_y=8, outline=GREEN + (225,))

    draw_check_icon(draw, cx0 + 28, cy0 + 356, 26, GREEN, DARK_INK)
    draw.text((cx0 + 66, cy0 + 358), "Runs automatically in under 1 second", font=fonts["small_b"], fill=WHITE)


def _draw_act1_terminal_card(draw: ImageDraw.ImageDraw, fonts: Dict[str, ImageFont.FreeTypeFont], lt: float) -> None:
    cx0, cy0, cx1, cy1 = 640, 92, W - 44, 594
    draw.rounded_rectangle([cx0 + 8, cy0 + 10, cx1 + 8, cy1 + 10], radius=20, fill=(2, 6, 16, 175))
    draw.rounded_rectangle([cx0, cy0, cx1, cy1], radius=20, fill=(9, 16, 30, 232), outline=CYAN + (245,), width=2)

    draw.rounded_rectangle([cx0, cy0, cx1, cy0 + 44], radius=20, fill=(18, 30, 52, 248))
    draw.rectangle([cx0, cy0 + 26, cx1, cy0 + 44], fill=(18, 30, 52, 248))
    draw.line([(cx0, cy0 + 44), (cx1, cy0 + 44)], fill=CARD_BORDER + (255,), width=1)
    for i, col in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        draw.ellipse([cx0 + 20 + i * 22, cy0 + 14, cx0 + 34 + i * 22, cy0 + 28], fill=col)
    draw.text((cx0 + 96, cy0 + 12), "analytics_reporter.py  --  DEMO", font=fonts["mono_xs"], fill=MUTED)

    cmd = "python analytics_reporter.py --demo"
    typed = cmd[:int(round(len(cmd) * max(0.0, min(1.0, lt / 1.15))))]
    px, py = cx0 + 26, cy0 + 66
    draw.text((px, py), "$ ", font=fonts["mono_sm"], fill=GREEN)
    pw = draw.textbbox((0, 0), "$ ", font=fonts["mono_sm"])[2]
    draw.text((px + pw, py), typed, font=fonts["mono_sm"], fill=WHITE)
    if lt < 1.35:
        cw = draw.textbbox((0, 0), typed, font=fonts["mono_sm"])[2]
        draw.rectangle([px + pw + cw + 3, py + 2, px + pw + cw + 14, py + 22], fill=CYAN)

    lines: List[Tuple[float, str, Tuple[int, int, int]]] = [
        (1.25, "[INFO] Mode: DEMO (zero passwords shared)", MUTED),
        (1.55, "[INFO] YouTube   -> 48,250 subs (+340)", CYAN),
        (1.85, "[INFO] Instagram -> 19,400 followers (+220)", CYAN),
        (2.15, "[INFO] Ranked top 5 uploads + recent Reels", BODY),
        (2.45, "[DONE] Wrote REPORT.md", GREEN),
        (2.70, "[DONE] Wrote metrics.csv", GREEN),
        (2.95, "[DONE] Synced Google Sheets webhook", GREEN),
        (3.25, "[OK]   Full pipeline done in 0.8s!", GOLD),
    ]
    oy = py + 44
    for appear_t, line, col in lines:
        if lt >= appear_t:
            alpha = int(255 * min(1.0, (lt - appear_t) / 0.18))
            draw.text((px, oy), line, font=fonts["mono_xs"], fill=col + (alpha,))
        oy += 36

    if lt >= 3.35:
        bx = draw_pill(draw, px, cy1 - 58, "REPORT.md", fonts["pill_xs"], (22, 46, 78, 245), CYAN, pad_x=13, pad_y=6, outline=CYAN + (255,))
        bx = draw_pill(draw, bx + 10, cy1 - 58, "metrics.csv", fonts["pill_xs"], (18, 48, 42, 245), GREEN, pad_x=13, pad_y=6, outline=GREEN + (255,))
        draw_pill(draw, bx + 10, cy1 - 58, "0.8s RUN", fonts["pill_xs"], (50, 44, 20, 245), GOLD, pad_x=13, pad_y=6, outline=GOLD + (255,))


def shift_frame_left(im: Image.Image, shift_px: int = 125) -> Image.Image:
    """Shift cinema talking-head frame gently left so face sits in left third,
    filling the right margin cleanly behind the dark glass overlay."""
    if shift_px <= 0:
        return im.copy()
    canvas = Image.new("RGB", (W, H), (8, 16, 28))
    cropped = im.crop((shift_px, 0, W, H))
    canvas.paste(cropped, (0, 0))
    # Smoothly extend rightmost edge column with subtle dark blur tint behind glass card
    edge = im.crop((W - 24, 0, W, H)).resize((shift_px, H), Image.Resampling.BILINEAR)
    canvas.paste(edge, (W - shift_px, 0))
    return canvas


def render_act1(
    human_a_frames: List[Image.Image],
    fonts: Dict[str, ImageFont.FreeTypeFont],
    t: float,
) -> Image.Image:
    base = shift_frame_left(sample_frame(human_a_frames, t, hold_end=True), shift_px=130)
    switch_t = 3.25
    fade_w = 0.35

    if t < switch_t - fade_w * 0.5:
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dx = int((1.0 - ease_out_cubic(t / 0.45)) * 32)
        _draw_act1_hook_card(ImageDraw.Draw(ov), fonts, dx)
        return composite_glass(base, ov)

    if t > switch_t + fade_w * 0.5:
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        _draw_act1_terminal_card(ImageDraw.Draw(ov), fonts, t - switch_t)
        return composite_glass(base, ov)

    alpha = max(0.0, min(1.0, (t - (switch_t - fade_w * 0.5)) / fade_w))
    ov_a = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    _draw_act1_hook_card(ImageDraw.Draw(ov_a), fonts, 0)
    ov_b = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    _draw_act1_terminal_card(ImageDraw.Draw(ov_b), fonts, max(0.0, t - switch_t))
    return Image.blend(composite_glass(base, ov_a), composite_glass(base, ov_b), alpha)


# ---------------------------------------------------------------------------
# ACT 2 (8.0s - 16.0s): Lip-synced presenter on left (omni_speak_b.mp4)
#   0.0 - 4.4s: KPI Report + Top YouTube Videos & Instagram Reels (veo_hero bg)
#   4.4 - 8.0s: CSV History + Google Sheets Sync (veo_sync bg)
# ---------------------------------------------------------------------------
def _draw_act2_dashboard_panel(draw: ImageDraw.ImageDraw, fonts: Dict[str, ImageFont.FreeTypeFont], csv_row: Dict[str, str]) -> None:
    rx0, ry0, rx1, ry1 = 424, 88, W - 44, 650

    # Top 3 KPI tiles
    tiles = [
        ("YOUTUBE SUBS", fmt_int(csv_row["yt_subscribers"]), "+{} recent".format(fmt_int(csv_row["yt_delta_subs"])), CYAN),
        ("TOTAL VIEWS", "3.42M", "+{} recent".format(fmt_int(csv_row["yt_delta_views"])), GOLD),
        ("IG FOLLOWERS", fmt_int(csv_row["ig_followers"]), "+220 | 138 posts", GREEN),
    ]
    gap = 14
    cw = (rx1 - rx0 - gap * 2) // 3
    for i, (lbl, big, sub, accent) in enumerate(tiles):
        x0 = rx0 + i * (cw + gap)
        x1 = x0 + cw
        draw.rounded_rectangle([x0, ry0, x1, ry0 + 104], radius=14, fill=CARD_BG + (232,), outline=CARD_BORDER + (245,), width=2)
        draw.rounded_rectangle([x0, ry0, x0 + 6, ry0 + 104], radius=3, fill=accent + (255,))
        draw.text((x0 + 18, ry0 + 14), lbl, font=fonts["kpi_lbl"], fill=MUTED)
        draw.text((x0 + 18, ry0 + 36), big, font=fonts["kpi_val"], fill=accent)
        draw.text((x0 + 18, ry0 + 76), sub, font=fonts["small"], fill=BODY)

    # Top Uploads + Reels unified card
    ty0 = ry0 + 120
    draw.rounded_rectangle([rx0, ty0, rx1, ry1], radius=16, fill=CARD_BG + (235,), outline=CARD_BORDER + (245,), width=2)
    draw.text((rx0 + 22, ty0 + 16), "Top YouTube Uploads & Instagram Reels", font=fonts["h2"], fill=WHITE)
    draw_pill(draw, rx1 - 160, ty0 + 14, "REPORT.md", fonts["pill_xs"], (22, 46, 78, 245), CYAN, pad_x=14, pad_y=6, outline=CYAN + (255,))

    hy = ty0 + 58
    draw.rectangle([rx0 + 12, hy - 3, rx1 - 12, hy + 26], fill=(20, 36, 62, 240))
    draw.text((rx0 + 22, hy + 2), "PLATFORM", font=fonts["tbl_hdr"], fill=MUTED)
    draw.text((rx0 + 132, hy + 2), "VIEWS", font=fonts["tbl_hdr"], fill=MUTED)
    draw.text((rx0 + 226, hy + 2), "ENGAGE", font=fonts["tbl_hdr"], fill=MUTED)
    draw.text((rx0 + 340, hy + 2), "CONTENT TITLE / CAPTION", font=fonts["tbl_hdr"], fill=MUTED)

    rows = [
        ("YT Short", "18,420", "912 likes", "Why 90% of AI Agents Fail in Production", CYAN, True),
        ("YT Short", "12,780", "640 likes", "Replaced 4 Hrs of Sheets With One Script", CYAN, False),
        ("YT Long", "5,410", "68.4% AVP", "Walkthrough: Weekly Client Reports", CYAN, False),
        ("IG Reel", "11,240", "312 saves", "3 fixes before you deploy an AI agent", GOLD, True),
        ("IG Reel", "7,860", "205 saves", "One Python script instead of 4 hrs in Sheets", GOLD, False),
    ]
    ry = hy + 34
    for idx, (plat, vw, eng, title, pcol, hi) in enumerate(rows):
        if hi:
            draw.rounded_rectangle([rx0 + 12, ry - 3, rx1 - 12, ry + 36], radius=8, fill=(18, 48, 68, 242), outline=pcol + (220,), width=1)
        elif idx % 2 == 1:
            draw.rectangle([rx0 + 12, ry - 3, rx1 - 12, ry + 36], fill=CARD_ALT + (225,))
        draw.text((rx0 + 22, ry + 6), plat, font=fonts["tbl_b"], fill=pcol)
        draw.text((rx0 + 132, ry + 6), vw, font=fonts["tbl_b"], fill=GOLD if hi else WHITE)
        draw.text((rx0 + 226, ry + 6), eng, font=fonts["tbl"], fill=GREEN if "saves" in eng else BODY)
        draw.text((rx0 + 340, ry + 6), title, font=fonts["tbl"], fill=WHITE if hi else BODY)
        ry += 48

    draw.line([(rx0 + 20, ry1 - 54), (rx1 - 20, ry1 - 54)], fill=CARD_BORDER + (235,), width=1)
    draw_check_icon(draw, rx0 + 22, ry1 - 40, 24, GOLD, DARK_INK)
    draw.text((rx0 + 56, ry1 - 39), "Auto-insight: demo_vid_01 beat avg by +83.7% -- produce 2 follow-ups.", font=fonts["small_b"], fill=GOLD)


def _draw_act2_sheets_panel(draw: ImageDraw.ImageDraw, fonts: Dict[str, ImageFont.FreeTypeFont], csv_row: Dict[str, str], lt: float) -> None:
    rx0, ry0, rx1, ry1 = 424, 88, W - 44, 650

    bx = draw_pill(draw, rx0, ry0, "AUTO-SYNC TO GOOGLE SHEETS VIA WEBHOOK", fonts["pill_sm"], (16, 52, 42, 245), GREEN, pad_x=16, pad_y=8, outline=GREEN + (255,))
    draw_pill(draw, bx + 12, ry0, "CSV + JSONL", fonts["pill_sm"], (20, 44, 76, 245), CYAN, pad_x=16, pad_y=8, outline=CYAN + (255,))

    sy0, sy1 = ry0 + 54, ry1 - 86
    draw.rounded_rectangle([rx0, sy0, rx1, sy1], radius=16, fill=CARD_BG + (235,), outline=GREEN + (255,), width=2)
    draw.rounded_rectangle([rx0, sy0, rx1, sy0 + 44], radius=16, fill=(18, 36, 48, 248))
    draw.rectangle([rx0, sy0 + 26, rx1, sy0 + 44], fill=(18, 36, 48, 248))
    draw.line([(rx0, sy0 + 44), (rx1, sy0 + 44)], fill=CARD_BORDER + (255,), width=1)
    draw.text((rx0 + 22, sy0 + 12), "Sheet1  |  Social_Metrics_History  (metrics.csv)", font=fonts["tbl_b"], fill=GREEN)

    cols = [
        (rx0 + 22, "date"),
        (rx0 + 150, "yt_subs"),
        (rx0 + 265, "delta"),
        (rx0 + 360, "ig_followers"),
        (rx0 + 505, "ig_avg_views"),
        (rx0 + 660, "top_views"),
    ]
    hy = sy0 + 60
    draw.rectangle([rx0 + 12, hy, rx1 - 12, hy + 42], fill=(22, 42, 68, 242))
    for cx, name in cols:
        draw.text((cx, hy + 11), name, font=fonts["mono_xs"], fill=CYAN)

    rows = [
        ["2026-12-19", "47,620", "+210", "19,010", "7,420", "14,310"],
        ["2026-12-20", "47,910", "+290", "19,180", "7,805", "15,980"],
        [
            csv_row["timestamp_utc"][:10],
            fmt_int(csv_row["yt_subscribers"]),
            "+" + fmt_int(csv_row["yt_delta_subs"]),
            fmt_int(csv_row["ig_followers"]),
            fmt_int(csv_row["ig_avg_views"]),
            fmt_int(csv_row["top_video_views"]),
        ],
    ]
    for r_idx, vals in enumerate(rows):
        ry = hy + 44 + r_idx * 68
        if lt < 0.08 + r_idx * 0.25:
            continue
        is_latest = (r_idx == 2)
        if is_latest:
            draw.rounded_rectangle([rx0 + 12, ry + 2, rx1 - 12, ry + 64], radius=8, fill=(20, 56, 48, 248), outline=GREEN + (255,), width=2)
        elif r_idx % 2 == 1:
            draw.rectangle([rx0 + 12, ry, rx1 - 12, ry + 66], fill=CARD_ALT + (225,))
        for c_idx, val in enumerate(vals):
            col = GREEN if (is_latest and c_idx in (2, 5)) else (WHITE if is_latest else (CYAN if c_idx == 2 else BODY))
            fnt = fonts["tbl_b"] if (is_latest or c_idx == 2) else fonts["tbl"]
            draw.text((cols[c_idx][0], ry + 21), val, font=fnt, fill=col)

    # Bottom status banner
    draw.rounded_rectangle([rx0, ry1 - 68, rx1, ry1], radius=14, fill=CARD_BG + (235,), outline=CARD_BORDER + (245,), width=2)
    draw_check_icon(draw, rx0 + 20, ry1 - 48, 28, GREEN, DARK_INK)
    draw.text((rx0 + 62, ry1 - 46), "Every scheduled run appends automatically to CSV & Google Sheets.", font=fonts["small_b"], fill=WHITE)


def render_act2(
    omni_b_frames: List[Image.Image],
    veo_hero_frames: List[Image.Image],
    veo_sync_frames: List[Image.Image],
    fonts: Dict[str, ImageFont.FreeTypeFont],
    csv_row: Dict[str, str],
    t: float,
) -> Image.Image:
    char_frame = sample_frame(omni_b_frames, t, hold_end=True)
    switch_t = 4.35
    fade_w = 0.35

    def make_sub(is_sheets: bool) -> Image.Image:
        bg_frames = veo_sync_frames if is_sheets else veo_hero_frames
        bg = darken_frame(sample_frame(bg_frames, t, hold_end=False), 38)
        with_char = paste_presenter_card(
            bg, char_frame, (44, 88, 398, 650), fonts,
            "LIVE WALKTHROUGH" if not is_sheets else "SHEETS SYNC",
            crop_x0=285,
        )
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        if not is_sheets:
            draw_header(d, fonts, "LIVE KPI DASHBOARD  |  REPORT.md", "Channel: {}  |  DEMO".format(csv_row["channel_handle"]))
            _draw_act2_dashboard_panel(d, fonts, csv_row)
        else:
            draw_header(d, fonts, "CSV HISTORY + GOOGLE SHEETS", "metrics.csv  ->  Auto-Sync")
            _draw_act2_sheets_panel(d, fonts, csv_row, max(0.0, t - switch_t))
        return composite_glass(with_char, ov)

    if t < switch_t - fade_w * 0.5:
        return make_sub(False)
    if t > switch_t + fade_w * 0.5:
        return make_sub(True)
    alpha = max(0.0, min(1.0, (t - (switch_t - fade_w * 0.5)) / fade_w))
    return Image.blend(make_sub(False), make_sub(True), alpha)


# ---------------------------------------------------------------------------
# ACT 3 (16.0s - 25.25s): Lip-synced presenter on left (omni_speak_c.mp4)
#   over moving veo_cta.mp4 grid + bold Trust & CTA offer card on right
# ---------------------------------------------------------------------------
def render_act3(
    omni_c_frames: List[Image.Image],
    veo_cta_frames: List[Image.Image],
    fonts: Dict[str, ImageFont.FreeTypeFont],
    t: float,
) -> Image.Image:
    bg = darken_frame(sample_frame(veo_cta_frames, t, hold_end=False), 32)
    char_frame = sample_frame(omni_c_frames, t, hold_end=True)
    with_char = paste_presenter_card(
        bg, char_frame, (44, 96, 444, 648), fonts, "BUILT FOR CREATORS & TEAMS", crop_x0=320
    )

    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov)
    draw_header(draw, fonts, "READY FOR YOUR WORKFLOW", "Delivered in 2-3 Days")

    cx0, cy0, cx1, cy1 = 472, 96, W - 44, 648
    draw.rounded_rectangle([cx0 + 8, cy0 + 10, cx1 + 8, cy1 + 10], radius=24, fill=(2, 6, 16, 170))
    draw.rounded_rectangle([cx0, cy0, cx1, cy1], radius=24, fill=(10, 19, 36, 232), outline=CYAN + (245,), width=3)

    draw.text((cx0 + 38, cy0 + 40), "AUTOMATE YOUR", font=fonts["cta_h"], fill=WHITE)
    draw.text((cx0 + 38, cy0 + 100), "SOCIAL ANALYTICS", font=fonts["cta_h"], fill=GOLD)
    draw.text((cx0 + 38, cy0 + 172), "YouTube  |  Instagram  |  CSV  |  Google Sheets", font=fonts["h2"], fill=CYAN)

    points = [
        "Zero password sharing (.env API keys only)",
        "Clean, documented Python code on your schedule",
        "Built-in --demo mode + full setup walkthrough",
    ]
    py = cy0 + 240
    for idx, ptxt in enumerate(points):
        prog = ease_out_cubic((t - (0.08 + idx * 0.25)) / 0.38)
        offset_x = int((1.0 - prog) * 24)
        draw_check_icon(draw, cx0 + 38 + offset_x, py + 2, 28, GREEN, DARK_INK)
        draw.text((cx0 + 80 + offset_x, py + 3), ptxt, font=fonts["cta_pt"], fill=WHITE)
        py += 56

    # CTA button (subtle bright border highlight after t > 4.2s when he says "Message me...")
    cta_txt = "MESSAGE ME YOUR PLATFORMS TO START"
    bc = draw.textbbox((0, 0), cta_txt, font=fonts["cta_btn"])
    tw, th = bc[2] - bc[0], bc[3] - bc[1]
    pad_x, pad_y = 32, 16
    bx0 = cx0 + 38
    by0 = cy1 - 92
    outline_col = WHITE + (255,) if t >= 4.2 else None
    draw.rounded_rectangle(
        [bx0, by0, bx0 + tw + pad_x * 2, by0 + th + pad_y * 2],
        radius=20, fill=GOLD + (255,), outline=outline_col, width=3 if outline_col else 0
    )
    draw.text((bx0 + pad_x, by0 + pad_y - bc[1]), cta_txt, font=fonts["cta_btn"], fill=DARK_INK)

    return composite_glass(with_char, ov)


def build_audio_mix(ffmpeg: str, tmp_dir: str) -> str:
    """Stitch native Omni 1.2 Flash lip-synced speech from Clips A/B/C + ducked 116 BPM bed."""
    audio_out = os.path.join(tmp_dir, "ad_audio.m4a")
    music_wav = os.path.join(tmp_dir, "ad_music.wav")

    tools_dir = os.path.dirname(os.path.abspath(__file__))
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    from make_ad_music import compose_ad_music
    compose_ad_music(TOTAL_DUR, music_wav, bpm=116.0)
    print("[MUSIC] Generated upbeat 116 BPM ad bed ({:.2f}s)".format(TOTAL_DUR))

    # All 3 human clips have pure clean dry studio podcast mic audio (zero built-in music),
    # so our warm 116 BPM bed runs smoothly and consistently underneath all 3 acts!
    filter_complex = (
        "[0:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:8.0,asetpts=PTS-STARTPTS,"
        "afade=t=in:st=0:d=0.04,afade=t=out:st=7.92:d=0.08[s0];"
        "[1:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:8.0,asetpts=PTS-STARTPTS,"
        "afade=t=in:st=0:d=0.04,afade=t=out:st=7.92:d=0.08[s1];"
        "[2:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:8.0,asetpts=PTS-STARTPTS,"
        "afade=t=in:st=0:d=0.04,afade=t=out:st=7.92:d=0.08[s2];"
        "[s0][s1][s2]concat=n=3:v=0:a=1,apad,atrim=0:{dur:.3f},"
        "highpass=f=70,"
        "equalizer=f=145:width_type=o:width=1.2:g=2.2,"
        "equalizer=f=3200:width_type=o:width=1.5:g=1.4,"
        "acompressor=threshold=-18dB:ratio=2.6:attack=12:release=160:makeup=1.8,"
        "asplit=2[vo_sc][vo_mix];"
        "[3:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{dur:.3f},"
        "volume='if(gte(t,23.6),0.36,0.26)':eval=frame[mus_env];"
        "[mus_env][vo_sc]sidechaincompress=threshold=0.03:ratio=4.2:attack=35:release=280:makeup=1.0[mus_duck];"
        "[vo_mix][mus_duck]amix=inputs=2:normalize=0:dropout_transition=0,"
        "loudnorm=I=-14:TP=-1.0:LRA=9[aout]"
    ).format(dur=TOTAL_DUR)

    cmd = [
        ffmpeg, "-y",
        "-i", HUMAN_A,
        "-i", HUMAN_B,
        "-i", HUMAN_C,
        "-i", music_wav,
        "-filter_complex", filter_complex,
        "-map", "[aout]",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        audio_out,
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0:
        raise RuntimeError("Audio mix failed:\n{}".format(res.stderr.decode("utf-8", errors="replace")[-2000:]))
    print("[AUDIO] Mixed native lip-synced Omni speech + sidechain-ducked 116 BPM bed ({:.2f}s)".format(TOTAL_DUR))
    return audio_out


def main() -> None:
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    ffmpeg = find_ffmpeg()
    csv_row = load_csv_latest()

    fonts = {
        "pill": _load_font(BOLD_FONTS, 16),
        "pill_sm": _load_font(BOLD_FONTS, 14),
        "pill_xs": _load_font(BOLD_FONTS, 13),
        "hook_h": _load_font(BOLD_FONTS, 48),
        "h1": _load_font(BOLD_FONTS, 34),
        "h2": _load_font(BOLD_FONTS, 22),
        "kpi_lbl": _load_font(BOLD_FONTS, 12),
        "kpi_val": _load_font(BOLD_FONTS, 30),
        "tbl_hdr": _load_font(BOLD_FONTS, 13),
        "tbl": _load_font(REG_FONTS, 16),
        "tbl_b": _load_font(BOLD_FONTS, 16),
        "small": _load_font(REG_FONTS, 15),
        "small_b": _load_font(BOLD_FONTS, 15),
        "mono_sm": _load_font(MONO_FONTS, 18),
        "mono_xs": _load_font(MONO_FONTS, 14),
        "cta_h": _load_font(BOLD_FONTS, 48),
        "cta_pt": _load_font(BOLD_FONTS, 21),
        "cta_btn": _load_font(BOLD_FONTS, 19),
    }

    omni_a = load_video_frames(HUMAN_A, BG_HERO_IMG)
    omni_b = load_video_frames(HUMAN_B, BG_HERO_IMG)
    omni_c = load_video_frames(HUMAN_C, BG_CTA_IMG)
    veo_hero = load_video_frames(VEO_HERO, BG_HERO_IMG)
    veo_sync = load_video_frames(VEO_SYNC, BG_HERO_IMG)
    veo_cta = load_video_frames(VEO_CTA, BG_CTA_IMG)

    total_frames = int(round(TOTAL_DUR * FPS))
    print("[PLAN] 3 lip-synced acts (8s + 8s + 9.25s) = {:.2f}s @ {} fps ({} frames)".format(
        TOTAL_DUR, FPS, total_frames
    ))

    with tempfile.TemporaryDirectory() as tmp_dir:
        audio_path = build_audio_mix(ffmpeg, tmp_dir)
        err_log = os.path.join(tmp_dir, "ffmpeg_err.log")

        cmd = [
            ffmpeg, "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", "{}x{}".format(W, H),
            "-pix_fmt", "rgb24",
            "-r", str(FPS),
            "-i", "-",
            "-i", audio_path,
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-crf", "19",
            "-preset", "medium",
            "-movflags", "+faststart",
            "-c:a", "copy",
            "-shortest",
            OUT_PATH,
        ]

        with open(err_log, "wb") as ef:
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=ef)
            assert proc.stdin is not None
            try:
                for f_idx in range(total_frames):
                    gt = f_idx / float(FPS)
                    if gt < ACT_DUR:
                        rem = ACT_DUR - gt
                        img_cur = render_act1(omni_a, fonts, gt)
                        if rem < XFADE:
                            img_nxt = render_act2(omni_b, veo_hero, veo_sync, fonts, csv_row, 0.0)
                            frame = Image.blend(img_cur, img_nxt, max(0.0, min(1.0, 1.0 - rem / XFADE)))
                        else:
                            frame = img_cur
                    elif gt < ACT_DUR * 2.0:
                        lt = gt - ACT_DUR
                        rem = ACT_DUR - lt
                        img_cur = render_act2(omni_b, veo_hero, veo_sync, fonts, csv_row, lt)
                        if rem < XFADE:
                            img_nxt = render_act3(omni_c, veo_cta, fonts, 0.0)
                            frame = Image.blend(img_cur, img_nxt, max(0.0, min(1.0, 1.0 - rem / XFADE)))
                        else:
                            frame = img_cur
                    else:
                        lt = gt - ACT_DUR * 2.0
                        frame = render_act3(omni_c, veo_cta, fonts, lt)

                    draw_progress_bar(ImageDraw.Draw(frame), gt)
                    proc.stdin.write(frame.tobytes())
            finally:
                proc.stdin.close()
                ret = proc.wait()

            if ret != 0:
                with open(err_log, "r", encoding="utf-8", errors="replace") as rf:
                    raise RuntimeError("ffmpeg failed ({}):\n{}".format(ret, rf.read()[-2000:]))

    size_mb = os.path.getsize(OUT_PATH) / (1024.0 * 1024.0)
    print("[DONE] Wrote {} ({:.2f} MB, {:.2f}s)".format(OUT_PATH, size_mb, TOTAL_DUR))


if __name__ == "__main__":
    main()
