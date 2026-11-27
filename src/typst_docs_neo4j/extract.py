"""Deterministic extractor turning Typst Documentation PDF into a Neo4j & SQLite Knowledge Graph."""

from __future__ import annotations

import argparse
import bisect
import csv
import json
import os
import re
import sqlite3
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import pymupdf

DEFAULT_PDF_PATH = Path(os.getenv("TYPST_DOCS_PDF", "typst-documentation.pdf"))
DEFAULT_OUT_DIR = Path(__file__).resolve().parents[2] / "data"

KNOWN_TYPST_TYPES: set[str] = {
    "any",
    "alignment",
    "angle",
    "arguments",
    "array",
    "auto",
    "bool",
    "bytes",
    "color",
    "content",
    "counter",
    "datetime",
    "decimal",
    "dictionary",
    "direction",
    "duration",
    "float",
    "fraction",
    "function",
    "gradient",
    "int",
    "label",
    "length",
    "location",
    "module",
    "none",
    "path",
    "ratio",
    "regex",
    "relative",
    "selector",
    "state",
    "str",
    "stroke",
    "styles",
    "symbol",
    "tiling",
    "type",
    "version",
}

MODULE_PREFIX_BY_L2: dict[str, str] = {
    "3.8": "math",
    "3.14": "pdf",
    "3.15": "html",
    "3.18": "bundle",
}

MODULE_PREFIX_BY_L3_TITLE: dict[str, str] = {
    "3.5.7": "calc",
    "3.5.26": "std",
    "3.5.29": "sys",
}

PARAM_BADGES = {"Settable", "Positional", "Required", "Variadic"}
CONTAINER_PARAM_TITLES = {"Parameters", "Constructor"}
CONTAINER_DEF_TITLES = {"Definitions", "Functions"}

SECTION_PREFIX_RE = re.compile(r"^(\d+(?:\.\d+)*(?:/\d+(?:\.\d+)*)?)\s+(.+)$")
SUB_PREFIX_RE = re.compile(r"^(/\d+(?:\.\d+)*)\s+(.+)$")
SLUG_RE = re.compile(r"[^a-z0-9]+")


def slugify(text: str) -> str:
    s = SLUG_RE.sub("-", text.lower()).strip("-")
    return s or "section"


@dataclass
class DocNode:
    id: str
    kind: str
    labels: list[str]
    level: int
    title: str
    section_num: str
    symbol_name: str
    qualified_name: str
    parent_id: str | None
    page_start: int
    page_end: int
    start_y: float
    end_y: float
    badges: list[str] = field(default_factory=list)
    param_types: list[str] = field(default_factory=list)
    return_types: list[str] = field(default_factory=list)
    default_value: str | None = None
    settable: bool = False
    positional: bool = False
    required: bool = False
    variadic: bool = False
    signature: str | None = None
    summary: str = ""
    content: str = ""


@dataclass
class DocEdge:
    source_id: str
    target_id: str
    rel_type: str
    order: int | None = None
    count: int | None = None
    required: bool | None = None
    positional: bool | None = None
    settable: bool | None = None
    variadic: bool | None = None


def _extract_lines_with_coords(doc: pymupdf.Document) -> list[list[tuple[float, float, str]]]:
    """Return per-page list of (y0, x0, text) sorted in reading order."""
    pages_lines: list[list[tuple[float, float, str]]] = []
    for pno in range(len(doc)):
        page = doc[pno]
        height = page.rect.height
        d = page.get_text("dict")
        lines: list[tuple[float, float, str]] = []
        for block in d.get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                bbox = line.get("bbox", (0, 0, 0, 0))
                x0, y0, _, _y1 = bbox
                if y0 > height - 65:
                    txt_check = "".join(s.get("text", "") for s in line.get("spans", [])).strip()
                    if txt_check.isdigit():
                        continue
                txt = "".join(s.get("text", "") for s in line.get("spans", [])).rstrip()
                if not txt.strip():
                    continue
                lines.append((y0, x0, txt))
        lines.sort(key=lambda item: (round(item[0], 1), item[1]))
        pages_lines.append(lines)
    return pages_lines


def _slice_section_text(
    pages_lines: list[list[tuple[float, float, str]]],
    start_p0: int,
    start_y: float,
    end_p0: int,
    end_y: float,
) -> list[str]:
    """Slice lines strictly between (start_p0, start_y) and (end_p0, end_y), dropping running headers."""
    collected: list[str] = []
    for p0 in range(start_p0, end_p0 + 1):
        is_first_page = p0 == start_p0
        is_last_page = p0 == end_p0
        for y0, _x0, txt in pages_lines[p0]:
            if not is_first_page and y0 < 52.0:
                continue
            if is_first_page and y0 < start_y - 4.0:
                continue
            if is_last_page and y0 >= end_y - 2.0:
                continue
            collected.append(txt)
    return collected


