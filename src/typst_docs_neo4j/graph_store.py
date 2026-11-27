"""Dual-backend graph store (Neo4j Bolt + local SQLite FTS5 mirror) for Typst docs."""

from __future__ import annotations

import json
import os
import re
import socket
import sqlite3
from collections import deque
from pathlib import Path
from typing import Any, Protocol

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "typst_graph.db"

SYMBOL_KINDS = ("Element", "Type", "Function", "Module", "Method", "Parameter")


class GraphStore(Protocol):
    backend_name: str

    def search_docs(self, query: str, kind: str | None = None, limit: int = 10) -> list[dict[str, Any]]: ...
    def get_symbol_context(self, symbol: str, include_content: bool = True, max_refs: int = 15) -> dict[str, Any]: ...
    def find_by_type(self, type_name: str, role: str = "both", limit: int = 30) -> dict[str, Any]: ...
    def find_settable_params(self, element_name: str) -> dict[str, Any]: ...
    def traverse_related(self, node_id_or_symbol: str, hops: int = 2, limit: int = 25) -> dict[str, Any]: ...
    def get_section_content(self, section_num_or_id: str) -> dict[str, Any]: ...
    def get_stats(self) -> dict[str, Any]: ...


def _row_to_node_dict(row: sqlite3.Row, include_content: bool = False) -> dict[str, Any]:
    d = {
        "id": row["id"],
        "kind": row["kind"],
        "labels": json.loads(row["labels_json"]),
        "level": row["level"],
        "title": row["title"],
        "section_num": row["section_num"],
        "symbol_name": row["symbol_name"],
        "qualified_name": row["qualified_name"],
        "parent_id": row["parent_id"],
        "page_start": row["page_start"],
        "page_end": row["page_end"],
        "badges": json.loads(row["badges_json"]),
        "param_types": json.loads(row["param_types_json"]),
        "return_types": json.loads(row["return_types_json"]),
        "default_value": row["default_value"],
        "settable": bool(row["settable"]),
        "positional": bool(row["positional"]),
        "required": bool(row["required"]),
        "variadic": bool(row["variadic"]),
        "signature": row["signature"],
        "summary": row["summary"],
    }
    if include_content:
        d["content"] = row["content"]
    return d


def _fts_query_string(query: str) -> str:
    tokens = re.findall(r"[a-zA-Z0-9_-]+", query)
    if not tokens:
        return ""
    quoted = [f'"{t}"' for t in tokens]
    return " AND ".join(quoted) if len(quoted) <= 4 else " OR ".join(quoted)


