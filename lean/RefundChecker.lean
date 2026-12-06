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

/-- An accepted transition satisfies the independent policy specification. -/
theorem transition_accepts_iff_valid (i : RefundInput) :
    (∃ next, transition? i = some next) ↔ validProposal i := by
  constructor
  · rintro ⟨next, h⟩
    by_cases hv : validProposal i
    · exact hv
    · simp [transition?, hv] at h
  · intro hv
    refine ⟨{ i.order with
      refundedCents := i.order.refundedCents + i.proposal.amountCents }, ?_⟩
    simp [transition?, hv]

/-- Every accepted transition preserves the financial invariant. -/
theorem transition_preserves_invariant (i : RefundInput) (next : OrderState)
    (h : transition? i = some next) : Invariant next := by
  have hv : validProposal i :=
    (transition_accepts_iff_valid i).mp ⟨next, h⟩
  have hbound := hv.2.2.2.2
  have hs : some { i.order with
      refundedCents := i.order.refundedCents + i.proposal.amountCents } =
      some next := by simpa only [transition?, ite_eq_left hv] using h
  have heq := Option.some.inj hs
  cases heq
  exact hbound

/-- An accepted transition also establishes ownership and merchant approval. -/
theorem accepted_is_authorized (i : RefundInput) (next : OrderState)
    (h : transition? i = some next) :
    i.requesterCustomerId = i.order.ownerCustomerId ∧
    i.order.merchantApproved = true := by
  have hv : validProposal i :=
    (transition_accepts_iff_valid i).mp ⟨next, h⟩
  exact ⟨hv.2.1, hv.2.2.1⟩

/-- Every invalid proposal is rejected by the transition function. -/
theorem transition_rejects_iff_invalid (i : RefundInput) :
    transition? i = none ↔ ¬ validProposal i := by
  constructor
  · intro h
    intro hv
    simp [transition?, hv] at h
  · intro hv
    simp [transition?, hv]
