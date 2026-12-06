# Failure Prediction AI

Failure Prediction AI is a FastAPI and Streamlit workspace for evaluating early-stage projects. It stores project inputs in PostgreSQL, generates evidence-aware market and risk analysis, and exposes a LangGraph question workflow for finance, research, and what-if scenarios.

## Highlights

- Project intake and persistence with PostgreSQL.
- MarketAnalysisV2 qualitative analysis from submitted project information.
- Deterministic Assessment V2 risk, feasibility, and success-index calculations.
- SWOT generation with evidence-reference validation.
- Milestone 3 recommendations, mitigations, and LangGraph agent questions.
- Interactive FastAPI documentation and a Streamlit dashboard.

## Technology and architecture

| Layer | Implementation |
| --- | --- |
| UI | Streamlit (`frontend/`) |
| API | FastAPI, Pydantic, Uvicorn |
| Persistence | SQLAlchemy and PostgreSQL |
| Generation | Google GenAI SDK and the configured Gemini model |
| Workflow | LangGraph (`finance`, `research`, and `what_if` agents) |
| Tests | Pytest with mocked Gemini calls |

The high-level flow is:

```text
Streamlit -> FastAPI routers -> services -> PostgreSQL
                                  \-> Gemini generation / LangGraph
```

## Milestone progress

| Milestone | Delivered |
| --- | --- |
| 1 | Project submission, validation, persistence, and MarketAnalysisV2 generation/retrieval. |
| 2 | Assessment V2 with deterministic risk and feasibility scoring, success-index calculation, SWOT, evidence limitations, and persistence. V1 assessment routes remain available for compatibility. |
| 3 | Assessment-backed recommendations and mitigations plus the LangGraph agent-question endpoint. |

## Assessment V2

Assessment V2 combines project inputs with the latest compatible MarketAnalysisV2. It provides:

- Risk categories for financial, market, technical, operational, and execution concerns.
- Feasibility metrics for financial sustainability, team capability, competitive advantage, and resource availability.
- A bounded, heuristic success index (not a calibrated probability).
- SWOT points whose source-verified classification requires valid evidence references.
- Explicit assumptions, missing information, and limitations when evidence is insufficient.

Ungrounded market analysis is never treated as verified market evidence. Market-derived scoring requires sourced evidence; unsupported values remain unknown or unavailable.

## LangGraph workflow

`POST /milestone3/projects/{project_id}/agent-question` routes a question to one of three agents:

| Agent | Behavior |
| --- | --- |
| Finance | Deterministic calculations from the saved project and assessment. |
| Research | Uses saved source-backed MarketAnalysisV2 evidence first; otherwise ordinary Gemini generation returns `ungrounded` and carries no fabricated citations or source IDs. |
| What-if | Deterministically recalculates supported assessment values for a proposed change. |

The graph validates each final response before it is returned by the API.

## Gemini and Free Tier behavior

- The default model is `gemini-3.5-flash-lite` (`GEMINI_MODEL` can override it).
- Application generation uses ordinary Gemini calls; Google Search grounding is not required by the active workflow.
- Market Analysis V2 and Research fallback responses are labelled `ungrounded` and are not externally verified.
- Recommendations, mitigations, and SWOT use ordinary Gemini generation. Finance and What-If remain deterministic.
- The Gemini API Free Tier does not provide Google Search grounding. A Gemini consumer/Pro subscription does not upgrade API project billing or quota.
- Never interpret ungrounded output as a citation, verified competitor finding, market figure, or evidence-backed confidence value.

## Installation

Prerequisites: Python 3.10+, PostgreSQL, and a Gemini API key with access to the configured model.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set these values in `.env`:

```dotenv
DATABASE_URL=postgresql+psycopg2://<username>:<password>@localhost:5432/<database>
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_API_KEY=<your-gemini-api-key>
```

Keep `.env` private. Create the PostgreSQL database before starting the API; startup initializes the application tables.

## Run locally

Start the API:

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

Start the dashboard in a second terminal:

```powershell
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py
```

The API defaults to `http://127.0.0.1:8000`; the dashboard defaults to that API URL and accepts an `API_URL` override. Swagger UI is available at [`/docs`](http://127.0.0.1:8000/docs), with ReDoc at [`/redoc`](http://127.0.0.1:8000/redoc).

Useful API routes include:

- `POST /projects` and `GET /projects/{project_id}`
- `POST`/`GET /projects/{project_id}/market-analysis`
- `POST`/`GET /v2/projects/{project_id}/assessment`
- `POST`/`GET /milestone3/projects/{project_id}/recommendations-mitigations`
- `POST /milestone3/projects/{project_id}/agent-question`
- `GET /health`, `/health/db`, and `/ready`

## Tests

Run the suite from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The automated tests mock Gemini calls and do not require live Gemini access. Keep live API checks separate from unit and integration tests.
