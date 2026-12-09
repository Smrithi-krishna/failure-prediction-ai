from copy import deepcopy
import importlib

from services.milestone3_agents import build_agent_graph
agent_module = importlib.import_module("services.milestone3_agents.what_if_agent")
from services.milestone3_agents.what_if_agent import what_if_agent
from services.feasibility import calculate_feasibility_v2, calculate_risk_v2, calculate_success_prediction


def _market():
    return {"schema_version": "2.0", "competitor_analysis": {"status": "found", "saturation_level": "moderate",
        "competitors": [{"verification_status": "verified", "source_ids": ["S1"]}],
        "differentiation_assessment": {"level": "moderate", "source_ids": ["S1"]}},
        "market_analysis": {"growth_trends": {"trend_direction": "moderate_growth", "yearly_series": [{"source_ids": ["S1"]}]}},
        "domain_signals": {name: {"level": level, "evidence_status": "source_verified", "source_ids": ["S1"]}
            for name, level in (("technical_complexity", "medium"), ("regulatory_exposure", "low"),
                                ("operational_complexity", "medium"), ("problem_clarity", "high"))}}


def _project():
    return {"runway_months": 6, "target_launch_months": 12, "budget": 10000, "budget_currency": "USD",
            "team_size": 2, "team_roles_covered": ["Engineering"], "founder_commitment": "Full-time",
            "current_stage": "MVP", "competitors_status": "known"}


def _assessment():
    return {"risk_assessment": {"overall_risk_score": 58}, "feasibility": {"feasibility_score": 61},
            "success_prediction": {"success_probability": 52}}


def test_runway_scenario_recalculates_scores_and_preserves_inputs():
    project, assessment = _project(), _assessment()
    original_project, original_assessment = deepcopy(project), deepcopy(assessment)
    result = what_if_agent("What if we extend our runway by 6 months?", project, _market(), assessment)
    assert result.applied_modifications == {"runway_months": 12}
    assert result.before_scores["overall_risk_score"] == 58
    assert result.after_scores["overall_risk_score"] is not None
    assert result.before_scores["overall_risk_score"] != result.after_scores["overall_risk_score"]
    assert project == original_project and assessment == original_assessment


def test_budget_change_does_not_falsely_improve_scores():
    result = what_if_agent("What if we increase our budget to 20000?", _project(), _market(), _assessment())
    assert result.applied_modifications == {"budget": 20000}
    assert result.before_scores == result.after_scores
    assert result.changed_metrics == []


def test_team_size_change_uses_existing_headcount_proxy_only():
    result = what_if_agent("What if we hire two engineers?", _project(), _market(), _assessment())
    assert result.applied_modifications == {"team_size": 4}
    assert any("skills" in item.lower() for item in result.limitations)


def test_multiple_supported_scenario_changes_are_applied_together():
    result = what_if_agent(
        "What if we increase the budget to 20000 and extend runway by 6 months?",
        _project(), _market(), _assessment(),
    )
    assert result.applied_modifications == {"budget": 20000, "runway_months": 12}


def test_budget_timeline_and_team_absolute_changes_apply_together():
    result = what_if_agent("What if budget increases by 50%, timeline changes from 6 months to 9 months, and team changes from 3 to 5?",
                           _project(), _market(), _assessment())
    assert result.applied_modifications == {"budget": 15000, "target_launch_months": 9, "team_size": 5}
    assert result.after_scores["overall_risk_score"] is not None
    assert {row["status"] for row in result.modification_report} == {"applied"}
    assert result.score_unavailable_reasons["risk"] == []


def test_complete_assessment_team_scenario_recalculates_and_preserves_originals(monkeypatch):
    project, market = _project() | {"team_size": 3}, _market()
    risk, feasibility = calculate_risk_v2(project, market), calculate_feasibility_v2(project, market)
    prediction = calculate_success_prediction(risk, feasibility)
    assessment = {"risk_assessment": risk.model_dump(mode="json"),
                  "feasibility": feasibility.model_dump(mode="json"),
                  "success_prediction": prediction.model_dump(mode="json")}
    original_project, original_assessment = deepcopy(project), deepcopy(assessment)
    module = agent_module
    original_score_pair = module._score_pair
    team_scores = []

    def capture(project_copy, market_copy):
        scored = original_score_pair(project_copy, market_copy)
        team_scores.append(calculate_feasibility_v2(project_copy, market_copy).assessment_metrics["team_capability"].score)
        return scored

    monkeypatch.setattr(module, "_score_pair", capture)
    result = build_agent_graph().invoke({"agent": "what_if", "question": "What if the team size changes from 3 to 5 members?",
        "project_context": project, "market_analysis": market, "assessment": assessment})["final_response"]
    assert team_scores[0] != team_scores[1]
    assert result["before_scores"] != result["after_scores"]
    assert result["changed_metrics"]
    assert result["score_unavailable_reasons"]["feasibility"] == []
    assert project == original_project and assessment == original_assessment


def test_percentage_budget_is_the_value_scored_in_scenario(monkeypatch):
    original_score_pair = agent_module._score_pair
    scored_budgets = []

    def capture(project, market):
        scored_budgets.append(project["budget"])
        return original_score_pair(project, market)

    monkeypatch.setattr(agent_module, "_score_pair", capture)
    result = what_if_agent("What if we increase the current project budget by 50%?", _project(), _market(), _assessment())
    assert result.applied_modifications["budget"] == 15000
    assert 15000 in scored_budgets


def test_unknown_modification_is_reported_as_unsupported():
    result = what_if_agent("What if we enter another market?", _project(), _market(), _assessment())
    assert result.modification_report[0]["status"] == "unsupported"
    assert "market" in result.modification_report[0]["modification"]


def test_unsupported_market_change_does_not_change_scores():
    result = what_if_agent("What if we enter another market?", _project(), _market(), _assessment())
    assert result.applied_modifications == {}
    assert result.before_scores == result.after_scores
    assert result.status == "partial"
    assert result.missing_inputs


def test_missing_original_assessment_and_scoring_inputs_are_reported():
    result = what_if_agent("What if we extend runway by 3 months?", {}, None, None)
    assert result.status == "insufficient_information"
    assert result.missing_inputs
    assert result.after_scores["overall_risk_score"] is None
    assert set(result.score_unavailable_reasons) == {"risk", "feasibility", "success"}
    assert all(result.score_unavailable_reasons[key] for key in result.score_unavailable_reasons)


def test_graph_executes_what_if_agent():
    result = build_agent_graph().invoke({"agent": "what_if", "question": "What if we extend runway by 6 months?",
        "project_context": _project(), "market_analysis": _market(), "assessment": _assessment()})
    assert result["agent"] == "what_if"
    assert result["agent_output"].status == "partial"
    assert result["agent_status"] == "complete"


def test_what_if_errors_are_handled_by_graph(monkeypatch):
    monkeypatch.setattr(agent_module, "what_if_agent", lambda *_: (_ for _ in ()).throw(ValueError()))
    result = build_agent_graph().invoke({"agent": "what_if", "question": "What if we extend runway by 6 months?",
                                         "project_context": _project(), "market_analysis": _market(),
                                         "assessment": _assessment()})
    assert result["agent_status"] == "error"
    assert result["errors"] == ["What-If calculation could not be completed."]