def _clean_heading_badges(heading_line: str, section_num: str, toc_title: str) -> tuple[str, list[str]]:
    """Extract lowercase/canonical symbol_name and badges from the PDF heading line."""
    line = heading_line.strip()
    badges: list[str] = []

    if section_num:
        short_sub = "/" + section_num.split("/", 1)[1] if "/" in section_num else section_num
        if line.startswith(section_num + " "):
            line = line[len(section_num) + 1 :].strip()
        elif line.startswith(short_sub + " "):
            line = line[len(short_sub) + 1 :].strip()

    for badge in ("Element", "Contextual"):
        if line.endswith(" " + badge):
            badges.append(badge)
            line = line[: -(len(badge) + 1)].strip()
        elif line == badge:
            badges.append(badge)

    for badge in ("Element", "Contextual"):
        if line.endswith(" " + badge) and badge not in badges:
            badges.append(badge)
            line = line[: -(len(badge) + 1)].strip()

    if not line:
        m = SECTION_PREFIX_RE.match(toc_title)
        line = m.group(2) if m else toc_title

    return line, badges


def _is_valid_type_expr(line: str) -> bool:
    """Check whether a line looks like a Typst parameter type line, e.g. 'auto or int' or 'none or'."""
    s = line.strip()
    if not s or len(s) > 160:
        return False
    if s in PARAM_BADGES or s.startswith("Default:"):
        return False
    s_clean = re.sub(r"^(?:or\s+)", "", s)
    s_clean = re.sub(r"(?:\s+or)$", "", s_clean).strip()
    if not s_clean:
        return False
    parts = [p.strip() for p in s_clean.split(" or ") if p.strip()]
    if not parts:
        return False
    for p in parts:
        if not re.fullmatch(r"[a-z][a-z0-9-]*", p):
            return False
    return any(p in KNOWN_TYPST_TYPES for p in parts) or len(parts) >= 2


def _is_ref_lib_l2(sec_num: str) -> bool:
    """Return True if section number is a Reference library/module L2 section (3.5 through 3.18)."""
    parts = sec_num.split(".")
    return len(parts) == 2 and parts[0] == "3" and parts[1].isdigit() and int(parts[1]) >= 5


def _parse_parameter_metadata(lines: list[str], param_title: str = "") -> dict[str, Any]:
    """Parse type union, badges, default value, and description start index from a parameter's lines."""
    if not lines:
        return {
            "param_types": [],
            "settable": False,
            "positional": False,
            "required": False,
            "variadic": False,
            "default_value": None,
            "body_start": 0,
        }

    idx = 0
    raw_type_lines: list[str] = []
    settable = False
    positional = False
    required = False
    variadic = False
    default_value: str | None = None
    saw_heading = False

    while idx < len(lines) and idx < 20:
        cur = lines[idx].strip()
        if not cur:
            idx += 1
            continue
        if not saw_heading and (SUB_PREFIX_RE.match(cur) or (param_title and cur == param_title)):
            saw_heading = True
            idx += 1
            continue
        if cur == "Settable":
            settable = True
            idx += 1
            continue
        if cur == "Positional":
            positional = True
            idx += 1
            continue
        if cur == "Required":
            required = True
            idx += 1
            continue
        if cur == "Variadic":
            variadic = True
            idx += 1
            continue
        if cur.startswith("Default:"):
            default_value = cur[len("Default:") :].strip()
            idx += 1
            while idx < len(lines) and default_value and (
                default_value.endswith("(")
                or default_value.endswith("[")
                or default_value.endswith(",")
                or default_value.count("(") > default_value.count(")")
            ):
                nxt = lines[idx].strip()
                default_value += " " + nxt
                idx += 1
            continue
        if _is_valid_type_expr(cur):
            raw_type_lines.append(cur)
            idx += 1
            continue
        if not saw_heading and idx == 0:
            idx += 1
            continue
        break

    type_str = " ".join(raw_type_lines)
    param_types: list[str] = []
    for tok in re.split(r"\s+or\s+", type_str):
        t = tok.strip()
        if t and re.fullmatch(r"[a-z][a-z0-9-]*", t) and t not in param_types:
            param_types.append(t)

    return {
        "param_types": param_types,
        "settable": settable,
        "positional": positional,
        "required": required,
        "variadic": variadic,
        "default_value": default_value,
        "body_start": idx,
    }


