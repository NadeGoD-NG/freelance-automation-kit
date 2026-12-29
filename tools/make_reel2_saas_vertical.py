"""Build watermark-free 9:16 Reel #2: Blender 3D SaaS Launch Trailer (8.0s).

Combines:
- 0.00-5.00s: Native 1080x1920 AutoReel Labs dark-studio vertical frame
  showcasing demos/template2_saas_showcase_16x9.mp4 (full uncropped 16:9
  3D MacBook Pro + titanium iPhone 16 Pro sweep) + bold hook headline +
  3 crisp vector-checkmark pills.
- 5.00-8.00s: Native 1080x1920 Blender 3D AutoReel Labs brand bumper
  (demos/autoreel_bumper_9x16.mp4) with booming sonic signature.

Exports:
- demos/reel2_saas_3d_9x16.mp4        (1080x1920 master, -14 LUFS)
- docs/assets/reel2_saas_3d_web.mp4   (720x1280 lightweight <3MB web/IG API copy)
- docs/assets/reel2_saas_poster.jpg   (1080x1920 IG Reel #2 cover frame)
"""
import os
import shutil
import subprocess
import tempfile
from typing import Tuple

import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_SAAS = os.path.join(KIT_ROOT, "demos", "template2_saas_showcase_16x9.mp4")
SRC_BUMPER = os.path.join(KIT_ROOT, "demos", "autoreel_bumper_9x16.mp4")

OUT_MASTER = os.path.join(KIT_ROOT, "demos", "reel2_saas_3d_9x16.mp4")
OUT_WEB = os.path.join(KIT_ROOT, "docs", "assets", "reel2_saas_3d_web.mp4")
OUT_POSTER = os.path.join(KIT_ROOT, "docs", "assets", "reel2_saas_poster.jpg")

W, H = 1080, 1920
FPS = 24
SR = 48000

NAVY_TOP = (10, 20, 42)
NAVY_BOT = (17, 36, 62)
CYAN = (0, 212, 255)
GOLD = (255, 215, 70)
GREEN = (92, 242, 165)
WHITE = (255, 255, 255)
BODY = (219, 231, 245)
DARK_INK = (8, 18, 34)


