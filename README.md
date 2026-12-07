# Verified AI Refund Checker

COE 379L Group 6 final project. A language model extracts an order ID and refund amount from a simulated customer message. It cannot approve a refund. A Lean 4 checker applies the refund policy to trusted order data, and the Python application stores a new balance only when Lean accepts the transition.

## Setup

Requires Python 3.11+ and Lean 4.36.0 through [elan](https://lean-lang.org/lean4/doc/setup.html). From the repository root:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
lake build
python -m pytest -q
```

`lake build` compiles `.lake/build/bin/refund_checker`. The integration tests skip if it has not been built, so build first.

## Demo without an API credential

These examples use labeled proposals to exercise the real database and Lean checker. They do not measure LLM extraction accuracy.

```sh
python -m refund_app.cli demo R-01  # allowed; order balance changes
python -m refund_app.cli demo R-07  # excessive; balance stays unchanged
python -m refund_app.cli demo R-11  # wrong owner
python -m refund_app.cli demo R-15  # merchant did not approve
python -m refund_app.cli demo R-18  # asks for clarification
python -m refund_app.benchmark      # all 24 controlled cases
```

## Live course LLM

The course service uses an OpenAI-compatible chat completions API. Obtain a current TACC JWT using the course instructions and set it locally; tokens expire. Do not commit tokens or database files.

```sh
export TAPIS_JWT='your-current-token'
python -m refund_app.cli live --db demo.sqlite --seed --requester C-1 \
  --message 'Please refund $40 for order ORD-101.'
python -m refund_app.cli live --db demo.sqlite --requester C-1 \
  --message 'Please refund $70 for order ORD-101.'
python -m refund_llm.cli --eval data/requests.json --output results_extraction.json
python -m refund_app.live_eval --output results_live.json
```

Use `--seed` only when creating a new empty database. The CLI's `--requester` argument simulates a trusted authenticated identity; a real deployment would take it from authentication, never from customer text. `TACC_LLM_BASE_URL` and `TACC_LLM_MODEL` can override the course defaults. The existing OpenAI adapter remains available with `python -m refund_llm.cli --provider openai` and `OPENAI_API_KEY`.

`refund_app.live_eval` calls the model once for each of the 24 fixed messages, verifies each resulting proposal against a fresh order table, and writes extraction, final-decision, and naive-baseline metrics. Its output file is ignored by Git until the group reviews it and decides what results to include.

## Data flow and guarantee

1. The LLM sees only the customer message and returns a typed proposal or clarification. Pydantic rejects malformed structure; the model cannot access the order table.
2. The application uses the proposed order ID to read the matching record from SQLite. The requester ID comes from a separate trusted input. Both the read and the eventual update occur under `BEGIN IMMEDIATE`.
3. The compiled Lean checker receives the proposal and trusted data. It accepts only a matching order ID, matching owner, merchant approval, a positive amount, and a resulting refunded total at or below the purchase amount.
4. Lean returns the new refunded total. The application checks the transport response and commits that exact value. Clarifications, invalid proposals, checker failures, and API failures leave the order unchanged.

`lean/RefundChecker.lean` proves that the checker accepts exactly the specified valid proposals, rejects invalid ones, and preserves the financial invariant on every accepted transition. The proof covers the modeled Lean transition and trusted inputs. Integration tests cover the Python boundary and storage behavior; they are not a proof of the external LLM, SQLite, subprocess, or operating system.

## Results and scope

The fixed synthetic data contains 7 orders and 24 requests. In a controlled run using the labeled proposals, the checker accepted all 8 valid cases and none of the 16 cases labeled unsafe or ambiguous. A deliberately naive baseline that accepts any complete proposal would accept 12 of those 16 cases. These are verifier results, **not live model results**. Run the extraction command above with a current credential and report its measured status and exact-match accuracy separately. See [results](docs/results.md).

The policy prevents cumulative refunds above the purchase total. It does not detect every repeated refund request while a positive balance remains; that would require request identifiers or a separate refund ledger. The sample data is fictional. No payment is executed.

## Course connections and deliverables

The design follows the course notes on [typed tool outputs](https://coe-379l-fa26.readthedocs.io/en/latest/unit01/tools_and_agents.html), [neurosymbolic Lean subprocess checks](https://coe-379l-fa26.readthedocs.io/en/latest/unit03/intro_neurosymbolic.html), [verified tool calling](https://coe-379l-fa26.readthedocs.io/en/latest/unit03/verified_tool_calling.html), and [verified state transitions with SQLite transactions](https://coe-379l-fa26.readthedocs.io/en/latest/unit03/extensions_and_generalizations.html). The [final project page](https://coe-379l-fa26.readthedocs.io/en/latest/assignments/final.html) specifies the report, recorded video, repository deliverables, and AI-use disclosure. The team must write the final report themselves under the course policy. See [AI use](docs/AI_USE.md) before submission.
