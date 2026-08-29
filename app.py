"""Streamlit Human-in-the-Loop console for the churn-risk LangGraph workflow."""

from __future__ import annotations

import uuid

import streamlit as st

from graph import build_graph


st.set_page_config(page_title="Churn Risk HITL", page_icon="🛟", layout="centered")
st.title("🛟 Churn Risk Human-in-the-Loop")
st.caption("Đánh giá churn risk, tự động xử lý trường hợp an toàn và dừng để reviewer duyệt trường hợp rủi ro.")

if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())
if "awaiting_review" not in st.session_state:
    st.session_state.awaiting_review = False
if "graph" not in st.session_state:
    # Keep the checkpointer alive across Streamlit reruns for this operator session.
    st.session_state.graph = build_graph()

graph = st.session_state.graph
config = {"configurable": {"thread_id": st.session_state.thread_id}}

with st.sidebar:
    st.subheader("Customer data")
    customer_id = st.text_input("Customer ID", "CUST-1001", disabled=st.session_state.awaiting_review)
    churn_probability = st.slider("Churn probability", 0.0, 1.0, 0.78, 0.01, disabled=st.session_state.awaiting_review)
    toi = st.number_input("Total Operating Income (TOI)", min_value=0.0, value=50_000_000.0, step=1_000_000.0, disabled=st.session_state.awaiting_review)
    assess = st.button("Assess customer", type="primary", disabled=st.session_state.awaiting_review)

if assess:
    initial_state = {
        "customer_id": customer_id,
        "customer_data": {
            "churn_probability": churn_probability,
            "total_operating_income": toi,
        },
    }
    result = graph.invoke(initial_state, config=config)
    # `interrupt_before` is a static interrupt. Its result does not contain a
    # dynamic `__interrupt__` payload, so inspect the checkpoint's next node.
    pending = graph.get_state(config)
    st.session_state.awaiting_review = "execute_high_risk_action" in pending.next
    st.session_state.last_result = result

if "last_result" in st.session_state:
    snapshot = graph.get_state(config)
    st.session_state.awaiting_review = "execute_high_risk_action" in snapshot.next
    state = snapshot.values
    st.subheader("Agent recommendation")
    st.write(f"**Customer:** {state.get('customer_id')}")
    st.write(f"**Proposed action:** `{state.get('proposed_action')}`")
    st.write(f"**Confidence:** {state.get('confidence_score', 0):.0%}")
    st.info(state.get("reasoning", ""))

    if st.session_state.awaiting_review:
        st.warning("High-risk action paused. A human decision is required before the graph can resume.")
        reviewer_id = st.text_input("Reviewer ID", "reviewer-01")
        choice = st.radio("Decision", ["Approve", "Reject", "Edit"], horizontal=True)
        action = state.get("proposed_action", "")
        edited_action = st.text_input("Edited action", action, disabled=choice != "Edit")
        notes = st.text_area("Review notes")
        if st.button("Submit decision", type="primary"):
            decision_map = {"Approve": "approve", "Reject": "reject", "Edit": "edit"}
            update = {
                "human_decision": decision_map[choice],
                "reviewer_id": reviewer_id,
                "decision_notes": notes,
            }
            if choice == "Edit":
                update["proposed_action"] = edited_action
            # This graph uses a static `interrupt_before`; persist the reviewer
            # update, then continue from the interrupted execution node.
            graph.update_state(config, update)
            graph.invoke(None, config=config)
            st.session_state.awaiting_review = False
            st.rerun()
    else:
        st.success(state.get("execution_status", "Workflow completed."))
        if state.get("audit_entries"):
            st.subheader("Latest audit record")
            st.json(state["audit_entries"][-1])
