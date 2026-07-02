"""AutoPodcast orchestrator（one-liner 入口）。
用法：uv run python -m autopodcast.run_daily [--show tech-invest] [--auto-approve] [--dry-run] ...
不做 RSS/上傳；產出 episode.mp3 + 逐字稿 + 各 agent artifact。
"""
from __future__ import annotations
import argparse
import datetime as _dt
import json
from pathlib import Path

import soundfile as sf
from pydantic import BaseModel

from autopodcast.config import load_env, load_show, ShowContext
from autopodcast.llm.anthropic_client import AnthropicClient
from autopodcast.research_web import gather_material
from autopodcast.agents import (
    run_research, run_factcheck, run_outline, run_script, run_metadata,
)
from autopodcast.models import Transcript
from autopodcast.quality_gate import check_quality
from autopodcast.synth import synthesize_transcript
from autopodcast.audio.asr import transcribe_isolated
from autopodcast.audio.encode import to_mp3, duration_seconds
from autopodcast.audio.assemble import assemble
from autopodcast.audio.stitch import peak_normalize
from autopodcast.text.similarity import cer as _cer, length_ratio as _len_ratio
from autopodcast.text.normalize import normalize_codeswitch
from autopodcast.transcript import build_srt, build_vtt, build_chapters, SpokenUnit
from autopodcast.tts.voxcpm_backend import VoxCPMBackend

SEED_QUERIES = [
    "NVIDIA 財報 最新 資料中心",
    "AI 晶片 投資 2026",
    "科技巨頭 資本支出 AI 資料中心",
    "半導體 供應鏈 HBM 需求",
]


