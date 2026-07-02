from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass
import numpy as np


@dataclass
class TTSRequest:
    text: str
    ref_wav_path: str
    ref_text: str | None = None
    seed: int | None = None
    timesteps: int | None = None   # VoxCPM inference_timesteps（None → backend 預設）
    cfg: float | None = None       # VoxCPM cfg_value（None → backend 預設）


@dataclass
class TTSResult:
    audio: np.ndarray      # float32, mono, shape (n_samples,)
    sample_rate: int


class TTSBackend(ABC):
    @abstractmethod
    def synthesize(self, req: TTSRequest) -> TTSResult:
        """把單段文字合成為音檔。實作須為冪等（同 req 同輸出，若 seed 給定）。"""
        raise NotImplementedError
