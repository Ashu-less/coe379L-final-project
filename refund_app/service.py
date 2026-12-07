"""Extract a proposal, verify it, then atomically persist the approved state."""
import sqlite3
from dataclasses import dataclass

from refund_llm.extractor import RefundExtractor
from refund_llm.models import Clarification
from .lean_bridge import CheckerError, check_refund
from .store import get_order


@dataclass(frozen=True)
class Decision:
    status: str
    reason: str
    order_id: str | None = None
    amount_cents: int | None = None
    new_refunded_cents: int | None = None


def process_refund(connection: sqlite3.Connection, extractor: RefundExtractor,
                   requester_customer_id: str, message: str, checker=None) -> Decision:
    """The LLM receives only message; requester and order data remain trusted."""
    if not requester_customer_id or not isinstance(requester_customer_id, str):
        return Decision("denied", "Missing trusted requester identity")
    try:
        extraction = extractor.extract(message)
    except Exception as exc:
        # API/network failures and malformed model output must never reach a state update.
        return Decision("denied", f"Extraction failed: {type(exc).__name__}")
    if isinstance(extraction, Clarification):
        return Decision("clarification", extraction.question)

    connection.execute("BEGIN IMMEDIATE")
    try:
        order = get_order(connection, extraction.order_id)
        if order is None:
            connection.rollback()
            return Decision("denied", "Unknown order", extraction.order_id, extraction.amount_cents)
        kwargs = {"checker": checker} if checker is not None else {}
        new_amount = check_refund(
            requester_customer_id, order,
            {"order_id": extraction.order_id, "amount_cents": extraction.amount_cents},
            **kwargs,
        )
        if new_amount is None:
            connection.rollback()
            return Decision("denied", "Lean rejected the proposal", extraction.order_id, extraction.amount_cents)
        connection.execute("UPDATE orders SET refunded_cents = ? WHERE order_id = ?",
                           (new_amount, extraction.order_id))
        connection.commit()
        return Decision("approved", "Lean approved the state transition",
                        extraction.order_id, extraction.amount_cents, new_amount)
    except (CheckerError, sqlite3.Error) as exc:
        connection.rollback()
        return Decision("denied", f"Verification failed: {type(exc).__name__}",
                        extraction.order_id, extraction.amount_cents)
    except Exception:
        connection.rollback()
        raise