def _extract_signature_and_returns(lines: list[str]) -> tuple[str | None, list[str]]:
    """Find function/method signature ending in '→ <types>' in lines."""
    arrow_idx: int | None = None
    for i, line in enumerate(lines):
        if "→" in line:
            arrow_idx = i
            break
    if arrow_idx is None:
        return None, []

    start_idx = arrow_idx
    for j in range(arrow_idx, max(-1, arrow_idx - 35), -1):
        if "(" in lines[j] and not lines[j].lstrip().startswith("#"):
            start_idx = j
            if re.match(r"^[a-zA-Z_][a-zA-Z0-9_.-]*\s*\(", lines[j].strip()):
                break

    end_idx = arrow_idx
    after_arrow = lines[arrow_idx].split("→", 1)[1].strip()
    ret_tokens: list[str] = []
    if after_arrow:
        for tok in re.split(r"[\s,]+", after_arrow):
            t = tok.strip()
            if t in KNOWN_TYPST_TYPES and t not in ret_tokens:
                ret_tokens.append(t)

    k = arrow_idx + 1
    while k < len(lines) and k <= arrow_idx + 8:
        cand = lines[k].strip()
        if cand in KNOWN_TYPST_TYPES:
            if cand not in ret_tokens:
                ret_tokens.append(cand)
            end_idx = k
            k += 1
        else:
            break

    sig_lines = [l.rstrip() for l in lines[start_idx : end_idx + 1]]
    sig = " ".join(x.strip() for x in sig_lines)
    sig = re.sub(r"\s+", " ", sig)
    return sig, ret_tokens


def _make_summary(lines: list[str], body_start: int = 1) -> str:
    """Extract concise summary from first descriptive paragraph after heading/metadata."""
    buf: list[str] = []
    for line in lines[body_start:]:
        s = line.strip()
        if not s:
            if buf:
                break
            continue
        if s.startswith("#") or s.startswith("/") or s in PARAM_BADGES or s.startswith("Default:"):
            if buf:
                break
            continue
        if _is_valid_type_expr(s) and not buf:
            continue
        buf.append(s)
        joined = " ".join(buf)
        if len(joined) >= 240 or joined.endswith("."):
            break
    summary = " ".join(buf).strip()
    if len(summary) > 300:
        summary = summary[:297].rstrip() + "..."
    return summary


