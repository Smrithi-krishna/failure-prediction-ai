from copy import deepcopy
from typing import Any, Literal, TypedDict

from pydantic import BaseModel, Field

class FinanceOutput(BaseModel):
    answer: str
    calculation_results: dict[str, Any] = Field(default_factory=dict)
    calculation_table: list[dict[str, Any]] = Field(default_factory=list)
    missing_inputs: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class ResearchClaim(BaseModel):
    claim: str
    source_ids: list[str] = Field(default_factory=list)


class ResearchSource(BaseModel):
    source_id: str
    title: str
    publisher: str | None = None
    url: str
    accessed_at: str | None = None
    supporting_excerpt: str | None = None


class ResearchOutput(BaseModel):
    answer: str
    claims: list[ResearchClaim] = Field(default_factory=list)
    sources_used: list[ResearchSource] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    status: Literal[
        "complete",
        "ungrounded",
        "partial",
        "insufficient_information",
        "error",
    ]


class WhatIfOutput(BaseModel):
    answer: str
    applied_modifications: dict[str, Any] = Field(default_factory=dict)
    modification_report: list[dict[str, str]] = Field(default_factory=list)
    before_scores: dict[str, int | None] = Field(default_factory=dict)
    after_scores: dict[str, int | None] = Field(default_factory=dict)
    score_unavailable_reasons: dict[str, list[str]] = Field(default_factory=lambda: {"risk": [], "feasibility": [], "success": []})
    changed_metrics: list[str] = Field(default_factory=list)
    missing_inputs: list[str] = Field(default_factory=list)
    explanations: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    status: Literal[
        "complete",
        "partial",
        "insufficient_information",
        "error",
    ] = "insufficient_information"


class AgentState(TypedDict, total=False):
    question: str
    project_context: dict[str, Any]
    market_analysis: dict[str, Any] | None
    assessment: dict[str, Any] | None
    agent: Literal["finance", "research", "what_if"] | None
    agent_output: FinanceOutput | ResearchOutput | WhatIfOutput | None
    agent_status: Literal["pending", "complete", "error"]
    validation_status: str
    final_response: dict[str, Any] | None
    errors: list[str]
    original_project_context: dict[str, Any]
    original_assessment: Any


def load_context(state: AgentState) -> AgentState:
    """Copy caller-supplied context without performing I/O."""
    project = state.get("project_context") or {}

    if not isinstance(project, dict):
        raise TypeError("project_context must be a mapping")

    project_copy = deepcopy(project)
    assessment_copy = deepcopy(state.get("assessment"))

    return {
        "agent": state.get("agent"),
        "question": state.get("question", ""),
        "project_context": project_copy,
        "market_analysis": deepcopy(state.get("market_analysis")),
        "assessment": assessment_copy,
        "original_project_context": deepcopy(project_copy),
        "original_assessment": deepcopy(assessment_copy),
        "agent_output": None,
        "agent_status": "pending",
        "errors": [],
    }


def validate_selection_node(state: AgentState) -> AgentState:
    selected = state.get("agent")
    if selected not in {"finance", "research", "what_if"}:
        return {
            "agent_status": "error",
            "validation_status": "invalid",
            "errors": ["A supported agent selection is required."],
        }

    return {
        "agent": selected,
        "agent_status": "pending",
    }


