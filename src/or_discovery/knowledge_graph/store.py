"""Append-only SQLite records and bounded, explicitly project-scoped queries."""

from __future__ import annotations

from collections import deque
from contextlib import contextmanager, closing
import json
from pathlib import Path
import sqlite3

from ..agent_models import clone, identifier
from ..errors import ORDiscoveryError
from .models import GraphEdge, GraphNode, NODE_TYPES, RELATION_TYPES, bounded

APPLICATION_ID = 0x4F524B47
SCHEMA = """
CREATE TABLE snapshots (
 project_id TEXT NOT NULL, id TEXT NOT NULL, library_id TEXT NOT NULL,
 created_at TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(project_id,id)
);
CREATE TABLE nodes (
 project_id TEXT NOT NULL, id TEXT NOT NULL, node_type TEXT NOT NULL,
 title TEXT NOT NULL, evidence_level TEXT NOT NULL CHECK(evidence_level <> 'formally_verified'),
 proof_status TEXT NOT NULL CHECK(proof_status <> 'verified'), snapshot_id TEXT,
 search_text TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(project_id,id),
 FOREIGN KEY(project_id,snapshot_id) REFERENCES snapshots(project_id,id)
);
CREATE TABLE node_domains (
 project_id TEXT NOT NULL, node_id TEXT NOT NULL, domain TEXT NOT NULL,
 PRIMARY KEY(project_id,node_id,domain),
 FOREIGN KEY(project_id,node_id) REFERENCES nodes(project_id,id)
);
CREATE TABLE edges (
 project_id TEXT NOT NULL, id TEXT NOT NULL, source_id TEXT NOT NULL, target_id TEXT NOT NULL,
 relation TEXT NOT NULL, evidence_level TEXT NOT NULL CHECK(evidence_level <> 'formally_verified'),
 payload TEXT NOT NULL, PRIMARY KEY(project_id,id),
 FOREIGN KEY(project_id,source_id) REFERENCES nodes(project_id,id),
 FOREIGN KEY(project_id,target_id) REFERENCES nodes(project_id,id)
);
CREATE INDEX node_type_lookup ON nodes(project_id,node_type);
CREATE INDEX domain_lookup ON node_domains(project_id,domain,node_id);
CREATE INDEX edge_source_lookup ON edges(project_id,source_id,relation);
CREATE INDEX edge_target_lookup ON edges(project_id,target_id,relation);
CREATE INDEX snapshot_library_lookup ON snapshots(project_id,library_id);
CREATE VIEW formal_theorems AS SELECT * FROM nodes
 WHERE node_type='Theorem' AND evidence_level='formally_verified' AND proof_status='verified';
"""


class GraphError(ORDiscoveryError):
    pass


class GraphNotFound(GraphError):
    pass


class GraphConflict(GraphError):
    pass


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True)


def direction_sql(direction):
    if direction not in {"out", "in", "both"}:
        raise ValueError("Direction must be out, in or both.")
    return {"out": "e.source_id=?", "in": "e.target_id=?", "both": "(e.source_id=? OR e.target_id=?)"}[direction]


