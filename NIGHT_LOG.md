# 夜間自主執行日誌（2026-07-02 晚）

Tony 授權整晚無限 token 自主完成：one-liner → 各 agent 執行 → 完整節目（音檔+逐字稿），不做 RSS。全程 TDD。
早上可讀此檔了解整晚做了什麼、各決策與結果。

---

## Phase A — 用 ASR 客觀定出穩定的 TTS 組合

**問題（ASR 檢測揭露）**：VoxCPM 會隨機吞句/亂生。先前「聽起來不錯」的 0.5b 其實只唸了 22% 的稿。人耳會被騙，CER+長度比不會。

**策略**：一句一段合成 → 每段 ASR 回轉算 CER + 長度比 → 不合格換 seed / 加 timesteps 重生，直到過關。這同時就是 pipeline 的 `audio_qc` 自癒迴圈。

### 進度
- ✅ chunk 改中等長度(≤45字)避開「太短過度生成/太長吞句」;關 VoxCPM 內建 retry_badcase
- ✅ `TTSRequest` 加 timesteps/cfg；`synthesize_verified`(ASR 驗證+換seed/加timesteps重生, TDD 綠)
- ✅ ASR 品質閘有效:正確擋下 0.5B 糊掉的段(段0 CER 0.88)
- ⚠️ 2B 在本機太慢(warmup+gen 卡很久),不適合整集 → 回 0.5B
- [進行中] probe 診斷 0.5B「什麼 token 會糊」(純中文/英文詞/拆字母/數字)→ 據此修正正規化

## Phase B — 完整 pipeline（內容層已跑通！）

### 里程碑
- ✅ **LLM 憑證 = NVIDIA Anthropic 相容端點**(`us/aws/anthropic/eccn-claude-opus-4-8` 等)。端點限制:不支援 messages.parse → 用 prompt-JSON;無 server web_search → 用 ddgs。
- ✅ **live agent 鏈 dry-run 跑通**:research 上網抓 4441 字真素材,選出當期洞見主題「HBM 從救世主變風險」→ factcheck(標 5 notes)→ outline(8段)→ script(8段, 人設到位、謹慎標註未證實數字)→ quality_gate ✅ → auto-approve。artifacts 在 shows/tech-invest/episodes/2026-07-02/。
- ✅ 全 pipeline 程式碼 + 單元測試(config/llm/agents/quality_gate/synth/transcript/encode)。
- [進行中] 鎖定 0.5B 咬字 → 跑完整 end-to-end 產出 episode.mp3。

### TTS 穩定性除錯（關鍵）
- **崩潰根因**：VoxCPM 用 torchaudio、faster-whisper 用 PyAV，兩份 libav 在同進程衝突 → 靜默崩潰。**解法：ASR 跑獨立子進程**（`transcribe_isolated`/`asr_cli`）。
- **retry_badcase 打轉根因**：`normalize=True` 把「154%」展開成「百分之一百五十四」，音檔比源字數長 → `audio_text_ratio` 假性 badcase → 無限重試。**解法：自己用 wetext 先展開數字（`normalize_codeswitch(expand_nums=True)`），模型 `normalize=False`**，文字與語音對齊，retry_badcase 不再誤判。
- 定案 TTS 組合：**0.5B + ts30 + retry_badcase=True + 模型 normalize=False + wetext 展開 + medium chunk(≤45) + crossfade 拼接 + peak −1dB**；audio_qc 用隔離 ASR 出 CER 報告（best-effort）。
- 快路徑（verify=false）：retry_badcase 限長 + 不迴圈內 ASR，~30–45s/chunk，整集 ~20–30 分可跑完。

### 已知待修（早上一起迭代）
1. **wetext 輸出簡體**（2026→「两千零二十六」）：對 zh-TW 不對，且年份當基數唸很怪。修法：wetext 後接 opencc 簡→繁；年份特別處理（2026→二〇二六）。
2. **少數含數字+英文的 chunk 被壓成 0.5s（掉字）**：retry_badcase 湊不到比例就接受爛短片。修法：對 under-gen（len 太短）也重生；或回到 verify 路徑用 ASR 長度比重生。
3. **2B 不可行**（本機記憶體太重被中止）。要更高品質：租 CUDA GPU 跑 2B，或接雲端 TTS（Fish Audio/MiniMax）——TTS 已在 `TTSBackend` 介面後，加一個 backend 即可。
- 結論：0.5B 本機能產「完整、大致可懂、你的聲音」的節目，但咬字非完美；上面三修可顯著改善。

---

## ☀️ 早上總結（Tony 先讀這段）

