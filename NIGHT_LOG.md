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
