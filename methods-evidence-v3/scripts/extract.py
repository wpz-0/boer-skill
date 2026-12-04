"""Create line-addressable views of actual inputs. Never execute input code."""
import argparse
import csv
import hashlib
import io
import json
import shutil
import subprocess
from pathlib import Path
from evidence import TEXT_EXT, write_json


def leaves(obj, path=""):
    if isinstance(obj, (dict, list)):
        for key, val in (obj.items() if isinstance(obj, dict) else enumerate(obj)):
            token = str(key).replace("~", "~0").replace("/", "~1")
            yield from leaves(val, path + "/" + token)
    else:
        yield path, obj


def records(src):
    suffix = src.suffix.lower()
    if suffix == ".pdf":
        tool = shutil.which("pdftotext")
        if not tool:
            raise ValueError("pdftotext unavailable; inspect original with a case-provided renderer")
        result = subprocess.run([tool, "-layout", "-enc", "UTF-8", str(src), "-"], capture_output=True,
                                timeout=45, check=True)
        for page, content in enumerate(result.stdout.decode("utf-8").split("\f"), 1):
            for line in content.splitlines():
                if line.strip():
                    yield f"PDF p.{page}", line.strip()
        return
    if suffix not in TEXT_EXT:
        raise ValueError("inspect original with a format-specific reader")
    text = src.read_text(encoding="utf-8-sig")
    if suffix == ".json":
        for pointer, value in leaves(json.loads(text)):
            yield pointer, str(value)
    elif suffix in {".csv", ".tsv"}:
        for row, values in enumerate(csv.reader(io.StringIO(text), delimiter="," if suffix == ".csv" else "\t"), 1):
            yield f"row {row}", json.dumps(values, ensure_ascii=False)
    else:
        for n, line in enumerate(text.splitlines(), 1):
            if line.strip():
                yield f"L{n}", line


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    root, out = args.root.resolve(strict=True), args.out.resolve()
    if out.is_relative_to(root):
        parser.error("choose a work directory outside the input tree")
    out.mkdir(parents=True, exist_ok=True)
    inventory = []
    for src in sorted(root.rglob("*")):
        if src.is_symlink() or not src.is_file():
            continue
        row = {"original": src.relative_to(root).as_posix(), "views": []}
        inventory.append(row)
        try:
            if src.stat().st_size > 32_000_000:
                raise ValueError("large file: read targeted ranges directly")
            row["sha256"] = hashlib.sha256(src.read_bytes()).hexdigest()
            chunk, size = [], 0
            def flush():
                name = f"s{len(inventory):03d}-{len(row['views'])+1:03d}.txt"
                (out / name).write_bytes("".join(chunk).encode("utf-8"))
                row["views"].append(name)
                chunk.clear()
            for loc, val in records(src):
                for line in val.splitlines() or [""]:
                    record = loc + " | " + line + "\n"
                    length = len(record.encode("utf-8"))
                    if length > 480000:
                        raise ValueError("oversized record: inspect original directly")
                    if size + length > 480000 and chunk:
                        flush()
                        size = 0
                    chunk.append(record)
                    size += length
            if chunk:
                flush()
            row["status"] = "read" if row["views"] else "empty_or_image_only"
        except (ValueError, OSError, csv.Error, subprocess.SubprocessError) as exc:
            row.update(status="needs_manual_read", detail=str(exc))
    write_json(out / "inventory.json", inventory)
    print(json.dumps({"sources": len(inventory), "need_review":sum(r["status"] != "read" for r in inventory)}))


if __name__ == "__main__":
    main()
