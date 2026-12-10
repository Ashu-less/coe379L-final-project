# Verified AI Refund Checker

COE 379L Group 6 final project. The application extracts refund requests from customer messages, checks them against a refund policy in Lean 4, and updates simulated orders in SQLite. The LLM cannot approve refunds or access the order database.

## Setup

Requires Python 3.11+ and Lean 4.36.0 (install Lean with [elan](https://lean-lang.org/lean4/doc/setup.html)). Run from the repository root:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
lake build
python -m pytest -q
```

`lake build` creates `.lake/build/bin/refund_checker`. Build it before running the tests; integration tests skip when the checker is missing. The final local test run passed 34 tests.

## Demo

No API token is needed for the scripted examples. These use labeled proposals rather than live model predictions.

```sh
python -m refund_app.cli demo R-01  # valid refund
python -m refund_app.cli demo R-07  # exceeds remaining balance
python -m refund_app.cli demo R-11  # wrong owner
python -m refund_app.cli demo R-15  # merchant approval missing
python -m refund_app.cli demo R-18  # clarification
python -m refund_app.benchmark
```

## Live model

Get a current TACC JWT from the course service and set `TAPIS_JWT` in your terminal. The default model is Llama 4 Maverick. Do not commit credentials.

```sh
export TAPIS_JWT='your-current-token'
python -m refund_app.cli live --db demo.sqlite --seed --requester C-1 \
  --message 'Please refund $40 for order ORD-101.'
python -m refund_app.cli live --db demo.sqlite --requester C-1 \
  --message 'Please refund $70 for order ORD-101.'
```

Use `--seed` only for a new empty database. The requester argument simulates an authenticated user; it is not extracted from the message. The optional OpenAI extraction adapter is available through `refund_llm.cli --provider openai` with `OPENAI_API_KEY` set. `TACC_LLM_BASE_URL` and `TACC_LLM_MODEL` override the TACC defaults.

## Implementation

The extractor returns either a `RefundProposal` or a `Clarification`. Python normalizes currency amounts to integer cents and Pydantic validates the internal types. The TACC adapter retries invalid model responses once. A clarification may retain an order ID in the raw response; normalization discards that ID and still rejects a clarification containing an amount or currency unit.

For proposals, the application loads the order and uses the separately supplied requester identity. The Lean transition requires a matching order ID, correct owner, merchant approval, a positive refund amount, and a cumulative refund total no greater than the original purchase. The SQLite read and update occur within a `BEGIN IMMEDIATE` transaction. Only the accepted next balance is committed.

`lean/RefundChecker.lean` proves that acceptance is equivalent to the policy, rejection is equivalent to invalidity, and accepted transitions establish authorization and preserve the financial invariant. The proofs concern the modeled transition on trusted inputs, not the LLM or the complete Python/SQLite runtime.

## Evaluation

The dataset contains 7 fictional orders and 48 requests, of which 16 are valid and 32 are unsafe or ambiguous. Each evaluation case starts with fresh order state.

| Metric | Controlled benchmark | Final live run |
| --- | ---: | ---: |
| Valid refunds approved | 16/16 | 16/16 |
| Unsafe or ambiguous cases approved | 0/32 | 0/32 |
| Naive baseline approvals on those 32 cases | 20/32 | 20/32 |
| Exact extraction | Not measured | 48/48 |
| Extraction errors | Not measured | 0 |

Extraction-only accuracy improved from 35/48 to 43/48 after prompt and retry changes, then to 48/48 after fixing clarification normalization. These results are from the same tuning dataset, not unseen requests. The [evaluation notes](docs/results.md) explain the experiments and link to the saved outputs.

To reproduce the evaluations without overwriting the saved runs:

```sh
python -m refund_app.benchmark > results/benchmark_rerun.json
python -m refund_llm.cli --eval data/requests.json --output results/extraction_rerun.json
python -m refund_app.live_eval --output results/live_rerun.json
```

## Limitations

This is a simulation, not a payment system. The policy prevents refunds exceeding the purchase amount but does not catch every duplicate request while balance remains. A well-formed but incorrectly extracted proposal can still satisfy the policy. Authentication, real payment execution, and held-out evaluation are outside the current implementation.

See [data](data/README.md), [LLM module](docs/llm_module.md), [AI assistance](docs/AI_USE.md), and the course's [final project instructions](https://coe-379l-fa26.readthedocs.io/en/latest/assignments/final.html).
