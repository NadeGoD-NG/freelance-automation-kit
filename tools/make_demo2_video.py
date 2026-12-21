"""Generate 16:9 Fiverr Gig 2 Showcase Video (demos/demo2_shorts_showcase.mp4).

Places the real 9:16 sample Short (demos/shorts_output/clip-01.mp4) inside a
sleek rounded smartphone frame on the right side of a 1280x720 16:9 canvas
over the moving Veo cyan/gold backdrop, with crisp animated feature highlights
on the left so Fiverr's horizontal video player has zero black sidebars.
"""
import os
import shutil
import subprocess
import tempfile
from typing import Dict, List, Optional, Tuple

import av
from PIL import Image, ImageDraw, ImageFont

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLIP_MP4 = os.path.join(KIT_ROOT, "demos", "shorts_output", "clip-01.mp4")
VEO_HERO = os.path.join(KIT_ROOT, "assets", "veo_hero.mp4")
BG_FALLBACK = os.path.join(KIT_ROOT, "assets", "ad_bg_hero.jpg")
OUT_PATH = os.path.join(KIT_ROOT, "demos", "demo2_shorts_showcase.mp4")

W, H = 1280, 720
CYAN = (0, 212, 255)
GOLD = (255, 215, 70)
GREEN = (92, 242, 165)
WHITE = (255, 255, 255)
BODY = (228, 238, 250)
MUTED = (160, 184, 214)
DARK_INK = (8, 18, 34)
CARD_BG = (10, 19, 36)
CARD_BORDER = (45, 76, 114)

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
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def draw_pill(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    bg_color: Tuple[int, ...],
    fg_rgb: Tuple[int, int, int],
    pad_x: int = 18,
    pad_y: int = 8,
    outline: Optional[Tuple[int, ...]] = None,
    radius: int = 16,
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


def _rounded_mask(w: int, h: int, radius: int) -> Image.Image:
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w, h], radius=radius, fill=255)
    return mask


def load_backdrop_frames() -> Tuple[List[Image.Image], float]:
    if os.path.isfile(VEO_HERO):
        frames: List[Image.Image] = []
        fps = 24.0
        with av.open(VEO_HERO) as c:
            vs = c.streams.video[0]
            if vs.average_rate:
                fps = float(vs.average_rate)
            tint = Image.new("RGBA", (W, H), (6, 12, 26, 52))
            for frame in c.decode(video=0):
                im = frame.to_image().convert("RGB")
                if im.size != (W, H):
                    im = im.resize((W, H), Image.Resampling.LANCZOS)
                im = Image.alpha_composite(im.convert("RGBA"), tint).convert("RGB")
                frames.append(im)
        if frames:
            print("[BG] Loaded veo_hero.mp4 ({} frames @ {:.1f} fps)".format(len(frames), fps))
            return frames, fps
    if os.path.isfile(BG_FALLBACK):
        im = Image.open(BG_FALLBACK).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
        return [im], 24.0
    return [Image.new("RGB", (W, H), (10, 20, 42))], 24.0


