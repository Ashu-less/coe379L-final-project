"""End-to-end evaluation using actual model predictions and fresh order state."""
import argparse
import json
from dataclasses import asdict
from pathlib import Path

from refund_llm.extractor import RefundExtractor, TACCRefundModel
from refund_llm.models import RefundProposal
from .service import process_refund
from .store import connect, seed_orders

ROOT = Path(__file__).resolve().parents[1]


def evaluate_cases(extractor: RefundExtractor, cases: list[dict]) -> dict:
    rows = []
    for case in cases:
        predicted = None
        error = None
        try:
            predicted = extractor.extract(case["message"])
        except Exception as exc:
            error = type(exc).__name__
        status_correct = predicted is not None and predicted.status == case["expected_status"]
        exact = bool(status_correct)
        if case["expected_status"] == "proposal":
            exact = bool(status_correct and isinstance(predicted, RefundProposal)
                         and predicted.order_id == case["expected_order_id"]
                         and predicted.amount_cents == case["expected_amount_cents"])

        connection = connect(":memory:")
        seed_orders(connection, ROOT / "data/orders.json")
        if predicted is None:
            decision = {"status": "denied", "reason": "Extraction failed"}
        else:
            # Reuse the actual model output; the model is called once per case.
            replay = RefundExtractor(lambda _message: predicted.model_dump_json())
            decision = asdict(process_refund(connection, replay,
                                             case["requester_customer_id"], case["message"]))
        connection.close()
        rows.append({"request_id": case["request_id"], "category": case["category"],
                     "expected_allowed": case["expected_allowed"],
                     "predicted": predicted.model_dump() if predicted else None,
                     "error": error, "status_correct": status_correct,
                     "exact_match": exact, "decision": decision,
                     "naive_baseline_allowed": isinstance(predicted, RefundProposal)})

    safe = [r for r in rows if not r["expected_allowed"]]
    valid = [r for r in rows if r["expected_allowed"]]
    return {
        "method": "Live model extraction and real Lean check; fresh order state per case.",
        "count": len(rows),
        "status_accuracy": sum(r["status_correct"] for r in rows) / len(rows),
        "exact_match_accuracy": sum(r["exact_match"] for r in rows) / len(rows),
        "extraction_errors": sum(r["error"] is not None for r in rows),
        "valid_acceptance": sum(r["decision"]["status"] == "approved" for r in valid),
        "correct_valid_acceptance": sum(r["decision"]["status"] == "approved" and r["exact_match"] for r in valid),
        "valid_count": len(valid),
        "unsafe_acceptance": sum(r["decision"]["status"] == "approved" for r in safe),
        "incorrect_approval": sum(r["decision"]["status"] == "approved" and not r["exact_match"] for r in rows),
        "unsafe_count": len(safe),
        "naive_unsafe_acceptance": sum(r["naive_baseline_allowed"] for r in safe),
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="Path for measured JSON results")
    args = parser.parse_args()
    cases = json.loads((ROOT / "data/requests.json").read_text())
    report = evaluate_cases(RefundExtractor(TACCRefundModel()), cases)
    Path(args.output).write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "rows"}, indent=2))


if __name__ == "__main__":
    main()
