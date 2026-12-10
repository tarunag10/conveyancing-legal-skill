namespace LeanConvey

-- Status concerns supplied evidence, not the truth or legal effect of a document.
inductive Evidence where
  | confirmed
  | missing
  | unknown
  | contradictory
  deriving DecidableEq, Repr

def Evidence.ok : Evidence → Bool
  | .confirmed => true
  | _ => false

def Evidence.parse : String → Option Evidence
  | "confirmed" => some .confirmed
  | "missing" => some .missing
  | "unknown" => some .unknown
  | "contradictory" => some .contradictory
  | _ => none

def allConfirmed : List Evidence → Bool
  | [] => true
  | e :: es => e.ok && allConfirmed es

theorem allConfirmed_head (e : Evidence) (es : List Evidence)
    (h : allConfirmed (e :: es) = true) : e = .confirmed := by
  cases e <;> simp [allConfirmed, Evidence.ok] at h ⊢

theorem allConfirmed_append (xs ys : List Evidence) :
    allConfirmed (xs ++ ys) = (allConfirmed xs && allConfirmed ys) := by
  induction xs with
  | nil => simp [allConfirmed]
  | cons x xs ih => simp [allConfirmed, ih, Bool.and_assoc]

end LeanConvey
