CREATE INDEX domain_lookup ON node_domains(project_id,domain,node_id);

CREATE INDEX edge_source_lookup ON edges(project_id,source_id,relation);

CREATE INDEX edge_target_lookup ON edges(project_id,target_id,relation);

CREATE INDEX node_type_lookup ON nodes(project_id,node_type);

CREATE INDEX snapshot_library_lookup ON snapshots(project_id,library_id);

CREATE TABLE edges (
 project_id TEXT NOT NULL, id TEXT NOT NULL, source_id TEXT NOT NULL, target_id TEXT NOT NULL,
 relation TEXT NOT NULL, evidence_level TEXT NOT NULL CHECK(evidence_level <> 'formally_verified'),
 payload TEXT NOT NULL, PRIMARY KEY(project_id,id),
 FOREIGN KEY(project_id,source_id) REFERENCES nodes(project_id,id),
 FOREIGN KEY(project_id,target_id) REFERENCES nodes(project_id,id)
);

CREATE TABLE node_domains (
 project_id TEXT NOT NULL, node_id TEXT NOT NULL, domain TEXT NOT NULL,
 PRIMARY KEY(project_id,node_id,domain),
 FOREIGN KEY(project_id,node_id) REFERENCES nodes(project_id,id)
);

CREATE TABLE nodes (
 project_id TEXT NOT NULL, id TEXT NOT NULL, node_type TEXT NOT NULL,
 title TEXT NOT NULL, evidence_level TEXT NOT NULL CHECK(evidence_level <> 'formally_verified'),
 proof_status TEXT NOT NULL CHECK(proof_status <> 'verified'), snapshot_id TEXT,
 search_text TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(project_id,id),
 FOREIGN KEY(project_id,snapshot_id) REFERENCES snapshots(project_id,id)
);

CREATE TABLE snapshots (
 project_id TEXT NOT NULL, id TEXT NOT NULL, library_id TEXT NOT NULL,
 created_at TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(project_id,id)
);

CREATE TRIGGER immutable_edges_delete BEFORE DELETE ON edges BEGIN SELECT RAISE(ABORT,'Graph records are append-only'); END;

CREATE TRIGGER immutable_edges_update BEFORE UPDATE ON edges BEGIN SELECT RAISE(ABORT,'Graph records are append-only'); END;

CREATE TRIGGER immutable_node_domains_delete BEFORE DELETE ON node_domains BEGIN SELECT RAISE(ABORT,'Graph records are append-only'); END;

CREATE TRIGGER immutable_node_domains_update BEFORE UPDATE ON node_domains BEGIN SELECT RAISE(ABORT,'Graph records are append-only'); END;

CREATE TRIGGER immutable_nodes_delete BEFORE DELETE ON nodes BEGIN SELECT RAISE(ABORT,'Graph records are append-only'); END;

CREATE TRIGGER immutable_nodes_update BEFORE UPDATE ON nodes BEGIN SELECT RAISE(ABORT,'Graph records are append-only'); END;

CREATE TRIGGER immutable_snapshots_delete BEFORE DELETE ON snapshots BEGIN SELECT RAISE(ABORT,'Graph records are append-only'); END;

CREATE TRIGGER immutable_snapshots_update BEFORE UPDATE ON snapshots BEGIN SELECT RAISE(ABORT,'Graph records are append-only'); END;

CREATE VIEW formal_theorems AS SELECT * FROM nodes
 WHERE node_type='Theorem' AND evidence_level='formally_verified' AND proof_status='verified';
