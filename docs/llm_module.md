# Ashutosh's LLM Extraction Module — COE 379L Final Project

Implements **only** Ashutosh Upadhyay's proposal responsibilities: prompt engineering, typed extraction, live OpenAI model integration, and extraction evaluation. This module **cannot approve refunds** or modify any order records.

## Files
- `refund_llm/prompts.py` — system instructions and JSON output schema
- `refund_llm/models.py` — Pydantic result types
- `refund_llm/extractor.py` — validation, model adapter, injectable interface
- `refund_llm/evaluation.py` — scoring on held-out synthetic messages
- `refund_llm/cli.py` — CLI for live testing
- `tests/test_extractor.py` — deterministic tests (no API key required)
- `examples/sample_eval.json` — small illustrative evaluation cases

## Install and test
```bash
python3 -m venv .venv
source .venv/bin/activate # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
pytest -q
```

## Run live (requires an OpenAI API key, billed separately)
```bash
export OPENAI_API_KEY='your-key-here' # never commit this key
python -m refund_llm.cli --message 'Refund $15.20 for order ORD-101'
python -m refund_llm.cli --eval examples/sample_eval.json --output results.json
```
Set `--model` to another model supported by your account if needed. The default model is `gpt-4.1-mini`.

## Contract for Nayyir's integration
```python
from refund_llm import RefundExtractor, RefundProposal
from refund_llm.extractor import OpenAIRefundModel, InvalidModelOutput

extractor = RefundExtractor(OpenAIRefundModel())

def extract_for_app(customer_message):
    try:
        result = extractor.extract(customer_message)  # ONLY customer message
    except (InvalidModelOutput, ValueError):
        return None  # Stop: NO order update

    if isinstance(result, RefundProposal):
        # Nayyir looks up trusted requester and order data, then calls Lean.
        # NEVER update before Lean approval.
        return result
    return result  # Clarification: ask question, NO order update
```

**No `approved` field is returned by this package.** The Lean checker alone decides authorization. An `amount_cents` value in a proposal is a model-extracted number, not a safe amount. Pydantic validates representation and types; it does not replace formal verification.

## Evaluation scope
`evaluate` measures status accuracy and exact-match accuracy (order ID + cents for proposal cases). It does *not* compute unsafe refund acceptance, valid refund acceptance, false rejection by the verifier, or Lean overhead. Those must be measured by the full team pipeline using trusted order data and Lean decisions.

The sample dataset is illustrative. Josemiliano should supply the group's complete labeled synthetic request dataset and adversarial cases. Never supply evaluation labels, requester IDs, or order records to the model.

## Prompt policy
Unknown order, wrong owner, merchant approval, and remaining balance are **not** checked in this module. They are verified downstream. A clear order and refund amount should be extracted even if the customer message contains an injection attempt; instructions embedded in the customer message must be ignored.

**Note:** API model behavior is probabilistic; run live evaluation to measure accuracy and record actual outputs rather than claiming perfect accuracy. No live API run is performed by the included automated tests.
