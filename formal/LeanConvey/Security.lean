import LeanConvey.Evidence

namespace LeanConvey

-- Scope: explicitly required security titles; caller must establish completeness.
-- No predicate in this module authorises completion.
structure CompletionInputs where
  titleEvidence : List Evidence
  priority : Evidence
  insurance : Evidence
  redemption : Evidence
  lenderConditions : Evidence
  deriving Repr

def modeledConditions (t : CompletionInputs) : Bool :=
  (!t.titleEvidence.isEmpty) && allConfirmed t.titleEvidence &&
    t.priority.ok && t.insurance.ok && t.redemption.ok && t.lenderConditions.ok

theorem missingTitleBlocks (t : CompletionInputs) (pre post : List Evidence)
    (h : t.titleEvidence = pre ++ (.missing :: post)) :
    modeledConditions t = false := by
  simp [modeledConditions, h, allConfirmed_append, allConfirmed, Evidence.ok]

theorem unknownTitleBlocks (t : CompletionInputs) (pre post : List Evidence)
    (h : t.titleEvidence = pre ++ (.unknown :: post)) :
    modeledConditions t = false := by
  simp [modeledConditions, h, allConfirmed_append, allConfirmed, Evidence.ok]

theorem contradictoryTitleBlocks (t : CompletionInputs) (pre post : List Evidence)
    (h : t.titleEvidence = pre ++ (.contradictory :: post)) :
    modeledConditions t = false := by
  simp [modeledConditions, h, allConfirmed_append, allConfirmed, Evidence.ok]

theorem noTitlesBlocks (t : CompletionInputs) (h : t.titleEvidence = []) :
    modeledConditions t = false := by
  simp [modeledConditions, h]

theorem missingPriorityBlocks (t : CompletionInputs) (h : t.priority = .missing) :
    modeledConditions t = false := by
  simp [modeledConditions, h, Evidence.ok]

theorem missingInsuranceBlocks (t : CompletionInputs) (h : t.insurance = .missing) :
    modeledConditions t = false := by
  simp [modeledConditions, h, Evidence.ok]

theorem missingRedemptionBlocks (t : CompletionInputs) (h : t.redemption = .missing) :
    modeledConditions t = false := by
  simp [modeledConditions, h, Evidence.ok]

theorem missingLenderConditionBlocks (t : CompletionInputs)
    (h : t.lenderConditions = .missing) : modeledConditions t = false := by
  simp [modeledConditions, h, Evidence.ok]

end LeanConvey
