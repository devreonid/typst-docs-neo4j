# Benchmark: Graph+MCP vs Chunk RAG (BM25, Dense Vector, Hybrid RRF)

Evaluated across **12 balanced Typst 0.15.1 tasks** (4 categories × 3 tasks, 5 warm runs/task, **3188 overlapping 1000-char chunks**, Dense Vector (`BAAI/bge-small-en-v1.5`), and live Neo4j Bolt).

## 1. Executive Summary

| Method | Avg Recall | 100% Recall Tasks | Avg Context Tokens | Recall / 1K Tokens | Median Latency |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **Chunk BM25 (Top-5)** | **45.2%** | 2/12 | 831 | 56.5 | 5.87 ms |
| **Chunk BM25 (Top-15)** | **66.8%** | 4/12 | 2,582 | 26.2 | 6.02 ms |
| **Dense Vector bge-small (Top-5)** | **55.7%** | 4/12 | 604 | 88.9 | 5.28 ms |
| **Dense Vector bge-small (Top-15)** | **69.7%** | 6/12 | 1,761 | 45.0 | 5.21 ms |
| **Hybrid BM25+Vector RRF (Top-5)** | **66.0%** | 6/12 | 845 | 79.9 | 13.87 ms |
| **Hybrid BM25+Vector RRF (Top-15)** | **72.4%** | 6/12 | 2,378 | 31.1 | 12.97 ms |
| **Graph + MCP Auto-Routed (SQLite)** | **98.6%** | 11/12 | 1,726 | 80.3 | 6.25 ms |
| **Graph + MCP Oracle (SQLite)** | **100.0%** | 12/12 | 1,756 | 78.1 | 5.29 ms |
| **Graph + MCP Auto-Routed (Neo4j)** | **100.0%** | 12/12 | 1,964 | 71.4 | 16.69 ms |
| **Graph + MCP Oracle (Neo4j)** | **100.0%** | 12/12 | 1,749 | 78.4 | 15.32 ms |
| **Raw PDF Scan (PyMuPDF)** | **42.0%** | 2/12 | 4,156 | 10.6 | 7.53 ms |

## 2. Breakdown by Task Category