def main() -> None:
    if not os.path.isfile(CLIP_MP4):
        raise FileNotFoundError("Sample Short missing: {}".format(CLIP_MP4))

    ffmpeg = find_ffmpeg()
    bg_frames, bg_fps = load_backdrop_frames()

    fonts = {
        "pill": _load_font(BOLD_FONTS, 17),
        "pill_sm": _load_font(BOLD_FONTS, 14),
        "h1": _load_font(BOLD_FONTS, 50),
        "sub": _load_font(REG_FONTS, 21),
        "chk": _load_font(BOLD_FONTS, 21),
        "price_lbl": _load_font(BOLD_FONTS, 13),
        "price_val": _load_font(BOLD_FONTS, 22),
        "small": _load_font(REG_FONTS, 14),
    }

    # Phone frame geometry on right side (9:16 exact aspect inside 1280x720)
    # Inner screen: 342 x 608 (exact 9:16), outer bezel adds 12px padding
    scr_w, scr_h = 342, 608
    scr_x = 858
    scr_y = (H - scr_h) // 2  # 56
    bez = 12
    phone_mask = _rounded_mask(scr_w, scr_h, 24)

    with av.open(CLIP_MP4) as clip_c:
        vs = clip_c.streams.video[0]
        clip_fps = float(vs.average_rate) if vs.average_rate else 30.0
        clip_dur = float(clip_c.duration) / float(av.time_base) if clip_c.duration else 28.0
        print("[CLIP] {} | {}x{} @ {:.2f} fps | {:.2f}s".format(
            os.path.basename(CLIP_MP4), vs.width, vs.height, clip_fps, clip_dur
        ))

        with tempfile.TemporaryDirectory() as tmp_dir:
            err_log = os.path.join(tmp_dir, "ffmpeg_err.log")
            cmd = [
                ffmpeg, "-y",
                "-f", "rawvideo",
                "-vcodec", "rawvideo",
                "-s", "{}x{}".format(W, H),
                "-pix_fmt", "rgb24",
                "-r", "{:.3f}".format(clip_fps),
                "-i", "-",
                "-i", CLIP_MP4,
                "-map", "0:v:0",
                "-map", "1:a:0",
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                "-crf", "20",
                "-preset", "medium",
                "-movflags", "+faststart",
                "-c:a", "aac", "-b:a", "160k", "-ar", "44100",
                "-shortest",
                OUT_PATH,
            ]

            with open(err_log, "wb") as ef:
                proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=ef)
                assert proc.stdin is not None
                f_idx = 0
                n_bg = len(bg_frames)
                bg_cycle = max(1, 2 * (n_bg - 1)) if n_bg > 1 else 1
                try:
                    for frame in clip_c.decode(video=0):
                        t = f_idx / clip_fps
                        # Ping-pong Veo backdrop frame
                        if n_bg == 1:
                            bg = bg_frames[0].copy()
                        else:
                            pos = int(t * bg_fps) % bg_cycle
                            b_idx = pos if pos < n_bg else (bg_cycle - pos)
                            bg = bg_frames[b_idx].copy()

                        # Resize sample Short frame into phone screen
                        short_im = frame.to_image().convert("RGB").resize((scr_w, scr_h), Image.Resampling.LANCZOS)

                        # Build left glass overlay + phone bezel shadow
                        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                        draw = ImageDraw.Draw(ov)

                        # Top badges
                        bx = draw_pill(draw, 54, 46, "LIVE SAMPLE OUTPUT", fonts["pill"], GOLD + (255,), DARK_INK, pad_x=18, pad_y=8)
                        draw_pill(draw, bx + 12, 46, "9:16 SHORTS & REELS", fonts["pill_sm"], (18, 44, 74, 240), CYAN, pad_x=16, pad_y=9, outline=CYAN + (245,))

                        # Main headline
                        draw.text((54, 114), "TURN LONG VIDEOS", font=fonts["h1"], fill=WHITE)
                        draw.text((54, 174), "INTO CAPTIONED", font=fonts["h1"], fill=GOLD)
                        draw.text((54, 234), "SHORTS & REELS", font=fonts["h1"], fill=CYAN)

                        draw.text((54, 304), "Real clip cut automatically from a full YouTube talk:", font=fonts["sub"], fill=BODY)

                        # Animated feature checklist (cycles highlight across the 28s clip)
                        feats = [
                            ("Active 3-word yellow pop-up captions", 0.3),
                            ("1080x1920 H.264 + -14 LUFS audio loudness", 0.8),
                            ("Peak-moment AI scoring + custom @handle CTA", 1.3),
                            ("Thumbnails + titles + transcripts included", 1.8),
                        ]
                        active_idx = int(t / 4.5) % len(feats)
                        fy = 356
                        for i, (ftxt, start_t) in enumerate(feats):
                            prog = ease_out_cubic((t - start_t) / 0.45)
                            dx = int((1.0 - prog) * 24)
                            is_hi = (i == active_idx) and (t >= 2.2)
                            box_col = GOLD if is_hi else GREEN
                            if is_hi:
                                draw.rounded_rectangle([46, fy - 6, 760, fy + 34], radius=10, fill=(18, 42, 68, 210), outline=GOLD + (200,), width=1)
                            draw_check_icon(draw, 56 + dx, fy + 1, 26, box_col, DARK_INK)
                            draw.text((96 + dx, fy + 1), ftxt, font=fonts["chk"], fill=GOLD if is_hi else WHITE)
                            fy += 46

                        # Bottom package bar
                        pkgs = [
                            ("STARTER", "3 Clips - $25", CYAN),
                            ("STANDARD", "10 Clips - $75", GOLD),
                            ("MONTHLY", "30 Clips - $220", GREEN),
                        ]
                        px = 54
                        py0, py1 = 562, 636
                        pw = 224
                        for plbl, pval, pcol in pkgs:
                            draw.rounded_rectangle([px, py0, px + pw, py1], radius=14, fill=CARD_BG + (232,), outline=pcol + (220,), width=2)
                            draw.text((px + 18, py0 + 12), plbl, font=fonts["price_lbl"], fill=MUTED)
                            draw.text((px + 18, py0 + 34), pval, font=fonts["price_val"], fill=pcol)
                            px += pw + 16

                        draw.text((54, 658), "Sample source: Sonia Shenoy (CC-BY)  |  Actual pipeline output playing on right ->", font=fonts["small"], fill=MUTED)

                        # Phone outer bezel & shadow
                        bx0, by0 = scr_x - bez, scr_y - bez
                        bx1, by1 = scr_x + scr_w + bez, scr_y + scr_h + bez
                        draw.rounded_rectangle([bx0 + 10, by0 + 12, bx1 + 10, by1 + 12], radius=34, fill=(2, 6, 16, 180))
                        draw.rounded_rectangle([bx0, by0, bx1, by1], radius=34, fill=(14, 22, 38, 250), outline=CYAN + (245,), width=3)

                        # Composite overlay onto Veo backdrop, then paste live Short screen inside rounded phone
                        composed = Image.alpha_composite(bg.convert("RGBA"), ov)
                        composed.paste(short_im, (scr_x, scr_y), phone_mask)

                        # Subtle progress bar
                        out_rgb = composed.convert("RGB")
                        pdraw = ImageDraw.Draw(out_rgb)
                        frac = max(0.0, min(1.0, t / max(0.001, clip_dur)))
                        pdraw.rectangle([0, H - 5, W, H], fill=(22, 38, 66))
                        pdraw.rectangle([0, H - 5, int(W * frac), H], fill=GOLD)

                        proc.stdin.write(out_rgb.tobytes())
                        f_idx += 1
                finally:
                    proc.stdin.close()
                    ret = proc.wait()

                if ret != 0:
                    with open(err_log, "r", encoding="utf-8", errors="replace") as rf:
                        raise RuntimeError("ffmpeg failed ({}):\n{}".format(ret, rf.read()[-2000:]))

    size_mb = os.path.getsize(OUT_PATH) / (1024.0 * 1024.0)
    print("[DONE] Wrote {} ({:.2f} MB, {} frames)".format(OUT_PATH, size_mb, f_idx))


if __name__ == "__main__":
    main()
