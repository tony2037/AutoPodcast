import os
import numpy as np
import pytest

voxcpm = pytest.importorskip("voxcpm")  # 未安裝 tts extra 則整檔跳過
from autopodcast.tts.base import TTSRequest, TTSResult, TTSBackend
from autopodcast.tts.voxcpm_backend import VoxCPMBackend


def test_is_a_ttsbackend():
    assert issubclass(VoxCPMBackend, TTSBackend)


@pytest.mark.slow
def test_synthesize_returns_nonempty_mono_16k():
    """需要已下載模型 + 一段參考音；預設不在 CI 跑。"""
    ref = "voice/ref/ref.wav"
    if not os.path.exists(ref):
        pytest.skip("no reference audio at voice/ref/ref.wav")
    be = VoxCPMBackend()
    r = be.synthesize(TTSRequest(text="今天我們聊 NVIDIA 的 GPU 財報。",
                                 ref_wav_path=ref,
                                 ref_text="測試參考文字。",
                                 seed=1234))
    assert isinstance(r, TTSResult)
    assert r.sample_rate == 16000
    assert r.audio.ndim == 1 and r.audio.dtype == np.float32
    assert len(r.audio) > 16000  # 至少 >1 秒