def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    cands = (
        ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Helvetica.ttc"]
        if bold
        else ["/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Helvetica.ttc"]
    )
    for fp in cands:
        if os.path.isfile(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def draw_centered_text(
    draw: ImageDraw.ImageDraw, text: str, y: int, font: ImageFont.FreeTypeFont, fill: Tuple[int, int, int, int]
) -> None:
    tw = draw.textlength(text, font=font)
    draw.text(((W - tw) / 2.0, y), text, font=font, fill=fill)


def build_base_canvas() -> Image.Image:
    """Pre-render crisp vertical navy/cyan/gold studio frame with hook + vector pills."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    ny = yy / float(H)
    nx = xx / float(W)

    r = NAVY_TOP[0] + (NAVY_BOT[0] - NAVY_TOP[0]) * ny
    g = NAVY_TOP[1] + (NAVY_BOT[1] - NAVY_TOP[1]) * ny
    b = NAVY_TOP[2] + (NAVY_BOT[2] - NAVY_TOP[2]) * ny

    # Cyan glow top-right
    d1 = np.sqrt((nx - 0.84) ** 2 + ((ny - 0.16) * 1.45) ** 2)
    g1 = np.clip(1.0 - d1 / 0.68, 0.0, 1.0) ** 2.2
    r += g1 * 10.0
    g += g1 * 78.0
    b += g1 * 110.0

    # Gold glow bottom-left
    d2 = np.sqrt((nx - 0.16) ** 2 + ((ny - 0.82) * 1.45) ** 2)
    g2 = np.clip(1.0 - d2 / 0.66, 0.0, 1.0) ** 2.3
    r += g2 * 82.0
    g += g2 * 64.0
    b += g2 * 16.0

    arr = np.stack([np.clip(r, 0, 255), np.clip(g, 0, 255), np.clip(b, 0, 255)], axis=2).astype(np.uint8)
    canvas = Image.fromarray(arr).convert("RGBA")

    # Faint studio grid lines
    grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    for gx in range(0, W, 90):
        gd.line([(gx, 0), (gx, H)], fill=(0, 212, 255, 11), width=1)
    for gy in range(0, H, 90):
        gd.line([(0, gy), (W, gy)], fill=(0, 212, 255, 11), width=1)
    canvas = Image.alpha_composite(canvas, grid)

    f_pill = load_font(34, True)
    f_h1 = load_font(74, True)
    f_h2 = load_font(68, True)
    f_sub = load_font(36, False)
    f_feat = load_font(34, True)
    f_foot = load_font(30, True)

    ui = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ud = ImageDraw.Draw(ui)

    # Top glowing cyan pill: 100% BLENDER 3D
    ptxt = "100% BLENDER 3D"
    ptw = ud.textlength(ptxt, font=f_pill)
    pw, ph = int(round(ptw + 84)), 68
    px0, py0 = (W - pw) // 2, 165
    ud.rounded_rectangle(
        [px0, py0, px0 + pw, py0 + ph],
        radius=ph // 2,
        fill=(0, 212, 255, 38),
        outline=(*CYAN, 235),
        width=3,
    )
    bbox = ud.textbbox((0, 0), ptxt, font=f_pill)
    th = bbox[3] - bbox[1]
    ud.text(((W - ptw) / 2.0, py0 + (ph - th) / 2.0 - bbox[1]), ptxt, font=f_pill, fill=(*CYAN, 255))

    # Bold hook headline
    draw_centered_text(ud, "STOP USING BORING", 275, f_h1, (*WHITE, 255))
    draw_centered_text(ud, "SCREEN RECORDINGS.", 365, f_h2, (*GOLD, 255))
    draw_centered_text(ud, "Apple-Keynote 3D SaaS Launch Trailers", 468, f_sub, (*BODY, 255))

    # Cinema video outer glowing border (inner slot = 1024x576 at x=28, y=580)
    ud.rounded_rectangle(
        [20, 572, W - 20, 580 + 576 + 8],
        radius=28,
        fill=(6, 13, 27, 255),
        outline=(*CYAN, 225),
        width=4,
    )

    # 3 crisp vector-checkmark pills below video
    pills = [
        ("Drop In Your Real UI (PNG or MP4)", 1280),
        ("48h Delivery  •  Zero Studio Shoots", 1384),
        ('DM "SAAS" for Custom Pricing', 1488),
    ]
    for label, cy_f in pills:
        tw = ud.textlength(label, font=f_feat)
        br = 17
        gap = 18
        inner_w = br * 2 + gap + tw
        p_w = int(round(inner_w + 68))
        p_h = 74
        x0, y0 = (W - p_w) // 2, cy_f - p_h // 2
        ud.rounded_rectangle(
            [x0, y0, x0 + p_w, y0 + p_h],
            radius=p_h // 2,
            fill=(16, 32, 58, 228),
            outline=(45, 76, 114, 235),
            width=3,
        )
        bx, by = x0 + 34 + br, cy_f
        ud.ellipse([bx - br, by - br, bx + br, by + br], fill=(*GREEN, 255))
        ud.line(
            [(bx - 8, by + 1), (bx - 2, by + 7), (bx + 9, by - 6)],
            fill=(*DARK_INK, 255),
            width=5,
            joint="curve",
        )
        tb = ud.textbbox((0, 0), label, font=f_feat)
        t_h = tb[3] - tb[1]
        ud.text((bx + br + gap, cy_f - t_h / 2.0 - tb[1]), label, font=f_feat, fill=(*WHITE, 255))

    # Minimal subtle bottom brand mark
    draw_centered_text(ud, "AUTOREEL LABS   •   ZERO WATERMARKS", 1748, f_foot, (*GOLD, 235))

    return Image.alpha_composite(canvas, ui).convert("RGB")


def make_rounded_mask(w: int, h: int, r: int) -> Image.Image:
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=255)
    return mask


def main() -> None:
    ff = find_ffmpeg()
    os.makedirs(os.path.dirname(OUT_MASTER), exist_ok=True)
    os.makedirs(os.path.dirname(OUT_WEB), exist_ok=True)

    base = build_base_canvas()
    vid_w, vid_h = 1024, 576
    vx, vy = (W - vid_w) // 2, 580
    mask = make_rounded_mask(vid_w, vid_h, 22)

    with tempfile.TemporaryDirectory(prefix="reel2_") as tmp:
        seg1_v = os.path.join(tmp, "seg1_video.mp4")
        seg1_full = os.path.join(tmp, "seg1_full.mp4")
        seg2_full = os.path.join(tmp, "seg2_full.mp4")

        # 1. Pipe 120 framed vertical PNG frames of template2_saas_showcase_16x9.mp4
        cmd_v = [
            ff,
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{W}x{H}",
            "-r",
            str(FPS),
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            seg1_v,
        ]
        proc = subprocess.Popen(cmd_v, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        assert proc.stdin is not None

        c = av.open(SRC_SAAS)
        poster_saved = False
        for i, fr in enumerate(c.decode(video=0)):
            src_img = fr.to_image().resize((vid_w, vid_h), Image.LANCZOS)
            comp = base.copy()
            comp.paste(src_img, (vx, vy), mask)
            proc.stdin.write(comp.tobytes())
            # Save peak t=3.6s (frame ~86) as IG Reel #2 cover poster
            if i == 86 and not poster_saved:
                comp.save(OUT_POSTER, quality=92, optimize=True)
                poster_saved = True
        c.close()

        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        if proc.wait() != 0:
            raise RuntimeError("Seg1 encode failed:\n" + err[-1000:])

        # 2. Mux Seg1 with original upbeat 116 BPM keynote audio
        subprocess.run(
            [
                ff,
                "-y",
                "-i",
                seg1_v,
                "-i",
                SRC_SAAS,
                "-map",
                "0:v",
                "-map",
                "1:a",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-ar",
                str(SR),
                "-ac",
                "2",
                "-shortest",
                seg1_full,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        # 3. Normalize Seg2 (native 1080x1920 AutoReel Labs 3D Bumper)
        subprocess.run(
            [
                ff,
                "-y",
                "-i",
                SRC_BUMPER,
                "-c:v",
                "libx264",
                "-preset",
                "medium",
                "-crf",
                "18",
                "-pix_fmt",
                "yuv420p",
                "-r",
                str(FPS),
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-ar",
                str(SR),
                "-ac",
                "2",
                seg2_full,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        # 4. Concat master 8.0s 1080x1920 Reel #2 (-14 LUFS)
        concat_txt = os.path.join(tmp, "concat.txt")
        with open(concat_txt, "w") as f:
            f.write(f"file '{seg1_full}'\nfile '{seg2_full}'\n")
        subprocess.run(
            [
                ff,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                concat_txt,
                "-c:v",
                "libx264",
                "-preset",
                "slow",
                "-crf",
                "18",
                "-pix_fmt",
                "yuv420p",
                "-af",
                "loudnorm=I=-14:TP=-1.5:LRA=11",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-ar",
                str(SR),
                "-movflags",
                "+faststart",
                OUT_MASTER,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        # 5. Export lightweight <3 MB 720x1280 copy for IG Graph API / web
        subprocess.run(
            [
                ff,
                "-y",
                "-i",
                OUT_MASTER,
                "-vf",
                "scale=720:1280:flags=lanczos",
                "-c:v",
                "libx264",
                "-preset",
                "slow",
                "-crf",
                "24",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-movflags",
                "+faststart",
                OUT_WEB,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    print(f"Master: {OUT_MASTER} ({os.path.getsize(OUT_MASTER)/(1024*1024):.2f} MB)")
    print(f"Web:    {OUT_WEB} ({os.path.getsize(OUT_WEB)/(1024*1024):.2f} MB)")
    print(f"Poster: {OUT_POSTER} ({os.path.getsize(OUT_POSTER)/1024:.0f} KB)")


if __name__ == "__main__":
    main()
