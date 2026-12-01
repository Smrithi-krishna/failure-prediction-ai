from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import MarketAnalysis, Project, ProjectAssessment
from services.mitigation_service import (
    MitigationServiceError,
    generate_mitigations,
)
from services.recommendation_service import (
    RecommendationServiceError,
    generate_recommendations,
)


router = APIRouter(
    prefix="/milestone3",
    tags=["Milestone 3"],
)


def build_project_data(project: Project) -> dict:
    return {
        "project_name": project.project_name,
        "project_type": project.project_type,
        "description": project.description,
        "problem_being_solved": project.problem_being_solved,
        "proposed_solution": project.proposed_solution,
        "industry": project.industry,
        "target_customers": project.target_customers,
        "target_audience_description": (
            project.target_audience_description
        ),
        "geographic_scope": project.geographic_scope,
        "location": project.location,
        "business_model": project.business_model,
        "budget": project.budget,
        "budget_currency": project.budget_currency,
        "budget_status": project.budget_status,
        "runway_months": project.runway_months,
        "runway_status": project.runway_status,
        "known_competitors": project.known_competitors or [],
        "competitors_status": project.competitors_status,
    }


def build_assessment_data(
    assessment: ProjectAssessment,
) -> dict:
    return {
        "risk": {
            "score": assessment.risk_score,
            "level": assessment.risk_level,
            "factors": assessment.risk_factors,
            "explanation": assessment.risk_explanation,
        },
        "swot": assessment.swot_analysis,
        "feasibility": {
            "score": assessment.feasibility_score,
            "verdict": assessment.feasibility_verdict,
            "explanation": assessment.feasibility_explanation,
            "constraints": assessment.feasibility_constraints,
        },
        "missing_information": (
            assessment.missing_information
        ),
        "assumptions": assessment.assumptions,
    }


@router.post("/projects/{project_id}/ai-analysis")
def generate_project_ai_analysis(
    project_id: int,
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    assessment = (
        db.query(ProjectAssessment)
        .filter(
            ProjectAssessment.project_id == project_id
        )
        .order_by(
            ProjectAssessment.created_at.desc(),
            ProjectAssessment.id.desc(),
        )
        .first()
    )

    if assessment is None:
        raise HTTPException(
            status_code=400,
            detail=(
                "No assessment found. "
                "Complete the assessment before "
                "generating Milestone 3 results."
            ),
        )

    market_analysis = (
        db.query(MarketAnalysis)
        .filter(
            MarketAnalysis.project_id == project_id,
            MarketAnalysis.status == "complete",
        )
        .order_by(
            MarketAnalysis.created_at.desc(),
            MarketAnalysis.id.desc(),
        )
        .first()
    )

    if market_analysis is None:
        raise HTTPException(
            status_code=400,
            detail=(
                "No completed market analysis found."
            ),
        )

    project_data = build_project_data(project)
    assessment_data = build_assessment_data(assessment)
    market_data = market_analysis.analysis_json or {}

    try:
        recommendations = generate_recommendations(
            project_data=project_data,
            assessment_data=assessment_data,
            market_data=market_data,
        )

        mitigations = generate_mitigations(
            project_data=project_data,
            assessment_data=assessment_data,
            market_data=market_data,
        )

    except (
        RecommendationServiceError,
        MitigationServiceError,
    ) as error:
        if error.kind == "timeout":
            status_code = 504
        elif error.kind in {
            "configuration",
            "authentication",
            "rate_limit",
            "api_error",
            "generation_error",
        }:
            status_code = 502
        else:
            status_code = 500

        raise HTTPException(
            status_code=status_code,
            detail=(
                "Milestone 3 AI analysis could not be generated."
            ),
        ) from error

    return {
        "project_id": project_id,
        "status": "success",
        "recommendations": recommendations,
        "mitigations": mitigations,
    }