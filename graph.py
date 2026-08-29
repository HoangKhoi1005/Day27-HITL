"""LangGraph workflow for customer churn-risk actions with human review."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from models import AuditEntry


AUDIT_LOG_PATH = Path(__file__).parent / "audit_log.json"


class GraphState(TypedDict, total=False):
    customer_id: str
    customer_data: dict[str, Any]
    proposed_action: str
    confidence_score: float
    reasoning: str
    human_decision: Literal["approve", "reject", "edit"] | None
    reviewer_id: str
    decision_notes: str
    audit_entries: list[dict[str, Any]]
    execution_status: str
    route_reason: str


def evaluate_customer(state: GraphState) -> GraphState:
    """Mock an agent reasoning over Total Operating Income and churn probability."""
    data = state.get("customer_data", {})
    churn_probability = float(data.get("churn_probability", 0.0))
    toi = float(data.get("total_operating_income", 0.0))

    if churn_probability >= 0.70:
        # This action is high-risk even when the agent is very confident.
        action, confidence = "increase_credit_limit", 0.96
        reasoning = (
            f"Customer TOI is {toi:,.0f} and churn probability is {churn_probability:.0%}. "
            "Retention may benefit from a higher credit limit; this requires human approval."
        )
    else:
        action = "send_email"
        confidence = 0.92 if churn_probability < 0.45 else 0.82
        reasoning = (
            f"Customer TOI is {toi:,.0f} and churn probability is {churn_probability:.0%}. "
            "A retention email is the least-invasive proposed action."
        )

    return {
        "proposed_action": action,
        "confidence_score": confidence,
        "reasoning": reasoning,
        "human_decision": None,
        "execution_status": "pending",
    }


def route_action(state: GraphState) -> Literal["execute_low_risk_action", "execute_high_risk_action"]:
    """Apply the hard policy override before considering confidence."""
    action = state.get("proposed_action", "")
    # Edited actions may carry an amount suffix, e.g. increase_credit_limit_20m.
    if action.startswith("increase_credit_limit"):
        return "execute_high_risk_action"  # Never bypass this policy, even at 0.99 confidence.
    if state.get("confidence_score", 0.0) >= 0.85:
        return "execute_low_risk_action"
    return "execute_high_risk_action"


def execute_low_risk_action(state: GraphState) -> GraphState:
    return {
        "execution_status": f"auto-executed: {state['proposed_action']}",
        "route_reason": "Auto-execute: high confidence and low risk",
    }


def execute_high_risk_action(state: GraphState) -> GraphState:
    decision = state.get("human_decision")
    if decision == "reject":
        status = "not executed: rejected by reviewer"
    elif decision in {"approve", "edit"}:
        status = f"executed after human review: {state['proposed_action']}"
    else:
        status = "not executed: missing human decision"
    return {"execution_status": status, "route_reason": "Escalated for human review"}


def write_audit_log(state: GraphState) -> GraphState:
    """Append a final outcome to the project-level JSON audit trail."""
    entry = AuditEntry(
        agent_id="churn-risk-agent",
        action=state.get("proposed_action", "unknown"),
        confidence=state.get("confidence_score", 0.0),
        reviewer_id=state.get("reviewer_id") or "system",
        decision=state.get("human_decision") or "auto-approved",
    )
    record = entry.model_dump(mode="json")
    try:
        history = json.loads(AUDIT_LOG_PATH.read_text(encoding="utf-8")) if AUDIT_LOG_PATH.exists() else []
        if not isinstance(history, list):
            history = []
    except json.JSONDecodeError:
        history = []
    history.append(record)
    AUDIT_LOG_PATH.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"audit_entries": [*state.get("audit_entries", []), record]}


def build_graph():
    workflow = StateGraph(GraphState)
    workflow.add_node("evaluate_customer", evaluate_customer)
    workflow.add_node("execute_low_risk_action", execute_low_risk_action)
    workflow.add_node("execute_high_risk_action", execute_high_risk_action)
    workflow.add_node("write_audit_log", write_audit_log)
    workflow.add_edge(START, "evaluate_customer")
    workflow.add_conditional_edges(
        "evaluate_customer", route_action,
        {"execute_low_risk_action": "execute_low_risk_action", "execute_high_risk_action": "execute_high_risk_action"},
    )
    workflow.add_edge("execute_low_risk_action", "write_audit_log")
    workflow.add_edge("execute_high_risk_action", "write_audit_log")
    workflow.add_edge("write_audit_log", END)
    return workflow.compile(checkpointer=MemorySaver(), interrupt_before=["execute_high_risk_action"])


graph = build_graph()