| Category | Method | Avg Recall | Avg Tokens | Median Latency |
| :--- | :--- | ---: | ---: | ---: |
| Symbol & Parameter Completeness | Chunk BM25 (Top-5) | 25.7% | 870 | 7.8 ms |
| Symbol & Parameter Completeness | Chunk BM25 (Top-15) | 44.4% | 2,759 | 7.72 ms |
| Symbol & Parameter Completeness | Dense Vector bge-small (Top-5) | 42.5% | 514 | 5.46 ms |
| Symbol & Parameter Completeness | Dense Vector bge-small (Top-15) | 48.4% | 1,573 | 5.68 ms |
| Symbol & Parameter Completeness | Hybrid BM25+Vector RRF (Top-5) | 50.6% | 1,003 | 15.24 ms |
| Symbol & Parameter Completeness | Hybrid BM25+Vector RRF (Top-15) | 55.1% | 2,243 | 16.81 ms |
| Symbol & Parameter Completeness | Graph + MCP Auto-Routed (SQLite) | 100.0% | 1,509 | 4.91 ms |
| Symbol & Parameter Completeness | Graph + MCP Oracle (SQLite) | 100.0% | 1,425 | 4.17 ms |
| Symbol & Parameter Completeness | Graph + MCP Auto-Routed (Neo4j) | 100.0% | 1,506 | 8.85 ms |
| Symbol & Parameter Completeness | Graph + MCP Oracle (Neo4j) | 100.0% | 1,420 | 8.2 ms |
| Symbol & Parameter Completeness | Raw PDF Scan (PyMuPDF) | 23.9% | 4,066 | 8.75 ms |
| Type-System & Method Enumeration | Chunk BM25 (Top-5) | 17.0% | 907 | 6.07 ms |
| Type-System & Method Enumeration | Chunk BM25 (Top-15) | 34.9% | 2,565 | 6.08 ms |
| Type-System & Method Enumeration | Dense Vector bge-small (Top-5) | 14.7% | 536 | 5.23 ms |
| Type-System & Method Enumeration | Dense Vector bge-small (Top-15) | 35.9% | 1,527 | 5.22 ms |
| Type-System & Method Enumeration | Hybrid BM25+Vector RRF (Top-5) | 24.5% | 767 | 13.35 ms |
| Type-System & Method Enumeration | Hybrid BM25+Vector RRF (Top-15) | 40.2% | 2,343 | 12.37 ms |
| Type-System & Method Enumeration | Graph + MCP Auto-Routed (SQLite) | 100.0% | 2,226 | 6.52 ms |
| Type-System & Method Enumeration | Graph + MCP Oracle (SQLite) | 100.0% | 2,163 | 5.43 ms |
| Type-System & Method Enumeration | Graph + MCP Auto-Routed (Neo4j) | 100.0% | 2,225 | 12.11 ms |
| Type-System & Method Enumeration | Graph + MCP Oracle (Neo4j) | 100.0% | 2,161 | 12.82 ms |
| Type-System & Method Enumeration | Raw PDF Scan (PyMuPDF) | 25.0% | 4,288 | 6.1 ms |
| Multi-Hop Cross-References | Chunk BM25 (Top-5) | 49.0% | 629 | 5.15 ms |
| Multi-Hop Cross-References | Chunk BM25 (Top-15) | 87.8% | 2,340 | 5.47 ms |
| Multi-Hop Cross-References | Dense Vector bge-small (Top-5) | 71.1% | 629 | 5.09 ms |
| Multi-Hop Cross-References | Dense Vector bge-small (Top-15) | 94.4% | 2,000 | 4.84 ms |
| Multi-Hop Cross-References | Hybrid BM25+Vector RRF (Top-5) | 88.9% | 767 | 12.04 ms |
| Multi-Hop Cross-References | Hybrid BM25+Vector RRF (Top-15) | 94.4% | 2,352 | 11.8 ms |
| Multi-Hop Cross-References | Graph + MCP Auto-Routed (SQLite) | 100.0% | 1,759 | 5.15 ms |
| Multi-Hop Cross-References | Graph + MCP Oracle (SQLite) | 100.0% | 1,759 | 5.18 ms |
| Multi-Hop Cross-References | Graph + MCP Auto-Routed (Neo4j) | 100.0% | 1,753 | 18.12 ms |
| Multi-Hop Cross-References | Graph + MCP Oracle (Neo4j) | 100.0% | 1,753 | 17.07 ms |
| Multi-Hop Cross-References | Raw PDF Scan (PyMuPDF) | 30.3% | 4,480 | 6.99 ms |
| Narrative / Conceptual Search | Chunk BM25 (Top-5) | 88.9% | 919 | 4.95 ms |
| Narrative / Conceptual Search | Chunk BM25 (Top-15) | 100.0% | 2,664 | 5.88 ms |
| Narrative / Conceptual Search | Dense Vector bge-small (Top-5) | 94.4% | 735 | 4.37 ms |
| Narrative / Conceptual Search | Dense Vector bge-small (Top-15) | 100.0% | 1,945 | 4.66 ms |
| Narrative / Conceptual Search | Hybrid BM25+Vector RRF (Top-5) | 100.0% | 842 | 12.8 ms |
| Narrative / Conceptual Search | Hybrid BM25+Vector RRF (Top-15) | 100.0% | 2,576 | 13.58 ms |
| Narrative / Conceptual Search | Graph + MCP Auto-Routed (SQLite) | 94.4% | 1,408 | 17.61 ms |
| Narrative / Conceptual Search | Graph + MCP Oracle (SQLite) | 100.0% | 1,677 | 9.02 ms |
| Narrative / Conceptual Search | Graph + MCP Auto-Routed (Neo4j) | 100.0% | 2,373 | 47.39 ms |
| Narrative / Conceptual Search | Graph + MCP Oracle (Neo4j) | 100.0% | 1,662 | 15.48 ms |
| Narrative / Conceptual Search | Raw PDF Scan (PyMuPDF) | 88.9% | 3,790 | 8.23 ms |

## 3. Per-Task Results

