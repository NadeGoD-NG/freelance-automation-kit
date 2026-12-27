"""Generate two high-contrast 1280x769 Fiverr gig cover PNGs in assets/."""
import os
from PIL import Image, ImageDraw, ImageFont

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(KIT_ROOT, "assets")
SAMPLE_THUMB = os.path.join(KIT_ROOT, "demos", "shorts_output", "clip-01_thumb.jpg")
W, H = 1280, 769

FONT_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


def load_font(size):
    for fp in FONT_CANDIDATES:
        if os.path.isfile(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def vertical_gradient(width, height, top_rgb, bot_rgb):
    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img)
    for y in range(height):
        t = y / float(max(1, height - 1))
        r = int(top_rgb[0] + (bot_rgb[0] - top_rgb[0]) * t)
        g = int(top_rgb[1] + (bot_rgb[1] - top_rgb[1]) * t)
        b = int(top_rgb[2] + (bot_rgb[2] - top_rgb[2]) * t)
        draw.line([(0, y), (width, y)], fill=(r, g, b))
    return img


def draw_pill(draw, x, y, text, font, bg_rgba, fg_rgb, pad_x=22, pad_y=10, outline=None):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    rect = [x, y, x + tw + pad_x * 2, y + th + pad_y * 2]
    draw.rounded_rectangle(rect, radius=18, fill=bg_rgba, outline=outline, width=2 if outline else 0)
    draw.text((x + pad_x, y + pad_y - bbox[1]), text, font=font, fill=fg_rgb)
    return rect[2]


def draw_check_icon(draw, x, y, box_color, tick_color):
    draw.rounded_rectangle([x, y, x + 28, y + 28], radius=7, fill=box_color)
    draw.line([(x + 7, y + 15), (x + 12, y + 21), (x + 21, y + 8)], fill=tick_color, width=3)