class SQLiteStore:
    backend_name = "sqlite"

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or Path(os.getenv("TYPST_GRAPH_DB", str(DEFAULT_DB_PATH)))
        if not self.db_path.exists():
            raise FileNotFoundError(
                f"SQLite graph DB not found at {self.db_path}. Run `uv run typst-extract` first."
            )

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _resolve_node(self, conn: sqlite3.Connection, identifier: str) -> sqlite3.Row | None:
        key = identifier.strip()
        row = conn.execute(
            "SELECT * FROM nodes WHERE id = ? OR section_num = ? LIMIT 1", (key, key)
        ).fetchone()
        if row:
            return row
        row = conn.execute(
            """
            SELECT * FROM nodes
            WHERE lower(qualified_name) = lower(?)
            ORDER BY CASE kind
                WHEN 'Element' THEN 1
                WHEN 'Type' THEN 2
                WHEN 'Function' THEN 3
                WHEN 'Module' THEN 4
                WHEN 'Method' THEN 5
                WHEN 'Parameter' THEN 6
                ELSE 7 END
            LIMIT 1
            """,
            (key,),
        ).fetchone()
        if row:
            return row
        row = conn.execute(
            """
            SELECT * FROM nodes
            WHERE lower(symbol_name) = lower(?)
            ORDER BY CASE kind
                WHEN 'Element' THEN 1
                WHEN 'Type' THEN 2
                WHEN 'Function' THEN 3
                WHEN 'Module' THEN 4
                WHEN 'Method' THEN 5
                WHEN 'Parameter' THEN 6
                ELSE 7 END, level ASC
            LIMIT 1
            """,
            (key,),
        ).fetchone()
        if row:
            return row
        return conn.execute(
            "SELECT * FROM nodes WHERE lower(title) = lower(?) ORDER BY level ASC LIMIT 1",
            (key,),
        ).fetchone()

    def search_docs(self, query: str, kind: str | None = None, limit: int = 10) -> list[dict[str, Any]]:
        q = query.strip()
        if not q:
            return []
        with self._connect() as conn:
            results: list[dict[str, Any]] = []
            seen: set[str] = set()

            exact_sql = """
                SELECT * FROM nodes
                WHERE (lower(qualified_name) = lower(?) OR lower(symbol_name) = lower(?) OR section_num = ?)
            """
            params: list[Any] = [q, q, q]
            if kind:
                exact_sql += " AND kind = ?"
                params.append(kind)
            exact_sql += " ORDER BY level ASC LIMIT ?"
            params.append(limit)
            for r in conn.execute(exact_sql, params).fetchall():
                d = _row_to_node_dict(r, include_content=False)
                d["score"] = 100.0
                results.append(d)
                seen.add(r["id"])

            fts_q = _fts_query_string(q)
            wants_changelog = any(w in q.lower() for w in ("changelog", "0.15", "0.14", "0.13", "0.12", "0.11"))
            if fts_q and len(results) < limit:
                fts_sql = """
                    SELECT n.*,
                           (-bm25(nodes_fts, 3.0, 5.0, 6.0, 2.0, 1.0))
                           + CASE
                               WHEN n.kind IN ('Element', 'Type', 'Function', 'Module', 'LanguageSection') THEN 4.0
                               WHEN n.kind IN ('Guide', 'Tutorial', 'Category', 'Method') THEN 2.5
                               WHEN n.id LIKE '3.%' AND n.level <= 3 THEN 4.0
                               WHEN n.id LIKE '3.%' THEN 1.0
                               WHEN (n.kind = 'ChangelogVersion' OR n.id LIKE '5:%') AND ? = 0 THEN -5.0
                               ELSE 0.0
                             END AS adj_score
                    FROM nodes_fts
                    JOIN nodes n ON n.id = nodes_fts.id
                    WHERE nodes_fts MATCH ?
                """
                fts_params: list[Any] = [1 if wants_changelog else 0, fts_q]
                if kind:
                    fts_sql += " AND n.kind = ?"
                    fts_params.append(kind)
                fts_sql += " ORDER BY adj_score DESC LIMIT ?"
                fts_params.append(limit * 3)
                try:
                    for r in conn.execute(fts_sql, fts_params).fetchall():
                        if r["id"] in seen:
                            continue
                        d = _row_to_node_dict(r, include_content=False)
                        d["score"] = round(float(r["adj_score"]), 4)
                        results.append(d)
                        seen.add(r["id"])
                        if len(results) >= limit:
                            break
                except sqlite3.OperationalError:
                    pass

            if len(results) < limit:
                like_pat = f"%{q}%"
                like_sql = """
                    SELECT * FROM nodes
                    WHERE (title LIKE ? OR symbol_name LIKE ? OR qualified_name LIKE ? OR summary LIKE ?)
                """
                lparams: list[Any] = [like_pat, like_pat, like_pat, like_pat]
                if kind:
                    like_sql += " AND kind = ?"
                    lparams.append(kind)
                like_sql += " ORDER BY level ASC LIMIT ?"
                lparams.append(limit)
                for r in conn.execute(like_sql, lparams).fetchall():
                    if r["id"] in seen:
                        continue
                    d = _row_to_node_dict(r, include_content=False)
                    d["score"] = 0.5
                    results.append(d)
                    seen.add(r["id"])
                    if len(results) >= limit:
                        break

            return results[:limit]

    def get_symbol_context(self, symbol: str, include_content: bool = True, max_refs: int = 15) -> dict[str, Any]:
        with self._connect() as conn:
            row = self._resolve_node(conn, symbol)
            if not row:
                return {"found": False, "query": symbol, "suggestions": self.search_docs(symbol, limit=5)}

            nid = row["id"]
            node = _row_to_node_dict(row, include_content=include_content)

            parent = None
            if row["parent_id"]:
                prow = conn.execute("SELECT * FROM nodes WHERE id = ?", (row["parent_id"],)).fetchone()
                if prow:
                    parent = {
                        "id": prow["id"],
                        "kind": prow["kind"],
                        "title": prow["title"],
                        "qualified_name": prow["qualified_name"],
                        "section_num": prow["section_num"],
                    }

            param_rows = conn.execute(
                """
                SELECT n.*, e.ord
                FROM edges e JOIN nodes n ON n.id = e.target_id
                WHERE e.source_id = ? AND e.rel_type = 'HAS_PARAMETER'
                ORDER BY e.ord ASC
                """,
                (nid,),
            ).fetchall()
            parameters = [
                {
                    "id": pr["id"],
                    "name": pr["symbol_name"],
                    "qualified_name": pr["qualified_name"],
                    "types": json.loads(pr["param_types_json"]),
                    "default": pr["default_value"],
                    "settable": bool(pr["settable"]),
                    "positional": bool(pr["positional"]),
                    "required": bool(pr["required"]),
                    "variadic": bool(pr["variadic"]),
                    "summary": pr["summary"],
                }
                for pr in param_rows
            ]

            method_rows = conn.execute(
                """
                SELECT n.*, e.rel_type
                FROM edges e JOIN nodes n ON n.id = e.target_id
                WHERE e.source_id = ? AND e.rel_type IN ('HAS_METHOD', 'DEFINES')
                ORDER BY n.section_num ASC
                """,
                (nid,),
            ).fetchall()
            definitions = [
                {
                    "id": mr["id"],
                    "rel_type": mr["rel_type"],
                    "kind": mr["kind"],
                    "name": mr["symbol_name"],
                    "qualified_name": mr["qualified_name"],
                    "signature": mr["signature"],
                    "return_types": json.loads(mr["return_types_json"]),
                    "summary": mr["summary"],
                }
                for mr in method_rows
            ]

            ret_rows = conn.execute(
                """
                SELECT n.id, n.symbol_name, n.title
                FROM edges e JOIN nodes n ON n.id = e.target_id
                WHERE e.source_id = ? AND e.rel_type = 'RETURNS_TYPE'
                """,
                (nid,),
            ).fetchall()

            subtree_ids = [nid] + [
                r["id"] for r in conn.execute("SELECT id FROM nodes WHERE id LIKE ?", (f"{nid}/%",)).fetchall()
            ]
            placeholders = ",".join("?" for _ in subtree_ids)
            out_refs = conn.execute(
                f"""
                SELECT n.id, n.kind, n.title, n.symbol_name, n.qualified_name, n.section_num, SUM(e.cnt) AS weight
                FROM edges e JOIN nodes n ON n.id = e.target_id
                WHERE e.source_id IN ({placeholders})
                  AND e.rel_type = 'REFERENCES'
                  AND e.target_id NOT IN ({placeholders})
                GROUP BY n.id
                ORDER BY weight DESC
                LIMIT ?
                """,
                (*subtree_ids, *subtree_ids, max_refs),
            ).fetchall()

            in_refs = conn.execute(
                f"""
                SELECT n.id, n.kind, n.title, n.symbol_name, n.qualified_name, n.section_num, SUM(e.cnt) AS weight
                FROM edges e JOIN nodes n ON n.id = e.source_id
                WHERE e.target_id IN ({placeholders})
                  AND e.rel_type = 'REFERENCES'
                  AND e.source_id NOT IN ({placeholders})
                GROUP BY n.id
                ORDER BY weight DESC
                LIMIT ?
                """,
                (*subtree_ids, *subtree_ids, max_refs),
            ).fetchall()

            return {
                "found": True,
                "backend": self.backend_name,
                "node": node,
                "parent": parent,
                "parameters": parameters,
                "definitions": definitions,
                "returns": [dict(r) for r in ret_rows],
                "references_out": [dict(r) for r in out_refs],
                "referenced_by": [dict(r) for r in in_refs],
            }

    def find_by_type(self, type_name: str, role: str = "both", limit: int = 30) -> dict[str, Any]:
        tname = type_name.strip().lower()
        with self._connect() as conn:
            t_node = self._resolve_node(conn, tname)
            acceptors: list[dict[str, Any]] = []
            returners: list[dict[str, Any]] = []

            if role in ("accepts", "both"):
                rows = conn.execute(
                    """
                    SELECT owner.id AS owner_id, owner.kind AS owner_kind, owner.title AS owner_title,
                           owner.symbol_name AS owner_symbol, owner.qualified_name AS owner_qname,
                           owner.section_num AS owner_sec,
                           p.symbol_name AS param_name, p.settable AS settable, p.default_value AS default_value
                    FROM nodes t
                    JOIN edges ea ON ea.target_id = t.id AND ea.rel_type = 'ACCEPTS_TYPE'
                    JOIN nodes p ON p.id = ea.source_id
                    JOIN edges ep ON ep.target_id = p.id AND ep.rel_type = 'HAS_PARAMETER'
                    JOIN nodes owner ON owner.id = ep.source_id
                    WHERE lower(t.symbol_name) = ? AND t.kind = 'Type'
                    ORDER BY owner.kind ASC, owner.qualified_name ASC
                    LIMIT ?
                    """,
                    (tname, limit),
                ).fetchall()
                acceptors = [dict(r) for r in rows]

            if role in ("returns", "both"):
                rows = conn.execute(
                    """
                    SELECT owner.id AS owner_id, owner.kind AS owner_kind, owner.title AS owner_title,
                           owner.symbol_name AS owner_symbol, owner.qualified_name AS owner_qname,
                           owner.section_num AS owner_sec, owner.signature AS signature
                    FROM nodes t
                    JOIN edges er ON er.target_id = t.id AND er.rel_type = 'RETURNS_TYPE'
                    JOIN nodes owner ON owner.id = er.source_id
                    WHERE lower(t.symbol_name) = ? AND t.kind = 'Type'
                    ORDER BY owner.kind ASC, owner.qualified_name ASC
                    LIMIT ?
                    """,
                    (tname, limit),
                ).fetchall()
                returners = [dict(r) for r in rows]

            return {
                "backend": self.backend_name,
                "type_name": tname,
                "type_node": _row_to_node_dict(t_node, include_content=False) if t_node else None,
                "accepted_by": acceptors,
                "returned_by": returners,
            }

    def find_settable_params(self, element_name: str) -> dict[str, Any]:
        with self._connect() as conn:
            row = self._resolve_node(conn, element_name)
            if not row:
                return {"found": False, "query": element_name}
            prows = conn.execute(
                """
                SELECT n.*
                FROM edges e JOIN nodes n ON n.id = e.target_id
                WHERE e.source_id = ? AND e.rel_type = 'HAS_PARAMETER' AND n.settable = 1
                ORDER BY e.ord ASC
                """,
                (row["id"],),
            ).fetchall()
            return {
                "found": True,
                "backend": self.backend_name,
                "element": {
                    "id": row["id"],
                    "kind": row["kind"],
                    "qualified_name": row["qualified_name"],
                    "section_num": row["section_num"],
                },
                "settable_parameters": [
                    {
                        "name": pr["symbol_name"],
                        "types": json.loads(pr["param_types_json"]),
                        "default": pr["default_value"],
                        "summary": pr["summary"],
                    }
                    for pr in prows
                ],
            }

    def traverse_related(self, node_id_or_symbol: str, hops: int = 2, limit: int = 25) -> dict[str, Any]:
        hops = max(1, min(hops, 3))
        allowed_rels = ("REFERENCES", "ACCEPTS_TYPE", "RETURNS_TYPE", "HAS_METHOD", "DEFINES", "HAS_PARAMETER")
        placeholders = ",".join("?" for _ in allowed_rels)

        with self._connect() as conn:
            start = self._resolve_node(conn, node_id_or_symbol)
            if not start:
                return {"found": False, "query": node_id_or_symbol}

            start_id = start["id"]
            visited: dict[str, int] = {start_id: 0}
            queue: deque[tuple[str, int]] = deque([(start_id, 0)])
            discovered_edges: list[dict[str, Any]] = []

            while queue:
                cur_id, depth = queue.popleft()
                if depth >= hops:
                    continue
                rows = conn.execute(
                    f"""
                    SELECT e.source_id, e.target_id, e.rel_type, e.cnt,
                           n.id AS n_id, n.kind AS n_kind, n.title AS n_title,
                           n.symbol_name AS n_symbol, n.qualified_name AS n_qname, n.section_num AS n_sec
                    FROM edges e
                    JOIN nodes n ON n.id = e.target_id
                    WHERE e.source_id = ? AND e.rel_type IN ({placeholders})
                    ORDER BY COALESCE(e.cnt, 1) DESC, n.level ASC
                    LIMIT ?
                    """,
                    (cur_id, *allowed_rels, limit),
                ).fetchall()
                for r in rows:
                    discovered_edges.append(
                        {
                            "from": r["source_id"],
                            "to": r["target_id"],
                            "rel_type": r["rel_type"],
                            "count": r["cnt"],
                            "target_kind": r["n_kind"],
                            "target_label": r["n_qname"] or r["n_symbol"] or r["n_title"],
                            "depth": depth + 1,
                        }
                    )
                    nid = r["n_id"]
                    if nid not in visited:
                        visited[nid] = depth + 1
                        queue.append((nid, depth + 1))
                    if len(visited) >= limit + 1:
                        break
                if len(visited) >= limit + 1:
                    break

            related_ids = [nid for nid in visited if nid != start_id]
            nodes_out: list[dict[str, Any]] = []
            if related_ids:
                n_ph = ",".join("?" for _ in related_ids)
                for r in conn.execute(f"SELECT * FROM nodes WHERE id IN ({n_ph})", related_ids).fetchall():
                    d = _row_to_node_dict(r, include_content=False)
                    d["hop_distance"] = visited[r["id"]]
                    nodes_out.append(d)
                nodes_out.sort(key=lambda x: (x["hop_distance"], x["section_num"]))

            return {
                "found": True,
                "backend": self.backend_name,
                "start": _row_to_node_dict(start, include_content=False),
                "hops": hops,
                "related_nodes": nodes_out[:limit],
                "edges": discovered_edges[: limit * 2],
            }

    def get_section_content(self, section_num_or_id: str) -> dict[str, Any]:
        with self._connect() as conn:
            row = self._resolve_node(conn, section_num_or_id)
            if not row:
                return {"found": False, "query": section_num_or_id}
            children = conn.execute(
                """
                SELECT n.id, n.kind, n.title, n.section_num, n.symbol_name, n.qualified_name
                FROM edges e JOIN nodes n ON n.id = e.target_id
                WHERE e.source_id = ? AND e.rel_type = 'HAS_CHILD'
                ORDER BY e.ord ASC
                """,
                (row["id"],),
            ).fetchall()
            return {
                "found": True,
                "backend": self.backend_name,
                "section": _row_to_node_dict(row, include_content=True),
                "children": [dict(c) for c in children],
            }

    def get_stats(self) -> dict[str, Any]:
        with self._connect() as conn:
            meta = {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM metadata").fetchall()}
            kinds = conn.execute("SELECT kind, count(*) AS cnt FROM nodes GROUP BY kind ORDER BY cnt DESC").fetchall()
            rels = conn.execute("SELECT rel_type, count(*) AS cnt FROM edges GROUP BY rel_type ORDER BY cnt DESC").fetchall()
            return {
                "backend": self.backend_name,
                "db_path": str(self.db_path),
                "title": meta.get("title", "Typst Documentation"),
                "pages": int(meta.get("pages", 0)),
                "node_count": int(meta.get("node_count", 0)),
                "edge_count": int(meta.get("edge_count", 0)),
                "nodes_by_kind": {r["kind"]: r["cnt"] for r in kinds},
                "edges_by_type": {r["rel_type"]: r["cnt"] for r in rels},
            }


class Neo4jStore:
    backend_name = "neo4j"

    def __init__(self, uri: str, user: str, password: str, database: str = "neo4j") -> None:
        from neo4j import GraphDatabase

        self.uri = uri
        self.database = database
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self.driver.verify_connectivity()

    def _run(self, cypher: str, **params: Any) -> list[dict[str, Any]]:
        with self.driver.session(database=self.database) as session:
            return session.run(cypher, **params).data()

    @staticmethod
    def _clean_node(props: dict[str, Any], include_content: bool = False) -> dict[str, Any]:
        out = {
            "id": props.get("id"),
            "kind": props.get("kind"),
            "level": props.get("level"),
            "title": props.get("title"),
            "section_num": props.get("section_num"),
            "symbol_name": props.get("symbol_name"),
            "qualified_name": props.get("qualified_name"),
            "parent_id": props.get("parent_id"),
            "page_start": props.get("page_start"),
            "page_end": props.get("page_end"),
            "badges": props.get("badges", []),
            "param_types": props.get("param_types", []),
            "return_types": props.get("return_types", []),
            "default_value": props.get("default_value"),
            "settable": bool(props.get("settable", False)),
            "positional": bool(props.get("positional", False)),
            "required": bool(props.get("required", False)),
            "variadic": bool(props.get("variadic", False)),
            "signature": props.get("signature"),
            "summary": props.get("summary", ""),
        }
        if include_content:
            out["content"] = props.get("content", "")
        return out

    def _resolve_node(self, identifier: str) -> dict[str, Any] | None:
        key = identifier.strip()
        rows = self._run(
            """
            MATCH (n:DocNode)
            WHERE n.id = $key OR n.section_num = $key
               OR toLower(n.qualified_name) = toLower($key)
               OR toLower(n.symbol_name) = toLower($key)
               OR toLower(n.title) = toLower($key)
            WITH n,
              CASE
                WHEN n.id = $key OR n.section_num = $key THEN 0
                WHEN toLower(n.qualified_name) = toLower($key) THEN 1
                WHEN toLower(n.symbol_name) = toLower($key) THEN 2
                ELSE 3
              END AS match_prio,
              CASE n.kind
                WHEN 'Element' THEN 1
                WHEN 'Type' THEN 2
                WHEN 'Function' THEN 3
                WHEN 'Module' THEN 4
                WHEN 'Method' THEN 5
                WHEN 'Parameter' THEN 6
                ELSE 7
              END AS kind_prio
            ORDER BY match_prio ASC, kind_prio ASC, n.level ASC
            LIMIT 1
            RETURN properties(n) AS props
            """,
            key=key,
        )
        return rows[0]["props"] if rows else None

    def search_docs(self, query: str, kind: str | None = None, limit: int = 10) -> list[dict[str, Any]]:
        q = query.strip()
        if not q:
            return []
        wants_changelog = any(w in q.lower() for w in ("changelog", "0.15", "0.14", "0.13", "0.12", "0.11"))
        rows = self._run(
            """
            CALL db.index.fulltext.queryNodes('typst_doc_fulltext', $q) YIELD node, score
            WHERE ($kind IS NULL OR node.kind = $kind)
            WITH node,
                 score + CASE
                   WHEN toLower(node.qualified_name) = toLower($raw) THEN 50.0
                   WHEN toLower(node.symbol_name) = toLower($raw) THEN 40.0
                   WHEN node.kind IN ['Element', 'Type', 'Function', 'Module', 'LanguageSection'] THEN 4.0
                   WHEN node.kind IN ['Guide', 'Tutorial', 'Category', 'Method'] THEN 2.5
                   WHEN node.id STARTS WITH '3.' AND node.level <= 3 THEN 4.0
                   WHEN node.id STARTS WITH '3.' THEN 1.0
                   WHEN (node.kind = 'ChangelogVersion' OR node.id STARTS WITH '5:') AND $wants_changelog = false THEN -5.0
                   ELSE 0.0
                 END AS boosted
            RETURN properties(node) AS props, boosted AS score
            ORDER BY boosted DESC
            LIMIT $limit
            """,
            q=re.sub(r'[+\-!(){}[\]^"~*?:\\/]', " ", q).strip() or q,
            raw=q,
            kind=kind,
            wants_changelog=wants_changelog,
            limit=limit,
        )
        out = []
        for r in rows:
            d = self._clean_node(r["props"], include_content=False)
            d["score"] = round(float(r["score"]), 4)
            out.append(d)
        return out

    def get_symbol_context(self, symbol: str, include_content: bool = True, max_refs: int = 15) -> dict[str, Any]:
        props = self._resolve_node(symbol)
        if not props:
            return {"found": False, "query": symbol, "suggestions": self.search_docs(symbol, limit=5)}
        nid = props["id"]

        parent_rows = self._run(
            "MATCH (p:DocNode)-[:HAS_CHILD]->(n:DocNode {id: $id}) RETURN p.id AS id, p.kind AS kind, p.title AS title, p.qualified_name AS qualified_name, p.section_num AS section_num LIMIT 1",
            id=nid,
        )
        param_rows = self._run(
            "MATCH (n:DocNode {id: $id})-[e:HAS_PARAMETER]->(p:Parameter) RETURN properties(p) AS props ORDER BY e.order ASC",
            id=nid,
        )
        def_rows = self._run(
            "MATCH (n:DocNode {id: $id})-[r:HAS_METHOD|DEFINES]->(m:DocNode) RETURN type(r) AS rel_type, properties(m) AS props ORDER BY m.section_num ASC",
            id=nid,
        )
        ret_rows = self._run(
            "MATCH (n:DocNode {id: $id})-[:RETURNS_TYPE]->(t:Type) RETURN t.id AS id, t.symbol_name AS symbol_name, t.title AS title",
            id=nid,
        )
        out_refs = self._run(
            """
            MATCH (s:DocNode)-[r:REFERENCES]->(t:DocNode)
            WHERE (s.id = $id OR s.id STARTS WITH $prefix)
              AND NOT (t.id = $id OR t.id STARTS WITH $prefix)
            RETURN t.id AS id, t.kind AS kind, t.title AS title, t.symbol_name AS symbol_name,
                   t.qualified_name AS qualified_name, t.section_num AS section_num, sum(r.count) AS weight
            ORDER BY weight DESC LIMIT $limit
            """,
            id=nid,
            prefix=f"{nid}/",
            limit=max_refs,
        )
        in_refs = self._run(
            """
            MATCH (s:DocNode)-[r:REFERENCES]->(t:DocNode)
            WHERE (t.id = $id OR t.id STARTS WITH $prefix)
              AND NOT (s.id = $id OR s.id STARTS WITH $prefix)
            RETURN s.id AS id, s.kind AS kind, s.title AS title, s.symbol_name AS symbol_name,
                   s.qualified_name AS qualified_name, s.section_num AS section_num, sum(r.count) AS weight
            ORDER BY weight DESC LIMIT $limit
            """,
            id=nid,
            prefix=f"{nid}/",
            limit=max_refs,
        )

        return {
            "found": True,
            "backend": self.backend_name,
            "node": self._clean_node(props, include_content=include_content),
            "parent": parent_rows[0] if parent_rows else None,
            "parameters": [
                {
                    "id": pr["props"]["id"],
                    "name": pr["props"]["symbol_name"],
                    "qualified_name": pr["props"]["qualified_name"],
                    "types": pr["props"].get("param_types", []),
                    "default": pr["props"].get("default_value"),
                    "settable": bool(pr["props"].get("settable", False)),
                    "positional": bool(pr["props"].get("positional", False)),
                    "required": bool(pr["props"].get("required", False)),
                    "variadic": bool(pr["props"].get("variadic", False)),
                    "summary": pr["props"].get("summary", ""),
                }
                for pr in param_rows
            ],
            "definitions": [
                {
                    "id": dr["props"]["id"],
                    "rel_type": dr["rel_type"],
                    "kind": dr["props"]["kind"],
                    "name": dr["props"]["symbol_name"],
                    "qualified_name": dr["props"]["qualified_name"],
                    "signature": dr["props"].get("signature"),
                    "return_types": dr["props"].get("return_types", []),
                    "summary": dr["props"].get("summary", ""),
                }
                for dr in def_rows
            ],
            "returns": ret_rows,
            "references_out": out_refs,
            "referenced_by": in_refs,
        }

    def find_by_type(self, type_name: str, role: str = "both", limit: int = 30) -> dict[str, Any]:
        tname = type_name.strip().lower()
        t_props = self._resolve_node(tname)
        acceptors = []
        returners = []
        if role in ("accepts", "both"):
            acceptors = self._run(
                """
                MATCH (owner:DocNode)-[:HAS_PARAMETER]->(p:Parameter)-[:ACCEPTS_TYPE]->(t:Type)
                WHERE toLower(t.symbol_name) = $tname
                RETURN owner.id AS owner_id, owner.kind AS owner_kind, owner.title AS owner_title,
                       owner.symbol_name AS owner_symbol, owner.qualified_name AS owner_qname,
                       owner.section_num AS owner_sec,
                       p.symbol_name AS param_name, p.settable AS settable, p.default_value AS default_value
                ORDER BY owner.kind ASC, owner.qualified_name ASC LIMIT $limit
                """,
                tname=tname,
                limit=limit,
            )
        if role in ("returns", "both"):
            returners = self._run(
                """
                MATCH (owner:DocNode)-[:RETURNS_TYPE]->(t:Type)
                WHERE toLower(t.symbol_name) = $tname
                RETURN owner.id AS owner_id, owner.kind AS owner_kind, owner.title AS owner_title,
                       owner.symbol_name AS owner_symbol, owner.qualified_name AS owner_qname,
                       owner.section_num AS owner_sec, owner.signature AS signature
                ORDER BY owner.kind ASC, owner.qualified_name ASC LIMIT $limit
                """,
                tname=tname,
                limit=limit,
            )
        return {
            "backend": self.backend_name,
            "type_name": tname,
            "type_node": self._clean_node(t_props, include_content=False) if t_props else None,
            "accepted_by": acceptors,
            "returned_by": returners,
        }

    def find_settable_params(self, element_name: str) -> dict[str, Any]:
        props = self._resolve_node(element_name)
        if not props:
            return {"found": False, "query": element_name}
        rows = self._run(
            """
            MATCH (n:DocNode {id: $id})-[e:HAS_PARAMETER]->(p:Parameter {settable: true})
            RETURN p.symbol_name AS name, p.param_types AS types, p.default_value AS default, p.summary AS summary
            ORDER BY e.order ASC
            """,
            id=props["id"],
        )
        return {
            "found": True,
            "backend": self.backend_name,
            "element": {
                "id": props["id"],
                "kind": props["kind"],
                "qualified_name": props.get("qualified_name"),
                "section_num": props.get("section_num"),
            },
            "settable_parameters": rows,
        }

    def traverse_related(self, node_id_or_symbol: str, hops: int = 2, limit: int = 25) -> dict[str, Any]:
        hops = max(1, min(hops, 3))
        start = self._resolve_node(node_id_or_symbol)
        if not start:
            return {"found": False, "query": node_id_or_symbol}
        rows = self._run(
            f"""
            MATCH path = (s:DocNode {{id: $id}})-[r:REFERENCES|ACCEPTS_TYPE|RETURNS_TYPE|HAS_METHOD|DEFINES|HAS_PARAMETER*1..{hops}]->(t:DocNode)
            WHERE t.id <> s.id
            WITH t, min(length(path)) AS hop_distance
            RETURN properties(t) AS props, hop_distance
            ORDER BY hop_distance ASC, t.section_num ASC
            LIMIT $limit
            """,
            id=start["id"],
            limit=limit,
        )
        related = []
        for r in rows:
            d = self._clean_node(r["props"], include_content=False)
            d["hop_distance"] = r["hop_distance"]
            related.append(d)
        return {
            "found": True,
            "backend": self.backend_name,
            "start": self._clean_node(start, include_content=False),
            "hops": hops,
            "related_nodes": related,
        }

    def get_section_content(self, section_num_or_id: str) -> dict[str, Any]:
        props = self._resolve_node(section_num_or_id)
        if not props:
            return {"found": False, "query": section_num_or_id}
        children = self._run(
            """
            MATCH (n:DocNode {id: $id})-[e:HAS_CHILD]->(c:DocNode)
            RETURN c.id AS id, c.kind AS kind, c.title AS title, c.section_num AS section_num,
                   c.symbol_name AS symbol_name, c.qualified_name AS qualified_name
            ORDER BY e.order ASC
            """,
            id=props["id"],
        )
        return {
            "found": True,
            "backend": self.backend_name,
            "section": self._clean_node(props, include_content=True),
            "children": children,
        }

    def get_stats(self) -> dict[str, Any]:
        tot_n = self._run("MATCH (n:DocNode) RETURN count(n) AS c")[0]["c"]
        tot_e = self._run("MATCH (:DocNode)-[r]->(:DocNode) RETURN count(r) AS c")[0]["c"]
        kinds = self._run("MATCH (n:DocNode) RETURN n.kind AS kind, count(n) AS cnt ORDER BY cnt DESC")
        rels = self._run("MATCH (:DocNode)-[r]->(:DocNode) RETURN type(r) AS rel, count(r) AS cnt ORDER BY cnt DESC")
        return {
            "backend": self.backend_name,
            "uri": self.uri,
            "database": self.database,
            "node_count": tot_n,
            "edge_count": tot_e,
            "nodes_by_kind": {r["kind"]: r["cnt"] for r in kinds},
            "edges_by_type": {r["rel"]: r["cnt"] for r in rels},
        }


def _is_port_open(host: str, port: int, timeout: float = 0.25) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def get_store() -> GraphStore:
    """Return Neo4jStore when configured & reachable, else SQLiteStore."""
    mode = os.getenv("TYPST_GRAPH_BACKEND", "auto").lower()
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD")
    database = os.getenv("NEO4J_DATABASE", "neo4j")

    if mode == "sqlite":
        return SQLiteStore()

    if mode == "neo4j":
        if not password:
            raise RuntimeError("TYPST_GRAPH_BACKEND=neo4j requires NEO4J_PASSWORD to be set.")
        return Neo4jStore(uri=uri, user=user, password=password, database=database)

    if password:
        host_port = uri.replace("bolt://", "").replace("neo4j://", "").split("/")[0]
        host, _, port_str = host_port.partition(":")
        port = int(port_str) if port_str.isdigit() else 7687
        if _is_port_open(host or "localhost", port):
            try:
                return Neo4jStore(uri=uri, user=user, password=password, database=database)
            except Exception:
                pass
    return SQLiteStore()
