"""Run synthetic regressions for v2 failure modes. No official cases or platform scores."""
import copy
import json
from pathlib import Path
import tempfile
from chapter import compose
from delivery import verify, CATEGORIES
from evidence import audit, write_json


def run(work):
    checks = []
    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append(name)
    src = work / "input"
    src.mkdir()
    (src / "record.txt").write_text("run=R | train.batch=16\nrun=R | inference.batch=4\noperation=centered mean\nL99 | batch=16\n", encoding="utf-8")
    def fact(ident, key, value, line, stage, quote):
        return {"id": ident, "key": key, "value": value, "unit": "samples", "scope": {"run": "R", "stage": stage},
                "state": "supported", "source": {"file": "record.txt", "line_start": line, "line_end": line, "quote": quote}}
    facts = [fact("A", "batch", 16, 1, "train", "run=R | train.batch=16"),
             fact("B", "batch", 4, 2, "inference", "run=R | inference.batch=4"),
             fact("C", "operation", "centered mean", 3, "prepare", "operation=centered mean")]
    plan = {"case_id": "synthetic-v3", "facts": facts, "questions": []}
    draft = "## Method\n\nWe use {{cite:C}}a centered mean. The training batch is {{value:A}} samples and the inference batch is {{value:B}} samples."
    for name in CATEGORIES:
        plan.setdefault("coverage", {})[name] = {"state": "not_applicable", "reason": "Synthetic fixture tests software behavior only.", "impact": "No experimental claim is made for this category."}
    plan["coverage"]["parameters"] = {"state": "supported", "paragraphs": [2], "fact_ids": ["A", "B"]}
    plan["coverage"]["steps"] = {"state": "supported", "paragraphs": [2], "fact_ids": ["C"]}
    plan["delivery"] = {"required": [{"pointer": "/case_id", "type": "string", "contract_locator": "case.json.output_contract.case_id"},
                                    {"pointer": "/manuscript/text", "type": "string", "contract_locator": "case.json.output_contract.manuscript.text"}],
                        "bindings": [{"pointer": "/manuscript/text", "file": "chapter.md", "mode": "text"}]}
    case = {"case_id": "synthetic-v3", "output_contract": {"case_id": "string", "manuscript": {"text": "full manuscript text"}}}
    out = work / "output"
    out.mkdir()
    def render(p=plan, d=draft):
        payload, report = compose(src, p, d)
        for name, content in payload.items():
            (out / name).write_text(content, encoding="utf-8")
        return payload, report
    payload, report = render()
    result = {"case_id": plan["case_id"], "manuscript": {"text": payload["chapter.md"]}}
    def deliver(p=plan, r=result, d=draft):
        return verify(src, p, d, out, case, r)
    check("valid scoped chapter and original result contract", deliver()["status"] == "passed")
    changed = copy.deepcopy(result)
    changed["manuscript"]["text"] = changed["manuscript"]["text"].replace("16", "64")
    check("detect stale inline result despite correct chapter", any(i["code"] == "result_artifact_binding_failed" for i in deliver(r=changed)["issues"]))
    for name in ("chapter.md", "parameters.csv"):
        original = (out / name).read_text(encoding="utf-8")
        (out / name).write_text(original.replace("16", "64"), encoding="utf-8")
        check("detect edited " + name, any(i.get("file") == name for i in deliver()["issues"]))
        (out / name).write_text(original, encoding="utf-8")
    p = copy.deepcopy(plan)
    p["coverage"]["steps"]["fact_ids"] = ["nonexistent"]
    check("coverage must cite a usable fact in the actual paragraph", any(i["code"] == "coverage_not_in_chapter" for i in deliver(p=p)["issues"]))
    p = copy.deepcopy(plan)
    del p["coverage"]["data"]
    check("six-category omission detected", any(i.get("category") == "data" for i in deliver(p=p)["issues"]))
    p = copy.deepcopy(plan)
    p["facts"][2]["value"] = "Gaussian filter"
    check("unrelated categorical assertion rejected", "C" not in audit(src, p)["usable_ids"])
    p["facts"][2]["source"]["value_quote"] = "centered mean"
    check("explicit paraphrase span mechanically anchored", "C" in audit(src, p)["usable_ids"])
    p["facts"][2]["source"]["value_quote"] = "absent span"
    check("absent paraphrase span rejected", "C" not in audit(src, p)["usable_ids"])
    p = copy.deepcopy(plan)
    p["facts"][0].update(value=99, source={"file": "record.txt", "line_start": 4, "line_end": 4, "quote": "L99 | batch=16"})
    check("locator number cannot supply parameter value", "A" not in audit(src, p)["usable_ids"])
    p = copy.deepcopy(plan)
    p["facts"][0]["state"] = "missing"
    partial, review = compose(src, p, draft)
    check("missing parameter preserves supported partial chapter", "centered mean" in partial["chapter.md"] and "【待确认 A】" in partial["chapter.md"] and review["status"] == "needs_review")
    p = copy.deepcopy(plan)
    p["facts"][0]["literal"] = "64"
    try:
        compose(src, p, draft)
    except ValueError:
        checks.append("wrong display literal rejected")
    else:
        raise AssertionError("wrong display literal accepted")
    check("freehand numeric assertion flagged", any(i["code"] == "review_unbound_number" for i in compose(src, plan, draft + "\n\nAccuracy was 99 percent.")[1]["issues"]))
    r = copy.deepcopy(result)
    r["case_id"] = "wrong"
    check("original case identity enforced", any(i["code"] == "original_case_id_mismatch" for i in deliver(r=r)["issues"]))
    p = copy.deepcopy(plan)
    p["delivery"]["required"][1]["type"] = "object"
    check("nested output type checked", any(i["code"] == "contract_field_failed" for i in deliver(p=p)["issues"]))
    write_json(work / "checks.json", {"passed": len(checks), "checks": checks, "scope": "synthetic regression only"})
    return checks


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.work) as folder:
        checks = run(Path(folder))
        write_json(args.work / "selftest-report.json", {"passed": len(checks), "checks": checks, "scope": "synthetic regression only"})
    print(json.dumps({"passed": len(checks), "checks": checks}, indent=2))