| Task | Category | Method | Recall | Tokens | Latency (ms) | Missed Facts |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- |
| T1 | Symbol & Parameter Completeness | Chunk BM25 (Top-5) | 22.2% (2/9) | 655 | 7.8 | depth, offset, supplement, outlined, bookmarked... |
| T1 | Symbol & Parameter Completeness | Chunk BM25 (Top-15) | 44.4% (4/9) | 2,298 | 7.72 | offset, supplement, outlined, bookmarked, body |
| T1 | Symbol & Parameter Completeness | Dense Vector bge-small (Top-5) | 100.0% (9/9) | 832 | 5.46 | — |
| T1 | Symbol & Parameter Completeness | Dense Vector bge-small (Top-15) | 100.0% (9/9) | 1,916 | 5.68 | — |
| T1 | Symbol & Parameter Completeness | Hybrid BM25+Vector RRF (Top-5) | 100.0% (9/9) | 1,068 | 15.24 | — |
| T1 | Symbol & Parameter Completeness | Hybrid BM25+Vector RRF (Top-15) | 100.0% (9/9) | 2,502 | 16.81 | — |
| T1 | Symbol & Parameter Completeness | Graph + MCP Auto-Routed (SQLite) | 100.0% (9/9) | 2,274 | 7.2 | — |
| T1 | Symbol & Parameter Completeness | Graph + MCP Oracle (SQLite) | 100.0% (9/9) | 2,022 | 5.47 | — |
| T1 | Symbol & Parameter Completeness | Graph + MCP Auto-Routed (Neo4j) | 100.0% (9/9) | 2,263 | 23.01 | — |
| T1 | Symbol & Parameter Completeness | Graph + MCP Oracle (Neo4j) | 100.0% (9/9) | 2,006 | 19.36 | — |
| T1 | Symbol & Parameter Completeness | Raw PDF Scan (PyMuPDF) | 33.3% (3/9) | 4,674 | 8.4 | depth, offset, supplement, outlined, bookmarked... |
| T2 | Symbol & Parameter Completeness | Chunk BM25 (Top-5) | 14.8% (4/27) | 1,024 | 8.88 | fallback, weight, stretch, fill, stroke... |
| T2 | Symbol & Parameter Completeness | Chunk BM25 (Top-15) | 22.2% (6/27) | 2,905 | 8.5 | fallback, weight, stretch, tracking, baseline... |
| T2 | Symbol & Parameter Completeness | Dense Vector bge-small (Top-5) | 7.4% (2/27) | 325 | 5.7 | fallback, weight, stretch, size, fill... |
| T2 | Symbol & Parameter Completeness | Dense Vector bge-small (Top-15) | 18.5% (5/27) | 1,379 | 5.85 | fallback, weight, stretch, fill, stroke... |
| T2 | Symbol & Parameter Completeness | Hybrid BM25+Vector RRF (Top-5) | 18.5% (5/27) | 992 | 17.55 | fallback, weight, stretch, fill, stroke... |
| T2 | Symbol & Parameter Completeness | Hybrid BM25+Vector RRF (Top-15) | 18.5% (5/27) | 2,344 | 17.62 | fallback, weight, stretch, fill, stroke... |
| T2 | Symbol & Parameter Completeness | Graph + MCP Auto-Routed (SQLite) | 100.0% (27/27) | 1,612 | 4.91 | — |
| T2 | Symbol & Parameter Completeness | Graph + MCP Oracle (SQLite) | 100.0% (27/27) | 1,612 | 3.83 | — |
| T2 | Symbol & Parameter Completeness | Graph + MCP Auto-Routed (Neo4j) | 100.0% (27/27) | 1,612 | 8.85 | — |
| T2 | Symbol & Parameter Completeness | Graph + MCP Oracle (Neo4j) | 100.0% (27/27) | 1,612 | 8.2 | — |
| T2 | Symbol & Parameter Completeness | Raw PDF Scan (PyMuPDF) | 18.5% (5/27) | 3,933 | 8.75 | font, fallback, weight, stretch, fill... |
| T3 | Symbol & Parameter Completeness | Chunk BM25 (Top-5) | 40.0% (6/15) | 932 | 6.89 | flipped, margin, bleed, binding, fill... |
| T3 | Symbol & Parameter Completeness | Chunk BM25 (Top-15) | 66.7% (10/15) | 3,074 | 7.01 | bleed, binding, number-align, background, foreground |
| T3 | Symbol & Parameter Completeness | Dense Vector bge-small (Top-5) | 20.0% (3/15) | 384 | 5.33 | width, height, flipped, margin, bleed... |
| T3 | Symbol & Parameter Completeness | Dense Vector bge-small (Top-15) | 26.7% (4/15) | 1,425 | 5.32 | width, flipped, margin, bleed, binding... |
| T3 | Symbol & Parameter Completeness | Hybrid BM25+Vector RRF (Top-5) | 33.3% (5/15) | 950 | 14.9 | flipped, margin, bleed, binding, fill... |
| T3 | Symbol & Parameter Completeness | Hybrid BM25+Vector RRF (Top-15) | 46.7% (7/15) | 1,883 | 15.25 | flipped, margin, bleed, binding, fill... |
| T3 | Symbol & Parameter Completeness | Graph + MCP Auto-Routed (SQLite) | 100.0% (15/15) | 642 | 4.35 | — |
| T3 | Symbol & Parameter Completeness | Graph + MCP Oracle (SQLite) | 100.0% (15/15) | 642 | 4.17 | — |
| T3 | Symbol & Parameter Completeness | Graph + MCP Auto-Routed (Neo4j) | 100.0% (15/15) | 642 | 6.92 | — |
| T3 | Symbol & Parameter Completeness | Graph + MCP Oracle (Neo4j) | 100.0% (15/15) | 642 | 7.58 | — |
| T3 | Symbol & Parameter Completeness | Raw PDF Scan (PyMuPDF) | 20.0% (3/15) | 3,591 | 8.86 | width, height, flipped, margin, bleed... |
| T4 | Type-System & Method Enumeration | Chunk BM25 (Top-5) | 14.3% (2/14) | 970 | 6.16 | block, box, circle, curve, ellipse... |
| T4 | Type-System & Method Enumeration | Chunk BM25 (Top-15) | 42.9% (6/14) | 2,729 | 5.96 | box, curve, ellipse, grid, highlight... |
| T4 | Type-System & Method Enumeration | Dense Vector bge-small (Top-5) | 21.4% (3/14) | 632 | 5.23 | block, box, circle, curve, ellipse... |
| T4 | Type-System & Method Enumeration | Dense Vector bge-small (Top-15) | 35.7% (5/14) | 1,552 | 5.22 | block, circle, curve, ellipse, grid... |
| T4 | Type-System & Method Enumeration | Hybrid BM25+Vector RRF (Top-5) | 14.3% (2/14) | 555 | 14.45 | block, box, circle, curve, ellipse... |
| T4 | Type-System & Method Enumeration | Hybrid BM25+Vector RRF (Top-15) | 42.9% (6/14) | 2,484 | 14.81 | block, box, curve, ellipse, grid... |
| T4 | Type-System & Method Enumeration | Graph + MCP Auto-Routed (SQLite) | 100.0% (14/14) | 1,776 | 5.6 | — |
| T4 | Type-System & Method Enumeration | Graph + MCP Oracle (SQLite) | 100.0% (14/14) | 1,776 | 5.43 | — |
| T4 | Type-System & Method Enumeration | Graph + MCP Auto-Routed (Neo4j) | 100.0% (14/14) | 1,792 | 12.11 | — |
| T4 | Type-System & Method Enumeration | Graph + MCP Oracle (Neo4j) | 100.0% (14/14) | 1,792 | 12.82 | — |
| T4 | Type-System & Method Enumeration | Raw PDF Scan (PyMuPDF) | 35.7% (5/14) | 4,195 | 6.1 | box, circle, curve, ellipse, grid... |
| T5 | Type-System & Method Enumeration | Chunk BM25 (Top-5) | 11.8% (2/17) | 777 | 6.07 | hsl, hsv, linear-rgb, mix, oklab... |
| T5 | Type-System & Method Enumeration | Chunk BM25 (Top-15) | 11.8% (2/17) | 2,460 | 6.22 | hsl, hsv, linear-rgb, mix, oklab... |
| T5 | Type-System & Method Enumeration | Dense Vector bge-small (Top-5) | 5.9% (1/17) | 654 | 5.6 | cmyk, hsl, hsv, linear-rgb, luma... |
| T5 | Type-System & Method Enumeration | Dense Vector bge-small (Top-15) | 47.1% (8/17) | 2,263 | 5.68 | mix, darken, desaturate, lighten, opacify... |
| T5 | Type-System & Method Enumeration | Hybrid BM25+Vector RRF (Top-5) | 17.6% (3/17) | 936 | 13.35 | hsl, hsv, linear-rgb, mix, oklab... |
| T5 | Type-System & Method Enumeration | Hybrid BM25+Vector RRF (Top-15) | 23.5% (4/17) | 2,603 | 12.04 | hsl, hsv, linear-rgb, mix, oklab... |
| T5 | Type-System & Method Enumeration | Graph + MCP Auto-Routed (SQLite) | 100.0% (17/17) | 1,126 | 6.52 | — |
| T5 | Type-System & Method Enumeration | Graph + MCP Oracle (SQLite) | 100.0% (17/17) | 1,126 | 4.84 | — |
| T5 | Type-System & Method Enumeration | Graph + MCP Auto-Routed (Neo4j) | 100.0% (17/17) | 1,118 | 7.9 | — |
| T5 | Type-System & Method Enumeration | Graph + MCP Oracle (Neo4j) | 100.0% (17/17) | 1,118 | 7.9 | — |
| T5 | Type-System & Method Enumeration | Raw PDF Scan (PyMuPDF) | 5.9% (1/17) | 4,062 | 5.74 | cmyk, hsl, hsv, linear-rgb, luma... |
| T6 | Type-System & Method Enumeration | Chunk BM25 (Top-5) | 25.0% (6/24) | 974 | 5.67 | last, pop, remove, slice, contains... |
| T6 | Type-System & Method Enumeration | Chunk BM25 (Top-15) | 50.0% (12/24) | 2,507 | 6.08 | remove, contains, find, position, any... |
| T6 | Type-System & Method Enumeration | Dense Vector bge-small (Top-5) | 16.7% (4/24) | 323 | 4.8 | first, last, at, push, insert... |
| T6 | Type-System & Method Enumeration | Dense Vector bge-small (Top-15) | 25.0% (6/24) | 765 | 5.0 | first, last, at, push, insert... |
| T6 | Type-System & Method Enumeration | Hybrid BM25+Vector RRF (Top-5) | 41.7% (10/24) | 810 | 11.79 | at, push, remove, contains, find... |
| T6 | Type-System & Method Enumeration | Hybrid BM25+Vector RRF (Top-15) | 54.2% (13/24) | 1,941 | 12.37 | remove, contains, find, position, filter... |
| T6 | Type-System & Method Enumeration | Graph + MCP Auto-Routed (SQLite) | 100.0% (24/24) | 3,777 | 7.12 | — |
| T6 | Type-System & Method Enumeration | Graph + MCP Oracle (SQLite) | 100.0% (24/24) | 3,587 | 6.06 | — |
| T6 | Type-System & Method Enumeration | Graph + MCP Auto-Routed (Neo4j) | 100.0% (24/24) | 3,765 | 21.06 | — |
| T6 | Type-System & Method Enumeration | Graph + MCP Oracle (Neo4j) | 100.0% (24/24) | 3,574 | 22.37 | — |
| T6 | Type-System & Method Enumeration | Raw PDF Scan (PyMuPDF) | 33.3% (8/24) | 4,606 | 6.72 | len, push, pop, insert, remove... |
| T7 | Multi-Hop Cross-References | Chunk BM25 (Top-5) | 40.0% (2/5) | 610 | 5.15 | title, outline, block |
| T7 | Multi-Hop Cross-References | Chunk BM25 (Top-15) | 80.0% (4/5) | 2,338 | 5.47 | outline |
| T7 | Multi-Hop Cross-References | Dense Vector bge-small (Top-5) | 80.0% (4/5) | 928 | 5.09 | block |
| T7 | Multi-Hop Cross-References | Dense Vector bge-small (Top-15) | 100.0% (5/5) | 2,945 | 4.84 | — |
| T7 | Multi-Hop Cross-References | Hybrid BM25+Vector RRF (Top-5) | 100.0% (5/5) | 970 | 14.38 | — |
| T7 | Multi-Hop Cross-References | Hybrid BM25+Vector RRF (Top-15) | 100.0% (5/5) | 3,066 | 12.33 | — |
| T7 | Multi-Hop Cross-References | Graph + MCP Auto-Routed (SQLite) | 100.0% (5/5) | 2,274 | 5.98 | — |
| T7 | Multi-Hop Cross-References | Graph + MCP Oracle (SQLite) | 100.0% (5/5) | 2,274 | 4.79 | — |
| T7 | Multi-Hop Cross-References | Graph + MCP Auto-Routed (Neo4j) | 100.0% (5/5) | 2,263 | 20.67 | — |
| T7 | Multi-Hop Cross-References | Graph + MCP Oracle (Neo4j) | 100.0% (5/5) | 2,263 | 19.77 | — |
| T7 | Multi-Hop Cross-References | Raw PDF Scan (PyMuPDF) | 60.0% (3/5) | 5,075 | 8.07 | block, Show rules |
| T8 | Multi-Hop Cross-References | Chunk BM25 (Top-5) | 50.0% (3/6) | 526 | 5.37 | bibliography, locate, counter |
| T8 | Multi-Hop Cross-References | Chunk BM25 (Top-15) | 83.3% (5/6) | 2,158 | 5.68 | locate |
| T8 | Multi-Hop Cross-References | Dense Vector bge-small (Top-5) | 33.3% (2/6) | 428 | 4.78 | bibliography, locate, query, counter |
| T8 | Multi-Hop Cross-References | Dense Vector bge-small (Top-15) | 83.3% (5/6) | 1,206 | 4.75 | bibliography |
| T8 | Multi-Hop Cross-References | Hybrid BM25+Vector RRF (Top-5) | 66.7% (4/6) | 586 | 12.04 | bibliography, locate |
| T8 | Multi-Hop Cross-References | Hybrid BM25+Vector RRF (Top-15) | 83.3% (5/6) | 1,511 | 11.8 | bibliography |
| T8 | Multi-Hop Cross-References | Graph + MCP Auto-Routed (SQLite) | 100.0% (6/6) | 490 | 4.9 | — |
| T8 | Multi-Hop Cross-References | Graph + MCP Oracle (SQLite) | 100.0% (6/6) | 490 | 5.18 | — |
| T8 | Multi-Hop Cross-References | Graph + MCP Auto-Routed (Neo4j) | 100.0% (6/6) | 488 | 9.95 | — |
| T8 | Multi-Hop Cross-References | Graph + MCP Oracle (Neo4j) | 100.0% (6/6) | 488 | 11.89 | — |
| T8 | Multi-Hop Cross-References | Raw PDF Scan (PyMuPDF) | 16.7% (1/6) | 3,642 | 4.94 | bibliography, outline, locate, query, counter |
| T9 | Multi-Hop Cross-References | Chunk BM25 (Top-5) | 57.1% (4/7) | 752 | 4.68 | outlined, placement, gap |
| T9 | Multi-Hop Cross-References | Chunk BM25 (Top-15) | 100.0% (7/7) | 2,525 | 4.5 | — |
| T9 | Multi-Hop Cross-References | Dense Vector bge-small (Top-5) | 100.0% (7/7) | 531 | 5.4 | — |
| T9 | Multi-Hop Cross-References | Dense Vector bge-small (Top-15) | 100.0% (7/7) | 1,848 | 5.59 | — |
| T9 | Multi-Hop Cross-References | Hybrid BM25+Vector RRF (Top-5) | 100.0% (7/7) | 744 | 10.6 | — |
| T9 | Multi-Hop Cross-References | Hybrid BM25+Vector RRF (Top-15) | 100.0% (7/7) | 2,479 | 10.9 | — |
| T9 | Multi-Hop Cross-References | Graph + MCP Auto-Routed (SQLite) | 100.0% (7/7) | 2,514 | 5.15 | — |
| T9 | Multi-Hop Cross-References | Graph + MCP Oracle (SQLite) | 100.0% (7/7) | 2,514 | 5.39 | — |
| T9 | Multi-Hop Cross-References | Graph + MCP Auto-Routed (Neo4j) | 100.0% (7/7) | 2,507 | 18.12 | — |
| T9 | Multi-Hop Cross-References | Graph + MCP Oracle (Neo4j) | 100.0% (7/7) | 2,507 | 17.07 | — |
| T9 | Multi-Hop Cross-References | Raw PDF Scan (PyMuPDF) | 14.3% (1/7) | 4,724 | 6.99 | caption, supplement, numbering, outlined, placement... |
| T10 | Narrative / Conceptual Search | Chunk BM25 (Top-5) | 66.7% (4/6) | 997 | 3.44 | 3.2.2, selector |
| T10 | Narrative / Conceptual Search | Chunk BM25 (Top-15) | 100.0% (6/6) | 2,706 | 3.65 | — |
| T10 | Narrative / Conceptual Search | Dense Vector bge-small (Top-5) | 83.3% (5/6) | 997 | 4.37 | where |
| T10 | Narrative / Conceptual Search | Dense Vector bge-small (Top-15) | 100.0% (6/6) | 2,894 | 4.39 | — |
| T10 | Narrative / Conceptual Search | Hybrid BM25+Vector RRF (Top-5) | 100.0% (6/6) | 997 | 11.16 | — |
| T10 | Narrative / Conceptual Search | Hybrid BM25+Vector RRF (Top-15) | 100.0% (6/6) | 2,950 | 10.99 | — |
| T10 | Narrative / Conceptual Search | Graph + MCP Auto-Routed (SQLite) | 83.3% (5/6) | 766 | 13.3 | where |
| T10 | Narrative / Conceptual Search | Graph + MCP Oracle (SQLite) | 100.0% (6/6) | 1,663 | 11.35 | — |
| T10 | Narrative / Conceptual Search | Graph + MCP Auto-Routed (Neo4j) | 100.0% (6/6) | 1,683 | 15.25 | — |
| T10 | Narrative / Conceptual Search | Graph + MCP Oracle (Neo4j) | 100.0% (6/6) | 1,682 | 15.48 | — |
| T10 | Narrative / Conceptual Search | Raw PDF Scan (PyMuPDF) | 66.7% (4/6) | 3,828 | 3.86 | 3.2.2, selector |
| T11 | Narrative / Conceptual Search | Chunk BM25 (Top-5) | 100.0% (5/5) | 839 | 9.14 | — |
| T11 | Narrative / Conceptual Search | Chunk BM25 (Top-15) | 100.0% (5/5) | 2,725 | 8.89 | — |
| T11 | Narrative / Conceptual Search | Dense Vector bge-small (Top-5) | 100.0% (5/5) | 497 | 5.65 | — |
| T11 | Narrative / Conceptual Search | Dense Vector bge-small (Top-15) | 100.0% (5/5) | 702 | 5.21 | — |
| T11 | Narrative / Conceptual Search | Hybrid BM25+Vector RRF (Top-5) | 100.0% (5/5) | 839 | 17.19 | — |
| T11 | Narrative / Conceptual Search | Hybrid BM25+Vector RRF (Top-15) | 100.0% (5/5) | 2,648 | 18.23 | — |
| T11 | Narrative / Conceptual Search | Graph + MCP Auto-Routed (SQLite) | 100.0% (5/5) | 2,353 | 21.3 | — |
| T11 | Narrative / Conceptual Search | Graph + MCP Oracle (SQLite) | 100.0% (5/5) | 924 | 4.74 | — |
| T11 | Narrative / Conceptual Search | Graph + MCP Auto-Routed (Neo4j) | 100.0% (5/5) | 2,974 | 47.39 | — |
| T11 | Narrative / Conceptual Search | Graph + MCP Oracle (Neo4j) | 100.0% (5/5) | 916 | 15.17 | — |
| T11 | Narrative / Conceptual Search | Raw PDF Scan (PyMuPDF) | 100.0% (5/5) | 4,553 | 10.05 | — |
| T12 | Narrative / Conceptual Search | Chunk BM25 (Top-5) | 100.0% (5/5) | 921 | 4.95 | — |
| T12 | Narrative / Conceptual Search | Chunk BM25 (Top-15) | 100.0% (5/5) | 2,562 | 5.88 | — |
| T12 | Narrative / Conceptual Search | Dense Vector bge-small (Top-5) | 100.0% (5/5) | 712 | 4.36 | — |
| T12 | Narrative / Conceptual Search | Dense Vector bge-small (Top-15) | 100.0% (5/5) | 2,238 | 4.66 | — |
| T12 | Narrative / Conceptual Search | Hybrid BM25+Vector RRF (Top-5) | 100.0% (5/5) | 689 | 12.8 | — |
| T12 | Narrative / Conceptual Search | Hybrid BM25+Vector RRF (Top-15) | 100.0% (5/5) | 2,130 | 13.58 | — |
| T12 | Narrative / Conceptual Search | Graph + MCP Auto-Routed (SQLite) | 100.0% (5/5) | 1,104 | 17.61 | — |
| T12 | Narrative / Conceptual Search | Graph + MCP Oracle (SQLite) | 100.0% (5/5) | 2,445 | 9.02 | — |
| T12 | Narrative / Conceptual Search | Graph + MCP Auto-Routed (Neo4j) | 100.0% (5/5) | 2,462 | 49.27 | — |
| T12 | Narrative / Conceptual Search | Graph + MCP Oracle (Neo4j) | 100.0% (5/5) | 2,388 | 26.37 | — |
| T12 | Narrative / Conceptual Search | Raw PDF Scan (PyMuPDF) | 100.0% (5/5) | 2,989 | 8.23 | — |

