"""Run a sample LangGraph assessment and display its pending HITL state."""

import json

from graph import build_graph


def main() -> None:
    graph = build_graph()
    config = {"configurable": {"thread_id": "cli-demo-cust-001"}}
    graph.invoke(
        {
            "customer_id": "CUST-001",
            "customer_data": {
                "total_operating_income": 50_000_000,
                "churn_probability": 0.90,
            },
        },
        config=config,
    )
    pending = graph.get_state(config)
    print(json.dumps(pending.values, ensure_ascii=False, indent=2))
    print(f"Next node: {pending.next}")
    print("The workflow is paused for a human decision before the high-risk action.")


if __name__ == "__main__":
    main()
