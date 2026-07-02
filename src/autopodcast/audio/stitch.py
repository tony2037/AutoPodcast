from __future__ import annotations
import numpy as np


def stitch(clips: list[tuple[np.ndarray, int]],
           crossfade_s: float = 0.15) -> tuple[np.ndarray, int]:
    """把多段 (audio, sample_rate) 以線性 crossfade 串接。所有段須同 sample rate。"""
    if not clips:
        raise ValueError("clips must not be empty")
    sr = clips[0][1]
    out = clips[0][0].astype(np.float32).copy()
    n_xf = max(1, int(crossfade_s * sr))
    for audio, csr in clips[1:]:
        if csr != sr:
            raise ValueError(f"sample rate mismatch: {csr} != {sr}")
        audio = audio.astype(np.float32)
        k = min(n_xf, len(out), len(audio))
        if k > 0:
            fade_out = np.linspace(1.0, 0.0, k, dtype=np.float32)
            fade_in = np.linspace(0.0, 1.0, k, dtype=np.float32)
            out[-k:] = out[-k:] * fade_out + audio[:k] * fade_in
            out = np.concatenate([out, audio[k:]])
        else:
            out = np.concatenate([out, audio])
    return out, sr


def peak_normalize(audio: np.ndarray, peak_db: float = -1.0) -> np.ndarray:
    """把峰值縮放到 peak_db（dBFS）。靜音安全（原樣回傳）。"""
    audio = audio.astype(np.float32)
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak == 0.0:
        return audio
    target = 10 ** (peak_db / 20.0)
    return audio * (target / peak)