class GraphStore:
    def __init__(self, path: str | Path = ".or-discovery/knowledge.sqlite3"):
        self.path = Path(path).expanduser().resolve()

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("xb"):
            pass
        with closing(sqlite3.connect(self.path)) as connection:
            connection.execute("PRAGMA foreign_keys=ON")
            connection.executescript("BEGIN IMMEDIATE;" + SCHEMA)
            for table in ("snapshots", "nodes", "node_domains", "edges"):
                for action in ("UPDATE", "DELETE"):
                    connection.execute(f"CREATE TRIGGER immutable_{table}_{action.lower()} BEFORE {action} ON {table} BEGIN SELECT RAISE(ABORT,'Graph records are append-only'); END")
            connection.execute(f"PRAGMA application_id={APPLICATION_ID}")
            connection.execute("PRAGMA user_version=1")
            connection.commit()
        return self

    @contextmanager
    def _connect(self, *, write=False):
        if not self.path.is_file():
            raise GraphNotFound("Knowledge graph database does not exist; initialize or import a library first.")
        try:
            with closing(sqlite3.connect(self.path.as_uri() + ("?mode=rw" if write else "?mode=ro"), uri=True, timeout=5)) as connection:
                connection.row_factory = sqlite3.Row
                connection.execute("PRAGMA foreign_keys=ON")
                if connection.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID or connection.execute("PRAGMA user_version").fetchone()[0] != 1:
                    raise ValueError("Not an OR-Discovery knowledge graph schema version 1.")
                if not write:
                    connection.execute("PRAGMA query_only=ON")
                with connection:
                    yield connection
        except sqlite3.IntegrityError as exc:
            if "UNIQUE" in str(exc):
                raise GraphConflict("Graph record already exists; refusing replacement.") from None
            raise ValueError("Graph integrity violation; endpoints must exist in the same project and evidence cannot be promoted.") from None
        except sqlite3.Error:
            raise GraphError("Cannot read or write the graph database; check schema, permissions and concurrent writers.") from None

    def add_bundle(self, nodes=(), edges=(), *, snapshot=None):
        nodes = [GraphNode.from_dict(node.to_dict()) for node in nodes]
        edges = [GraphEdge.from_dict(edge.to_dict()) for edge in edges]
        with self._connect(write=True) as connection:
            if snapshot is not None:
                snapshot = clone(snapshot)
                identifier(snapshot["project_id"])
                identifier(snapshot["id"])
                connection.execute("INSERT INTO snapshots VALUES (?,?,?,?,?)", (snapshot["project_id"], snapshot["id"], snapshot["library_id"], snapshot["created_at"], encode(snapshot)))
            for node in nodes:
                search_text = (node.title + " " + node.content + " " + " ".join(node.domain)).casefold()
                connection.execute("INSERT INTO nodes VALUES (?,?,?,?,?,?,?,?,?)", (node.project_id, node.id, node.node_type, node.title, node.evidence_level, node.proof_status, node.snapshot_id, search_text, encode(node.to_dict())))
                connection.executemany("INSERT INTO node_domains VALUES (?,?,?)", [(node.project_id, node.id, domain) for domain in sorted({tag.casefold() for tag in node.domain})])
            for edge in edges:
                connection.execute("INSERT INTO edges VALUES (?,?,?,?,?,?,?)", (edge.project_id, edge.id, edge.source_id, edge.target_id, edge.relation, edge.evidence_level, encode(edge.to_dict())))

    def add_node(self, node):
        self.add_bundle([node])
        return node

    def add_edge(self, edge):
        self.add_bundle(edges=[edge])
        return edge

    def get_node(self, project_id, node_id):
        identifier(project_id)
        identifier(node_id)
        with self._connect() as connection:
            row = connection.execute("SELECT payload FROM nodes WHERE project_id=? AND id=?", (project_id, node_id)).fetchone()
        if row is None:
            raise GraphNotFound("Node not found in this project.")
        return GraphNode.from_dict(json.loads(row[0]))

    def search(self, project_id, *, keyword=None, node_type=None, domain=None, limit=20, offset=0):
        identifier(project_id)
        bounded(limit, "limit")
        bounded(offset, "offset", 0, 1000000)
        conditions, parameters = ["n.project_id=?"], [project_id]
        if node_type is not None:
            if node_type not in NODE_TYPES:
                raise ValueError("Unknown graph node type.")
            conditions.append("n.node_type=?")
            parameters.append(node_type)
        if domain is not None:
            if not isinstance(domain, str) or not domain.strip():
                raise ValueError("Domain must be non-empty text.")
            conditions.append("EXISTS (SELECT 1 FROM node_domains d WHERE d.project_id=n.project_id AND d.node_id=n.id AND d.domain=?)")
            parameters.append(domain.casefold())
        if keyword is not None:
            if not isinstance(keyword, str) or not keyword.strip() or len(keyword) > 300:
                raise ValueError("Keyword must contain 1 to 300 characters.")
            conditions.append("instr(n.search_text,?)>0")
            parameters.append(keyword.casefold())
        with self._connect() as connection:
            rows = connection.execute("SELECT n.payload FROM nodes n WHERE " + " AND ".join(conditions) + " ORDER BY n.title,n.id LIMIT ? OFFSET ?", (*parameters, limit, offset)).fetchall()
        return [GraphNode.from_dict(json.loads(row[0])) for row in rows]

    def list_nodes(self, project_id, **kwargs):
        return self.search(project_id, **kwargs)

    def list_edges(self, project_id, *, relation=None, limit=20):
        identifier(project_id)
        bounded(limit, "limit")
        if relation is not None and relation not in RELATION_TYPES:
            raise ValueError("Unknown graph relation.")
        with self._connect() as connection:
            rows = connection.execute("SELECT payload FROM edges WHERE project_id=?" + (" AND relation=?" if relation else "") + " ORDER BY id LIMIT ?", (project_id, *([relation] if relation else []), limit)).fetchall()
        return [GraphEdge.from_dict(json.loads(row[0])) for row in rows]

    def stats(self, project_id):
        identifier(project_id)
        with self._connect() as connection:
            nodes = dict(connection.execute("SELECT node_type,count(*) FROM nodes WHERE project_id=? GROUP BY node_type", (project_id,)).fetchall())
            edges = dict(connection.execute("SELECT relation,count(*) FROM edges WHERE project_id=? GROUP BY relation", (project_id,)).fetchall())
            levels = dict(connection.execute("SELECT evidence_level,count(*) FROM nodes WHERE project_id=? GROUP BY evidence_level", (project_id,)).fetchall())
            snapshots = connection.execute("SELECT count(*) FROM snapshots WHERE project_id=?", (project_id,)).fetchone()[0]
        return {"project_id": project_id, "nodes": sum(nodes.values()), "edges": sum(edges.values()), "node_types": nodes, "relations": edges, "evidence_levels": levels, "snapshots": snapshots, "formally_verified": levels.get("formally_verified", 0), "relationships_are_proofs": False}

    def neighbors(self, project_id, node_id, *, relation=None, direction="both", limit=20, node_type=None):
        bounded(limit, "limit")
        predicate = direction_sql(direction)
        if relation is not None and relation not in RELATION_TYPES:
            raise ValueError("Unknown graph relation.")
        if node_type is not None and node_type not in NODE_TYPES:
            raise ValueError("Unknown graph node type.")
        self.get_node(project_id, node_id)
        params = [project_id, node_id, *([node_id] if direction == "both" else [])]
        sql = "SELECT e.payload FROM edges e WHERE e.project_id=? AND " + predicate
        if relation:
            sql += " AND e.relation=?"
            params.append(relation)
        if node_type:
            sql += " AND EXISTS (SELECT 1 FROM nodes n WHERE n.project_id=e.project_id AND n.id=CASE WHEN e.source_id=? THEN e.target_id ELSE e.source_id END AND n.node_type=?)"
            params.extend((node_id, node_type))
        with self._connect() as connection:
            rows = connection.execute(sql + " ORDER BY e.id LIMIT ?", (*params, limit + 1)).fetchall()
        edges = [GraphEdge.from_dict(json.loads(row[0])) for row in rows[:limit]]
        ids = dict.fromkeys(edge.target_id if edge.source_id == node_id else edge.source_id for edge in edges)
        return {"nodes": [self.get_node(project_id, key) for key in ids], "edges": edges, "truncated": len(rows) > limit}

    def _linked(self, project_id, node_id, expected, target_type, relations, limit):
        if self.get_node(project_id, node_id).node_type != expected:
            raise ValueError("Unexpected source node type for this query.")
        bounded(limit, "limit")
        nodes = {}
        for relation in relations:
            for node in self.neighbors(project_id, node_id, relation=relation, node_type=target_type, limit=limit)["nodes"]:
                nodes[node.id] = node
        return list(nodes.values())[:limit]

    def definitions_for_theorem(self, project_id, node_id, *, limit=20):
        return self._linked(project_id, node_id, "Theorem", "Definition", ("references",), limit)

    def papers_for_algorithm(self, project_id, node_id, *, limit=20):
        return self._linked(project_id, node_id, "Algorithm", "Paper", ("cites", "references"), limit)

    def conjectures_for_question(self, project_id, node_id, *, limit=20):
        return self._linked(project_id, node_id, "ResearchQuestion", "Conjecture", ("related_to", "supports"), limit)

    def find_paths(self, project_id, start_id, end_id, *, max_depth=3, limit=3, direction="both", max_visited=500):
        bounded(max_depth, "max_depth", 0, 6)
        bounded(limit, "limit")
        bounded(max_visited, "max_visited", 1, 2000)
        direction_sql(direction)
        self.get_node(project_id, start_id)
        self.get_node(project_id, end_id)
        queue = deque([([start_id], [])])
        paths, expanded, truncated = [], 0, False
        while queue and expanded < max_visited and len(paths) < limit:
            node_ids, edge_ids = queue.popleft()
            expanded += 1
            if node_ids[-1] == end_id:
                paths.append({"node_ids": node_ids, "edge_ids": edge_ids})
                continue
            if len(edge_ids) >= max_depth:
                continue
            neighborhood = self.neighbors(project_id, node_ids[-1], direction=direction, limit=50)
            truncated |= neighborhood["truncated"]
            for edge in neighborhood["edges"]:
                other = edge.target_id if edge.source_id == node_ids[-1] else edge.source_id
                if other not in node_ids:
                    if len(queue) + expanded >= max_visited:
                        truncated = True
                        continue
                    queue.append(([*node_ids, other], [*edge_ids, edge.id]))
        return {"project_id": project_id, "paths": paths, "expanded_states": expanded, "truncated": truncated or bool(queue), "max_depth": max_depth, "relationships_are_proofs": False}

    def get_snapshot(self, project_id, snapshot_id):
        identifier(project_id)
        identifier(snapshot_id)
        with self._connect() as connection:
            row = connection.execute("SELECT payload FROM snapshots WHERE project_id=? AND id=?", (project_id, snapshot_id)).fetchone()
        if row is None:
            raise GraphNotFound("Library snapshot not found in this project.")
        return json.loads(row[0])

    def snapshots(self, project_id, *, library_id=None, limit=20):
        identifier(project_id)
        bounded(limit, "limit")
        with self._connect() as connection:
            rows = connection.execute("SELECT payload FROM snapshots WHERE project_id=?" + (" AND library_id=?" if library_id else "") + " ORDER BY created_at,id LIMIT ?", (project_id, *([library_id] if library_id else []), limit)).fetchall()
        return [json.loads(row[0]) for row in rows]
