#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Segment extracted paper text into numbered paragraphs with page locators.

Standard library only (Python 3.8+). Input: UTF-8 text from pdftotext / PyMuPDF / OCR, optionally with
page markers (form feed, "[PAGE 12]", "--- Page 12 ---", "Page 12 of 20", "第 12 页").
Output: paragraphs.json and a source.md with "## P0001 | p.1 | type" headings that the translator
fills in paragraph by paragraph. Mechanical heuristics only: always review source.md before translating.
"""
import argparse
import io
import json
import os
import re
import sys

PAGE_LINE = re.compile(r"^\s*(?:\[PAGE\s*(\d+)\]|---+\s*Page\s*(\d+)\s*---+|Page\s+(\d+)\s*(?:of\s*\d+)?|第\s*(\d+)\s*页|===+\s*Page\s*(\d+)\s*===+)\s*$", re.I)
PAGE_NUM_ONLY = re.compile(r"^\s*(?:\d{1,4}|[ivxlc]{1,6}|[IVXLC]{1,6})\s*$")
TERMINAL = re.compile(r"[.!?。！？:：;；]\s*$")
HEADING_NUM = re.compile(r"^\s*(\d{1,2}(?:\.\d{1,2}){0,3})\.?\s+[A-Z\u4e00-\u9fff]")
KNOWN_HEADINGS = {"abstract", "introduction", "related work", "background", "methods", "method", "materials and methods",
                  "experiments", "experimental setup", "results", "discussion", "conclusion", "conclusions", "acknowledgments",
                  "acknowledgements", "references", "bibliography", "supplementary material", "appendix", "摘要", "引言", "参考文献",
                  "结论", "讨论", "实验", "方法", "致谢"}
CAPTION = re.compile(r"^\s*(?:Fig\.?|Figure|Table|Algorithm|Alg\.|Scheme|图|表|算法)\s*\d+", re.I)
EQUATION = re.compile(r"^\s*(?:\$\$|\\begin\{equation)|=\s*[^=].{0,80}\(\d+[a-z]?\)\s*$")
REFERENCE = re.compile(r"^\s*(?:\[\d+\]|\d{1,3}\.)\s+\S.{0,300}?\b(?:19|20)\d{2}\b")
HYPHEN_SPLIT = re.compile(r"([A-Za-z])-?$")


def norm_header(s):
    return re.sub(r"\s+", " ", re.sub(r"\d+", "", s.strip().lower())).strip(" .-|")


def is_heading(text):
    t = text.strip()
    if len(t) > 120 or "\n" in t:
        return False
    low = t.lower().strip(". :")
    if low in KNOWN_HEADINGS:
        return True
    if HEADING_NUM.match(t) and not TERMINAL.search(t):
        return True
    letters = [c for c in t if c.isalpha()]
    if letters and len(letters) > 3 and sum(c.isupper() for c in letters) / len(letters) > 0.85 and not TERMINAL.search(t):
        return True
    if re.match(r"^[一二三四五六七八九十]+\s*[、.．]\s*\S", t) and not TERMINAL.search(t):
        return True
    return False


def classify(text):
    t = text.strip()
    if CAPTION.match(t):
        return "caption"
    if EQUATION.search(t) and len(t) < 400:
        return "equation"
    if REFERENCE.match(t):
        return "reference"
    if "|" in t or "\t" in t:
        return "table_row"
    if is_heading(t):
        return "heading"
    if len(t) < 60 and not TERMINAL.search(t) and not re.search(r"[,，;；]", t):
        return "heading"
    return "paragraph"


def join_lines(lines):
    out = ""
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        if not out:
            out = s
            continue
        if HYPHEN_SPLIT.search(out) and s[:1].islower():
            out = out.rstrip("-") + s
        else:
            out = out + " " + s
    # hyphenated line break whose newline was lost by the extractor: "short- ened" -> "shortened"
    return re.sub(r"([A-Za-z])- ([a-z])", r"\1\2", out)


def split_pages(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    pages = []
    cur = []
    label = None
    for ln in text.split("\n"):
        if "\f" in ln:
            parts = ln.split("\f")
            for i, part in enumerate(parts):
                if i > 0:
                    pages.append((label, cur))
                    cur = []
                    label = None
                if part.strip():
                    cur.append(part)
            continue
        m = PAGE_LINE.match(ln)
        if m:
            pages.append((label, cur))
            cur = []
            label = next(g for g in m.groups() if g)
            continue
        cur.append(ln)
    pages.append((label, cur))
    out = []
    n = 0
    for lab, lines in pages:
        if not any(l.strip() for l in lines):
            continue
        n += 1
        out.append({"page": lab or str(n), "lines": lines})
    return out


def remove_headers_footers(pages):
    # collect normalised top/bottom candidates and drop those repeated on >=3 pages
    cand = {}
    for p in pages:
        lines = [l for l in p["lines"] if l.strip()]
        head = [norm_header(l) for l in lines[:3] if len(l.strip()) < 80]
        tail = [norm_header(l) for l in lines[-3:] if len(l.strip()) < 80]
        for h in head:
            cand.setdefault(h, set()).add(p["page"])
        for t in tail:
            cand.setdefault(t, set()).add(p["page"])
    # a header/footer must repeat on at least 2 pages and be at least 8 characters long after normalisation
    repeated = {k for k, v in cand.items() if len(v) >= 2 and len(k) >= 8}
    removed = []
    for p in pages:
        keep = []
        lines = p["lines"]
        for i, l in enumerate(lines):
            s = l.strip()
            if not s:
                keep.append(l)
                continue
            if PAGE_NUM_ONLY.match(s):
                removed.append({"page": p["page"], "text": s, "reason": "page number line"})
                continue
            if (i < 3 or i >= len(lines) - 3) and len(s) < 80 and norm_header(l) in repeated:
                removed.append({"page": p["page"], "text": s, "reason": "repeated header/footer"})
                continue
            keep.append(l)
        p["lines"] = keep
    return removed


def paragraphs_from_page(lines):
    """Split one page's lines into paragraphs.

    Rules: blank line -> break; heading/caption/equation/reference/table rows stand alone (captions and
    equations may wrap until a terminal punctuation); otherwise a break is made when the previous line
    ends a sentence and is short (a typical last line of a justified paragraph) and the next line starts
    with an upper-case letter, digit or CJK character.
    """
    paras = []
    buf = []
    buf_type = [None]
    maxlen = max(max([len(l.strip()) for l in lines if l.strip()] or [0]), 50)  # below ~50 chars lines are not justified text

    def flush():
        if any(l.strip() for l in buf):
            txt = join_lines(buf).strip()
            if txt:
                paras.append(txt)
        buf.clear()
        buf_type[0] = None

    for l in lines:
        s = l.strip()
        if not s:
            flush()
            continue
        typ = classify(s)
        prev = next((x for x in reversed(buf) if x.strip()), "")
        standalone = typ in ("heading", "caption", "equation", "reference", "table_row")
        if standalone:
            if buf and buf_type[0] == typ and typ in ("caption", "table_row") and not TERMINAL.search(prev) \
                    and re.match(r"^[a-z]", s):
                buf.append(l)  # wrapped caption
                continue
            flush()
            buf.append(l)
            buf_type[0] = typ
            if typ != "caption":
                flush()
            continue
        if prev and TERMINAL.search(prev) and len(prev) < 0.8 * maxlen and re.match(r"^[A-Z0-9(\[\"“]", s):
            flush()
        buf.append(l)
        buf_type[0] = buf_type[0] or "paragraph"
    flush()
    return paras


def main():
    ap = argparse.ArgumentParser(description="Segment paper text into numbered paragraphs.")
    ap.add_argument("source")
    ap.add_argument("--out", required=True, help="paragraphs.json path")
    ap.add_argument("--src-md", help="also write source.md with P-ids for translation")
    ap.add_argument("--range", help="inclusive id range like P0010-P0020 (ids keep full-document numbering)")
    ap.add_argument("--no-merge", action="store_true", help="do not merge paragraphs across page breaks")
    a = ap.parse_args()

    text = io.open(a.source, "r", encoding="utf-8", errors="replace").read()
    pages = split_pages(text)
    removed = remove_headers_footers(pages)

    paras = []
    section = ""
    for p in pages:
        for t in paragraphs_from_page(p["lines"]):
            typ = classify(t)
            if typ == "heading":
                section = re.sub(r"^\d+(\.\d+)*\.?\s*", "", t).strip()[:60] or section
            # cross-page continuation
            if paras and not a.no_merge and typ == "paragraph" and paras[-1]["type"] == "paragraph" \
                    and paras[-1]["page"] != p["page"] and not TERMINAL.search(paras[-1]["text"]) \
                    and re.match(r"^[a-z0-9(\[]", t):
                prev = paras[-1]
                if prev["text"].endswith("-") and re.match(r"^[a-z]", t):
                    prev["text"] = prev["text"].rstrip("-") + t  # rejoin hyphenated word split by the page break
                else:
                    prev["text"] = prev["text"].rstrip() + " " + t
                prev["page"] = "%s-%s" % (prev["page"], p["page"])
                prev["merged"] = prev.get("merged", 0) + 1
                continue
            paras.append({"type": typ, "page": p["page"], "section": section, "text": t})
    for i, q in enumerate(paras, 1):
        q["id"] = "P%04d" % i
        q["in_range"] = True
    if a.range:
        m = re.match(r"P(\d+)-P(\d+)", a.range)
        if not m:
            print("bad --range, expected P0010-P0020", file=sys.stderr)
            return 2
        lo, hi = int(m.group(1)), int(m.group(2))
        for q in paras:
            n = int(q["id"][1:])
            q["in_range"] = lo <= n <= hi
    os.makedirs(os.path.dirname(os.path.abspath(a.out)) or ".", exist_ok=True)
    with io.open(a.out, "w", encoding="utf-8") as f:
        json.dump({"source": os.path.abspath(a.source), "range": a.range or "full", "paragraphs": paras, "removed": removed},
                  f, ensure_ascii=False, indent=1)
    if a.src_md:
        with io.open(a.src_md, "w", encoding="utf-8") as f:
            f.write("# Source paragraphs (%s)\n\n" % (a.range or "full"))
            for q in paras:
                if not q["in_range"]:
                    continue
                f.write("## %s | p.%s | %s\n\n%s\n\n" % (q["id"], q["page"], q["type"], q["text"]))
    types = {}
    for q in paras:
        types[q["type"]] = types.get(q["type"], 0) + 1
    print(json.dumps({"paragraphs": len(paras), "in_range": sum(1 for q in paras if q["in_range"]),
                      "types": types, "removed_lines": len(removed)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