def build_graph(pdf_path: Path) -> tuple[dict[str, Any], list[DocNode], list[DocEdge]]:
    doc = pymupdf.open(str(pdf_path))
    raw_toc = doc.get_toc(simple=False)
    pages_lines = _extract_lines_with_coords(doc)

    entries: list[dict[str, Any]] = []
    used_ids: set[str] = set()
    stack: list[tuple[int, str]] = []

    for lvl, title, page_1based, dest in raw_toc:
        if lvl == 1 and title.strip().lower() == "contents":
            continue
        to = dest.get("to") if isinstance(dest, dict) else None
        y = float(to.y) if to is not None else 0.0
        p0 = max(0, int(page_1based) - 1)

        m = SECTION_PREFIX_RE.match(title.strip())
        if m:
            sec_num = m.group(1)
            clean_title = m.group(2).strip()
            base_id = sec_num
        else:
            sec_num = ""
            clean_title = title.strip()
            while stack and stack[-1][0] >= lvl:
                stack.pop()
            parent_prefix = stack[-1][1] if stack else "root"
            base_id = f"{parent_prefix}:{slugify(clean_title)}"

        while stack and stack[-1][0] >= lvl:
            stack.pop()
        parent_id = stack[-1][1] if stack else None

        node_id = base_id
        suffix = 2
        while node_id in used_ids:
            node_id = f"{base_id}_{suffix}"
            suffix += 1
        used_ids.add(node_id)

        stack.append((lvl, node_id))
        entries.append(
            {
                "id": node_id,
                "level": lvl,
                "raw_title": title.strip(),
                "title": clean_title,
                "section_num": sec_num,
                "parent_id": parent_id,
                "p0": p0,
                "y": y,
            }
        )

    total_pages = len(doc)
    for i, ent in enumerate(entries):
        if i + 1 < len(entries):
            nxt = entries[i + 1]
            ent["end_p0"] = nxt["p0"]
            ent["end_y"] = nxt["y"]
        else:
            ent["end_p0"] = total_pages - 1
            ent["end_y"] = float(doc[total_pages - 1].rect.height) + 10.0

    by_id: dict[str, dict[str, Any]] = {e["id"]: e for e in entries}
    children_map: dict[str, list[str]] = defaultdict(list)
    for e in entries:
        if e["parent_id"]:
            children_map[e["parent_id"]].append(e["id"])

    def get_ancestors(nid: str) -> list[dict[str, Any]]:
        res: list[dict[str, Any]] = []
        cur = by_id[nid]["parent_id"]
        while cur:
            res.append(by_id[cur])
            cur = by_id[cur]["parent_id"]
        return res

    for ent in entries:
        ent["lines"] = _slice_section_text(
            pages_lines, ent["p0"], ent["y"], ent["end_p0"], ent["end_y"]
        )

    nodes: dict[str, DocNode] = {}
    type_symbol_to_id: dict[str, str] = {}

    for ent in entries:
        nid = ent["id"]
        lvl = ent["level"]
        sec_num = ent["section_num"]
        title = ent["title"]
        parent_id = ent["parent_id"]
        lines: list[str] = ent["lines"]
        ancestors = get_ancestors(nid)
        ancestor_ids = [a["id"] for a in ancestors]
        parent_ent = by_id[parent_id] if parent_id else None
        child_titles = {by_id[cid]["title"] for cid in children_map.get(nid, [])}

        heading_line = lines[0] if lines else ent["raw_title"]
        sym_name, badges = _clean_heading_badges(heading_line, sec_num, ent["raw_title"])

        kind = "Section"
        qualified_name = ""
        param_meta: dict[str, Any] = {
            "param_types": [],
            "settable": False,
            "positional": False,
            "required": False,
            "variadic": False,
            "default_value": None,
            "body_start": 1,
        }
        signature: str | None = None
        return_types: list[str] = []

        if lvl == 1:
            kind = "Chapter"
        elif lvl == 2:
            if "2" in ancestor_ids:
                kind = "Tutorial"
            elif "4" in ancestor_ids:
                kind = "Guide"
            elif "5" in ancestor_ids:
                kind = "ChangelogVersion"
            elif sec_num in {"3.1", "3.2", "3.3", "3.4"}:
                kind = "LanguageSection"
            elif "3" in ancestor_ids:
                if sec_num in MODULE_PREFIX_BY_L2:
                    kind = "Module"
                    sym_name = MODULE_PREFIX_BY_L2[sec_num]
                    qualified_name = sym_name
                else:
                    kind = "Category"
        elif "3" in ancestor_ids:
            if parent_ent and parent_ent["title"] in CONTAINER_PARAM_TITLES:
                kind = "Parameter"
                sym_name = title.split()[0] if title else sym_name
                param_meta = _parse_parameter_metadata(lines, param_title=title)
            elif parent_ent and parent_ent["title"] in CONTAINER_DEF_TITLES:
                if "Element" in badges:
                    kind = "Element"
                elif any("self." in l for l in lines[:25]):
                    kind = "Method"
                else:
                    kind = "Function"
                sym_name = sym_name.split()[0] if sym_name else title
                signature, return_types = _extract_signature_and_returns(lines)
            elif lvl == 3 and parent_ent and _is_ref_lib_l2(parent_ent["section_num"]):
                has_symbol_children = bool(
                    child_titles & (CONTAINER_PARAM_TITLES | CONTAINER_DEF_TITLES)
                )
                l2_sec = parent_ent["section_num"]
                if sec_num in MODULE_PREFIX_BY_L3_TITLE:
                    kind = "Module"
                    sym_name = MODULE_PREFIX_BY_L3_TITLE[sec_num]
                    qualified_name = sym_name
                elif "Element" in badges:
                    kind = "Element"
                elif sym_name in KNOWN_TYPST_TYPES or "Constructor" in child_titles:
                    kind = "Type"
                elif has_symbol_children or "Contextual" in badges:
                    if "Functions" in child_titles and "Parameters" not in child_titles and sym_name[:1].isupper():
                        kind = "Module" if " " in sym_name else "Function"
                    else:
                        kind = "Function"
                elif re.fullmatch(r"[a-z][a-z0-9-]*", sym_name):
                    kind = "Type" if sym_name in KNOWN_TYPST_TYPES else "Function"
                else:
                    kind = "Section"

                if kind in {"Element", "Type", "Function"}:
                    if l2_sec in MODULE_PREFIX_BY_L2 and sym_name.islower():
                        qualified_name = f"{MODULE_PREFIX_BY_L2[l2_sec]}.{sym_name}"
                    else:
                        qualified_name = sym_name
                    for cid in children_map.get(nid, []):
                        cent = by_id[cid]
                        if cent["title"] in CONTAINER_PARAM_TITLES:
                            sig, rets = _extract_signature_and_returns(cent["lines"])
                            if sig:
                                signature, return_types = sig, rets
                                break
                    if not signature:
                        signature, return_types = _extract_signature_and_returns(lines)

        if kind in {"Method", "Function"} and not qualified_name:
            if signature:
                m_sig = re.match(r"^([a-zA-Z_][a-zA-Z0-9_.-]*)\s*\(", signature)
                if m_sig and not m_sig.group(1).startswith("self."):
                    qualified_name = m_sig.group(1)
            if not qualified_name:
                owner = next(
                    (
                        a
                        for a in ancestors
                        if a["title"] not in CONTAINER_DEF_TITLES
                        and a["title"] not in CONTAINER_PARAM_TITLES
                    ),
                    None,
                )
                if owner:
                    o_sec = owner["section_num"]
                    if o_sec in MODULE_PREFIX_BY_L3_TITLE:
                        prefix = MODULE_PREFIX_BY_L3_TITLE[o_sec]
                    elif o_sec in MODULE_PREFIX_BY_L2:
                        prefix = MODULE_PREFIX_BY_L2[o_sec]
                    elif owner["id"] in nodes and nodes[owner["id"]].qualified_name:
                        prefix = nodes[owner["id"]].qualified_name
                    else:
                        l2_anc = next((a for a in ancestors if a["level"] == 2), None)
                        if l2_anc and l2_anc["section_num"] in MODULE_PREFIX_BY_L2:
                            prefix = MODULE_PREFIX_BY_L2[l2_anc["section_num"]]
                        else:
                            prefix = slugify(owner["title"])
                    l2_anc_sec = next((a["section_num"] for a in ancestors if a["level"] == 2), "")
                    if prefix == sym_name or (l2_anc_sec in MODULE_PREFIX_BY_L2 and prefix.startswith(MODULE_PREFIX_BY_L2[l2_anc_sec] + ".")):
                        qualified_name = f"{MODULE_PREFIX_BY_L2[l2_anc_sec]}.{sym_name}" if l2_anc_sec in MODULE_PREFIX_BY_L2 else sym_name
                    else:
                        qualified_name = f"{prefix}.{sym_name}"
                else:
                    qualified_name = sym_name

        if kind == "Parameter":
            owner = next(
                (a for a in ancestors if a["title"] not in CONTAINER_PARAM_TITLES),
                None,
            )
            if owner and owner["id"] in nodes:
                o_node = nodes[owner["id"]]
                base_q = o_node.qualified_name or o_node.symbol_name or slugify(o_node.title)
                qualified_name = f"{base_q}.{sym_name}"
            else:
                qualified_name = sym_name

        if kind in {"Element", "Module"} and not qualified_name:
            l2_anc = next((a for a in ancestors if a["level"] == 2), None)
            if l2_anc and l2_anc["section_num"] in MODULE_PREFIX_BY_L2 and sym_name.islower():
                qualified_name = f"{MODULE_PREFIX_BY_L2[l2_anc['section_num']]}.{sym_name}"
            else:
                qualified_name = sym_name

        labels = ["DocNode"]
        if kind != "DocNode":
            labels.append(kind)
        if "Contextual" in badges and "Contextual" not in labels:
            labels.append("Contextual")

        content_text = "\n".join(lines).strip()
        summary = _make_summary(lines, body_start=param_meta["body_start"])

        node = DocNode(
            id=nid,
            kind=kind,
            labels=labels,
            level=lvl,
            title=title,
            section_num=sec_num,
            symbol_name=sym_name if kind in {"Element", "Type", "Function", "Module", "Method", "Parameter"} else "",
            qualified_name=qualified_name,
            parent_id=parent_id,
            page_start=ent["p0"] + 1,
            page_end=ent["end_p0"] + 1,
            start_y=round(ent["y"], 2),
            end_y=round(ent["end_y"], 2),
            badges=badges,
            param_types=param_meta["param_types"],
            return_types=return_types,
            default_value=param_meta["default_value"],
            settable=param_meta["settable"],
            positional=param_meta["positional"],
            required=param_meta["required"],
            variadic=param_meta["variadic"],
            signature=signature,
            summary=summary,
            content=content_text,
        )
        nodes[nid] = node

        if kind == "Type" and sym_name and sym_name not in type_symbol_to_id:
            type_symbol_to_id[sym_name] = nid

    edges: list[DocEdge] = []
    parent_child_pairs: set[tuple[str, str]] = set()

    child_order: dict[str, int] = defaultdict(int)
    for ent in entries:
        pid = ent["parent_id"]
        nid = ent["id"]
        if pid and pid in nodes:
            child_order[pid] += 1
            edges.append(
                DocEdge(
                    source_id=pid,
                    target_id=nid,
                    rel_type="HAS_CHILD",
                    order=child_order[pid],
                )
            )
            parent_child_pairs.add((pid, nid))

    param_order: dict[str, int] = defaultdict(int)
    seen_semantic_edges: set[tuple[str, str, str]] = set()

    def add_unique_edge(edge: DocEdge) -> None:
        key = (edge.source_id, edge.target_id, edge.rel_type)
        if key not in seen_semantic_edges:
            seen_semantic_edges.add(key)
            edges.append(edge)

    for nid, node in nodes.items():
        if node.kind == "Parameter" and node.parent_id:
            owner_id = node.parent_id
            pnode = nodes.get(owner_id)
            if pnode and pnode.title in CONTAINER_PARAM_TITLES and pnode.parent_id:
                owner_id = pnode.parent_id
            if owner_id in nodes:
                param_order[owner_id] += 1
                add_unique_edge(
                    DocEdge(
                        source_id=owner_id,
                        target_id=nid,
                        rel_type="HAS_PARAMETER",
                        order=param_order[owner_id],
                        required=node.required,
                        positional=node.positional,
                        settable=node.settable,
                        variadic=node.variadic,
                    )
                )
            for ptype in node.param_types:
                tid = type_symbol_to_id.get(ptype)
                if tid:
                    add_unique_edge(DocEdge(source_id=nid, target_id=tid, rel_type="ACCEPTS_TYPE"))

        elif node.kind in {"Method", "Function"} and node.parent_id:
            pnode = nodes.get(node.parent_id)
            if pnode and pnode.title in CONTAINER_DEF_TITLES and pnode.parent_id:
                owner_id = pnode.parent_id
                rel = "HAS_METHOD" if node.kind == "Method" else "DEFINES"
                add_unique_edge(DocEdge(source_id=owner_id, target_id=nid, rel_type=rel))
            elif pnode and pnode.kind in {"Module", "Category"}:
                add_unique_edge(DocEdge(source_id=pnode.id, target_id=nid, rel_type="DEFINES"))

        elif node.kind in {"Element", "Type", "Module"} and node.parent_id:
            pnode = nodes.get(node.parent_id)
            if pnode and pnode.kind in {"Module", "Category"}:
                add_unique_edge(DocEdge(source_id=pnode.id, target_id=nid, rel_type="DEFINES"))
            elif pnode and pnode.title in CONTAINER_DEF_TITLES and pnode.parent_id:
                add_unique_edge(DocEdge(source_id=pnode.parent_id, target_id=nid, rel_type="DEFINES"))

        for rtype in node.return_types:
            tid = type_symbol_to_id.get(rtype)
            if tid:
                add_unique_edge(DocEdge(source_id=nid, target_id=tid, rel_type="RETURNS_TYPE"))

    span_keys = [(ent["p0"], ent["y"]) for ent in entries]
    span_ids = [ent["id"] for ent in entries]

    def locate_node(p0: int, y: float) -> str | None:
        idx = bisect.bisect_right(span_keys, (p0, y + 3.0)) - 1
        if idx < 0:
            return None
        return span_ids[idx]

    ref_counts: Counter[tuple[str, str]] = Counter()
    total_internal_links = 0
    resolved_links = 0

    for p0 in range(total_pages):
        if p0 < 8:
            continue
        for lk in doc[p0].get_links():
            if lk.get("kind") not in (1, 4):
                continue
            target_p0 = lk.get("page")
            if not isinstance(target_p0, int) or target_p0 < 8 or target_p0 >= total_pages:
                continue
            total_internal_links += 1
            src_rect = lk.get("from")
            src_y = float(src_rect.y0) if src_rect else 0.0
            to_pt = lk.get("to")
            dst_y = float(to_pt.y) if to_pt is not None else 0.0

            src_id = locate_node(p0, src_y)
            dst_id = locate_node(target_p0, dst_y)
            if not src_id or not dst_id:
                continue
            resolved_links += 1
            if src_id == dst_id:
                continue
            if (src_id, dst_id) in parent_child_pairs or (dst_id, src_id) in parent_child_pairs:
                continue
            ref_counts[(src_id, dst_id)] += 1

    for (src_id, dst_id), cnt in ref_counts.items():
        edges.append(
            DocEdge(
                source_id=src_id,
                target_id=dst_id,
                rel_type="REFERENCES",
                count=cnt,
            )
        )

    metadata = {
        "title": doc.metadata.get("title") or "Typst Documentation (0.15.1)",
        "source_pdf": pdf_path.name,
        "pages": total_pages,
        "node_count": len(nodes),
        "edge_count": len(edges),
        "internal_links_seen": total_internal_links,
        "internal_links_resolved": resolved_links,
        "nodes_by_kind": dict(Counter(n.kind for n in nodes.values())),
        "edges_by_type": dict(Counter(e.rel_type for e in edges)),
    }
    return metadata, list(nodes.values()), edges


