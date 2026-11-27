// Pure Cypher CSV Import Script for Neo4j 5+ / Neo4j Desktop 2
// Copy nodes.csv and edges.csv into your DBMS 'import' folder before running.
// Run schema.cypher first, then run this script.

LOAD CSV WITH HEADERS FROM 'file:///nodes.csv' AS row
CALL (row) {
  MERGE (n:DocNode {id: row.id})
  SET n.kind = row.kind,
      n.level = toInteger(row.level),
      n.title = row.title,
      n.section_num = row.section_num,
      n.symbol_name = row.symbol_name,
      n.qualified_name = row.qualified_name,
      n.parent_id = CASE WHEN row.parent_id = '' THEN null ELSE row.parent_id END,
      n.page_start = toInteger(row.page_start),
      n.page_end = toInteger(row.page_end),
      n.badges = CASE WHEN row.badges = '' THEN [] ELSE split(row.badges, ';') END,
      n.param_types = CASE WHEN row.param_types = '' THEN [] ELSE split(row.param_types, ';') END,
      n.return_types = CASE WHEN row.return_types = '' THEN [] ELSE split(row.return_types, ';') END,
      n.default_value = CASE WHEN row.default_value = '' THEN null ELSE row.default_value END,
      n.settable = (row.settable = 'true'),
      n.positional = (row.positional = 'true'),
      n.required = (row.required = 'true'),
      n.variadic = (row.variadic = 'true'),
      n.signature = CASE WHEN row.signature = '' THEN null ELSE row.signature END,
      n.summary = row.summary,
      n.content = row.content
  FOREACH (_ IN CASE WHEN row.kind = 'Category' THEN [1] ELSE [] END | SET n:Category)
FOREACH (_ IN CASE WHEN row.kind = 'ChangelogVersion' THEN [1] ELSE [] END | SET n:ChangelogVersion)
FOREACH (_ IN CASE WHEN row.kind = 'Chapter' THEN [1] ELSE [] END | SET n:Chapter)
FOREACH (_ IN CASE WHEN row.kind = 'Element' THEN [1] ELSE [] END | SET n:Element)
FOREACH (_ IN CASE WHEN row.kind = 'Function' THEN [1] ELSE [] END | SET n:Function)
FOREACH (_ IN CASE WHEN row.kind = 'Guide' THEN [1] ELSE [] END | SET n:Guide)
FOREACH (_ IN CASE WHEN row.kind = 'LanguageSection' THEN [1] ELSE [] END | SET n:LanguageSection)
FOREACH (_ IN CASE WHEN row.kind = 'Method' THEN [1] ELSE [] END | SET n:Method)
FOREACH (_ IN CASE WHEN row.kind = 'Module' THEN [1] ELSE [] END | SET n:Module)
FOREACH (_ IN CASE WHEN row.kind = 'Parameter' THEN [1] ELSE [] END | SET n:Parameter)
FOREACH (_ IN CASE WHEN row.kind = 'Section' THEN [1] ELSE [] END | SET n:Section)
FOREACH (_ IN CASE WHEN row.kind = 'Tutorial' THEN [1] ELSE [] END | SET n:Tutorial)
FOREACH (_ IN CASE WHEN row.kind = 'Type' THEN [1] ELSE [] END | SET n:Type)
  FOREACH (_ IN CASE WHEN 'Contextual' IN split(row.badges, ';') THEN [1] ELSE [] END | SET n:Contextual)
} IN TRANSACTIONS OF 500 ROWS;

// Import ACCEPTS_TYPE
LOAD CSV WITH HEADERS FROM 'file:///edges.csv' AS row
WITH row WHERE row.rel_type = 'ACCEPTS_TYPE'
CALL (row) {
  MATCH (a:DocNode {id: row.source_id})
  MATCH (b:DocNode {id: row.target_id})
  MERGE (a)-[r:ACCEPTS_TYPE]->(b)
  
} IN TRANSACTIONS OF 500 ROWS;

// Import DEFINES
LOAD CSV WITH HEADERS FROM 'file:///edges.csv' AS row
WITH row WHERE row.rel_type = 'DEFINES'
CALL (row) {
  MATCH (a:DocNode {id: row.source_id})
  MATCH (b:DocNode {id: row.target_id})
  MERGE (a)-[r:DEFINES]->(b)
  
} IN TRANSACTIONS OF 500 ROWS;

// Import HAS_CHILD
LOAD CSV WITH HEADERS FROM 'file:///edges.csv' AS row
WITH row WHERE row.rel_type = 'HAS_CHILD'
CALL (row) {
  MATCH (a:DocNode {id: row.source_id})
  MATCH (b:DocNode {id: row.target_id})
  MERGE (a)-[r:HAS_CHILD]->(b)
  SET r.order = CASE WHEN row.order <> '' THEN toInteger(row.order) ELSE null END
} IN TRANSACTIONS OF 500 ROWS;

// Import HAS_METHOD
LOAD CSV WITH HEADERS FROM 'file:///edges.csv' AS row
WITH row WHERE row.rel_type = 'HAS_METHOD'
CALL (row) {
  MATCH (a:DocNode {id: row.source_id})
  MATCH (b:DocNode {id: row.target_id})
  MERGE (a)-[r:HAS_METHOD]->(b)
  
} IN TRANSACTIONS OF 500 ROWS;

// Import HAS_PARAMETER
LOAD CSV WITH HEADERS FROM 'file:///edges.csv' AS row
WITH row WHERE row.rel_type = 'HAS_PARAMETER'
CALL (row) {
  MATCH (a:DocNode {id: row.source_id})
  MATCH (b:DocNode {id: row.target_id})
  MERGE (a)-[r:HAS_PARAMETER]->(b)
  SET r.order = CASE WHEN row.order <> '' THEN toInteger(row.order) ELSE null END, r.required = (row.required = 'true'), r.positional = (row.positional = 'true'), r.settable = (row.settable = 'true'), r.variadic = (row.variadic = 'true')
} IN TRANSACTIONS OF 500 ROWS;

// Import REFERENCES
LOAD CSV WITH HEADERS FROM 'file:///edges.csv' AS row
WITH row WHERE row.rel_type = 'REFERENCES'
CALL (row) {
  MATCH (a:DocNode {id: row.source_id})
  MATCH (b:DocNode {id: row.target_id})
  MERGE (a)-[r:REFERENCES]->(b)
  SET r.count = CASE WHEN row.count <> '' THEN toInteger(row.count) ELSE 1 END
} IN TRANSACTIONS OF 500 ROWS;

// Import RETURNS_TYPE
LOAD CSV WITH HEADERS FROM 'file:///edges.csv' AS row
WITH row WHERE row.rel_type = 'RETURNS_TYPE'
CALL (row) {
  MATCH (a:DocNode {id: row.source_id})
  MATCH (b:DocNode {id: row.target_id})
  MERGE (a)-[r:RETURNS_TYPE]->(b)
  
} IN TRANSACTIONS OF 500 ROWS;
