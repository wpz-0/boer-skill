"""Verify chapter coverage and actual result.json bindings against original case requirements."""
import argparse
import hashlib
import json
from pathlib import Path
from chapter import compose, json_file
from evidence import write_json

CATEGORIES = ("steps", "settings", "parameters", "data", "comparisons", "reproducibility_limits")
TYPES = {"string": str, "object": dict, "array": list, "boolean": bool,
         "integer": int, "number": (int, float), "null": type(None)}


def pointer(obj, path):
    if path == "":
        return obj
    if not path.startswith("/"):
        raise ValueError("Use an RFC 6901 JSON pointer beginning with /")
    for part in path[1:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        obj = obj[int(part)] if isinstance(obj, list) else obj[part]
    return obj


def verify(root, plan, draft, output, case, result):
    payload, report = compose(root, plan, draft)
    issues = report["issues"]
    if not isinstance(result, dict) or result.get("case_id") != case.get("case_id") or plan["case_id"] != case.get("case_id"):
        issues.append({"code": "original_case_id_mismatch"})
    for name, expected in payload.items():
        file = output / name
        if not file.is_file() or file.read_text(encoding="utf-8-sig") != expected:
            issues.append({"code": "final_artifact_differs", "file": name})
    source_map = json.loads(payload["source-map.json"])
    paragraphs = {p["paragraph"]: p for p in source_map["paragraphs"]}
    coverage = plan.get("coverage", {})
    for name in CATEGORIES:
        entry = coverage.get(name, {})
        state = entry.get("state")
        if state == "supported":
            locations = entry.get("paragraphs", [])
            ids = entry.get("fact_ids", [])
            represented = {f for n in locations if n in paragraphs for f in paragraphs[n]["fact_ids"]}
            if not locations or not ids or not set(ids) <= represented or not set(ids) <= set(report["usable_ids"]):
                issues.append({"code": "coverage_not_in_chapter", "category": name})
        elif state in {"open", "not_applicable"}:
            if not entry.get("reason") or not entry.get("impact"):
                issues.append({"code": "coverage_boundary_incomplete", "category": name})
            if state == "open" and not entry.get("question_ids"):
                issues.append({"code": "coverage_question_missing", "category": name})
            known_questions = {q["id"] for q in report["open_questions"]}
            if not set(entry.get("question_ids", [])) <= known_questions:
                issues.append({"code": "coverage_question_unknown", "category": name})
        else:
            issues.append({"code": "coverage_missing", "category": name})
    contract = plan.get("delivery", {})
    requirements = contract.get("required", [])
    if not requirements:
        issues.append({"code": "contract_mapping_missing"})
    for req in requirements:
        try:
            if not req.get("contract_locator"):
                raise ValueError("Map each requirement to its location in the original output contract")
            value = pointer(result, req["pointer"])
            expected = req["type"]
            if expected not in TYPES or not isinstance(value, TYPES[expected]):
                raise ValueError("wrong type")
            if expected in {"integer", "number"} and isinstance(value, bool):
                raise ValueError("boolean is not a scientific number")
            if "enum" in req and value not in req["enum"]:
                raise ValueError("value outside original enum")
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            issues.append({"code": "contract_field_failed", "pointer": req.get("pointer"), "detail": str(exc)})
    bindings = contract.get("bindings", [])
    if not bindings:
        issues.append({"code": "main_result_binding_missing"})
    hashes = {}
    for bind in bindings:
        try:
            actual = pointer(result, bind["pointer"])
            relative = Path(bind["file"])
            path = (output / relative).resolve()
            if relative.is_absolute() or not path.is_relative_to(output.resolve()) or not path.is_file():
                raise ValueError("artifact must be an existing file under output")
            if bind["mode"] == "text":
                if actual != path.read_text(encoding="utf-8-sig"):
                    raise ValueError("inline result differs from editable artifact")
            elif bind["mode"] == "path":
                if actual != bind["file"]:
                    raise ValueError("artifact path differs from declared relative path")
            else:
                raise ValueError("binding mode must be text or path")
            hashes[bind["file"]] = hashlib.sha256(path.read_bytes()).hexdigest()
        except (KeyError, TypeError, OSError, ValueError) as exc:
            issues.append({"code": "result_artifact_binding_failed", "pointer": bind.get("pointer"), "detail": str(exc)})
    report.update(issue_count=len(issues), artifact_hashes=hashes)
    if issues:
        report["status"] = "needs_review"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "plan", "draft", "out", "case", "result"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        report = verify(args.root, json_file(args.plan), args.draft.read_text(encoding="utf-8-sig"),
                        args.out, json_file(args.case), json_file(args.result))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        report = {"status": "failed", "error": str(exc)}
    write_json(args.out / "delivery-audit.json", report)
    print(report["status"])
    return {"passed": 0, "needs_review": 2, "failed": 1}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
