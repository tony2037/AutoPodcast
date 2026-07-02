# 夜間自主執行日誌（2026-07-02 晚）

Tony 授權整晚無限 token 自主完成：one-liner → 各 agent 執行 → 完整節目（音檔+逐字稿），不做 RSS。全程 TDD。
早上可讀此檔了解整晚做了什麼、各決策與結果。

---

## Phase A — 用 ASR 客觀定出穩定的 TTS 組合

**問題（ASR 檢測揭露）**：VoxCPM 會隨機吞句/亂生。先前「聽起來不錯」的 0.5b 其實只唸了 22% 的稿。人耳會被騙，CER+長度比不會。

**策略**：一句一段合成 → 每段 ASR 回轉算 CER + 長度比 → 不合格換 seed / 加 timesteps 重生，直到過關。這同時就是 pipeline 的 `audio_qc` 自癒迴圈。

### 進度
- [進行中] 建 `chunk_sentences`（一句一段）
- [ ] 擴充 `TTSRequest`（timesteps/cfg）+ `VoxCPMBackend` 傳參
- [ ] `synthesize_verified`（ASR 驗證 + 重生）
- [ ] 在多句測試稿上逼出 CER < 0.15、len ≈ 1.0 的組合並鎖定
