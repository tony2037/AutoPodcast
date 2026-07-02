"""離線 ASR（faster-whisper）。用於 audio_qc：把合成音檔轉回文字，與逐字稿比對算 CER。
免 API token，Apple Silicon 走 CPU int8。"""
from __future__ import annotations
from functools import lru_cache


@lru_cache(maxsize=2)
def _model(model_size: str, device: str, compute_type: str):
    from faster_whisper import WhisperModel
    return WhisperModel(model_size, device=device, compute_type=compute_type)


def transcribe(audio, model_size: str = "large-v3",
               language: str | None = "zh",
               device: str = "cpu", compute_type: str = "int8",
               sample_rate: int = 16000) -> str:
    """轉錄音檔為文字。`audio` 可為檔案路徑(str)或 16kHz mono float32 numpy 陣列
    （直接吃記憶體陣列，audio_qc 驗證迴圈免寫暫存檔）。
    language='zh' 對中英混合亦可（Whisper 中文模式能吃內嵌英文）。"""
    model = _model(model_size, device, compute_type)
    # faster-whisper 的 ndarray 輸入固定假設 16kHz；非 16k 需先重採樣
    if not isinstance(audio, str) and sample_rate != 16000:
        import numpy as np
        n = round(len(audio) * 16000 / sample_rate)
        audio = np.interp(
            np.linspace(0, len(audio), n, endpoint=False),
            np.arange(len(audio)), audio,
        ).astype("float32")
    segments, _info = model.transcribe(
        audio, language=language, beam_size=5,
        condition_on_previous_text=False,  # 獨立短音檔：減少重複型幻覺
    )
    return "".join(seg.text for seg in segments).strip()
