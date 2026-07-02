"""audio_qc 自癒合成：逐句合成 → ASR 回轉驗證(CER + 長度比) → 不合格換 seed/加 timesteps 重生。
這是打敗 VoxCPM「隨機吞句/亂生」的核心，也是 pipeline 的 audio_qc 品質閘。
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from autopodcast.tts.base import TTSBackend, TTSRequest
from autopodcast.text.similarity import cer as _cer, length_ratio as _len_ratio


@dataclass
class VerifiedChunk:
    text: str
    audio: np.ndarray
    sample_rate: int
    cer: float
    len_ratio: float
    attempts: int
    accepted: bool
    asr_text: str = ""


def synthesize_verified(
    text: str,
    backend: TTSBackend,
    ref_wav_path: str,
    ref_text: str | None,
    transcribe_fn: Callable[[np.ndarray, int], str],
    *,
    expected_text: str | None = None,
    max_cer: float = 0.25,
    len_lo: float = 0.7,
    len_hi: float = 1.4,
    max_attempts: int = 4,
    base_seed: int = 1234,
    timesteps_schedule: tuple[int, ...] = (30, 30, 40, 50),
) -> VerifiedChunk:
    """合成單句並用 ASR 驗證。挑「通過門檻」的第一個結果；全失敗則回傳最佳嘗試(accepted=False)。
    驗證準則：CER <= max_cer 且 len_lo <= 長度比 <= len_hi。
    長度比是抓「吞句(<<1)/過度生成(>>1)」的最強訊號；CER 抓亂掉。
    """
    expected = expected_text if expected_text is not None else text
    best: VerifiedChunk | None = None

    for i in range(max_attempts):
        ts = timesteps_schedule[min(i, len(timesteps_schedule) - 1)]
        req = TTSRequest(text=text, ref_wav_path=ref_wav_path, ref_text=ref_text,
                         seed=base_seed + i * 1000, timesteps=ts)
        res = backend.synthesize(req)
        asr = transcribe_fn(res.audio, res.sample_rate)
        c = _cer(expected, asr)
        lr = _len_ratio(expected, asr)
        cand = VerifiedChunk(text=text, audio=res.audio, sample_rate=res.sample_rate,
                             cer=c, len_ratio=lr, attempts=i + 1,
                             accepted=(c <= max_cer and len_lo <= lr <= len_hi),
                             asr_text=asr)
        if cand.accepted:
            return cand
        # 追蹤最佳：優先長度比落在範圍內，其次 CER 最低
        if best is None or _better(cand, best, len_lo, len_hi):
            best = cand

    return best  # type: ignore[return-value]


def synthesize_length_checked(
    text: str,
    backend: TTSBackend,
    ref_wav_path: str,
    ref_text: str | None,
    *,
    max_attempts: int = 3,
    base_seed: int = 1234,
    min_cps: float = 2.5,
    max_cps: float = 11.0,
    min_dur: float = 0.7,
    target_cps: float = 5.0,
    timesteps_schedule: tuple[int, ...] = (30, 30, 40),
) -> VerifiedChunk:
    """純長度守門（不需 ASR，快）：以「字/秒」判斷掉字(太快)或拖長/重複(太慢)，
    異常就換 seed 重生；全失敗挑語速最接近 target_cps 的。len_ratio 欄存 cps 供記錄。"""
    from autopodcast.tts.base import TTSRequest
    best: VerifiedChunk | None = None
    best_score = 1e9
    for i in range(max_attempts):
        ts = timesteps_schedule[min(i, len(timesteps_schedule) - 1)]
        res = backend.synthesize(TTSRequest(
            text=text, ref_wav_path=ref_wav_path, ref_text=ref_text,
            seed=base_seed + i * 1000, timesteps=ts))
        dur = len(res.audio) / res.sample_rate
        cps = len(text) / dur if dur > 0 else 1e9
        ok = dur >= min_dur and min_cps <= cps <= max_cps
        vc = VerifiedChunk(text=text, audio=res.audio, sample_rate=res.sample_rate,
                           cer=-1.0, len_ratio=round(cps, 2), attempts=i + 1,
                           accepted=ok, asr_text="")
        if ok:
            return vc
        score = abs(cps - target_cps)
        if best is None or score < best_score:
            best, best_score = vc, score
    return best  # type: ignore[return-value]


def _in_len(c: VerifiedChunk, lo: float, hi: float) -> bool:
    return lo <= c.len_ratio <= hi


def _better(a: VerifiedChunk, b: VerifiedChunk, lo: float, hi: float) -> bool:
    ain, bin_ = _in_len(a, lo, hi), _in_len(b, lo, hi)
    if ain != bin_:
        return ain            # 長度比達標者較佳
    return a.cer < b.cer      # 否則 CER 較低者較佳


@dataclass
class DocumentResult:
    chunks: list[VerifiedChunk] = field(default_factory=list)

    @property
    def all_accepted(self) -> bool:
        return all(c.accepted for c in self.chunks)

    @property
    def mean_cer(self) -> float:
        return float(np.mean([c.cer for c in self.chunks])) if self.chunks else 0.0
