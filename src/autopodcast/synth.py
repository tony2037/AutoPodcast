"""把逐字稿 segments 合成為音檔：逐段→正規化→中等長度 chunk→逐句 ASR 自癒→拼接。
回傳 (audio, sr, spoken_units, chunk_results)，spoken_units 供字幕/章節時間軸使用。"""
from __future__ import annotations
from typing import Callable

import numpy as np

from autopodcast.config import ShowContext
from autopodcast.models import Segment
from autopodcast.text.normalize import normalize_codeswitch
from autopodcast.text.chunk import chunk_text
from autopodcast.audio.verified import synthesize_verified, VerifiedChunk
from autopodcast.audio.stitch import stitch, peak_normalize
from autopodcast.tts.base import TTSBackend, TTSRequest


def _ref_text(ctx: ShowContext) -> str | None:
    p = ctx.ref_text_path
    return p.read_text().strip() if p.exists() else None


def synthesize_transcript(
    ctx: ShowContext,
    backend: TTSBackend,
    segments: list[Segment],
    transcribe_fn: Callable[[np.ndarray, int], str] | None = None,
    *,
    log: Callable[[str], None] = print,
) -> tuple[np.ndarray, int, list[tuple[str, str, float]], list[VerifiedChunk]]:
    """transcribe_fn 給定 → 逐句 ASR 自癒（同進程需注意 libav 衝突）；
    為 None → 每句只生一次（靠 backend 的 retry_badcase 當品質守門），不在迴圈內 ASR。"""
    tts_cfg = ctx.network.get("tts", {})
    qg = ctx.network.get("quality_gate", {})
    audio_cfg = ctx.network.get("audio", {})
    lo, hi = qg.get("len_ratio_range", [0.7, 1.4])
    max_cer = qg.get("max_cer", 0.30)
    max_attempts = tts_cfg.get("max_attempts", 4)
    crossfade = audio_cfg.get("crossfade_s", 0.15)
    peak_db = audio_cfg.get("peak_db", -1.0)
    pron = ctx.pronunciations
    ref_wav = ctx.ref_wav
    ref_text = _ref_text(ctx)

    clips: list[tuple[np.ndarray, int]] = []
    units: list[tuple[str, str, float]] = []
    results: list[VerifiedChunk] = []
    seed = 1000
    for seg in segments:
        norm = normalize_codeswitch(seg.text, pron)
        for chunk in chunk_text(norm, max_chars=45, min_chars=16):
            seed += 7
            if transcribe_fn is not None:
                vc = synthesize_verified(
                    chunk, backend, ref_wav, ref_text, transcribe_fn,
                    max_cer=max_cer, len_lo=lo, len_hi=hi,
                    max_attempts=max_attempts, base_seed=seed,
                )
            else:
                # 不在迴圈內 ASR：只生一次，靠 backend retry_badcase 守品質
                res = backend.synthesize(TTSRequest(
                    text=chunk, ref_wav_path=ref_wav, ref_text=ref_text, seed=seed))
                vc = VerifiedChunk(text=chunk, audio=res.audio, sample_rate=res.sample_rate,
                                   cer=-1.0, len_ratio=-1.0, attempts=1, accepted=True, asr_text="")
            dur = len(vc.audio) / vc.sample_rate
            clips.append((vc.audio, vc.sample_rate))
            units.append((seg.role, chunk, dur))
            results.append(vc)
            mark = "✅" if vc.accepted else "⚠️"
            extra = "" if transcribe_fn is None else f"cer={vc.cer:.2f} len={vc.len_ratio:.2f} try={vc.attempts} "
            log(f"    {mark} [{seg.role}] {extra}({dur:.1f}s) :: {chunk[:24]}")

    audio, sr = stitch(clips, crossfade_s=crossfade)
    audio = peak_normalize(audio, peak_db=peak_db)
    return audio, sr, units, results
