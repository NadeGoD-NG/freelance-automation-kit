"""Build Template 1 standalone 3D bottle hero MP4 + Hybrid Demo 3 Pro Ad.

Outputs:
1. demos/template1_bottle_hero_9x16.mp4   (1080x1920, 4.0s, luxury shimmer audio, -14 LUFS)
2. demos/demo3_hybrid_ugc_3d_ad.mp4       (1080x1920, 22.8s:
     0.00-15.80s  Google Flow photorealistic AI UGC + kinetic gold captions
    15.80-19.80s  Blender 3D exact-logo AURA bottle hero shot (clean subtle pill)
    19.80-22.80s  Blender 3D AutoReel Labs brand bumper w/ sonic signature)
"""
import os
import shutil
import subprocess
import tempfile
import wave

import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRATCH = (
    "/Users/yashgupta/.gemini/antigravity/brain/"
    "4ff38f21-b8de-4d03-bf1b-f85d486f5627/scratch"
)
SEQ_BOTTLE = os.path.join(SCRATCH, "render_bottle_9x16")

SRC_UGC = os.path.join(KIT_ROOT, "demos", "demo3_ai_ugc_ad.mp4")
SRC_BUMPER = os.path.join(KIT_ROOT, "demos", "autoreel_bumper_9x16.mp4")

OUT_BOTTLE_MP4 = os.path.join(KIT_ROOT, "demos", "template1_bottle_hero_9x16.mp4")
OUT_HYBRID_MP4 = os.path.join(KIT_ROOT, "demos", "demo3_hybrid_ugc_3d_ad.mp4")

W, H = 1080, 1920
FPS = 24
SR = 48000
BOTTLE_DUR = 4.0

GOLD = (255, 215, 70)
DARK_INK = (10, 20, 42)
WHITE = (255, 255, 255)


