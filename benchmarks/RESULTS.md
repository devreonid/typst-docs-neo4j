# Benchmark: Why a Knowledge Graph Instead of Plain Chunk RAG?

Evaluated across **10 representative Typst 0.15.1 tasks** (5 warm runs/task, BM25 index over **3188 overlapping 1000-char chunks**).

## 1. Executive Summary

| Method | Avg Recall | 100% Recall Tasks | Avg Context Tokens | Recall / 1K Tokens | Median Latency |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **Chunk BM25 (Top-5)** | **44.5%** | 2/10 | 829 | 55.9 | 5.69 ms |
| **Chunk BM25 (Top-15)** | **63.5%** | 3/10 | 2,539 | 25.3 | 5.72 ms |
| **Graph + MCP (SQLite)** | **100.0%** | 10/10 | 1,792 | 74.2 | 4.82 ms |
| **Raw PDF Scan (PyMuPDF)** | **47.0%** | 2/10 | 4,156 | 11.8 | 6.88 ms |

## 2. Breakdown by Task Category

| Category | Method | Avg Recall | Avg Tokens | Median Latency |
| :--- | :--- | ---: | ---: | ---: |
| Symbol & Parameter Completeness | Chunk BM25 (Top-5) | 18.5% | 840 | 8.12 ms |
| Symbol & Parameter Completeness | Chunk BM25 (Top-15) | 33.3% | 2,602 | 8.13 ms |
| Symbol & Parameter Completeness | Graph + MCP (SQLite) | 100.0% | 1,817 | 4.46 ms |
| Symbol & Parameter Completeness | Raw PDF Scan (PyMuPDF) | 25.9% | 4,304 | 8.41 ms |
| Type-System & Method Enumeration | Chunk BM25 (Top-5) | 17.0% | 907 | 5.66 ms |
| Type-System & Method Enumeration | Chunk BM25 (Top-15) | 34.9% | 2,565 | 5.66 ms |
| Type-System & Method Enumeration | Graph + MCP (SQLite) | 100.0% | 2,163 | 4.68 ms |
| Type-System & Method Enumeration | Raw PDF Scan (PyMuPDF) | 25.0% | 4,288 | 5.84 ms |
| Multi-Hop Cross-References | Chunk BM25 (Top-5) | 45.0% | 568 | 5.33 ms |
| Multi-Hop Cross-References | Chunk BM25 (Top-15) | 81.7% | 2,248 | 5.23 ms |
| Multi-Hop Cross-References | Graph + MCP (SQLite) | 100.0% | 1,382 | 4.65 ms |
| Multi-Hop Cross-References | Raw PDF Scan (PyMuPDF) | 38.4% | 4,358 | 6.17 ms |
| Narrative / Conceptual Search | Chunk BM25 (Top-5) | 88.9% | 919 | 6.46 ms |
| Narrative / Conceptual Search | Chunk BM25 (Top-15) | 100.0% | 2,664 | 6.47 ms |
| Narrative / Conceptual Search | Graph + MCP (SQLite) | 100.0% | 1,677 | 9.33 ms |
| Narrative / Conceptual Search | Raw PDF Scan (PyMuPDF) | 88.9% | 3,790 | 7.52 ms |

## 3. Per-Task Results