def _write_json(path: Path, obj) -> None:
    data = obj.model_dump() if isinstance(obj, BaseModel) else obj
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--show", default="tech-invest")
    ap.add_argument("--date", default=None, help="episode id，預設今天")
    ap.add_argument("--auto-approve", action="store_true", help="跳過人工審稿閘（無人值守）")
    ap.add_argument("--dry-run", action="store_true", help="只到逐字稿，不跑 TTS")
    ap.add_argument("--skip-web", action="store_true", help="不做網路搜尋")
    ap.add_argument("--model", default=None, help="覆寫預設 LLM 模型")
    args = ap.parse_args()

    load_env()
    ctx = load_show(args.show)
    ep_id = args.date or _dt.date.today().isoformat()
    ep_dir = ctx.episode_dir(ep_id)
    log_path = ep_dir / "run.log"
    log_lines: list[str] = []

    def log(msg: str) -> None:
        print(msg, flush=True)
        log_lines.append(msg)
        log_path.write_text("\n".join(log_lines) + "\n")

    log(f"════ AutoPodcast :: {ctx.show['title']} :: {ep_id} ════")

    default_model = args.model or ctx.network["llm"]["default_model"]
    llm = AnthropicClient(default_model=default_model)

    # 1) research（含 live web）
    material = ""
    if not args.skip_web:
        log("① research：上網蒐集素材（DuckDuckGo）…")
        material = gather_material(SEED_QUERIES, max_results=4)
        log(f"   取得素材 {len(material)} 字")
    log("① research：選題 + 整理…")
    research = run_research(ctx, llm, material)
    _write_json(ep_dir / "research.json", research)
    log(f"   選題：{research.topic_title}")
    log(f"   鉤子：{research.hook}")

    # 2) factcheck
    log("② factcheck：查核…")
    factcheck = run_factcheck(ctx, llm, research)
    _write_json(ep_dir / "factcheck.json", factcheck)
    log(f"   safe_to_use={factcheck.safe_to_use} notes={len(factcheck.notes)}")

    # 3) outline
    log("③ outline：編排段落…")
    outline = run_outline(ctx, llm, research)
    _write_json(ep_dir / "outline.json", outline)
    log(f"   段落數={len(outline.segments)}")

    # 4) script
    log("④ script：寫逐字稿…")
    draft = run_script(ctx, llm, outline, research, factcheck,
                       target_minutes=ctx.show.get("target_duration_min", 4))
    transcript = Transcript(
        show_id=ctx.show_id, episode_id=ep_id, title_working=draft.title_working,
        segments=draft.segments, ai_disclosure=ctx.network.get("ai_disclosure", ""),
        approved=False,
    )
    _write_json(ep_dir / "transcript.json", transcript)
    log(f"   工作標題：{draft.title_working}  段數={len(draft.segments)}")

    # 5) 阻擋式品質閘
    log("⑤ quality_gate：檢查…")
    gate = check_quality(ctx, transcript)
    _write_json(ep_dir / "quality_gate.json", {"passed": gate.passed, "issues": gate.issues})
    if gate.passed:
        log("   ✅ 通過")
    else:
        log(f"   ⚠️ 問題：{gate.issues}")
        if not args.auto_approve:
            log("   ✋ 品質閘未過且非 auto-approve，停在此。請修正或用 --auto-approve。")
            return 1

    # 6) 人工審稿閘
    if args.auto_approve:
        transcript.approved = True
        _write_json(ep_dir / "transcript.json", transcript)
        log("⑥ human gate：--auto-approve 自動核准。")
    else:
        log(f"⑥ human gate：請審閱 {ep_dir/'transcript.json'}，核准後用 --auto-approve 重跑。")
        return 0

    if args.dry_run:
        log("--dry-run：到逐字稿為止，跳過 TTS。")
        return 0

    # 7) TTS（逐句 ASR 自癒）
    tts_cfg = ctx.network.get("tts", {})
    log(f"⑦ TTS：{tts_cfg.get('model_id')}（ASR 閘 {tts_cfg.get('asr_model')}）逐句合成…")
    verify = tts_cfg.get("verify", False)
    asr_model = tts_cfg.get("asr_model", "large-v3")
    backend = VoxCPMBackend(
        model_id=tts_cfg.get("model_id", "openbmb/VoxCPM-0.5B"),
        default_timesteps=tts_cfg.get("inference_timesteps", 30),
        default_cfg=tts_cfg.get("cfg_value", 2.0),
        normalize=tts_cfg.get("normalize", False),
        # 快路徑：retry_badcase=True 於生成時就限制音檔長度（防過度生成拖慢），不在迴圈內 ASR
        retry_badcase=tts_cfg.get("retry_badcase", True),
    )
    if verify:
        verify_model = tts_cfg.get("asr_verify_model", "medium")
        from autopodcast.audio.asr_worker import AsrWorker
        log(f"   啟動 ASR 驗證 worker（{verify_model}）…")
        worker = AsrWorker(model_size=verify_model)
        try:
            clips, units, results = synthesize_transcript(
                ctx, backend, transcript.segments, worker.transcribe, log=log)
        finally:
            worker.close()
    else:
        log("   快路徑：retry_badcase 限長 + 不迴圈內 ASR（最終整段 QC）")
        clips, units, results = synthesize_transcript(
            ctx, backend, transcript.segments, None, log=log)

    # 8) 組裝（段間停頓,更像真人）→ peak → wav → mp3（atempo 放慢）
    acfg = ctx.network.get("audio", {})
    audio, sr, unit_times = assemble(
        clips, [u[0] for u in units],
        within_pause=tuple(acfg.get("pause_within", [0.25, 0.5])),
        boundary_pause=tuple(acfg.get("pause_boundary", [0.6, 1.0])),
        edge_fade_ms=acfg.get("edge_fade_ms", 8), seed=42,
    )
    audio = peak_normalize(audio, peak_db=acfg.get("peak_db", -1.0))
    wav_path = ep_dir / "episode.wav"
    sf.write(str(wav_path), audio, sr)
    enc = acfg.get("encode", {})
    tempo = acfg.get("tempo", 1.0)
    mp3_path = ep_dir / "episode.mp3"
    to_mp3(wav_path, mp3_path,
           bitrate_kbps=enc.get("bitrate_kbps", 96),
           channels=enc.get("channels", 1),
           sample_rate=enc.get("sample_rate", 44100), tempo=tempo)
    dur = duration_seconds(mp3_path)
    log(f"⑧ 音檔：{mp3_path.name}  長度 {dur:.1f}s（含段間停頓、語速 x{tempo}）")

    # 9) audio_qc：逐句驗證統計 + 整段 ASR 回轉（隔離子進程）
    log("⑨ audio_qc：ASR 回轉比對（隔離子進程）…")
    full_norm = normalize_codeswitch(
        "".join(s.text for s in transcript.segments), ctx.pronunciations)
    accepted = sum(1 for r in results if r.accepted)
    verify_cer = [r.cer for r in results if r.cer >= 0]
    qc = {"chunks": len(results), "accepted": accepted,
          "mean_verify_cer": round(sum(verify_cer) / len(verify_cer), 3) if verify_cer else None,
          "per_chunk": [{"text": r.text, "cer": round(r.cer, 2),
                         "len_ratio": round(r.len_ratio, 2), "attempts": r.attempts,
                         "accepted": r.accepted, "asr": r.asr_text} for r in results]}
    log(f"   逐句驗證：接受 {accepted}/{len(results)}")
    try:
        asr_text = transcribe_isolated(str(wav_path), model_size=asr_model)
        qc["overall_cer"] = round(_cer(full_norm, asr_text), 3)
        qc["overall_len_ratio"] = round(_len_ratio(full_norm, asr_text), 3)
        qc["asr_text"] = asr_text
        log(f"   整段 CER {qc['overall_cer']}  長度比 {qc['overall_len_ratio']}")
    except Exception as e:  # ASR 失敗不影響節目產出
        qc["error"] = str(e)
        log(f"   ⚠️ audio_qc ASR 失敗（不影響節目）：{e}")
    _write_json(ep_dir / "audio_qc.json", qc)

    # 10) metadata
    log("⑩ metadata：標題/描述/shownotes…")
    metadata = run_metadata(ctx, llm, transcript)
    _write_json(ep_dir / "metadata.json", metadata)
    (ep_dir / "shownotes.html").write_text(metadata.shownotes_html)
    log(f"   標題：{metadata.title}")

    # 11) 字幕 + 章節 + 時間軸逐字稿（時間依 atempo 縮放，對齊最終 mp3）
    role_labels = {s["type"]: s.get("label", s["type"])
                   for s in ctx.show.get("episode_structure", [])}
    scale = 1.0 / tempo if tempo else 1.0
    su = [SpokenUnit(role=role, text=text, start=round(st * scale, 3), end=round(en * scale, 3))
          for (role, text, _dur), (st, en) in zip(units, unit_times)]
    (ep_dir / "captions.srt").write_text(build_srt(su))
    (ep_dir / "captions.vtt").write_text(build_vtt(su))
    _write_json(ep_dir / "chapters.json", build_chapters(su, role_labels))
    # 時間軸逐字稿：每句帶 start/end（跟字幕同粒度）
    _write_json(ep_dir / "transcript_timed.json",
                {"episode_id": ep_id, "title": transcript.title_working,
                 "units": [{"role": u.role, "text": u.text,
                            "start": u.start, "end": u.end} for u in su]})
    log("⑪ 字幕 captions.srt/.vtt + chapters.json + transcript_timed.json")

    log("════ 完成 ════")
    log(f"產出目錄：{ep_dir}")
    log(f"  節目音檔：episode.mp3（{dur:.1f}s）")
    log(f"  逐字稿：transcript.json / captions.srt / captions.vtt")
    log(f"  agent 產出：research/factcheck/outline/metadata.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
