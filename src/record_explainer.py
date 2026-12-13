"""Build the narrated 1080p H.264 explainer MP4 with ambient audio bed.

Steps:
1. Generate 4 chapter neural voiceovers with edge-tts.
2. Measure exact sample lengths, concatenate with clean pauses, and synthesize
   a warm low-pass-filtered ambient chord bed (-24 dB under narration).
3. Step deterministically through explainer_animation.html at 1920x1080 / 30fps
   synced to exact chapter timestamps and encode to docs/assets/explainer.mp4.
"""

from __future__ import annotations

import asyncio
import functools
import http.server
import math
import socketserver
import subprocess
import tempfile
import threading
import wave
from pathlib import Path

import edge_tts
import imageio_ffmpeg
import numpy as np
from playwright.sync_api import sync_playwright
from scipy.signal import butter, sosfiltfilt

BASE_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = BASE_DIR / "src"
ASSETS_DIR = BASE_DIR / "docs" / "assets"
POSTER_PATH = ASSETS_DIR / "explainer-poster.png"
MP4_PATH = ASSETS_DIR / "explainer.mp4"
OLD_WEBM_PATH = ASSETS_DIR / "explainer.webm"

SR = 48000
FPS = 30
VOICE = "en-US-AndrewMultilingualNeural"
FALLBACK_VOICE = "en-US-BrianMultilingualNeural"

CHAPTER_SCRIPTS = [
    (
        "c1",
        "I pulled 8,378 real speed dates to test two questions: "
        "do people date their checklist, and why do half get zero matches?",
    ),
    (
        "c2",
        "Upfront, daters filled out a 100-point survey. On real dates, only 26.6% matched "
        "their own top trait. Looks drove 48.3%, shared vibe and fun drove 50%, "
        "and over half of hesitant Nos had a Yes waiting.",
    ),
    (
        "c3",
        "Next, I replayed 21 dating rooms. Under winner-take-all crowding, 49.2% got zero matches. "
        "Gale-Shapley stable matching redirected blocked offers, cutting droughts to 2.7%, "
        "erasing regret pairs, and lifting real mutual couples by 72%.",
    ),
    (
        "c4",
        "Checklists miss chemistry, and one-sided ranking starves rooms. "
        "Conversation-first discovery plus two-sided market design fixes both.",
    ),
]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


async def synthesize_chapters(out_dir: Path) -> list[Path]:
    paths: list[Path] = []
    for key, text in CHAPTER_SCRIPTS:
        mp3_path = out_dir / f"{key}.mp3"
        try:
            comm = edge_tts.Communicate(text, VOICE, rate="+4%")
            await comm.save(str(mp3_path))
        except Exception:
            comm = edge_tts.Communicate(text, FALLBACK_VOICE, rate="+4%")
            await comm.save(str(mp3_path))
        paths.append(mp3_path)
    return paths


def decode_mp3_to_stereo(ffmpeg_exe: str, mp3_path: Path) -> np.ndarray:
    """Decode MP3 into float32 stereo numpy array (N, 2) at 48 kHz and trim silence."""
    cmd = [
        ffmpeg_exe,
        "-i",
        str(mp3_path),
        "-f",
        "f32le",
        "-ac",
        "2",
        "-ar",
        str(SR),
        "-",
    ]
    res = subprocess.run(cmd, capture_output=True, check=True)
    audio = np.frombuffer(res.stdout, dtype=np.float32).reshape(-1, 2).copy()

    # Trim silence (< -45 dB) with tiny 40ms padding
    mag = np.max(np.abs(audio), axis=1)
    thresh = 10 ** (-45 / 20)
    idx = np.where(mag > thresh)[0]
    if len(idx) > 0:
        pad = int(0.04 * SR)
        start = max(0, int(idx[0]) - pad)
        end = min(len(audio), int(idx[-1]) + pad)
        audio = audio[start:end]
    return audio