def _validate_finance(
    output: FinanceOutput,
    state: AgentState,
) -> None:
    if not output.answer.strip():
        raise ValueError("Finance answer is empty")

    values = output.calculation_results
    context = state.get("project_context") or {}
    question = state.get("question", "").casefold()

    if values:
        if (
            "runway_shortfall_months" in values
            or "runway_surplus_months" in values
        ):
            runway = values.get("runway_months")
            launch = values.get("target_launch_months")

            if any(
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or value < 0
                for value in (runway, launch)
            ):
                raise ValueError("Runway results lack numeric inputs")

            if (
                runway != context.get("runway_months")
                or launch != context.get("target_launch_months")
            ):
                raise ValueError(
                    "Runway inputs do not match project context"
                )

            if (
                values["runway_shortfall_months"]
                != max(0, launch - runway)
                or values["runway_surplus_months"]
                != max(0, runway - launch)
            ):
                raise ValueError("Runway results are inconsistent")

        if "funding_gap" in values:
            inputs = [
                context.get(key)
                for key in (
                    "secured_funding",
                    "monthly_burn",
                    "target_launch_months",
                )
            ]

            if any(
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or value < 0
                for value in inputs
            ):
                raise ValueError("Funding gap lacks required inputs")

            expected = max(0, inputs[1] * inputs[2] - inputs[0])

            if values["funding_gap"] != expected:
                raise ValueError("Funding gap is inconsistent")

        if "break_even_units_per_month" in values:
            price, variable, fixed = (
                context.get(key)
                for key in (
                    "unit_price",
                    "variable_cost_per_unit",
                    "fixed_monthly_costs",
                )
            )

            if (
                any(
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or value < 0
                    for value in (price, variable, fixed)
                )
                or price <= variable
            ):
                raise ValueError(
                    "Break-even result lacks valid price and cost inputs"
                )

            if (
                values["break_even_units_per_month"]
                != fixed / (price - variable)
            ):
                raise ValueError("Break-even result is inconsistent")

        table_results = {
            row.get("result"): row.get("value")
            for row in output.calculation_table
            if isinstance(row, dict)
        }

        for key, label in (
            ("runway_shortfall_months", "Runway shortfall"),
            ("runway_surplus_months", "Runway surplus"),
            ("funding_gap", "Funding gap"),
            ("break_even_units_per_month", "Break-even volume"),
        ):
            if key in values and table_results.get(label) != values[key]:
                raise ValueError(
                    f"Finance calculation table does not match {key}"
                )

        if "runway_shortfall_months" in values:
            answer = output.answer.casefold()
            consistent = (
                "shorter" in answer
                if values["runway_shortfall_months"]
                else "covers" in answer
            )

            if not consistent:
                raise ValueError(
                    "Finance explanation conflicts with runway results"
                )

    elif not output.missing_inputs or not output.limitations:
        raise ValueError(
            "Unsupported Finance calculation must disclose "
            "missing inputs and limitations"
        )

    # Check only inputs that are actually missing or invalid.
    if ("runway" in question or "money last" in question) and not values:
        required_missing = set()

        for name in ("runway_months", "target_launch_months"):
            value = context.get(name)

            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or value < 0
            ):
                required_missing.add(name)

        if not required_missing:
            raise ValueError("Available runway inputs were not used")

        if not required_missing <= set(output.missing_inputs):
            raise ValueError(
                "Unavailable runway calculation must disclose missing inputs"
            )

    requested = (
        ("funding" in question or "additional money" in question,
         "funding_gap", ("secured_funding", "monthly_burn", "target_launch_months")),
        ("break-even" in question or "break even" in question,
         "break_even_units_per_month", ("unit_price", "variable_cost_per_unit", "fixed_monthly_costs")),
    )
    for is_requested, result_key, names in requested:
        unavailable = {name for name in names if context.get(name) is None or isinstance(context.get(name), bool)
                       or not isinstance(context.get(name), (int, float)) or context.get(name) < 0}
        if is_requested and result_key not in values and not unavailable <= set(output.missing_inputs):
            raise ValueError("Unavailable Finance calculation must disclose its missing inputs")


def _validate_research(
    output: ResearchOutput,
) -> None:
    if not output.answer.strip():
        raise ValueError("Research answer is empty")

    if output.status == "error":
        raise ValueError("Research agent reported an execution error")

    sources = {
        source.source_id: source
        for source in output.sources_used
    }

    for claim in output.claims:
        if not claim.claim.strip() or not claim.source_ids:
            raise ValueError(
                "Research claims require supporting source references"
            )

        for source_id in claim.source_ids:
            source = sources.get(source_id)

            if (
                source is None
                or not (source.supporting_excerpt or "").strip()
            ):
                raise ValueError(
                    f"Research claim references unsupported source {source_id}"
                )

        if claim.claim not in output.answer:
            raise ValueError("Research answer omits a cited claim")

    if output.status == "complete" and not output.claims:
        raise ValueError(
            "Complete Research output requires at least one sourced claim"
        )

    if output.status == "ungrounded":
        if output.claims or output.sources_used:
            raise ValueError("Ungrounded Research output cannot include claims or sources")
        if not output.limitations:
            raise ValueError("Ungrounded Research output must disclose its limitation")

    if (
        output.status in {"partial", "insufficient_information"}
        and not output.missing_information
        and not output.limitations
    ):
        raise ValueError(
            "Insufficient Research output must disclose "
            "missing information or limitations"
        )


