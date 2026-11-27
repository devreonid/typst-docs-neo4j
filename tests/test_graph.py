"""Test suite for Typst 0.15.1 Documentation Knowledge Graph & MCP Server."""

from __future__ import annotations

import asyncio
import csv
import sqlite3
from pathlib import Path

from typst_docs_neo4j import mcp_server
from typst_docs_neo4j.graph_store import SQLiteStore, get_store
from typst_docs_neo4j.load_neo4j import _load_graph_data

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "data"
NEO4J_DIR = DATA_DIR / "neo4j"
DB_PATH = DATA_DIR / "typst_graph.db"


def test_sqlite_store_stats_and_parameter_coverage() -> None:
    store = SQLiteStore(DB_PATH)
    stats = store.get_stats()
    assert stats["backend"] == "sqlite"
    assert stats["node_count"] >= 2700
    assert stats["edge_count"] >= 11000
    assert stats["nodes_by_kind"]["Element"] >= 100
    assert stats["nodes_by_kind"]["Type"] >= 35
    assert stats["edges_by_type"]["REFERENCES"] >= 6000
    assert stats["edges_by_type"]["ACCEPTS_TYPE"] >= 900

    conn = sqlite3.connect(str(DB_PATH))
    try:
        total_params = conn.execute("SELECT count(*) FROM nodes WHERE kind = 'Parameter'").fetchone()[0]
        typed_params = conn.execute(
            "SELECT count(*) FROM nodes WHERE kind = 'Parameter' AND param_types_json <> '[]'"
        ).fetchone()[0]
        assert total_params > 400
        assert typed_params / total_params > 0.95
    finally:
        conn.close()


def test_heading_symbol_context() -> None:
    store = get_store()
    ctx = store.get_symbol_context("heading", include_content=False)
    assert ctx["found"] is True
    assert ctx["node"]["kind"] == "Element"
    assert ctx["node"]["section_num"] == "3.6.10"

    p_names = [p["name"] for p in ctx["parameters"]]
    for expected in ("level", "depth", "offset", "numbering", "supplement", "outlined", "bookmarked", "hanging-indent", "body"):
        assert expected in p_names

    lvl = next(p for p in ctx["parameters"] if p["name"] == "level")
    assert set(lvl["types"]) == {"auto", "int"}
    assert lvl["settable"] is True
    assert lvl["default"] == "auto"

    ref_targets = {r["symbol_name"] or r["title"] for r in ctx["references_out"]}
    assert "outline" in ref_targets
    assert "title" in ref_targets


def test_array_methods_and_type_queries() -> None:
    store = get_store()
    arr = store.get_symbol_context("array", include_content=False)
    assert arr["found"] is True
    assert arr["node"]["kind"] == "Type"
    m_names = {m["name"] for m in arr["definitions"]}
    assert {"len", "first", "last", "at", "push", "pop", "map", "filter"}.issubset(m_names)

    grad = store.find_by_type("gradient", role="accepts", limit=50)
    owners = {item["owner_qname"] for item in grad["accepted_by"]}
    assert {"text", "rect", "circle", "table", "box"}.issubset(owners)


def test_settable_params_search_traverse_and_section() -> None:
    store = get_store()

    sp_h = store.find_settable_params("heading")
    sp_t = store.find_settable_params("text")
    assert sp_h["found"] is True and len(sp_h["settable_parameters"]) >= 7
    assert sp_t["found"] is True and len(sp_t["settable_parameters"]) >= 10

    hits = store.search_docs("show rule styling", limit=5)
    assert any(h["section_num"] in ("3.2", "3.2.2") for h in hits[:3])

    tr = store.traverse_related("heading", hops=2, limit=15)
    assert tr["found"] is True and len(tr["related_nodes"]) > 0

    sec = store.get_section_content("3.2.2")
    assert sec["found"] is True and "Show rules" in sec["section"]["title"]


def test_neo4j_bundle_and_sqlite_loader() -> None:
    with (NEO4J_DIR / "nodes.csv").open(encoding="utf-8", newline="") as f:
        csv_nodes = sum(1 for _ in csv.reader(f)) - 1
    with (NEO4J_DIR / "edges.csv").open(encoding="utf-8", newline="") as f:
        csv_edges = sum(1 for _ in csv.reader(f)) - 1

    nodes, edges = _load_graph_data(DB_PATH)
    assert len(nodes) == csv_nodes
    assert len(edges) == csv_edges
    assert any(n["id"] == "3.6.10" and n["kind"] == "Element" for n in nodes)

    for cypher_file in (
        NEO4J_DIR / "schema.cypher",
        NEO4J_DIR / "import_csv.cypher",
        REPO_ROOT / "queries" / "examples.cypher",
    ):
        assert cypher_file.exists()
        assert len(cypher_file.read_text(encoding="utf-8")) > 100


def test_mcp_server_tools() -> None:
    async def _run() -> None:
        tools = await mcp_server.mcp.list_tools()
        names = {t.name for t in tools}
        assert names == {
            "search_typst_docs",
            "get_symbol_context",
            "find_by_type",
            "find_settable_params",
            "traverse_related",
            "get_section_content",
            "graph_stats",
        }
        await mcp_server.mcp.call_tool("graph_stats", {})
        await mcp_server.mcp.call_tool("get_symbol_context", {"symbol": "heading", "include_content": False})

    asyncio.run(_run())


def test_benchmark_artifacts_and_advantage() -> None:
    import json

    res_path = REPO_ROOT / "benchmarks" / "results.json"
    md_path = REPO_ROOT / "benchmarks" / "RESULTS.md"
    assert res_path.exists() and md_path.exists()
    data = json.loads(res_path.read_text(encoding="utf-8"))
    by_method = {row["method"]: row for row in data["summary"]}
    assert by_method["Graph + MCP Oracle (SQLite)"]["avg_recall_pct"] == 100.0
    assert by_method["Graph + MCP Auto-Routed (SQLite)"]["avg_recall_pct"] >= 95.0
    for baseline in (
        "Chunk BM25 (Top-5)",
        "Chunk BM25 (Top-15)",
        "Dense Vector bge-small (Top-5)",
        "Dense Vector bge-small (Top-15)",
        "Hybrid BM25+Vector RRF (Top-5)",
        "Hybrid BM25+Vector RRF (Top-15)",
    ):
        assert by_method["Graph + MCP Auto-Routed (SQLite)"]["avg_recall_pct"] > by_method[baseline]["avg_recall_pct"]
