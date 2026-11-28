import Init.Data.Rat


namespace ORDiscovery_aaf351a4_d2fc_4eb9_81a2_abbd58920794
def conjecture_statement : Prop :=
  (∀ (v_x : Nat), ((v_x = (0 : Nat)) ∨ (v_x = (1 : Nat))) → (v_x = v_x))
end ORDiscovery_aaf351a4_d2fc_4eb9_81a2_abbd58920794
#check ORDiscovery_aaf351a4_d2fc_4eb9_81a2_abbd58920794.conjecture_statement


namespace ORDiscovery_e72ae798_82e4_4f75_95b2_85ea47f2df9c
def conjecture_statement : Prop :=
  (∀ (v_x : Nat), ((v_x = (0 : Nat)) ∨ (v_x = (1 : Nat))) → (∃ (v_y : Nat), ((v_y = (0 : Nat)) ∨ (v_y = (1 : Nat))) ∧ (v_x = v_y)))
end ORDiscovery_e72ae798_82e4_4f75_95b2_85ea47f2df9c
#check ORDiscovery_e72ae798_82e4_4f75_95b2_85ea47f2df9c.conjecture_statement


namespace ORDiscovery_5c110a3f_92fb_45ae_a1d8_003c2fc8bff4
def conjecture_statement : Prop :=
  (((Int.ofNat (0 : Nat)) - (Int.ofNat (1 : Nat))) = (-1 : Int))
end ORDiscovery_5c110a3f_92fb_45ae_a1d8_003c2fc8bff4
#check ORDiscovery_5c110a3f_92fb_45ae_a1d8_003c2fc8bff4.conjecture_statement


namespace ORDiscovery_39b59295_d9df_4db9_a2f8_accc1dba05c9
def conjecture_statement : Prop :=
  (((1 : Rat) / (2 : Rat)) = ((1 : Rat) / (2 : Rat)))
end ORDiscovery_39b59295_d9df_4db9_a2f8_accc1dba05c9
#check ORDiscovery_39b59295_d9df_4db9_a2f8_accc1dba05c9.conjecture_statement


namespace ORDiscovery_fb0450dc_f902_4bb6_a135_9e926c5ae8b1
def conjecture_statement : Prop :=
  (((fun (i : Fin 2) => (if i.val = 0 then (2 : Nat) else (3 : Nat) : Nat)) (⟨1, by decide⟩ : Fin 2)) = (3 : Nat))
end ORDiscovery_fb0450dc_f902_4bb6_a135_9e926c5ae8b1
#check ORDiscovery_fb0450dc_f902_4bb6_a135_9e926c5ae8b1.conjecture_statement


namespace ORDiscovery_cd2947d4_52eb_4d73_8e22_a0162c296670
def conjecture_statement : Prop :=
  (∀ (v_x : Bool), ((v_x = true)) → (v_x = true))
end ORDiscovery_cd2947d4_52eb_4d73_8e22_a0162c296670
#check ORDiscovery_cd2947d4_52eb_4d73_8e22_a0162c296670.conjecture_statement


namespace ORDiscovery_37f96fb5_d49f_421c_83c1_5e2c146e1cf3
def conjecture_statement : Prop :=
  (∀ (v_x : Nat), ((v_x = (0 : Nat)) ∨ (v_x = (1 : Nat))) → ((v_x ≥ (0 : Nat)) → (v_x = v_x)))
end ORDiscovery_37f96fb5_d49f_421c_83c1_5e2c146e1cf3
#check ORDiscovery_37f96fb5_d49f_421c_83c1_5e2c146e1cf3.conjecture_statement
