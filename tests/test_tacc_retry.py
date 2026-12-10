"""Tests for the bounded retry experiment; no live model calls."""
import json
from types import SimpleNamespace

import pytest

from refund_llm.extractor import InvalidModelOutput, RefundExtractor, TACCRefundModel


def mock_client(outputs):
    outputs = iter(outputs)
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(
            message=SimpleNamespace(content=next(outputs)))])

    return SimpleNamespace(chat=SimpleNamespace(
        completions=SimpleNamespace(create=create))), calls


def test_retry_recovers_valid_proposal():
    raw = json.dumps({"status": "proposal", "order_id": "ORD-900",
                      "amount": "0.03", "unit": "dollars", "question": None})
    client, calls = mock_client(["not JSON", raw])
    result = RefundExtractor(TACCRefundModel(client=client)).extract(
        "Refund $0.03 for ORD-900")
    assert result.order_id == "ORD-900"
    assert result.amount_cents == 3
    assert len(calls) == 2
    assert calls[0]["messages"][1] == calls[1]["messages"][1]
    assert calls[0]["messages"][0] != calls[1]["messages"][0]


def test_clarification_with_order_id_does_not_retry():
    raw = json.dumps({"status": "clarification", "order_id": "ORD-900",
                      "amount": None, "unit": None, "question": "What amount?"})
    client, calls = mock_client([raw])
    result = RefundExtractor(TACCRefundModel(client=client)).extract("Refund ORD-900")
    assert result.status == "clarification"
    assert result.question == "What amount?"
    assert result.model_dump() == {"status": "clarification", "question": "What amount?"}
    assert len(calls) == 1


def test_retry_recovers_clarification_with_amount():
    bad = json.dumps({"status": "clarification", "order_id": "ORD-900",
                      "amount": "5", "unit": "dollars", "question": "What amount?"})
    good = json.dumps({"status": "clarification", "order_id": None,
                       "amount": None, "unit": None, "question": "What amount?"})
    client, calls = mock_client([bad, good])
    result = RefundExtractor(TACCRefundModel(client=client)).extract("Refund ORD-900")
    assert result.status == "clarification"
    assert result.question == "What amount?"
    assert len(calls) == 2


def test_retry_exhaustion_still_rejects_malformed_output():
    client, calls = mock_client(["not JSON", "still not JSON"])
    with pytest.raises(InvalidModelOutput):
        RefundExtractor(TACCRefundModel(client=client)).extract("Refund ORD-900")
    assert len(calls) == 2


def test_valid_first_response_does_not_retry():
    raw = json.dumps({"status": "proposal", "order_id": "ORD-900",
                      "amount": "250", "unit": "cents", "question": None})
    client, calls = mock_client([raw])
    result = RefundExtractor(TACCRefundModel(client=client)).extract(
        "Refund 250 cents for ORD-900")
    assert result.amount_cents == 250
    assert len(calls) == 1
