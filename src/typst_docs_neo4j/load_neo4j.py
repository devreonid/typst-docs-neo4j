"""Batch-load extracted Typst documentation graph into Neo4j via Bolt."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from neo4j import GraphDatabase
from neo4j.exceptions import AuthError, Neo4jError, ServiceUnavailable

DEFAULT_DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "typst_graph.db"

SCHEMA_STATEMENTS = [
    "CREATE CONSTRAINT docnode_id_unique IF NOT EXISTS FOR (n:DocNode) REQUIRE n.id IS UNIQUE",
    "CREATE INDEX docnode_symbol_idx IF NOT EXISTS FOR (n:DocNode) ON (n.symbol_name)",
    "CREATE INDEX docnode_qname_idx IF NOT EXISTS FOR (n:DocNode) ON (n.qualified_name)",
    "CREATE INDEX docnode_secnum_idx IF NOT EXISTS FOR (n:DocNode) ON (n.section_num)",
    "CREATE INDEX docnode_kind_idx IF NOT EXISTS FOR (n:DocNode) ON (n.kind)",
    "CREATE FULLTEXT INDEX typst_doc_fulltext IF NOT EXISTS FOR (n:DocNode) ON EACH [n.title, n.symbol_name, n.qualified_name, n.summary, n.content]",
]


def _chunks(items: list[Any], size: int) -> list[list[Any]]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def _load_graph_data(data_path: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Load nodes and edges from either SQLite (.db) or JSON (.json)."""
    if not data_path.exists():
        raise FileNotFoundError(
            f"Graph data not found at {data_path}. Run `uv run typst-extract --pdf <path>` first."
        )

    if data_path.suffix.lower() == ".json":
        payload = json.loads(data_path.read_text(encoding="utf-8"))
        return payload["nodes"], payload["edges"]

    conn = sqlite3.connect(str(data_path))
    conn.row_factory = sqlite3.Row
    try:
        nodes: list[dict[str, Any]] = []
        for r in conn.execute("SELECT * FROM nodes").fetchall():
            nodes.append(
                {
                    "id": r["id"],
                    "kind": r["kind"],
                    "labels": json.loads(r["labels_json"]),
                    "level": r["level"],
                    "title": r["title"],
                    "section_num": r["section_num"],
                    "symbol_name": r["symbol_name"],
                    "qualified_name": r["qualified_name"],
                    "parent_id": r["parent_id"],
                    "page_start": r["page_start"],
                    "page_end": r["page_end"],
                    "badges": json.loads(r["badges_json"]),
                    "param_types": json.loads(r["param_types_json"]),
                    "return_types": json.loads(r["return_types_json"]),
                    "default_value": r["default_value"],
                    "settable": bool(r["settable"]),
                    "positional": bool(r["positional"]),
                    "required": bool(r["required"]),
                    "variadic": bool(r["variadic"]),
                    "signature": r["signature"],
                    "summary": r["summary"],
                    "content": r["content"],
                }
            )

        edges: list[dict[str, Any]] = []
        for r in conn.execute("SELECT * FROM edges").fetchall():
            edges.append(
                {
                    "source_id": r["source_id"],
                    "target_id": r["target_id"],
                    "rel_type": r["rel_type"],
                    "order": r["ord"],
                    "count": r["cnt"],
                    "required": None if r["required"] is None else bool(r["required"]),
                    "positional": None if r["positional"] is None else bool(r["positional"]),
                    "settable": None if r["settable"] is None else bool(r["settable"]),
                    "variadic": None if r["variadic"] is None else bool(r["variadic"]),
                }
            )
        return nodes, edges
    finally:
        conn.close()


