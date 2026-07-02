# AutoPodcast 系統設計 spec

- 日期：2026-07-01
- 狀態：設計定稿（待 Tony 最終 review）
- 作者：Tony Liu + Claude
- 前置：本 spec 建立在 4 份並行深度研究之上（製作流程 / 商業化與業配 / 多節目網路+AI 工具 / TTS 深度）。研究結論摘要見 `CLAUDE.md`。

---

## 1. 目標與範圍

### 1.1 產品願景
一個定時執行的自動化 podcast 生產與分發系統。每天（或依各節目自訂頻率）自動：選題 → 研究 → 逐字稿 → 用**創作者本人的克隆聲音** TTS 合成 → 產出 mp3 + 字幕 + shownotes → 更新 RSS 發布。內容定位：科技圈知識科普 ＋ 投資機會。

### 1.2 核心設計原則
1. **節目 = 純 config + 資料；pipeline = 一份共用、show-agnostic 的程式碼，吃 `show_id` 當參數。** 從第一天就多節目就緒。
2. **物件模型 Network → Show → Episode**（業界通用）。**一個 RSS feed = 一個節目**，沒有網路級 feed。
3. **嚴格區分 LLM Agent 與確定性步驟**：需要判斷/創意的用 LLM agent；TTS/拼接/正規化/RSS/上傳是確定性程式碼（可重現、可重試、零幻覺）。
4. **人工審核閘在 TTS 之前**：審 `transcript.json`（便宜、可直接改），過了才燒音檔。
5. **品質閘必須阻擋式**（華郵 2025/12 AI podcast 翻車教訓：只靠 prompt 微調不夠）。
6. **合規內建**：AI 揭露、FTC 廣告揭露、只克隆自己的聲音、只用可商用授權的 TTS 權重。

### 1.3 MVP 範圍（第一版要交付的）
- 多節目就緒的架構，但**先設定並上線 1 個節目**。
- **單人獨白**形式（`hosts` 只有 1 人）；但 schema 與 TTS 介面設計成 1..N 主持人，未來加第二個聲音只需改 config。
- 完整最小閉環：research → factcheck → outline → script → **阻擋式品質閘** → **人工審稿閘** → 文本正規化 → VoxCPM TTS → 拼接/響度 → metadata → 更新 per-show RSS → 上傳 R2 → 通知。
- 托管：**Cloudflare R2**（音檔 + 靜態 rss.xml），enclosure URL 走自家 redirect 間接層。

### 1.4 明確不做（YAGNI，延後）
真業配對接、pixel/prefix 追蹤實作、DAI 平台整合、多主持人語音混合、社群留言接 QA、每集自動封面圖、全自動無人值守（第一版保留人工閘）。上述的**架構鉤子**要預留，但**功能**不實作。

---

## 2. 目錄結構

```
autopodcast/
  network.yaml            # 共用設定（見 3.1）
  .env                    # 密鑰：LLM / 雲端 TTS API key（絕不 per-show）
  shows/
    <show_id>/            # 例：tech-invest
      show.yaml           # per-show 設定（見 3.2）
      soul.md             # 人設（自由文字，注入 script agent 的 system prompt）
      theme.md            # 主題 + 節目結構模板
      pronunciations.yaml # 專有名詞唸法對照
      voice/              # 每個 host 的參考音（克隆用，乾淨 3–10s）
        <host_id>.wav
      memory/             # 跨集記憶（見 6）
        episodes.jsonl    # 每集摘要（選題/敘事線/梗）
        threads.yaml      # 進行中的敘事線
        qa_pool.yaml      # QA 題庫
      ad_config.yaml      # 廣告 slot 設定（見 7）
      assets/             # 封面（1400–3000px 方）、片頭尾樂
      episodes/
        <YYYY-MM-DD>/     # 每集一資料夾（見 5）
  feeds/
    <show_id>.xml         # 一節目一 feed
  pipeline/               # 共用程式碼（見 4）
  backends/
    tts/                  # TTSBackend 介面 + VoxCPM / FishAudio 實作
  run_daily.py            # orchestrator（見 8）
```

---

## 3. 設定 schema（三層）

### 3.1 `network.yaml`（共用）
```yaml
editorial:
  banned_phrases: ["delve into", "high-stakes world of", "that's a great point", ...]
  style_rules: "簡潔、犀利、不說廢話；投資內容必附來源與免責。"
quality_gate:
  max_filler_density: 0.02      # 禁語密度上限
  require_source_for_claims: true
  min_pronunciation_coverage: 1.0
loudness:
  target_lufs: -16              # Apple 標準；Spotify 會正規化到 -14
  true_peak_dbtp: -1
encoding:
  format: mp3
  bitrate_kbps: 96
  mode: cbr                     # 不可 vbr（會壞 seek/duration）
  channels: mono
  sample_rate: 44100
ai_disclosure: "本節目由 AI 以主持人本人授權之克隆聲音生成。"
base_url: "https://<r2-public-domain>"   # feed / enclosure 的根
```

