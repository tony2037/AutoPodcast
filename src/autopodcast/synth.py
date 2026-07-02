"""把逐字稿 segments 逐句合成：逐段→正規化→中等長度 chunk→逐句合成/驗證。
回傳 (clips, units, results)：clips=[(audio,sr)] 對齊 units=[(role,text,dur)]；由呼叫端負責組裝(停頓)。"""
from __future__ import annotations
from typing import Callable

import numpy as np

from autopodcast.config import ShowContext
from autopodcast.models import Segment
from autopodcast.text.normalize import normalize_codeswitch
from autopodcast.text.chunk import chunk_text
from autopodcast.audio.verified import synthesize_verified, synthesize_length_checked, VerifiedChunk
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
) -> tuple[list[tuple[np.ndarray, int]], list[tuple[str, str, float]], list[VerifiedChunk]]:
    """transcribe_fn 給定 → 逐句 ASR 自癒（同進程需注意 libav 衝突）；
    為 None → 純長度守門重生，不在迴圈內 ASR。回傳未組裝的 clips + units + results。"""
    tts_cfg = ctx.network.get("tts", {})
    qg = ctx.network.get("quality_gate", {})
    lo, hi = qg.get("len_ratio_range", [0.7, 1.4])
    max_cer = qg.get("max_cer", 0.30)
    max_attempts = tts_cfg.get("max_attempts", 4)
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
                # 不在迴圈內 ASR：用純長度守門（字/秒）重生，抓掉字/過度生成，快
                vc = synthesize_length_checked(
                    chunk, backend, ref_wav, ref_text,
                    max_attempts=max_attempts, base_seed=seed)
            dur = len(vc.audio) / vc.sample_rate
            clips.append((vc.audio, vc.sample_rate))
            units.append((seg.role, chunk, dur))
            results.append(vc)
            mark = "✅" if vc.accepted else "⚠️"
            if transcribe_fn is not None:
                extra = f"cer={vc.cer:.2f} len={vc.len_ratio:.2f} try={vc.attempts} "
            else:
                extra = f"cps={vc.len_ratio:.1f} try={vc.attempts} "
            log(f"    {mark} [{seg.role}] {extra}({dur:.1f}s) :: {chunk[:24]}")

    return clips, units, results
