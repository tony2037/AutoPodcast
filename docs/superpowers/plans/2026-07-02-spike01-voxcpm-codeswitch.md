# SPIKE 01 — VoxCPM 中英混合聲音克隆驗證 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 驗證 VoxCPM 能否在本機 Apple Silicon 上，用 Tony 本人的克隆聲音、把中英混合（zh 為主、夾 NVIDIA/GPU/H100 等）逐字稿合成出可接受品質的長音檔；同時交付一批下游 pipeline 會重用的可測試原語。

**Architecture:** 建立乾淨 Python 套件骨架（`src/autopodcast/`），先以 TDD 打造純函式原語（`TTSBackend` 介面、code-switch 正規化、遞迴 chunker、音訊 crossfade 拼接），再包一層 `VoxCPMBackend`，最後用一支 spike runner 串起「正規化 → 切段 → 每段同參考音重錨 + 固定 seed 合成 → 拼接 → peak 正規化」，產出真實音檔並人工評估，寫下 go/no-go 決策。

**Tech Stack:** Python 3.12（uv 管環境）、VoxCPM（`openbmb/VoxCPM-0.5B`，Apache-2.0）、PyTorch（MPS）、numpy、soundfile、pytest。

## Global Constraints

- **Python 版本**：≥3.10 且 <3.13（VoxCPM 需求）→ 本計畫固定 **3.12**。
- **TTS 授權**：只用可商用權重（Apache-2.0/MIT）。VoxCPM-0.5B = Apache-2.0 ✓。**絕不**用 CC-BY-NC 權重（即使自己的聲音也禁商用）。
- **聲音來源**：只克隆創作者本人聲音，保留書面自我授權記錄。
- **切段規則**：每段 `max_chars` 預設 180（<200），句→從句→硬切、合併過短碎片、每段補句尾標點。
- **合成穩定性**：每段**重用同一段參考音 + 同一 prompt 文字 + 固定 seed**（打敗長音檔漂移 bug #302）。禁止單次生成整集長音檔。
- **拼接**：0.15s 線性 crossfade；本 spike 響度只做 peak-normalize 到 −1 dBFS（完整 −16 LUFS 響度鏈是 SPIKE 02，不在此範圍）。
- **環境管理**：一律用 `uv`（`uv run`、`uv add`）。

---

## 檔案結構（本計畫建立/修改）

```
pyproject.toml                              # uv 專案 + 依賴
src/autopodcast/__init__.py
src/autopodcast/tts/__init__.py
src/autopodcast/tts/base.py                 # TTSRequest / TTSResult / TTSBackend
src/autopodcast/tts/voxcpm_backend.py       # VoxCPMBackend
src/autopodcast/text/__init__.py
src/autopodcast/text/normalize.py           # normalize_codeswitch()
src/autopodcast/text/chunk.py               # chunk_text()
src/autopodcast/audio/__init__.py
src/autopodcast/audio/stitch.py             # stitch() / peak_normalize()
tests/test_tts_base.py
tests/test_normalize.py
tests/test_chunk.py
tests/test_stitch.py
tests/test_voxcpm_backend.py                # smoke test，無模型時 skip
spikes/spike01/run_spike.py                 # 實驗 runner
spikes/spike01/sample_script_zh_en.txt      # 中英混合測試稿
spikes/spike01/pronunciations.yaml          # 唸法對照（spike 用）
spikes/spike01/FINDINGS.md                  # 評估結果 + go/no-go
voice/ref/README.md                         # 參考音放置說明（人工提供）
```

> 註：此套件化佈局（`src/autopodcast/`）精緻化了 spec 裡示意性的 `pipeline/`、`backends/tts/` 目錄樹；設定/資料類目錄（`shows/`、`feeds/`）仍在 repo 根。

---

### Task 1: 專案骨架與 Python 環境

**Files:**
- Create: `pyproject.toml`
- Create: `src/autopodcast/__init__.py`
- Create: `tests/test_smoke.py`

**Interfaces:**
- Consumes: 無
- Produces: 可用的 `uv run pytest`；package `autopodcast` 可 import。

- [ ] **Step 1: 建立 `pyproject.toml`**

```toml
[project]
name = "autopodcast"
version = "0.0.1"
description = "Automated multi-show podcast pipeline"
requires-python = ">=3.10,<3.13"
dependencies = [
    "numpy>=1.26",
    "soundfile>=0.12",
    "pyyaml>=6.0",
]

[project.optional-dependencies]
tts = ["voxcpm", "torch>=2.5"]

[dependency-groups]
dev = ["pytest>=8.0"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/autopodcast"]

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
markers = ["slow: requires the VoxCPM model / GPU (skipped by default in CI)"]
```

