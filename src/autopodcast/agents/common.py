"""agent 共用：組 system prompt。"""
from __future__ import annotations

from autopodcast.config import ShowContext


def build_system(ctx: ShowContext, role: str) -> str:
    """role = 這個 agent 的職責描述；後接人設、主題、編輯準則。"""
    editorial = ctx.network.get("editorial", {})
    banned = "、".join(editorial.get("banned_phrases", []))
    rules = editorial.get("style_rules", "")
    return (
        f"{role}\n\n"
        f"=== 主持人人設（soul.md）===\n{ctx.soul}\n\n"
        f"=== 節目主題與結構（theme.md）===\n{ctx.theme}\n\n"
        f"=== 編輯準則 ===\n{rules}\n"
        f"避免使用這些空話/填充語：{banned}\n"
    )


def model_for(ctx: ShowContext, key: str) -> str:
    llm = ctx.network.get("llm", {})
    return llm.get(key) or llm.get("default_model")
