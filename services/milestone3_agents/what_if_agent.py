import re
from copy import deepcopy
from typing import Any

from services.feasibility import calculate_feasibility_v2, calculate_risk_v2, calculate_success_prediction
from services.milestone3_agents.shared import AgentState, WhatIfOutput


def _extract_changes(question: str, project: dict[str, Any]) -> tuple[dict[str, Any], list[str], list[str], list[dict[str, str]]]:
    text = question.casefold()
    changes, missing, limitations, report = {}, [], [], []
    if not any(term in text for term in ("what if", "what-if", "scenario", "if we ", "if i ", "if my ", "if the ")):
        return {}, ["A hypothetical scenario question"], ["This is outside What-If's scope; it handles hypothetical changes to supported project inputs."], []

    clauses = re.split(r"\band\b|,", text)
    aliases = {"budget": ("budget",), "runway_months": ("runway",),
               "target_launch_months": ("timeline", "launch"), "team_size": ("team", "engineer", "hire")}
    for key, terms in aliases.items():
        clause = next((part for part in clauses if any(term in part for term in terms)), None)
        if clause is None:
            continue
        baseline = project.get(key)
        number_words = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5"}
        normalized_clause = re.sub(r"\b(one|two|three|four|five)\b", lambda m: number_words[m.group()], clause)
        nums = [float(n) if "." in n else int(n) for n in re.findall(r"\d+(?:\.\d+)?", normalized_clause)]
        percent = re.search(r"([+-]?\d+(?:\.\d+)?)\s*%", clause)
        result = None
        if len(nums) >= 2 and (re.search(r"\bfrom\s+\d+(?:\.\d+)?\s+to\s+\d+(?:\.\d+)?", clause) or "→" in clause or "->" in clause):
            result = nums[-1]
        elif re.search(r"\bto\s+\d", clause) and nums:
            result = nums[-1]
        elif percent and isinstance(baseline, (int, float)) and not isinstance(baseline, bool):
            rate = float(percent.group(1))
            direction = 1 if rate > 0 or any(w in clause for w in ("increase", "extend", "add", "raise")) else -1
            result = baseline + baseline * abs(rate) / 100 * direction
        elif re.search(r"\bby\s+\d", clause) and nums and isinstance(baseline, (int, float)) and not isinstance(baseline, bool):
            result = baseline + nums[-1]
        elif key == "team_size" and nums and isinstance(baseline, (int, float)) and not isinstance(baseline, bool):
            result = baseline + nums[-1]
        if result is not None:
            changes[key] = result
            report.append({"modification": key, "status": "applied", "detail": f"Set to {result}."})
        else:
            missing.append(f"Numeric change and baseline for {key}")
            report.append({"modification": key, "status": "unsupported", "detail": "Could not determine a numeric change from the question and project baseline."})
    for clause in clauses:
        unsupported = any(term in clause for term in ("market", "geograph", "founder", "commitment", "role"))
        unknown_change = any(term in clause for term in ("change", "increase", "decrease", "reduce", "raise", "extend", "enter", "switch")) and not any(term in clause for terms in aliases.values() for term in terms)
        if unsupported or unknown_change or ("what if" in clause and not changes):
            label = next((term for term in ("market", "geograph", "founder", "commitment", "role") if term in clause), "unrecognized change")
            report.append({"modification": label, "status": "unsupported", "detail": "This change is not supported by the current project scoring inputs."})
            missing.append(f"Supported project input for {label}")
    if "budget" in changes:
        limitations.append("Budget is not used by the deterministic risk or feasibility formulas, so changing it alone does not change scores.")
    if "team_size" in changes:
        limitations.append("Team-size scoring is only a headcount proxy; adding engineers does not establish role coverage, skills, or experience.")
    if not report:
        missing.append("Recognized numeric scenario change")
        limitations.append("The requested hypothetical change could not be mapped to a supported Project scoring input.")
        report.append({"modification": "unrecognized", "status": "unsupported", "detail": "No supported modification was recognized."})
    return changes, missing, limitations, report


