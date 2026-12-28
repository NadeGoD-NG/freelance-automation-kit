"""Encode 3D AutoReel Labs Blender PNG sequences with custom 3.0s sound design.

Synthesizes a 48kHz stereo logo sonic signature (rising air-whoosh + metallic
impact + lush Am9 glass shimmer) and muxes both 16:9 (1920x1080) and 9:16
(1080x1920) 72-frame sequences at -14 LUFS via imageio_ffmpeg.
"""
import math
import os
import shutil
import subprocess
import tempfile
import wave

import numpy as np

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_16X9 = os.path.join(KIT_ROOT, "demos", "autoreel_bumper_16x9.mp4")
OUT_9X16 = os.path.join(KIT_ROOT, "demos", "autoreel_bumper_9x16.mp4")

SCRATCH_ROOT = (
    "/Users/yashgupta/.gemini/antigravity/brain/"
    "4ff38f21-b8de-4d03-bf1b-f85d486f5627/scratch"
)
SEQ_16X9 = os.path.join(SCRATCH_ROOT, "render_16x9")
SEQ_9X16 = os.path.join(SCRATCH_ROOT, "render_9x16")

SR = 48000
DUR = 3.0
FPS = 24


def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def _lowpass(sig: np.ndarray, cutoff_hz: float) -> np.ndarray:
    freqs = np.fft.rfftfreq(len(sig), 1.0 / SR)
    spec = np.fft.rfft(sig)
    resp = 1.0 / np.sqrt(1.0 + (freqs / cutoff_hz) ** 4)
    return np.fft.irfft(spec * resp, n=len(sig)).astype(np.float32)


def _highpass(sig: np.ndarray, cutoff_hz: float) -> np.ndarray:
    freqs = np.fft.rfftfreq(len(sig), 1.0 / SR)
    spec = np.fft.rfft(sig)
    safe = np.maximum(freqs, 1e-6)
    resp = 1.0 / np.sqrt(1.0 + (cutoff_hz / safe) ** 4)
    resp[0] = 0.0
    return np.fft.irfft(spec * resp, n=len(sig)).astype(np.float32)


