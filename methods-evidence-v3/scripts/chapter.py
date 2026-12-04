"""Compose and verify a manuscript from scoped facts and authored prose. Python 3.10+."""
import argparse
import csv
import io
import json
import re
import sys
from pathlib import Path
from evidence import audit, write_json


def json_file(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


TOKEN = re.compile(r"\{\{(value|cite|gap):([\w.-]+)\}\}")


def compose(root, plan, draft):
    root = Path(root)
    report = audit(root, plan)
    usable = set(report["usable_ids"])
    lookup = {f["id"]: f for f in plan["facts"]}
    gaps = {g["id"]: g for g in plan.get("questions", []) if g.get("state", "open") != "resolved"}
    parts, mapping, selected = [], [], []
    for i, para in enumerate(re.split(r"\n\s*\n", draft.strip()), 1):
        ids, open_items = [], []
        body = TOKEN.sub("", para)
        if re.search(r"\d", body) and not body.lstrip().startswith("#"):
            report["issues"].append({"code": "review_unbound_number", "paragraph": i, "text": body})

        def expand(match):
            kind, ident = match.groups()
            if kind == "gap":
                item = gaps[ident]
                open_items.append(ident)
                return item["editorial_note"]
            if ident not in usable:
                report["issues"].append({"code": "unsupported_prose_fact", "fact_id": ident, "paragraph": i})
                open_items.append(ident)
                return "【待确认 " + ident + "】"
            f = lookup[ident]
            ids.append(ident)
            if kind == "cite":
                return ""
            if ident not in selected:
                selected.append(ident)
            return str(f.get("literal", f["value"]))

        rendered = TOKEN.sub(expand, para).strip()
        if "{{" in rendered or "}}" in rendered:
            raise ValueError(f"Unexpanded expression in paragraph {i}")
        if not ids and not open_items and not rendered.startswith("#"):
            report["issues"].append({"code": "paragraph_without_evidence", "paragraph": i})
        parts.append(rendered)
        mapping.append({"paragraph": i, "text": rendered, "fact_ids": list(dict.fromkeys(ids)), "gap_ids": open_items})

    table = io.StringIO(newline="")
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(["id", "parameter", "value", "unit", "scope", "state", "source"])
    for ident in selected:
        f = lookup[ident]
        loc = f.get("source") or f.get("derivation")
        value = f.get("literal", f["value"])
        if "literal" in f:
            # Keep significant digits or exponent notation without changing the magnitude.
            from decimal import Decimal
            if Decimal(str(value)) != Decimal(str(f["value"])):
                raise ValueError(f"{ident}: display literal changes value")
        writer.writerow([ident, f["key"], value, f.get("unit"), json.dumps(f["scope"], ensure_ascii=False), f["state"],
                         json.dumps(loc, ensure_ascii=False)])
    report["issue_count"] = len(report["issues"])
    report["open_questions"] = list(gaps.values())
    report["status"] = "needs_review" if report["issues"] or gaps else "passed"
    inventory = root / "inventory.json"
    return {"chapter.md": "\n\n".join(parts) + "\n", "parameters.csv": table.getvalue(),
            "source-map.json": json.dumps({"case_id": plan["case_id"], "paragraphs": mapping, "facts": plan["facts"],
                "original_sources": json_file(inventory) if inventory.is_file() else [],
                "questions": list(gaps.values()), "resolutions": plan.get("resolutions", []),
                "changes": plan.get("changes", []), "coverage": plan.get("coverage", {})}, ensure_ascii=False, indent=2) + "\n"}, report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["build", "check"])
    for name in ("root", "plan", "draft", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    try:
        payload, report = compose(args.root, json_file(args.plan), args.draft.read_text(encoding="utf-8-sig"))
        for name, expected in payload.items():
            target = args.out / name
            if args.action == "build":
                target.write_text(expected, encoding="utf-8")
            elif not target.is_file() or target.read_text(encoding="utf-8-sig") != expected:
                report["issues"].append({"code": "delivered_file_differs", "file": name})
        report["issue_count"] = len(report["issues"])
        if report["issues"]:
            report["status"] = "needs_review"
    except (ValueError, KeyError, OSError, TypeError, ArithmeticError) as exc:
        report = {"status": "failed", "error": str(exc)}
    write_json(args.out / "audit.json", report)
    print(report["status"])
    return {"passed": 0, "needs_review": 2, "failed": 1}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
