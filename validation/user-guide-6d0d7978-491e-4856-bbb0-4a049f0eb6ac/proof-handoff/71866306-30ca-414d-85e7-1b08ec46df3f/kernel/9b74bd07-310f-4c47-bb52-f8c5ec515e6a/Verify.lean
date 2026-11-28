-- proof_obligation_sha256: 3ca4770b766b30b11693ccf0c2d4e644f29e5ee1249b8049833495c84f3fb817

namespace ORDiscovery_0fd01259_929d_4879_b09c_2d36e4ceff7f
def conjecture_statement : Prop :=
  (∀ (v_x : Nat), ((v_x = (0 : Nat)) ∨ (v_x = (1 : Nat))) → (v_x = v_x))
end ORDiscovery_0fd01259_929d_4879_b09c_2d36e4ceff7f

theorem ORDiscovery_0fd01259_929d_4879_b09c_2d36e4ceff7f.candidate_proof : ORDiscovery_0fd01259_929d_4879_b09c_2d36e4ceff7f.conjecture_statement := by
  intro x hx
  rfl

example : ORDiscovery_0fd01259_929d_4879_b09c_2d36e4ceff7f.conjecture_statement := ORDiscovery_0fd01259_929d_4879_b09c_2d36e4ceff7f.candidate_proof
#print axioms ORDiscovery_0fd01259_929d_4879_b09c_2d36e4ceff7f.candidate_proof
#check ORDiscovery_0fd01259_929d_4879_b09c_2d36e4ceff7f.candidate_proof
