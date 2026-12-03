#!/usr/bin/env python3
"""lt.py - literature translation workflow helper.

Pure stdlib (+ optional pdfplumber/pypdf/poppler/tesseract/python-docx when present).
Subcommands: extract, mark, glossary, batch, ingest, status, check, render, result
Work dir: $LT_WORK (default /app/work).  Output dir: $LT_OUT (default /app/output).
Translation file format (written by the agent, parsed by `ingest`):
    @@S0001
    译文 ...
    %% note: translation basis / uncertainty   (optional, any number of lines)
    @@S0002
    [KEEP]                 -> keep original untouched
    [未译: reason]          -> explicitly untranslated, with reason
"""
import argparse, csv, html, json, os, re, subprocess, sys, shutil, hashlib
from collections import Counter, defaultdict

WORK = os.environ.get("LT_WORK", "/app/work")
OUT = os.environ.get("LT_OUT", "/app/output")
SEG = lambda: os.path.join(WORK, "segments.json")
TRN = lambda: os.path.join(WORK, "translations.json")
GLO = lambda: os.path.join(WORK, "glossary.tsv")
CHK = lambda: os.path.join(WORK, "check_report.json")


def jload(p, default=None):
    if not os.path.exists(p):
        return default
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def jsave(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def die(msg, code=2):
    print("ERROR:", msg, file=sys.stderr)
    sys.exit(code)


# ----------------------------------------------------------------------------
# extraction
# ----------------------------------------------------------------------------
SECTION_NAMES = re.compile(
    r"^(abstract|summary|introduction|background|methods?|materials and methods|experimental( section)?|"
    r"results?( and discussion)?|discussion|conclusions?|references?|bibliography|acknowledg(e)?ments?|"
    r"appendix|supplementary.*|supporting information|摘要|引言|前言|方法|结果|讨论|结论|参考文献|致谢|附录)$", re.I)
REF_START = re.compile(r"^(references?|bibliography|literature cited|works cited|参考文献)$", re.I)
REF_END = re.compile(r"^(appendix|supplementary.*|supporting information|acknowledg(e)?ments?|附录|致谢)$", re.I)
CAPTION = re.compile(r"^(Fig(?:ure)?s?\.?|Table|Scheme|Supplementary (?:Fig(?:ure)?|Table)\.?|图|表)\s*S?\d+", re.I)
MATHCH = set("=+−-×÷/^_{}<>≈≠≤≥±∑∏∫∂∇√∞∼~→←↔∈∉∪∩⊂⊃αβγδεζηθικλμνξπρστυφχψωΔΘΛΞΠΣΦΨΩ")


def parse_pages(spec, n=None):
    if not spec:
        return None
    pages = set()
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            lo, hi = int(a), int(b or (n or int(a)))
            if lo < 1 or hi < lo:
                die("page ranges must be positive and ascending")
            pages.update(range(lo, hi + 1))
        elif part:
            pages.add(int(part))
    if not pages or min(pages) < 1:
        die("empty or invalid page selection")
    return pages


LIG = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl", "\ufb05": "st", "\ufb06": "st",
       "\u00ad": "", "\u2009": " ", "\u00a0": " ", "\u2212": "\u2212"}


def fix_lig(t):
    return "".join(LIG.get(c, c) for c in t)


def join_lines(lines):
    res = ""
    for ln in lines:
        ln = ln.strip()
        if not ln:
            continue
        if not res:
            res = ln
        elif re.search(r"[A-Za-z]{2,}-$", res) and re.match(r"[a-z]", ln):
            res = res[:-1] + ln
        elif re.search(r"[\u4e00-\u9fff]$", res) and re.match(r"[\u4e00-\u9fff]", ln):
            res += ln
        else:
            res += " " + ln
    return res


