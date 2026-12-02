#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mechanical verification of a bilingual translation against the source paragraphs.

Standard library only (Python 3.8+). Checks per paragraph:
  coverage (missing / duplicate / out-of-order ids), numbers (incl. thousands separators and percents),
  citation markers, inline math, figure/table/equation/section numbers, locked glossary terms present,
  forbidden variants absent, negation-cue count changes, untranslated paragraphs, length ratio.
It does NOT judge fluency or meaning. Exit codes: 0 no errors, 1 errors, 2 usage/IO.
"""
import argparse
import io
import json
import os
import re
import sys
from collections import Counter

BLOCK = re.compile(r"^##\s+(P\d{4})\s*\|\s*([^|\n]*)\|\s*([^\n]*)$", re.M)
SRC_H = "**原文**"
TGT_H = "**译文**"
NOTE_H = "**注**"
NUMBER = re.compile(r"(?<![\w.])[−\-]?\d[\d,]*(?:\.\d+)?\s*[%‰]?")
CITE_BRACKET = re.compile(r"\[(\d+(?:\s*[,，–\-]\s*\d+)*)\]")
CITE_AUTHOR = re.compile(r"\(([A-Z][^()]{1,60}?),\s*((?:19|20)\d{2}[a-z]?)(?:;\s*[^()]{1,60}?,\s*(?:19|20)\d{2}[a-z]?)*\)")
CITE_LATEX = re.compile(r"\\cite[a-zA-Z*]*(?:\[[^\]]*\])?\{([^}]+)\}")
MATH = re.compile(r"\$[^$\n]+\$")
FLOAT_REF = re.compile(r"(Fig(?:ure)?s?\.?|Table|Eq(?:uation)?s?\.?|Algorithm|Alg\.|Section|Sec\.|Appendix|App\.|图|表|式|算法|节|附录)\s*(\d+[a-z]?)", re.I)
NEG_SRC = re.compile(r"\b(?:not|no|never|without|neither|nor|rarely|cannot|can't|unable|fail(?:s|ed)? to|lack(?:s|ing)?|absent|exclude(?:s|d)?)\b", re.I)
NEG_TGT = re.compile(r"[不无未没非否]|无法|不能|难以|缺少|缺乏|排除")
CJK = re.compile(r"[\u4e00-\u9fff]")


def read(p):
    return io.open(p, "r", encoding="utf-8", errors="replace").read()


def parse_bilingual(text):
    blocks = {}
    order = []
    matches = list(BLOCK.finditer(text))
    for i, m in enumerate(matches):
        pid = m.group(1)
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[m.end():end]
        src = tgt = note = ""
        s = body.find(SRC_H)
        t = body.find(TGT_H)
        n = body.find(NOTE_H)
        if s >= 0 and t > s:
            src = body[s + len(SRC_H): t].strip()
            tgt = body[t + len(TGT_H): n if n > t else len(body)].strip()
        if n >= 0:
            note = body[n + len(NOTE_H):].strip()
        order.append(pid)
        blocks[pid] = {"loc": m.group(2).strip(), "type": m.group(3).strip(), "src": src, "tgt": tgt, "note": note}
    return blocks, order


def norm_number(tok):
    t = tok.strip().replace("−", "-").replace(" ", "")
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    return t


def numbers(s):
    return Counter(norm_number(x) for x in NUMBER.findall(s))


def citations(s):
    out = set()
    for m in CITE_BRACKET.finditer(s):
        for part in re.split(r"[,，]", m.group(1)):
            part = part.strip()
            if re.match(r"^\d+\s*[–\-]\s*\d+$", part):
                lo, hi = [int(x) for x in re.split(r"[–\-]", part)]
                out.update("b%d" % k for k in range(lo, hi + 1))
            elif part.isdigit():
                out.add("b" + part)
    for m in CITE_AUTHOR.finditer(s):
        out.add("a:%s:%s" % (re.findall(r"[A-Za-z]+", m.group(1))[0].lower() if re.findall(r"[A-Za-z]+", m.group(1)) else m.group(1).lower(), m.group(2)))
    for m in CITE_LATEX.finditer(s):
        for k in m.group(1).split(","):
            out.add("c:" + k.strip())
    return out


def floats(s):
    out = Counter()
    for m in FLOAT_REF.finditer(s):
        k = m.group(1).lower()
        kind = "fig" if k.startswith(("fig", "图")) else "table" if k.startswith(("table", "表")) else "eq" if k.startswith(("eq", "式")) else "alg" if k.startswith(("alg", "算法")) else "sec" if k.startswith(("sec", "节")) else "app"
        out[(kind, m.group(2))] += 1
    return out


def load_glossary(path):
    rows = []
    if not path or not os.path.exists(path):
        return rows
    for i, ln in enumerate(read(path).splitlines()):
        if not ln.strip() or ln.startswith("term\t") or ln.lower().startswith("term\t"):
            continue
        parts = ln.split("\t")
        if len(parts) < 2:
            continue
        rows.append({"term": parts[0].strip(), "zh": parts[1].strip(), "type": parts[2].strip() if len(parts) > 2 else "",
                     "basis": parts[3].strip() if len(parts) > 3 else "", "first": parts[4].strip() if len(parts) > 4 else "",
                     "forbid": [v.strip() for v in re.split(r"[;；]", parts[5])] if len(parts) > 5 and parts[5].strip() else []})
    return rows


def contains(text, term):
    if re.search(r"[A-Za-z]", term):
        # allow a plural "s" after an English term so "recognizers" still matches "recognizer"
        return re.search(r"(?<![A-Za-z])" + re.escape(term) + r"s?(?![A-Za-z])", text, re.I) is not None
    return term in text


def main():
    ap = argparse.ArgumentParser(description="Verify bilingual translation against source paragraphs.")
    ap.add_argument("--paragraphs", required=True)
    ap.add_argument("--bilingual", required=True)
    ap.add_argument("--glossary")
    ap.add_argument("--report")
    ap.add_argument("--target-lang", default="zh")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    errors, warnings = [], []

    try:
        paras = json.loads(read(a.paragraphs))["paragraphs"]
    except Exception as e:  # noqa
        print("cannot read paragraphs: %s" % e, file=sys.stderr)
        return 2
    try:
        blocks, order = parse_bilingual(read(a.bilingual))
    except Exception as e:  # noqa
        print("cannot read bilingual: %s" % e, file=sys.stderr)
        return 2
    glossary = load_glossary(a.glossary)
    if a.glossary and not glossary:
        warnings.append("glossary has no usable rows")

    in_range = [p for p in paras if p.get("in_range", True)]
    ids = [p["id"] for p in in_range]
    dup = [k for k, v in Counter(order).items() if v > 1]
    for d in dup:
        errors.append("duplicate paragraph id in bilingual: %s" % d)
    missing = [i for i in ids if i not in blocks]
    for m in missing:
        errors.append("paragraph not translated: %s" % m)
    extra = [k for k in order if k not in ids]
    for e in extra:
        warnings.append("bilingual has id not in (range of) source: %s" % e)
    seq = [k for k in order if k in ids]
    if seq != [i for i in ids if i in seq]:
        warnings.append("paragraph order differs from source order")

    stats = {"paragraphs_total": len(ids), "translated": len(ids) - len(missing), "number_mismatch": 0, "citation_mismatch": 0,
             "math_mismatch": 0, "float_mismatch": 0, "term_miss": 0, "forbidden_variant": 0, "untranslated": 0, "negation_warning": 0}
    locked = [g for g in glossary if g["type"] == "锁定"]
    for p in in_range:
        pid = p["id"]
        if pid not in blocks:
            continue
        b = blocks[pid]
        src, tgt, note = b["src"], b["tgt"], b["note"]
        if not tgt:
            errors.append("%s has empty translation" % pid)
            continue
        # source text should match the segmented source (tolerate whitespace differences)
        if src and re.sub(r"\s+", "", src) != re.sub(r"\s+", "", p["text"]) and p["type"] != "table_row":
            warnings.append("%s source text in bilingual differs from segmented source" % pid)
        base = src or p["text"]
        declared = "数字说明" in note
        dn = numbers(base) - numbers(tgt)
        xn = numbers(tgt) - numbers(base)
        for k, v in dn.items():
            (warnings if declared else errors).append("%s number missing in translation: %s x%d" % (pid, k, v))
        for k, v in xn.items():
            (warnings if declared else errors).append("%s number in translation not in source: %s x%d" % (pid, k, v))
        stats["number_mismatch"] += sum(dn.values()) + sum(xn.values())
        dc = citations(base) - citations(tgt)
        xc = citations(tgt) - citations(base)
        for k in dc:
            errors.append("%s citation missing in translation: %s" % (pid, k))
        for k in xc:
            errors.append("%s citation not in source: %s" % (pid, k))
        stats["citation_mismatch"] += len(dc) + len(xc)
        dm = Counter(re.sub(r"\s+", "", x) for x in MATH.findall(base)) - Counter(re.sub(r"\s+", "", x) for x in MATH.findall(tgt))
        for k, v in dm.items():
            errors.append("%s inline math missing in translation: %s" % (pid, k[:40]))
        stats["math_mismatch"] += sum(dm.values())
        df = floats(base) - floats(tgt)
        for k, v in df.items():
            errors.append("%s figure/table/equation reference missing: %s %s" % (pid, k[0], k[1]))
        stats["float_mismatch"] += sum(df.values())
        keep_src = "保留原文" in note
        for g in locked:
            if p["type"] in ("reference", "equation"):
                break
            if g["term"] and contains(base, g["term"]) and g["zh"] and not contains(tgt, g["zh"]):
                warnings.append("%s locked term '%s' present in source but translation '%s' absent" % (pid, g["term"], g["zh"]))
                stats["term_miss"] += 1
        for g in glossary:
            for v in g["forbid"]:
                # a forbidden variant that is part of the approved translation itself is a glossary mistake, not a translation error
                if v and v in tgt and not (g["zh"] and v in g["zh"]):
                    errors.append("%s forbidden variant '%s' (for '%s') used" % (pid, v, g["term"]))
                    stats["forbidden_variant"] += 1
        if p["type"] not in ("reference", "equation") and not keep_src and tgt.strip() == base.strip():
            warnings.append("%s translation identical to source" % pid)
            stats["untranslated"] += 1
        elif not keep_src and a.target_lang == "zh" and p["type"] == "paragraph" and len(re.findall(r"[A-Za-z]", base)) > 20 and not CJK.search(tgt):
            warnings.append("%s translation contains no Chinese characters" % pid)
            stats["untranslated"] += 1
        ns, nt = len(NEG_SRC.findall(base)), len(NEG_TGT.findall(tgt))
        if (ns > 0) != (nt > 0) and p["type"] in ("paragraph", "caption"):
            warnings.append("%s negation cues: source %d, translation %d (check)" % (pid, ns, nt))
            stats["negation_warning"] += 1
        words = len(re.findall(r"[A-Za-z]+", base)) or 1
        ratio = len(tgt) / words
        if p["type"] == "paragraph" and re.search(r"[A-Za-z]", base) and not (0.6 <= ratio <= 6.0):
            warnings.append("%s length ratio %.2f chars/word (possible omission or expansion)" % (pid, ratio))

    report = {"schema": "bilingual-verify/v1", "paragraphs": os.path.abspath(a.paragraphs), "bilingual": os.path.abspath(a.bilingual),
              "glossary_rows": len(glossary), "locked_terms": len(locked), "errors": errors, "warnings": warnings, "stats": stats,
              "limits": ["Mechanical checks only: numbers, citations, math, references, locked terms and negation cues can be preserved while the meaning is still wrong.",
                         "Fluency, register, correct reference resolution and terminology fitness need human review.",
                         "Number differences declared in a paragraph note containing '数字说明' are downgraded to warnings."]}
    if a.report:
        with io.open(a.report, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
    if not a.quiet:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
