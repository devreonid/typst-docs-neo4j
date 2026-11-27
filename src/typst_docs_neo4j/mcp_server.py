"""MCP stdio server exposing Typst 0.15.1 Documentation Knowledge Graph tools."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from mcp.server.mcpserver import MCPServer

from typst_docs_neo4j.graph_store import GraphStore, get_store

mcp = MCPServer(
    "typst-docs-neo4j",
    instructions=(
        "Query the Typst 0.15.1 Documentation Knowledge Graph (backed by Neo4j when running, "
        "or local SQLite FTS5 mirror). Prefer get_symbol_context, find_by_type, and "
        "find_settable_params for exact API signatures, parameter types, defaults, and cross-references."
    ),
)


@lru_cache(maxsize=1)
def _store() -> GraphStore:
    return get_store()


@mcp.tool()
def search_typst_docs(query: str, kind: str | None = None, limit: int = 10) -> list[dict[str, Any]]:
    """Full-text search across Typst 0.15.1 documentation with exact symbol name boosting.

    Args:
        query: Search query (e.g. "show rule styling", "heading", "gradient fill", "bibliography").
        kind: Optional node kind filter: Element, Type, Function, Module, Method, Parameter,
              Category, LanguageSection, Guide, Tutorial, ChangelogVersion, Section.
        limit: Maximum number of results to return (default 10).
    """
    return _store().search_docs(query=query, kind=kind, limit=limit)


@mcp.tool()
def get_symbol_context(
    symbol: str, include_content: bool = True, max_refs: int = 15
) -> dict[str, Any]:
    """Return full graph neighborhood of a Typst symbol (Element, Type, Function, Module, Method).

    Includes node details, parent category/module, all parameters (with accepted types, defaults,
    and Settable/Positional/Required flags), defined methods/functions, return types, and
    cross-references (outgoing REFERENCES and incoming referenced_by).

    Args:
        symbol: Symbol name, qualified name, section number, or node id
                (e.g. "heading", "array", "calc.abs", "html.a", "3.6.10").
        include_content: Whether to include the full documentation text for the symbol.
        max_refs: Maximum outgoing/incoming cross-references to include.
    """
    return _store().get_symbol_context(
        symbol=symbol, include_content=include_content, max_refs=max_refs
    )


@mcp.tool()
def find_by_type(type_name: str, role: str = "both", limit: int = 30) -> dict[str, Any]:
    """Find all Typst functions, elements, and methods that accept or return a given type.

    Args:
        type_name: Canonical Typst type name (e.g. "gradient", "color", "length", "content", "str", "array").
        role: Filter direction: "accepts", "returns", or "both" (default "both").
        limit: Maximum entries per direction (default 30).
    """
    return _store().find_by_type(type_name=type_name, role=role, limit=limit)


@mcp.tool()
def find_settable_params(element_name: str) -> dict[str, Any]:
    """List all Settable parameters (usable with `#set element(...)`) for a Typst element.

    Args:
        element_name: Element name or section number (e.g. "heading", "text", "page", "par", "table").
    """
    return _store().find_settable_params(element_name=element_name)


@mcp.tool()
def traverse_related(node_id_or_symbol: str, hops: int = 2, limit: int = 25) -> dict[str, Any]:
    """Traverse multi-hop semantic relationships from a Typst symbol or section.

    Follows REFERENCES, ACCEPTS_TYPE, RETURNS_TYPE, HAS_METHOD, DEFINES, and HAS_PARAMETER edges.

    Args:
        node_id_or_symbol: Starting symbol, qualified name, section number, or node id.
        hops: Traversal depth from 1 to 3 (default 2).
        limit: Maximum related nodes to return (default 25).
    """
    return _store().traverse_related(node_id_or_symbol=node_id_or_symbol, hops=hops, limit=limit)


@mcp.tool()
def get_section_content(section_num_or_id: str) -> dict[str, Any]:
    """Fetch the verbatim documentation text and child sections for any section, tutorial, or guide.

    Args:
        section_num_or_id: Section number or node id (e.g. "3.2.2", "3.4", "4.3", "2.3.4").
    """
    return _store().get_section_content(section_num_or_id=section_num_or_id)


@mcp.tool()
def graph_stats() -> dict[str, Any]:
    """Return active backend ("neo4j" or "sqlite") and node/relationship counts of the graph."""
    return _store().get_stats()


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
