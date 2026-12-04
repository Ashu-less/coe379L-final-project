"""Fail-closed JSON boundary to the compiled Lean checker."""
import json
import subprocess
from pathlib import Path


class CheckerError(RuntimeError):
    pass


DEFAULT_CHECKER = Path(__file__).resolve().parents[1] / ".lake/build/bin/refund_checker"


def check_refund(requester_customer_id: str, order: dict, proposal: dict,
                 checker: str | Path = DEFAULT_CHECKER) -> int | None:
    payload = {
        "requesterCustomerId": requester_customer_id,
        "order": {
            "orderId": order["order_id"],
            "ownerCustomerId": order["owner_customer_id"],
            "purchaseCents": order["purchase_cents"],
            "refundedCents": order["refunded_cents"],
            "merchantApproved": order["merchant_approved"],
        },
        "proposal": {"orderId": proposal["order_id"], "amountCents": proposal["amount_cents"]},
    }
    try:
        result = subprocess.run(
            [str(checker)], input=json.dumps(payload) + "\n", text=True,
            capture_output=True, timeout=2, check=True,
        )
        output = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise CheckerError("Lean checker unavailable or returned invalid output") from exc
    if output == {"allowed": False}:
        return None
    if (not isinstance(output, dict) or set(output) != {"allowed", "new_refunded_cents"}
            or output["allowed"] is not True
            or type(output["new_refunded_cents"]) is not int):
        raise CheckerError("Lean checker returned an unexpected decision")
    next_amount = output["new_refunded_cents"]
    # Check the transport result before persisting; this is an integration check,
    # while the refund policy itself lives in the proved Lean transition.
    if next_amount != order["refunded_cents"] + proposal["amount_cents"]:
        raise CheckerError("Lean checker returned an inconsistent next state")
    return next_amount