- [ ] **Step 2: 建立 package init 與一個 smoke 測試**

`src/autopodcast/__init__.py`:
```python
__version__ = "0.0.1"
```

`tests/test_smoke.py`:
```python
def test_package_imports():
    import autopodcast
    assert autopodcast.__version__ == "0.0.1"
```

- [ ] **Step 3: 用 uv 建環境並執行測試**

Run:
```bash
uv python install 3.12
uv sync --group dev
uv run pytest -q
```
Expected: 1 passed（`test_package_imports`）。

- [ ] **Step 4: Commit**

```bash
git add pyproject.toml src/autopodcast/__init__.py tests/test_smoke.py
git commit -m "chore: scaffold autopodcast package + uv env"
```

---

### Task 2: TTSBackend 介面

**Files:**
- Create: `src/autopodcast/tts/__init__.py`
- Create: `src/autopodcast/tts/base.py`
- Test: `tests/test_tts_base.py`

**Interfaces:**
- Consumes: 無
- Produces:
  - `TTSRequest(text: str, ref_wav_path: str, ref_text: str | None = None, seed: int | None = None)`（dataclass）
  - `TTSResult(audio: np.ndarray, sample_rate: int)`（dataclass；`audio` 為 float32 單聲道 shape `(n,)`）
  - `TTSBackend`（ABC，抽象方法 `synthesize(self, req: TTSRequest) -> TTSResult`）

- [ ] **Step 1: 寫失敗測試**

`tests/test_tts_base.py`:
```python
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
```

- [ ] **Step 2: 執行確認失敗**

Run: `uv run pytest tests/test_tts_base.py -q`
Expected: FAIL（`ModuleNotFoundError: autopodcast.tts.base`）。

- [ ] **Step 3: 實作介面**

`src/autopodcast/tts/__init__.py`:
```python
```
（空檔）

`src/autopodcast/tts/base.py`:
```python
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


@dataclass
class TTSResult:
    audio: np.ndarray      # float32, mono, shape (n_samples,)
    sample_rate: int


class TTSBackend(ABC):
    @abstractmethod
    def synthesize(self, req: TTSRequest) -> TTSResult:
        """把單段文字合成為音檔。實作須為冪等（同 req 同輸出，若 seed 給定）。"""
        raise NotImplementedError
```

- [ ] **Step 4: 執行確認通過**

Run: `uv run pytest tests/test_tts_base.py -q`
Expected: 3 passed。

- [ ] **Step 5: Commit**

```bash
git add src/autopodcast/tts/__init__.py src/autopodcast/tts/base.py tests/test_tts_base.py
git commit -m "feat(tts): add TTSBackend interface + request/result types"
```

---

### Task 3: 中英混合文本正規化

**Files:**
- Create: `src/autopodcast/text/__init__.py`
- Create: `src/autopodcast/text/normalize.py`
- Test: `tests/test_normalize.py`

**Interfaces:**
- Consumes: 無
- Produces: `normalize_codeswitch(text: str, pronunciations: dict[str, str] | None = None) -> str`

- [ ] **Step 1: 寫失敗測試**

`tests/test_normalize.py`:
```python
from autopodcast.text.normalize import normalize_codeswitch


def test_hyphen_between_alphanumerics_becomes_space():
    # 避免 TTS 把 "-" 讀成「減 / minus」
    assert normalize_codeswitch("用 GPT-5 跑 F5-TTS") == "用 GPT 5 跑 F5 TTS"


def test_hyphen_in_chinese_context_untouched():
    # 中文破折號/連字號不在英數之間，不動
    assert normalize_codeswitch("這是——重點") == "這是——重點"


def test_pronunciation_map_applied_longest_first():
    pron = {"NVIDIA": "輝達", "GPU": "G P U"}
    assert normalize_codeswitch("NVIDIA 的 GPU", pron) == "輝達 的 G P U"


def test_pronunciation_map_longest_match_wins():
    pron = {"H100": "H 一百", "H1": "H 一"}
    assert normalize_codeswitch("跑在 H100 上", pron) == "跑在 H 一百 上"


def test_none_map_is_safe():
    assert normalize_codeswitch("純中文一句話") == "純中文一句話"
```

