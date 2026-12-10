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

    mitigation_items = mitigations.get("mitigations") or []
    roadmap = recommendations.get("execution_roadmap") or []
    if roadmap:
        st.subheader("Execution Roadmap")
        for index, step in enumerate(roadmap, 1):
            st.markdown(f"**{index}.** {step}")
        st.caption("The backend currently supplies roadmap steps as text; no separate timeline or milestone fields are exposed.")

    roadmap_rows = []
    for item in items:
        roadmap_rows.append({
            "Track": "Recommendation",
            "Action": item.get("action"),
            "Priority": item.get("priority"),
            "Success metric / outcome": item.get("expected_outcome"),
        })
    for item in mitigation_items:
        roadmap_rows.append({
            "Track": "Mitigation",
            "Action": " ".join(item.get("action_steps") or []),
            "Priority": item.get("priority"),
            "Success metric / outcome": item.get("success_metric") or item.get("expected_outcome"),
        })
    if roadmap_rows:
        st.subheader("Action Roadmap")
        st.dataframe(roadmap_rows, use_container_width=True, hide_index=True)

    st.subheader("Risk Mitigations")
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


def _render_agent_response(payload, selected_agent):
    status = payload.get("status", "error")
    result = payload.get("result") or {}

    if status == "ambiguous":
        st.warning("The agent could not determine whether this is a finance, research, or What-If question.")
        for item in payload.get("limitations") or []:
            st.caption(item)
        return
    if status == "error":
        st.error("The agent did not return a validated answer.")
        for item in payload.get("errors") or ["Unknown agent error"]:
            st.caption(item)
        return

    st.markdown(f"<p class='va-section-label'>Agent: {html.escape(str(selected_agent))} · Status: {html.escape(str(status))}</p>", unsafe_allow_html=True)
    if result.get("answer"):
        with st.container(border=True):
            st.subheader("Answer")
            st.write(result["answer"])

    if selected_agent == "finance":
        calculations = result.get("calculation_results") or {}
        table = result.get("calculation_table") or []
        if calculations:
            st.subheader("Calculations")
            st.json(calculations)
        if table:
            st.dataframe(table, use_container_width=True, hide_index=True)
        missing = result.get("missing_inputs") or []
    elif selected_agent == "research":
        claims = result.get("claims") or []
        if claims:
            st.subheader("Research Claims")
            for claim in claims:
                st.markdown(f"- {claim.get('claim', '')}")
                if claim.get("source_ids"):
                    st.caption("Sources: " + ", ".join(str(item) for item in claim["source_ids"]))
        sources = result.get("sources_used") or []
        if sources:
            st.subheader("Sources")
            for source in sources:
                title = source.get("title") or source.get("source_id") or "Source"
                url = source.get("url")
                if url:
                    st.markdown(f"- [{html.escape(str(title))}]({url})")
                else:
                    st.markdown(f"- {html.escape(str(title))}")
                if source.get("supporting_excerpt"):
                    st.caption(source["supporting_excerpt"])
        missing = result.get("missing_information") or []
    else:
        before = result.get("before_scores") or {}
        after = result.get("after_scores") or {}
        if before or after:
            st.subheader("Scenario Comparison")
            rows = []
            for key in ("overall_risk_score", "feasibility_score", "success_probability"):
                rows.append({"Metric": key.replace("_", " ").title(), "Before": before.get(key), "After": after.get(key)})
            st.dataframe(rows, use_container_width=True, hide_index=True)
        if result.get("applied_modifications"):
            st.caption("Applied changes: " + ", ".join(f"{key} = {value}" for key, value in result["applied_modifications"].items()))
        report = result.get("modification_report") or []
        if report:
            st.subheader("Scenario changes")
            st.dataframe(report, use_container_width=True, hide_index=True)
        if result.get("changed_metrics"):
            st.caption("Changed metrics: " + ", ".join(result["changed_metrics"]))
        unavailable = result.get("score_unavailable_reasons") or {}
        if unavailable:
            for metric, reasons in unavailable.items():
                if reasons:
                    st.warning(f"{metric.title()} score unavailable: " + "; ".join(str(reason) for reason in reasons))
        for explanation in result.get("explanations") or []:
            st.markdown(f"- {explanation}")
        missing = result.get("missing_inputs") or []

    limitations = list(dict.fromkeys((payload.get("limitations") or []) + (result.get("limitations") or [])))
    if missing:
        st.warning("Missing information: " + ", ".join(str(item) for item in missing))
    if limitations:
        with st.expander("Limitations", expanded=status == "ungrounded"):
            for item in limitations:
                st.markdown(f"- {item}")


