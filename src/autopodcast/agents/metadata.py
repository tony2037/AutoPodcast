from __future__ import annotations

from autopodcast.config import ShowContext
from autopodcast.llm.base import LLMClient
from autopodcast.models import Transcript, EpisodeMetadata
from autopodcast.agents.common import build_system, model_for


def run_metadata(ctx: ShowContext, llm: LLMClient, transcript: Transcript) -> EpisodeMetadata:
    """依逐字稿產出集數 metadata：標題、描述、HTML shownotes、tags。"""
    role = ("你是 metadata agent。依逐字稿產出上架用的 metadata。"
            "標題 < 60 字、關鍵字前置、吸引點擊；描述前 120 字最關鍵；"
            "shownotes 用簡單 HTML（<p>/<ul>/<li>），可含重點與時間軸提示；tags 3–6 個。")
    system = build_system(ctx, role)
    full_text = "\n".join(f"[{s.role}] {s.text}" for s in transcript.segments)
    user = (
        f"節目：{ctx.show.get('title')}\n工作標題：{transcript.title_working}\n\n"
        f"逐字稿：\n{full_text}\n\n"
        "請輸出 EpisodeMetadata。"
    )
    return llm.complete_json(system, user, EpisodeMetadata,
                            model=model_for(ctx, "metadata_model"), max_tokens=2000)
