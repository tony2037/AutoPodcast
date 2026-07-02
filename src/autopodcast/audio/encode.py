"""音訊編碼：wav → mp3（CBR mono，符合 podcast 規格）。用系統 ffmpeg。"""
from __future__ import annotations
import shutil
import subprocess
from pathlib import Path


def to_mp3(wav_path: str | Path, mp3_path: str | Path, *,
           bitrate_kbps: int = 96, channels: int = 1, sample_rate: int = 44100,
           tempo: float = 1.0) -> Path:
    """把 wav 轉成 CBR mono mp3。tempo<1 放慢語速(atempo,不變音高)。需要系統 ffmpeg。"""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("找不到 ffmpeg，請先安裝（brew install ffmpeg）")
    mp3_path = Path(mp3_path)
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-i", str(wav_path)]
    if abs(tempo - 1.0) > 1e-3:
        cmd += ["-filter:a", f"atempo={tempo}"]   # atempo 支援 0.5–2.0
    cmd += [
        "-ac", str(channels), "-ar", str(sample_rate),
        "-codec:a", "libmp3lame", "-b:a", f"{bitrate_kbps}k",
        str(mp3_path),
    ]
    subprocess.run(cmd, check=True)
    return mp3_path


def duration_seconds(path: str | Path) -> float:
    """用 ffprobe 讀音檔長度（秒）。"""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("找不到 ffprobe")
    out = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        check=True, capture_output=True, text=True,
    )
    return float(out.stdout.strip())
