"""Build Demo 3: 100% AI UGC Skincare Product Ad (9:16 vertical, ~20.5s).

Pipeline:
1. Uses continuous 16.04s lip-synced Google Flow Omni 1.2 Flash clip
   (assets/ugc_full_16s.mp4) scaled cleanly via Lanczos to 1080x1920 @ 24fps.
2. Burns kinetic TikTok/Reels word-by-word pop-up captions (gold active word,
   crisp white inactive words, heavy dark outline, no opaque box).
3. Keeps 0.00-16.04s completely unbranded for maximum "PLOT TWIST" impact.
4. Cuts with a crisp energy flash + impact hit into a 4.5s animated
   AutoReel Labs reveal card (#0a142a navy, #00d4ff cyan, #ffd746 gold).
5. Mixes upbeat 116 BPM background bed (ducked -24 dB under voice, rising
   on reveal) and loudnorm-normalizes audio to -14 LUFS.
6. Exports:
   - demos/demo3_ai_ugc_ad.mp4          (1080x1920 master for IG Reels / Fiverr)
   - docs/assets/demo3_ai_ugc_ad_web.mp4 (720x1280 lightweight <6MB web copy)
   - docs/assets/demo3_ugc_poster.jpg    (1080x1920 IG Reel cover / web poster)
"""
import math
import os
import shutil
import subprocess
import sys
import tempfile
import wave
from typing import Dict, List, Optional, Tuple

import av
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KIT_ROOT, "tools"))
from make_ad_music import compose_ad_music  # noqa: E402

UGC_CLIP1_1080P = os.path.join(KIT_ROOT, "assets", "ugc_clip1.mp4")
UGC_FULL_16S = os.path.join(KIT_ROOT, "assets", "ugc_full_16s.mp4")

OUT_MASTER = os.path.join(KIT_ROOT, "demos", "demo3_ai_ugc_ad.mp4")
OUT_WEB = os.path.join(KIT_ROOT, "docs", "assets", "demo3_ai_ugc_ad_web.mp4")
OUT_POSTER = os.path.join(KIT_ROOT, "docs", "assets", "demo3_ugc_poster.jpg")

W, H = 1080, 1920
FPS = 24
SR = 48000
OUTRO_DUR = 4.5

# Brand Palette (matches docs/index.html & gig covers)
NAVY_TOP = (10, 20, 42)
NAVY_BOT = (17, 36, 62)
CARD_BG = (13, 25, 48)
CYAN = (0, 212, 255)
GOLD = (255, 215, 70)
GREEN = (92, 242, 165)
WHITE = (255, 255, 255)
BODY = (219, 231, 245)
MUTED = (152, 178, 212)
DARK_INK = (8, 18, 34)

BOLD_FONTS = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Impact.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]
REG_FONTS = [
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]

# Verified faster-whisper (small, en, prob=1.00) word timestamps for assets/ugc_full_16s.mp4
CAPTION_CHUNKS: List[List[Tuple[str, float, float]]] = [
    [("Wait,", 0.00, 0.45)],
    [("I", 0.80, 0.94), ("literally", 0.94, 1.26), ("threw out", 1.26, 1.76)],
    [("four", 1.76, 2.10), ("different", 2.10, 2.36), ("serums", 2.36, 2.84)],
    [("after", 2.84, 3.12), ("trying", 3.12, 3.40)],
    [("this one", 3.40, 3.82), ("bottle.", 3.82, 4.30)],
    [("Three days", 4.66, 5.00), ("in", 5.00, 5.30)],
    [("and my skin", 5.30, 5.90), ("finally", 5.90, 6.28)],
    [("looks", 6.28, 6.56), ("awake", 6.56, 6.88)],
    [("without", 6.88, 7.16), ("makeup.", 7.16, 7.80)],
    [("Zero", 9.22, 9.82), ("sticky", 9.82, 10.12), ("residue,", 10.12, 10.62)],
    [("absorbs in", 10.62, 11.46), ("5 seconds,", 11.46, 12.22)],
    [("and it's", 12.22, 12.70), ("packed with", 12.70, 13.16)],
    [("Vitamin C", 13.16, 13.86)],
    [("and", 13.86, 14.08), ("hyaluronic", 14.08, 14.58), ("acid.", 14.58, 15.40)],
]