def synthesize_bumper_audio(out_wav: str) -> None:
    n = int(round(DUR * SR))
    t = np.arange(n, dtype=np.float32) / float(SR)
    rng = np.random.default_rng(2027)

    left = np.zeros(n, dtype=np.float32)
    right = np.zeros(n, dtype=np.float32)

    lock_t = 1.05  # Frame ~25 emblem lock
    lock_i = int(round(lock_t * SR))

    # 1. Sleek rising stereo air-whoosh + warm sub swell (0.00 -> 1.05s)
    rn = lock_i
    rt = np.linspace(0.0, 1.0, rn, dtype=np.float32)
    n_l = _lowpass(_highpass(rng.normal(0.0, 1.0, rn).astype(np.float32), 260.0), 4200.0)
    n_r = _lowpass(_highpass(rng.normal(0.0, 1.0, rn).astype(np.float32), 260.0), 4200.0)
    whoosh_env = (rt ** 2.4) * np.maximum(0.0, np.sin(np.pi * np.clip(rt, 0.0, 1.0))) ** 0.35
    left[:rn] += n_l * whoosh_env * 0.22
    right[:rn] += n_r * whoosh_env * 0.22

    # Sub pitch swell into lock
    swell_f = 42.0 + 38.0 * (rt ** 2.0)
    swell_ph = 2.0 * np.pi * np.cumsum(swell_f) / float(SR)
    swell = np.sin(swell_ph) * (rt ** 2.2) * 0.20
    left[:rn] += swell
    right[:rn] += swell

    # 2. Tight metallic lock impact + deep 52Hz sub drop (1.05s)
    hn = n - lock_i
    ht = np.arange(hn, dtype=np.float32) / float(SR)
    sub_drop = np.sin(2.0 * np.pi * (52.0 * ht + 120.0 * (1.0 - np.exp(-ht * 14.0)) / 14.0))
    sub_env = np.exp(-ht * 3.8)
    left[lock_i:] += sub_drop * sub_env * 0.44
    right[lock_i:] += sub_drop * sub_env * 0.44

    # Crisp glass/metal transient ping at lock
    ping_l = (
        np.sin(2.0 * np.pi * 1760.0 * ht) * np.exp(-ht * 12.0) * 0.09
        + np.sin(2.0 * np.pi * 2637.0 * ht) * np.exp(-ht * 18.0) * 0.05
    )
    ping_r = (
        np.sin(2.0 * np.pi * 1764.0 * ht) * np.exp(-ht * 12.0) * 0.09
        + np.sin(2.0 * np.pi * 2642.0 * ht) * np.exp(-ht * 18.0) * 0.05
    )
    snap = _highpass(rng.normal(0.0, 1.0, hn).astype(np.float32), 1800.0) * np.exp(-ht * 42.0) * 0.14
    left[lock_i:] += ping_l + snap
    right[lock_i:] += ping_r + snap

    # 3. Lush stereo Am9 brand chord shimmer (1.08 -> 3.00s)
    # A3=220, E4=329.63, G4=392.00, B4=493.88, C5=523.25
    chord_freqs = [220.0, 329.63, 392.00, 493.88, 523.25]
    c_start = int(round(1.06 * SR))
    cn = n - c_start
    ct = np.arange(cn, dtype=np.float32) / float(SR)
    attack = np.clip(ct / 0.16, 0.0, 1.0) ** 0.7
    decay = np.exp(-ct * 1.15)
    c_env = attack * decay

    for k, f in enumerate(chord_freqs):
        det = 0.0038 * (1 if k % 2 == 0 else -1)
        fl = f * (1.0 - det)
        fr = f * (1.0 + det)
        wl = (
            np.sin(2.0 * np.pi * fl * ct + k * 0.5)
            + 0.22 * np.sin(4.0 * np.pi * fl * ct + k * 0.3)
        )
        wr = (
            np.sin(2.0 * np.pi * fr * ct + k * 0.5 + 0.18)
            + 0.22 * np.sin(4.0 * np.pi * fr * ct + k * 0.3 + 0.18)
        )
        pan = 0.25 + 0.5 * (k / float(len(chord_freqs) - 1))
        g = 0.11 * (0.90 ** k)
        left[c_start:] += wl * c_env * g * (1.0 - pan * 0.45)
        right[c_start:] += wr * c_env * g * (0.55 + pan * 0.45)

    # Gentle master tail fade-out last 0.38s
    fo = int(round(0.38 * SR))
    fade = np.linspace(1.0, 0.0, fo, dtype=np.float32) ** 1.6
    left[-fo:] *= fade
    right[-fo:] *= fade

    stereo = np.stack([left, right], axis=1)
    stereo = np.tanh(stereo * 1.05) / np.tanh(1.05)
    pcm = (np.clip(stereo, -0.99, 0.99) * 32767.0).astype(np.int16)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def encode_seq(ff: str, seq_dir: str, wav_path: str, out_mp4: str) -> None:
    os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
    cmd = [
        ff,
        "-y",
        "-framerate",
        str(FPS),
        "-start_number",
        "1",
        "-i",
        os.path.join(seq_dir, "frame_%04d.png"),
        "-i",
        wav_path,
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
        out_mp4,
    ]
    subprocess.run(cmd, check=True)
    mb = os.path.getsize(out_mp4) / (1024 * 1024)
    print(f"Encoded: {out_mp4} ({mb:.2f} MB)")


def main() -> None:
    ff = find_ffmpeg()
    with tempfile.TemporaryDirectory(prefix="arl_bumper_") as tmp:
        wav_path = os.path.join(tmp, "bumper_sfx.wav")
        synthesize_bumper_audio(wav_path)
        encode_seq(ff, SEQ_16X9, wav_path, OUT_16X9)
        encode_seq(ff, SEQ_9X16, wav_path, OUT_9X16)


if __name__ == "__main__":
    main()
