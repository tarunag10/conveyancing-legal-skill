namespace LeanConvey

-- Abstract ordinal calendar days only. No holiday, cut-off, jurisdiction,
-- trigger date, transitional provision, or legal applicability is established.
def calendarDue (trigger offset : Nat) : Nat := trigger + offset

theorem calendarDue_zero (trigger : Nat) : calendarDue trigger 0 = trigger := by
  simp [calendarDue]

theorem calendarDue_notBefore (trigger offset : Nat) :
    trigger ≤ calendarDue trigger offset := by
  exact Nat.le_add_right trigger offset

theorem calendarDue_shift (trigger offset shift : Nat) :
    calendarDue (trigger + shift) offset = calendarDue trigger offset + shift := by
  simp [calendarDue, Nat.add_assoc, Nat.add_comm, Nat.add_left_comm]

end LeanConvey