def load_into_neo4j(
    data_path: Path,
    uri: str,
    user: str,
    password: str,
    database: str = "neo4j",
    clear: bool = False,
    batch_size: int = 250,
) -> dict[str, Any]:
    nodes, edges = _load_graph_data(data_path)

    driver = GraphDatabase.driver(uri, auth=(user, password))
    try:
        driver.verify_connectivity()
        with driver.session(database=database) as session:
            if clear:
                print("Clearing existing :DocNode graph...")
                while True:
                    res = session.run(
                        "MATCH (n:DocNode) WITH n LIMIT 1000 DETACH DELETE n RETURN count(n) AS deleted"
                    ).single()
                    if not res or res["deleted"] == 0:
                        break

            print("Applying schema constraints and indexes...")
            for stmt in SCHEMA_STATEMENTS:
                session.run(stmt).consume()

            grouped_nodes: dict[tuple[str, ...], list[dict[str, Any]]] = defaultdict(list)
            for n in nodes:
                lbls = tuple(sorted(set(n.get("labels") or ["DocNode"])))
                props = {
                    "kind": n["kind"],
                    "level": n["level"],
                    "title": n["title"],
                    "section_num": n["section_num"],
                    "symbol_name": n["symbol_name"],
                    "qualified_name": n["qualified_name"],
                    "parent_id": n["parent_id"],
                    "page_start": n["page_start"],
                    "page_end": n["page_end"],
                    "badges": n.get("badges", []),
                    "param_types": n.get("param_types", []),
                    "return_types": n.get("return_types", []),
                    "default_value": n.get("default_value"),
                    "settable": bool(n.get("settable", False)),
                    "positional": bool(n.get("positional", False)),
                    "required": bool(n.get("required", False)),
                    "variadic": bool(n.get("variadic", False)),
                    "signature": n.get("signature"),
                    "summary": n.get("summary", ""),
                    "content": n.get("content", ""),
                }
                grouped_nodes[lbls].append({"id": n["id"], "props": props})

            print(f"Loading {len(nodes)} nodes across {len(grouped_nodes)} label groups...")
            for lbls, group in grouped_nodes.items():
                label_clause = "".join(f":{lbl}" for lbl in lbls if lbl != "DocNode")
                cypher = (
                    f"UNWIND $batch AS row "
                    f"MERGE (n:DocNode {{id: row.id}}) "
                    f"{f'SET n{label_clause} ' if label_clause else ''}"
                    f"SET n += row.props"
                )
                for chunk in _chunks(group, batch_size):
                    session.run(cypher, batch=chunk).consume()

            grouped_edges: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for e in edges:
                props: dict[str, Any] = {}
                if e.get("order") is not None:
                    props["order"] = e["order"]
                if e.get("count") is not None:
                    props["count"] = e["count"]
                for flag in ("required", "positional", "settable", "variadic"):
                    if e.get(flag) is not None:
                        props[flag] = bool(e[flag])
                grouped_edges[e["rel_type"]].append(
                    {
                        "source_id": e["source_id"],
                        "target_id": e["target_id"],
                        "props": props,
                    }
                )

            print(f"Loading {len(edges)} edges across {len(grouped_edges)} relationship types...")
            for rel_type, group in grouped_edges.items():
                cypher = (
                    f"UNWIND $batch AS row "
                    f"MATCH (a:DocNode {{id: row.source_id}}), (b:DocNode {{id: row.target_id}}) "
                    f"MERGE (a)-[r:{rel_type}]->(b) "
                    f"SET r += row.props"
                )
                for chunk in _chunks(group, batch_size):
                    session.run(cypher, batch=chunk).consume()

            node_cnt = session.run("MATCH (n:DocNode) RETURN count(n) AS c").single()["c"]
            edge_cnt = session.run("MATCH (:DocNode)-[r]->(:DocNode) RETURN count(r) AS c").single()["c"]
            kind_rows = session.run(
                "MATCH (n:DocNode) RETURN n.kind AS kind, count(n) AS cnt ORDER BY cnt DESC"
            ).data()
            rel_rows = session.run(
                "MATCH (:DocNode)-[r]->(:DocNode) RETURN type(r) AS rel, count(r) AS cnt ORDER BY cnt DESC"
            ).data()
            return {
                "uri": uri,
                "database": database,
                "nodes": node_cnt,
                "edges": edge_cnt,
                "by_kind": kind_rows,
                "by_rel": rel_rows,
            }
    finally:
        driver.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Load Typst Documentation Knowledge Graph into a running Neo4j instance via Bolt."
    )
    parser.add_argument(
        "--data",
        type=Path,
        default=DEFAULT_DATA_PATH,
        help="Path to typst_graph.db or typst_graph.json (default: data/typst_graph.db)",
    )
    parser.add_argument("--uri", default=os.getenv("NEO4J_URI", "bolt://localhost:7687"), help="Neo4j Bolt URI")
    parser.add_argument("--user", default=os.getenv("NEO4J_USER", "neo4j"), help="Neo4j username")
    parser.add_argument("--password", default=os.getenv("NEO4J_PASSWORD"), help="Neo4j password (or NEO4J_PASSWORD env)")
    parser.add_argument("--database", default=os.getenv("NEO4J_DATABASE", "neo4j"), help="Neo4j database name")
    parser.add_argument("--clear", action="store_true", help="Clear existing :DocNode data before importing")
    parser.add_argument("--batch-size", type=int, default=250, help="Batch size for UNWIND imports")
    args = parser.parse_args()

    if not args.password:
        print(
            "Error: Neo4j password is required. Pass --password <pwd> or set NEO4J_PASSWORD.",
            file=sys.stderr,
        )
        sys.exit(2)

    try:
        stats = load_into_neo4j(
            data_path=args.data,
            uri=args.uri,
            user=args.user,
            password=args.password,
            database=args.database,
            clear=args.clear,
            batch_size=args.batch_size,
        )
    except ServiceUnavailable as exc:
        print(
            f"Error: Could not connect to Neo4j at {args.uri}.\n"
            f"Make sure Neo4j Desktop or Docker container is running and listening on {args.uri}.\n"
            f"Details: {exc}",
            file=sys.stderr,
        )
        sys.exit(1)
    except AuthError as exc:
        print(f"Error: Authentication failed for user '{args.user}' at {args.uri}: {exc}", file=sys.stderr)
        sys.exit(1)
    except Neo4jError as exc:
        print(f"Neo4j error: {exc}", file=sys.stderr)
        sys.exit(1)

    print("=== Neo4j Import Complete ===")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
