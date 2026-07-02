"""把逐句音檔組裝成整段：段間插入隨機停頓（更像真人換氣），並回傳每段精確時間軸。
- 同一 role(段落)內的 chunk 之間：較短停頓；跨 role(段落邊界)：較長停頓。
- 每個 chunk 邊緣做極短 fade 避免 click。
- 回傳 (audio, sr, unit_times)；unit_times[i] = (start, end) 秒，供字幕/章節精確對齊。
"""
from __future__ import annotations
import random

import numpy as np


def _edge_fade(a: np.ndarray, n: int) -> np.ndarray:
    if n <= 0 or len(a) < 2 * n:
        return a
    a = a.astype(np.float32).copy()
    a[:n] *= np.linspace(0.0, 1.0, n, dtype=np.float32)
    a[-n:] *= np.linspace(1.0, 0.0, n, dtype=np.float32)
    return a


def assemble(
    clips: list[tuple[np.ndarray, int]],
    roles: list[str],
    *,
    within_pause: tuple[float, float] = (0.25, 0.5),
    boundary_pause: tuple[float, float] = (0.6, 1.0),
    edge_fade_ms: int = 8,
    seed: int = 0,
) -> tuple[np.ndarray, int, list[tuple[float, float]]]:
    if not clips:
        raise ValueError("clips must not be empty")
    rng = random.Random(seed)
    sr = clips[0][1]
    fade = int(edge_fade_ms / 1000 * sr)
    parts: list[np.ndarray] = []
    times: list[tuple[float, float]] = []
    cursor = 0.0
    prev_role: str | None = None
    for i, ((audio, csr), role) in enumerate(zip(clips, roles)):
        if csr != sr:
            raise ValueError(f"sample rate mismatch: {csr} != {sr}")
        a = _edge_fade(audio, fade)
        if i > 0:
            lo, hi = boundary_pause if role != prev_role else within_pause
            pause = rng.uniform(lo, hi)
            parts.append(np.zeros(int(pause * sr), dtype=np.float32))
            cursor += pause
        start = cursor
        parts.append(a)
        cursor += len(a) / sr
        times.append((round(start, 3), round(cursor, 3)))
        prev_role = role
    return np.concatenate(parts), sr, times
