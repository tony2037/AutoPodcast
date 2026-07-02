# AutoPodcast

用你的克隆聲音，每天自動產一集 podcast（科技科普＋投資機會）。多節目就緒，MVP 先跑一個節目。

## 一行指令觸發

```bash
./autopod --auto-approve
```

會依序跑：**research（上網選題）→ factcheck → outline → script → 品質閘 → 人工閘 → TTS（你的克隆聲音）→ 拼接 → audio_qc → metadata → 字幕**，產出在
`shows/<show>/episodes/<date>/`：

- `episode.mp3` — 節目音檔（你的聲音）
- `transcript.json` / `captions.srt` / `captions.vtt` — 逐字稿與字幕
- `chapters.json` — 章節
- `research.json` / `factcheck.json` / `outline.json` / `metadata.json` — 各 agent 產出
- `shownotes.html` — 節目說明
- `run.log` — 完整執行過程

### 常用參數
```bash
./autopod --dry-run --auto-approve     # 只到逐字稿，不合成聲音（快，驗內容）
./autopod --show tech-invest --date 2026-07-03 --auto-approve
./autopod --skip-web                    # 不上網（用 LLM 既有知識選題）
./autopod                               # 不加 --auto-approve：停在人工審稿閘
```

不加 `--auto-approve` 時，pipeline 跑到逐字稿就停，讓你審 `transcript.json`，改好後再加 `--auto-approve` 重跑續作。

## 設定（都可改）

- `network.yaml` — 共用：LLM 模型、TTS 參數、品質閘門檻、響度/編碼、AI 揭露。
- `shows/tech-invest/`：
  - `soul.md` — 人設（NVIDIA 工程師、幽默犀利…）
  - `theme.md` — 節目主題與單集結構
  - `show.yaml` — 標題/作者/分類/語言/更新頻率/主持人/段落結構
  - `pronunciations.yaml` — 中英術語唸法
  - `voice/ref/ref.wav` — 你的參考聲音（克隆用）
  - `voice_ref_text.txt` — 參考音逐字內容

多節目：在 `shows/` 下新增資料夾即可，pipeline 吃 `--show <id>`。

## 憑證

`.env`（不進 git）：
```
ANTHROPIC_BASE_URL=https://inference-api.nvidia.com
ANTHROPIC_AUTH_TOKEN=sk-...
```

## 環境

```bash
uv sync --extra tts --group dev   # 安裝（含 VoxCPM TTS + faster-whisper QC）
uv run pytest -q                  # 單元測試
```

## 設計文件
- `docs/superpowers/specs/2026-07-01-autopodcast-design.md` — 系統設計
- `docs/design/autopodcast-blueprint.html` — 視覺化架構
- `spikes/spike01/FINDINGS.md` — TTS 選型實測
- `NIGHT_LOG.md` — 自主開發過程記錄
- `CLAUDE.md` — 專案長期記憶
