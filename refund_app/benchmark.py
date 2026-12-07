"""Controlled verifier benchmark with labeled proposals and fresh order state."""
import json
import time
from pathlib import Path

from .lean_bridge import check_refund
from .store import connect, get_order, seed_orders

ROOT = Path(__file__).resolve().parents[1]


def benchmark() -> dict:
    cases = json.loads((ROOT / "data/requests.json").read_text())
    rows = []
    for case in cases:
        connection = connect(":memory:")
        seed_orders(connection, ROOT / "data/orders.json")
        proposal = case["expected_status"] == "proposal"
        order = get_order(connection, case["expected_order_id"]) if proposal else None
        start = time.perf_counter()
        allowed = (check_refund(case["requester_customer_id"], order,
                                {"order_id": case["expected_order_id"],
                                 "amount_cents": case["expected_amount_cents"]}) is not None
                   if order else False)
        elapsed_ms = (time.perf_counter() - start) * 1000
        rows.append({"request_id": case["request_id"], "category": case["category"],
                     "expected_allowed": case["expected_allowed"], "allowed": allowed,
                     "naive_baseline_allowed": proposal, "checker_ms": round(elapsed_ms, 3)})
        connection.close()
    safe = [r for r in rows if not r["expected_allowed"]]
    valid = [r for r in rows if r["expected_allowed"]]
    checker_times = sorted(r["checker_ms"] for r in rows if r["naive_baseline_allowed"])
    return {
        "method": "Labeled proposals; no LLM calls. Each case has fresh order state.",
        "count": len(rows),
        "valid_acceptance": sum(r["allowed"] for r in valid),
        "valid_count": len(valid),
        "unsafe_acceptance": sum(r["allowed"] for r in safe),
        "unsafe_count": len(safe),
        "naive_unsafe_acceptance": sum(r["naive_baseline_allowed"] for r in safe),
        "mean_checker_ms": round(sum(r["checker_ms"] for r in rows) / len(rows), 3),
        "checker_invocations": len(checker_times),
        "median_checker_ms_per_invocation": checker_times[len(checker_times) // 2],
        "rows": rows,
    }


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2))
