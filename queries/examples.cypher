// ============================================================================
// Typst 0.15.1 Knowledge Graph — Curated Neo4j Browser Queries
// ============================================================================

// 1. Visualize the neighborhood of an Element (`heading`)
MATCH (h:Element {symbol_name: 'heading'})-[r1:HAS_PARAMETER]->(p:Parameter)
OPTIONAL MATCH (p)-[r2:ACCEPTS_TYPE]->(t:Type)
OPTIONAL MATCH (h)-[r3:REFERENCES]->(ref:DocNode)
RETURN h, r1, p, r2, t, r3, ref
LIMIT 80;

// 2. Find all Elements/Functions accepting a specific Type (`gradient`)
MATCH (owner:DocNode)-[:HAS_PARAMETER]->(p:Parameter)-[:ACCEPTS_TYPE]->(t:Type {symbol_name: 'gradient'})
RETURN owner.kind AS kind,
       owner.qualified_name AS symbol,
       p.symbol_name AS parameter,
       p.settable AS settable,
       p.default_value AS default_val
ORDER BY kind, symbol;

// 3. List all Settable (`#set`) parameters for core styling elements
MATCH (e:Element)-[hp:HAS_PARAMETER]->(p:Parameter {settable: true})
WHERE e.symbol_name IN ['heading', 'text', 'page', 'par']
RETURN e.symbol_name AS element,
       p.symbol_name AS parameter,
       p.param_types AS accepted_types,
       p.default_value AS default_val
ORDER BY element, hp.order;

// 4. Hybrid Full-Text Search + 1-Hop Context Expansion (GraphRAG pattern)
CALL db.index.fulltext.queryNodes('typst_doc_fulltext', 'show rule numbering') YIELD node, score
WITH node, score LIMIT 5
OPTIONAL MATCH (node)-[:HAS_PARAMETER|HAS_METHOD|DEFINES|REFERENCES]-(neighbor:DocNode)
RETURN node.id AS id,
       node.kind AS kind,
       node.title AS title,
       round(score, 2) AS relevance,
       collect(DISTINCT coalesce(neighbor.qualified_name, neighbor.title))[0..10] AS connected_concepts;

// 5. Multi-hop shortest path between two Typst concepts (`heading` -> `gradient`)
MATCH (a:Element {symbol_name: 'heading'}), (b:Type {symbol_name: 'gradient'})
MATCH p = shortestPath((a)-[:REFERENCES|HAS_PARAMETER|ACCEPTS_TYPE|RETURNS_TYPE*..5]-(b))
RETURN p;

// 6. List all methods of a Type (`array`) with their return types
MATCH (a:Type {symbol_name: 'array'})-[:HAS_METHOD]->(m:Method)
OPTIONAL MATCH (m)-[:RETURNS_TYPE]->(rt:Type)
RETURN m.qualified_name AS method,
       m.signature AS signature,
       collect(rt.symbol_name) AS returns
ORDER BY method;

// 7. Hub Analysis: Most-referenced Typst concepts across the documentation
MATCH (src:DocNode)-[r:REFERENCES]->(dst:DocNode)
RETURN dst.id AS id,
       dst.kind AS kind,
       coalesce(dst.qualified_name, dst.title) AS name,
       sum(r.count) AS total_incoming_refs,
       count(DISTINCT src) AS distinct_sources
ORDER BY total_incoming_refs DESC
LIMIT 25;

// 8. Explore all functions defined inside a Module (`calc` or `pdf`)
MATCH (m:Module {symbol_name: 'calc'})-[:DEFINES]->(f:DocNode)
OPTIONAL MATCH (f)-[:HAS_PARAMETER]->(p:Parameter)
RETURN f.qualified_name AS function,
       f.signature AS signature,
       collect(p.symbol_name) AS params
ORDER BY function;
