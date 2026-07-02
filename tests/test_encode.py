import shutil
import numpy as np
import pytest
import soundfile as sf

from autopodcast.audio.encode import to_mp3, duration_seconds

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="需要 ffmpeg")


def test_encode_wav_to_mp3(tmp_path):
    sr = 16000
    t = np.linspace(0, 1.0, sr, endpoint=False)
    audio = (0.2 * np.sin(2 * np.pi * 220 * t)).astype("float32")
    wav = tmp_path / "a.wav"
    sf.write(str(wav), audio, sr)
    mp3 = tmp_path / "a.mp3"
    to_mp3(wav, mp3, bitrate_kbps=96, channels=1, sample_rate=44100)
    assert mp3.exists() and mp3.stat().st_size > 0
    # 長度約 1 秒
    assert 0.8 < duration_seconds(mp3) < 1.3
