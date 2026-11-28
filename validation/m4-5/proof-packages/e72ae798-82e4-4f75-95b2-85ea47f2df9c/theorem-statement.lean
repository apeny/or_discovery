-- proof_obligation_sha256: 9bf044ea8844c5b4dd48cb2a67dd1c6b137821129ebccfe26912c20d74996a87

namespace ORDiscovery_e72ae798_82e4_4f75_95b2_85ea47f2df9c
def conjecture_statement : Prop :=
  (∀ (v_x : Nat), ((v_x = (0 : Nat)) ∨ (v_x = (1 : Nat))) → (∃ (v_y : Nat), ((v_y = (0 : Nat)) ∨ (v_y = (1 : Nat))) ∧ (v_x = v_y)))
end ORDiscovery_e72ae798_82e4_4f75_95b2_85ea47f2df9c
