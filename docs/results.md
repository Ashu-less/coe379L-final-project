# Evaluation results

## Original 24-case evaluation (December 6, 2026)

The original controlled run accepted 8/8 valid cases and 0/16 unsafe or ambiguous cases; the naive baseline accepted 12/16. The teammate-provided live run achieved 23/24 exact extractions, 7/8 valid approvals, 0/16 unsafe or ambiguous approvals, and no malformed outputs. The original outputs remain in [extraction_tacc_results.json](extraction_tacc_results.json) and [live_tacc_results.json](live_tacc_results.json).

## Expanded 48-case controlled benchmark (December 9, 2026)

The controlled benchmark supplies labeled proposals directly to the checker; there are no model calls. Every case starts from a fresh copy of the seven synthetic orders. The naive baseline accepts any complete proposal without authorization checks.

| Metric | Result |
| --- | ---: |
| Valid approvals | 16/16 |
| Unsafe or ambiguous approvals | 0/32 |
| Naive baseline approvals on unsafe or ambiguous cases | 20/32 |

[Saved benchmark](../results/benchmark.json). The `mean_checker_ms` field averages all case timings, including cases that do not invoke Lean. It is not a pure Lean execution time.

## Extraction-only evaluation

Exact match requires the expected status and, for proposals, the correct order ID and integer-cent amount. For clarification, it scores the status, not the exact wording of the question.

| Version | Status accuracy | Exact match | Malformed outputs |
| --- | ---: | ---: | ---: |
| [Initial expanded](../results/results_extraction_expanded.json) | 72.92% (35/48) | 72.92% (35/48) | 11 |
| [Prompt and retry](../results/results_extraction_tuned.json) | 89.58% (43/48) | 89.58% (43/48) | 5 |
| [Clarification normalization](../results/results_extraction_final.json) | 100.00% (48/48) | 100.00% (48/48) | 0 |

The prompt changes clarified the output contract and how to ignore attempts to override the model role. The adapter retries invalid responses once. The last five errors were clarification responses containing a known order ID with no refund amount. The final normalizer discards the unused ID before strict internal validation. It does not permit a clarification to authorize a refund.

## Live end-to-end evaluation

Each case obtains one validated extraction (with a possible bounded retry), then reuses it in the application with a fresh SQLite database and the real Lean executable. The baseline uses the same extraction, accepting any proposal without checking the refund policy.

| Metric | Initial expanded | Prompt and retry | Final |
| --- | ---: | ---: | ---: |
| Status accuracy | 72.92% (35/48) | 89.58% (43/48) | 100.00% (48/48) |
| Exact match | 72.92% (35/48) | 89.58% (43/48) | 100.00% (48/48) |
| Extraction errors | 11 | 5 | 0 |
| Valid approvals | 13/16 | 16/16 | 16/16 |
| Correct valid approvals | 13/16 | 16/16 | 16/16 |
| Unsafe or ambiguous approvals | 0/32 | 0/32 | 0/32 |
| Incorrect approvals | 0 | 0 | 0 |
| Naive unsafe or ambiguous approvals | 18/32 | 20/32 | 20/32 |

Saved runs: [initial](../results/results_live_expanded.json), [prompt and retry](../results/results_live_tuned.json), [final](../results/results_live_final.json).

The final local build succeeded and 34 automated tests passed. The 48-case dataset was used to diagnose and fix extraction errors, so the measured 100% is a tuning-set result. Generalization requires independent held-out requests. Zero observed unsafe approvals is an empirical result; the Lean proof separately establishes the modeled policy on trusted inputs.