- [ ] **Step 2: 執行確認失敗**

Run: `uv run pytest tests/test_normalize.py -q`
Expected: FAIL（`ModuleNotFoundError`）。

- [ ] **Step 3: 實作**

`src/autopodcast/text/__init__.py`:
```python
```
（空檔）

`src/autopodcast/text/normalize.py`:
```python
from __future__ import annotations
import re

_HYPHEN_BETWEEN_ALNUM = re.compile(r"(?<=[A-Za-z0-9])-(?=[A-Za-z0-9])")


def normalize_codeswitch(text: str, pronunciations: dict[str, str] | None = None) -> str:
    """中英混合可唸化：
    1) 套用唸法對照（最長字串優先，避免子字串誤替換）。
    2) 英數之間的連字號轉空白（防 "-" 被讀成 minus/減）。
    後續數字/單位的完整 TN 交由 WeTextProcessing（SPIKE 後整合），此處保持輕量可測。
    """
    pronunciations = pronunciations or {}
    for term in sorted(pronunciations, key=len, reverse=True):
        text = text.replace(term, pronunciations[term])
    text = _HYPHEN_BETWEEN_ALNUM.sub(" ", text)
    return text
```

- [ ] **Step 4: 執行確認通過**

Run: `uv run pytest tests/test_normalize.py -q`
Expected: 5 passed。

- [ ] **Step 5: Commit**

```bash
git add src/autopodcast/text/__init__.py src/autopodcast/text/normalize.py tests/test_normalize.py
git commit -m "feat(text): add code-switch normalization (hyphen + pronunciation map)"
```

---

### Task 4: 遞迴 chunker

**Files:**
- Create: `src/autopodcast/text/chunk.py`
- Test: `tests/test_chunk.py`

**Interfaces:**
- Consumes: 無
- Produces: `chunk_text(text: str, max_chars: int = 180, min_chars: int = 12) -> list[str]`
  - 保證：非空輸入回傳非空 list；除非唯一內容過短，否則每段長度不小於 `min_chars`；每段以句尾標點結尾。

- [ ] **Step 1: 寫失敗測試**

`tests/test_chunk.py`:
```python
from autopodcast.text.chunk import chunk_text


def test_empty_returns_empty():
    assert chunk_text("") == []
    assert chunk_text("   ") == []


def test_short_single_sentence_kept_and_terminated():
    out = chunk_text("今天聊 NVIDIA")
    assert out == ["今天聊 NVIDIA。"]


def test_each_chunk_within_max():
    text = "。".join(f"這是第{i}個句子內容還算普通長度" for i in range(30)) + "。"
    out = chunk_text(text, max_chars=40)
    assert out
    assert all(len(c) <= 40 + 12 for c in out)  # 允許尾段合併的輕微溢出


def test_over_long_single_clause_is_hard_split():
    text = "甲" * 500  # 無標點的超長段
    out = chunk_text(text, max_chars=100)
    assert all(len(c) <= 100 + 1 for c in out)  # +1 為補上的句號
    assert "".join(c.rstrip("。") for c in out) == "甲" * 500


def test_tiny_trailing_fragment_merged():
    out = chunk_text("完整的一句話內容在這裡。短", max_chars=40, min_chars=5)
    assert len(out) == 1  # "短" 太短，併入前段


def test_every_chunk_ends_with_terminator():
    out = chunk_text("第一句，還有一點，然後結束。接著第二句也結束。", max_chars=12)
    assert all(c[-1] in "。！？!?." for c in out)
```

- [ ] **Step 2: 執行確認失敗**

Run: `uv run pytest tests/test_chunk.py -q`
Expected: FAIL（`ModuleNotFoundError`）。

- [ ] **Step 3: 實作**

