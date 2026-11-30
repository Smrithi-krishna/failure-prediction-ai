from models import Project
from schemas import FeasibilityAssessment, RiskAssessment


_UNKNOWN = {None, "", "unknown", "n/a", "not known yet", "not decided"}


def _missing(project: Project) -> list[str]:
    fields = (
        "description", "problem_being_solved", "proposed_solution", "industry",
        "target_customers", "target_audience_description", "geographic_scope",
        "business_model", "budget_status", "runway_status",
    )
    missing = [
        name for name in fields
        if getattr(project, name, None) is None
        or str(getattr(project, name, "")).strip().lower() in _UNKNOWN
    ]
    if getattr(project, "competitors_status", "unknown") == "unknown":
        missing.append("known_competitors")
    if getattr(project, "budget_status", None) == "Amount" and (
        getattr(project, "budget", None) is None
        or not getattr(project, "budget_currency", None)
    ):
        missing.extend(name for name in ("budget", "budget_currency") if name not in missing)
    if getattr(project, "runway_status", None) == "Enter months" and getattr(project, "runway_months", None) is None:
        missing.append("runway_months")
    return missing


def assess_risk(project: Project, market_analysis: dict | None) -> RiskAssessment:
    missing = _missing(project)
    if not isinstance(market_analysis, dict):
        missing.append("market_analysis")
    else:
        competition = market_analysis.get("competitor_analysis") or {}
        if competition.get("status") == "insufficient":
            missing.append("verified_competitor_evidence")
    factors = [f"Insufficient structured evidence: {name}" for name in dict.fromkeys(missing)]
    return RiskAssessment(
        score=None,
        level="unknown",
        factors=factors,
        explanation="A numerical risk score cannot be supported by the available structured evidence.",
    )


def assess_feasibility(project: Project, market_analysis: dict | None) -> FeasibilityAssessment:
    missing = _missing(project)
    if not isinstance(market_analysis, dict):
        missing.append("market_analysis")
    constraints = [f"Insufficient information: {name}" for name in dict.fromkeys(missing)]
    return FeasibilityAssessment(
        score=None,
        verdict="insufficient_information",
        explanation="Feasibility cannot be scored reliably from the information currently collected.",
        constraints=constraints,
    )
