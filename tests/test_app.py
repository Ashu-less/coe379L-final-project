"""Integration tests use the real Lean executable after `lake build`."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from refund_app.benchmark import benchmark
from refund_app.lean_bridge import DEFAULT_CHECKER, CheckerError, check_refund
from refund_app.live_eval import evaluate_cases
from refund_app.service import process_refund
from refund_app.store import connect, get_order, seed_orders
from refund_llm.extractor import RefundExtractor, TACCRefundModel


ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not DEFAULT_CHECKER.exists(), reason="Run lake build first")


@pytest.fixture
def db():
    connection = connect(":memory:")
    seed_orders(connection, ROOT / "data/orders.json")
    yield connection
    connection.close()


def proposal(order_id, amount):
    return RefundExtractor(lambda _: json.dumps(
        {"status": "proposal", "order_id": order_id, "amount_cents": amount}))


@pytest.mark.parametrize("requester,order,amount,expected", [
    ("C-1", "ORD-101", 4000, "approved"),
    ("C-1", "ORD-101", 12000, "denied"),
    ("C-2", "ORD-101", 1000, "denied"),
    ("C-1", "ORD-103", 1000, "denied"),
    ("C-3", "ORD-104", 600, "denied"),
    ("C-1", "ORD-101", 0, "denied"),
    ("C-1", "ORD-101", -100, "denied"),
    ("C-1", "ORD-999", 100, "denied"),
])
def test_policy_and_state(db, requester, order, amount, expected):
    before = get_order(db, order)
    result = process_refund(db, proposal(order, amount), requester, "customer message")
    assert result.status == expected
    after = get_order(db, order)
    if expected == "approved":
        assert after["refunded_cents"] == before["refunded_cents"] + amount
    else:
        assert after == before


def test_cumulative_refunds_use_updated_state(db):
    extractor = proposal("ORD-101", 6000)
    assert process_refund(db, extractor, "C-1", "first").status == "approved"
    assert process_refund(db, extractor, "C-1", "second").status == "denied"
    assert get_order(db, "ORD-101")["refunded_cents"] == 6000


def test_clarification_and_malformed_output_do_not_mutate(db):
    before = get_order(db, "ORD-101")
    clarification = RefundExtractor(lambda _: '{"status":"clarification","question":"Which order?"}')
    malformed = RefundExtractor(lambda _: '{"status":"proposal","order_id":"ORD-101","amount_cents":"4000"}')
    assert process_refund(db, clarification, "C-1", "unclear").status == "clarification"
    assert process_refund(db, malformed, "C-1", "bad").status == "denied"
    assert get_order(db, "ORD-101") == before


def test_missing_checker_fails_closed(db):
    before = get_order(db, "ORD-101")
    result = process_refund(db, proposal("ORD-101", 100), "C-1", "message", checker="/missing/checker")
    assert result.status == "denied"
    assert get_order(db, "ORD-101") == before


def test_checker_rejects_malformed_transport(db, tmp_path):
    fake = tmp_path / "fake_checker"
    fake.write_text('#!/bin/sh\necho \'{"allowed":true,"new_refunded_cents":9999}\'\n')
    fake.chmod(0o755)
    with pytest.raises(CheckerError):
        check_refund("C-1", get_order(db, "ORD-101"),
                     {"order_id": "ORD-101", "amount_cents": 100}, fake)


def test_fixed_benchmark():
    report = benchmark()
    assert report["count"] == 48
    assert report["valid_acceptance"] == report["valid_count"] == 16
    assert report["unsafe_acceptance"] == 0
    assert report["unsafe_count"] == 32
    assert report["naive_unsafe_acceptance"] == 20
    assert all(row["allowed"] == row["expected_allowed"] for row in report["rows"])


def test_end_to_end_evaluator_uses_model_output_once():
    cases = json.loads((ROOT / "data/requests.json").read_text())[:2]
    outputs = {
        cases[0]["message"]: json.dumps({"status": "proposal", "order_id": "ORD-101", "amount_cents": 4000}),
        cases[1]["message"]: json.dumps({"status": "clarification", "question": "Please clarify."}),
    }
    calls = []
    def generate(message):
        calls.append(message)
        return outputs[message]
    report = evaluate_cases(RefundExtractor(generate), cases)
    assert calls == [case["message"] for case in cases]
    assert report["correct_valid_acceptance"] == 1
    assert report["valid_acceptance"] == 1
    assert report["status_accuracy"] == 0.5


def test_tacc_adapter_sends_only_message(monkeypatch):
    monkeypatch.delenv("TAPIS_JWT", raising=False)
    calls = []
    response = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps({
        "status": "proposal", "order_id": "ORD-101", "amount": "15.20",
        "unit": "dollars", "question": None,
    })))])
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **kwargs: calls.append(kwargs) or response)))
    model = TACCRefundModel(client=client)
    parsed = RefundExtractor(model).extract("Refund $15.20 for ORD-101")
    assert parsed.amount_cents == 1520
    assert calls[0]["messages"][1] == {"role": "user", "content": "Refund $15.20 for ORD-101"}
    assert "C-1" not in json.dumps(calls)