`src/autopodcast/text/chunk.py`:
```python
from __future__ import annotations

_ENDERS = "。！？!?."
_CLAUSE = "，,、；;"


def _split_keep(text: str, delims: str) -> list[str]:
    """依 delims 切分，並保留分隔符在該段末尾。"""
    out, buf = [], ""
    for ch in text:
        buf += ch
        if ch in delims:
            out.append(buf)
            buf = ""
    if buf.strip():
        out.append(buf)
    return out


def chunk_text(text: str, max_chars: int = 180, min_chars: int = 12) -> list[str]:
    text = " ".join(text.split())
    if not text:
        return []

    # 1) 先切句子
    pieces = _split_keep(text, _ENDERS)

    # 2) 過長句子：先依從句切，仍過長則硬切
    norm: list[str] = []
    for p in pieces:
        if len(p) <= max_chars:
            norm.append(p)
            continue
        for c in _split_keep(p, _CLAUSE):
            if len(c) <= max_chars:
                norm.append(c)
            else:
                for i in range(0, len(c), max_chars):
                    norm.append(c[i:i + max_chars])

    # 3) 合併相鄰碎片，使每段 <= max_chars
    chunks: list[str] = []
    cur = ""
    for p in norm:
        if not cur:
            cur = p
        elif len(cur) + len(p) <= max_chars:
            cur += p
        else:
            chunks.append(cur)
            cur = p
    if cur:
        chunks.append(cur)

    # 4) 過短的尾段併入前一段
    if len(chunks) >= 2 and len(chunks[-1].strip()) < min_chars:
        chunks[-2] = chunks[-2] + chunks[-1]
        chunks.pop()

    # 5) 每段補句尾標點以穩定韻律
    fixed = []
    for c in chunks:
        c = c.strip()
        if c and c[-1] not in _ENDERS:
            c += "。"
        if c:
            fixed.append(c)
    return fixed
```

- [ ] **Step 4: 執行確認通過**

Run: `uv run pytest tests/test_chunk.py -q`
Expected: 6 passed。

- [ ] **Step 5: Commit**

```bash
git add src/autopodcast/text/chunk.py tests/test_chunk.py
git commit -m "feat(text): add recursive sentence/clause chunker"
```

---

### Task 5: 音訊拼接與 peak 正規化

**Files:**
- Create: `src/autopodcast/audio/__init__.py`
- Create: `src/autopodcast/audio/stitch.py`
- Test: `tests/test_stitch.py`

**Interfaces:**
- Consumes: 無
- Produces:
  - `stitch(clips: list[tuple[np.ndarray, int]], crossfade_s: float = 0.15) -> tuple[np.ndarray, int]`
  - `peak_normalize(audio: np.ndarray, peak_db: float = -1.0) -> np.ndarray`

- [ ] **Step 1: 寫失敗測試**

`tests/test_stitch.py`:
```python
import numpy as np
import pytest
from autopodcast.audio.stitch import stitch, peak_normalize


def test_stitch_crossfade_reduces_total_length_by_overlap():
    sr = 16000
    a = np.ones(sr, dtype=np.float32)       # 1s
    b = np.ones(sr, dtype=np.float32)        # 1s
    out, out_sr = stitch([(a, sr), (b, sr)], crossfade_s=0.15)
    k = int(0.15 * sr)
    assert out_sr == sr
    assert len(out) == len(a) + len(b) - k


def test_stitch_single_clip_unchanged():
    sr = 16000
    a = np.linspace(-0.5, 0.5, sr, dtype=np.float32)
    out, out_sr = stitch([(a, sr)])
    assert np.allclose(out, a)
    assert out_sr == sr


def test_stitch_sample_rate_mismatch_raises():
    with pytest.raises(ValueError):
        stitch([(np.zeros(10, np.float32), 16000),
                (np.zeros(10, np.float32), 24000)])


def test_peak_normalize_scales_to_target():
    audio = np.array([0.1, -0.2, 0.05], dtype=np.float32)
    out = peak_normalize(audio, peak_db=-1.0)
    target = 10 ** (-1.0 / 20.0)
    assert np.isclose(np.max(np.abs(out)), target, atol=1e-4)


def test_peak_normalize_silence_is_safe():
    audio = np.zeros(100, dtype=np.float32)
    out = peak_normalize(audio)
    assert np.max(np.abs(out)) == 0.0
```

- [ ] **Step 2: 執行確認失敗**

Run: `uv run pytest tests/test_stitch.py -q`
Expected: FAIL（`ModuleNotFoundError`）。

- [ ] **Step 3: 實作**

`src/autopodcast/audio/__init__.py`:
```python
```
（空檔）