def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def load_font(candidates: List[str], size: int) -> ImageFont.FreeTypeFont:
    for fp in candidates:
        if os.path.isfile(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def ease_out_back(x: float) -> float:
    x = max(0.0, min(1.0, x))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((x - 1.0) ** 3) + c1 * ((x - 1.0) ** 2)


def _read_wav_stereo(path: str, target_sr: int = SR) -> np.ndarray:
    with wave.open(path, "rb") as wf:
        ch = wf.getnchannels()
        sr = wf.getframerate()
        n = wf.getnframes()
        raw = wf.readframes(n)
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch == 1:
        arr = np.stack([arr, arr], axis=1)
    else:
        arr = arr.reshape(-1, ch)[:, :2]
    if sr != target_sr:
        new_n = int(round(len(arr) * (target_sr / float(sr))))
        idx_old = np.linspace(0, len(arr) - 1, len(arr))
        idx_new = np.linspace(0, len(arr) - 1, new_n)
        out = np.empty((new_n, 2), dtype=np.float32)
        out[:, 0] = np.interp(idx_new, idx_old, arr[:, 0])
        out[:, 1] = np.interp(idx_new, idx_old, arr[:, 1])
        return out
    return arr


def _write_wav_stereo(path: str, data: np.ndarray, sr: int = SR) -> None:
    clipped = np.clip(data, -0.99, 0.99)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def build_mixed_audio(
    ff: str, ugc_dur: float, total_dur: float, out_wav: str, tmp_dir: str
) -> None:
    # 1. Extract voice dialogue WAV at 48kHz stereo
    voice_wav = os.path.join(tmp_dir, "voice.wav")
    subprocess.run(
        [ff, "-y", "-i", UGC_FULL_16S, "-vn", "-ac", "2", "-ar", str(SR), voice_wav],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    voice = _read_wav_stereo(voice_wav, SR)

    # 2. Generate upbeat 116 BPM background bed
    music_wav = os.path.join(tmp_dir, "music.wav")
    compose_ad_music(total_dur + 0.5, music_wav, bpm=116.0)
    music = _read_wav_stereo(music_wav, SR)

    n_total = int(round(total_dur * SR))
    t = np.arange(n_total, dtype=np.float32) / float(SR)

    v_pad = np.zeros((n_total, 2), dtype=np.float32)
    v_len = min(len(voice), n_total)
    v_pad[:v_len] = voice[:v_len]

    # Gentle fade-out on voice tail right at reveal cut
    cut_i = int(round(ugc_dur * SR))
    fade_n = min(int(0.08 * SR), cut_i)
    if fade_n > 0:
        v_pad[cut_i - fade_n : cut_i] *= np.linspace(1.0, 0.0, fade_n)[:, None]
    if cut_i < n_total:
        v_pad[cut_i:] = 0.0

    # Music duck envelope: very subtle under dialogue, swells smoothly on Plot Twist reveal
    m_pad = np.zeros((n_total, 2), dtype=np.float32)
    m_len = min(len(music), n_total)
    m_pad[:m_len] = music[:m_len]

    gain = np.full(n_total, 0.068, dtype=np.float32)  # ~ -23 dB under dialogue
    # Ramp up over 0.28s right at reveal
    ramp_start = max(0, cut_i - int(0.08 * SR))
    ramp_end = min(n_total, cut_i + int(0.22 * SR))
    if ramp_end > ramp_start:
        gain[ramp_start:ramp_end] = np.linspace(0.068, 0.42, ramp_end - ramp_start)
    if ramp_end < n_total:
        gain[ramp_end:] = 0.42
    # Fade in first 0.25s and fade out last 0.55s
    fi = min(int(0.25 * SR), n_total)
    gain[:fi] *= np.linspace(0.0, 1.0, fi)
    fo = min(int(0.55 * SR), n_total)
    gain[-fo:] *= np.linspace(1.0, 0.0, fo) ** 1.4

    # Punchy transition riser + sub impact hit at ugc_dur
    sfx = np.zeros(n_total, dtype=np.float32)
    riser_len = int(0.45 * SR)
    r0 = max(0, cut_i - riser_len)
    if cut_i > r0:
        rt = np.linspace(0.0, 1.0, cut_i - r0, dtype=np.float32)
        rng = np.random.default_rng(7)
        noise = rng.normal(0.0, 1.0, cut_i - r0).astype(np.float32)
        # Rising pitch sine sweep + airy noise burst
        sweep = np.sin(2.0 * np.pi * (180.0 * rt + 520.0 * (rt ** 2)))
        sfx[r0:cut_i] += (0.045 * noise + 0.05 * sweep) * (rt ** 2.2)

    hit_len = min(int(0.55 * SR), n_total - cut_i)
    if hit_len > 0:
        ht = np.arange(hit_len, dtype=np.float32) / float(SR)
        sub = np.sin(2.0 * np.pi * (48.0 * ht + 110.0 * (1.0 - np.exp(-ht * 16.0)) / 16.0))
        sub_env = np.exp(-ht * 6.0)
        snap = np.random.default_rng(11).normal(0.0, 1.0, hit_len).astype(np.float32) * np.exp(-ht * 34.0)
        sfx[cut_i : cut_i + hit_len] += 0.34 * sub * sub_env + 0.09 * snap

    mix = v_pad * 1.12 + m_pad * gain[:, None] + sfx[:, None]
    # Gentle soft limiter before ffmpeg loudnorm
    mix = np.tanh(mix * 1.05) / np.tanh(1.05)
    _write_wav_stereo(out_wav, mix, SR)


def draw_kinetic_captions(
    frame_img: Image.Image, t: float, font_cap: ImageFont.FreeTypeFont
) -> Image.Image:
    """Draw clean Reels/TikTok kinetic captions with gold active word & thick dark stroke."""
    active_chunk: Optional[List[Tuple[str, float, float]]] = None
    for idx, ch in enumerate(CAPTION_CHUNKS):
        c_start = ch[0][1]
        c_end = ch[-1][2]
        # Slight hang-time buffer for smoothness when next chunk isn't immediate
        next_start = CAPTION_CHUNKS[idx + 1][0][1] if idx + 1 < len(CAPTION_CHUNKS) else 999.0
        hang_end = min(next_start - 0.02, c_end + 0.14)
        if c_start <= t <= hang_end:
            active_chunk = ch
            break
    if not active_chunk:
        return frame_img

    # Pop-in entrance for the whole chunk
    chunk_age = max(0.0, t - active_chunk[0][1])
    enter_scale = 0.88 + 0.12 * ease_out_back(min(1.0, chunk_age / 0.11))

    # Measure line width
    dummy = ImageDraw.Draw(frame_img)
    space_w = dummy.textlength(" ", font=font_cap) * 1.18
    words_info = []
    total_w = 0.0
    for i, (txt, ws, we) in enumerate(active_chunk):
        ww = dummy.textlength(txt, font=font_cap)
        is_active = (ws <= t <= we) or (i == len(active_chunk) - 1 and t > we)
        words_info.append((txt, ww, is_active, max(0.0, t - ws)))
        total_w += ww + (space_w if i < len(active_chunk) - 1 else 0.0)

    # Render onto transparent layer so we can pop-scale cleanly and add soft drop shadow
    layer = Image.new("RGBA", (W, 240), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    cx = (W - total_w) / 2.0
    cy = 72
    stroke = 9

    # Pass 1: dark soft shadow behind text
    sx = cx
    for txt, ww, is_active, _ in words_info:
        ld.text(
            (sx, cy + 8),
            txt,
            font=font_cap,
            fill=(6, 12, 24, 175),
            stroke_width=stroke + 3,
            stroke_fill=(6, 12, 24, 175),
        )
        sx += ww + space_w
    shadow_layer = layer.filter(ImageFilter.GaussianBlur(radius=6))

    # Pass 2: crisp main text with gold active word
    fg = Image.new("RGBA", (W, 240), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg)
    px = cx
    for txt, ww, is_active, w_age in words_info:
        color = GOLD if is_active else WHITE
        y_off = -5 if (is_active and w_age < 0.14) else 0
        fd.text(
            (px, cy + y_off),
            txt,
            font=font_cap,
            fill=(*color, 255),
            stroke_width=stroke,
            stroke_fill=(8, 18, 34, 255),
        )
        px += ww + space_w

    combined = Image.alpha_composite(shadow_layer, fg)
    if abs(enter_scale - 1.0) > 0.004:
        nw = int(round(W * enter_scale))
        nh = int(round(240 * enter_scale))
        combined = combined.resize((nw, nh), Image.LANCZOS)
        ox = (W - nw) // 2
        oy = 1320 + (240 - nh) // 2
    else:
        ox = 0
        oy = 1320

    base = frame_img.convert("RGBA")
    base.alpha_composite(combined, (ox, oy))
    return base.convert("RGB")


def make_outro_bg() -> Image.Image:
    """Pre-render crisp dark-navy radial glow studio backdrop for the Plot Twist outro."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    ny = yy / float(H)
    nx = xx / float(W)

    # Vertical navy gradient
    r = NAVY_TOP[0] + (NAVY_BOT[0] - NAVY_TOP[0]) * ny
    g = NAVY_TOP[1] + (NAVY_BOT[1] - NAVY_TOP[1]) * ny
    b = NAVY_TOP[2] + (NAVY_BOT[2] - NAVY_TOP[2]) * ny

    # Cyan radial glow top-right
    d1 = np.sqrt((nx - 0.85) ** 2 + ((ny - 0.18) * 1.4) ** 2)
    g1 = np.clip(1.0 - d1 / 0.72, 0.0, 1.0) ** 2.2
    r += g1 * 12.0
    g += g1 * 88.0
    b += g1 * 120.0

    # Gold radial glow bottom-left
    d2 = np.sqrt((nx - 0.16) ** 2 + ((ny - 0.82) * 1.4) ** 2)
    g2 = np.clip(1.0 - d2 / 0.68, 0.0, 1.0) ** 2.3
    r += g2 * 96.0
    g += g2 * 74.0
    b += g2 * 18.0

    # Subtle diagonal vignette around edges
    edge = np.clip((np.abs(nx - 0.5) * 1.4) ** 2 + (np.abs(ny - 0.5) * 1.2) ** 2, 0.0, 1.0)
    r *= 1.0 - 0.22 * edge
    g *= 1.0 - 0.22 * edge
    b *= 1.0 - 0.22 * edge

    arr = np.stack([np.clip(r, 0, 255), np.clip(g, 0, 255), np.clip(b, 0, 255)], axis=2).astype(
        np.uint8
    )
    img = Image.fromarray(arr).convert("RGBA")

    # Subtle sleek studio grid lines
    grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    for gx in range(0, W, 90):
        gd.line([(gx, 0), (gx, H)], fill=(0, 212, 255, 11), width=1)
    for gy in range(0, H, 90):
        gd.line([(0, gy), (W, gy)], fill=(0, 212, 255, 11), width=1)
    return Image.alpha_composite(img, grid)


def _draw_centered_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    y: int,
    font: ImageFont.FreeTypeFont,
    fill: Tuple[int, int, int, int],
) -> None:
    tw = draw.textlength(text, font=font)
    draw.text(((W - tw) / 2.0, y), text, font=font, fill=fill)


def _draw_pill(
    canvas: Image.Image,
    text: str,
    cy: int,
    font: ImageFont.FreeTypeFont,
    bg_rgba: Tuple[int, int, int, int],
    border_rgba: Tuple[int, int, int, int],
    text_rgba: Tuple[int, int, int, int],
    px: int = 44,
    py: int = 20,
    alpha: float = 1.0,
    cx_override: Optional[int] = None,
) -> None:
    if alpha <= 0.01:
        return
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    tw = d.textlength(text, font=font)
    pw = int(round(tw + px * 2))
    ph = int(round(font.size + py * 2))
    cx = W // 2 if cx_override is None else cx_override
    x0, y0 = cx - pw // 2, cy - ph // 2
    x1, y1 = x0 + pw, y0 + ph

    a_bg = int(round(bg_rgba[3] * alpha))
    a_bd = int(round(border_rgba[3] * alpha))
    a_tx = int(round(text_rgba[3] * alpha))
    d.rounded_rectangle(
        [x0, y0, x1, y1],
        radius=ph // 2,
        fill=(bg_rgba[0], bg_rgba[1], bg_rgba[2], a_bg),
        outline=(border_rgba[0], border_rgba[1], border_rgba[2], a_bd),
        width=3,
    )
    bbox = d.textbbox((0, 0), text, font=font)
    th = bbox[3] - bbox[1]
    d.text((cx - tw / 2.0, cy - th / 2.0 - bbox[1]), text, font=font, fill=(text_rgba[0], text_rgba[1], text_rgba[2], a_tx))
    canvas.alpha_composite(layer)


def render_outro_frame(
    bg: Image.Image, local_t: float, fonts: Dict[str, ImageFont.FreeTypeFont]
) -> Image.Image:
    canvas = bg.copy()

    # Subtle animated accent ring behind headline
    p_glow = ease_out_cubic(local_t / 0.65)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    rad = int(280 + 55 * math.sin(local_t * 1.4))
    gd.ellipse(
        [W // 2 - rad, 690 - rad, W // 2 + rad, 690 + rad],
        outline=(0, 212, 255, int(38 * p_glow)),
        width=3,
    )
    canvas.alpha_composite(glow)

    # 1. Top pill: PLOT TWIST (0.00 - 0.35s)
    p1 = ease_out_back(local_t / 0.34)
    a1 = ease_out_cubic(local_t / 0.22)
    y1 = int(420 + (1.0 - p1) * -45)
    _draw_pill(
        canvas,
        "PLOT TWIST",
        y1,
        fonts["eyebrow"],
        bg_rgba=(0, 212, 255, 42),
        border_rgba=(0, 212, 255, 235),
        text_rgba=(0, 212, 255, 255),
        px=50,
        py=20,
        alpha=a1,
    )

    # 2. Hero headline: "100% AI" (Gold) / "SPOKESPERSON." (White)
    p2 = ease_out_cubic((local_t - 0.14) / 0.38)
    if p2 > 0.01:
        hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        hd = ImageDraw.Draw(hl)
        dy = int((1.0 - p2) * 55)
        alpha_i = int(255 * p2)
        _draw_centered_text(hd, "100% AI", 545 + dy, fonts["hero_big"], (*GOLD, alpha_i))
        _draw_centered_text(hd, "SPOKESPERSON.", 700 + dy, fonts["hero_sub"], (*WHITE, alpha_i))
        canvas.alpha_composite(hl)

    # 3. Subhead: "Zero Actors. Zero Studio. Delivered in 24 Hours."
    p3 = ease_out_cubic((local_t - 0.42) / 0.36)
    if p3 > 0.01:
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        dy = int((1.0 - p3) * 35)
        alpha_i = int(255 * p3)
        _draw_centered_text(sd, "Zero Actors. Zero Studio.", 875 + dy, fonts["sub"], (*BODY, alpha_i))
        _draw_centered_text(sd, "Delivered in 24 Hours.", 938 + dy, fonts["sub_bold"], (*GREEN, alpha_i))
        canvas.alpha_composite(sh)

    # 4. Feature pills with crisp vector green checkmarks (no font glyph risk)
    feats = [
        ("Natural End-to-End Lip Sync", 1075, 0.72),
        ("Kinetic Captions + -14 LUFS Mix", 1168, 0.86),
        ("Ready in 9:16 & 16:9 Formats", 1261, 1.00),
    ]
    for label, fy, delay in feats:
        pf = ease_out_back((local_t - delay) / 0.32)
        af = ease_out_cubic((local_t - delay) / 0.22)
        if af > 0.01:
            cy_f = int(fy + (1.0 - pf) * 24)
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            fd = ImageDraw.Draw(layer)
            font_f = fonts["feat"]
            tw = fd.textlength(label, font=font_f)
            badge_r = 18
            gap = 18
            inner_w = badge_r * 2 + gap + tw
            pw = int(round(inner_w + 68))
            ph = int(round(font_f.size + 38))
            x0, y0 = (W - pw) // 2, cy_f - ph // 2
            x1, y1 = x0 + pw, y0 + ph
            fd.rounded_rectangle(
                [x0, y0, x1, y1],
                radius=ph // 2,
                fill=(16, 32, 58, int(round(225 * af))),
                outline=(45, 76, 114, int(round(235 * af))),
                width=3,
            )
            bx = x0 + 34 + badge_r
            by = cy_f
            fd.ellipse(
                [bx - badge_r, by - badge_r, bx + badge_r, by + badge_r],
                fill=(GREEN[0], GREEN[1], GREEN[2], int(round(255 * af))),
            )
            fd.line(
                [(bx - 8, by + 1), (bx - 2, by + 7), (bx + 9, by - 6)],
                fill=(DARK_INK[0], DARK_INK[1], DARK_INK[2], int(round(255 * af))),
                width=5,
                joint="curve",
            )
            bbox = fd.textbbox((0, 0), label, font=font_f)
            th = bbox[3] - bbox[1]
            tx = bx + badge_r + gap
            fd.text(
                (tx, cy_f - th / 2.0 - bbox[1]),
                label,
                font=font_f,
                fill=(255, 255, 255, int(round(255 * af))),
            )
            canvas.alpha_composite(layer)

    # 5. Bottom CTA Card: AUTOREEL LABS | Starting at $20 • Link in Bio
    p5 = ease_out_cubic((local_t - 1.08) / 0.40)
    if p5 > 0.01:
        cta = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cd = ImageDraw.Draw(cta)
        dy = int((1.0 - p5) * 48)
        x0, x1 = 100, W - 100
        y0, y1 = 1425 + dy, 1655 + dy
        cd.rounded_rectangle(
            [x0, y0, x1, y1],
            radius=32,
            fill=(CARD_BG[0], CARD_BG[1], CARD_BG[2], int(242 * p5)),
            outline=(GOLD[0], GOLD[1], GOLD[2], int(240 * p5)),
            width=4,
        )
        # Small cyan top accent bar inside card
        cd.rounded_rectangle(
            [W // 2 - 70, y0 + 22, W // 2 + 70, y0 + 29],
            radius=4,
            fill=(CYAN[0], CYAN[1], CYAN[2], int(235 * p5)),
        )
        _draw_centered_text(cd, "AUTOREEL LABS", y0 + 52, fonts["brand"], (*WHITE, int(255 * p5)))
        _draw_centered_text(
            cd,
            "Starting at $20   •   Link in Bio",
            y0 + 135,
            fonts["cta"],
            (*GOLD, int(255 * p5)),
        )
        canvas.alpha_composite(cta)

    # Subtle energy flash fade-out in first 0.22s for punchy twist entry
    if local_t < 0.22:
        fa = int(round(215 * (1.0 - local_t / 0.22) ** 2.2))
        flash = Image.new("RGBA", (W, H), (225, 248, 255, fa))
        canvas.alpha_composite(flash)

    return canvas.convert("RGB")


def build_poster() -> None:
    """Create crisp 1080x1920 IG Reel cover / web poster from native 1080p Clip 1."""
    c = av.open(UGC_CLIP1_1080P)
    frame_img = None
    for f in c.decode(video=0):
        if f.time is not None and f.time >= 1.15:
            frame_img = f.to_image()
            break
    c.close()
    if frame_img is None:
        raise RuntimeError("Could not extract poster frame from ugc_clip1.mp4")

    img = frame_img.resize((W, H), Image.LANCZOS).convert("RGBA")

    # Subtle dark top gradient for crisp hook legibility without hiding her face
    grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    arr = np.zeros((H, W, 4), dtype=np.uint8)
    top_h = 520
    t_alpha = (np.linspace(1.0, 0.0, top_h) ** 1.6 * 195).astype(np.uint8)
    arr[:top_h, :, 0] = 8
    arr[:top_h, :, 1] = 16
    arr[:top_h, :, 2] = 34
    arr[:top_h, :, 3] = t_alpha[:, None]
    bot_h = 340
    b_alpha = (np.linspace(0.0, 1.0, bot_h) ** 1.5 * 205).astype(np.uint8)
    arr[H - bot_h :, :, 0] = 8
    arr[H - bot_h :, :, 1] = 16
    arr[H - bot_h :, :, 2] = 34
    arr[H - bot_h :, :, 3] = b_alpha[:, None]
    grad = Image.fromarray(arr)
    img = Image.alpha_composite(img, grad)

    f_pill = load_font(BOLD_FONTS, 36)
    f_hook = load_font(BOLD_FONTS, 82)
    f_bot = load_font(BOLD_FONTS, 36)

    _draw_pill(
        img,
        "100% AI UGC AD",
        130,
        f_pill,
        bg_rgba=(10, 20, 42, 225),
        border_rgba=(255, 215, 70, 250),
        text_rgba=(255, 215, 70, 255),
        px=42,
        py=16,
    )

    td = ImageDraw.Draw(img)
    txt = "WAIT FOR THE TWIST"
    tw = td.textlength(txt, font=f_hook)
    td.text(
        ((W - tw) / 2.0, 205),
        txt,
        font=f_hook,
        fill=(255, 255, 255, 255),
        stroke_width=8,
        stroke_fill=(8, 18, 34, 255),
    )

    # Bottom clean brand tag
    _draw_pill(
        img,
        "AUTOREEL LABS  •  $20+",
        1755,
        f_bot,
        bg_rgba=(10, 20, 42, 225),
        border_rgba=(0, 212, 255, 235),
        text_rgba=(255, 255, 255, 255),
        px=42,
        py=16,
    )

    os.makedirs(os.path.dirname(OUT_POSTER), exist_ok=True)
    img.convert("RGB").save(OUT_POSTER, quality=92, optimize=True)
    print(f"Saved poster: {OUT_POSTER} ({os.path.getsize(OUT_POSTER)/1024:.0f} KB)")


def main() -> None:
    ff = find_ffmpeg()
    print(f"Using FFmpeg: {ff}")
    os.makedirs(os.path.dirname(OUT_MASTER), exist_ok=True)
    os.makedirs(os.path.dirname(OUT_WEB), exist_ok=True)

    fonts = {
        "cap": load_font(BOLD_FONTS, 68),
        "eyebrow": load_font(BOLD_FONTS, 38),
        "hero_big": load_font(BOLD_FONTS, 146),
        "hero_sub": load_font(BOLD_FONTS, 96),
        "sub": load_font(REG_FONTS, 44),
        "sub_bold": load_font(BOLD_FONTS, 48),
        "feat": load_font(BOLD_FONTS, 38),
        "brand": load_font(BOLD_FONTS, 64),
        "cta": load_font(BOLD_FONTS, 40),
    }

    with tempfile.TemporaryDirectory(prefix="ugc_ad_") as tmp:
        # Step 1: Collect decoded frames from continuous 16.04s Flow take
        c = av.open(UGC_FULL_16S)
        vs = c.streams.video[0]
        ugc_frames_raw = []
        for f in c.decode(video=0):
            ugc_frames_raw.append(f.to_image())
        c.close()

        n_ugc = len(ugc_frames_raw)
        ugc_dur = n_ugc / float(FPS)
        n_outro = int(round(OUTRO_DUR * FPS))
        total_dur = (n_ugc + n_outro) / float(FPS)
        print(f"Frames: {n_ugc} UGC ({ugc_dur:.2f}s) + {n_outro} Outro ({OUTRO_DUR:.2f}s) = {total_dur:.2f}s")

        # Step 2: Build mixed audio WAV
        mixed_wav = os.path.join(tmp, "mixed.wav")
        build_mixed_audio(ff, ugc_dur, total_dur, mixed_wav, tmp)

        # Step 3: Stream raw RGB frames straight into FFmpeg master encode + loudnorm
        cmd_master = [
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
            "-i",
            mixed_wav,
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "19",
            "-pix_fmt",
            "yuv420p",
            "-af",
            "loudnorm=I=-14:TP=-1.5:LRA=11",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-movflags",
            "+faststart",
            "-shortest",
            OUT_MASTER,
        ]
        proc = subprocess.Popen(cmd_master, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        assert proc.stdin is not None

        for i, raw_img in enumerate(ugc_frames_raw):
            t = i / float(FPS)
            frame = raw_img.resize((W, H), Image.LANCZOS)
            frame = draw_kinetic_captions(frame, t, fonts["cap"])
            proc.stdin.write(frame.tobytes())

        bg = make_outro_bg()
        for j in range(n_outro):
            local_t = j / float(FPS)
            frame = render_outro_frame(bg, local_t, fonts)
            proc.stdin.write(frame.tobytes())

        proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"FFmpeg master encode failed ({rc}):\n{stderr[-1500:]}")

        master_mb = os.path.getsize(OUT_MASTER) / (1024 * 1024)
        print(f"Saved master: {OUT_MASTER} ({master_mb:.2f} MB)")

        # Step 4: Export lightweight <6 MB 720x1280 web portfolio copy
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
                "26",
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
        web_mb = os.path.getsize(OUT_WEB) / (1024 * 1024)
        print(f"Saved web copy: {OUT_WEB} ({web_mb:.2f} MB)")

    # Step 5: Export crisp IG Reel cover / web poster from 1080p Clip 1
    build_poster()


if __name__ == "__main__":
    main()
