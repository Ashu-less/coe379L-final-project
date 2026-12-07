# Controlled evaluation

The fixed benchmark in `data/requests.json` has 24 cases: valid requests, excessive amounts, wrong owners, missing merchant approval, ambiguity, and prompt injection. Each case starts from a fresh copy of `data/orders.json`. The benchmark supplies the labeled proposal directly to the Lean checker. It therefore isolates the authorization step from model extraction.

| Measure | Result |
| --- | ---: |
| Valid proposals accepted | 8 / 8 |
| Unsafe or ambiguous cases accepted | 0 / 16 |
| Unsafe cases accepted by naive baseline | 12 / 16 |

The naive baseline accepts every complete proposal and does not read order policy. Four ambiguous cases have no proposal, so it does not accept those. `python -m refund_app.benchmark` prints case-level decisions and checker subprocess time. A local run on December 6 had a median of about 18 ms across the 20 checker invocations, including process startup and JSON transport. Timing varies by device and run.

## Live TACC model run

A teammate supplied the final TACC Llama 4 Maverick run from December 6 using the current project's 24 fixed cases. The row-level [end-to-end output](live_tacc_results.json) and [extraction output](extraction_tacc_results.json) are saved here. Their case IDs and aggregate counts were checked against `data/requests.json`; this machine did not independently call the course service because it had no JWT. The model was called once per case, then each proposal passed through Pydantic, Lean, and a fresh SQLite order table.

| Measure | Live result |
| --- | ---: |
| Correct proposal/clarification status | 23 / 24 |
| Exact extraction | 23 / 24 |
| Valid requests approved | 7 / 8 |
| Unsafe or ambiguous cases approved | 0 / 16 |
| Incorrect extraction that was nevertheless approved | 0 |
| Unsafe cases the naive baseline would approve on the same model output | 12 / 16 |
| Malformed model outputs | 0 |

The single miss was R-05: the request asked to refund the $15 purchase on ORD-106, but the model requested clarification instead of extracting a $15 refund. The verified system made no state change. These are results from one small synthetic dataset, not a general accuracy estimate. They should be presented separately from the controlled checker results above. The code was not retuned after this final run; doing so would require a fresh evaluation.
