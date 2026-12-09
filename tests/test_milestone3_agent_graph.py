from services.milestone3_agents import build_agent_graph
from services.milestone3_agents.shared import load_context


def test_load_context_copies_supplied_context_and_selection():
    project = {"budget": 1000}
    state = load_context({"agent": "finance", "project_context": project})
    assert state["agent"] == "finance"
    assert state["project_context"] == project
    assert state["project_context"] is not project


def test_graph_executes_explicitly_selected_nodes_independent_of_question():
    graph = build_agent_graph()
    finance = graph.invoke({"agent": "finance", "question": "Tell me about competitors",
                            "project_context": {}, "market_analysis": None, "assessment": None})
    research = graph.invoke({"agent": "research", "question": "Will my runway last?",
                             "project_context": {}, "market_analysis": None, "assessment": None})
    what_if = graph.invoke({"agent": "what_if", "question": "Hello",
                            "project_context": {}, "market_analysis": None, "assessment": None})
    assert finance["agent"] == "finance"
    assert finance["agent_status"] == "complete"
    assert research["agent"] == "research"
    assert what_if["agent"] == "what_if"


def test_graph_rejects_missing_or_invalid_selection_without_running_agent():
    graph = build_agent_graph()
    for selected in (None, "other"):
        result = graph.invoke({"agent": selected, "question": "Will my runway last?",
                               "project_context": {"runway_months": 12}, "market_analysis": None, "assessment": None})
        assert result["agent_status"] == "error"
        assert result["validation_status"] == "invalid"
        assert result["agent_output"] is None


def test_selected_finance_does_not_switch_for_research_keywords():
    result = build_agent_graph().invoke({"agent": "finance", "question": "What are the main market opportunities?",
        "project_context": {}})
    assert result["agent"] == "finance"
    assert result["agent_status"] == "complete"
    assert "scope" in " ".join(result["final_response"]["limitations"]).lower()


def test_selected_research_does_not_switch_for_finance_keywords(monkeypatch):
    import importlib
    research = importlib.import_module("services.milestone3_agents.research_agent")
    monkeypatch.setattr(research, "research_question", lambda *_: (_ for _ in ()).throw(AssertionError("out-of-scope generation executed")))
    result = build_agent_graph().invoke({"agent": "research", "question": "Does my runway cover launch?",
        "project_context": {}})
    assert result["agent"] == "research"
    assert result["agent_status"] == "complete"
    assert "scope" in " ".join(result["final_response"]["limitations"]).lower()


def test_selected_what_if_does_not_switch_for_finance_keywords():
    result = build_agent_graph().invoke({"agent": "what_if", "question": "What if we extend runway by 6 months?",
        "project_context": {}, "market_analysis": None,
        "assessment": {"risk_assessment": {}, "feasibility": {}, "success_prediction": {}}})
    assert result["agent"] == "what_if"
    assert result["agent_status"] == "complete"


def test_selected_what_if_returns_scope_limit_for_non_scenario_question():
    result = build_agent_graph().invoke({"agent": "what_if", "question": "What are my financial risks?",
        "project_context": {}, "market_analysis": None,
        "assessment": {"risk_assessment": {}, "feasibility": {}, "success_prediction": {}}})
    assert result["agent"] == "what_if"
    assert result["agent_status"] == "complete"
    assert "scope" in " ".join(result["final_response"]["limitations"]).lower()