def bbox_pages(path, first=None, last=None):
    if not shutil.which("pdftotext"):
        return None
    cmd = ["pdftotext", "-bbox-layout"]
    if first:
        cmd += ["-f", str(first)]
    if last:
        cmd += ["-l", str(last)]
    r = subprocess.run(cmd + [path, "-"], capture_output=True, text=True, errors="replace")
    if r.returncode != 0 or "<page" not in r.stdout:
        return None
    pages = []
    pno = (first or 1) - 1
    for pm in re.finditer(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', r.stdout, re.S):
        pno += 1
        W, H = float(pm.group(1)), float(pm.group(2))
        blocks = []
        for bm in re.finditer(r'<block xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</block>', pm.group(3), re.S):
            bx0, by0, bx1, by1 = map(float, bm.groups()[:4])
            lines = []
            for lm in re.finditer(r'<line xMin="([\d.]+)" yMin="[\d.]+" xMax="([\d.]+)" yMax="[\d.]+">(.*?)</line>', bm.group(5), re.S):
                words = [fix_lig(html.unescape(w)) for w in re.findall(r"<word[^>]*>(.*?)</word>", lm.group(3), re.S)]
                lines.append((float(lm.group(1)), float(lm.group(2)), " ".join(words)))
            if lines:
                blocks.append({"bbox": [bx0, by0, bx1, by1], "lines": lines})
        pages.append({"page": pno, "W": W, "H": H, "blocks": blocks})
    return pages


def split_block_paragraphs(block):
    """Split a poppler block into paragraphs using short-last-line / indent heuristics."""
    lines = block["lines"]
    x0 = min(l[0] for l in lines)
    x1 = max(l[1] for l in lines)
    width = max(x1 - x0, 1)
    paras, cur = [], [lines[0]]
    for prev, ln in zip(lines, lines[1:]):
        ended = re.search(r"[.!?。！？:]\s*$", prev[2]) is not None
        short = prev[1] < x1 - 0.10 * width
        indent = ln[0] > x0 + 6
        starts = re.match(r"[A-Z0-9\[\(\u4e00-\u9fff]", ln[2]) is not None
        if ended and starts and (short or indent):
            paras.append(cur)
            cur = [ln]
        else:
            cur.append(ln)
    paras.append(cur)
    return [join_lines([l[2] for l in p]) for p in paras]


def fallback_pages(path, first, last):
    """pdfplumber / pypdf fallback: returns pages with blocks as single-line 'lines'."""
    texts = []
    try:
        import pdfplumber
        with pdfplumber.open(path) as pdf:
            for i, pg in enumerate(pdf.pages, 1):
                if (first and i < first) or (last and i > last):
                    continue
                texts.append((i, pg.extract_text() or ""))
    except Exception:
        try:
            from pypdf import PdfReader
            for i, pg in enumerate(PdfReader(path).pages, 1):
                if (first and i < first) or (last and i > last):
                    continue
                texts.append((i, pg.extract_text() or ""))
        except Exception as e:
            die("no PDF text backend worked: %s" % e)
    pages = []
    for i, t in texts:
        blocks = []
        for chunk in re.split(r"\n\s*\n", t):
            chunk = chunk.strip()
            if chunk:
                blocks.append({"bbox": [0, 0, 0, 0], "lines": [(0, 0, l) for l in chunk.split("\n")], "plain": True})
        pages.append({"page": i, "W": 1, "H": 1, "blocks": blocks})
    return pages


def ocr_page(path, pno, lang):
    if not (shutil.which("pdftoppm") and shutil.which("tesseract")):
        return None
    tmp = os.path.join(WORK, "ocr_tmp")
    os.makedirs(tmp, exist_ok=True)
    base = os.path.join(tmp, "p%d" % pno)
    subprocess.run(["pdftoppm", "-r", "200", "-f", str(pno), "-l", str(pno), "-png", path, base], capture_output=True)
    imgs = [f for f in os.listdir(tmp) if f.startswith("p%d" % pno) and f.endswith(".png")]
    if not imgs:
        return None
    r = subprocess.run(["tesseract", os.path.join(tmp, sorted(imgs)[0]), "stdout", "-l", lang], capture_output=True, text=True, errors="replace")
    return r.stdout if r.returncode == 0 else None


def is_equation(t):
    if t.startswith("$$") or re.match(r"^\\begin\{(equation|align|eqnarray)", t):
        return True
    words = re.findall(r"[A-Za-z]{3,}", t)
    sym = sum(1 for c in t if c in MATHCH)
    if len(words) <= 3 and len(t) < 200 and (sym >= 3 or ("=" in t and re.search(r"\(\d+\)\s*$", t))):
        return True
    return False


def classify(t, state, first_on_doc=False):
    t1 = t.strip()
    nwords = len(t1.split())
    if first_on_doc and nwords < 60 and not re.search(r"[.。]$", t1):
        return "title"
    if CAPTION.match(t1):
        return "caption"
    if len(t1) <= 120 and (SECTION_NAMES.match(re.sub(r"^\d+(\.\d+)*\.?\s*", "", t1).strip().rstrip(".:")) or
                           (re.match(r"^(\d+(\.\d+){0,3}\.?|[IVX]+\.)\s+[A-Z\u4e00-\u9fff]", t1) and nwords <= 14 and not re.search(r"[.。]$", t1)) or
                           re.match(r"^#{1,6}\s", t1) or re.match(r"^\\(sub)*section", t1) or
                           (t1.isupper() and 1 <= nwords <= 12)):
        return "heading"
    if is_equation(t1):
        return "equation"
    digits = sum(c.isdigit() for c in t1)
    if len(t1) > 5 and digits / len(t1) > 0.35 and len(re.findall(r"[A-Za-z]{4,}", t1)) < 6:
        return "table"
    return "para"


def build_segments(raw, meta):
    """raw: list of (page, text). Handles classification, header/footer drop, cross-page merge."""
    segs, state = [], {"refs": False}
    for page, text in raw:
        md_head = re.match(r"^#{1,6}\s+(.*)$", text.strip(), re.S)
        if md_head:
            text = md_head.group(1).strip()
        kind = "heading" if md_head else classify(text, state, first_on_doc=(not segs and page == 1))
        plain = re.sub(r"^\d+(\.\d+)*\.?\s*|^#+\s*", "", text.strip()).strip().rstrip(".:")
        if kind == "heading":
            if REF_START.match(plain):
                state["refs"] = True
            elif state["refs"] and REF_END.match(plain):
                state["refs"] = False
        elif state["refs"] and kind in ("para", "table", "front"):
            kind = "reference"
        segs.append({"page": page, "pages": [page] if page else [], "kind": kind, "src": text.strip(), "flags": []})
    # cross-page / cross-column merge
    merged = []
    for s in segs:
        p = merged[-1] if merged else None
        adjacent = p and (s["page"] == p["page"] or (s["page"] and p["pages"] and s["page"] == p["pages"][-1] + 1))
        if adjacent and p["kind"] == "para" and s["kind"] == "para" and not re.search(r"[.!?。！？:;\"”)\]]\s*$", p["src"]):
            if re.match(r"[a-z\u4e00-\u9fff,;(]", s["src"]):
                p["src"] = join_lines([p["src"], s["src"]])
                if s["page"] and s["page"] not in p["pages"]:
                    p["pages"].append(s["page"])
                    p["flags"].append("merged_across_page")
                continue
            elif s["page"] != p["page"]:
                p["flags"].append("possible_page_break_split")
                s["flags"].append("possible_page_break_split")
        merged.append(s)
    seen_heading = False
    for i, s in enumerate(merged, 1):
        s["id"] = "S%04d" % i
        s["action"] = "keep" if s["kind"] in ("equation", "reference") else "translate"
        if s["kind"] == "heading":
            seen_heading = True
        # Short front matter is only a review candidate, never silently excluded.
        if s["kind"] == "para" and not seen_heading and i > 1 and s["page"] == 1:
            w = len(s["src"].split())
            if w < 25 or not re.search(r"[.。]\s", s["src"] + " "):
                s["flags"].append("front_matter_candidate")
    return merged


def read_text_file(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".docx":
        import docx
        d = docx.Document(path)
        out = []
        for p in d.paragraphs:
            if p.text.strip():
                out.append(("#" if p.style.name.lower().startswith("heading") else "") + p.text.strip())
        return "\n\n".join(("# " + o[1:]) if o.startswith("#") else o for o in out)
    with open(path, encoding="utf-8", errors="replace") as f:
        t = f.read()
    if ext in (".html", ".htm"):
        t = re.sub(r"(?is)<(script|style).*?</\1>", "", t)
        t = re.sub(r"(?i)</(p|h\d|div|li|tr)>", "\n\n", t)
        t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return t


def cmd_extract(a):
    os.makedirs(WORK, exist_ok=True)
    path = a.input
    if not os.path.exists(path):
        die("input not found: %s" % path)
    if os.path.exists(SEG()):
        die("segments already exist; resume with batch, or choose a fresh LT_WORK directory")
    ext = os.path.splitext(path)[1].lower()
    meta = {"source_file": path, "tgt": a.tgt, "src_lang": a.src, "text_layer": True,
            "pages_without_text": [], "ocr_pages": [], "dropped_running": [], "backend": None}
    with open(path, "rb") as f:
        meta["source_sha256"] = hashlib.sha256(f.read()).hexdigest()
    meta["requested_pages"] = a.pages
    raw = []
    if ext == ".pdf":
        rng = sorted(parse_pages(a.pages) or [])
        first, last = (rng[0], rng[-1]) if rng else (None, None)
        pages = bbox_pages(path, first, last)
        meta["backend"] = "pdftotext-bbox-layout"
        if pages is None:
            pages = fallback_pages(path, first, last)
            meta["backend"] = "pdfplumber/pypdf fallback"
        want = parse_pages(a.pages)
        pages = [p for p in pages if not want or p["page"] in want]
        if want and set(want) != {p["page"] for p in pages}:
            die("some requested pages are unavailable; verify physical PDF page range")
        jsave(os.path.join(WORK, "extracted_blocks.json"), pages)
        meta["n_pages"] = len(pages)
        # running header/footer detection
        cnt = Counter()
        for p in pages:
            for b in p["blocks"]:
                t = re.sub(r"\d+", "#", join_lines([l[2] for l in b["lines"]]))
                if len(t) < 100:
                    cnt[t] += 1
        for p in pages:
            nchars = sum(len(l[2]) for b in p["blocks"] for l in b["lines"])
            if nchars < 40:
                txt = ocr_page(path, p["page"], a.ocr_lang) if a.ocr else None
                if txt and len(txt.strip()) > 40:
                    meta["ocr_pages"].append(p["page"])
                    for chunk in re.split(r"\n\s*\n", txt):
                        if chunk.strip():
                            raw.append((p["page"], join_lines(chunk.split("\n"))))
                    continue
                meta["pages_without_text"].append(p["page"])
                continue
            for b in p["blocks"]:
                full = join_lines([l[2] for l in b["lines"]])
                norm = re.sub(r"\d+", "#", full)
                y0, y1, H = b["bbox"][1], b["bbox"][3], p["H"]
                edge = H > 1 and (y0 < 0.07 * H or y1 > 0.93 * H)
                if edge and (re.fullmatch(r"[\d\s\-–]+", full) or (len(pages) >= 3 and cnt[norm] >= 2 and len(full) < 100)):
                    meta["dropped_running"].append({"page": p["page"], "text": full[:80]})
                    continue
                if b.get("plain"):
                    raw.append((p["page"], full))
                else:
                    for para in split_block_paragraphs(b):
                        raw.append((p["page"], para))
        if meta["pages_without_text"]:
            meta["text_layer"] = False
    elif ext in (".txt", ".md", ".tex", ".docx", ".html", ".htm", ".rst"):
        t = read_text_file(path)
        meta["backend"] = "plain-text"
        with open(os.path.join(WORK, "extracted_source.txt"), "w", encoding="utf-8") as f:
            f.write(t)
        want = parse_pages(a.pages)
        has_pages = "\f" in t
        if want and (not has_pages or max(want) > len(t.split("\f"))):
            die("text has no verified pagination or selected page is unavailable")
        for pno, page_text in enumerate(t.split("\f"), 1):
            if want and pno not in want:
                continue
            for chunk in re.split(r"\n\s*\n", page_text):
                if chunk.strip():
                    raw.append((pno if has_pages else None, join_lines(chunk.split("\n")) if not chunk.lstrip().startswith(("$$", "\\begin")) else chunk.strip()))
    else:
        die("unsupported input type: %s" % ext)
    segs = build_segments(raw, meta)
    for sg in segs:
        sg["source_sha256"] = hashlib.sha256(sg["src"].encode("utf-8")).hexdigest()
        if "\ufffd" in sg["src"]:
            sg["flags"].append("unreadable_glyph")
        if sg["pages"] and set(sg["pages"]) & set(meta["ocr_pages"]):
            sg["flags"].append("ocr_text")
    if not segs:
        meta["warning"] = "NO TEXT EXTRACTED: report status=unable/partial with reason; do not fabricate"
    jsave(SEG(), {"meta": meta, "segments": segs})
    tr = [s for s in segs if s["action"] == "translate"]
    words = sum(len(s["src"].split()) for s in tr)
    chars = sum(len(s["src"]) for s in tr)
    print("segments=%d translate=%d keep=%d words~%d chars=%d backend=%s" %
          (len(segs), len(tr), len(segs) - len(tr), words, chars, meta["backend"]))
    print("est. batches @9000 chars: %d" % max(1, -(-chars // 9000)))
    for k in ("pages_without_text", "ocr_pages"):
        if meta[k]:
            print("%s: %s" % (k, meta[k]))
    print("kinds:", dict(Counter(s["kind"] for s in segs)))
    flagged = [s["id"] for s in segs if s["flags"]]
    if flagged:
        print("flagged (page-break splits etc.):", flagged[:20])
    print("wrote", SEG())


def load_segs():
    d = jload(SEG())
    if not d:
        die("run `lt.py extract` first")
    return d


def cmd_mark(a):
    d = load_segs()
    ids = set()
    for part in a.ids.split(","):
        if "-" in part:
            x, y = part.split("-")
            lo, hi = int(x.lstrip("S")), int(y.lstrip("S"))
            ids.update("S%04d" % i for i in range(lo, hi + 1))
        else:
            ids.add("S%04d" % int(part.lstrip("S")))
    n = 0
    for s in d["segments"]:
        if s["id"] in ids:
            s["action"] = a.as_
            n += 1
            if a.kind:
                s["kind"] = a.kind
    jsave(SEG(), d)
    print("marked %d segments as %s" % (n, a.as_))


# ----------------------------------------------------------------------------
# glossary
# ----------------------------------------------------------------------------
STOP = set("a an the of in on at to for from by with and or but as is are was were be been being this that these those it its their our we they which who whom whose than then there here into onto over under between among within without not no can could may might will would should also such more most less least very using used use based".split())


def glo_load():
    rows = []
    if os.path.exists(GLO()):
        with open(GLO(), encoding="utf-8") as f:
            for r in csv.reader(f, delimiter="\t"):
                if not r or r[0].startswith("#") or r[0] == "src":
                    continue
                r += [""] * (5 - len(r))
                rows.append({"src": r[0].strip(), "tgt": r[1].strip(), "status": r[2].strip() or "locked",
                             "avoid": [x.strip() for x in r[3].split("|") if x.strip()], "note": r[4].strip()})
    return rows


def glo_save(rows):
    with open(GLO(), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["src", "tgt", "status", "avoid", "note"])
        for r in rows:
            w.writerow([r["src"], r["tgt"], r["status"], "|".join(r["avoid"]), r["note"]])


def term_re(src):
    flags = 0 if (src.isupper() or re.search(r"[A-Z].*[A-Z]", src)) and " " not in src else re.I
    pat = re.escape(src).replace(r"\ ", r"[\s\-]+")
    return re.compile(r"(?<![A-Za-z0-9])" + pat + r"(?:s|es)?(?![A-Za-z0-9])", flags)


def cmd_glossary(a):
    os.makedirs(WORK, exist_ok=True)
    rows = glo_load()
    if a.op == "init":
        d = load_segs()
        tr = [s for s in d["segments"] if s["action"] == "translate"]
        text = "\n".join(s["src"] for s in tr)
        have = {r["src"].lower() for r in rows}
        cands = {}
        # 1. 'Full Name (ABBR)' patterns
        for m in re.finditer(r"((?:[A-Za-z][A-Za-z\-]+\s+){1,6}[A-Za-z][A-Za-z\-]+)\s*\(([A-Z][A-Za-z0-9\-]{1,9}s?)\)", text):
            full, ab = m.group(1).split(), m.group(2).rstrip("s")
            for k in range(1, min(len(full), 7) + 1):
                cand = full[-k:]
                ini = "".join(w[0] for w in cand).lower()
                if ini == ab.lower() or (ab.lower().startswith(cand[0][0].lower()) and len(ab) == len(cand)):
                    cands[" ".join(cand)] = ("abbr", ab)
                    cands[ab] = ("abbr-of", " ".join(cand))
                    break
        # 2. frequent n-grams
        words = re.findall(r"[A-Za-z][A-Za-z\-]+", text)
        low = [w.lower() for w in words]
        ng = Counter()
        for n in (2, 3):
            for i in range(len(low) - n + 1):
                g = low[i:i + n]
                if g[0] in STOP or g[-1] in STOP or any(len(x) < 3 for x in g):
                    continue
                ng[" ".join(g)] += 1
        def noisy(g):
            w = g.split()
            return (w[0].endswith(("ly", "ed", "ing")) or w[-1].endswith(("ly", "ed")) or
                    any(x in ("thus", "however", "because", "while", "when", "where", "since", "both", "each") for x in w))
        keep = {g: c for g, c in ng.items() if c >= a.min_freq and not noisy(g)}
        for g in list(keep):
            if len(g.split()) == 2 and any(len(h.split()) == 3 and keep[h] >= keep[g] and (h.startswith(g + " ") or h.endswith(" " + g)) for h in keep):
                del keep[g]
        for g, c in sorted(keep.items(), key=lambda kv: -kv[1] * len(kv[0]))[:60]:
            cands.setdefault(g, ("freq%d" % c, ""))
        # 3. heading / title words
        for s in d["segments"]:
            if s["kind"] in ("title", "heading") and len(s["src"].split()) <= 8:
                cands.setdefault(re.sub(r"^\d+(\.\d+)*\.?\s*", "", s["src"]).strip(), ("heading", ""))
        added = 0
        for k, (why, extra) in cands.items():
            if k.lower() in have or len(k) < 2:
                continue
            rows.append({"src": k, "tgt": "", "status": "candidate", "avoid": [], "note": why + (":" + extra if extra else "")})
            added += 1
        glo_save(rows)
        print("glossary candidates added: %d (total %d) -> %s" % (added, len(rows), GLO()))
        print("NEXT: fill the tgt column (keep the ~25-60 truly domain-specific terms, drop noise), set status=locked.")
        print("Fast path: lt.py glossary import <file.tsv>  (src<TAB>tgt[<TAB>status<TAB>avoid|a|b<TAB>note])")
    elif a.op == "import":
        by = {r["src"].lower(): r for r in rows}
        n = 0
        with open(a.arg, encoding="utf-8") as f:
            for line in f:
                if not line.strip() or line.startswith("#") or line.startswith("src\t"):
                    continue
                c = (line.rstrip("\n").split("\t") + [""] * 5)[:5]
                if not c[0].strip():
                    continue
                r = {"src": c[0].strip(), "tgt": c[1].strip(), "status": (c[2].strip() or ("locked" if c[1].strip() else "candidate")),
                     "avoid": [x for x in c[3].split("|") if x.strip()], "note": c[4].strip()}
                if r["src"].lower() in by:
                    by[r["src"].lower()].update(r)
                else:
                    rows.append(r)
                    by[r["src"].lower()] = r
                n += 1
        glo_save(rows)
        print("imported/updated %d entries; total %d" % (n, len(rows)))
    elif a.op == "show":
        for r in rows:
            print("%-9s %-40s => %-24s avoid=%s %s" % (r["status"], r["src"], r["tgt"], "|".join(r["avoid"]), r["note"]))
    elif a.op == "prune":
        rows = [r for r in rows if r["tgt"]]
        glo_save(rows)
        print("kept %d entries with a translation (empty candidates dropped)" % len(rows))
    elif a.op == "lint":
        bad = 0
        seen = {}
        for r in rows:
            if r["status"] == "locked" and not r["tgt"]:
                print("locked without tgt:", r["src"]); bad += 1
            if r["src"].lower() in seen:
                print("duplicate:", r["src"]); bad += 1
            seen[r["src"].lower()] = 1
            if r["tgt"] in r["avoid"]:
                print("tgt listed in avoid:", r["src"]); bad += 1
        print("lint issues:", bad)
    else:
        die("glossary op must be init|import|show|prune|lint")


def active_terms():
    return [r for r in glo_load() if r["tgt"] and r["status"] in ("locked", "proposed", "")]


# ----------------------------------------------------------------------------
# batches / ingest / status
# ----------------------------------------------------------------------------
def cmd_batch(a):
    d = load_segs()
    trn = jload(TRN(), {})
    segs = d["segments"]
    if a.ids:
        want = set()
        for part in a.ids.split(","):
            if "-" in part:
                x, y = part.split("-")
                want.update("S%04d" % i for i in range(int(x.lstrip("S")), int(y.lstrip("S")) + 1))
            else:
                want.add("S%04d" % int(part.lstrip("S")))
        todo = [s for s in segs if s["id"] in want]
    elif a.flagged:
        rep = jload(CHK(), {"issues": []})
        bad = {i["id"] for i in rep["issues"] if i["severity"] in ("error",) or (a.include_review and i["severity"] == "review")}
        todo = [s for s in segs if s["id"] in bad]
    else:
        todo = [s for s in segs if s["action"] == "translate" and s["id"] not in trn]
    if not todo:
        print("ALL DONE: nothing left to batch.")
        return
    chosen, size = [], 0
    for s in todo:
        if chosen and size + len(s["src"]) > a.max_chars:
            break
        chosen.append(s)
        size += len(s["src"])
    terms = active_terms()
    hits = []
    for t in terms:
        rx = term_re(t["src"])
        if any(rx.search(s["src"]) for s in chosen):
            hits.append(t)
    idx = {s["id"]: i for i, s in enumerate(segs)}
    first = idx[chosen[0]["id"]]
    ctx = ""
    for s in reversed(segs[:first]):
        if s["id"] in trn and s["action"] == "translate":
            ctx = "%s: %s" % (s["id"], trn[s["id"]]["tgt"][-220:])
            break
    nb = len(os.listdir(os.path.join(WORK, "batches"))) if os.path.isdir(os.path.join(WORK, "batches")) else 0
    path = os.path.join(WORK, "batches", "batch_%03d.src.md" % (nb + 1))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    L = ["# BATCH %03d  (%d segments, %d chars, %d still pending overall)" % (nb + 1, len(chosen), size, len(todo)),
         "Write the translation as: '@@<ID>' line, then the translation, optional '%% note: ...' lines. Output ALL ids below, in order.",
         "Keep numbers/units/formulas/citations/figure labels verbatim. Use locked glossary terms EXACTLY.", ""]
    if hits:
        L.append("## LOCKED GLOSSARY (in this batch)")
        for t in hits:
            L.append("- %s => %s%s" % (t["src"], t["tgt"], ("   [avoid: %s]" % ", ".join(t["avoid"]) if t["avoid"] else "")))
        L.append("")
    if ctx:
        L.append("## PREVIOUS TRANSLATED TAIL (context only, do not retranslate)")
        L.append(ctx)
        L.append("")
    L.append("## SOURCE")
    for s in chosen:
        pg = ("p.%s" % "-".join(map(str, s["pages"]))) if s["pages"] else "-"
        old = ""
        if s["id"] in trn:
            old = "\n[PREVIOUS TRANSLATION - fix it]: " + trn[s["id"]]["tgt"]
        L.append("@@%s [%s, %s%s]\n%s%s\n" % (s["id"], pg, s["kind"], (", flags=" + ",".join(s["flags"])) if s["flags"] else "", s["src"], old))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print("\n".join(L))
    print("\n[batch file: %s]  Save your answer to %s then run: lt.py ingest <file>" % (path, path.replace(".src.md", ".tgt.txt")))


def parse_tgt(text):
    blocks, cur = [], None
    for line in text.split("\n"):
        m = re.match(r"^@@\s*(S\d{3,6})\b.*$", line)
        if m:
            cur = {"id": m.group(1), "body": [], "notes": []}
            blocks.append(cur)
        elif cur is not None:
            if line.startswith("%%"):
                cur["notes"].append(line[2:].strip())
            else:
                cur["body"].append(line)
    for b in blocks:
        b["tgt"] = "\n".join(b["body"]).strip()
    return blocks


def cmd_ingest(a):
    d = load_segs()
    ids = {s["id"]: s for s in d["segments"]}
    trn = jload(TRN(), {})
    with open(a.file, encoding="utf-8") as f:
        blocks = parse_tgt(f.read())
    batch_ids = [b["id"] for b in blocks]
    invalid = (not blocks or len(set(batch_ids)) != len(batch_ids) or
               any(b["id"] not in ids or not b["tgt"] for b in blocks))
    if invalid:
        die("batch rejected atomically: empty, duplicate/unknown ID, or empty translation; existing translations unchanged")
    order = {s["id"]: i for i, s in enumerate(d["segments"])}
    if batch_ids != sorted(batch_ids, key=order.get):
        die("batch IDs out of source order; existing translations unchanged")
    seen, ok, bad = set(), 0, []
    for b in blocks:
        if b["id"] not in ids:
            bad.append("unknown id %s" % b["id"]); continue
        if b["id"] in seen:
            bad.append("duplicate id %s in file" % b["id"]); continue
        seen.add(b["id"])
        if not b["tgt"]:
            bad.append("empty translation for %s" % b["id"]); continue
        prev = trn.get(b["id"])
        rec = {"tgt": b["tgt"], "notes": b["notes"], "file": os.path.basename(a.file), "rev": (prev["rev"] + 1) if prev else 1,
               "history": (prev.get("history", []) + [{"rev": prev["rev"], "tgt": prev["tgt"], "file": prev["file"]}]) if prev else []}
        if b["tgt"] == "[KEEP]":
            rec["tgt"] = ids[b["id"]]["src"]; rec["state"] = "kept"
        elif b["tgt"].startswith("[未译"):
            rec["state"] = "untranslated"
        else:
            rec["state"] = "translated"
        rec["source_sha256"] = hashlib.sha256(ids[b["id"]]["src"].encode("utf-8")).hexdigest()
        trn[b["id"]] = rec
        ok += 1
    jsave(TRN(), trn)
    print("ingested %d segments from %s" % (ok, a.file))
    if bad:
        print("PROBLEMS:"); [print("  -", x) for x in bad]
    pending = [s["id"] for s in d["segments"] if s["action"] == "translate" and s["id"] not in trn]
    print("pending translate segments: %d %s" % (len(pending), pending[:8]))


def cmd_status(a):
    d = load_segs()
    trn = jload(TRN(), {})
    segs = d["segments"]
    tr = [s for s in segs if s["action"] == "translate"]
    done = [s for s in tr if s["id"] in trn and trn[s["id"]]["state"] == "translated"]
    unt = [s["id"] for s in tr if s["id"] in trn and trn[s["id"]]["state"] == "untranslated"]
    pend = [s["id"] for s in tr if s["id"] not in trn]
    print("translate=%d done=%d marked-untranslated=%d pending=%d keep=%d" % (len(tr), len(done), len(unt), len(pend), len(segs) - len(tr)))
    if pend:
        print("pending ids:", pend[:30], "..." if len(pend) > 30 else "")
    rep = jload(CHK())
    if rep:
        print("last check:", rep["summary"])


# ----------------------------------------------------------------------------
# checks
# ----------------------------------------------------------------------------
SUPER = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
UNITS = r"(?:°C|°F|℃|%|‰|ppm|ppb|dB|Å|K|nm|[μµ]m|mm|cm|km|m|[μµ]s|ms|s|min|h|Hz|kHz|MHz|GHz|THz|eV|keV|MeV|GeV|TeV|J|kJ|mol|mmol|[μµ]mol|nmol|mM|[μµ]M|nM|pM|M|L|mL|[μµ]L|g|mg|[μµ]g|ng|kg|Pa|kPa|MPa|GPa|bar|atm|W|mW|kW|MW|V|mV|kV|A|mA|T|mT|N|kN|Da|kDa|MDa|rpm|bp|kb|Mb|Gb|GB|MB|TB|kB|fps|mAh|Ah|Wh|kWh|cd|lm|lx)"
UNIT_PAIR = re.compile(r"(?<![A-Za-z\d.])([-−–+±]?\d+(?:[.,]\d+)?)\s?(" + UNITS + r"(?:[/·⋅]" + UNITS + r"(?:[⁻\d\^\-]+)?)*(?:[⁻\^][\d⁰¹²³⁴⁵⁶⁷⁸⁹\-]+)?)(?![A-Za-z])")
NUM = re.compile(r"(?<![A-Za-z\d_.^])[-−–+±]?(?:\d+(?:[.,]\d+)*|\.\d+)(?:[eE][-+]?\d+|\s?[×x]\s?10\^?[-−–+]?\d+)?")
REFLBL = re.compile(r"\b(Figs?\.?|Figures?|Tables?|Eqs?\.?|Equations?|Scheme|Sec\.|Sections?|Appendix|Chapter)\s*\(?\s*([A-Z]?\d+(?:\.\d+)*[a-zA-Z]?)\)?")
REFLBL_ZH = re.compile(r"(图|表|式|公式|方程|方案|附录|Figs?\.?|Figures?|Tables?|Eqs?\.?|Equations?|Scheme|Sec\.|Sections?)\s*[（(]?\s*([A-Z]?\d+(?:\.\d+)*[a-zA-Z]?)")
SEC_ZH = re.compile(r"第\s*(\d+(?:\.\d+)*)\s*(节|章)")
FAM = {"fig": "F", "figs": "F", "figure": "F", "figures": "F", "图": "F", "table": "T", "tables": "T", "表": "T",
       "eq": "E", "eqs": "E", "equation": "E", "equations": "E", "式": "E", "公式": "E", "方程": "E",
       "scheme": "S", "方案": "S", "sec": "Sec", "section": "Sec", "sections": "Sec", "chapter": "Sec", "章": "Sec", "节": "Sec",
       "appendix": "A", "附录": "A"}
CITE_NUM = re.compile(r"\[(\d+(?:\s*[,，;；–—\-]\s*\d+)*)\]")
CITE_AY = re.compile(r"([A-Z][A-Za-z\u00C0-\u024F\-']+)(?: et al\.?|(?: and| &) [A-Z][A-Za-z\-']+)?,?\s+((?:19|20)\d\d[a-z]?)")
TEX = re.compile(r"\$\$.+?\$\$|\$[^$\n]+\$|\\\(.+?\\\)|\\\[.+?\\\]", re.S)
MIXED = re.compile(r"(?<![A-Za-z0-9\-])(?=[A-Za-z\-]*\d)(?=[A-Za-z\d\-+]*[A-Za-z])[A-Za-z\d][A-Za-z\d\-+]*(?![A-Za-z0-9])")
ACRO = re.compile(r"(?<![A-Za-z])[A-Z]{2,}[a-z]?s?(?![A-Za-z])")
SYMS = "±×÷≈≠≤≥∼→←↔∂∇∑∏∫√∞αβγδεζηθικλμνξπρστυφχψωΔΘΛΞΠΣΦΨΩ°′″∈∉∪∩⊂⊃"

NEG_SRC = re.compile(r"\b(not|no|never|neither|nor|none|cannot|without|absen(?:ce|t)|lack(?:s|ed|ing)?|fail(?:s|ed|ure)?|unable|inability|"
                     r"un(?:likely|changed|affected|related|known|clear|stable|able)|insignificant|negligible|rather than|instead of|"
                     r"unlike|prevent(?:s|ed)?|avoid(?:s|ed)?|eliminat\w+|exclud\w+|free of|devoid|except|"
                     r"in(?:active|effective|sufficient|dependent|consistent|compatible|significant)|non-?\w+)\b|n't|\bnor\b", re.I)
NEG_ZH = re.compile(r"不|未|没|无|非|否|勿|缺|免|难以|而非|除外|阻止|消除|避免|排除|失败|抑制|差异|相反|区别")
NEG_ZH_STRICT = re.compile(r"没有|并非|从未|不是|不能|无法|未能|尚未|不会|不应|不可|并未|而非|不含|未见|不存在|没能")
ZH_NEG_FALSE = re.compile(r"不同|不断|不仅|不论|不但|不管|不少|不得不|不妨|不久|无论|无数|无限|无关|无疑|不可或缺")
LIMITS = [
    ("only", re.compile(r"\b(only|merely|solely|exclusively|sole|just)\b", re.I), re.compile(r"仅|只|唯一|单独|唯有|专门|才|独有|惟")),
    ("at-least", re.compile(r"\bat least\b|\bno (?:fewer|less) than\b|\bminimum\b", re.I), re.compile(r"至少|不少于|不低于|最少|起码|以上|不小于|最低|下限")),
    ("at-most", re.compile(r"\bat most\b|\bup to\b|\bno more than\b|\bmaximum\b|\bnot exceed\w*", re.I), re.compile(r"至多|最多|不超过|不高于|以下|高达|多达|上限|不大于|最高|不多于|至")),
    ("approx", re.compile(r"\b(approximately|roughly|about|nearly|almost|around|circa|~)\b", re.I), re.compile(r"约|大约|左右|近|将近|几乎|大致|大概|差不多|粗略|接近|上下|~|∼")),
    ("except", re.compile(r"\b(except(?: for)?|unless|excluding)\b", re.I), re.compile(r"除|除非|除外|若非|不含|排除|不包括")),
    ("comparative", re.compile(r"\b(more than|less than|fewer than|greater than|higher than|lower than|exceed\w*)\b", re.I), re.compile(r"多于|少于|超过|不足|大于|小于|高于|低于|多|少|不到|以上|以下|更|比")),
    ("concession", re.compile(r"\b(although|though|even though|whereas|despite|in spite of|nevertheless|nonetheless|however)\b", re.I), re.compile(r"虽然|尽管|但是|但|然而|不过|却|即使|即便|而|然|仍|依然|尽管如此|虽")),
    ("cause", re.compile(r"\b(because|due to|owing to|thus|therefore|hence|consequently|as a result|resulting in|result in|leads? to|led to|thereby)\b", re.I), re.compile(r"因为|由于|因此|所以|故|从而|导致|使得|致使|以致|使|因而|引起|造成|结果|于是|为此|得以|因")),
    ("respectively", re.compile(r"\brespectively\b", re.I), re.compile(r"分别|依次|各|依序|对应")),
    ("hedge", re.compile(r"\b(may|might|could|possibly|possible|likely|potentially|probably|suggests?|appears?|seems?|presumably|perhaps)\b", re.I),
     re.compile(r"可能|或许|也许|有望|似乎|表明|提示|推测|大概|能够|可以|或|倾向|很可能|潜在|有可能|暗示|看来|显示|应|似|估计|推断|认为|能")),
    ("significance", re.compile(r"\bsignificant(?:ly)?\b", re.I), re.compile(r"显著|明显|有意义|重要|重大|可观|大幅|显着|意义|显然|实质")),
]


def norm_num_text(s):
    s = s.replace("−", "-").replace("–", "-").replace("—", "-").replace("％", "%").replace("µ", "μ").replace("℃", "°C")
    s = re.sub(r"([⁻⁺]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+)", lambda m: "^" + m.group(1).translate(SUPER), s)
    s = re.sub(r"\s*×\s*", "×", s)
    s = re.sub(r"(\d),(\d{3})(?!\d)", r"\1\2", s)
    return s


def strip_noise(s):
    """Remove spans whose digits are labels not quantities: citations, figure refs, tex math."""
    s = TEX.sub(" ", s)
    s = CITE_NUM.sub(" ", s)
    s = re.sub(r"[（(]\s*(?:19|20)\d\d[a-z]?\s*[)）]", " ", s)
    s = REFLBL.sub(" ", s)
    s = REFLBL_ZH.sub(" ", s)
    s = SEC_ZH.sub(" ", s)
    s = re.sub(r"^\s*(?:\d+(?:\.\d+)*\.?)\s+(?=\S)", "", s)  # leading heading numbers
    return s


def nums(s):
    s = norm_num_text(strip_noise(s))
    c = Counter()
    for m in NUM.finditer(s):
        t = m.group(0).strip().replace(" ", "").lstrip("+")
        c[t.lstrip("-") if False else t] += 1
    return c


def ref_labels(s, zh):
    c = Counter()
    for m in REFLBL.finditer(s):
        c[(FAM.get(m.group(1).lower().rstrip("."), m.group(1)), m.group(2))] += 1
    if zh:
        for m in REFLBL_ZH.finditer(REFLBL.sub(" ", s)):
            c[(FAM.get(m.group(1).lower().rstrip("."), m.group(1)), m.group(2))] += 1
        for m in SEC_ZH.finditer(s):
            c[("Sec", m.group(1))] += 1
    return c


def cite_set(s):
    out = Counter()
    for m in CITE_NUM.finditer(s.replace("［", "[").replace("］", "]").replace("【", "[").replace("】", "]")):
        out["[" + re.sub(r"\s*[,，;；]\s*", ",", re.sub(r"\s*[–—\-]\s*", "-", m.group(1))) + "]"] += 1
    return out


ABBR = re.compile(r"\b(Figs?|Eqs?|et al|e\.g|i\.e|vs|approx|No|Ref|Refs|Sec|Fig|Dr|cf|ca|Eq)\.")


def split_sents(text, zh_text):
    if zh_text:
        parts = re.split(r"(?<=[。！？；])", text)
    else:
        t = ABBR.sub(lambda m: m.group(0).replace(".", "\u0001"), text)
        t = re.sub(r"(\d)\.(\d)", "\\1\u0001\\2", t)
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\[\(\"“'])", t)
    return [p.replace("\u0001", ".").strip() for p in parts if p.strip()]


def cue_checks(src, tgt):
    """negation / limiting / causal / hedging cues; sentence-aligned when sentence counts match."""
    iss = []
    ss, ts = split_sents(src, False), split_sents(tgt, True)
    pairs = list(zip(ss, ts)) if len(ss) == len(ts) and len(ss) > 1 else [(src, tgt)]
    for k, (a, b) in enumerate(pairs, 1):
        where = (" [sentence %d/%d]" % (k, len(pairs))) if len(pairs) > 1 else ""
        sn = NEG_SRC.search(a)
        tn = NEG_ZH.search(ZH_NEG_FALSE.sub("", b))
        if sn and not tn:
            iss.append(("negation_dropped", "review", "source negation/absence cue '%s' has no counterpart%s: %s" % (sn.group(0), where, a[:90])))
        st = NEG_ZH_STRICT.search(b)
        if st and not sn:
            iss.append(("negation_added", "review", "translation negates ('%s') but source has no negation cue%s: %s" % (st.group(0), where, a[:90])))
        for name, rs, rt in LIMITS:
            ms = rs.search(a)
            if ms and not rt.search(b):
                iss.append(("%s_dropped" % name.replace("-", "_"), "review", "source '%s' (%s) has no counterpart%s" % (ms.group(0), name, where)))
    return iss


def check_segment(s, t, terms, zh):
    """returns list of (type, severity, message)."""
    iss = []
    src, tgt = s["src"], t["tgt"]
    if t.get("state") == "untranslated":
        return [("marked_untranslated", "review", tgt[:120])]
    if t.get("state") == "kept":
        return [("untranslated_keep", "error", "translate segment kept verbatim; translate it or explicitly mark it keep with source-based reason")]
    S, T = norm_num_text(src), norm_num_text(tgt)
    if re.sub(r"\W", "", src).lower() == re.sub(r"\W", "", tgt).lower() and len(src) > 25 and s["action"] == "translate":
        iss.append(("copied_source", "error", "translation equals source"))
    # numbers
    ns, nt = nums(src), nums(tgt)
    miss = ns - nt
    if miss:
        iss.append(("number_missing", "error", "number(s) in source not found in translation: %s" % ", ".join("%s (source x%d, translation x%d)" % (k, ns[k], nt[k]) for k in sorted(miss))))
    extra = nt - ns
    if extra:
        iss.append(("number_extra", "review", "number(s) in translation not in source: %s" % ", ".join(sorted(extra))))
    # number+unit pairs
    Tn = re.sub(r"\s", "", T).replace("·", "").replace("⋅", "")
    for m in UNIT_PAIR.finditer(strip_noise(S)):
        pair = re.sub(r"\s", "", m.group(1) + m.group(2)).replace("·", "").replace("⋅", "").lstrip("+")
        if pair not in Tn:
            iss.append(("unit_mismatch", "error", "'%s %s' not preserved as written (check unit/prefix/exponent)" % (m.group(1), m.group(2))))
    # figure/table/eq labels
    ls, lt_ = ref_labels(src, False), ref_labels(tgt, zh)
    lm = ls - lt_
    if lm:
        iss.append(("ref_label_missing", "error", "cross-reference label(s) missing/changed: %s" % ", ".join("%s%s (source x%d, translation x%d)" % (k + (ls[k], lt_[k])) for k in lm)))
    le = lt_ - ls
    if le:
        iss.append(("ref_label_extra", "review", "extra cross-reference label(s): %s" % ", ".join("%s%s" % k for k in le)))
    # citations
    cs = cite_set(src); ct = cite_set(tgt)
    if cs - ct:
        iss.append(("citation_missing", "error", "citation marker(s) missing/changed: %s" % ", ".join(cs - ct)))
    if ct - cs:
        iss.append(("citation_extra", "review", "citation marker(s) not in source: %s" % ", ".join(ct - cs)))
    for m in CITE_AY.finditer(src):
        if m.group(1) not in tgt or m.group(2) not in tgt:
            iss.append(("citation_missing", "error", "author-year citation '%s %s' not preserved" % (m.group(1), m.group(2))))
    # tex math must be verbatim
    for m in TEX.finditer(src):
        frag = re.sub(r"\s+", "", m.group(0))
        if frag not in re.sub(r"\s+", "", tgt):
            iss.append(("math_altered", "error", "inline math not verbatim: %s" % m.group(0)[:60]))
    # alnum tokens (H2O, p53, IL-6, ResNet-50) must be verbatim
    tok_s = Counter(strip_noise(src) and MIXED.findall(strip_noise(src)))
    tok_t = Counter(MIXED.findall(strip_noise(tgt)))
    tm = [k for k in tok_s if k not in tok_t and not re.fullmatch(r"\d+[A-Za-z]{0,2}", k) and not UNIT_PAIR.fullmatch(k)]
    tm = [k for k in tm if not re.fullmatch(r"\d+" + UNITS, k)]
    if tm:
        iss.append(("token_altered", "review", "alphanumeric token(s) not kept verbatim: %s" % ", ".join(tm[:8])))
    # symbols
    cs_, ct_ = Counter(c for c in src if c in SYMS), Counter(c for c in tgt if c in SYMS)
    sm = [k for k in cs_ if ct_[k] < cs_[k]]
    if sm:
        iss.append(("symbol_missing", "review", "symbols dropped: %s" % " ".join(sm)))
    # acronyms
    gl_src = {t_["src"] for t_ in terms}
    am = [a for a in set(ACRO.findall(strip_noise(src))) if a not in tgt and a not in gl_src and a.rstrip("s") not in tgt]
    if am and zh:
        iss.append(("acronym_dropped", "review", "acronym(s) not kept: %s" % ", ".join(sorted(am)[:8])))
    if zh and s["action"] == "translate":
        words = len(re.findall(r"[A-Za-z]{2,}", TEX.sub(" ", src)))
        cj = len(re.findall(r"[\u4e00-\u9fff]", tgt))
        if words >= 12:
            r = cj / max(words, 1)
            if r < 0.9:
                iss.append(("possibly_omitted", "error" if r < 0.6 else "review", "translation short for source (%.2f CJK chars per source word) - sentence(s) may be dropped" % r))
            elif r > 3.6:
                iss.append(("possibly_padded", "review", "translation long for source (%.2f CJK chars/word) - added content?" % r))
        if re.search(r"(?:\b[A-Za-z][A-Za-z\-']*\b[\s,;]+){10,}", TEX.sub(" ", CITE_NUM.sub(" ", tgt))) and s["kind"] not in ("reference",):
            iss.append(("untranslated_span", "review", "long English span left in translation"))
        iss.extend(cue_checks(src, tgt))
    # glossary
    for g in terms:
        rx = term_re(g["src"])
        if rx.search(src):
            if g["tgt"] not in tgt:
                iss.append(("term_missing", "error", "locked term '%s' must be '%s'" % (g["src"], g["tgt"])))
            for av in g["avoid"]:
                if av and av in tgt:
                    iss.append(("term_variant", "error", "term '%s' translated with banned variant '%s' (use '%s')" % (g["src"], av, g["tgt"])))
    return iss


def cmd_check(a):
    d = load_segs()
    trn = jload(TRN(), {})
    segs = d["segments"]
    zh = (d["meta"].get("tgt", "zh") or "zh").lower().startswith("zh")
    terms = active_terms()
    issues = []

    def add(sid, typ, sev, msg, page=None):
        issues.append({"id": sid, "page": page, "type": typ, "severity": sev, "message": msg})

    for s in segs:
        if "unreadable_glyph" in s["flags"]:
            add(s["id"], "unreadable_glyph", "error", "replacement glyph in source: inspect original before translating")
        if s["action"] != "translate":
            continue
        t = trn.get(s["id"])
        pg = s["pages"][0] if s["pages"] else None
        if not t:
            add(s["id"], "not_translated", "error", "no translation ingested", pg)
            continue
        current_hash = hashlib.sha256(s["src"].encode("utf-8")).hexdigest()
        if t.get("source_sha256") != current_hash:
            add(s["id"], "source_changed", "error", "source changed after translation; retranslate from current source", pg)
        seen_i = set()
        for typ, sev, msg in check_segment(s, t, terms, zh):
            if (typ, msg) in seen_i:
                continue
            seen_i.add((typ, msg))
            add(s["id"], typ, sev, msg, pg)
    # document-level
    ids = {s["id"] for s in segs}
    for k in trn:
        if k not in ids:
            add(k, "unknown_id", "error", "translation for unknown id")
    seen = defaultdict(list)
    for s in segs:
        t = trn.get(s["id"])
        if t and s["action"] == "translate" and len(t["tgt"]) > 40:
            seen[re.sub(r"\s", "", t["tgt"])].append(s["id"])
    for k, v in seen.items():
        if len(v) > 1:
            add(v[1], "duplicate_translation", "error", "identical translation also used for %s" % v[0])
    for s in segs:
        for fl in s["flags"]:
            if fl == "ocr_text" and s["action"] == "translate":
                add(s["id"], "ocr_text", "review", "source text came from OCR: verify numbers/units/symbols against the page image before trusting", s["pages"][0] if s["pages"] else None)
            if fl == "possible_page_break_split":
                add(s["id"], "page_break_split", "review", "paragraph may be split across a page/column break; verify joined sense", s["pages"][0] if s["pages"] else None)
    # term usage
    usage = {}
    for g in terms:
        rx = term_re(g["src"])
        exp = ok = 0
        for s in segs:
            t = trn.get(s["id"])
            if t and s["action"] == "translate" and rx.search(s["src"]):
                exp += 1
                ok += (g["tgt"] in t["tgt"])
        if exp:
            usage[g["src"]] = {"tgt": g["tgt"], "segments_with_term": exp, "segments_using_locked_tgt": ok}
    n_err = sum(1 for i in issues if i["severity"] == "error")
    n_rev = sum(1 for i in issues if i["severity"] == "review")
    tr = [s for s in segs if s["action"] == "translate"]
    summary = {"segments_to_translate": len(tr), "translated": sum(1 for s in tr if s["id"] in trn),
               "errors": n_err, "review": n_rev, "glossary_terms_active": len(terms)}
    jsave(CHK(), {"summary": summary, "issues": issues, "term_usage": usage})
    order = {"error": 0, "review": 1}
    issues.sort(key=lambda i: (order[i["severity"]], i["id"]))
    lines = ["# Human review list", "", "errors=%d review=%d" % (n_err, n_rev), ""]
    for i in issues:
        lines.append("- [%s] %s p.%s %s: %s" % (i["severity"].upper(), i["id"], i["page"] or "-", i["type"], i["message"]))
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "human_review.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("CHECK:", summary)
    shown = 0
    for i in issues:
        if i["severity"] == "error" or a.verbose:
            print("  [%s] %s %s: %s" % (i["severity"], i["id"], i["type"], i["message"]))
            shown += 1
            if shown >= a.limit:
                print("  ... (see %s)" % CHK())
                break
    ids_err = sorted({i["id"] for i in issues if i["severity"] == "error"})
    if ids_err:
        print("FIX NEXT: lt.py batch --flagged   (re-translate ids: %s)" % ",".join(ids_err[:25]))
    if a.fail_on_error and n_err:
        sys.exit(1)


# ----------------------------------------------------------------------------
# render + result
# ----------------------------------------------------------------------------
def collect_rows():
    d = load_segs()
    trn = jload(TRN(), {})
    rep = jload(CHK(), {"issues": []})
    by = defaultdict(list)
    for i in rep["issues"]:
        by[i["id"]].append(i)
    rows = []
    for s in d["segments"]:
        t = trn.get(s["id"])
        rows.append({"id": s["id"], "page": s["pages"][0] if s["pages"] else None, "pages": s["pages"], "kind": s["kind"],
                     "action": s["action"], "src": s["src"],
                     "tgt": (t["tgt"] if t else (s["src"] if s["action"] == "keep" else "")),
                     "state": (t["state"] if t else ("kept-original" if s["action"] == "keep" else "pending")),
                     "notes": (t["notes"] if t else []), "rev": (t["rev"] if t else 0),
                     "issues": [{"type": i["type"], "severity": i["severity"], "message": i["message"]} for i in by.get(s["id"], [])],
                     "flags": s["flags"]})
    return d, rows


def cmd_render(a):
    d, rows = collect_rows()
    os.makedirs(OUT, exist_ok=True)
    md, bi, h = [], ["# 双语对照 / Bilingual", ""], []
    for r in rows:
        txt = r["tgt"] or "[未译: 尚未翻译]"
        if r["kind"] in ("title", "heading"):
            md.append("\n## " + txt + "\n")
        elif r["kind"] == "caption":
            md.append("*" + txt + "*\n")
        else:
            md.append(txt + "\n")
        loc = "p.%s" % "-".join(map(str, r["pages"])) if r["pages"] else "-"
        bi.append("### %s · %s · %s · %s" % (r["id"], loc, r["kind"], r["state"]))
        bi.append("> " + r["src"].replace("\n", "\n> "))
        bi.append("")
        bi.append(txt)
        for n in r["notes"]:
            bi.append("\n*译法依据/说明: %s*" % n)
        for i in r["issues"]:
            bi.append("\n*⚠ %s [%s]: %s*" % (i["type"], i["severity"], i["message"]))
        bi.append("")
        cls = " class=\"err\"" if any(i["severity"] == "error" for i in r["issues"]) else (" class=\"rev\"" if r["issues"] else "")
        h.append("<tr%s><td>%s<br>%s<br><small>%s</small></td><td>%s</td><td>%s%s</td></tr>" % (
            cls, r["id"], loc, r["kind"], html.escape(r["src"]), html.escape(txt).replace("\n", "<br>"),
            ("<div class=n>" + "<br>".join(html.escape(x) for x in r["notes"]) + "</div>") if r["notes"] else ""))
    with open(os.path.join(OUT, "translation.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    with open(os.path.join(OUT, "bilingual.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(bi))
    css = "body{font-family:system-ui,'Noto Sans CJK SC',sans-serif;margin:1.5rem}table{border-collapse:collapse;width:100%}td{border:1px solid #bbb;padding:6px;vertical-align:top;width:45%}td:first-child{width:10%}tr.err td{background:#ffe3e3}tr.rev td{background:#fff6dc}.n{color:#666;font-size:.85em;margin-top:4px}"
    with open(os.path.join(OUT, "bilingual.html"), "w", encoding="utf-8") as f:
        f.write("<!doctype html><meta charset=utf-8><title>Bilingual</title><style>%s</style><table><tr><th>ID/页</th><th>原文</th><th>译文</th></tr>%s</table>" % (css, "\n".join(h)))
    jsave(os.path.join(OUT, "bilingual.json"), rows)
    terms = active_terms()
    rep = jload(CHK(), {"term_usage": {}})
    with open(os.path.join(OUT, "glossary_final.tsv"), "w", encoding="utf-8") as f:
        f.write("src\ttgt\tsegments_with_term\tsegments_using_locked_tgt\n")
        for g in terms:
            u = rep.get("term_usage", {}).get(g["src"], {})
            f.write("%s\t%s\t%s\t%s\n" % (g["src"], g["tgt"], u.get("segments_with_term", 0), u.get("segments_using_locked_tgt", 0)))
    print("rendered: translation.md bilingual.md bilingual.html bilingual.json glossary_final.tsv (in %s)" % OUT)
    pdf = os.path.join(OUT, "bilingual.pdf")
    if a.pdf and shutil.which("chromium") or a.pdf and shutil.which("chromium-browser") or a.pdf and shutil.which("google-chrome"):
        b = shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome")
        subprocess.run([b, "--headless", "--no-sandbox", "--print-to-pdf=" + pdf, os.path.join(OUT, "bilingual.html")], capture_output=True)
        print("pdf preview:", pdf if os.path.exists(pdf) else "failed")


def contract_fields(c):
    if c is None:
        return []
    if isinstance(c, list):
        out = []
        for x in c:
            if isinstance(x, str):
                out.append(x)
            elif isinstance(x, dict):
                n = x.get("name") or x.get("field") or x.get("key")
                if n:
                    out.append(n)
        return out
    if isinstance(c, dict):
        for k in ("properties",):
            if isinstance(c.get(k), dict):
                return list(c[k].keys())
        for k in ("fields", "required", "keys", "output_fields", "required_fields"):
            if k in c:
                r = contract_fields(c[k])
                if r:
                    return r
        return [k for k in c.keys() if k not in ("type", "description", "title", "additionalProperties")]
    return []


def cmd_result(a):
    cmd_check(argparse.Namespace(verbose=False, limit=5, fail_on_error=False))
    d, rows = collect_rows()
    case = jload(a.case, {}) if a.case and os.path.exists(a.case) else {}
    rep = jload(CHK(), {"summary": {}, "issues": []})
    trn = jload(TRN(), {})
    tr = [r for r in rows if r["action"] == "translate"]
    pending = [r["id"] for r in tr if r["state"] == "pending"]
    unt = [r["id"] for r in tr if r["state"] == "untranslated"]
    n_err = rep["summary"].get("errors", 0)
    if not rows:
        status = "unable"
    elif pending or unt or d["meta"].get("pages_without_text"):
        status = "partial"
    elif n_err:
        status = "partial_unresolved_errors"
    else:
        status = "partial" if rep["summary"].get("review", 0) else "success"
    if a.status:
        status = a.status
    meta = d["meta"]
    case_id = case.get("case_id") or case.get("id") or case.get("caseId") or a.case_id or ""
    review = [{"id": i["id"], "page": i["page"], "type": i["type"], "severity": i["severity"], "message": i["message"]} for i in rep["issues"]]
    changes = []
    for sid, t in trn.items():
        for h in t.get("history", []):
            changes.append({"id": sid, "from_rev": h["rev"], "to_rev": h["rev"] + 1, "before": h["tgt"][:200], "after": t["tgt"][:200] if t["rev"] > h["rev"] else ""})
    base = {
        "case_id": case_id, "status": status,
        "sources": {"input_file": meta.get("source_file"), "extraction_backend": meta.get("backend"), "text_layer_complete": meta.get("text_layer"),
                    "pages_without_text": meta.get("pages_without_text"), "ocr_pages": meta.get("ocr_pages"),
                    "evidence_index": [{"id": r["id"], "page": r["page"], "kind": r["kind"], "src_excerpt": r["src"][:80]} for r in rows]},
        "uncertainty": {"pending_ids": pending, "marked_untranslated_ids": unt, "unresolved_error_count": n_err,
                        "review_items": review, "notes": a.note or ""},
        "change_records": changes,
        "artifacts": [f for f in ("translation.md", "bilingual.md", "bilingual.html", "bilingual.json", "glossary_final.tsv", "human_review.md") if os.path.exists(os.path.join(OUT, f))],
        "translation_stats": {"segments": len(rows), "translated": sum(1 for r in tr if r["state"] == "translated"), "pending": len(pending),
                              "check_summary": rep["summary"]},
    }
    bilingual = [{"id": r["id"], "page": r["page"], "kind": r["kind"], "source": r["src"], "translation": r["tgt"], "state": r["state"], "basis": r["notes"]} for r in rows]
    glos = [{"src": g["src"], "tgt": g["tgt"], "avoid": g["avoid"], "usage": rep.get("term_usage", {}).get(g["src"], {})} for g in active_terms()]
    full_text = "\n\n".join(r["tgt"] for r in rows if r["tgt"])
    out = dict(base)
    fields = contract_fields(case.get("output_contract")) if case else []
    missing = []

    def match(f):
        k = re.sub(r"[^a-z\u4e00-\u9fff]", "", f.lower())
        if "case" in k and "id" in k: return case_id
        if k in ("status", "runstatus", "state") or k.endswith("status"): return status
        if any(x in k for x in ("bilingual", "parallel", "align", "paragraph", "segment", "对照", "段落")): return bilingual
        if any(x in k for x in ("glossary", "term", "术语")): return glos
        if any(x in k for x in ("evidence", "source", "locator", "provenance", "citation", "依据", "来源")): return base["sources"]
        if any(x in k for x in ("uncertain", "limit", "caveat", "unverified", "humanreview", "review", "不确定")): return base["uncertainty"]
        if any(x in k for x in ("change", "revision", "edit", "modif")): return changes
        if any(x in k for x in ("check", "verif", "qa", "quality", "核验")): return {"summary": rep["summary"], "issues": review}
        if any(x in k for x in ("artifact", "file", "output")): return base["artifacts"]
        if any(x in k for x in ("stat", "summary", "metric")): return base["translation_stats"]
        if any(x in k for x in ("translation", "translated", "target", "text", "result", "answer", "译文")): return full_text
        return None
    for f in fields:
        if f in out and f not in ("sources", "uncertainty"):
            continue
        v = match(f)
        if v is None:
            missing.append(f)
        else:
            out[f] = v
    if a.extra:
        extra = jload(a.extra, {})
        out.update(extra)
        missing = [m for m in missing if m not in extra]
    for m in missing:
        out[m] = None
    os.makedirs(OUT, exist_ok=True)
    jsave(os.path.join(OUT, "result.json"), out)
    print("wrote %s  status=%s  contract_fields=%s" % (os.path.join(OUT, "result.json"), status, fields or "(none found in case.json)"))
    if missing:
        print("MISSING contract fields (set to null) - supply real values via --extra extra.json:", missing)
    if not case_id:
        print("WARNING: case_id empty - pass --case /input/case.json or --case-id")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("extract"); p.add_argument("input"); p.add_argument("--pages"); p.add_argument("--tgt", default="zh"); p.add_argument("--src", default="en")
    p.add_argument("--ocr", action="store_true", default=True); p.add_argument("--no-ocr", dest="ocr", action="store_false"); p.add_argument("--ocr-lang", default="eng"); p.set_defaults(f=cmd_extract)
    p = sp.add_parser("mark"); p.add_argument("--ids", required=True); p.add_argument("--as", dest="as_", choices=["keep", "translate"], required=True); p.add_argument("--kind"); p.set_defaults(f=cmd_mark)
    p = sp.add_parser("glossary"); p.add_argument("op"); p.add_argument("arg", nargs="?"); p.add_argument("--min-freq", type=int, default=3); p.set_defaults(f=cmd_glossary)
    p = sp.add_parser("batch"); p.add_argument("--max-chars", type=int, default=9000); p.add_argument("--ids"); p.add_argument("--flagged", action="store_true"); p.add_argument("--include-review", action="store_true"); p.set_defaults(f=cmd_batch)
    p = sp.add_parser("ingest"); p.add_argument("file"); p.set_defaults(f=cmd_ingest)
    p = sp.add_parser("status"); p.set_defaults(f=cmd_status)
    p = sp.add_parser("check"); p.add_argument("--verbose", action="store_true"); p.add_argument("--limit", type=int, default=40); p.add_argument("--fail-on-error", action="store_true"); p.set_defaults(f=cmd_check)
    p = sp.add_parser("render"); p.add_argument("--pdf", action="store_true"); p.set_defaults(f=cmd_render)
    p = sp.add_parser("result"); p.add_argument("--case", default="/input/case.json"); p.add_argument("--case-id"); p.add_argument("--status"); p.add_argument("--note"); p.add_argument("--extra"); p.set_defaults(f=cmd_result)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()

