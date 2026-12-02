import Lean

open Lean

/-!
The order and requester fields are supplied by trusted application code. The proposal
is untrusted LLM output. Monetary values are nonnegative integer cents; a negative
JSON amount cannot be decoded as Nat and is rejected by the JSON entry point.

The `Option` transition follows the verified state-transition pattern taught in
COE 379L Unit 3: a valid request returns the complete next order state; an invalid
request returns `none`.
-/

structure OrderState where
  orderId : String
  ownerCustomerId : String
  purchaseCents : Nat
  refundedCents : Nat
  merchantApproved : Bool
  deriving Repr, ToJson, FromJson

structure RefundProposal where
  orderId : String
  amountCents : Nat
  deriving Repr, ToJson, FromJson

structure RefundInput where
  requesterCustomerId : String
  order : OrderState
  proposal : RefundProposal
  deriving Repr, ToJson, FromJson

/-- The policy that a proposed refund must satisfy. -/
abbrev validProposal (i : RefundInput) : Prop :=
  i.proposal.orderId = i.order.orderId ∧
  i.requesterCustomerId = i.order.ownerCustomerId ∧
  i.order.merchantApproved = true ∧
  0 < i.proposal.amountCents ∧
  i.order.refundedCents + i.proposal.amountCents ≤ i.order.purchaseCents

/-- The financial invariant for a stored order. -/
def Invariant (s : OrderState) : Prop :=
  s.refundedCents ≤ s.purchaseCents

/-- Compute the next state only when all policy conditions hold. -/
def transition? (i : RefundInput) : Option OrderState :=
  if validProposal i then
    some { i.order with
      refundedCents := i.order.refundedCents + i.proposal.amountCents }
  else
    none