def synthesize_ambient_bed(total_samples: int) -> np.ndarray:
    """Create a warm, minimalist low-pass-filtered stereo ambient chord pad."""
    t = np.arange(total_samples, dtype=np.float64) / SR
    # Slow warm chord progression: Cmaj9 -> Am9 -> Fmaj9 -> G6
    chords = [
        [130.81, 196.00, 246.94, 293.66],
        [110.00, 164.81, 246.94, 261.63],
        [87.31, 130.81, 174.61, 220.00],
        [98.00, 146.83, 196.00, 246.94],
    ]
    bar_sec = total_samples / SR / len(chords)
    left = np.zeros(total_samples, dtype=np.float64)
    right = np.zeros(total_samples, dtype=np.float64)

    for idx, freqs in enumerate(chords):
        c_start = idx * bar_sec
        c_end = (idx + 1) * bar_sec
        # Smooth raised-cosine crossfade window overlapping slightly
        fade = 1.6
        w = np.zeros(total_samples, dtype=np.float64)
        mask = (t >= max(0.0, c_start - fade * 0.5)) & (t <= min(total_samples / SR, c_end + fade * 0.5))
        tm = t[mask]
        env = np.ones_like(tm)
        in_mask = tm < (c_start + fade * 0.5)
        if np.any(in_mask):
            env[in_mask] = 0.5 * (1 - np.cos(np.pi * np.clip((tm[in_mask] - (c_start - fade * 0.5)) / fade, 0, 1)))
        out_mask = tm > (c_end - fade * 0.5)
        if np.any(out_mask):
            env[out_mask] = np.minimum(
                env[out_mask],
                0.5 * (1 + np.cos(np.pi * np.clip((tm[out_mask] - (c_end - fade * 0.5)) / fade, 0, 1))),
            )
        w[mask] = env

        chord_l = np.zeros(total_samples, dtype=np.float64)
        chord_r = np.zeros(total_samples, dtype=np.float64)
        for j, f in enumerate(freqs):
            detune = 0.28 * (1 if j % 2 == 0 else -1)
            chord_l += 0.25 * np.sin(2 * np.pi * (f - detune) * t) + 0.04 * np.sin(4 * np.pi * f * t)
            chord_r += 0.25 * np.sin(2 * np.pi * (f + detune) * t) + 0.04 * np.sin(4 * np.pi * f * t)
        left += w * chord_l
        right += w * chord_r

    bed = np.stack([left, right], axis=1)
    # Warm 4th-order Butterworth low-pass at 480 Hz
    sos = butter(4, 480.0, btype="low", fs=SR, output="sos")
    bed[:, 0] = sosfiltfilt(sos, bed[:, 0])
    bed[:, 1] = sosfiltfilt(sos, bed[:, 1])

    # 1.5s fade-in and fade-out
    fade_n = min(int(1.5 * SR), total_samples // 3)
    ramp = 0.5 * (1 - np.cos(np.pi * np.arange(fade_n) / fade_n))
    bed[:fade_n] *= ramp[:, None]
    bed[-fade_n:] *= ramp[::-1, None]
    return bed.astype(np.float32)


def build_audio_track(ffmpeg_exe: str, work_dir: Path) -> tuple[Path, dict[str, float]]:
    mp3_paths = asyncio.run(synthesize_chapters(work_dir))
    clips = [decode_mp3_to_stereo(ffmpeg_exe, p) for p in mp3_paths]

    intro_pad = int(0.35 * SR)
    gap_pad = int(0.42 * SR)
    outro_pad = int(1.15 * SR)

    segments = [np.zeros((intro_pad, 2), dtype=np.float32)]
    cursor = intro_pad
    bounds: list[tuple[float, float]] = []

    for i, clip in enumerate(clips):
        c_start = cursor / SR
        segments.append(clip)
        cursor += len(clip)
        c_end = cursor / SR
        bounds.append((c_start, c_end))
        if i < len(clips) - 1:
            segments.append(np.zeros((gap_pad, 2), dtype=np.float32))
            cursor += gap_pad

    segments.append(np.zeros((outro_pad, 2), dtype=np.float32))
    voice = np.vstack(segments)
    total_samples = len(voice)

    # Normalize active voice RMS to -18 dBFS
    active_mask = np.max(np.abs(voice), axis=1) > 1e-3
    voice_rms = float(np.sqrt(np.mean(voice[active_mask] ** 2)))
    target_voice_rms = 10 ** (-18.0 / 20.0)
    voice *= target_voice_rms / max(voice_rms, 1e-6)

    # Synthesize ambient bed at -24 dB relative to voice (-42 dBFS RMS)
    bed = synthesize_ambient_bed(total_samples)
    bed_rms = float(np.sqrt(np.mean(bed ** 2)))
    target_bed_rms = 10 ** (-42.0 / 20.0)
    bed *= target_bed_rms / max(bed_rms, 1e-6)

    mixed = np.tanh((voice + bed) * 0.95) * 0.92
    pcm16 = np.clip(mixed * 32767.0, -32767, 32767).astype(np.int16)

    wav_path = work_dir / "mixed_audio.wav"
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm16.tobytes())

    cfg = {
        "total": round(total_samples / SR, 3),
        "c1Start": 0.0,
        "c1End": round(bounds[0][1] + 0.25, 3),
        "c2Start": round(bounds[0][1] + 0.25, 3),
        "c2End": round(bounds[1][1] + 0.25, 3),
        "c3Start": round(bounds[1][1] + 0.25, 3),
        "c3End": round(bounds[2][1] + 0.25, 3),
        "c4Start": round(bounds[2][1] + 0.25, 3),
        "c4End": round(total_samples / SR, 3),
    }
    return wav_path, cfg


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()

    with tempfile.TemporaryDirectory() as tmp_str:
        work_dir = Path(tmp_str)
        print("1. Generating chapter voiceovers & ambient bed...")
        wav_path, cfg = build_audio_track(ffmpeg_exe, work_dir)
        print(f"   Timeline synced: total={cfg['total']:.2f}s | chapters={cfg}")

        handler = functools.partial(QuietHandler, directory=str(SRC_DIR))
        with socketserver.TCPServer(("127.0.0.1", 0), handler) as httpd:
            port = httpd.server_address[1]
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            url = f"http://127.0.0.1:{port}/explainer_animation.html?manual=1"

            print("2. Rendering 1920x1080 frames at 30fps and encoding H.264 MP4...")
            with sync_playwright() as p:
                browser = p.chromium.launch()
                ctx = browser.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
                page = ctx.new_page()
                page.goto(url, wait_until="networkidle")
                page.evaluate("document.fonts.ready")
                page.evaluate("(c) => window.setTimelineConfig(c)", cfg)

                # Capture crisp 1080p PNG poster frame at Chapter 3 balanced state
                poster_t = cfg["c3Start"] + 0.82 * (cfg["c3End"] - cfg["c3Start"])
                page.evaluate("(t) => window.renderAt(t)", poster_t)
                page.wait_for_timeout(80)
                page.screenshot(path=str(POSTER_PATH))

                enc_cmd = [
                    ffmpeg_exe,
                    "-y",
                    "-f",
                    "image2pipe",
                    "-vcodec",
                    "mjpeg",
                    "-r",
                    str(FPS),
                    "-i",
                    "-",
                    "-i",
                    str(wav_path),
                    "-map",
                    "0:v:0",
                    "-map",
                    "1:a:0",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "medium",
                    "-crf",
                    "18",
                    "-pix_fmt",
                    "yuv420p",
                    "-movflags",
                    "+faststart",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "192k",
                    "-shortest",
                    str(MP4_PATH),
                ]
                proc = subprocess.Popen(enc_cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                assert proc.stdin is not None

                total_frames = int(math.ceil(cfg["total"] * FPS))
                for idx in range(total_frames):
                    page.evaluate("(t) => window.renderAt(t)", idx / FPS)
                    jpg_bytes = page.screenshot(type="jpeg", quality=95)
                    proc.stdin.write(jpg_bytes)
                    if (idx + 1) % 300 == 0 or idx + 1 == total_frames:
                        print(f"   Rendered frame {idx + 1}/{total_frames}")

                proc.stdin.close()
                _, err_bytes = proc.communicate()
                if proc.returncode != 0:
                    raise RuntimeError(f"ffmpeg failed:\n{err_bytes.decode(errors='ignore')}")

                ctx.close()
                browser.close()
            httpd.shutdown()

    # Re-encode at CRF 21 if over 8 MB to keep GitHub Pages loading snappy
    size_mb = MP4_PATH.stat().st_size / (1024 * 1024)
    if size_mb > 8.0:
        print(f"MP4 was {size_mb:.2f} MB (>8 MB); compressing gently to CRF 21...")
        tmp_mp4 = MP4_PATH.with_suffix(".tmp.mp4")
        subprocess.run(
            [
                ffmpeg_exe,
                "-y",
                "-i",
                str(MP4_PATH),
                "-c:v",
                "libx264",
                "-preset",
                "medium",
                "-crf",
                "21",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                "-c:a",
                "copy",
                str(tmp_mp4),
            ],
            check=True,
            capture_output=True,
        )
        tmp_mp4.replace(MP4_PATH)

    if OLD_WEBM_PATH.exists():
        OLD_WEBM_PATH.unlink()
        print(f"Removed old WebM: {OLD_WEBM_PATH}")

    print(f"Saved 1080p Poster: {POSTER_PATH} ({POSTER_PATH.stat().st_size / 1024:.1f} KB)")
    print(f"Saved 1080p MP4   : {MP4_PATH} ({MP4_PATH.stat().st_size / (1024 * 1024):.2f} MB)")


if __name__ == "__main__":
    main()
