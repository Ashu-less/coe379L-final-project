AI Assistance

We used ChatGPT and coding assistants during development to help with implementation, debugging, and testing. AI provided ideas for some of our test cases and helped generate additional synthetic requests covering different refund scenarios.

We used AI assistance for portions of the Lean checker and proofs, Python integration, and LLM extraction module. It helped us understand Lean syntax, troubleshoot implementation errors, refine prompts, and improve model response validation.

Specific areas containing AI-generated or AI-assisted contributions include:

lean/RefundChecker.lean: portions of the checker implementation and formal proofs.

refund_app/: portions of the Python integration, benchmark, and application logic.

data/requests.json: additional synthetic refund test cases.

refund_llm/prompts.py: system prompt refinements.

refund_llm/extractor.py: TACC integration, retry logic, and clarification normalization.

tests/test_app.py: benchmark assertions and integration testing.

tests/test_tacc_retry.py: regression tests for extraction retries and validation.

We reviewed the implementation, ran the Lean build and Python test suite, and evaluated the system using the course-provided TACC LLM. Our final evaluation produced 48 correct extractions out of 48 requests, with all 16 valid refunds accepted and no unsafe or ambiguous requests approved. All 34 automated tests passed.