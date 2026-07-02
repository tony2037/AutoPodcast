import numpy as np
import pytest
from autopodcast.tts.base import TTSRequest, TTSResult, TTSBackend


class FakeBackend(TTSBackend):
    """測試替身：回傳長度與文字長度成比例的靜音。"""
    def __init__(self, sample_rate: int = 16000):
        self.sample_rate = sample_rate
        self.calls: list[TTSRequest] = []

    def synthesize(self, req: TTSRequest) -> TTSResult:
        self.calls.append(req)
        n = max(1, len(req.text)) * 100
        return TTSResult(audio=np.zeros(n, dtype=np.float32),
                         sample_rate=self.sample_rate)


def test_cannot_instantiate_abstract_backend():
    with pytest.raises(TypeError):
        TTSBackend()


def test_fake_backend_returns_result_and_records_calls():
    be = FakeBackend()
    r1 = be.synthesize(TTSRequest(text="你好 NVIDIA", ref_wav_path="ref.wav",
                                  ref_text="參考", seed=42))
    assert isinstance(r1, TTSResult)
    assert r1.sample_rate == 16000
    assert r1.audio.dtype == np.float32
    assert r1.audio.ndim == 1
    assert len(r1.audio) == len("你好 NVIDIA") * 100
    assert be.calls[0].seed == 42


def test_reanchoring_uses_same_reference_each_call():
    be = FakeBackend()
    for chunk in ["第一段。", "第二段。", "第三段。"]:
        be.synthesize(TTSRequest(text=chunk, ref_wav_path="ref.wav",
                                 ref_text="參考", seed=7))
    refs = {c.ref_wav_path for c in be.calls}
    seeds = {c.seed for c in be.calls}
    assert refs == {"ref.wav"}   # 每段同一參考音
    assert seeds == {7}          # 每段同一 seed