def _agent_error(error: HTTPError) -> str:
    return _detail(error)


def page_strategy():
    page_header(
        "Recommendations & Mitigations",
        "Generate and review V2-based strategic recommendations and risk responses for a project.",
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
    if generate or load_latest:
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

    st.divider()
    st.subheader("Project Roadmap")
    st.caption("Generate a practical roadmap from the project and latest available Assessment V2 context, or load the saved version.")
    roadmap_generate, roadmap_load = st.columns(2)
    create_roadmap = roadmap_generate.button("Generate roadmap", use_container_width=True)
    load_roadmap = roadmap_load.button("Load saved roadmap", use_container_width=True)
    if create_roadmap or load_roadmap:
        try:
            with st.spinner("Generating roadmap..." if create_roadmap else "Loading roadmap..."):
                roadmap_payload = call_api(
                    f"/projects/{int(project_id)}/roadmap",
                    "POST" if create_roadmap else "GET",
                    timeout=120 if create_roadmap else 15,
                )
            roadmap = roadmap_payload.get("roadmap") or {}
            if roadmap.get("summary"):
                st.write(roadmap["summary"])
            for index, phase in enumerate(roadmap.get("phases") or [], 1):
                with st.container(border=True):
                    st.markdown(f"**{index}. {phase.get('title', 'Roadmap step')}**")
                    if phase.get("goal"):
                        st.write(phase["goal"])
                    for action in phase.get("action_steps") or []:
                        st.markdown(f"- {action}")
                    if phase.get("deliverable"):
                        st.caption(f"Deliverable: {phase['deliverable']}")
                    if phase.get("completion_check"):
                        st.caption(f"Completion check: {phase['completion_check']}")
            for label, values in (("Assumptions", roadmap.get("assumptions")), ("Information needed", roadmap.get("missing_information"))):
                if values:
                    with st.expander(label):
                        for value in values:
                            st.markdown(f"- {value}")
        except HTTPError as error:
            if error.code == 404:
                st.info("No saved roadmap exists for this project yet. Generate one first.")
            elif error.code in (502, 504):
                st.error(f"Roadmap generation is temporarily unavailable: {_detail(error)}")
            else:
                st.error(f"Roadmap request failed ({error.code}): {_detail(error)}")
        except (TimeoutError, URLError):
            st.error("Could not reach the roadmap service. Try again later.")
        except json.JSONDecodeError:
            st.error("The backend returned an invalid roadmap response.")

    st.subheader("LangGraph Agent Workspace")
    st.caption("Choose the specialist for each question. The backend dispatches the selected agent directly.")
    agent_labels = {"Finance": "finance", "Research": "research", "What-If": "what_if"}
    agent_label = st.selectbox("Agent", list(agent_labels), key="agent_selection")
    selected_agent = agent_labels[agent_label]
    question = st.text_area(
        "Question",
        placeholder="Examples: Will our runway cover the target launch? · What if we add two engineers? · What regulations affect this market?",
        max_chars=4000,
        key="agent_question",
    )
    valid_question = 1 <= len(question.strip()) <= 4000
    if st.button("Ask agent", type="primary", disabled=not valid_question):
        try:
            with st.spinner("Running the agent workflow..."):
                response = call_api(
                    f"/milestone3/projects/{int(project_id)}/agent-question",
                    "POST",
                    {"agent": selected_agent, "question": question.strip()},
                    timeout=120,
                )
            _render_agent_response(response, selected_agent)
        except HTTPError as error:
            if error.code == 409:
                st.warning(f"Agent context is not ready: {_agent_error(error)}")
            elif error.code in (502, 504):
                st.error(f"The agent workflow could not complete: {_agent_error(error)}")
            else:
                st.error(f"Backend error {error.code}: {_agent_error(error)}")
        except TimeoutError:
            st.error("The agent request timed out. Try again with a narrower question.")
        except URLError:
            st.error("Could not reach the backend.")
        except json.JSONDecodeError:
            st.error("The backend returned an invalid agent response.")
