from autopodcast.config import load_show
from autopodcast.llm.stub import StubLLMClient
from autopodcast.models import (
    ResearchOutput, ResearchPoint, FactCheckReport, FactNote,
    Outline, OutlineSegment, ScriptDraft, Segment, Transcript, EpisodeMetadata,
)
from autopodcast.agents import (
    run_research, run_factcheck, run_outline, run_script, run_metadata,
)


def _ctx():
    return load_show("tech-invest")


def test_research_returns_output_and_uses_research_model():
    ctx = _ctx()
    stub = StubLLMClient(json_by_schema={ResearchOutput: [
        ResearchOutput(topic_title="NVIDIA 財報", hook="鉤子", summary="摘要",
                       points=[ResearchPoint(claim="c", detail="d", source_url="u")],
                       sources=["u"])
    ]})
    out = run_research(ctx, stub, material="一些網路素材")
    assert isinstance(out, ResearchOutput) and out.topic_title == "NVIDIA 財報"
    # 用了 research_model
    assert stub.calls[0][1] == ctx.network["llm"]["research_model"]


def test_factcheck_returns_report():
    ctx = _ctx()
    research = ResearchOutput(topic_title="t", hook="h", summary="s",
                              points=[ResearchPoint(claim="c", detail="d")])
    stub = StubLLMClient(json_by_schema={FactCheckReport: [
        FactCheckReport(safe_to_use=True, disclaimer_needed=True,
                        notes=[FactNote(claim="c", status="ok")])
    ]})
    rep = run_factcheck(ctx, stub, research)
    assert isinstance(rep, FactCheckReport) and rep.safe_to_use


def test_outline_returns_segments():
    ctx = _ctx()
    research = ResearchOutput(topic_title="t", hook="h", summary="s", points=[])
    stub = StubLLMClient(json_by_schema={Outline: [
        Outline(segments=[OutlineSegment(type="main", label="主題", beat="講重點")])
    ]})
    out = run_outline(ctx, stub, research)
    assert isinstance(out, Outline) and out.segments[0].type == "main"


def test_script_returns_draft_and_uses_script_model():
    ctx = _ctx()
    stub = StubLLMClient(json_by_schema={ScriptDraft: [
        ScriptDraft(title_working="標題", segments=[
            Segment(id=1, role="main", type="content", text="內容"),
            Segment(id=2, role="ad_slot", type="ad", text="訂閱一下"),
        ])
    ]})
    draft = run_script(ctx, stub,
                       Outline(segments=[]),
                       ResearchOutput(topic_title="t", hook="h", summary="s", points=[]),
                       FactCheckReport(safe_to_use=True))
    assert isinstance(draft, ScriptDraft) and len(draft.segments) == 2
    assert stub.calls[0][1] == ctx.network["llm"]["script_model"]


def test_metadata_returns_and_uses_metadata_model():
    ctx = _ctx()
    tr = Transcript(show_id="tech-invest", episode_id="2099-01-01", title_working="w",
                    segments=[Segment(id=1, role="main", text="內容")])
    stub = StubLLMClient(json_by_schema={EpisodeMetadata: [
        EpisodeMetadata(title="標題", description="描述", shownotes_html="<p>x</p>", tags=["ai"])
    ]})
    md = run_metadata(ctx, stub, tr)
    assert isinstance(md, EpisodeMetadata) and md.title == "標題"
    assert stub.calls[0][1] == ctx.network["llm"]["metadata_model"]