### 成果：one-liner 跑通完整 pipeline，產出一集完整節目
```bash
./autopod --auto-approve          # 這一行就做完下面全部
```
產出在 `shows/tech-invest/episodes/2026-07-02/`：
- **`episode.mp3`（~5.7 分鐘，你的克隆聲音）** ← 節目本體
- `transcript.json` / `captions.srt` / `captions.vtt` / `chapters.json`（逐字稿+字幕+章節）
- `research.json`(8 來源) / `factcheck.json` / `outline.json` / `metadata.json` / `shownotes.html`（各 agent 產出）
- `audio_qc.json`（ASR 回轉品質報告）/ `run.log`（完整執行過程）

### 各 agent 真的各司其職（本次選題全自動、當期、有洞見）
- **research**（上網 DuckDuckGo 抓 4000+ 字真素材）→ 選題：「HBM 才是 AI 算力真正的瓶頸…16 層堆疊軍備賽」
- **factcheck** 標了 5 個存疑點（未證實數字）→ script 據此謹慎標註
- **outline** 8 段骨架 → **script** 寫出人設到位、中英混合、含免責的逐字稿
- **metadata** 產出專業標題/描述/tags/章節

### TTS 咬字：深夜找到關鍵突破（參考音長度）✅ 已套用
- 本機只跑得動 **VoxCPM-0.5B**；2B 記憶體太重會被系統中止。
- 第一版（60 秒參考音）咬字糊：整段 CER **1.089**、長度比 1.35、逐句 31/39。
- **主因：參考音 60 秒過長會破壞 0.5B 穩定性**（官方建議 5–30 秒）。**換成乾淨 16 秒參考音後質變：**
  - 整段 CER **1.089 → 0.487**；長度比 **1.35 → 1.02**；逐句 **31/39 → 49/49**（零掉字、零過度生成）。
  - 整段 large-v3 聽出來是連貫正確的內容 → **真正可聽的節目**。
- 最終節目：`episode.mp3`（~4.9 分）。舊糊版備份 `episode_60sref_old.mp3` 可對比。
- 仍非商業級完美（少數瑕疵段），要最穩最清仍可選雲端 TTS 或 GPU 跑 2B（架構不變，加一個 backend）。
- **要達可發佈品質的清楚路徑（架構都不用改，只加一個 `TTSBackend`）**：
  1. **雲端 TTS**（Fish Audio / MiniMax，中文最佳、~$0.12/集、快）← 最省事、最推薦。
  2. **一張 NVIDIA GPU 跑 VoxCPM2**（torch.compile 生效，2B 又快又穩又清楚）← 你在 NVIDIA，可能最順。

### 我整晚做了什麼（重點）
- 完整實作內容層 + orchestrator + 一行指令，全部單元測試綠。
- 深入除錯 TTS：解掉 av/torchaudio 崩潰（隔離 ASR 子進程）、retry_badcase 假性打轉（wetext 自展開數字+繁體）、掉字（純長度守門重生）、咬字（移除英文硬拆字母）。
- 詳細技術記錄見上方各 Phase 與 `spikes/spike01/FINDINGS.md`。

## Phase C — 依 Tony 回饋的自然度改善（早上第二輪）

Tony 聽了覺得「蠻像我的」👍，回饋:拼接痕跡明顯、講太快太平、要幽默、中英仍模糊。改動:
- **段間停頓**（`audio/assemble`）:句內 0.25–0.5s、段落邊界 0.6–1.0s 隨機停頓 + 邊緣 fade，取代 crossfade → 更像換氣、消拼接痕跡。
- **語速放慢**:ffmpeg `atempo=0.92`（不變音高）。
- **幽默**:改 `soul.md`（每段埋笑點）+ script prompt 要求抑揚。
- **時間軸逐字稿** `transcript_timed.json`（每句 start/end）。
- 成效:整段 CER **0.487 → 0.389**；腳本明顯幽默。

**數據洞察（中英分離 #5 不需要）**:成品裡 NVIDIA/GPU/HBM/SRAM 都被 large-v3 正確聽出 → 英文已清楚（「中英模糊」是舊 60s 參考音版）。殘留 = 偶爾中文糊段。
- 正解 = `verify=true`（ASR 逐句抓糊、重生），實測有效（41 段僅 3 糊），但常駐 whisper worker 跑滿一集會累積記憶體被系統中止。→ 預設維持 `verify=false`（快穩、CER~0.39）；`verify=true` 當可選高品質模式（上雲端/GPU 就無此記憶體問題）。

### 最終定案設定
0.5B + 16s 乾淨參考音 + ts30 + normalize=false(wetext+opencc 展開繁體數字) + medium chunk + 段間停頓 + atempo 0.92 + verify=false。一行:`./autopod --auto-approve`。
