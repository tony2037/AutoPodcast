"""離線 ASR（faster-whisper）。用於 audio_qc：把合成音檔轉回文字，與逐字稿比對算 CER。
免 API token，Apple Silicon 走 CPU int8。"""
from __future__ import annotations
from functools import lru_cache


@lru_cache(maxsize=2)
def _model(model_size: str, device: str, compute_type: str):
    from faster_whisper import WhisperModel
    return WhisperModel(model_size, device=device, compute_type=compute_type)


def transcribe(path: str, model_size: str = "large-v3",
               language: str | None = "zh",
               device: str = "cpu", compute_type: str = "int8") -> str:
    """轉錄音檔為文字。language='zh' 對中英混合亦可（Whisper 中文模式能吃內嵌英文）。"""
    model = _model(model_size, device, compute_type)
    segments, _info = model.transcribe(path, language=language, beam_size=5)
    return "".join(seg.text for seg in segments).strip()