`src/autopodcast/audio/stitch.py`:
```python
from __future__ import annotations
import numpy as np


def stitch(clips: list[tuple[np.ndarray, int]],
           crossfade_s: float = 0.15) -> tuple[np.ndarray, int]:
    """把多段 (audio, sample_rate) 以線性 crossfade 串接。所有段須同 sample rate。"""
    if not clips:
        raise ValueError("clips must not be empty")
    sr = clips[0][1]
    out = clips[0][0].astype(np.float32).copy()
    n_xf = max(1, int(crossfade_s * sr))
    for audio, csr in clips[1:]:
        if csr != sr:
            raise ValueError(f"sample rate mismatch: {csr} != {sr}")
        audio = audio.astype(np.float32)
        k = min(n_xf, len(out), len(audio))
        if k > 0:
            fade_out = np.linspace(1.0, 0.0, k, dtype=np.float32)
            fade_in = np.linspace(0.0, 1.0, k, dtype=np.float32)
            out[-k:] = out[-k:] * fade_out + audio[:k] * fade_in
            out = np.concatenate([out, audio[k:]])
        else:
            out = np.concatenate([out, audio])
    return out, sr


def peak_normalize(audio: np.ndarray, peak_db: float = -1.0) -> np.ndarray:
    """把峰值縮放到 peak_db（dBFS）。靜音安全（原樣回傳）。"""
    audio = audio.astype(np.float32)
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak == 0.0:
        return audio
    target = 10 ** (peak_db / 20.0)
    return audio * (target / peak)
```

- [ ] **Step 4: 執行確認通過**

Run: `uv run pytest tests/test_stitch.py -q`
Expected: 5 passed。

- [ ] **Step 5: Commit**

```bash
git add src/autopodcast/audio/__init__.py src/autopodcast/audio/stitch.py tests/test_stitch.py
git commit -m "feat(audio): add crossfade stitch + peak normalize"
```

---

### Task 6: 安裝 VoxCPM、驗證 MPS、實作 VoxCPMBackend

**Files:**
- Create: `src/autopodcast/tts/voxcpm_backend.py`
- Test: `tests/test_voxcpm_backend.py`

**Interfaces:**
- Consumes: `TTSRequest`, `TTSResult`, `TTSBackend`（Task 2）
- Produces: `VoxCPMBackend(model_id: str = "openbmb/VoxCPM-0.5B", load_denoiser: bool = False)`，實作 `synthesize(req) -> TTSResult`（輸出 16 kHz 單聲道 float32）。

- [ ] **Step 1: 安裝並驗證 MPS 可用**

Run:
```bash
uv add --optional tts voxcpm "torch>=2.5"
uv sync --extra tts
uv run python -c "import torch; print('MPS available:', torch.backends.mps.is_available())"
```
Expected: 印出 `MPS available: True`。若 False，記錄於 FINDINGS（Task 8）並仍可 `device=cpu` 續跑（較慢）。

- [ ] **Step 2: 確認 VoxCPM 實際 API（避免對錯簽名）**

Run:
```bash
uv run python -c "from voxcpm import VoxCPM; import inspect; print(inspect.signature(VoxCPM.from_pretrained)); print(inspect.signature(VoxCPM.generate))"
```
Expected: 印出 `from_pretrained` 與 `generate` 的實際簽名。**若與下方 Step 4 使用的參數名不同（例如 `prompt_wav_path` / `prompt_text` / `load_denoiser`），以實際簽名為準修正 Step 4 的呼叫。**

- [ ] **Step 3: 寫 smoke 測試（無模型時 skip）**

`tests/test_voxcpm_backend.py`:
```python
import numpy as np
import pytest

voxcpm = pytest.importorskip("voxcpm")  # 未安裝 tts extra 則整檔跳過
from autopodcast.tts.base import TTSRequest, TTSResult, TTSBackend
from autopodcast.tts.voxcpm_backend import VoxCPMBackend


def test_is_a_ttsbackend():
    assert issubclass(VoxCPMBackend, TTSBackend)


@pytest.mark.slow
def test_synthesize_returns_nonempty_mono_16k(tmp_path):
    """需要已下載模型 + 一段參考音；預設不在 CI 跑。
    執行前置：把乾淨參考音放到 voice/ref/ref.wav，並填 ref_text。
    """
    import soundfile as sf
    ref = "voice/ref/ref.wav"
    import os
    if not os.path.exists(ref):
        pytest.skip("no reference audio at voice/ref/ref.wav")
    be = VoxCPMBackend()
    r = be.synthesize(TTSRequest(text="今天我們聊 NVIDIA 的 GPU 財報。",
                                 ref_wav_path=ref,
                                 ref_text="<ref.wav 的逐字內容>",
                                 seed=1234))
    assert isinstance(r, TTSResult)
    assert r.sample_rate == 16000
    assert r.audio.ndim == 1 and r.audio.dtype == np.float32
    assert len(r.audio) > 16000  # 至少 >1 秒
```