### 3.2 `show.yaml`（per-show）
```yaml
show_id: tech-invest
guid: <UUIDv5(feed_url, ns=ead4c236-bf58-58c6-a2c6-a6b28d128cb6)>  # 永久不變
feed_url: "https://<base>/feeds/tech-invest.xml"
title: "..."
author: "..."
owner: { name: "...", email: "..." }     # 平台 ownership 驗證用（上架時需暫時公開）
category: "Technology"                    # 必須完全比對 Apple 官方分類
language: "zh-TW"                          # 中英混合以中文為主
explicit: false
itunes_type: episodic
artwork: assets/cover.png
cadence: { schedule: "0 22 * * *", timezone: "Asia/Taipei" }   # 每晚產草稿
target_duration_min: 12
hosts:                                     # 1..N；MVP 只有 1
  - { id: tony, name: "Tony", role: host, voice_ref: voice/tony.wav }
episode_structure:                         # 對應 outline agent 的骨架
  - { type: cold_open, seconds: 30 }
  - { type: intro, seconds: 15 }
  - { type: chit_chat, minutes: 3 }        # 開場閒聊
  - { type: main }                         # 今日主題
  - { type: opinion }                      # 個人看法
  - { type: qa }                           # QA 環節
  - { type: ad_slot }                      # 廣告位（MVP=自我推廣 CTA）
  - { type: outro }
```

`soul.md` / `theme.md` / `pronunciations.yaml` 為文字/簡單對照檔，直接注入對應 agent 的 prompt。

---

## 4. Pipeline 階段（每個節目跑一次）

標記：🤖=LLM agent，⚙️=確定性程式碼，🧑=人工。每步輸入/輸出皆為 episode 資料夾內的 artifact 檔，可獨立重跑、可 resume。

| # | 步驟 | 類型 | 輸入 → 輸出 |
|---|---|---|---|
| 1 | research | 🤖 | theme.md + memory → `research.json`（選題 + 3–5 素材 + 來源 URL） |
| 2 | factcheck | 🤖 | research.json → `research.checked.json`（交叉驗證數字/引用，標記存疑） |
| 3 | outline | 🤖 | checked + soul + episode_structure → `outline.json` |
| 4 | script | 🤖 | outline + soul + memory → `transcript.json`（typed-segment，見 5.1；含免責、揭露、空 ad slot） |
| 5 | quality_gate | ⚙️(+🤖判定) | transcript.json → pass/fail。查：事實/引用有來源、禁語密度、發音覆蓋、長度。**fail 則擋下並通知** |
| 6 | 人工審稿閘 | 🧑 | 通知 Tony → 檢視/編輯 transcript.json → 一鍵核准（寫入 `approved` 旗標） |
| 7 | normalize | ⚙️ | transcript.json → `transcript.norm.json`（WeTextProcessing：縮寫大寫逐字母、mask 型號名、數字轉唸法、chunk 切分 <200 字） |
| 8 | tts | ⚙️ | norm chunks → `clips/*.wav`（VoxCPM MPS，逐段合成，同一參考音每段重錨 + 固定 seed） |
| 9 | assemble | ⚙️ | clips + 片頭尾樂 → `episode.mp3`（0.15s crossfade、修長靜音、-16 LUFS/-1 dBTP、mono CBR 96k） |
| 10 | audio_qc | ⚙️ | episode.mp3 → pass/fail（靜音/長度/爆音自動檢查） |
| 11 | metadata | 🤖 | transcript + episode.mp3 → 標題(<60字)、描述(前120字關鍵)、HTML shownotes、`captions.vtt`、`chapters.json` |
| 12 | publish | ⚙️ | 上傳 mp3+字幕+章節到 R2 → 寫 `<item>` 到 `feeds/<show>.xml`（見 9） |
| 13 | memory_write | ⚙️(+🤖摘要) | 回寫 memory（本集摘要、新敘事線、埋梗） |
| — | notify | 🔔 | 推播：已發布 + 傳播窗口（Apple 1–24h / Spotify 1–3h） |

**排序理由**：品質閘(5，阻擋式)在人工閘(6)前，先擋明顯垃圾，讓人只審過關稿；兩者都在 TTS(8)前，因 TTS 慢又吃機器，絕不燒爛稿。

