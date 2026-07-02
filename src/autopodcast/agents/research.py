from __future__ import annotations

from autopodcast.config import ShowContext
from autopodcast.llm.base import LLMClient
from autopodcast.models import ResearchOutput
from autopodcast.agents.common import build_system, model_for


def run_research(ctx: ShowContext, llm: LLMClient, material: str = "") -> ResearchOutput:
    """選出今日主題並蒐集素材。material = 選配的即時網路素材（ddgs 抓來的）。"""
    role = ("你是這個 podcast 的 research agent。你的工作：依節目主題方向，"
            "選出「今天」一個具體、有趣、有數字、且能延伸出投資角度的主題，並整理支撐素材。")
    system = build_system(ctx, role)
    if material:
        user = (
            "以下是剛從網路蒐集到的最新素材（可能雜亂，請自行判斷取捨、只用可信的）：\n"
            f"{material}\n\n"
            "請據此選定今天的主題，產出結構化 research。points 要有具體數字，"
            "sources 盡量填實際 URL。"
        )
    else:
        user = (
            "目前沒有即時網路素材。請就你已知的、具體且有數字的科技/投資主題選一個，"
            "產出結構化 research；sources 可標為『一般知識』。避免捏造精確到不合理的數字。"
        )
    return llm.complete_json(system, user, ResearchOutput,
                            model=model_for(ctx, "research_model"), max_tokens=2500)
