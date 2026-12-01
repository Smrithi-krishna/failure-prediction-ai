# AI Integration and Team Handoff

This guide describes what the AI services currently do and the minimum work left to complete Milestones 1 and 2. Exact scoring behavior is in [`SCORING_RUBRIC_V1.md`](SCORING_RUBRIC_V1.md).

## A. AI files I implemented

### `services/ai_models.py`

- Defines internal Pydantic models for MarketAnalysisV2 and AssessmentV2 outputs.
- Validates fields, score bounds, evidence statuses, URLs, and source references before service results are used.
- These are internal validation models; backend still needs shared API schemas.

### `services/gemini_service.py`

- `generate_market_analysis_v2(project, project_id)` receives project information and returns validated MarketAnalysisV2.
- Builds research queries, calls Gemini with Google Search grounding, captures source metadata, then asks Gemini to extract structured results.
- Unsupported market figures are nulled; non-USD values are not converted because no FX provider is configured.

### `services/feasibility.py`

- `calculate_risk_v2` maps supported project and market evidence to five risk categories and an aggregate.
- `calculate_feasibility_v2` calculates four feasibility metrics; `calculate_success_prediction` calculates the bounded success heuristic.
- Missing fields or evidence are reported and excluded rather than scored as zero. The exact rules are in the rubric.

### `services/swot.py`

- `generate_swot_v2(project, market_analysis)` asks Gemini for four evidence-referenced SWOT quadrants.
- Checks each quadrant has 3–5 nonblank points and validates evidence statuses and source IDs.
- Also retains the legacy V1 SWOT function used by the current assessment API.

### `services/assessment_service.py`

- `build_assessment_v2(project, market_analysis)` validates the supplied MarketAnalysisV2, coordinates scoring and SWOT, and returns AssessmentV2.
- It expects the backend to retrieve the analysis and pass its JSON; the V2 builder does not read or write the database.
- The legacy `create_assessment(project, db)` still performs database work for the current V1 API path.

### `routers/analysis.py` — AI integration changes only

- The AI integration changed the POST workflow to call `generate_market_analysis_v2` and preserve the complete validated V2 JSON result.
- It removed the unconditional replacement of competitor findings with an insufficient result.
- The route stores the result through the existing MarketAnalysis JSON field. API lifecycle and persistence remain backend responsibilities.

### `tests/test_ai_integration_v2.py`

- Mocks Gemini/Search responses and checks grounding metadata, source validation, null market estimates, scoring, missing inputs, and V2 SWOT references.
- These tests do not verify live Gemini/Search or end-to-end API behavior.

### `tests/test_assessment_workflow.py`

- Covers the current V1 assessment workflow, SWOT validation/failure, persistence rollback, and POST/GET behavior.
- It does not show that the current assessment API is connected to AssessmentV2.

## B. Current AI pipeline

### Milestone 1 — Market Analysis

The analysis POST currently calls the Gemini service. It uses project information to construct Google Search grounding queries, captures grounding sources, and asks Gemini to structure findings as MarketAnalysisV2. Internal Pydantic validation checks the output and its evidence references. Unsupported numerical market values remain null. The existing route saves the complete JSON in `MarketAnalysis.analysis_json` and its GET returns the latest stored JSON.

Research is labelled complete only when source-linked evidence covers market size, growth, opportunities, challenges, competitor analysis, and all four domain signals. Unsupported values remain unknown/null and uncovered sections are reported. Source IDs are checked against the result's source registry; source-linked excerpts are used when measuring section coverage. Live research has not been verified, and the frontend renderer still expects the older Market Analysis shape.

### Milestone 2 — Assessment

The V2 builder accepts project data and MarketAnalysisV2 JSON supplied by the backend. It calculates risk and feasibility deterministically, calculates a success index only when both aggregates meet coverage requirements, and asks Gemini for validated SWOT points. Missing fields and insufficient evidence remain missing or null.

The current assessment POST/GET API still uses V1 and does not call the V2 builder. The complete AssessmentV2 is not persisted or retrievable through the API yet.

## C. Backend work required

1. Add `current_stage`, `team_size`, `team_roles_covered`, `founder_commitment`, and `target_launch_months` to Project handling.
2. Update Project request/response schemas and API handling to accept and return these values.
3. Finish the Market Analysis API contract: its POST already calls the V2 generator; expose the complete V2 response without converting it to V1.
4. Keep the complete versioned MarketAnalysisV2 in the existing JSON result field and preserve it through GET. Add explicit V1/V2 handling without reinterpreting legacy records.
5. Connect `assessment_service.build_assessment_v2` to the assessment API. The current API still uses V1 behavior.
6. Implement assessment POST and GET for the complete versioned AssessmentV2 result.
7. Return risk, feasibility, success index, SWOT, evidence, source references, missing information, assumptions, and other output metadata.
8. Handle missing, failed, legacy, or incompatible Market Analysis safely; preserve existing V1 records and behavior during transition.

## D. Database work required

- Add the five new fields to the existing Project SQLAlchemy model and create/apply the required migration.
- The existing MarketAnalysis JSON result field already stores the complete V2 payload. Keep using it and preserve the full payload through retrieval; a new table is not needed for this result.
- Ensure the existing ProjectAssessment storage can retain and return the complete versioned AssessmentV2; its current fields store only the V1 result.
- Preserve existing records and V1 compatibility. Use the current JSON-based structure where suitable; separate tables for nested results are not required by the AI service.

## E. Frontend work required

1. Add the five Project inputs.
2. Display Market Analysis results.
3. Display overall risk and its five categories.
4. Display overall feasibility and its four metrics.
5. Display the success index as an uncalibrated heuristic.
6. Display Strengths, Weaknesses, Opportunities, and Threats.
7. Show evidence, sources, missing information, and unavailable values. Handle null and partial results without showing a zero score.

## F. Minimum requirements to start Milestone 3

The team can start Milestone 3 when this basic flow works end to end:

- A user submits a project; the backend saves and retrieves its information, including the five new fields.
- Market Analysis runs, saves the complete MarketAnalysisV2, and returns the saved result.
- Assessment uses that saved V2 analysis and generates risk, feasibility, success index, and SWOT.
- The complete AssessmentV2 is saved and can be retrieved.
- The frontend displays the results and handles missing inputs, null scores, and basic API errors without crashing.

Perfect scoring accuracy, polished UI, extra infrastructure, and architectural redesign are not prerequisites.

## G. Final conclusion and ownership

| Area | Owner | Status |
|---|---|---|
| AI integration | Me | Market research coverage and qualitative source validation are implemented. Verify live Gemini/Search and review citation relevance with real results. |
| Backend/API | Backend teammate | Add the five Project fields, shared V2 schemas, and connect V2 analysis and assessment POST/GET workflows. |
| Database | Backend teammate | Migrate Project fields and persist/retrieve complete versioned MarketAnalysisV2 and AssessmentV2 while retaining V1 records. |
| Frontend | Frontend teammate | Add the five inputs and display saved V2 analysis/assessment, including null and partial results. |
| Full integration testing | Team | Test project submission through saved-result retrieval, including basic failure and missing-input cases; run a live Gemini/Search check. |

The AI service layer is ready for backend connection, but Milestones 1 and 2 are not yet complete end to end. Finish the listed API, database, and frontend connections, then verify the full flow before starting Milestone 3.
