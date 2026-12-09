# LangGraph agent-question frontend update

The agent-question feature now requires the user to choose Finance, Research, or What-If for each request. The backend dispatches directly to that agent and does not infer or return an agent choice.

## Request contract

Send `POST /milestone3/projects/{project_id}/agent-question`, where `project_id` is the project ID in the path. The JSON body is:

```json
{"agent":"finance","question":"Does my runway cover launch?"}
```

`agent` is required and accepts exactly `finance`, `research`, or `what_if`. `question` is required and must contain 1 to 4000 characters after whitespace trimming. Unknown fields are rejected. Missing or invalid fields receive HTTP 422.

## Agent selector

Provide a required control with exactly three options: Finance (`finance`), Research (`research`), and What-If (`what_if`). Block submission until one is selected and send its literal value as `agent` with every request. Remove any interface that displayed an automatically selected agent.

## Response rendering per agent

The response envelope contains `project_id`, `assessment_id`, `market_analysis_id`, `status`, `validation_status`, `result`, `errors`, and `limitations`. It contains no selected-agent field.

- Finance: render `answer`, `calculation_results`, `calculation_table`, `missing_inputs`, and `limitations`.
- Research: render `answer`, `claims`, `sources_used`, `missing_information`, and `limitations`. Clearly distinguish `status: "ungrounded"` from source-backed output.
- What-If: render `answer`, `modification_report`, `before_scores`, `after_scores`, `changed_metrics`, `score_unavailable_reasons`, `missing_inputs`, and `limitations`. In each `modification_report` entry, `status` is `applied` or `unsupported`; the other keys are `modification` and `detail`.

## Null-score display

When a What-If score is `null`, show the matching reason strings from `score_unavailable_reasons`. Its exact shape is `{ "risk": string[], "feasibility": string[], "success": string[] }`. A score available at both baseline and scenario has an empty corresponding list.

## Loading and errors

Show a loading state while the request is pending. An execution error uses an envelope with `status: "error"`, `errors`, and `result: null`. HTTP 422 means request validation failed; 404 means the project was not found; 409 means required Assessment V2 or linked market context is unavailable; 504 means timeout; 502 means agent execution or validation failed; and 500 means project context/database loading failed. Keep the question and selected agent after an error so the user can retry or switch agents.

## Multi-question behavior

Keep the selected agent in the UI across questions unless the user changes it. The backend keeps no agent-selection session state; send `agent` on every request.

## Scoring

For V2 risk, show `risk_assessment.categories.<category>.basis` beside each category `score`, and `risk_assessment.basis` beside `overall_risk_score`. The basis is `sourced`, `estimated`, or `null`; a score with basis `estimated` is an estimate. A category with a null score has a null basis. When `overall_risk_score` is null, show the strings in `risk_assessment.score_unavailable_reasons` to explain the missing categories or inputs.

## Checklist

- [ ] Add the required three-option agent selector.
- [ ] Block submission until an agent and a valid 1–4000 character trimmed question are present.
- [ ] Send `agent` and `question` to the agent-question endpoint on every request.
- [ ] Remove any display of an automatically selected agent.
- [ ] Render the response envelope and Finance fields.
- [ ] Render Research claims and sources, with a visible ungrounded state.
- [ ] Render What-If modifications, score comparisons, and unavailable-score reasons.
- [ ] Show loading and error states while preserving the question and selection for retry.
- [ ] Keep the selected agent between questions until the user changes it.
