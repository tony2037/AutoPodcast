from __future__ import annotations

from autopodcast.config import ShowContext
from autopodcast.llm.base import LLMClient
from autopodcast.models import ResearchOutput, FactCheckReport, Outline, ScriptDraft
from autopodcast.agents.common import build_system, model_for


def run_script(ctx: ShowContext, llm: LLMClient, outline: Outline,
               research: ResearchOutput, factcheck: FactCheckReport,
               target_minutes: int = 4) -> ScriptDraft:
    """把 outline 寫成逐字稿（口語、帶人設、中英混合）。每段一個 segment。"""
    role = (
        "你是 script agent，用主持人 Tony 的第一人稱口語，把 outline 寫成可以直接唸出來的逐字稿。\n"
        "規則：\n"
        "- 每個 outline 段落產一個 segment，text 是那段要唸的完整口語內容。\n"
        "- 語氣依人設：語速明快、資訊密度高、先講結論。\n"
        "- **幽默是招牌**：每段至少埋一個笑點或犀利吐槽（工程師自嘲/生活比喻/戳破炒作），"
        "短、準、講完馬上回重點，不要硬塞、不要油。\n"
        "- 多用短句、問句、驚嘆製造抑揚，避免每句一樣長一樣平。\n"
        "- 中文為主，科技術語保留英文（NVIDIA、GPU、AI、CUDA…）。\n"
        "- fact-check 標為 uncertain/wrong 的內容不要當成事實講；投資看法要標明是個人看法。\n"
        "- ad_slot 段：因為目前沒有業配，寫成自我推廣 CTA（請聽眾訂閱/分享），type 設為 'ad'。\n"
        "- outro 段：務必自然帶到一句『以上為資訊與個人觀點分享，非投資建議』。\n"
        "- 其餘段 type 設為 'content'。segment 的 role 用 outline 段落的 type。\n"
        f"- 目標總長約 {target_minutes} 分鐘口語（別太長）。"
    )
    system = build_system(ctx, role)
    user = (
        "outline：\n"
        f"{outline.model_dump_json(indent=2)}\n\n"
        "research（素材來源）：\n"
        f"{research.model_dump_json(indent=2)}\n\n"
        "fact-check（注意事項）：\n"
        f"{factcheck.model_dump_json(indent=2)}\n\n"
        "請輸出 ScriptDraft：title_working + 依序的 segments（id 從 1 遞增）。"
    )
    return llm.complete_json(system, user, ScriptDraft,
                            model=model_for(ctx, "script_model"), max_tokens=4000)
