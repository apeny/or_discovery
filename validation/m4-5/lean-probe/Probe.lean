import Lean
set_option Elab.async false
namespace ORDiscoveryProbe
def statement : Prop := ∀ (x : Nat), (x = 0 ∨ x = 1) → x = x
theorem proof : statement := by
  intro x hx
  rfl
example : statement := proof
end ORDiscoveryProbe
run_cmd do
  let info ← Lean.getConstInfo ``ORDiscoveryProbe.proof
  let axioms ← Lean.collectAxioms ``ORDiscoveryProbe.proof
  let env ← Lean.getEnv
  let result := Lean.Json.mkObj [
    ("theorem_name", Lean.toJson info.name.toString),
    ("theorem_type", Lean.toJson (reprStr info.type)),
    ("axioms", Lean.toJson (axioms.map fun n => n.toString)),
    ("modules", Lean.toJson (env.header.moduleNames.map fun n => n.toString))]
  Lean.logInfo m!"ORDISCOVERY_KERNEL|{result.compress}"
