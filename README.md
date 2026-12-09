# Failure Prediction AI

Failure Prediction AI is a FastAPI service and Streamlit dashboard that helps early-stage teams record a project and review generated analysis and risk estimates.

## Why

Early project decisions often have to be made with incomplete information. This app collects project details and turns them into a qualitative summary, structured risk and feasibility assessments, and suggested next steps. It keeps missing inputs visible instead of treating them as zero. Its scores are heuristics and its generated market summary is not externally verified.

## Key features

- Save and review project details, including stage, team, budget, runway, customers, and competitors.
- Generate an AI-written project and market summary from submitted details; the result is labeled unverified.
- Review heuristic risk and feasibility scores by category, with missing information called out.
- Generate SWOT analysis, recommendations, risk mitigations, and a project roadmap.
- Ask finance, research, and what-if questions about a project with a saved V2 assessment.

## Quick start

Prerequisites: Python 3.10 or newer, PostgreSQL, and a Gemini API key. Create the PostgreSQL database before starting the API.

1. Create a virtual environment and install dependencies (PowerShell):

   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install --upgrade pip
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. Create the local environment file:

   ```powershell
   Copy-Item .env.example .env
   ```

   Edit `.env` and set `DATABASE_URL` and `GEMINI_API_KEY`. On startup, the API creates missing application tables.

3. Start the API:

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn main:app --reload
   ```

4. In a second terminal, start the dashboard:

   ```powershell
   .\.venv\Scripts\python.exe -m streamlit run frontend/app.py
   ```

The API listens at `http://127.0.0.1:8000`. Interactive API documentation is at [`/docs`](http://127.0.0.1:8000/docs). The dashboard uses that API address by default; set `API_URL` to override it.

## Example

The agent question endpoint expects an agent name and question. This request and shortened response shape are from `tests/test_agent_api.py`; the test mocks the generated answer.

```http
POST /milestone3/projects/8/agent-question
Content-Type: application/json

{"agent":"finance","question":"Does my runway cover launch?"}
```

```json
{
  "project_id": 8,
  "assessment_id": 19,
  "market_analysis_id": 12,
  "status": "complete",
  "validation_status": "valid",
  "result": {
    "answer": "Synthetic test answer.",
    "missing_inputs": ["runway_months"]
  }
}
```

The endpoint requires a saved, compatible V2 market analysis and V2 assessment for the project.

## How it works

The dashboard sends requests to FastAPI. Routers load and save project and analysis records through SQLAlchemy; services calculate heuristic assessments and call Gemini for generated text. Finance and what-if agent calculations are deterministic. The research agent reuses supported evidence in saved analysis when available and otherwise labels its generated answer unverified.

```text
Streamlit dashboard -> FastAPI -> SQLAlchemy -> PostgreSQL
                                  |-> scoring services
                                  |-> Gemini API
                                  |-> finance / research / what-if workflow
```

The API also exposes these main operations:

| Operation | Routes |
| --- | --- |
| Projects | `POST /projects`, `GET /projects`, `GET /projects/{project_id}` |
| Market analysis | `POST` and `GET /projects/{project_id}/market-analysis` |
| Assessments | V1: `/projects/{project_id}/assessment`; V2: `/v2/projects/{project_id}/assessment` (both `POST` and `GET`) |
| Recommendations and mitigations | `POST` and `GET /milestone3/projects/{project_id}/recommendations-mitigations` |
| Agent questions | `POST /milestone3/projects/{project_id}/agent-question` |
| Project roadmap | `POST` and `GET /projects/{project_id}/roadmap` |

## Configuration

| Variable | Purpose | Default or example value |
| --- | --- | --- |
| `DATABASE_URL` | PostgreSQL connection used by the API | Required; `.env.example` shows `postgresql+psycopg2://<username>:<password>@localhost:5432/<database>` |
| `GEMINI_API_KEY` | Authenticates Gemini requests | Required; no default |
| `GEMINI_MODEL` | Gemini model used for generation | `gemini-3.5-flash-lite` |
| `GEMINI_TIMEOUT_MS` | Timeout for the standard Gemini client, in milliseconds | `12000` |
| `GEMINI_RESEARCH_TIMEOUT_MS` | Timeout for the separate research client, in milliseconds | `60000`; the current market analysis and research fallback do not use that client |
| `API_URL` | API base address used by the Streamlit dashboard | `http://127.0.0.1:8000` |
| `LOG_LEVEL` | Python logging level for the API | `INFO` |

## Testing

Run the test suite from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The tests mock Gemini calls and use SQLite-backed fixtures for database tests; they do not verify live Gemini access or a live PostgreSQL deployment.

## Limitations

- Market analysis summarizes submitted project information. It does not perform web search, and its market claims, figures, competitors, and sources are not independently verified.
- Research questions can reuse source-backed excerpts already present in saved analysis. Without relevant evidence, the answer is generated without web search and marked unverified.
- Risk, feasibility, and success index calculations are heuristics. The success index is not a calibrated probability; missing or unsupported data can leave scores unavailable. See the scoring rubric for the inputs and rules.
- The API does not define user authentication or project ownership checks.
- Existing databases may need the SQL migrations applied to add V2 and roadmap storage. See the migration guide before using an existing database.

## Project structure

```text
frontend/       Streamlit dashboard and views
routers/        FastAPI route handlers
services/       Analysis, scoring, generation, and agent workflows
migrations/     Versioned PostgreSQL schema changes
docs/           Integration notes and scoring rubric
tests/          Pytest suite
main.py         FastAPI application and startup
models.py       SQLAlchemy project and analysis models
schemas*.py     Request and response models
```

## Further reading

- Interactive API reference: [`/docs`](http://127.0.0.1:8000/docs) when the API is running
- [AI integration notes](docs/AI_INTEGRATION.md)
- [Scoring rubric](docs/SCORING_RUBRIC_V1.md)
- [Database migration guide](migrations/README.md)

## License

This project is licensed under the [MIT License](LICENSE).
