import LeanConvey

open LeanConvey

def parseEvidenceList : List String → Option (List Evidence)
  | [] => some []
  | x :: xs => do
    let e ← Evidence.parse x
    let rest ← parseEvidenceList xs
    pure (e :: rest)

def runCheck (values : List String) : IO UInt32 := do
  match parseEvidenceList values with
  | some (priority :: insurance :: redemption :: lender :: ts) =>
    if ts.length > 100 then
      IO.eprintln "Too many title statuses"
      return 2
    let input : CompletionInputs := ⟨ts, priority, insurance, redemption, lender⟩
    IO.println (if modeledConditions input then "conditions_satisfied" else "blocked")
    return 0
  | _ =>
    IO.eprintln "Invalid evidence status"
    return 2

def main (args : List String) : IO UInt32 := do
  match args with
  | ["check-stdin"] =>
    let stream ← IO.getStdin
    let line ← stream.getLine
    runCheck (line.trimAscii.toString.splitOn " ")
  | "check" :: values => runCheck values
  | _ =>
    IO.eprintln "Usage: leanconvey check PRIORITY INSURANCE REDEMPTION LENDER TITLE..."
    return 2
