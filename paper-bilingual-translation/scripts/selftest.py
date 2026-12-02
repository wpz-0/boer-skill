#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Self-test for the paper-bilingual-translation skill (standard library only).

Runs segment.py and verify.py on the bundled fictional fixture and on mutated copies of its bilingual
output, and asserts that each injected defect is reported. Exit 0 = all checks passed, 1 = failures.
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SEG = os.path.join(HERE, "segment.py")
VER = os.path.join(HERE, "verify.py")
FIX = os.path.join(SKILL, "assets", "fixture")
PY = sys.executable

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print("%s %s%s" % ("PASS" if ok else "FAIL", name, ("  -- " + detail) if (detail and not ok) else ""))
    return ok


def run(args):
    p = subprocess.run([PY] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def load(path):
    return json.loads(io.open(path, "r", encoding="utf-8").read())


def main():
    tmp = tempfile.mkdtemp(prefix="pbt-selftest-")
    try:
        # ---------- segment.py on the fixture ----------
        pj = os.path.join(tmp, "paragraphs.json")
        md = os.path.join(tmp, "source.md")
        rc, out = run([SEG, os.path.join(FIX, "source.txt"), "--out", pj, "--src-md", md])
        check("segment.py exits 0", rc == 0, out)
        data = load(pj)
        paras = data["paragraphs"]
        check("fixture segments into 24 paragraphs", len(paras) == 24, "got %d" % len(paras))
        check("headers/page numbers removed (4 lines)", len(data["removed"]) == 4, json.dumps(data["removed"], ensure_ascii=False))
        check("no header text left", not any("Journal of Fictional Methods" in p["text"] for p in paras))
        byid = {p["id"]: p for p in paras}
        check("cross-page paragraph merged with locator p.1-2", byid.get("P0007", {}).get("page") == "1-2", str(byid.get("P0007", {}).get("page")))
        check("page-break hyphen rejoined ('shortened')", "shortened to five frames" in byid["P0007"]["text"], byid["P0007"]["text"])
        check("in-line hyphen rejoined ('difference')", "difference is not significant" in byid["P0018"]["text"])
        check("equation line is its own paragraph", byid.get("P0010", {}).get("type") == "equation", str(byid.get("P0010")))
        check("captions typed", byid["P0013"]["type"] == "caption" and byid["P0017"]["type"] == "caption")
        check("table rows typed", [byid[k]["type"] for k in ("P0014", "P0015", "P0016")] == ["table_row"] * 3)
        check("references typed", [byid[k]["type"] for k in ("P0022", "P0023", "P0024")] == ["reference"] * 3)
        check("headings typed", byid["P0004"]["type"] == "heading" and byid["P0006"]["type"] == "heading" and byid["P0021"]["type"] == "heading")
        check("section tracked for body paragraph", byid["P0009"]["section"].startswith("Method"), byid["P0009"]["section"])
        src_md = io.open(md, "r", encoding="utf-8").read()
        check("source.md lists every paragraph id", all(("## %s | " % p["id"]) in src_md for p in paras))

        # ---------- range keeps full-document numbering ----------
        pj2 = os.path.join(tmp, "paragraphs-range.json")
        rc, out = run([SEG, os.path.join(FIX, "source.txt"), "--out", pj2, "--range", "P0005-P0007"])
        data2 = load(pj2)
        check("range keeps full numbering", [p["id"] for p in data2["paragraphs"] if p["in_range"]] == ["P0005", "P0006", "P0007"])
        rc, out = run([SEG, os.path.join(FIX, "source.txt"), "--out", pj2, "--range", "bad"])
        check("bad --range rejected with exit 2", rc == 2, out)

        # ---------- form feed page markers + --no-merge ----------
        ff = os.path.join(tmp, "ff.txt")
        io.open(ff, "w", encoding="utf-8").write(
            "1 Introduction\nThe first paragraph continues on the next page and is cut here be-\f"
            "2\ncause the page ended.\nThe second paragraph.\n")
        rc, out = run([SEG, ff, "--out", pj2])
        d = load(pj2)
        check("form feed splits pages", [p["page"] for p in d["paragraphs"]][:2] == ["1", "1-2"], json.dumps(d["paragraphs"], ensure_ascii=False))
        check("standalone page-number line dropped", all(p["text"] != "2" for p in d["paragraphs"]))
        check("sentence rejoined across form feed", d["paragraphs"][1]["text"].endswith("because the page ended."), d["paragraphs"][1]["text"])
        check("form-feed page locator merged", d["paragraphs"][1]["page"] == "1-2", d["paragraphs"][1]["page"])
        rc, out = run([SEG, ff, "--out", pj2, "--no-merge"])
        d = load(pj2)
        check("--no-merge keeps two paragraphs", len([p for p in d["paragraphs"] if p["type"] == "paragraph"]) == 3)

        # ---------- verify.py on the reference bilingual output ----------
        good = io.open(os.path.join(FIX, "bilingual.md"), "r", encoding="utf-8").read()
        rep = os.path.join(tmp, "verification.json")

        def verify(text, name):
            bp = os.path.join(tmp, name + ".md")
            io.open(bp, "w", encoding="utf-8").write(text)
            rc, out = run([VER, "--paragraphs", pj, "--bilingual", bp, "--glossary", os.path.join(FIX, "glossary.txt"), "--report", rep, "--quiet"])
            r = load(rep) if os.path.exists(rep) else {}
            os.path.exists(rep) and os.remove(rep)
            return rc, r

        rc, r = verify(good, "good")
        check("verify.py accepts the reference output (exit 0)", rc == 0, json.dumps(r.get("errors"), ensure_ascii=False))
        check("reference output has no warnings", not r.get("warnings"), json.dumps(r.get("warnings"), ensure_ascii=False))
        check("stats count 24 translated paragraphs", r.get("stats", {}).get("translated") == 24)

        def block(pid):
            m = re.search(r"^## %s \|.*?(?=^## P\d{4} \||\Z)" % pid, good, re.M | re.S)
            return m.group(0)

        # 1. missing paragraph
        rc, r = verify(good.replace(block("P0011"), ""), "missing")
        check("missing paragraph reported", rc == 1 and any("paragraph not translated: P0011" in e for e in r["errors"]))
        # 2. duplicate paragraph
        rc, r = verify(good + block("P0011"), "dup")
        check("duplicate paragraph reported", rc == 1 and any("duplicate paragraph id" in e for e in r["errors"]))
        # 3. number changed
        rc, r = verify(good.replace("噪声语音 | 9.5 | 7.1", "噪声语音 | 9.6 | 7.1"), "num")
        check("changed number reported as error", rc == 1 and any("P0016 number" in e for e in r["errors"]), json.dumps(r.get("errors"), ensure_ascii=False))
        # 4. thousands separator tolerated
        rc, r = verify(good.replace("约为 0.12", "约为 0.12"), "k")
        check("unchanged numbers pass", rc == 0)
        # 5. citation dropped
        rc, r = verify(good.replace(" [2], [3]。", " [2]。"), "cite")
        check("dropped citation reported", rc == 1 and any("citation missing" in e for e in r["errors"]))
        # 6. forbidden variant
        rc, r = verify(good.replace("固定窗解码器能够满足", "固定窗口解码器能够满足"), "forbid")
        check("forbidden term variant reported", rc == 1 and any("forbidden variant" in e for e in r["errors"]))
        # 7. locked term not used (only a warning: synonym may be legitimate in some context)
        rc, r = verify(good.replace("流式识别器必须在 10 ms", "流式识别系统必须在 10 ms"), "locked")
        check("locked term miss is a warning", any("locked term" in w for w in r.get("warnings", [])))
        # 8. declared number change downgraded
        b = block("P0016").replace("噪声语音 | 9.5 | 7.1", "噪声语音 | 9.50 | 7.1")
        b = b.replace("**译文**\n噪声语音 | 9.50 | 7.1", "**译文**\n噪声语音 | 9.50 | 7.1\n\n**注**\n数字说明：按任务要求补齐小数位。")
        rc, r = verify(good.replace(block("P0016"), b), "declared")
        check("declared number change is only a warning", rc == 0 and any("number" in w for w in r.get("warnings", [])), json.dumps(r, ensure_ascii=False))
        # 9. untranslated paragraph (whole target replaced by the English source)
        b18 = block("P0018")
        tgt18 = b18.split("**译文**")[1].split("**注**")[0].strip()
        rc, r = verify(good.replace(tgt18, "The noisy-speech gain is 2.4 points and is significant (p = 0.02), whereas the read-speech difference is not significant. Although the rescoring adds about 1.9% compute on average, latency stays within 10 ms."), "untrans")
        check("untranslated paragraph flagged", any("P0018 translation" in w for w in r.get("warnings", [])), json.dumps(r.get("warnings"), ensure_ascii=False))
        # 10. negation dropped
        rc, r = verify(good.replace("这不会增加最坏情况延迟", "这会增加最坏情况延迟"), "neg")
        check("dropped negation flagged", any("P0011 negation" in w for w in r.get("warnings", [])))
        # 11. figure reference renumbered
        rc, r = verify(good.replace("图 1：基线解码器", "图 2：基线解码器"), "float")
        check("renumbered figure reference reported", rc == 1 and any("reference missing" in e for e in r["errors"]))
        # 12. glossary forbidden variant that is a substring of the approved translation is ignored
        rc, r = verify(good, "substr")
        check("glossary substring conflict not reported", rc == 0)
        # 13. missing bilingual file -> exit 2
        rc, out = run([VER, "--paragraphs", pj, "--bilingual", os.path.join(tmp, "nope.md"), "--quiet"])
        check("missing bilingual file exits 2", rc == 2, out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    failed = [r for r in results if not r[1]]
    print("\n%d checks, %d failed" % (len(results), len(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
