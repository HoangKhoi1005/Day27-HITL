"""Self-checks for the Lab 27 HITL workflow.

Run with: python -m unittest -v test_workflow.py
"""

import json
import tempfile
import unittest
from pathlib import Path

import graph as workflow


class HitlWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.previous_audit_path = workflow.AUDIT_LOG_PATH
        workflow.AUDIT_LOG_PATH = Path(self.temp_dir.name) / "audit_log.json"
        self.graph = workflow.build_graph()

    def tearDown(self):
        workflow.AUDIT_LOG_PATH = self.previous_audit_path
        self.temp_dir.cleanup()

    @staticmethod
    def config(thread_id: str):
        return {"configurable": {"thread_id": thread_id}}

    def invoke_high_risk(self, thread_id: str = "high-risk"):
        config = self.config(thread_id)
        result = self.graph.invoke(
            {
                "customer_id": "CUST-001",
                "customer_data": {
                    "total_operating_income": 50_000_000,
                    "churn_probability": 0.90,
                },
            },
            config=config,
        )
        return config, result

    def test_agent_output_and_interrupt_preserves_required_state(self):
        config, result = self.invoke_high_risk()
        pending = self.graph.get_state(config)
        state = pending.values

        self.assertEqual(result["proposed_action"], "increase_credit_limit")
        self.assertTrue(0.0 <= result["confidence_score"] <= 1.0)
        self.assertTrue(result["reasoning"])
        for key in ("customer_id", "proposed_action", "confidence_score", "reasoning", "human_decision"):
            self.assertIn(key, state)
        self.assertEqual(pending.next, ("execute_high_risk_action",))
        self.assertEqual(state["execution_status"], "pending")

    def test_hard_rule_overrides_high_confidence(self):
        route = workflow.route_action(
            {"proposed_action": "increase_credit_limit", "confidence_score": 0.99}
        )
        self.assertEqual(route, "execute_high_risk_action")

    def test_low_risk_high_confidence_auto_executes(self):
        config = self.config("auto-execute")
        result = self.graph.invoke(
            {
                "customer_id": "CUST-002",
                "customer_data": {"total_operating_income": 10_000_000, "churn_probability": 0.20},
            },
            config=config,
        )
        self.assertEqual(result["proposed_action"], "send_email")
        self.assertGreaterEqual(result["confidence_score"], 0.85)
        self.assertTrue(result["execution_status"].startswith("auto-executed"))

    def test_low_confidence_action_escalates(self):
        config = self.config("escalation")
        result = self.graph.invoke(
            {
                "customer_id": "CUST-003",
                "customer_data": {"total_operating_income": 10_000_000, "churn_probability": 0.50},
            },
            config=config,
        )
        self.assertEqual(result["proposed_action"], "send_email")
        self.assertLess(result["confidence_score"], 0.85)
        self.assertEqual(self.graph.get_state(config).next, ("execute_high_risk_action",))

    def test_approve_reject_and_edit_append_audit_entries(self):
        for index, decision in enumerate(("approve", "reject", "edit")):
            config, _ = self.invoke_high_risk(f"decision-{decision}")
            update = {"human_decision": decision, "reviewer_id": "operator_01"}
            if decision == "edit":
                update["proposed_action"] = "increase_credit_limit_20m"
            result = self.graph.update_state(config, update)
            self.assertIsNotNone(result)
            final_state = self.graph.invoke(None, config=config)
            self.assertEqual(final_state["human_decision"], decision)
            if decision == "reject":
                self.assertIn("not executed", final_state["execution_status"])
            else:
                self.assertIn("executed after human review", final_state["execution_status"])

        audit_entries = json.loads(workflow.AUDIT_LOG_PATH.read_text(encoding="utf-8"))
        self.assertEqual([entry["decision"] for entry in audit_entries], ["approve", "reject", "edit"])
        for entry in audit_entries:
            self.assertTrue({"timestamp", "agent_id", "action", "confidence", "reviewer_id", "decision"} <= entry.keys())


if __name__ == "__main__":
    unittest.main()
