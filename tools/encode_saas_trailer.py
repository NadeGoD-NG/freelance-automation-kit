"""Encode Template 2 standalone 3D SaaS clip + Demo 4 SaaS Launch Trailer (16:9).

Outputs:
1. demos/template2_saas_showcase_16x9.mp4     (1920x1080, 5.0s, 116 BPM keynote beat, -14 LUFS)
2. demos/demo4_saas_launch_trailer_16x9.mp4   (1920x1080, 8.0s: 5.0s 3D devices -> 3.0s 3D AutoReel Labs bumper)
"""
import os
import shutil
import subprocess
import sys
import tempfile

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KIT_ROOT, "tools"))
from make_ad_music import compose_ad_music  # noqa: E402

SCRATCH = (
    "/Users/yashgupta/.gemini/antigravity/brain/"
    "4ff38f21-b8de-4d03-bf1b-f85d486f5627/scratch"
)
SEQ_SAAS = os.path.join(SCRATCH, "render_saas_16x9")
SRC_BUMPER = os.path.join(KIT_ROOT, "demos", "autoreel_bumper_16x9.mp4")

OUT_STANDALONE = os.path.join(KIT_ROOT, "demos", "template2_saas_showcase_16x9.mp4")
OUT_TRAILER = os.path.join(KIT_ROOT, "demos", "demo4_saas_launch_trailer_16x9.mp4")

FPS = 24
SR = 48000
DUR = 5.0


def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def main() -> None:
    ff = find_ffmpeg()
    os.makedirs(os.path.dirname(OUT_STANDALONE), exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="saas_trailer_") as tmp:
        music_wav = os.path.join(tmp, "saas_music.wav")
        compose_ad_music(DUR + 0.2, music_wav, bpm=116.0)

        # 1. Encode standalone 5.0s 3D SaaS Showcase
        subprocess.run(
            [
                ff,
                "-y",
                "-framerate",
                str(FPS),
                "-start_number",
                "1",
                "-i",
                os.path.join(SEQ_SAAS, "frame_%04d.png"),
                "-i",
                music_wav,
                "-c:v",
                "libx264",
                "-preset",
                "slow",
                "-crf",
                "18",
                "-pix_fmt",
                "yuv420p",
                "-af",
                "afade=t=in:st=0:d=0.25,afade=t=out:st=4.45:d=0.55,loudnorm=I=-14:TP=-1.5:LRA=11",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-ar",
                str(SR),
                "-ac",
                "2",
                "-movflags",
                "+faststart",
                "-shortest",
                OUT_STANDALONE,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        print(f"Encoded standalone: {OUT_STANDALONE} ({os.path.getsize(OUT_STANDALONE)/(1024*1024):.2f} MB)")

        # 2. Stitch 5.0s 3D SaaS Devices + 3.0s 3D AutoReel Labs Bumper = 8.0s Trailer
        seg1 = os.path.join(tmp, "seg1.mp4")
        seg2 = os.path.join(tmp, "seg2.mp4")
        for src, dst in [(OUT_STANDALONE, seg1), (SRC_BUMPER, seg2)]:
            subprocess.run(
                [
                    ff,
                    "-y",
                    "-i",
                    src,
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
                    dst,
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

        concat_txt = os.path.join(tmp, "concat.txt")
        with open(concat_txt, "w") as f:
            f.write(f"file '{seg1}'\nfile '{seg2}'\n")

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
                OUT_TRAILER,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        print(f"Encoded trailer: {OUT_TRAILER} ({os.path.getsize(OUT_TRAILER)/(1024*1024):.2f} MB)")


if __name__ == "__main__":
    main()
