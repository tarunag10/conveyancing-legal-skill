import LeanConvey

open LeanConvey

def parseEvidenceList : List String → Option (List Evidence)
  | [] => some []
  | x :: xs => do
    let e ← Evidence.parse x
    let rest ← parseEvidenceList xs
    pure (e :: rest)

def main (args : List String) : IO UInt32 := do
  match args with
  | "check" :: p :: i :: r :: l :: titles =>
    match parseEvidenceList (p :: i :: r :: l :: titles) with
    | some (priority :: insurance :: redemption :: lender :: ts) =>
      let input : CompletionInputs := ⟨ts, priority, insurance, redemption, lender⟩
      IO.println (if modeledConditions input then "conditions_satisfied" else "blocked")
      return 0
    | _ =>
      IO.eprintln "Invalid evidence status"
      return 2
  | _ =>
    IO.eprintln "Usage: leanconvey check PRIORITY INSURANCE REDEMPTION LENDER TITLE..."
    return 2