def export_json(out_dir: Path, metadata: dict[str, Any], nodes: list[DocNode], edges: list[DocEdge]) -> Path:
    path = out_dir / "typst_graph.json"
    payload = {
        "metadata": metadata,
        "nodes": [asdict(n) for n in nodes],
        "edges": [asdict(e) for e in edges],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def export_neo4j_package(out_dir: Path, nodes: list[DocNode], edges: list[DocEdge]) -> Path:
    neo4j_dir = out_dir / "neo4j"
    neo4j_dir.mkdir(parents=True, exist_ok=True)

    nodes_csv = neo4j_dir / "nodes.csv"
    with nodes_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "id", "kind", "labels", "level", "title", "section_num",
            "symbol_name", "qualified_name", "parent_id", "page_start", "page_end",
            "badges", "param_types", "return_types", "default_value",
            "settable", "positional", "required", "variadic", "signature",
            "summary", "content",
        ])
        for n in nodes:
            writer.writerow([
                n.id, n.kind, ";".join(n.labels), n.level, n.title, n.section_num,
                n.symbol_name, n.qualified_name, n.parent_id or "", n.page_start, n.page_end,
                ";".join(n.badges), ";".join(n.param_types), ";".join(n.return_types),
                n.default_value or "", str(n.settable).lower(), str(n.positional).lower(),
                str(n.required).lower(), str(n.variadic).lower(), n.signature or "",
                n.summary, n.content,
            ])

    edges_csv = neo4j_dir / "edges.csv"
    with edges_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "source_id", "target_id", "rel_type", "order", "count",
            "required", "positional", "settable", "variadic",
        ])
        for e in edges:
            writer.writerow([
                e.source_id,
                e.target_id,
                e.rel_type,
                "" if e.order is None else e.order,
                "" if e.count is None else e.count,
                "" if e.required is None else str(e.required).lower(),
                "" if e.positional is None else str(e.positional).lower(),
                "" if e.settable is None else str(e.settable).lower(),
                "" if e.variadic is None else str(e.variadic).lower(),
            ])

    schema_cypher = neo4j_dir / "schema.cypher"
    schema_cypher.write_text(
        """// Typst 0.15.1 Documentation Graph Schema (Neo4j 5+)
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
""",
        encoding="utf-8",
    )

    kinds = sorted({n.kind for n in nodes if n.kind != "DocNode"})
    rel_types = sorted({e.rel_type for e in edges})

    label_blocks = "\n".join(
        f"FOREACH (_ IN CASE WHEN row.kind = '{k}' THEN [1] ELSE [] END | SET n:{k})"
        for k in kinds
    )

    rel_blocks: list[str] = []
    for rt in rel_types:
        extra = ""
        if rt == "HAS_CHILD":
            extra = "SET r.order = CASE WHEN row.order <> '' THEN toInteger(row.order) ELSE null END"
        elif rt == "HAS_PARAMETER":
            extra = (
                "SET r.order = CASE WHEN row.order <> '' THEN toInteger(row.order) ELSE null END, "
                "r.required = (row.required = 'true'), "
                "r.positional = (row.positional = 'true'), "
                "r.settable = (row.settable = 'true'), "
                "r.variadic = (row.variadic = 'true')"
            )
        elif rt == "REFERENCES":
            extra = "SET r.count = CASE WHEN row.count <> '' THEN toInteger(row.count) ELSE 1 END"

        rel_blocks.append(
            f"""// Import {rt}
LOAD CSV WITH HEADERS FROM 'file:///edges.csv' AS row
WITH row WHERE row.rel_type = '{rt}'
CALL (row) {{
  MATCH (a:DocNode {{id: row.source_id}})
  MATCH (b:DocNode {{id: row.target_id}})
  MERGE (a)-[r:{rt}]->(b)
  {extra}
}} IN TRANSACTIONS OF 500 ROWS;"""
        )

    import_cypher = neo4j_dir / "import_csv.cypher"
    import_cypher.write_text(
        f"""// Pure Cypher CSV Import Script for Neo4j 5+ / Neo4j Desktop 2
// Copy nodes.csv and edges.csv into your DBMS 'import' folder before running.
// Run schema.cypher first, then run this script.

LOAD CSV WITH HEADERS FROM 'file:///nodes.csv' AS row
CALL (row) {{
  MERGE (n:DocNode {{id: row.id}})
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
  {label_blocks}
  FOREACH (_ IN CASE WHEN 'Contextual' IN split(row.badges, ';') THEN [1] ELSE [] END | SET n:Contextual)
}} IN TRANSACTIONS OF 500 ROWS;

"""
        + "\n\n".join(rel_blocks)
        + "\n",
        encoding="utf-8",
    )
    return neo4j_dir


