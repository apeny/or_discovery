-- proof_obligation_sha256: 36afca1e49bb7ce6771ebb925e1713832db24dcbc7a59cc85d47234d616fddec

namespace ORDiscovery_fb0450dc_f902_4bb6_a135_9e926c5ae8b1
def conjecture_statement : Prop :=
  (((fun (i : Fin 2) => (if i.val = 0 then (2 : Nat) else (3 : Nat) : Nat)) (⟨1, by decide⟩ : Fin 2)) = (3 : Nat))
end ORDiscovery_fb0450dc_f902_4bb6_a135_9e926c5ae8b1
