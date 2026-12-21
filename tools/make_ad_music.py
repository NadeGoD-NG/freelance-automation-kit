"""Generate a royalty-free, upbeat 116 BPM modern tech ad background track.

Pure numpy + stdlib wave output (44.1kHz stereo 16-bit PCM).
Progression: Am9 -> Fmaj7 -> Cmaj7 -> G6 (warm SaaS keynote aesthetic).
"""
import math
import os
import sys
import wave
from typing import List, Tuple

import numpy as np

SR = 44100


def _midi_to_hz(m: float) -> float:
    return 440.0 * (2.0 ** ((m - 69.0) / 12.0))


def _fft_lowpass(sig: np.ndarray, cutoff_hz: float, sr: int = SR) -> np.ndarray:
    n = len(sig)
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    spec = np.fft.rfft(sig)
    # Smooth 2nd-order rolloff
    resp = 1.0 / np.sqrt(1.0 + (freqs / cutoff_hz) ** 4)
    return np.fft.irfft(spec * resp, n=n).astype(np.float32)


def _fft_highpass(sig: np.ndarray, cutoff_hz: float, sr: int = SR) -> np.ndarray:
    n = len(sig)
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    spec = np.fft.rfft(sig)
    safe_f = np.maximum(freqs, 1e-6)
    resp = 1.0 / np.sqrt(1.0 + (cutoff_hz / safe_f) ** 4)
    resp[0] = 0.0
    return np.fft.irfft(spec * resp, n=n).astype(np.float32)


def _soft_clip(x: np.ndarray, drive: float = 1.15) -> np.ndarray:
    return np.tanh(x * drive) / np.tanh(drive)


def _adsr(n: int, attack_s: float, release_s: float, sr: int = SR) -> np.ndarray:
    env = np.ones(n, dtype=np.float32)
    a = min(n, max(1, int(attack_s * sr)))
    r = min(n, max(1, int(release_s * sr)))
    env[:a] = np.linspace(0.0, 1.0, a, dtype=np.float32) ** 0.7
    env[-r:] *= np.linspace(1.0, 0.0, r, dtype=np.float32) ** 1.4
    return env


