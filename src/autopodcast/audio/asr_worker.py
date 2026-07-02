"""常駐 ASR worker 子進程：只 import faster-whisper（避開 torchaudio/PyAV libav 衝突），
模型只載一次，之後從 stdin 逐行收 {"path": wav} → 轉錄 → stdout 逐行回 {"text": ...}。

主進程用 AsrWorker 類別驅動；供 TTS 迴圈內每句 ASR 驗證，快速且不崩潰。
"""
from __future__ import annotations
import json
import os
import subprocess
import sys
import tempfile


def _worker_main() -> int:
    model_size = sys.argv[1] if len(sys.argv) > 1 else "medium"
    import soundfile as sf
    from autopodcast.audio.asr import _model
    model = _model(model_size, "cpu", "int8")
    print(json.dumps({"ready": True}), flush=True)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            audio, sr = sf.read(req["path"], dtype="float32")
            segs, _ = model.transcribe(audio, language="zh", beam_size=5,
                                       condition_on_previous_text=False)
            print(json.dumps({"text": "".join(s.text for s in segs).strip()},
                             ensure_ascii=False), flush=True)
        except Exception as e:
            print(json.dumps({"error": str(e)}), flush=True)
    return 0


class AsrWorker:
    """在主進程驅動常駐 ASR 子進程。transcribe(audio, sr) -> str。"""

    def __init__(self, model_size: str = "medium", ready_timeout: float = 300.0):
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "autopodcast.audio.asr_worker", model_size],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1,
        )
        line = self.proc.stdout.readline()  # 等 ready（含模型載入/下載）
        if not line or not json.loads(line).get("ready"):
            raise RuntimeError("ASR worker 啟動失敗")

    def transcribe(self, audio, sr: int) -> str:
        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp.close()
        try:
            import soundfile as sf
            sf.write(tmp.name, audio, sr)
            self.proc.stdin.write(json.dumps({"path": tmp.name}) + "\n")
            self.proc.stdin.flush()
            line = self.proc.stdout.readline()
            r = json.loads(line) if line else {}
            return r.get("text", "")
        finally:
            os.unlink(tmp.name)

    def close(self) -> None:
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=10)
        except Exception:
            self.proc.kill()


if __name__ == "__main__":
    raise SystemExit(_worker_main())
