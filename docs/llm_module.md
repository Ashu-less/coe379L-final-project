# LLM extraction module

The integrated module is `refund_llm/`. Ashutosh's original extraction code is credited in the `Add refund extraction` commit. The duplicate standalone module is no longer part of the repository.

`RefundExtractor` accepts an injected callable, making the model replaceable by deterministic fixtures for tests. The default live provider is the course TACC Llama 4 Maverick endpoint. The OpenAI Responses adapter remains available. The model receives the customer message, not the order table, trusted requester ID, or evaluation labels.

The live response is a JSON object with status, order ID, amount string, unit and question. Python converts dollars or cents to integer cents using string parsing. `parse_model_output` and strict Pydantic models validate the normalized result as a discriminated union of `RefundProposal` and `Clarification`.

The TACC adapter makes up to two completion attempts for invalid extraction responses. The second attempt adds corrective instructions. Both outputs must pass normalization and internal validation; exhaustion raises `InvalidModelOutput`. Transport failures are handled by the application without a refund update. The SDK also has its own network retry setting.

For clarification, the normalizer requires a null amount and unit. A nonempty string order ID may be discarded because the internal clarification type contains only status and question. The proposal validation rules are unchanged. The final regression tests cover retry recovery, exhaustion, unnecessary retries, and clarification normalization.

```sh
python -m refund_llm.cli --message 'Refund $15.20 for ORD-101'
python -m refund_llm.cli --eval data/requests.json
```

Set `TAPIS_JWT` first. `REFUND_DEBUG_RAW=1` enables raw failure logging; use it only with synthetic data and keep logs local. The model extracts information; only the downstream Lean transition authorizes refunds.
