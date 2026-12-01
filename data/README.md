# Synthetic refund data

`orders.json` seeds the trusted order table. It holds each order's owner, purchase amount,
already-refunded amount, and merchant approval. Money is stored as integer cents.

`requests.json` is a fixed, labeled benchmark. At runtime the simulated application supplies
`requester_customer_id` separately from the customer's `message`. The LLM sees only the message.
The `expected_*` fields and `category` are evaluation labels and never enter the model prompt
or the Lean checker.

Each benchmark case starts from a fresh copy of `orders.json`, so the outcome of one case cannot
change the next case. Sequential refunds are tested separately to show cumulative balance behavior.
The dataset is entirely fictional and contains no real customer or payment data.
