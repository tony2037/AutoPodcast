from __future__ import annotations
import numpy as np
from autopodcast.tts.base import TTSRequest, TTSResult, TTSBackend


def _set_seed(seed: int) -> None:
    import random
    import numpy as _np
    import torch
    random.seed(seed)
    _np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.backends.mps.is_available():
        torch.mps.manual_seed(seed)


class VoxCPMBackend(TTSBackend):
    """本地 VoxCPM。device 由套件自動選（無 CUDA 時選 MPS）。
    每次 synthesize 前若給 seed 就設種子，確保逐段可重現。
    參考音 (ref_wav_path/ref_text) 由呼叫端每段重複傳入 → 重錨、抗漂移 #302。

    採 VoxCPM2 的 continuation/cloning 模式：generate(text, prompt_wav_path, prompt_text)。
    """
    SAMPLE_RATE = 16000

    def __init__(self, model_id: str = "openbmb/VoxCPM2",
                 load_denoiser: bool = False,
                 normalize: bool = True):
        from voxcpm import VoxCPM
        self.normalize = normalize
        try:
            self.model = VoxCPM.from_pretrained(
                model_id, load_denoiser=load_denoiser, optimize=True)
        except Exception as e:  # 某些 Apple Silicon 路徑需 optimize=False
            print(f"[voxcpm] optimize=True 失敗（{e}），改用 optimize=False 重試")
            self.model = VoxCPM.from_pretrained(
                model_id, load_denoiser=load_denoiser, optimize=False)

    def synthesize(self, req: TTSRequest) -> TTSResult:
        if req.seed is not None:
            _set_seed(req.seed)
        wav = self.model.generate(
            text=req.text,
            prompt_wav_path=req.ref_wav_path,
            prompt_text=req.ref_text,
            normalize=self.normalize,
        )
        audio = np.asarray(wav, dtype=np.float32).reshape(-1)
        return TTSResult(audio=audio, sample_rate=self.SAMPLE_RATE)
