import logging

from sqlalchemy.orm import Session

from models import MarketAnalysis, Project, ProjectAssessment
from schemas import AssessmentResponse, AssessmentResult
from services.feasibility import assess_feasibility, assess_risk
from services.swot import generate_swot

logger = logging.getLogger(__name__)


def create_assessment(project: Project, db: Session) -> AssessmentResponse:
    stored = (
        db.query(MarketAnalysis)
        .filter(MarketAnalysis.project_id == project.id, MarketAnalysis.status == "complete")
        .order_by(MarketAnalysis.created_at.desc(), MarketAnalysis.id.desc())
        .first()
    )
    market_analysis = stored.analysis_json if stored and isinstance(stored.analysis_json, dict) else None

    risk = assess_risk(project, market_analysis)
    feasibility = assess_feasibility(project, market_analysis)
    swot = generate_swot(project, market_analysis)
    missing = list(dict.fromkeys(
        [factor.removeprefix("Insufficient structured evidence: ") for factor in risk.factors]
        + [constraint.removeprefix("Insufficient information: ") for constraint in feasibility.constraints]
    ))
    result = AssessmentResult(
        risk=risk,
        swot=swot,
        feasibility=feasibility,
        missing_information=missing,
        assumptions=[],
    )
    assessment = ProjectAssessment(
        project_id=project.id,
        risk_score=risk.score,
        risk_level=risk.level,
        risk_factors=[*risk.factors],
        risk_explanation=risk.explanation,
        swot_analysis=swot.model_dump(),
        feasibility_score=feasibility.score,
        feasibility_verdict=feasibility.verdict,
        feasibility_explanation=feasibility.explanation,
        feasibility_constraints=feasibility.constraints,
        missing_information=missing,
        assumptions=[],
    )
    db.add(assessment)
    try:
        db.commit()
        db.refresh(assessment)
    except Exception:
        db.rollback()
        logger.exception("Failed to save assessment for project %d", project.id)
        raise
    return AssessmentResponse(
        project_id=project.id,
        assessment_id=assessment.id,
        created_at=assessment.created_at,
        result=result,
    )
