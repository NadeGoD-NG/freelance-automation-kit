"""Standalone client-ready vertical Shorts/Reels clipper.

Takes a client-owned video URL or local MP4/MKV file, transcribes English speech
with word-level timestamps via faster-whisper, scores high-retention segments,
and exports 1080x1920 MP4 clips with animated 3-word pop-up captions, optional
top hook banner, final-3s CTA pill, thumbnail JPG, and JSON metadata manifest.
"""
import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import av
import numpy as np
from faster_whisper import WhisperModel

# Ensure venv bin (ffmpeg, yt-dlp) and /usr/local/bin (node) are on PATH
_VENV_BIN = os.path.dirname(os.path.abspath(sys.executable))
os.environ["PATH"] = os.pathsep.join([_VENV_BIN, "/usr/local/bin", os.environ.get("PATH", "")])

HOOK_KEYWORDS = {
    "secret", "mistake", "never", "why", "truth", "actually", "insane",
    "million", "percent", "lesson", "hack", "stop", "best", "worst",
    "problem", "solution", "realize", "crazy",
}


def ass_time(seconds):
    """Format seconds as ASS timestamp H:MM:SS.cc."""
    s = max(0.0, float(seconds))
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    sec = s % 60
    return f"{h}:{m:02d}:{sec:05.2f}"


def sanitize_ass_text(text):
    """Escape characters that conflict with ASS override tags."""
    return str(text or "").replace("{", "(").replace("}", ")").replace("\\", " ").replace("\n", " ").strip()


def find_executable(name):
    """Locate executable inside venv bin or PATH."""
    candidate = os.path.join(_VENV_BIN, name)
    if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
        return candidate
    return shutil.which(name)


def download_source(url, work_dir, max_seconds):
    """Download a video URL reliably over IPv4 via native yt-dlp, then slice locally if max_seconds > 0."""
    ytdlp = find_executable("yt-dlp")
    base_cmd = [ytdlp] if ytdlp else [sys.executable, "-m", "yt_dlp"]
    base_cmd.append("--force-ipv4")
    if os.path.isfile("/usr/local/bin/node"):
        base_cmd.extend(["--js-runtimes", "node:/usr/local/bin/node"])
    raw_path = os.path.join(work_dir, "raw_source.mp4")
    out_path = os.path.join(work_dir, "source.mkv")
    max_s = int(max_seconds or 0)

    print(f"Downloading video over IPv4 from {url} ...")
    cmd = list(base_cmd) + [
        "--no-check-certificates",
        "-f", "b[height<=720][ext=mp4]/b[ext=mp4]/bv[height<=720][vcodec^=avc]+ba[ext=m4a]/b[height<=720]/b",
        "--merge-output-format", "mp4",
        "-o", raw_path,
        url,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    if res.returncode != 0 or not os.path.isfile(raw_path):
        tail = (res.stderr or res.stdout or "")[-600:]
        raise RuntimeError(f"yt-dlp download failed:\n{tail}")

    if max_s > 0:
        ff_cmd = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-ss", "20", "-t", str(max_s), "-i", raw_path,
            "-c", "copy", out_path,
        ]
        fres = subprocess.run(ff_cmd, capture_output=True, text=True, timeout=60)
        if fres.returncode == 0 and os.path.isfile(out_path) and os.path.getsize(out_path) > 50_000:
            os.remove(raw_path)
            return out_path
    return raw_path


def probe_video_info(path):
    """Return (duration_s, width, height) using PyAV."""
    with av.open(path) as container:
        if not container.streams.video:
            raise RuntimeError(f"No video stream found in {path}")
        vs = container.streams.video[0]
        width = int(vs.codec_context.width or 1280)
        height = int(vs.codec_context.height or 720)
        dur = 0.0
        if container.duration is not None:
            dur = float(container.duration) / float(av.time_base)
        elif vs.duration is not None and vs.time_base is not None:
            dur = float(vs.duration * vs.time_base)
    return dur, width, height


def load_audio_16k(path):
    """Decode audio track into mono 16kHz float32 numpy array via PyAV."""
    resampler = av.audio.resampler.AudioResampler(format="flt", layout="mono", rate=16000)
    chunks = []
    with av.open(path) as container:
        if not container.streams.audio:
            raise RuntimeError(f"No audio stream found in {path}")
        astream = container.streams.audio[0]
        for frame in container.decode(astream):
            resampled = resampler.resample(frame)
            if not resampled:
                continue
            for rframe in resampled:
                arr = rframe.to_ndarray()
                chunks.append(arr.reshape(-1))
        for rframe in resampler.resample(None):
            arr = rframe.to_ndarray()
            chunks.append(arr.reshape(-1))
    if not chunks:
        raise RuntimeError("Decoded audio stream is empty.")
    return np.concatenate(chunks).astype(np.float32)


