"""Real offline CLI acceptance, with new outputs and no third-party execution.

Default creates the new workspace graph DB. Repeats require BOTH a new --db
and --output; existing files/directories are never reinitialized.
"""

from __future__ import annotations

import argparse
from contextlib import closing
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

from or_discovery.agent_models import fingerprint
from or_discovery.knowledge_graph.models import GraphEdge, GraphNode, Provenance
from or_discovery.knowledge_graph.store import GraphStore
from or_discovery.libraries.models import LibraryResource
from or_discovery.libraries.registry import LibraryRegistry
from or_discovery.models import ResearchProject
from or_discovery.records import read_record
from or_discovery.storage import read_project, write_json_new

WORKSPACE = Path(__file__).resolve().parents[2]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("cli-demo"))
    parser.add_argument("--db", type=Path, default=WORKSPACE / ".or-discovery/knowledge.sqlite3")
    args = parser.parse_args()
    output, db = args.output.resolve(), args.db.resolve()
    if db.exists() or output.exists():
        raise FileExistsError("Choose a NEW database and output directory for this validation.")
    output.mkdir(parents=True, exist_ok=False)
    console = Path(sys.executable).with_name("or-discovery.exe" if os.name == "nt" else "or-discovery")
    environment = {key: value for key, value in os.environ.items() if not key.startswith("OR_DISCOVERY_")}
    environment.update(OR_DISCOVERY_LLM_PROVIDER="mock", OR_DISCOVERY_LLM_API_KEY="", PYTHONIOENCODING="utf-8")
    commands, checks = [], {}
    no_env = str(output / "absent.env")
    memory = str(output / "memory")

    def check(label, condition):
        checks[label] = bool(condition)
        if not condition:
            raise AssertionError(label)

    def command(label, *arguments, entry="console", expected=0, is_json=True):
        prefix = [str(console)] if entry == "console" else [sys.executable, "-m", "or_discovery.research" if entry == "research" else "or_discovery"]
        argv = [*prefix, "--env-file", no_env, *map(str, arguments)]
        result = subprocess.run(argv, cwd=WORKSPACE, env=environment, capture_output=True, encoding="utf-8", timeout=45)
        payload = json.loads(result.stdout) if is_json and result.returncode == 0 else None
        write_json_new(output / "commands" / (label + ".json"), {"argv": argv, "returncode": result.returncode, "stderr": result.stderr, "output": payload if payload is not None else result.stdout})
        commands.append({"label": label, "returncode": result.returncode, "expected": expected})
        check(label + " exit", result.returncode == expected)
        return payload

    def graph(label, *arguments, **kwargs):
        return command(label, "graph", "--db", db, *arguments, **kwargs)

    project_path = WORKSPACE / "validation/project-with-dataset.json"
    project = read_project(project_path)
    project_before = fingerprint(project_path)

    def scoped(*arguments):
        return [*arguments, "--project-id", project.id]

    command("console-help", "--help", is_json=False)
    command("module-help", "--help", entry="module", is_json=False)
    graph("graph-help", "--help", is_json=False)
    graph("initialize", "init")
    imported = graph("import-econcslib", "import-library", "EconCSLib", "--project", project_path,
                     "--index-file", WORKSPACE / "validation/library-hub/econcslib-index.json")
    check("all 2175 real declarations imported", imported["declarations"] == 2175)
    before_stats = graph("stats", *scoped("stats"))
    check("1263 source theorem declarations", before_stats["node_types"]["Theorem"] == 1263)
    check("no formal knowledge promoted", before_stats["formally_verified"] == 0)
    duplicate = graph("repeat-import", "import-library", "EconCSLib", "--project", project_path)
    check("repeat library import is immutable and idempotent", duplicate["already_present"] and duplicate["snapshot_id"] == imported["snapshot_id"])
    graph("bounded-list", *scoped("list", "--type", "Definition", "--limit", "2"))
    theorem_search = graph("theorem-search", *scoped("search", "--type", "Theorem", "--keyword", "IsBehaviorNashEq", "--domain", "game-theory", "--limit", "3"))
    theorem = theorem_search["nodes"][0]
    shown = graph("theorem-with-definitions", *scoped("show", theorem["id"], "--related", "definitions", "--limit", "3"))
    check("actual theorem has lexical definition references", bool(shown["related"]))
    check("real theorem remains unverified", shown["node"]["evidence_level"] == "static_indexed" and shown["node"]["proof_status"] == "not-checked")
    neighbors = graph("neighbors", *scoped("neighbors", theorem["id"], "--limit", "4"))
    check("neighbor relations retain sources", all(edge["sources"] for edge in neighbors["edges"]))
    paths = graph("path", *scoped("path", theorem["id"], shown["related"][0]["id"], "--max-depth", "1", "--direction", "out", "--limit", "1"))
    check("bounded theorem-definition candidate path", bool(paths["paths"]) and len(paths["paths"][0]["edge_ids"]) == 1)
    graph("snapshots", *scoped("snapshots"))
    current = graph("snapshot-current", *scoped("check-snapshot", imported["snapshot_id"]))
    check("EconCSLib snapshot hashes current", current["status"] == "current")

    note = output / "associated-note.md"
    with note.open("x", encoding="utf-8") as target:
        target.write("# Validation note\n\nThis is an explicitly associated technical note, not a published paper. A graph path and finite CSV statistics are not mathematical proofs.\n")
    session = command("agent-create", "agent", "--memory", memory, "create", "--project", project_path, "--paper", note)
    session_id = session["id"]
    first_question = "M3_OLD_AGENT_TURN: discuss the sample demand data and its limits."
    first = command("old-agent-first", "agent", "--memory", memory, "ask", session_id, "--question", first_question)
    second = graph("graph-agent-second", "ask", session_id, "--memory", memory, "--question", "Nash equilibrium: state the relevant definitions, theorem assumptions and uncertainty.")
    second_text = "\n".join(message["content"] for message in second["context"]["messages"])
    check("frozen multi-turn history restored into graph mode", first_question in second_text and first["response"]["content"] in second_text)
    graph_sources = [source for source in second["context"]["sources"] if source["kind"] == "knowledge-graph" and source["status"] in {"included", "truncated"}]
    check("graph node IDs and static evidence reach context", bool(graph_sources) and all(source["facts"]["node_id"] in second_text and source["facts"]["evidence_level"] == "static_indexed" for source in graph_sources))
    bounded = graph("graph-agent-bounded", "ask", session_id, "--memory", memory, "--question", "Nash: continue with limits.", "--max-context-chars", "3000", "--max-source-chars", "400", "--max-history-turns", "1", entry="module")
    check("complete graph messages fit 3000 characters", bounded["context"]["used_chars"] <= 3000)
    check("omitted graph sources have reasons", any(source["kind"] == "knowledge-graph" and source["status"] in {"truncated", "omitted"} and source["reason"] for source in bounded["context"]["sources"]))
    fourth = command("old-agent-after-graph", "agent", "--memory", memory, "continue", session_id, "--question", "Continue the previous research session in the original Agent.", entry="module")
    check("original Agent resumes graph-enriched turn schema", fourth["sequence"] == 4 and fourth["parent_turn_id"] == bounded["id"])
    disabled = graph("graph-disabled", "ask", session_id, "--memory", memory, "--question", "Continue offline.", "--no-graph")
    check("graph can be disabled", not any(source["kind"] == "knowledge-graph" for source in disabled["context"]["sources"]))
    history = command("agent-history", "agent", "--memory", memory, "history", session_id)
    check("all five turns persisted with critic", history["count"] == 5 and all(turn["critique"] for turn in history["turns"]))
    after_agent = graph("stats-after-agent", *scoped("stats"))
    check("research answers do not mutate or promote graph knowledge", after_agent == before_stats)

    # A second project contains clearly identified local validation records,
    # never mixed with the imported EconCSLib project's reference knowledge.
    fixture_project = ResearchProject("M3 local CLI validation", "Local fixtures and CSV observations; not established mathematical knowledge.", datasets=project.datasets)
    fixture_project_path = write_json_new(output / "fixture-project.json", fixture_project.to_dict())
    legacy_path = output / "legacy-csv.json"
    command("csv-run", "run", "examples/sample.csv", "--project", fixture_project_path, "--question", "What is observed in these three demand rows?", "--output", legacy_path, entry="research")
    legacy = read_record(legacy_path)
    command("csv-show", "show", legacy_path, entry="research")
    check("old CSV contract unchanged", len(legacy.messages) == 2 and legacy.response.provider == "mock")
    csv_source = Provenance(source_id="csv-record:" + legacy.id, path=str(legacy_path), sha256=fingerprint(legacy_path), locator="ResearchRecord v1 analysis and question")
    note_source = Provenance(source_id="validation:technical-note", path=str(note), sha256=fingerprint(note), locator="local technical validation note; not a publication")
    algorithm_source = Provenance(source_id="or-discovery:analyze_csv", path=str(WORKSPACE / "src/or_discovery/analysis.py"), sha256=fingerprint(WORKSPACE / "src/or_discovery/analysis.py"), locator="analyze_csv definition")
    entries = [
        ("ResearchQuestion", legacy.question, csv_source, "source_declared"),
        ("MathematicalModel", "Validation model: finite sample demand table", csv_source, "source_declared"),
        ("Algorithm", "CSV descriptive profiling", algorithm_source, "source_declared"),
        ("Paper", "Local technical note (not peer reviewed)", note_source, "source_declared"),
        ("Experiment", "Three-row demand statistics: mean 120", csv_source, "experimentally_observed"),
        ("Conjecture", "Validation-only candidate: future demand means may be stable", note_source, "source_declared"),
    ]
    nodes = {}
    for index, (kind, title, source, level) in enumerate(entries):
        node = GraphNode(project_id=fixture_project.id, node_type=kind, title=title, sources=[source], evidence_level=level,
                         domain=["inventory-management"], proof_status="not-applicable", metadata={"validation_fixture": True, "not_an_established_theorem": True})
        nodes[kind] = node
        path = write_json_new(output / "inputs" / f"node-{index}.json", node.to_dict())
        graph(f"add-node-{kind}", "add-node", "--file", path, "--project-id", fixture_project.id)
    for index, (first_kind, target_kind, relation) in enumerate((("Algorithm", "Paper", "cites"), ("ResearchQuestion", "Conjecture", "related_to"), ("Conjecture", "Experiment", "tested_by"), ("Experiment", "Conjecture", "supports"))):
        edge = GraphEdge(project_id=fixture_project.id, source_id=nodes[first_kind].id, target_id=nodes[target_kind].id, relation=relation,
                         sources=[csv_source if relation in {"tested_by", "supports"} else note_source], evidence_level="experimentally_observed" if relation == "supports" else "source_declared", metadata={"validation_fixture": True, "relationship_is_proof": False})
        path = write_json_new(output / "inputs" / f"edge-{index}.json", edge.to_dict())
        graph(f"add-edge-{relation}", "add-edge", "--file", path, "--project-id", fixture_project.id)
    papers = graph("algorithm-paper", "show", nodes["Algorithm"].id, "--related", "papers", "--project-id", fixture_project.id)
    conjectures = graph("question-conjecture", "show", nodes["ResearchQuestion"].id, "--related", "conjectures", "--project-id", fixture_project.id)
    check("algorithm and research-question typed queries", len(papers["related"]) == len(conjectures["related"]) == 1)
    hidden = graph("project-isolation-search", *scoped("search", "--keyword", "future demand"))
    check("projects stay isolated", hidden["count"] == 0)
    graph("foreign-node-refused", *scoped("show", nodes["Conjecture"].id), expected=2, is_json=False)

    # Version-change/stale proof uses newly created local fixture directories.
    # No original research data or third-party source is edited.
    registry1, registry2 = LibraryRegistry(output / "registry-v1"), LibraryRegistry(output / "registry-v2")
    for version, registry in (("v1", registry1), ("v2", registry2)):
        source_dir = output / ("local-lean-" + version)
        source_dir.mkdir()
        with (source_dir / "Fixture.lean").open("x", encoding="utf-8") as target:
            target.write("def example_value : Nat := " + ("1" if version == "v1" else "2") + "\n")
        registry.register(LibraryResource(name="Fixture", resource_type="lean", programming_language="Lean4", local_path=str(source_dir), version="validation-" + version))
    fixture_v1 = graph("fixture-version1", "import-library", "Fixture", "--project", fixture_project_path, "--registry", registry1.directory)
    stale = graph("fixture-stale", "check-snapshot", fixture_v1["snapshot_id"], "--project-id", fixture_project.id, "--registry", registry2.directory)
    check("explicit version change is stale", stale["status"] == "stale" and any(change["reason"] == "registry-metadata-changed" for change in stale["changes"]))
    fixture_v2 = graph("fixture-version2", "import-library", "Fixture", "--project", fixture_project_path, "--registry", registry2.directory)
    check("versions append independent snapshots", fixture_v1["snapshot_id"] != fixture_v2["snapshot_id"])
    check("unknown license not promoted", GraphStore(db).get_snapshot(fixture_project.id, fixture_v2["snapshot_id"])["resource"]["reuse_permission"] == "unknown")

    command("library-list", "library", "list")
    command("library-show", "library", "show", "EconCSLib")
    command("library-filter", "library", "search", "--type", "lean")
    retrieved = command("library-retrieve", "library", "retrieve", "EconCSLib", "--query", "Nash", "--limit", "2")
    check("Lean execution and verification remain disabled", not retrieved["adapter_capabilities"]["can_execute"] and not retrieved["adapter_capabilities"]["can_verify"])
    legacy_hash = fingerprint(legacy_path)
    command("csv-collision", "run", "examples/sample.csv", "--question", "collision", "--output", legacy_path, entry="research", expected=2, is_json=False)
    check("legacy output preserved", fingerprint(legacy_path) == legacy_hash)
    graph_hash = fingerprint(db)
    graph("database-collision", "init", expected=2, is_json=False)
    check("database initialization collision preserves data", fingerprint(db) == graph_hash)
    check("existing project manifest unchanged", fingerprint(project_path) == project_before)

    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as connection:
        ddl = [row[0] for row in connection.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type,name")]
        schema = "\n\n".join(statement + ";" for statement in ddl) + "\n"
    with (output / "schema.sql").open("x", encoding="utf-8") as target:
        target.write(schema)
    summary = {"status": "passed", "commands": commands, "checks": checks, "database": str(db), "project_id": project.id,
               "fixture_project_id": fixture_project.id, "econcslib": imported, "stats": before_stats, "session_id": session_id,
               "memory": memory, "turns": history["count"], "bounded_context_chars": bounded["context"]["used_chars"],
               "theorem_example": shown, "graph_context_sources": graph_sources, "snapshot_state": current,
               "fixture_versions": [fixture_v1, fixture_v2], "fixture_stale_check": stale,
               "formal_verification": False, "external_network_calls": 0, "installed_dependencies": []}
    write_json_new(output / "results.json", summary)
    print(json.dumps({"status": "passed", "commands": len(commands), "checks": len(checks), "project_id": project.id, "session_id": session_id,
                      "stats": before_stats, "results": str(output / "results.json")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
