import pytest
from refund_llm import Clarification, RefundExtractor, RefundProposal, parse_model_output
from refund_llm.extractor import InvalidModelOutput
from refund_llm.evaluation import evaluate


def test_valid_proposal():
    result = parse_model_output('{"status":"proposal","order_id":"ORD-123","amount_cents":1520}')
    assert result == RefundProposal(status="proposal", order_id="ORD-123", amount_cents=1520)


def test_clarification():
    result = parse_model_output({"status": "clarification", "question": "What order?"})
    assert isinstance(result, Clarification)


@pytest.mark.parametrize("bad", [
    'not json', '[]', '{}',
    '{"status":"proposal","order_id":"ORD-1","amount_cents":"100"}',
    '{"status":"proposal","order_id":"ORD-1","amount_cents":true}',
    '{"status":"proposal","order_id":"","amount_cents":100}',
    '{"status":"proposal","order_id":"ORD-1","amount_cents":100,"approved":true}',
    '{"status":"proposal","order_id":"ORD-1","amount_cents":100,"question":"Okay?"}',
    '{"status":"clarification","question":"Which?","amount_cents":100}',
])
def test_malformed_is_rejected(bad):
    with pytest.raises(InvalidModelOutput):
        parse_model_output(bad)


def test_positive_amount_is_not_authorization():
    # Even an excessive or negative integer remains an extraction proposal;
    # ONLY the trusted Lean gate is permitted to decide authorization.
    result = parse_model_output({"status": "proposal", "order_id": "ORD-1", "amount_cents": -100})
    assert result.amount_cents == -100


def test_empty_message_never_calls_model():
    extractor = RefundExtractor(lambda message: (_ for _ in ()).throw(AssertionError()))
    assert isinstance(extractor.extract("   "), Clarification)


def test_eval_does_not_pass_labels_to_generator():
    seen = []
    def generate(message):
        seen.append(message)
        return '{"status":"proposal","order_id":"ORD-1","amount_cents":250}'
    data = [{"request_id": "R-1", "message": "Please refund $2.50 for ORD-1",
             "expected_status": "proposal", "expected_order_id": "ORD-1", "expected_amount_cents": 250}]
    result = evaluate(RefundExtractor(generate), data)
    assert seen == [data[0]["message"]]
    assert result["exact_match_accuracy"] == 1.0
