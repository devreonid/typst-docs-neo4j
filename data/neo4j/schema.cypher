// Typst 0.15.1 Documentation Graph Schema (Neo4j 5+)
CREATE CONSTRAINT docnode_id_unique IF NOT EXISTS
FOR (n:DocNode) REQUIRE n.id IS UNIQUE;

CREATE INDEX docnode_symbol_idx IF NOT EXISTS
FOR (n:DocNode) ON (n.symbol_name);

CREATE INDEX docnode_qname_idx IF NOT EXISTS
FOR (n:DocNode) ON (n.qualified_name);

CREATE INDEX docnode_secnum_idx IF NOT EXISTS
FOR (n:DocNode) ON (n.section_num);

CREATE INDEX docnode_kind_idx IF NOT EXISTS
FOR (n:DocNode) ON (n.kind);

CREATE FULLTEXT INDEX typst_doc_fulltext IF NOT EXISTS
FOR (n:DocNode) ON EACH [n.title, n.symbol_name, n.qualified_name, n.summary, n.content];