def _validate_what_if(
    output: WhatIfOutput,
    state: AgentState,
) -> None:
    if not output.answer.strip():
        raise ValueError("What-If answer is empty")

    from services.milestone3_agents.what_if_agent import _extract_changes, _score_pair

    expected_changes, _, _, _ = _extract_changes(
        state.get("question", ""),
        state.get("project_context") or {},
    )

    if output.applied_modifications != expected_changes:
        raise ValueError(
            "What-If modifications do not match "
            "the supported question interpretation"
        )

    if {item.get("modification") for item in output.modification_report if item.get("status") == "applied"} != set(expected_changes):
        raise ValueError("What-If modification report does not match applied changes")

    if output.status == "error":
        raise ValueError("What-If agent reported an execution error")

    before = output.before_scores
    after = output.after_scores

    required = {
        "overall_risk_score",
        "feasibility_score",
        "success_probability",
    }

    if set(before) != required or set(after) != required:
        raise ValueError("What-If score fields are incomplete")

    if set(output.score_unavailable_reasons) != {"risk", "feasibility", "success"} or any(
        not isinstance(reasons, list) or any(not isinstance(reason, str) for reason in reasons)
        for reasons in output.score_unavailable_reasons.values()
    ):
        raise ValueError("What-If score unavailability reasons are invalid")
    for key, score_key in (("risk", "overall_risk_score"), ("feasibility", "feasibility_score"),
                           ("success", "success_probability")):
        unavailable = before[score_key] is None or after[score_key] is None
        if unavailable != bool(output.score_unavailable_reasons[key]):
            raise ValueError("What-If score unavailability reasons do not match the scores")

    for score in (*before.values(), *after.values()):
        if score is not None and (
            isinstance(score, bool)
            or not isinstance(score, int)
        ):
            raise ValueError("What-If score is invalid")

    assessment = state.get("assessment")
    if isinstance(assessment, BaseModel):
        assessment = assessment.model_dump(mode="json")
    elif not isinstance(assessment, dict):
        assessment = {}

    if assessment:
        expected_before = {
            "overall_risk_score": (
                assessment.get("risk_assessment") or {}
            ).get("overall_risk_score"),
            "feasibility_score": (
                assessment.get("feasibility") or {}
            ).get("feasibility_score"),
            "success_probability": (
                assessment.get("success_prediction") or {}
            ).get("success_probability"),
        }

        if before != expected_before:
            raise ValueError(
                "What-If before-scores differ from AssessmentV2"
            )

    project = deepcopy(state.get("project_context") or {})
    project.update(output.applied_modifications)

    expected_after, *_ = _score_pair(project, state.get("market_analysis"))

    scoring_fields = {
        "runway_months",
        "target_launch_months",
        "team_size",
        "team_roles_covered",
        "founder_commitment",
    }

    if (
        scoring_fields.intersection(output.applied_modifications)
        and after != expected_after
    ):
        raise ValueError(
            "What-If after-scores do not match deterministic scoring"
        )

    expected_changed = [
        key
        for key, value in after.items()
        if before.get(key) is not None and value != before[key]
    ]

    if output.changed_metrics != expected_changed:
        raise ValueError(
            "What-If changed_metrics do not match score comparison"
        )

    if expected_changed and not output.explanations:
        raise ValueError("What-If score changes require explanations")

    if (
        output.status in {"partial", "insufficient_information"}
        and not (output.missing_inputs or output.limitations)
    ):
        raise ValueError(
            "Incomplete What-If result must disclose "
            "missing inputs or limitations"
        )


def guard_node(state: AgentState) -> AgentState:
    """Validate agent results and fail closed without retrying."""
    if (
        state.get("agent_status") == "error"
        or state.get("agent_output") is None
    ):
        error = (
            state.get("errors")
            or ["Agent did not produce a valid result."]
        )[0]

        return {
            "agent_status": "error",
            "validation_status": "invalid",
            "agent_output": None,
            "errors": [error],
            "final_response": {
                "status": "error",
                "error": error,
            },
        }

    try:
        selected = state.get("agent")

        models = {
            "finance": FinanceOutput,
            "research": ResearchOutput,
            "what_if": WhatIfOutput,
        }

        if selected not in models:
            raise ValueError("No selected agent contract")

        output = models[selected].model_validate(
            state["agent_output"]
        )

        if selected == "finance":
            _validate_finance(output, state)

        elif selected == "research":
            _validate_research(output)

        else:
            original_project = state.get("original_project_context")
            original_assessment = state.get("original_assessment")

            if (
                original_project is not None
                and original_project != state.get("project_context")
            ):
                raise ValueError("Original project context was modified")

            if (
                original_assessment is not None
                and original_assessment != state.get("assessment")
            ):
                raise ValueError("Original assessment was modified")

            _validate_what_if(output, state)

        return {
            "agent_output": output,
            "agent_status": "complete",
            "validation_status": "valid",
            "final_response": output.model_dump(mode="json"),
        }

    except Exception as exc:
        error = f"Agent output validation failed: {exc}"

        return {
            "agent_output": None,
            "agent_status": "error",
            "validation_status": "invalid",
            "errors": [error],
            "final_response": {
                "status": "error",
                "error": error,
            },
        }
