# AutoPodcast

自動化每日 podcast 生產與分發系統。每天自動：選題 → 逐字稿 → 用**我本人的聲音**（TTS 聲音克隆）合成 → 產出 mp3 + 字幕 → 更新 RSS 發布。

> 本檔是專案的長期記憶。每當設計/決策有變動，更新這裡，避免 context 丟失。

## 專案願景

一個定時執行的內容生產流水線：
- **人設**（`config/soul.md`）：我是 NVIDIA 工程師，語速明快、邏輯清晰、講話幽默犀利。
- **主題**（`config/theme.md`）：科技圈知識科普 ＋ 投資機會。探討有趣科技技術、對應投資機會、科技巨頭/資本動向。
- **聲音**：用開源 TTS 做聲音克隆，參考 [VoxCPM](https://github.com/OpenBMB/VoxCPM)（Ultimate Cloning）。
- **節目結構**：開場閒聊（分享趣事）→ 主題講解 → 個人看法 → QA 環節。

## 架構藍圖

```
[每日排程觸發]
   → 內容層 (多 agent):
       Research Agent → 今日選題 + 素材蒐集 (web search)
       Outline Agent  → 節目結構骨架
       Script Agent   → 逐字稿(帶人設語氣) + 字幕 SRT
       (Business Agent → 業配段落, 延後到後期做)
   → 語音層:
       TTS (VoxCPM 聲音克隆) → 分段合成 wav
       Assembly → 拼接 + 片頭尾樂 + 響度正規化 (-16 LUFS)
   → 分發層:
       更新 RSS feed → Apple/Spotify 等平台自動抓取
```

### 目錄結構（規劃中，尚未建立）
```
autopodcast/
  config/
    soul.md          # 人設
    theme.md         # 節目主題
    voice/ref.wav    # 我的參考聲音樣本(克隆用)
    show.yaml        # 節目名/作者/RSS設定/片頭尾樂
  pipeline/
    1_research.py    # Research Agent
    2_outline.py     # Outline Agent
    3_script.py      # Script Agent → 逐字稿 + SRT
    4_tts.py         # VoxCPM 分段合成
    5_assemble.py    # 拼接 + 片頭尾 + 響度正規化
    6_publish.py     # 更新 RSS + 上傳音檔
  episodes/YYYY-MM-DD/   # 每集一資料夾(逐字稿/音檔/字幕/metadata)
  feed/rss.xml           # 靜態 RSS
  run_daily.py           # orchestrator 串起整條流水線
```

## 關鍵現實（設計約束）

1. **「上傳到 Apple/Spotify」不存在**。Podcast 分發靠 RSS feed：只在一開始把 RSS 提交給各平台一次，之後平台自動來抓新集數。所以「自動上傳」= **自動產生 mp3 + 更新 RSS**，不需為每平台寫 API。
2. **VoxCPM 需要本地運算**。部署目標 = 這台 Apple Silicon Mac。因筆電非常開機，**觸發以手動 one-liner `autopod` 為主**（pipeline 冪等、可重入：推到人工閘 → 核准 → 再敲續跑到發布；`--date` 補舊日、`autopod status` 查狀態）。launchd 睡眠喚醒補跑列為 optional。聲音克隆需先錄一段乾淨參考音檔。
3. **自動業配有法律/平台政策風險**。未授權用品牌名背書、暗示合作關係可能違規。第一版不做真業配。

## 決策紀錄

### 已確認
- **MVP 範圍 = 最小閉環**：每天自動 選題→逐字稿→我的聲音 TTS→mp3+字幕→更新 RSS。先不做業配、不做多平台優化。
- **運算環境 = 本機 Apple Silicon Mac 跑 VoxCPM**。VoxCPM 宣稱支援 Apple Silicon，**實作階段第一個 spike 就是驗證它在此機的可行性/品質/速度**。品質不行的退路：租 GPU 雲 或 商用 API（ElevenLabs/Fish Audio）。

### 已確認（2026-07-01 補）
- **要人工核准閘**：每晚產「草稿包」→ 通知 → 早上人工聽/掃 → 一鍵核准才發布。非全自動無人值守。
- **語言 = 中英混合**（中文為主、夾 NVIDIA/AI 等術語）。**TTS 最大風險點**，需先實測中英混雜。
- **RSS 尚未建立**，是後期要跑通的目標之一。
- **多節目 = 硬需求**：未來會同時 run 多個節目,各有各的人設/主題/聲音設定。架構必須從一開始就支援 multi-show / multi-persona,不能寫死單一節目。

### 待確認（我的預設，等 Tony 拍板）
- **單集長度**：⭐ 10–15 分鐘。
- **RSS 託管**：⭐ 自建靜態 RSS + 音檔放 Cloudflare R2/S3；若已有 Buzzsprout/Transistor 等 host 則走其 API。
- **agent 執行**：⭐ 用 Claude API（Anthropic SDK）驅動 research/outline/script。

## 深度研究結論（2026-07-01，4 份並行研究）

### 架構原則（研究驗證後定調）
1. **物件模型 = Network → Show → Episode 三層**（業界通用：Simplecast/Megaphone/ART19）。**一個 RSS feed = 一個節目，沒有「網路級 feed」**。多節目 = 共用 pipeline + 各自獨立的 per-show feed。
2. **區分 Agent 與確定性步驟**：LLM agent 只用在需要判斷的（research/factcheck/outline/script/metadata）；TTS/拼接/正規化/RSS/上傳是**確定性程式碼**（可重現、零幻覺）。
3. **單集 = typed-segment 列表**（`content | ad`），採 DAI 心智模型。廣告是帶標記的獨立 segment，現在放空 slot。
4. **`transcript.json`(speaker-keyed) = 人工審核點**（審稿在 TTS 前，便宜）。OSS 藍本 Podcastfy / podcast-creator 都這樣做。
5. **品質閘必須「阻擋式」**：華郵 2025/12 AI podcast 翻車(68–84% 腳本沒過品管、捏造引言)證明只靠 prompt 微調不夠。TTS 前做 fact/quote 查核、禁語密度、發音覆蓋、長度檢查。
6. **per-show 跨集記憶**：選題史/敘事線/QA 池，避免失憶與「多節目千篇一律(sameness)」。

### TTS 決策（關鍵，研究後定調）
- **VoxCPM 確認可行且合規**：Apache-2.0（**可商用**）、**官方支援 Apple Silicon MPS**（~2025/09/28 加入，M3 Pro ~13–15 it/s）、中英雙語、3–10 秒參考音即可克隆。
- **鐵律：模型 license ≠ 聲音權**。CC-BY-NC 權重(F5-TTS/OpenAudio/Spark/ChatTTS)**禁止商用**，即使是你自己的聲音也不行。只能用 Apache-2.0/MIT 權重(VoxCPM/CosyVoice2-3/Kokoro)或商用 API。
- **VoxCPM 長音檔會「音色漂移」(bug #302)**→ **必須逐段(chunk)合成、每段重新錨定同一段參考音 + 固定 seed**，絕不可單次生成長音檔。
- **中英混合無公開 benchmark** → 實作第一個 spike 就用自己的中英混雜稿實測。
- **雲端 fallback**：Fish Audio cloud（中文最佳，~$0.12/集）、MiniMax（~$0.15/集）——都比 ElevenLabs 便宜且中文更好。TTS 藏在 interface 後，本地/雲端可抽換。
- **文本正規化**：WeTextProcessing；縮寫大寫逐字母唸(GPU/NVIDIA)、mask 型號名(H100)避免「-」被唸成 minus、數字明確轉中文唸法。
- **拼接**：0.15s crossfade、修剪過長靜音、peak-normalize + HPF（TTS 用 loudnorm 易 pumping，待實測）到 −16 LUFS / −1 dBTP、mono CBR MP3 96k。

### 商業化/廣告（研究後定調）
- 業界 74–92% 廣告是 **DAI 動態插入**，不烤進檔案。→ 我們雖自烤，仍採 DAI 心智模型。
- 現在就預留三鉤子：①單集=typed-segment 含空 ad slot；②音檔組裝=segment 串接；③enclosure URL 走**自家 redirect 間接層**(未來接 pixel 追蹤零改動)。
- **法律**：未簽約替真品牌業配 = 商標侵權/虛假背書 + FTC 每次違規最高 $53,088。→ `agreement_signed` 閘 + FTC 揭露(口說+描述欄)由 pipeline 強制。無金主時 slot 放**自我推廣 CTA**。
- 經濟現實：~1,000 下載/集才有意義，網路級要 1–2 萬。

### 平台合規
- **Apple §1.11 / Spotify**：AI 生成聲音**允許但須明確揭露**（音檔內 + metadata 都要）。克隆自己的聲音沒問題；禁止冒充他人。揭露字串進 config，強制加。
- RSS：`guid` 永久不變（deterministic）；`podcast:guid` 用 feed URL 的 UUIDv5；enclosure 三屬性齊全含 byte length；`podcast:transcript`/`chapters`/`person`。

## 夜間自主任務（2026-07-02 起，Tony 授權整晚無限 token）

目標：one-liner 觸發 → 各 agent 真的執行 → 產出完整節目（音檔 + 逐字稿）。**不做 RSS/上傳**。全程 TDD、遇問題自行推敲修正、最後 end-to-end。

### 憑證狀態（阻塞點）
- 本機**無** `ANTHROPIC_API_KEY`/`ANTHROPIC_AUTH_TOKEN`，`ant` 未裝。已請 Tony 把 key 放 `.env`（gitignored，用 python-dotenv 讀）。
- 有 key → `AnthropicClient` 跑活 agents；無 key → `StubClient`（用 Claude Code 今晚自產的真實 research+腳本）餵入真實 TTS pipeline，補 key 即轉活。LLM 藏在 `LLMClient` 介面後。

### TTS 關鍵發現（ASR 客觀檢測，2026-07-02）
- **ASR/CER 檢測已推翻主觀判斷**：先前覺得「0.5b 不錯」的 `episode_0.5b.wav` 其實 len=0.22（默默吞掉 ~78% 稿子）。人耳被清楚片段騙過，CER+長度比不會。
- 病灶 = **VoxCPM 隨機吞句/亂生**，不是單純「糊」。ts10 亂掉(CER1.0)、ts30 咬字準但吞句、normalize=False 災難(CER4.0)。
- **解法（= pipeline 的 audio_qc 自癒迴圈）**：①一句一段合成；②每段 ASR 回轉算 CER+長度比，不合格換 seed/加 timesteps 重生直到過關；③timesteps=30、normalize=True、參考音裁 ~15–20s。
- VoxCPM 官方參數：`inference_timesteps`(4–30,越高越清晰)、`cfg_value`(1.0–3.0,預設2.0)、`normalize`(數字必開)、prompt 模式(prompt_wav+prompt_text)=Hi-Fi、reference 模式單用;**兩者不可混**（我先前混用=糊）。參考音 5–30s 越乾淨越好。長文必分段拼接。
- ASR 檢測工具已實作：`autopodcast.audio.asr.transcribe`（faster-whisper, CPU int8, 免token）+ `autopodcast.text.similarity.cer/length_ratio`（TDD 綠）。

### 今晚假設（Tony 早上可改）
- 單人獨白、單一節目 `tech-invest`；demo 集數 ~3–5 分鐘（配合 TTS 速度）。
- overnight `--auto-approve` 跳過人工閘（架構保留）。模型預設 `claude-opus-4-8`（network.yaml 可調）。

## 目前狀態

- 階段：**設計定調中**，研究完成，尚未寫程式碼。
- 下一步：Tony 拍板設計 → 寫 spec (`docs/superpowers/specs/`) → writing-plans 實作計畫。
- MVP：多節目就緒的架構 + 先上 1 個節目跑通最小閉環（含人工審稿閘）。