def draw_play_triangle(draw, cx, cy, size, fill):
    pts = [(cx - size // 2, cy - size // 2), (cx - size // 2, cy + size // 2), (cx + size // 2 + 2, cy)]
    draw.polygon(pts, fill=fill)


def make_gig1_cover(out_path):
    """Deep navy/slate Python automation cover with right-side KPI terminal card."""
    bg = vertical_gradient(W, H, (10, 20, 42), (17, 36, 62)).convert("RGBA")
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)

    # Subtle accent glow circles
    od.ellipse([860, -140, 1460, 460], fill=(0, 212, 255, 36))
    od.ellipse([-180, 480, 420, 980], fill=(255, 215, 70, 24))
    bg = Image.alpha_composite(bg, overlay)
    draw = ImageDraw.Draw(bg)

    # Top pills (opaque high-contrast colors)
    f_pill = load_font(24)
    end_x = draw_pill(draw, 68, 72, "PYTHON AUTOMATION", f_pill, (0, 212, 255, 255), (8, 18, 34))
    draw_pill(draw, end_x + 16, 72, "YOUTUBE  |  INSTAGRAM  |  SHEETS", load_font(21), (26, 44, 74, 255), (255, 224, 102), outline=(255, 224, 102, 255))

    # Main headline
    f_head = load_font(62)
    head_lines = ["AUTOMATE YOUR", "SOCIAL ANALYTICS", "& REPORTS"]
    hy = 175
    for idx, line in enumerate(head_lines):
        color = (255, 215, 70) if idx == 1 else (255, 255, 255)
        draw.text((68, hy), line, font=f_head, fill=color)
        hy += 78

    # Subline & bullet checks
    f_sub = load_font(27)
    draw.text((68, 422), "Clean Python scripts delivering scheduled", font=f_sub, fill=(205, 220, 242))
    draw.text((68, 456), "Markdown, CSV & Google Sheets dashboards.", font=f_sub, fill=(205, 220, 242))

    f_chk = load_font(24)
    checks = [
        "No password sharing (.env secured)",
        "Built-in --demo mode + full docs",
        "Runs on macOS, Linux, or cloud",
    ]
    cy = 514
    for txt in checks:
        draw_check_icon(draw, 68, cy + 4, (0, 212, 255, 255), (8, 18, 34))
        draw.text((112, cy + 2), txt, font=f_chk, fill=(240, 246, 255))
        cy += 44

    # Matching AutoReel Labs pricing badge
    draw.rounded_rectangle([68, 662, 628, 722], radius=16, fill=(14, 24, 48, 245), outline=(255, 215, 70, 220), width=2)
    draw.text((98, 680), "AUTOREEL LABS  |  STARTING AT $15", font=load_font(24), fill=(255, 215, 85))

    # Right-side mock terminal / KPI report card
    cx0, cy0, cx1, cy1 = 768, 108, 1212, 684
    draw.rounded_rectangle([cx0 + 10, cy0 + 14, cx1 + 10, cy1 + 14], radius=24, fill=(0, 0, 0, 140))
    draw.rounded_rectangle([cx0, cy0, cx1, cy1], radius=24, fill=(13, 24, 44, 255), outline=(0, 212, 255, 255), width=3)

    # Window dots
    for i, col in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        draw.ellipse([cx0 + 26 + i * 24, cy0 + 24, cx0 + 42 + i * 24, cy0 + 40], fill=col)
    draw.text((cx0 + 114, cy0 + 21), "analytics_reporter.py", font=load_font(20), fill=(175, 198, 224))
    draw.line([(cx0 + 22, cy0 + 62), (cx1 - 22, cy0 + 62)], fill=(45, 72, 108, 255), width=2)

    # KPI tiles inside card
    tiles = [
        ("YOUTUBE SUBS", "+340 Subs", (0, 212, 255)),
        ("REPORT OUTPUT", "REPORT.md", (255, 215, 70)),
        ("SPREADSHEET", "metrics.csv", (92, 242, 165)),
        ("DELIVERY", "Zero Manual Work", (255, 255, 255)),
    ]
    ty = cy0 + 84
    for label, val, vcol in tiles:
        draw.rounded_rectangle([cx0 + 28, ty, cx1 - 28, ty + 88], radius=16, fill=(24, 42, 72, 255), outline=(52, 82, 122, 255), width=2)
        draw.text((cx0 + 48, ty + 14), label, font=load_font(17), fill=(160, 185, 214))
        draw.text((cx0 + 48, ty + 39), val, font=load_font(33), fill=vcol)
        ty += 104

    # Mini status footer
    draw.rounded_rectangle([cx0 + 28, cy1 - 62, cx1 - 28, cy1 - 20], radius=10, fill=(20, 74, 48, 255), outline=(52, 211, 120, 255), width=2)
    draw.ellipse([cx0 + 46, cy1 - 47, cx0 + 58, cy1 - 35], fill=(82, 245, 148))
    draw.text((cx0 + 70, cy1 - 51), "SCHEDULED SYNC COMPLETE", font=load_font(18), fill=(190, 255, 214))

    bg.convert("RGB").save(out_path, "PNG", optimize=True)
    return out_path


def make_gig2_cover(out_path, thumb_path=None):
    """Deep charcoal/emerald Shorts repurposing cover with embedded rounded phone preview."""
    bg = vertical_gradient(W, H, (14, 24, 22), (22, 42, 34)).convert("RGBA")
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.ellipse([780, -100, 1400, 560], fill=(255, 215, 70, 30))
    od.ellipse([-140, 440, 480, 960], fill=(0, 212, 255, 24))
    bg = Image.alpha_composite(bg, overlay)
    draw = ImageDraw.Draw(bg)

    # Top pills (opaque high-contrast colors)
    end_x = draw_pill(draw, 68, 72, "PODCAST TO SHORTS & REELS", load_font(22), (255, 215, 70, 255), (16, 20, 18))
    draw_pill(draw, end_x + 16, 72, "9:16  |  POP-UP CAPTIONS", load_font(21), (18, 46, 54, 255), (96, 232, 255), outline=(0, 212, 255, 255))

    # Main headline
    f_head = load_font(64)
    lines = ["TURN LONG", "VIDEOS INTO", "VIRAL SHORTS"]
    hy = 175
    for idx, line in enumerate(lines):
        col = (255, 215, 70) if idx == 2 else (255, 255, 255)
        draw.text((68, hy), line, font=f_head, fill=col)
        hy += 80

    # Subtitle & feature pills
    f_sub = load_font(27)
    draw.text((68, 424), "FFmpeg + Whisper vertical editing ready for", font=f_sub, fill=(214, 228, 220))
    draw.text((68, 458), "YouTube Shorts, Instagram Reels & TikTok.", font=f_sub, fill=(214, 228, 220))

    f_chk = load_font(24)
    feats = [
        "1080x1920 + -14 LUFS loudness",
        "Yellow active-word captions",
        "Thumbnails + suggested titles",
    ]
    fy = 514
    for txt in feats:
        draw_check_icon(draw, 68, fy + 4, (255, 215, 70, 255), (16, 20, 18))
        draw.text((112, fy + 2), txt, font=f_chk, fill=(242, 248, 244))
        fy += 44

    # Matching AutoReel Labs pricing badge
    draw.rounded_rectangle([68, 662, 628, 722], radius=16, fill=(14, 28, 24, 245), outline=(255, 215, 70, 220), width=2)
    draw.text((98, 680), "AUTOREEL LABS  |  STARTING AT $15", font=load_font(24), fill=(255, 215, 85))

    # Right-side rounded phone frame
    px0, py0, px1, py1 = 860, 56, 1200, 712
    draw.rounded_rectangle([px0 + 12, py0 + 16, px1 + 12, py1 + 16], radius=42, fill=(0, 0, 0, 130))
    draw.rounded_rectangle([px0, py0, px1, py1], radius=42, fill=(10, 12, 14, 255), outline=(255, 215, 70, 220), width=4)

    sx0, sy0, sx1, sy1 = px0 + 16, py0 + 18, px1 - 16, py1 - 18
    sw, sh = sx1 - sx0, sy1 - sy0
    mask = Image.new("L", (sw, sh), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, sw, sh], radius=28, fill=255)

    if thumb_path and os.path.isfile(thumb_path):
        im = Image.open(thumb_path).convert("RGB")
        tw, th = im.size
        target_ratio = sw / float(sh)
        cur_ratio = tw / float(max(1, th))
        if cur_ratio > target_ratio:
            nw = int(th * target_ratio)
            x0 = (tw - nw) // 2
            im = im.crop((x0, 0, x0 + nw, th))
        else:
            nh = int(tw / target_ratio)
            y0 = (th - nh) // 2
            im = im.crop((0, y0, tw, y0 + nh))
        phone_screen = im.resize((sw, sh), Image.Resampling.LANCZOS)
        bg.paste(phone_screen, (sx0, sy0), mask)
    else:
        mock = vertical_gradient(sw, sh, (28, 40, 48), (16, 22, 26))
        md = ImageDraw.Draw(mock)
        md.text((sw // 2, sh // 2 - 40), "9:16", font=load_font(64), fill=(255, 215, 70), anchor="mm")
        md.text((sw // 2, sh // 2 + 28), "POP-UP CAPTIONS", font=load_font(26), fill=(255, 255, 255), anchor="mm")
        bg.paste(mock, (sx0, sy0), mask)

    # Floating play badge on phone
    draw = ImageDraw.Draw(bg)
    bx0, by0, bx1, by1 = px0 - 54, 602, px0 + 162, 654
    draw.rounded_rectangle([bx0, by0, bx1, by1], radius=16, fill=(0, 212, 255, 255))
    draw_play_triangle(draw, bx0 + 28, (by0 + by1) // 2, 16, (8, 18, 34))
    draw.text((bx0 + 48, by0 + 14), "SAMPLE CLIP", font=load_font(21), fill=(8, 18, 34))

    bg.convert("RGB").save(out_path, "PNG", optimize=True)
    return out_path


def main():
    os.makedirs(ASSETS_DIR, exist_ok=True)
    p1 = make_gig1_cover(os.path.join(ASSETS_DIR, "gig1_automation_cover.png"))
    p2 = make_gig2_cover(os.path.join(ASSETS_DIR, "gig2_shorts_cover.png"), thumb_path=SAMPLE_THUMB)
    print("Generated:", p1)
    print("Generated:", p2)


if __name__ == "__main__":
    main()
