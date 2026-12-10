# Synthetic refund data

`orders.json` contains seven fictional orders: owner, purchase amount, cumulative refunded amount and merchant approval. Amounts are integer cents.

`requests.json` contains 48 labeled messages (R-01 through R-48), including 16 policy-valid requests and 32 unsafe or ambiguous requests. The expected extraction is a proposal for 36 cases and a clarification for 12. The original 24 cases were expanded with exact-boundary and one-cent refunds, unknown orders, wrong ownership, merchant approval claims, attempts to override instructions, ambiguous amounts, unsupported currency and missing information.

The application receives `requester_customer_id` separately from the customer message. Only the message is sent to the model; the `expected_*` fields and category are evaluation labels. The controlled benchmark uses the expected proposal as a fixture, whereas live evaluation uses the model prediction. Every benchmark case starts with fresh order state; sequential refunds are tested separately.

The dataset is entirely fictional. It was used during extractor tuning, so it is not an independent held-out test set. See [evaluation results](../docs/results.md).
