import Lean
import RefundChecker

open Lean

private def denied : Json :=
  Json.mkObj [("allowed", toJson false)]

private def respond (line : String) : Json :=
  match Json.parse line with
  | .error _ => denied
  | .ok value =>
    match (fromJson? value : Except String RefundInput) with
    | .error _ => denied
    | .ok input =>
      match transition? input with
      | none => denied
      | some next =>
        Json.mkObj [
          ("allowed", toJson true),
          ("new_refunded_cents", toJson next.refundedCents)
        ]

def main : IO Unit := do
  let line ← (← IO.getStdin).getLine
  IO.println (respond line).compress