def compute_rms_spikes(audio, sr=16000, hop=0.5):
    """Compute robust z-score RMS energy spikes per hop window."""
    hop_samples = max(1, int(sr * hop))
    n_hops = len(audio) // hop_samples
    if n_hops == 0:
        return np.zeros(1, dtype=np.float32)
    trimmed = audio[: n_hops * hop_samples].reshape(n_hops, hop_samples)
    rms = np.sqrt(np.mean(trimmed * trimmed, axis=1) + 1e-10)
    db = 20.0 * np.log10(rms + 1e-8)
    med = float(np.median(db))
    mad = float(np.median(np.abs(db - med))) + 1.0
    return (db - med) / mad


def transcribe_words(audio, model_size="base"):
    """Transcribe English speech with word-level timestamps on CPU (int8)."""
    print(f"Transcribing audio with faster-whisper ({model_size}, cpu/int8) ...")
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, _ = model.transcribe(
        audio,
        language="en",
        word_timestamps=True,
        vad_filter=True,
        beam_size=1,
    )
    words = []
    for seg in segments:
        if not seg.words:
            continue
        for w in seg.words:
            txt = (w.word or "").strip()
            if txt:
                words.append((float(w.start), float(w.end), txt))
    print(f"Transcribed {len(words)} words.")
    return words


def select_best_clips(audio, words, duration, n_clips=3, clip_len=30, lead_in=8):
    """Select top non-overlapping clip windows using energy spikes, speech density, and hook cues."""
    if duration <= 0.5:
        return []
    eff_len = min(float(clip_len), float(duration))
    if duration <= eff_len + 2.0:
        ws = [w for w in words if 0.0 <= w[0] < eff_len]
        return [(1.0, 0.0, ws)]

    hop = 0.5
    spikes = compute_rms_spikes(audio, sr=16000, hop=hop)
    candidates = []
    step = 2.0
    t = 0.0
    max_start = max(0.0, duration - eff_len)
    while t <= max_start:
        end_t = t + eff_len
        ws = [w for w in words if t <= w[0] < end_t]
        word_count = len(ws)
        if word_count < 8:
            t += step
            continue
        speech_density = min(word_count / max(1.0, eff_len), 4.0)
        peak_center = t + min(float(lead_in), eff_len * 0.5)
        idx_a = max(0, int((peak_center - 4.0) / hop))
        idx_b = min(len(spikes), int((peak_center + 8.0) / hop))
        if idx_b > idx_a:
            energy_score = float(np.percentile(spikes[idx_a:idx_b], 85))
        else:
            energy_score = 0.0
        lower_tokens = [re.sub(r"[^a-z]", "", w[2].lower()) for w in ws]
        hook_hits = sorted({tok for tok in lower_tokens if tok in HOOK_KEYWORDS})
        hook_score = min(len(hook_hits), 5) * 0.9
        # Slight bonus for starting close to a speech boundary rather than mid-word
        first_gap = ws[0][0] - t
        boundary_bonus = 0.4 if 0.0 <= first_gap <= 1.2 else 0.0
        total_score = round(max(0.0, energy_score) * 0.8 + speech_density * 1.1 + hook_score + boundary_bonus, 2)
        candidates.append((total_score, round(t, 2), ws))
        t += step

    if not candidates:
        fallback_start = 0.0
        ws = [w for w in words if fallback_start <= w[0] < eff_len]
        return [(0.5, fallback_start, ws)]

    candidates.sort(key=lambda item: item[0], reverse=True)
    selected = []
    for sc, start, ws in candidates:
        if any(abs(start - prev[1]) < eff_len for prev in selected):
            continue
        selected.append((sc, start, ws))
        if len(selected) >= n_clips:
            break
    selected.sort(key=lambda item: item[1])
    return selected


def suggest_title(ws, index):
    """Build a concise suggested Short title from the strongest phrase in the transcript."""
    text = " ".join(w[2] for w in ws).strip()
    if not text:
        return f"Highlight Clip #{index}"
    sentences = [s.strip() for s in re.split(r"[.!?]+", text) if len(s.strip().split()) >= 4]
    chosen = None
    for s in sentences:
        low_words = {re.sub(r"[^a-z]", "", tok.lower()) for tok in s.split()}
        if low_words & HOOK_KEYWORDS:
            chosen = s
            break
    if not chosen:
        chosen = sentences[0] if sentences else text
    chosen = re.sub(r"\s+", " ", chosen).strip()
    if len(chosen) > 68:
        chosen = chosen[:65].rsplit(" ", 1)[0].rstrip(",;:") + "..."
    return chosen


