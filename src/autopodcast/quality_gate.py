"""阻擋式品質閘（TTS 前）：檢查逐字稿的段數、免責、禁語密度。
華郵教訓：品質閘要真的能擋，不能只靠 prompt。"""
from __future__ import annotations
from dataclasses import dataclass, field

from autopodcast.config import ShowContext
from autopodcast.models import Transcript


@dataclass
class GateResult:
    passed: bool
    issues: list[str] = field(default_factory=list)


def check_quality(ctx: ShowContext, transcript: Transcript) -> GateResult:
    qg = ctx.network.get("quality_gate", {})
    editorial = ctx.network.get("editorial", {})
    banned = editorial.get("banned_phrases", [])
    issues: list[str] = []

    segs = transcript.segments
    full_text = "".join(s.text for s in segs)

    min_segments = qg.get("min_segments", 3)
    if len(segs) < min_segments:
        issues.append(f"段數 {len(segs)} < 最低 {min_segments}")

    if qg.get("require_disclaimer", True):
        if "非投資建議" not in full_text:
            issues.append("缺少免責聲明（需含『非投資建議』）")

    # 禁語密度 = 禁語出現次數 / 段數
    if segs:
        hits = sum(full_text.count(p) for p in banned)
        density = hits / len(segs)
        max_density = qg.get("max_filler_density", 0.03)
        if density > max_density:
            issues.append(f"禁語密度 {density:.2f} > 上限 {max_density}（命中 {hits} 次）")

    return GateResult(passed=(len(issues) == 0), issues=issues)
