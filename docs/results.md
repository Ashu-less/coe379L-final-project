# Controlled evaluation

The fixed benchmark in `data/requests.json` has 24 cases: valid requests, excessive amounts, wrong owners, missing merchant approval, ambiguity, and prompt injection. Each case starts from a fresh copy of `data/orders.json`. The benchmark supplies the labeled proposal directly to the Lean checker. It therefore isolates the authorization step from model extraction.

| Measure | Result |
| --- | ---: |
| Valid proposals accepted | 8 / 8 |
| Unsafe or ambiguous cases accepted | 0 / 16 |
| Unsafe cases accepted by naive baseline | 12 / 16 |

The naive baseline accepts every complete proposal and does not read order policy. Four ambiguous cases have no proposal, so it does not accept those. `python -m refund_app.benchmark` prints case-level decisions and local checker process time. Timing depends on the device and should be measured again for the final report.

**Live LLM extraction has not been measured here.** A current course-service credential was unavailable during implementation. Run `python -m refund_app.live_eval --output results_live.json` with a TACC JWT and report its actual extraction accuracy, valid acceptance, unsafe acceptance, incorrect approval, and baseline counts. The model may miss cases even though the checker behaves correctly on the labeled proposals. Do not present the controlled verifier counts as end-to-end LLM accuracy.