- [ ] **Step 4: 實作 VoxCPMBackend**

`src/autopodcast/tts/voxcpm_backend.py`:
```python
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
    """本地 VoxCPM。device 自動選 MPS（無 CUDA 時）。
    每次 synthesize 前若給 seed 就設種子，確保逐段可重現。
    參考音 (ref_wav_path/ref_text) 由呼叫端每段重複傳入 → 重錨、抗漂移 #302。
    """
    SAMPLE_RATE = 16000

    def __init__(self, model_id: str = "openbmb/VoxCPM-0.5B",
                 load_denoiser: bool = False):
        from voxcpm import VoxCPM
        # 註：參數名以 Task 6 Step 2 查到的實際簽名為準。
        self.model = VoxCPM.from_pretrained(model_id, load_denoiser=load_denoiser)

    def synthesize(self, req: TTSRequest) -> TTSResult:
        if req.seed is not None:
            _set_seed(req.seed)
        wav = self.model.generate(
            text=req.text,
            prompt_wav_path=req.ref_wav_path,
            prompt_text=req.ref_text,
        )
        audio = np.asarray(wav, dtype=np.float32).reshape(-1)
        return TTSResult(audio=audio, sample_rate=self.SAMPLE_RATE)
```

- [ ] **Step 5: 執行測試（快測通過、慢測依環境）**

Run: `uv run pytest tests/test_voxcpm_backend.py -q`
Expected: `test_is_a_ttsbackend` PASS；`test_synthesize_...` 因無參考音而 SKIP（尚未放 ref.wav）。

- [ ] **Step 6: Commit**

```bash
git add src/autopodcast/tts/voxcpm_backend.py tests/test_voxcpm_backend.py pyproject.toml
git commit -m "feat(tts): add VoxCPMBackend (MPS, per-chunk reanchor + seed)"
```

---

### Task 7: 參考音 + spike runner + 測試稿

**Files:**
- Create: `voice/ref/README.md`
- Create: `spikes/spike01/pronunciations.yaml`
- Create: `spikes/spike01/sample_script_zh_en.txt`
- Create: `spikes/spike01/run_spike.py`

**Interfaces:**
- Consumes: `normalize_codeswitch`（Task 3）、`chunk_text`（Task 4）、`stitch`/`peak_normalize`（Task 5）、`VoxCPMBackend`（Task 6）
- Produces: 可執行 `uv run python spikes/spike01/run_spike.py`，輸出 `spikes/spike01/out/episode.wav` 與計時統計。

- [ ] **Step 1: 寫參考音放置說明（人工前置）**

`voice/ref/README.md`:
```markdown
# 參考音（克隆用）

放一段 **Tony 本人、乾淨、無背景音** 的錄音到 `voice/ref/ref.wav`：
- 長度 ~10–60 秒（越長越穩，但 10s 已可零樣本克隆）。
- 內容最好含中英混雜（例如唸一段科技新聞），涵蓋你平常的語速與語氣。
- 取樣率 16 kHz 以上、單聲道、WAV。
- 把這段錄音的**逐字內容**填進 `spikes/spike01/run_spike.py` 的 `REF_TEXT`。

僅克隆本人聲音；保留此為自我授權記錄。
```

- [ ] **Step 2: 建唸法對照與測試稿**

`spikes/spike01/pronunciations.yaml`:
```yaml
# 中英混合唸法對照（spike 用；正式版移到 shows/<id>/pronunciations.yaml）
GPU: "G P U"
CPU: "C P U"
AI: "A I"
CUDA: "庫達"
NVIDIA: "輝達"
```

`spikes/spike01/sample_script_zh_en.txt`:
```
歡迎回來，今天我們聊一個很硬核的主題：NVIDIA 最新的 GPU 財報。
先講數字：這一季資料中心營收年增大概 154%，H100 的需求還是遠遠大於供給。
有趣的地方在於，CUDA 這套軟體生態才是真正的護城河，而不只是硬體本身。
從投資角度看，AI 這波的資本支出還在往上，但你要問的是：誰在賺真錢，誰在燒錢？
我自己的看法是，短期看供應鏈，長期看軟體綁定。這集先聊到這，我們下次見。
```

- [ ] **Step 3: 寫 spike runner**

