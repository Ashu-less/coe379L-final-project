# LLM extraction module

`refund_llm` contains Ashutosh's original typed extraction module, with a TACC course-service adapter added on this branch. It returns a `RefundProposal` or `Clarification`; it never authorizes or records refunds. The application passes only the customer message to the model and validates the returned JSON with Pydantic. Dollar-to-cent conversion uses exact decimal string parsing, not floating point.

The default CLI provider is now TACC. Set `TAPIS_JWT` and run `python -m refund_llm.cli --message 'Refund $15.20 for ORD-101'` or `python -m refund_llm.cli --eval data/requests.json`. The earlier OpenAI Responses adapter remains available with `--provider openai` and `OPENAI_API_KEY`. Neither provider has order-state access.

The live model's behavior must be measured separately from the verified policy. `refund_llm/evaluation.py` scores status and exact extraction on the fixed labeled messages. The labels and trusted requester IDs are never included in the prompt.