def _score_pair(project: dict[str, Any], market: dict[str, Any] | None) -> tuple[dict[str, int | None], list[str], dict[str, list[str]]]:
    risk = calculate_risk_v2(project, market)
    feasibility = calculate_feasibility_v2(project, market)
    prediction = calculate_success_prediction(risk, feasibility)
    missing = [name for category in risk.categories.values() for name in category.missing_information]
    missing.extend(name for metric in feasibility.assessment_metrics.values() for name in metric.missing_information)
    risk_reasons = [f"{category}: {item}" for category, value in risk.categories.items() if value.score is None for item in value.missing_information]
    feasibility_reasons = [f"{metric}: {item}" for metric, value in feasibility.assessment_metrics.items() if value.score is None for item in value.missing_information]
    if risk.overall_risk_score is None and not risk_reasons:
        risk_reasons = ["Risk scoring coverage is insufficient."]
    if feasibility.feasibility_score is None and not feasibility_reasons:
        feasibility_reasons = ["Feasibility scoring coverage is insufficient."]
    reasons = {
        "risk": list(dict.fromkeys(risk_reasons)) if risk.overall_risk_score is None else [],
        "feasibility": list(dict.fromkeys(feasibility_reasons)) if feasibility.feasibility_score is None else [],
        "success": ([*(f"Risk score unavailable: {item}" for item in risk_reasons if risk.overall_risk_score is None),
                     *(f"Feasibility score unavailable: {item}" for item in feasibility_reasons if feasibility.feasibility_score is None)]
                    if prediction.success_probability is None else []),
    }
    return ({"overall_risk_score": risk.overall_risk_score,
             "feasibility_score": feasibility.feasibility_score,
             "success_probability": prediction.success_probability}, missing, reasons)


def what_if_agent(question: str, project_context: dict[str, Any], market_analysis: dict[str, Any] | None,
                  assessment: dict[str, Any] | None) -> WhatIfOutput:
    project = deepcopy(project_context)
    if hasattr(assessment, "model_dump"):
        assessment = assessment.model_dump(mode="json")
    original = deepcopy(project)
    changes, missing, limitations, report = _extract_changes(question, project)
    project.update(changes)

    saved_scores = {}
    if isinstance(assessment, dict):
        saved_scores = {
            "overall_risk_score": (assessment.get("risk_assessment") or {}).get("overall_risk_score"),
            "feasibility_score": (assessment.get("feasibility") or {}).get("feasibility_score"),
            "success_probability": (assessment.get("success_prediction") or {}).get("success_probability"),
        }
    else:
        missing.append("AssessmentV2 baseline")
        limitations.append("Original before-scores are unavailable without the supplied AssessmentV2.")

    calculated_after, score_missing, after_reasons = _score_pair(project, market_analysis)
    if saved_scores:
        before = saved_scores
    else:
        before, original_missing, before_reasons = _score_pair(original, market_analysis)
        missing.extend(original_missing)
    if saved_scores:
        _, _, before_reasons = _score_pair(original, market_analysis)
    scoring_inputs = {"runway_months", "target_launch_months", "team_size", "team_roles_covered", "founder_commitment"}
    after = calculated_after if scoring_inputs.intersection(changes) else before.copy()
    score_reasons = {key: list(dict.fromkeys(before_reasons[key] + after_reasons[key]))
                     if before.get({"risk": "overall_risk_score", "feasibility": "feasibility_score", "success": "success_probability"}[key]) is None
                     or after.get({"risk": "overall_risk_score", "feasibility": "feasibility_score", "success": "success_probability"}[key]) is None
                     else [] for key in ("risk", "feasibility", "success")}
    changed = [key for key, value in after.items() if before.get(key) is not None and value != before[key]]
    reasons = []
    if "runway_months" in changes:
        reasons.append("Runway affects the runway-to-launch factors used by financial risk and feasibility.")
    if "team_size" in changes:
        reasons.append("Team size affects execution-risk and team-capability proxy factors.")
    if "budget" in changes:
        reasons.append("Budget does not affect the existing scoring inputs.")
    limitations.extend(reasons)
    missing.extend(score_missing)
    if not isinstance(assessment, dict):
        status = "insufficient_information"
    elif missing or any(value is None for value in after.values()):
        status = "partial"
    else:
        status = "complete"
    if changed:
        answer = "Hypothetical scoring changed: " + ", ".join(
            f"{name} {before[name]} → {after[name]}" for name in changed
        ) + "."
    elif changes:
        answer = "The scenario was calculated, but it does not change the available aggregate scores."
    else:
        answer = "No supported score change can be calculated for this scenario."
    if original != project_context:
        raise RuntimeError("Scenario isolation failed")
    return WhatIfOutput(answer=answer, applied_modifications=changes, modification_report=report, before_scores=before,
                        score_unavailable_reasons=score_reasons,
                        after_scores=after, changed_metrics=changed, missing_inputs=list(dict.fromkeys(missing)),
                        explanations=reasons, limitations=list(dict.fromkeys(limitations)), status=status)


def what_if_node(state: AgentState) -> AgentState:
    try:
        output = what_if_agent(state.get("question", ""), state.get("project_context") or {},
                               state.get("market_analysis"), state.get("assessment"))
        return {"agent_output": output, "agent_status": "complete", "errors": []}
    except Exception:
        return {"agent_output": None, "agent_status": "error", "errors": ["What-If calculation could not be completed."]}