`spikes/spike01/run_spike.py`:
```python
"""SPIKE 01 runner：正規化 → 切段 → 逐段重錨合成 → 拼接 → peak 正規化 → 存檔。
用法：uv run python spikes/spike01/run_spike.py
前置：voice/ref/ref.wav 存在，且下方 REF_TEXT 填為該音檔逐字內容。
"""
from __future__ import annotations
import time
from pathlib import Path

import soundfile as sf
import yaml

from autopodcast.text.normalize import normalize_codeswitch
from autopodcast.text.chunk import chunk_text
from autopodcast.audio.stitch import stitch, peak_normalize
from autopodcast.tts.voxcpm_backend import VoxCPMBackend
from autopodcast.tts.base import TTSRequest

HERE = Path(__file__).parent
REF_WAV = "voice/ref/ref.wav"
REF_TEXT = "<在這裡填 ref.wav 的逐字內容>"   # ← 執行前務必填寫
SEED = 20260702


def main() -> None:
    if not Path(REF_WAV).exists():
        raise SystemExit(f"缺少參考音：{REF_WAV}（見 voice/ref/README.md）")

    pron = yaml.safe_load((HERE / "pronunciations.yaml").read_text())
    script = (HERE / "sample_script_zh_en.txt").read_text().strip()

    norm = normalize_codeswitch(script, pron)
    chunks = chunk_text(norm, max_chars=180)
    print(f"[chunk] {len(chunks)} 段：")
    for i, c in enumerate(chunks):
        print(f"  {i:02d} ({len(c):3d}字) {c}")

    be = VoxCPMBackend()
    clips, per_chunk = [], []
    t0 = time.time()
    for i, c in enumerate(chunks):
        s = time.time()
        r = be.synthesize(TTSRequest(text=c, ref_wav_path=REF_WAV,
                                     ref_text=REF_TEXT, seed=SEED))
        dt = time.time() - s
        dur = len(r.audio) / r.sample_rate
        per_chunk.append((dt, dur))
        clips.append((r.audio, r.sample_rate))
        print(f"[tts] 段 {i:02d}: 合成 {dt:.1f}s → 音長 {dur:.1f}s (RTF {dt/max(dur,1e-6):.2f})")

    audio, sr = stitch(clips, crossfade_s=0.15)
    audio = peak_normalize(audio, peak_db=-1.0)

    out_dir = HERE / "out"
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / "episode.wav"
    sf.write(str(out_path), audio, sr)

    total_dt = time.time() - t0
    total_dur = len(audio) / sr
    print("\n===== SPIKE 01 統計 =====")
    print(f"總音長 : {total_dur:.1f}s")
    print(f"總合成 : {total_dt:.1f}s（整體 RTF {total_dt/max(total_dur,1e-6):.2f}）")
    print(f"外推 12 分鐘一集約需：{total_dt/max(total_dur,1e-6)*720/60:.1f} 分鐘合成")
    print(f"輸出   : {out_path}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Commit（先不跑，等參考音）**

```bash
git add voice/ref/README.md spikes/spike01/
git commit -m "feat(spike01): add runner, sample zh/en script, pronunciations"
```

---

### Task 8: 執行 spike、評估、寫下 go/no-go 決策

**Files:**
- Create: `spikes/spike01/FINDINGS.md`
- Modify: `CLAUDE.md`（追加 spike 結論）
- Modify: `docs/superpowers/specs/2026-07-01-autopodcast-design.md:§11`（勾銷 SPIKE 01，記錄結果）

**Interfaces:**
- Consumes: Task 7 的 runner 與輸出
- Produces: 明確的 **PASS（走本地 VoxCPM）** 或 **FAIL（改走 Fish Audio fallback，另開 SPIKE 01b）** 決策。

- [ ] **Step 1: 放入參考音並填 REF_TEXT**

人工：依 `voice/ref/README.md` 放 `voice/ref/ref.wav`，並把 `spikes/spike01/run_spike.py` 的 `REF_TEXT` 改為該音檔逐字內容。

- [ ] **Step 2: 執行 spike**

Run: `uv run python spikes/spike01/run_spike.py`
Expected: 印出各段切分、每段 RTF、整體 RTF 與 12 分鐘外推時間；產生 `spikes/spike01/out/episode.wav`。

- [ ] **Step 3: 人工聆聽並依 rubric 評分**

打開 `spikes/spike01/out/episode.wav`（`open spikes/spike01/out/episode.wav`），依下列各項評 1–5 分：
1. **音色相似度**：聽起來像 Tony 本人嗎？
2. **中英切換**：NVIDIA / GPU / H100 / AI / CUDA 唸得自然、正確嗎？
3. **長音檔穩定度**：從第一段到最後一段，音色有無明顯漂移（#302）？
4. **韻律/自然度**：語速、停頓、情緒像人還是機械？
5. **速度可行性**：整體 RTF 是否可接受（例：12 分鐘一集合成 < 15–20 分鐘 為佳）？

- [ ] **Step 4: 寫 FINDINGS 與決策**

`spikes/spike01/FINDINGS.md`（依實測填寫）：
```markdown
# SPIKE 01 findings — VoxCPM 中英混合