def export_sqlite(out_dir: Path, metadata: dict[str, Any], nodes: list[DocNode], edges: list[DocEdge]) -> Path:
    db_path = out_dir / "typst_graph.db"
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE metadata (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE nodes (
            id TEXT PRIMARY KEY,
            kind TEXT NOT NULL,
            labels_json TEXT NOT NULL,
            level INTEGER NOT NULL,
            title TEXT NOT NULL,
            section_num TEXT NOT NULL,
            symbol_name TEXT NOT NULL,
            qualified_name TEXT NOT NULL,
            parent_id TEXT,
            page_start INTEGER NOT NULL,
            page_end INTEGER NOT NULL,
            badges_json TEXT NOT NULL,
            param_types_json TEXT NOT NULL,
            return_types_json TEXT NOT NULL,
            default_value TEXT,
            settable INTEGER NOT NULL,
            positional INTEGER NOT NULL,
            required INTEGER NOT NULL,
            variadic INTEGER NOT NULL,
            signature TEXT,
            summary TEXT NOT NULL,
            content TEXT NOT NULL
        );

        CREATE TABLE edges (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_id TEXT NOT NULL,
            target_id TEXT NOT NULL,
            rel_type TEXT NOT NULL,
            ord INTEGER,
            cnt INTEGER,
            required INTEGER,
            positional INTEGER,
            settable INTEGER,
            variadic INTEGER
        );

        CREATE INDEX idx_nodes_kind ON nodes(kind);
        CREATE INDEX idx_nodes_symbol ON nodes(symbol_name);
        CREATE INDEX idx_nodes_qname ON nodes(qualified_name);
        CREATE INDEX idx_nodes_secnum ON nodes(section_num);
        CREATE INDEX idx_nodes_parent ON nodes(parent_id);

        CREATE INDEX idx_edges_src ON edges(source_id, rel_type);
        CREATE INDEX idx_edges_dst ON edges(target_id, rel_type);
        CREATE INDEX idx_edges_type ON edges(rel_type);

        CREATE VIRTUAL TABLE nodes_fts USING fts5(
            id UNINDEXED,
            title,
            symbol_name,
            qualified_name,
            summary,
            content,
            tokenize='unicode61'
        );
        """
    )

    for k, v in metadata.items():
        cur.execute(
            "INSERT INTO metadata(key, value) VALUES (?, ?)",
            (k, json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v)),
        )

    cur.executemany(
        """
        INSERT INTO nodes VALUES (
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
        )
        """,
        [
            (
                n.id,
                n.kind,
                json.dumps(n.labels),
                n.level,
                n.title,
                n.section_num,
                n.symbol_name,
                n.qualified_name,
                n.parent_id,
                n.page_start,
                n.page_end,
                json.dumps(n.badges),
                json.dumps(n.param_types),
                json.dumps(n.return_types),
                n.default_value,
                int(n.settable),
                int(n.positional),
                int(n.required),
                int(n.variadic),
                n.signature,
                n.summary,
                n.content,
            )
            for n in nodes
        ],
    )

    cur.executemany(
        """
        INSERT INTO nodes_fts(id, title, symbol_name, qualified_name, summary, content)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        [(n.id, n.title, n.symbol_name, n.qualified_name, n.summary, n.content) for n in nodes],
    )

    cur.executemany(
        """
        INSERT INTO edges(source_id, target_id, rel_type, ord, cnt, required, positional, settable, variadic)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                e.source_id,
                e.target_id,
                e.rel_type,
                e.order,
                e.count,
                None if e.required is None else int(e.required),
                None if e.positional is None else int(e.positional),
                None if e.settable is None else int(e.settable),
                None if e.variadic is None else int(e.variadic),
            )
            for e in edges
        ],
    )

    conn.commit()
    conn.close()
    return db_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract Typst Documentation PDF into Neo4j & SQLite Knowledge Graph.")
    parser.add_argument("--pdf", type=Path, default=DEFAULT_PDF_PATH, help="Path to typst-documentation.pdf")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR, help="Output directory for graph artifacts")
    parser.add_argument("--no-json", action="store_true", help="Skip writing typst_graph.json")
    args = parser.parse_args()

    if not args.pdf.exists():
        raise FileNotFoundError(
            f"PDF not found: {args.pdf}. Pass --pdf <path/to/typst-documentation.pdf> or set TYPST_DOCS_PDF."
        )

    args.out.mkdir(parents=True, exist_ok=True)
    metadata, nodes, edges = build_graph(args.pdf)
    json_path = None if args.no_json else export_json(args.out, metadata, nodes, edges)
    neo4j_dir = export_neo4j_package(args.out, nodes, edges)
    sqlite_path = export_sqlite(args.out, metadata, nodes, edges)

    print("=== Typst Documentation Graph Extracted ===")
    print(f"PDF      : {args.pdf.name} ({metadata['pages']} pages)")
    print(f"Nodes    : {metadata['node_count']}")
    print(f"Edges    : {metadata['edge_count']}")
    print(f"Links    : {metadata['internal_links_resolved']}/{metadata['internal_links_seen']} resolved")
    print("By Kind  :", json.dumps(metadata["nodes_by_kind"], indent=2))
    print("By Rel   :", json.dumps(metadata["edges_by_type"], indent=2))
    if json_path:
        print(f"JSON     : {json_path}")
    print(f"SQLite   : {sqlite_path}")
    print(f"Neo4j CSV: {neo4j_dir}")


if __name__ == "__main__":
    main()