def write_ass_captions(path, words, start, length, client_name, top_banner=""):
    """Write 1080x1920 ASS subtitles: 3-word pop-up phrases, yellow active word, banner, and final-3s CTA pill."""
    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        "PlayResX: 1080\n"
        "PlayResY: 1920\n"
        "WrapStyle: 2\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,"
        "Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,"
        "Alignment,MarginL,MarginR,MarginV,Encoding\n"
        "Style: Word,Arial Black,84,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,7,3,2,48,48,420,1\n"
        "Style: Banner,Arial Black,44,&H0000D7FF,&H00FFFFFF,&H00000000,&HC8000000,-1,0,0,0,100,100,1,0,3,10,0,8,56,56,240,1\n"
        "Style: Cta,Arial Black,40,&H0000D7FF,&H00FFFFFF,&H00000000,&HC8000000,-1,0,0,0,100,100,0,0,3,12,0,2,56,56,300,1\n\n"
        "[Events]\n"
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
    )
    events = []
    end = start + float(length)
    inside = [w for w in words if start <= w[0] < end]

    groups = []
    cur = []
    for s, e, txt in inside:
        clean = sanitize_ass_text(txt).upper()
        if not clean:
            continue
        if cur and (len(cur) >= 3 or (s - cur[-1][1]) > 0.65 or sum(len(x[2]) + 1 for x in cur) + len(clean) > 22):
            groups.append(cur)
            cur = []
        cur.append((s, e, clean))
    if cur:
        groups.append(cur)

    for gi, phrase in enumerate(groups):
        phrase_end = phrase[-1][1] + 0.35
        if gi + 1 < len(groups):
            phrase_end = min(phrase_end, groups[gi + 1][0][0])
        for i, (s, _, _) in enumerate(phrase):
            t_on = max(0.0, s - start)
            t_off = (phrase[i + 1][0] - start) if (i + 1 < len(phrase)) else (phrase_end - start)
            t_off = min(float(length), t_off)
            a_str = ass_time(t_on)
            b_str = ass_time(t_off)
            if b_str <= a_str:
                continue
            parts = []
            for j, (_, _, tok) in enumerate(phrase):
                if j < i:
                    parts.append(r"{\alpha&H00&\c&HFFFFFF&\fscx100\fscy100}" + tok)
                elif j == i:
                    parts.append(r"{\alpha&H00&\c&H00D7FF&\fscx114\fscy114\t(0,110,\fscx100\fscy100)}" + tok)
                else:
                    parts.append(r"{\alpha&HFF&\fscx100\fscy100}" + tok)
            chars = sum(len(p[2]) for p in phrase) + max(0, len(phrase) - 1)
            fs = max(62, min(100, int(980 / (0.76 * max(1, chars)))))
            joined = " ".join(parts)
            events.append(f"Dialogue: 0,{a_str},{b_str},Word,,0,0,0,,{{\\fs{fs}}}{joined}")

    clean_banner = sanitize_ass_text(top_banner).upper()
    if clean_banner:
        events.append(f"Dialogue: 2,{ass_time(0.0)},{ass_time(length)},Banner,,0,0,0,,{clean_banner}")

    clean_client = sanitize_ass_text(client_name)
    if clean_client and length >= 5.0:
        cta_start = max(0.0, float(length) - 3.0)
        events.append(f"Dialogue: 2,{ass_time(cta_start)},{ass_time(length)},Cta,,0,0,0,,Follow {clean_client}")

    with open(path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(events) + "\n")


def build_video_filter(layout, ass_filename):
    """Build FFmpeg filter_complex graph for 1080x1920 vertical output."""
    if layout == "fill":
        return (
            "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,"
            "crop=1080:1920,setsar=1,"
            f"ass={ass_filename}[vout]"
        )
    return (
        "[0:v]split=2[bg][fg];"
        "[bg]scale=1080:1920:force_original_aspect_ratio=increase,"
        "crop=1080:1920,boxblur=24:6,eq=brightness=-0.18:saturation=0.80[bgb];"
        "[fg]scale=1080:1920:force_original_aspect_ratio=decrease[fgs];"
        "[bgb][fgs]overlay=(W-w)/2:(H-h)/2,setsar=1,"
        f"ass={ass_filename}[vout]"
    )