---

## 5. 資料模型

### 5.1 `transcript.json`（speaker-keyed typed-segment，人工審核點）
```json
{
  "episode_id": "2026-07-01",
  "show_id": "tech-invest",
  "approved": false,
  "segments": [
    { "id": 1, "type": "content", "role": "cold_open", "speaker": "tony",
      "text": "..." },
    { "id": 7, "type": "ad", "position": "midroll", "speaker": "tony",
      "filled": false, "ad_ref": null, "text": "<self-promo CTA 預設文字>",
      "promo_code": null, "vanity_url": null, "campaign_id": null,
      "disclosure_required": false }
  ],
  "disclaimer": "以上內容為資訊分享，非投資建議。",
  "ai_disclosure": "本節目由 AI 生成..."
}
```
- **每個 segment 帶 `speaker`** → TTS 依此對應 `hosts[].voice_ref`。MVP 全部同一人。
- **`type: ad` 為第一級公民**，MVP `filled:false` 且放自我推廣文字。未來接金主只改此物件，pipeline 不動。

### 5.2 章節 = segment 邊界
`chapters.json`（`application/json+chapters` v1.2.0）由 assemble 後的各 segment 起始時間自動產生；`captions.vtt` 由 transcript + 時間軸產生。**AI pipeline 免費得到人類節目常偷懶的 transcript/chapters/SEO metadata。**

---

## 6. 跨集記憶（連續性，避免失憶與 sameness）
- `memory/episodes.jsonl`：每集一行摘要（日期、選題、講了哪些點、埋了哪些梗）。
- `memory/threads.yaml`：進行中的敘事線（「上週聊的 X 這週有進展」）。
- `memory/qa_pool.yaml`：QA 題庫（MVP 用合成 FAQ 開局；未來接社群留言）。
- research 與 script agent 讀 memory 當 context；memory_write（step 13）回寫。
- **多節目 sameness 對策**：per-show 獨立 memory + 獨立 soul/風格/temperature，禁止共用同一 prompt 範本逐字。

---

## 7. 廣告架構（未來零改接上）
採 **DAI 心智模型**（業界 74–92% 廣告是動態插入），即使 MVP 自烤音檔：
- 現在預留三鉤子：①單集=typed-segment 含空 ad slot；②assemble=segment 串接（加廣告=插入 segment）；③enclosure URL 走**自家 redirect 間接層**（未來接 Podscribe/Podsights pixel 追蹤零改動）。
- `ad_config.yaml`：per-show 廣告位定義、`agreement_signed` 閘、揭露文字。
- **合規強制**：ad segment 存在時，pipeline 自動於音檔前加口說「本段為贊助內容」、於 description 加書面揭露（FTC 要求口說+書面）。
- **法律閘**：未 `agreement_signed:true` + `advertiser_verified` 不得對真品牌產生業配音檔（防商標侵權/虛假背書，FTC 每次違規最高 $53,088）。無金主時 slot = 自我推廣 CTA。

---

## 8. Orchestrator（`run_daily.py`）
- 掃 `shows/*`，依各節目 `cadence` 判斷「今天輪到誰」。
- **並行策略（單機瓶頸）**：research/factcheck/outline/script/metadata（LLM/網路-bound）可跨節目並行；**TTS(step 8) 序列化佇列 concurrency=1**（唯一吃 MPS 的瓶頸，並行會拖垮 Mac）。
- 分階段 job queue，非一條龍腳本。每步 artifact 存檔、**冪等、可從任一步 resume**、失敗推播、成本追蹤。
- **觸發方式（主要）= 手動 one-liner `autopod`**（alias → `cd ... && uv run run_daily.py`）。因筆電非常開機，手動觸發是 MVP 主路徑，符合「本來就得坐下來審稿」的節奏。行為為**可重入**：
  - 敲一次 → 掃出今天到期節目 → 盡量往下推到**人工審稿閘**停住 → 通知「N 集待審」。
  - `autopod approve <ep>`（或直接把 `transcript.json` 的 `approved` 設 true）。
  - 再敲一次 → 偵測 `approved` → 續跑 TTS → 發布 → 通知已上線。
  - 冪等（已產/已發布不重跑）、`--date` 可補跑舊日期、`autopod status` 看卡在哪步。
- **launchd = optional 加分項**：未來若要「開蓋自動試跑」，加 `StartCalendarInterval` agent（睡眠中錯過的排程於下次喚醒補跑一次；關機不補）。非 MVP 必需。
- 因平台 pull + 自填 `pubDate`，實際敲指令的時間不影響發佈日期一致性。

---

