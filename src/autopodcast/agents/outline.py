from __future__ import annotations

import yaml

from autopodcast.config import ShowContext
from autopodcast.llm.base import LLMClient
from autopodcast.models import ResearchOutput, Outline
from autopodcast.agents.common import build_system, model_for


def run_outline(ctx: ShowContext, llm: LLMClient, research: ResearchOutput) -> Outline:
    """依 show.yaml 的 episode_structure，把 research 編成各段骨架（beat）。"""
    structure = ctx.show.get("episode_structure", [])
    role = ("你是 outline agent。依照節目固定的段落結構，把今天的 research 編成每段的重點提示（beat）。"
            "每段 beat 用 1–3 句，具體指出這段要講什麼，讓 script agent 好寫。"
            "段落的 type 與 label 必須完全對應下面給的結構。")
    system = build_system(ctx, role)
    user = (
        "固定段落結構（請照這個 type/label 逐段產出 beat）：\n"
        f"{yaml.safe_dump(structure, allow_unicode=True)}\n\n"
        "今天的 research：\n"
        f"{research.model_dump_json(indent=2)}"
    )
    return llm.complete_json(system, user, Outline,
                            model=model_for(ctx, "default_model"), max_tokens=2500)