def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for fp in [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ]:
        if os.path.isfile(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def synth_luxury_shimmer_wav(out_wav: str, dur: float = BOTTLE_DUR) -> None:
    """Warm champagne-gold luxury ambient shimmer + delicate soft riser."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float32) / float(SR)
    rng = np.random.default_rng(108)

    left = np.zeros(n, dtype=np.float32)
    right = np.zeros(n, dtype=np.float32)

    # Warm Fmaj9 lush pad chord (F3=174.61, A3=220, C4=261.63, E4=329.63, G4=392)
    freqs = [174.61, 220.0, 261.63, 329.63, 392.0]
    env_in = np.clip(t / 0.45, 0.0, 1.0) ** 0.8
    env_out = np.clip((dur - t) / 0.65, 0.0, 1.0) ** 1.3
    env = env_in * env_out

    for k, f in enumerate(freqs):
        det = 0.0032 * (1 if k % 2 == 0 else -1)
        fl = f * (1.0 - det)
        fr = f * (1.0 + det)
        wl = np.sin(2.0 * np.pi * fl * t + k * 0.4) + 0.18 * np.sin(4.0 * np.pi * fl * t)
        wr = np.sin(2.0 * np.pi * fr * t + k * 0.4 + 0.25) + 0.18 * np.sin(4.0 * np.pi * fr * t)
        pan = 0.28 + 0.44 * (k / float(len(freqs) - 1))
        g = 0.10 * (0.92 ** k)
        left += wl * env * g * (1.0 - pan * 0.4)
        right += wr * env * g * (0.6 + pan * 0.4)

    # Delicate glassy chime sparkle around 0.15s (cut-in)
    cn = min(int(1.6 * SR), n)
    ct = np.arange(cn, dtype=np.float32) / float(SR)
    chime = (
        np.sin(2.0 * np.pi * 1318.5 * ct) * np.exp(-ct * 3.8) * 0.06
        + np.sin(2.0 * np.pi * 1975.5 * ct) * np.exp(-ct * 5.2) * 0.04
    )
    left[:cn] += chime
    right[:cn] += chime * 0.92

    # Tiny airy whoosh swell into the final 0.55s cut to bumper
    rn = int(0.55 * SR)
    r0 = n - rn
    rt = np.linspace(0.0, 1.0, rn, dtype=np.float32)
    w_env = (rt ** 2.2) * np.maximum(0.0, np.sin(np.pi * np.clip(rt, 0.0, 1.0))) ** 0.35
    noise_l = rng.normal(0.0, 1.0, rn).astype(np.float32)
    noise_r = rng.normal(0.0, 1.0, rn).astype(np.float32)
    left[r0:] += noise_l * w_env * 0.035
    right[r0:] += noise_r * w_env * 0.035

    stereo = np.stack([left, right], axis=1)
    stereo = np.tanh(stereo * 1.05) / np.tanh(1.05)
    pcm = (np.clip(stereo, -0.99, 0.99) * 32767.0).astype(np.int16)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def encode_standalone_bottle(ff: str, tmp_dir: str) -> None:
    wav = os.path.join(tmp_dir, "bottle_shimmer.wav")
    synth_luxury_shimmer_wav(wav, BOTTLE_DUR)
    subprocess.run(
        [
            ff,
            "-y",
            "-framerate",
            str(FPS),
            "-start_number",
            "1",
            "-i",
            os.path.join(SEQ_BOTTLE, "frame_%04d.png"),
            "-i",
            wav,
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
            "-shortest",
            OUT_BOTTLE_MP4,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print(f"Encoded standalone: {OUT_BOTTLE_MP4} ({os.path.getsize(OUT_BOTTLE_MP4)/(1024*1024):.2f} MB)")


def build_hybrid_ad(ff: str, tmp_dir: str) -> None:
    """Stitch 15.80s AI UGC + 4.0s 3D Exact-Logo Bottle (with sleek subtle top pill) + 3.0s 3D Bumper."""
    seg1 = os.path.join(tmp_dir, "seg1_ugc.mp4")
    seg2 = os.path.join(tmp_dir, "seg2_bottle.mp4")
    seg3 = os.path.join(tmp_dir, "seg3_bumper.mp4")

    # Segment 1: First 15.80s of Demo 3 AI UGC (exact 1080x1920 @ 24fps, 48kHz stereo)
    subprocess.run(
        [
            ff,
            "-y",
            "-i",
            SRC_UGC,
            "-t",
            "15.80",
            "-af",
            "afade=t=out:st=15.55:d=0.25",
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
            seg1,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Segment 2: 3D Bottle hero with crisp subtle luxury pill overlay so buyers immediately see the 3D upgrade
    font_pill = load_font(30)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    label_txt = "EXACT BRAND LABEL  •  3D STUDIO SHOT"
    tw = od.textlength(label_txt, font=font_pill)
    pw = int(round(tw + 66))
    ph = 64
    cx, cy = W // 2, 145
    od.rounded_rectangle(
        [cx - pw // 2, cy - ph // 2, cx + pw // 2, cy + ph // 2],
        radius=ph // 2,
        fill=(14, 24, 42, 205),
        outline=(200, 157, 60, 235),
        width=3,
    )
    bbox = od.textbbox((0, 0), label_txt, font=font_pill)
    th = bbox[3] - bbox[1]
    od.text((cx - tw / 2.0, cy - th / 2.0 - bbox[1]), label_txt, font=font_pill, fill=(*WHITE, 255))
    overlay_png = os.path.join(tmp_dir, "bottle_pill.png")
    overlay.save(overlay_png)

    subprocess.run(
        [
            ff,
            "-y",
            "-i",
            OUT_BOTTLE_MP4,
            "-i",
            overlay_png,
            "-filter_complex",
            "[0:v][1:v]overlay=0:0[v]",
            "-map",
            "[v]",
            "-map",
            "0:a",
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
            seg2,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Segment 3: Blender 3D AutoReel Labs 9:16 Bumper (exact matching codec/fps/sr)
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
            seg3,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    concat_txt = os.path.join(tmp_dir, "concat.txt")
    with open(concat_txt, "w") as f:
        for p in [seg1, seg2, seg3]:
            f.write(f"file '{p}'\n")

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
            str(SR),
            "-movflags",
            "+faststart",
            OUT_HYBRID_MP4,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print(f"Encoded hybrid ad: {OUT_HYBRID_MP4} ({os.path.getsize(OUT_HYBRID_MP4)/(1024*1024):.2f} MB)")


def main() -> None:
    ff = find_ffmpeg()
    with tempfile.TemporaryDirectory(prefix="hybrid_3d_") as tmp:
        encode_standalone_bottle(ff, tmp)
        build_hybrid_ad(ff, tmp)


if __name__ == "__main__":
    main()
