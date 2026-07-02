from __future__ import annotations

from autopodcast.config import ShowContext
from autopodcast.llm.base import LLMClient
from autopodcast.models import ResearchOutput, FactCheckReport
from autopodcast.agents.common import build_system, model_for


def run_factcheck(ctx: ShowContext, llm: LLMClient, research: ResearchOutput) -> FactCheckReport:
    """交叉檢視 research 的數字與論點，標記存疑處。投資內容從嚴。"""
    role = ("你是 fact-check agent。逐點檢視下面 research 的事實與數字，"
            "標記 ok/uncertain/wrong。寧可保守：不確定就標 uncertain。"
            "投資相關內容一律需要免責。")
    system = build_system(ctx, role)
    user = (
        "請檢查這份 research，對每個論點給 status 與簡短 comment；"
        "並判斷整體是否可安全使用（safe_to_use）、是否需要免責（disclaimer_needed）。\n\n"
        f"{research.model_dump_json(indent=2)}"
    )
    return llm.complete_json(system, user, FactCheckReport,
                            model=model_for(ctx, "default_model"), max_tokens=2000)