- 日期 / 機器：<M系列型號、RAM>
- MPS available：<true/false>
- 參考音：<長度、內容摘要>
- 切段數 / 各段 RTF / 整體 RTF：<數據>
- 12 分鐘外推合成時間：<分鐘>

## Rubric（1–5）
1. 音色相似度：<分> — <備註>
2. 中英切換：<分> — <哪些詞唸錯，需進 pronunciations>
3. 長音檔穩定度/漂移：<分> — <是否需縮短 max_chars 或更強重錨>
4. 韻律/自然度：<分>
5. 速度可行性：<分>

## 決策
- [ ] PASS → 主力走本地 VoxCPM。下一步：寫全 pipeline 計畫（research→…→publish）。
- [ ] FAIL → 走 Fish Audio cloud fallback（因 `TTSBackend` 介面，改動局限於新增 `FishAudioBackend`）。另開 SPIKE 01b。

## 待調參數（若 PASS 但不完美）
- max_chars、seed 策略、pronunciations 補充、參考音重錄。
```

- [ ] **Step 5: 更新 spec 與 CLAUDE.md**

在 `docs/superpowers/specs/2026-07-01-autopodcast-design.md` 的 §11 SPIKE 01 標記結果（PASS/FAIL + 一行結論）。
在 `CLAUDE.md` 的「深度研究結論 / TTS 決策」下追加一行：`SPIKE 01 結果（YYYY-MM-DD）：<PASS 走本地 VoxCPM / FAIL 走 Fish Audio> — 詳見 spikes/spike01/FINDINGS.md`。

- [ ] **Step 6: Commit**

```bash
git add spikes/spike01/FINDINGS.md spikes/spike01/out/episode.wav CLAUDE.md docs/superpowers/specs/2026-07-01-autopodcast-design.md
git commit -m "spike(01): VoxCPM zh/en validation results + go/no-go decision"
```

---

## Self-Review

**1. Spec coverage（本計畫僅涵蓋 SPIKE 01，非全 spec）：**
- spec §10 TTS 層（VoxCPM/MPS、逐段重錨+seed、code-switch 正規化、crossfade 拼接）→ Task 2–7 ✓
- spec §11 SPIKE 01（中英混合實測）→ Task 6–8 ✓
- spec §11 SPIKE 02（響度鏈 −16 LUFS）→ **刻意不在本計畫**；本 spike 只 peak-normalize，已在 Global Constraints 註明。
- spec §4 pipeline 其餘步驟（research/factcheck/outline/script/gate/metadata/publish/memory/orchestrator/ads）→ **後續計畫**，待 spike 定案後撰寫。已於計畫開頭聲明範圍。

**2. Placeholder scan：** `REF_TEXT = "<...>"` 與 FINDINGS 的 `<...>` 是**執行期人工填入的真實資料欄位**（參考音逐字稿、實測數據），非程式碼 placeholder；每個都有明確填寫指示（Task 8 Step 1/4）。VoxCPM API 參數以 Task 6 Step 2 的實測簽名為準——已提供已知的呼叫形式並要求核對，非空泛 placeholder。

**3. Type consistency：** `TTSRequest`（text/ref_wav_path/ref_text/seed）、`TTSResult`（audio/sample_rate）跨 Task 2/6/7 一致；`chunk_text`、`normalize_codeswitch`、`stitch`、`peak_normalize` 簽名在定義處與 runner 呼叫處一致 ✓。

---

## 備註：這是 Phase 0（spike）計畫
全系統 pipeline（多節目 orchestrator、五個 LLM agent、品質閘、RSS/R2 發布、跨集記憶、廣告鉤子）將在 SPIKE 01 定案 TTS 路線後，另寫一份（或數份）實作計畫。本 spike 交付的 `TTSBackend`/`normalize`/`chunk`/`stitch` 皆為那些計畫的可重用地基。
