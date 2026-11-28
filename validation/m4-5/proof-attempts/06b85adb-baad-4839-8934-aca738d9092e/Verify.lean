-- proof_obligation_sha256: 89e79cc2001f3e496d1d20bdf7b28bc4c09c763a2cc3b9841bc7c989dfdbe41c

namespace ORDiscovery_e2a6bac4_8d6b_4299_9be4_9b1cc44a86c0
def conjecture_statement : Prop :=
  (∀ (v_x : Nat), ((v_x = (0 : Nat)) ∨ (v_x = (1 : Nat))) → (v_x = v_x))
end ORDiscovery_e2a6bac4_8d6b_4299_9be4_9b1cc44a86c0

theorem ORDiscovery_e2a6bac4_8d6b_4299_9be4_9b1cc44a86c0.candidate_proof : ORDiscovery_e2a6bac4_8d6b_4299_9be4_9b1cc44a86c0.conjecture_statement := by
  intro x hx
  rfl

example : ORDiscovery_e2a6bac4_8d6b_4299_9be4_9b1cc44a86c0.conjecture_statement := ORDiscovery_e2a6bac4_8d6b_4299_9be4_9b1cc44a86c0.candidate_proof
#print axioms ORDiscovery_e2a6bac4_8d6b_4299_9be4_9b1cc44a86c0.candidate_proof
#check ORDiscovery_e2a6bac4_8d6b_4299_9be4_9b1cc44a86c0.candidate_proof