def compose_ad_music(duration_s: float, out_wav: str, bpm: float = 116.0) -> str:
    n_samples = int(round(duration_s * SR))
    t_full = np.arange(n_samples, dtype=np.float32) / float(SR)
    rng = np.random.default_rng(2026)

    beat_s = 60.0 / bpm
    bar_s = beat_s * 4.0

    # Warm SaaS keynote progression (Am9 -> Fmaj7 -> Cmaj7 -> G6)
    chords: List[Tuple[int, List[int]]] = [
        (45, [57, 60, 64, 67, 71]),  # Am9
        (41, [53, 57, 60, 64, 69]),  # Fmaj7
        (48, [55, 60, 64, 67, 71]),  # Cmaj7
        (43, [55, 59, 62, 64, 67]),  # G6
    ]
    arp_patterns = [
        [0, 2, 4, 3, 2, 1, 3, 4],
        [0, 2, 3, 4, 2, 3, 1, 2],
        [0, 1, 2, 4, 3, 2, 4, 3],
        [0, 2, 3, 4, 2, 1, 2, 4],
    ]

    pad_l = np.zeros(n_samples, dtype=np.float32)
    pad_r = np.zeros(n_samples, dtype=np.float32)
    bass = np.zeros(n_samples, dtype=np.float32)
    pluck_l = np.zeros(n_samples, dtype=np.float32)
    pluck_r = np.zeros(n_samples, dtype=np.float32)
    drums_l = np.zeros(n_samples, dtype=np.float32)
    drums_r = np.zeros(n_samples, dtype=np.float32)

    n_bars = int(math.ceil(duration_s / bar_s)) + 1

    # 1. Lush warm detuned pad chords + deep rounded bass
    for b_idx in range(n_bars):
        start_s = b_idx * bar_s
        i0 = int(start_s * SR)
        if i0 >= n_samples:
            break
        bar_n = int((bar_s + 0.35) * SR)
        i1 = min(n_samples, i0 + bar_n)
        seg_n = i1 - i0
        t = np.arange(seg_n, dtype=np.float32) / float(SR)

        bass_note, notes = chords[b_idx % len(chords)]
        env = _adsr(seg_n, attack_s=0.18, release_s=0.45)

        # Stereo detuned warm saw-lite pad (fundamental + gentle 2nd/3rd harmonics)
        for k, midi in enumerate(notes):
            f = _midi_to_hz(midi)
            detune = 0.0032 * (1 if k % 2 == 0 else -1)
            fl = f * (1.0 - detune)
            fr = f * (1.0 + detune)
            ph = (k * 0.73)
            wl = (
                np.sin(2.0 * np.pi * fl * t + ph)
                + 0.25 * np.sin(4.0 * np.pi * fl * t + ph)
                + 0.08 * np.sin(6.0 * np.pi * fl * t)
            )
            wr = (
                np.sin(2.0 * np.pi * fr * t + ph + 0.2)
                + 0.25 * np.sin(4.0 * np.pi * fr * t + ph + 0.2)
                + 0.08 * np.sin(6.0 * np.pi * fr * t)
            )
            pan = 0.32 + 0.36 * (k / float(max(1, len(notes) - 1)))
            gain = 0.055 * (1.0 - 0.08 * k)
            pad_l[i0:i1] += wl * env * gain * (1.0 - pan * 0.5)
            pad_r[i0:i1] += wr * env * gain * (0.5 + pan * 0.5)

        # Gentle breathing 8th-note bass pulse
        bf = _midi_to_hz(bass_note)
        for beat in range(4):
            bi0 = int((start_s + beat * beat_s) * SR)
            if bi0 >= n_samples:
                break
            bn = int(beat_s * 0.92 * SR)
            bi1 = min(n_samples, bi0 + bn)
            bt = np.arange(bi1 - bi0, dtype=np.float32) / float(SR)
            b_env = np.minimum(1.0, bt / 0.015) * np.exp(-bt * 3.1)
            bw = np.sin(2.0 * np.pi * bf * bt) + 0.28 * np.sin(4.0 * np.pi * bf * bt)
            bass[bi0:bi1] += bw * b_env * 0.20

        # Delicate bright arpeggiated electric-keys plucks (8th notes)
        pat = arp_patterns[b_idx % len(arp_patterns)]
        for step in range(8):
            pi0 = int((start_s + step * beat_s * 0.5) * SR)
            if pi0 >= n_samples:
                break
            pn = int(0.42 * SR)
            pi1 = min(n_samples, pi0 + pn)
            pt = np.arange(pi1 - pi0, dtype=np.float32) / float(SR)
            note_midi = notes[pat[step] % len(notes)] + 12
            pf = _midi_to_hz(note_midi)
            p_env = np.minimum(1.0, pt / 0.008) * np.exp(-pt * 7.8)
            pw = (
                np.sin(2.0 * np.pi * pf * pt)
                + 0.22 * np.sin(4.0 * np.pi * pf * pt) * np.exp(-pt * 12.0)
            )
            vel = 0.068 if step % 2 == 0 else 0.044
            pan_p = 0.25 if step % 2 == 0 else 0.75
            pluck_l[pi0:pi1] += pw * p_env * vel * (1.0 - pan_p * 0.55)
            pluck_r[pi0:pi1] += pw * p_env * vel * (0.45 + pan_p * 0.55)

        # Subtle modern commercial percussion (soft kick on 1/3 + gentle offbeat groove, soft snap on 2/4, brushed shaker)
        for beat in range(4):
            ki0 = int((start_s + beat * beat_s) * SR)
            if ki0 >= n_samples:
                break
            # Soft rounded kick on every beat (slightly softer on 2 & 4)
            kn = int(0.18 * SR)
            ki1 = min(n_samples, ki0 + kn)
            kt = np.arange(ki1 - ki0, dtype=np.float32) / float(SR)
            k_freq = 48.0 + 78.0 * np.exp(-kt * 28.0)
            k_phase = 2.0 * np.pi * np.cumsum(k_freq) / float(SR)
            k_env = np.minimum(1.0, kt / 0.004) * np.exp(-kt * 16.0)
            k_amp = 0.20 if beat in (0, 2) else 0.14
            kick = np.sin(k_phase) * k_env * k_amp
            drums_l[ki0:ki1] += kick
            drums_r[ki0:ki1] += kick

            # Soft muted rim/clap on beats 2 & 4 (skip very first bar for smooth intro)
            if beat in (1, 3) and b_idx >= 0:
                sn = int(0.085 * SR)
                si1 = min(n_samples, ki0 + sn)
                st_len = si1 - ki0
                st = np.arange(st_len, dtype=np.float32) / float(SR)
                s_env = np.minimum(1.0, st / 0.002) * np.exp(-st * 42.0)
                noise = rng.standard_normal(st_len).astype(np.float32) * s_env * 0.048
                tone = np.sin(2.0 * np.pi * 195.0 * st) * s_env * 0.025
                drums_l[ki0:si1] += (noise + tone) * 0.92
                drums_r[ki0:si1] += (noise + tone) * 1.0

        # Light 8th-note brushed shaker
        for step in range(8):
            hi0 = int((start_s + step * beat_s * 0.5) * SR)
            if hi0 >= n_samples:
                break
            hn = int(0.055 * SR)
            hi1 = min(n_samples, hi0 + hn)
            h_len = hi1 - hi0
            ht = np.arange(h_len, dtype=np.float32) / float(SR)
            h_env = np.minimum(1.0, ht / 0.003) * np.exp(-ht * 55.0)
            h_vel = 0.020 if step % 2 == 1 else 0.011
            h_noise = rng.standard_normal(h_len).astype(np.float32) * h_env * h_vel
            drums_l[hi0:hi1] += h_noise * (0.8 if step % 2 == 0 else 1.0)
            drums_r[hi0:hi1] += h_noise * (1.0 if step % 2 == 0 else 0.8)

    # Filter buses for silky, voice-friendly frequency space
    pad_l = _fft_lowpass(pad_l, 1700.0)
    pad_r = _fft_lowpass(pad_r, 1700.0)
    pluck_l = _fft_lowpass(_fft_highpass(pluck_l, 260.0), 4200.0)
    pluck_r = _fft_lowpass(_fft_highpass(pluck_r, 260.0), 4200.0)
    bass = _fft_lowpass(bass, 220.0)
    drums_l = _fft_lowpass(drums_l, 6800.0)
    drums_r = _fft_lowpass(drums_r, 6800.0)

    # Gentle shimmer echo on plucks
    d_n = int(beat_s * 0.75 * SR)
    if d_n < n_samples:
        echo_l = np.zeros(n_samples, dtype=np.float32)
        echo_r = np.zeros(n_samples, dtype=np.float32)
        echo_l[d_n:] = pluck_r[:-d_n] * 0.30
        echo_r[d_n:] = pluck_l[:-d_n] * 0.30
        pluck_l += echo_l
        pluck_r += echo_r

    # Gentle kick sidechain breathing on pad
    pump = 1.0 - 0.22 * np.exp(-((t_full % beat_s) * 9.0))
    pad_l *= pump
    pad_r *= pump

    mix_l = pad_l + bass * 0.90 + pluck_l + drums_l
    mix_r = pad_r + bass * 0.90 + pluck_r + drums_r

    # Soft master fade-in and resolving fade-out
    fade_in = min(n_samples, int(0.35 * SR))
    fade_out = min(n_samples, int(1.60 * SR))
    env_master = np.ones(n_samples, dtype=np.float32)
    env_master[:fade_in] = np.linspace(0.0, 1.0, fade_in, dtype=np.float32) ** 0.8
    env_master[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32) ** 1.5
    mix_l *= env_master
    mix_r *= env_master

    mix_l = _soft_clip(mix_l, 1.15)
    mix_r = _soft_clip(mix_r, 1.15)
    peak = max(float(np.max(np.abs(mix_l))), float(np.max(np.abs(mix_r))), 1e-6)
    scale = 0.72 / peak
    mix_l *= scale
    mix_r *= scale

    pcm = np.stack([mix_l, mix_r], axis=1)
    pcm_i16 = np.clip(pcm * 32767.0, -32768, 32767).astype(np.int16)

    os.makedirs(os.path.dirname(os.path.abspath(out_wav)), exist_ok=True)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm_i16.tobytes())

    return out_wav


if __name__ == "__main__":
    dur = float(sys.argv[1]) if len(sys.argv) > 1 else 30.0
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "demos", "ad_music_bed.wav"
    )
    path = compose_ad_music(dur, out)
    print("[MUSIC] Wrote {} ({:.2f}s)".format(path, dur))
