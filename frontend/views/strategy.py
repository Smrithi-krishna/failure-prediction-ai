import html
import json
from urllib.error import HTTPError, URLError

import streamlit as st

from frontend.utils import call_api, page_header


PRIORITY_COLORS = {"High": "#DC2626", "Medium": "#D97706", "Low": "#15803D"}


def _detail(error: HTTPError) -> str:
    try:
        payload = json.loads(error.read().decode("utf-8"))
        detail = payload.get("detail", "Request failed")
        return detail if isinstance(detail, str) else json.dumps(detail)
    except (ValueError, UnicodeDecodeError, AttributeError):
        return "Request failed"


def _priority(value):
    color = PRIORITY_COLORS.get(value, "#667085")
    return f"<span style='color:{color};font-weight:700'>{html.escape(str(value or 'Unspecified'))}</span>"


def _recommendation_card(item):
    with st.container(border=True):
        st.markdown(f"### {html.escape(str(item.get('title') or 'Recommendation'))}")
        st.caption(f"{html.escape(str(item.get('category') or 'Uncategorized'))} · Priority {_priority(item.get('priority'))}")
        if item.get("problem"):
            st.markdown(f"**Problem**  \n{item['problem']}")
        if item.get("action"):
            st.markdown(f"**Action**  \n{item['action']}")
        if item.get("expected_outcome"):
            st.markdown(f"**Expected outcome**  \n{item['expected_outcome']}")


def _mitigation_card(item):
    with st.container(border=True):
        st.markdown(f"### {html.escape(str(item.get('risk') or 'Risk'))}")
        st.caption(f"{html.escape(str(item.get('category') or 'Uncategorized'))} · Priority {_priority(item.get('priority'))} · {html.escape(str(item.get('priority_source') or ''))}")
        if item.get("strategy"):
            st.markdown(f"**Strategy**  \n{item['strategy']}")
        if item.get("action_steps"):
            st.markdown("**Action steps**")
            for step in item["action_steps"]:
                st.markdown(f"- {step}")
        if item.get("expected_outcome"):
            st.markdown(f"**Expected outcome**  \n{item['expected_outcome']}")
        if item.get("success_metric"):
            st.markdown(f"**Success metric**  \n{item['success_metric']}")


def _render_result(payload):
    recommendations = payload.get("recommendations") or {}
    mitigations = payload.get("mitigations") or {}

    st.markdown("<p class='va-section-label'>Milestone 3 · V2-based strategy</p>", unsafe_allow_html=True)
    st.caption(f"Assessment #{payload.get('assessment_id', 'unknown')} · Analysis #{payload.get('analysis_id', 'unknown')}")

    if recommendations.get("summary"):
        with st.container(border=True):
            st.subheader("Executive Direction")
            st.write(recommendations["summary"])

    st.subheader("Recommendations")
    items = recommendations.get("recommendations") or []
    if items:
        for item in items:
            _recommendation_card(item)
    else:
        st.info("No recommendations were returned.")

    roadmap = recommendations.get("execution_roadmap") or []
    if roadmap:
        st.subheader("Execution Roadmap")
        for index, step in enumerate(roadmap, 1):
            st.markdown(f"**{index}.** {step}")

    st.subheader("Risk Mitigations")
    mitigation_items = mitigations.get("mitigations") or []
    if mitigation_items:
        for item in mitigation_items:
            _mitigation_card(item)
    else:
        st.info("No mitigations were returned for the current V2 assessment.")

    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.subheader("Recommendation Assumptions")
            for item in recommendations.get("assumptions") or ["None identified"]:
                st.markdown(f"- {item}")
    with right:
        with st.container(border=True):
            st.subheader("Information Needed")
            for item in recommendations.get("missing_information") or ["None identified"]:
                st.markdown(f"- {item}")


def page_strategy():
    page_header(
        "Recommendations & Mitigations",
        "Generate and review V2-based strategic recommendations and risk responses for a project.",
    )
    with st.container(border=True):
        st.subheader("LangGraph agent workspace")
        st.info(
            "The current FastAPI application does not expose a question or What-If HTTP route for LangGraph yet. "
            "No agent request is sent from this frontend until the backend publishes that contract."
        )
    project_id = st.number_input(
        "Project ID",
        min_value=1,
        step=1,
        value=int(st.session_state.get("current_project_id") or 1),
        key="strategy_project_id",
    )
    generate_col, load_col = st.columns(2)
    generate = generate_col.button("Generate recommendations", type="primary", use_container_width=True)
    load_latest = load_col.button("Load latest saved", use_container_width=True)
    if not (generate or load_latest):
        return

    method = "POST" if generate else "GET"
    try:
        with st.spinner("Generating recommendations and mitigations..." if generate else "Loading saved strategy..."):
            payload = call_api(
                f"/milestone3/projects/{int(project_id)}/recommendations-mitigations",
                method,
                timeout=120 if generate else 15,
            )
        _render_result(payload)
    except HTTPError as error:
        if error.code == 400:
            st.warning(_detail(error))
        elif error.code == 404:
            st.info("No saved recommendations exist for this project yet. Generate them after completing Assessment V2.")
        elif error.code in (502, 504):
            st.error(f"Milestone 3 generation is temporarily unavailable: {_detail(error)}")
        else:
            st.error(f"Backend error {error.code}: {_detail(error)}")
    except TimeoutError:
        st.error("The request timed out. Try loading the latest saved result later.")
    except URLError:
        st.error("Could not reach the backend.")
    except json.JSONDecodeError:
        st.error("The backend returned an invalid JSON response.")
