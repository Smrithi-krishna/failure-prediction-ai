# LangGraph agent-question handoff

The user selects an agent and includes it with each request. The backend dispatches directly and keeps no selection state.

## Request

`POST /milestone3/projects/{project_id}/agent-question` accepts `agent` (`finance`, `research`, or `what_if`) and `question` (1 to 4000 characters after trimming). Unknown fields are rejected. Missing or invalid fields receive HTTP 422.

## Response

The response envelope contains `project_id`, `assessment_id`, `market_analysis_id`, `status`, `validation_status`, `result`, `errors`, and `limitations`; it does not include agent selection. Finance result fields: `answer`, `calculation_results`, `calculation_table`, `missing_inputs`, `limitations`. Research result fields: `answer`, `claims`, `sources_used`, `missing_information`, `limitations`, `status`. What-If result fields: `answer`, `applied_modifications`, `modification_report`, `before_scores`, `after_scores`, `score_unavailable_reasons`, `changed_metrics`, `missing_inputs`, `explanations`, `limitations`, `status`.

`modification_report` is a list of `{modification, status, detail}` objects; `status` is `applied` or `unsupported`. `score_unavailable_reasons` has exactly `risk`, `feasibility`, and `success` keys, each containing a list of strings. Lists are empty when the corresponding score is available at both baseline and scenario. Scores may be `null` when the existing V2 coverage checks cannot produce them.
