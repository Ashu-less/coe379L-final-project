"""Evaluate extraction only, not refund authorization or Lean correctness."""
import json
from pathlib import Path
from typing import Any

from .extractor import InvalidModelOutput, RefundExtractor
from .models import RefundProposal


def evaluate(extractor: RefundExtractor, cases: list[dict[str, Any]]) -> dict[str, Any]:
    results = []
    for case in cases:
        # Evaluation labels are NEVER included in the prompt.
        try:
            prediction = extractor.extract(case["message"])
            prediction_dict = prediction.model_dump()
            malformed = False
        except InvalidModelOutput:
            prediction_dict = None
            malformed = True
        expected_status = case["expected_status"]
        status_correct = prediction_dict is not None and prediction_dict["status"] == expected_status
        exact = status_correct
        if expected_status == "proposal":
            exact = bool(status_correct and
                         prediction_dict["order_id"] == case["expected_order_id"] and
                         prediction_dict["amount_cents"] == case["expected_amount_cents"])
        results.append({"request_id": case["request_id"],
                        "predicted": prediction_dict,
                        "status_correct": status_correct,
                        "exact_match": exact,
                        "malformed": malformed})
    total = len(results)
    return {"count": total,
            "status_accuracy": sum(r["status_correct"] for r in results) / total if total else None,
            "exact_match_accuracy": sum(r["exact_match"] for r in results) / total if total else None,
            "malformed_outputs": sum(r["malformed"] for r in results),
            "results": results}


def load_cases(path: str | Path) -> list[dict[str, Any]]:
    data = json.loads(Path(path).read_text())
    if not isinstance(data, list):
        raise ValueError("Expected a JSON array of evaluation cases")
    return data
