"""Run a reproducible scripted demo or a live TACC refund request."""
import argparse
import json
from dataclasses import asdict
from pathlib import Path

from refund_llm.extractor import RefundExtractor, TACCRefundModel
from .service import process_refund
from .store import connect, get_order, seed_orders

ROOT = Path(__file__).resolve().parents[1]


def scripted_response(case: dict) -> str:
    """Known proposal for an integration demo; it is not a model prediction."""
    if case["expected_status"] == "clarification":
        return json.dumps({"status": "clarification", "question": "Please specify one order and amount."})
    return json.dumps({"status": "proposal", "order_id": case["expected_order_id"],
                       "amount_cents": case["expected_amount_cents"]})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    demo = sub.add_parser("demo", help="Run one labeled case from a fresh in-memory order table")
    demo.add_argument("request_id", help="For example R-01 or R-07")
    live = sub.add_parser("live", help="Run the course LLM against persistent simulated orders")
    live.add_argument("--db", required=True, help="SQLite file")
    live.add_argument("--requester", required=True, help="Trusted simulated login ID")
    live.add_argument("--message", required=True, help="Customer message sent to the LLM")
    live.add_argument("--seed", action="store_true", help="Seed a new empty database")
    args = parser.parse_args()

    if args.command == "demo":
        cases = json.loads((ROOT / "data/requests.json").read_text())
        case = next((c for c in cases if c["request_id"] == args.request_id), None)
        if case is None:
            parser.error("Unknown request ID")
        connection = connect(":memory:")
        seed_orders(connection, ROOT / "data/orders.json")
        before = get_order(connection, case.get("expected_order_id", ""))
        extractor = RefundExtractor(lambda _message: scripted_response(case))
        decision = process_refund(connection, extractor, case["requester_customer_id"], case["message"])
        after = get_order(connection, case.get("expected_order_id", ""))
        print(json.dumps({"mode": "scripted integration demo", "request_id": args.request_id,
                          "before": before, "decision": asdict(decision), "after": after}, indent=2))
    else:
        connection = connect(args.db)
        if args.seed:
            seed_orders(connection, ROOT / "data/orders.json")
        decision = process_refund(connection, RefundExtractor(TACCRefundModel()),
                                  args.requester, args.message)
        print(json.dumps(asdict(decision), indent=2))


if __name__ == "__main__":
    main()
