# SPIKE 01 findings — VoxCPM 中英混合（進行中）

- 日期：2026-07-02
- 機器：Apple Silicon Mac（MPS available = True）
- 參考音：voice/ref/ref.wav（16kHz mono, 60s，Tony 本人中英混雜）
- 測試稿：spikes/spike01/sample_script_zh_en.txt（切成 2 段：179字 + 13字）
- 正規化：✅ NVIDIA→輝達、GPU→G P U、CUDA→庫達、AI→A I 皆生效；154%/H100 交給模型內建 TN

## 速度實測（關鍵發現）

| 模型 | 整體 RTF | 12 分鐘一集外推 | 產出音長 | 備註 |
|---|---|---|---|---|
| VoxCPM2 (2B) | **35.2** | **≈ 423 分鐘（7 小時）** | 21.9s | 品質最佳，但速度**不可行** |
| VoxCPM-0.5B | **2.70** | **≈ 32 分鐘** | 14.6s | 快 13×，可接受；但見下方穩定性問題 |

**根因**：`torch.compile` 只在 CUDA 生效（輸出：`torch.compile disabled - can only be optimized on CUDA device`）。Mac MPS 上等於裸跑，且 bfloat16 被迫升 float32。→ 在 CUDA GPU 上兩個模型都會快一到兩個數量級。

## 穩定性問題（0.5B 的致命傷）

- 0.5B **會隨機讓某一段幾乎不出聲（collapse 成 ~0.3–0.8s 近乎靜音）**，而且中獎的段落會變：
  - 原版（2 段, max=180）：段 01（13 字）→ 0.3s。
  - 切小（3 段, max=90）：段 00（77 字, 開頭）→ 0.8s。
  - 換 chunk 策略只是換一段中獎，**沒解決根本不穩**。
- 對照組 **2B 產出完整無 collapse**（21.9s 對得上 2 段內容）→ 穩定性是 2B > 0.5B。
- 結論：0.5B 若要用於無人值守日更，需投入顯著 hardening（`retry_badcase` 調參、逐段長度/靜音偵測 + 自動重生、換 seed 重試），風險與工時都不低。
- 0.5B 速度（RTF ~2.2–2.7，12 分鐘一集 ~26–32 分鐘）本身可接受；**瓶頸是穩定性，不是速度**。

## Rubric（1–5，待 Tony 聆聽填寫）
1. 音色相似度（像不像本人）：2B <?> / 0.5B <?>
2. 中英切換自然度：2B <?> / 0.5B <?>
3. 長音檔穩定度/漂移：2B <?> / 0.5B <?>
4. 韻律/自然度：2B <?> / 0.5B <?>
5. 速度可行性：2B ❌(7h) / 0.5B ⚠️(32min，可接受)

## 決策（待定）
- [ ] A. 本地 VoxCPM-0.5B（~32min/集，overnight 批次；需修短段截斷）
- [ ] B. VoxCPM 跑 CUDA GPU（品質+速度雙贏；需 GPU 機器 + 遠端執行）
- [ ] C. Fish Audio 雲端（中文最佳、$0.12/集、快；非本地/隱私）
- [ ] D. 繼續調 VoxCPM（chunk 策略 / cfg / timesteps）

## Ultimate Cloning 試驗（VoxCPM2 + reference_wav_path + prompt + normalize）
- 一句話（~7s 內容）→ 生成 **40.8s** 音檔，RTF **5.2**（合成 211.8s）。
- **過度生成/重複/幻覺**：三模式（ref_audio tokens + prompt + normalize=True）同開疑似不穩。待試：關 normalize、或只用 reference_wav_path 不疊 prompt、或調 cfg/timesteps。
- 但 RTF 5.2 << 先前 prompt-only 2B 的 RTF 35 → **2B 在此模式下可能快得多**（12 分鐘一集 ~60 分鐘），值得再驗。速度差 7× 的原因未明（cold warmup? chunk 長度? 模式差異?）。

> 架構備註：因 TTS 藏在 `TTSBackend` 介面後，以上任一路線只需「新增一個 backend 檔」，pipeline 不動。