def encode_clip(source_path, start, length, layout, ass_path, out_mp4, out_thumb):
    """Encode a vertical clip with burned ASS captions, -14 LUFS audio, and extract thumbnail."""
    ffmpeg = find_executable("ffmpeg") or "ffmpeg"
    work_dir = os.path.dirname(ass_path)
    ass_name = os.path.basename(ass_path)
    vfilter = build_video_filter(layout, ass_name)
    cmd = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-ss", f"{float(start):.2f}",
        "-i", os.path.abspath(source_path),
        "-t", f"{float(length):.2f}",
        "-filter_complex", vfilter,
        "-map", "[vout]",
        "-map", "0:a:0",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-pix_fmt", "yuv420p",
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=9",
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart",
        os.path.abspath(out_mp4),
    ]
    res = subprocess.run(cmd, cwd=work_dir, capture_output=True, text=True)
    if res.returncode != 0 or not os.path.isfile(out_mp4):
        tail = (res.stderr or "")[-400:]
        raise RuntimeError(f"ffmpeg encode failed:\n{tail}")

    probe_t = max(0.5, float(length) * 0.45)
    t_cmd = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-ss", f"{probe_t:.2f}",
        "-i", os.path.abspath(out_mp4),
        "-vframes", "1", "-q:v", "2",
        os.path.abspath(out_thumb),
    ]
    subprocess.run(t_cmd, capture_output=True, text=True)
    return os.path.isfile(out_thumb)


def main():
    ap = argparse.ArgumentParser(
        description="Turn any client-owned video URL or MP4 into captioned 1080x1920 vertical Shorts/Reels."
    )
    src_group = ap.add_mutually_exclusive_group(required=True)
    src_group.add_argument("--url", help="Video URL (downloaded with yt-dlp).")
    src_group.add_argument("--file", help="Path to local MP4/MKV file.")
    ap.add_argument("--client-name", default="@YourChannel", help="Handle displayed in final-3s CTA pill.")
    ap.add_argument("--top-banner", default="", help="Optional short hook banner at top of frame.")
    ap.add_argument("--clips", type=int, default=3, help="Number of Shorts to generate (default: 3).")
    ap.add_argument("--length", type=int, default=30, help="Target clip length in seconds (default: 30).")
    ap.add_argument("--lead-in", type=int, default=8, help="Lead-in offset before peak energy (default: 8).")
    ap.add_argument("--max-seconds", type=int, default=600, help="Max seconds to download when using --url (default: 600).")
    ap.add_argument("--layout", choices=["fit", "fill"], default="fit", help="fit (blurred backdrop) or fill (center crop).")
    ap.add_argument("--model", default="base", help="faster-whisper model size (e.g. tiny, base, small).")
    ap.add_argument("--out-dir", default="demos/shorts_output", help="Output folder for MP4, JPG, and JSON files.")
    args = ap.parse_args()

    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    work_dir = tempfile.mkdtemp(prefix="client_clipper_")
    try:
        if args.url:
            source_path = download_source(args.url, work_dir, args.max_seconds)
            source_ref = args.url
        else:
            source_path = os.path.abspath(args.file)
            if not os.path.isfile(source_path):
                sys.exit(f"File not found: {source_path}")
            source_ref = source_path

        duration, width, height = probe_video_info(source_path)
        print(f"Source ready: {width}x{height}, {duration:.1f}s")

        audio = load_audio_16k(source_path)
        words = transcribe_words(audio, model_size=args.model)
        eff_len = min(float(args.length), duration)
        picks = select_best_clips(audio, words, duration, n_clips=max(1, args.clips), clip_len=eff_len, lead_in=args.lead_in)
        if not picks:
            sys.exit("No suitable clips found.")

        generated = []
        for idx, (score, start, ws) in enumerate(picks, 1):
            stem = f"clip-{idx:02d}"
            ass_path = os.path.join(work_dir, f"{stem}.ass")
            mp4_path = os.path.join(out_dir, f"{stem}.mp4")
            thumb_path = os.path.join(out_dir, f"{stem}_thumb.jpg")
            json_path = os.path.join(out_dir, f"{stem}.json")

            write_ass_captions(ass_path, words, start, eff_len, args.client_name, top_banner=args.top_banner)
            print(f"Encoding {stem}.mp4 (start={start:.1f}s, len={eff_len:.1f}s, score={score:.2f}, layout={args.layout}) ...")
            has_thumb = encode_clip(source_path, start, eff_len, args.layout, ass_path, mp4_path, thumb_path)

            title = suggest_title(ws, idx)
            transcript_text = " ".join(w[2] for w in ws).strip()
            manifest = {
                "clip": os.path.basename(mp4_path),
                "thumbnail": os.path.basename(thumb_path) if has_thumb else None,
                "suggested_title": title,
                "client_name": args.client_name,
                "top_banner": args.top_banner,
                "source": source_ref,
                "start_seconds": round(float(start), 2),
                "duration_seconds": round(float(eff_len), 2),
                "layout": args.layout,
                "score": score,
                "transcript": transcript_text,
                "created_at": dt.datetime.utcnow().isoformat() + "Z",
            }
            with open(json_path, "w", encoding="utf-8") as mf:
                json.dump(manifest, mf, indent=2, ensure_ascii=False)
            generated.append(manifest)
            print(f"Saved {mp4_path} | title={title!r}")

        print(f"Done. Generated {len(generated)} clip(s) in {out_dir}")
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