## 9. 分發 / RSS（per-show feed）
- **一節目一 `feeds/<show_id>.xml`**。
- channel：`title/description/language/link`、`itunes:image`(1400–3000px)、`itunes:category`(比對 Apple 官方)、`itunes:explicit`、`itunes:author`、`itunes:owner`、`itunes:type`、`podcast:guid`(UUIDv5 of feed_url)、AI 揭露。
- item：`enclosure`(url + **byte length** + `audio/mpeg`)、`guid`(**永久不變、deterministic**)、`pubDate`(RFC 2822)、`itunes:duration`、`itunes:episodeType`、`podcast:transcript`(VTT)、`podcast:chapters`(JSON)、`podcast:person`(對應 hosts)。
- **enclosure URL 走自家 redirect 間接層**（`base_url/e/<show>/<ep>` → R2 物件），供未來 pixel 追蹤。
- 上架一次性流程：把 feed URL 提交 Apple Podcasts Connect / Spotify for Creators；驗證需暫時公開 owner email。之後**永不重送**，寫新 `<item>` 即自動傳播。

---

## 10. TTS 層設計
- **介面 `TTSBackend`**：`synthesize(text, voice_ref, seed) -> wav`。實作：`VoxCPMBackend`（本地 MPS）、`FishAudioBackend`（雲端 fallback）。一行抽換。
- **主力 VoxCPM**：Apache-2.0（可商用）、官方支援 Apple Silicon MPS。**逐段合成 + 每段重錨同一參考音 + 固定 seed** 以打敗長音檔漂移（bug #302）。
- **文本正規化（step 7）**：WeTextProcessing；縮寫大寫逐字母唸（GPU/NVIDIA/AI）、mask 型號名（H100、GPT-5）避免「-」讀成 minus、數字明確轉中文唸法；遞迴切 chunk（句→從句→<200 字，補句尾句號）。
- **拼接（step 9）**：0.15s crossfade、修剪 >1–2s 靜音；響度用 peak-normalize + HPF（TTS loudnorm 易 pumping，實作時 A/B 測 two-pass loudnorm vs peak+limiter），限幅 -1 dBTP。
- **合規**：僅克隆創作者本人聲音（自我授權，留書面記錄）；只用 Apache-2.0/MIT 權重或商用 API（**CC-BY-NC 權重即使自己的聲音也禁商用**）。

---

## 11. 風險與必做 spike（依序）
1. **VoxCPM 中英混合實測**（最高風險）：用 Tony 的中英混雜稿 + 參考音，實測品質、速度、漂移。無公開 code-switch benchmark，必須自驗。不行則 fallback Fish Audio cloud。
2. **響度鏈 A/B**：TTS 音檔用 loudnorm vs peak+HPF+limiter 何者無 pumping。
3. **RSS 驗證**：產出的 feed 過 Apple/Podbase validator，`guid`/enclosure length 正確。
4. **R2 + redirect 間接層**：公開網域、CORS、redirect 行為。
5. **`autopod` 手動觸發 + 可重入 + 失敗通知**：驗證 one-liner 能盡量推進、停在人工閘、核准後續跑、冪等不重複發布。launchd 睡眠喚醒補跑列為後續選配。

---

## 12. 技術選型
- **語言/執行**：Python（TTS/音訊生態、OSS 藍本 Podcastfy/podcast-creator 皆 Python）。
- **LLM agent**：Claude API（Anthropic SDK）。
- **TTS**：VoxCPM（本地）+ Fish Audio（fallback）。
- **音訊**：ffmpeg / pydub、loudness 工具。
- **文本正規化**：WeTextProcessing（`wetext`）。
- **托管**：Cloudflare R2。
- **觸發**：手動 one-liner `autopod`（主）；launchd `StartCalendarInterval`（選配）。

---

## 13. 開放問題（實作前可再定）
- 單集長度預設（暫定 12 分鐘）與 chit_chat 佔比。
- QA 題庫 MVP 的合成方式。
- research agent 的資料來源優先序（中文科技/財經媒體清單）。
- 是否第一版就把 Fish Audio fallback 接上，或先純本地（建議先純本地，介面預留）。

---

## 附錄：參考藍本
- OSS pipeline：Podcastfy、podcast-creator（artifact 檔案模型：outline.json → transcript.json → clips → stitched）、Mozilla document-to-podcast（speaker-keyed JSON 提升一致性）。
- 產品北極星：Jellypod（per-show RSS + 具名人設 + 每日自動化）。
- 標準：Podcasting 2.0 namespace、Apple/Spotify RSS 規格、IAB 廣告規範、FTC 揭露規則。