| Task | Category | Method | Recall | Tokens | Latency (ms) | Missed Facts |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- |
| T1 | Symbol & Parameter Completeness | Chunk BM25 (Top-5) | 22.2% (2/9) | 655 | 7.94 | depth, offset, supplement, outlined, bookmarked... |
| T1 | Symbol & Parameter Completeness | Chunk BM25 (Top-15) | 44.4% (4/9) | 2,298 | 7.86 | offset, supplement, outlined, bookmarked, body |
| T1 | Symbol & Parameter Completeness | Graph + MCP (SQLite) | 100.0% (9/9) | 2,022 | 5.14 | — |
| T1 | Symbol & Parameter Completeness | Raw PDF Scan (PyMuPDF) | 33.3% (3/9) | 4,674 | 8.39 | depth, offset, supplement, outlined, bookmarked... |
| T2 | Symbol & Parameter Completeness | Chunk BM25 (Top-5) | 14.8% (4/27) | 1,024 | 8.29 | fallback, weight, stretch, fill, stroke... |
| T2 | Symbol & Parameter Completeness | Chunk BM25 (Top-15) | 22.2% (6/27) | 2,905 | 8.41 | fallback, weight, stretch, tracking, baseline... |
| T2 | Symbol & Parameter Completeness | Graph + MCP (SQLite) | 100.0% (27/27) | 1,612 | 3.79 | — |
| T2 | Symbol & Parameter Completeness | Raw PDF Scan (PyMuPDF) | 18.5% (5/27) | 3,933 | 8.43 | font, fallback, weight, stretch, fill... |
| T3 | Type-System & Method Enumeration | Chunk BM25 (Top-5) | 14.3% (2/14) | 970 | 5.46 | block, box, circle, curve, ellipse... |
| T3 | Type-System & Method Enumeration | Chunk BM25 (Top-15) | 42.9% (6/14) | 2,729 | 5.66 | box, curve, ellipse, grid, highlight... |
| T3 | Type-System & Method Enumeration | Graph + MCP (SQLite) | 100.0% (14/14) | 1,776 | 4.68 | — |
| T3 | Type-System & Method Enumeration | Raw PDF Scan (PyMuPDF) | 35.7% (5/14) | 4,195 | 5.84 | box, circle, curve, ellipse, grid... |
| T4 | Type-System & Method Enumeration | Chunk BM25 (Top-5) | 11.8% (2/17) | 777 | 5.66 | hsl, hsv, linear-rgb, mix, oklab... |
| T4 | Type-System & Method Enumeration | Chunk BM25 (Top-15) | 11.8% (2/17) | 2,460 | 5.78 | hsl, hsv, linear-rgb, mix, oklab... |
| T4 | Type-System & Method Enumeration | Graph + MCP (SQLite) | 100.0% (17/17) | 1,126 | 3.97 | — |
| T4 | Type-System & Method Enumeration | Raw PDF Scan (PyMuPDF) | 5.9% (1/17) | 4,062 | 5.66 | cmyk, hsl, hsv, linear-rgb, luma... |
| T5 | Type-System & Method Enumeration | Chunk BM25 (Top-5) | 25.0% (6/24) | 974 | 5.69 | last, pop, remove, slice, contains... |
| T5 | Type-System & Method Enumeration | Chunk BM25 (Top-15) | 50.0% (12/24) | 2,507 | 5.56 | remove, contains, find, position, any... |
| T5 | Type-System & Method Enumeration | Graph + MCP (SQLite) | 100.0% (24/24) | 3,587 | 5.86 | — |
| T5 | Type-System & Method Enumeration | Raw PDF Scan (PyMuPDF) | 33.3% (8/24) | 4,606 | 6.33 | len, push, pop, insert, remove... |
| T6 | Multi-Hop Cross-References | Chunk BM25 (Top-5) | 40.0% (2/5) | 610 | 5.69 | title, outline, block |
| T6 | Multi-Hop Cross-References | Chunk BM25 (Top-15) | 80.0% (4/5) | 2,338 | 5.49 | outline |
| T6 | Multi-Hop Cross-References | Graph + MCP (SQLite) | 100.0% (5/5) | 2,274 | 4.97 | — |
| T6 | Multi-Hop Cross-References | Raw PDF Scan (PyMuPDF) | 60.0% (3/5) | 5,075 | 7.43 | block, Show rules |
| T7 | Multi-Hop Cross-References | Chunk BM25 (Top-5) | 50.0% (3/6) | 526 | 4.96 | bibliography, locate, counter |
| T7 | Multi-Hop Cross-References | Chunk BM25 (Top-15) | 83.3% (5/6) | 2,158 | 4.97 | locate |
| T7 | Multi-Hop Cross-References | Graph + MCP (SQLite) | 100.0% (6/6) | 490 | 4.34 | — |
| T7 | Multi-Hop Cross-References | Raw PDF Scan (PyMuPDF) | 16.7% (1/6) | 3,642 | 4.91 | bibliography, outline, locate, query, counter |
| T8 | Narrative / Conceptual Search | Chunk BM25 (Top-5) | 66.7% (4/6) | 997 | 4.77 | 3.2.2, selector |
| T8 | Narrative / Conceptual Search | Chunk BM25 (Top-15) | 100.0% (6/6) | 2,706 | 4.45 | — |
| T8 | Narrative / Conceptual Search | Graph + MCP (SQLite) | 100.0% (6/6) | 1,663 | 11.84 | — |
| T8 | Narrative / Conceptual Search | Raw PDF Scan (PyMuPDF) | 66.7% (4/6) | 3,828 | 3.5 | 3.2.2, selector |
| T9 | Narrative / Conceptual Search | Chunk BM25 (Top-5) | 100.0% (5/5) | 839 | 8.97 | — |
| T9 | Narrative / Conceptual Search | Chunk BM25 (Top-15) | 100.0% (5/5) | 2,725 | 8.5 | — |
| T9 | Narrative / Conceptual Search | Graph + MCP (SQLite) | 100.0% (5/5) | 924 | 4.47 | — |
| T9 | Narrative / Conceptual Search | Raw PDF Scan (PyMuPDF) | 100.0% (5/5) | 4,553 | 9.65 | — |
| T10 | Narrative / Conceptual Search | Chunk BM25 (Top-5) | 100.0% (5/5) | 921 | 6.46 | — |
| T10 | Narrative / Conceptual Search | Chunk BM25 (Top-15) | 100.0% (5/5) | 2,562 | 6.47 | — |
| T10 | Narrative / Conceptual Search | Graph + MCP (SQLite) | 100.0% (5/5) | 2,445 | 9.33 | — |
| T10 | Narrative / Conceptual Search | Raw PDF Scan (PyMuPDF) | 100.0% (5/5) | 2,989 | 7.52 | — |

## 4. Key Takeaways — Why This Was Built

1. **Chunk RAG drops distributed API facts:** Parameters, methods, and return types in Typst span multiple pages (`text` has 33 settable parameters; `array` has 33 methods). Standard Top-5 BM25 chunks miss ~55–83% of structured API facts; even Top-15 (~2.5K tokens) reaches only 33–35% recall on parameter completeness and inverse type-system queries like *"what accepts `gradient`?"*.
2. **Deterministic Graph Traversal eliminates blind spots:** Modeling `Element -> Parameter -> Type` and `RETURNS_TYPE` lets the MCP server return complete, structured API contracts in a single lookup.
3. **Higher signal density (Recall / 1K tokens):** Graph+MCP delivers higher recall with less context noise, reducing LLM token cost and hallucination risk.
4. **Honest trade-off on conceptual prose:** For open-ended prose questions (`T8`–`T10`), BM25/FTS performs competitively—which is why `typst-mcp` uses **Hybrid GraphRAG** (FTS5/Neo4j Full-Text Search to locate entry nodes + Graph Traversal for relational context).

### Reproduce

```bash
uv run python benchmarks/run_benchmark.py
```
