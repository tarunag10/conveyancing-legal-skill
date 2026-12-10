import LeanConvey.Security
import LeanConvey.Deadlines

namespace LeanConvey
def sample (titles : List Evidence) (p : Evidence := .confirmed) :
    CompletionInputs := ⟨titles, p, .confirmed, .confirmed, .confirmed⟩

example : modeledConditions (sample [.confirmed, .confirmed]) = true := by decide
example : modeledConditions (sample [.confirmed, .missing]) = false := by decide
example : modeledConditions (sample [.unknown, .confirmed]) = false := by decide
example : modeledConditions (sample [.confirmed, .contradictory]) = false := by decide
example : modeledConditions (sample []) = false := by decide
example : modeledConditions (sample [.confirmed] .unknown) = false := by decide
example : calendarDue 100 14 = 114 := by decide
example : calendarDue 100 21 = 121 := by decide
example : calendarDue 100 30 = 130 := by decide
end LeanConvey