## 4. Methodology & Limitations

To keep this evaluation reproducible and transparent, note the exact design choices and caveats:

1. **Chunk Baselines (BM25, Dense Vector, Hybrid RRF):** All three baselines index the identical 3,188 overlapping chunks (`1,000` chars, `200`-char overlap) derived from `data/typst_graph.db`. Dense retrieval uses `BAAI/bge-small-en-v1.5` (384-dim cosine similarity via `fastembed`), and Hybrid uses Reciprocal Rank Fusion (`k = 60`) over top-50 BM25 + top-50 Dense candidates. Latency measures warm query-time retrieval (including query embedding), excluding one-time corpus indexing.
2. **Non-Oracle Auto-Routed vs. Oracle Graph+MCP:** `Auto-Routed` runs a lightweight deterministic router (`auto_route_graph_query`) given *only* the raw natural-language question string—demonstrating that even simple intent/entity routing without an LLM oracle matches the `Oracle` upper bound across structured tasks. In real agent usage, an LLM may occasionally choose a suboptimal MCP tool or fallback to `search_typst_docs`.
3. **SQLite Mirror vs. Live Neo4j Bolt Latency:** `SQLiteStore` executes in-process (`~4–5 ms` median), whereas `Neo4jStore` traverses a live Neo4j Bolt server (`bolt://localhost:7687`), adding expected IPC/JVM round-trip overhead while returning identical graph facts.
4. **Fact-Presence Metric (Not End-to-End Compilation):** Recall checks whole-token presence of ground-truth identifiers in the returned context rather than compiling generated `.typ` code. Note that generic identifiers like `text` or `block` can incidentally appear in irrelevant prose chunks, which slightly *inflates* chunk-RAG recall compared to semantic correctness.
5. **Task Scope:** Tasks are evenly split across 4 categories (3 tasks each): Symbol & Parameter Completeness, Type-System & Method Enumeration, Multi-Hop Cross-References, and Narrative/Conceptual Search. On conceptual prose (`T10`–`T12`), Top-15 chunk baselines already achieve high recall—which is why `typst-mcp` uses **Hybrid GraphRAG** (Full-Text Search entry + Graph Traversal).

## 5. Reproduce

```bash
uv sync --group bench
uv run python benchmarks/run_benchmark.py
```
