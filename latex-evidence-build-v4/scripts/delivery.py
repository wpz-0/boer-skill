#!/usr/bin/env python3
"""Prepare real case inventory and validate Agent-authored contract values.

Never generate or guess scientific answers from output field names.
"""
import argparse
import difflib
import hashlib
import json
from pathlib import Path
import re
import sys

from texcheck import dump, inventory, read, sha, inside


def load(path):
    return json.loads(read(path))


def contract_schema(contract):
    if isinstance(contract, dict):
        if isinstance(contract.get('json_schema'), dict):
            return contract['json_schema']
        if isinstance(contract.get('schema'), dict):
            return contract['schema']
        if 'properties' in contract or contract.get('type') == 'object' or '$schema' in contract:
            return contract
        fields = contract.get('fields', contract.get('required_fields'))
        if fields is None and contract and all(isinstance(v, (str, dict)) for v in contract.values()):
            # Some cases give a field-name -> description map rather than JSON
            # Schema. Preserve those exact keys, without guessing their values.
            if not set(contract) & {'description', 'format', 'instructions', 'notes'}:
                fields = contract
        if fields is None and isinstance(contract.get('required'), list):
            fields = contract['required']
        if fields is None:
            return None
    elif isinstance(contract, list):
        fields = contract
    else:
        return None
    if isinstance(fields, dict):
        properties = {k: v if isinstance(v, dict) else {'description': str(v)} for k, v in fields.items()}
        return {'type': 'object', 'properties': properties, 'required': list(properties)}
    if isinstance(fields, list):
        properties = {}
        required = []
        for f in fields:
            if isinstance(f, str):
                properties[f] = {}; required.append(f)
            elif isinstance(f, dict) and (f.get('name') or f.get('field')):
                name = f.get('name', f.get('field'))
                properties[name] = {k: v for k, v in f.items() if k in {'type', 'description', 'enum', 'items', 'properties', 'additionalProperties'}}
                if isinstance(f.get('required'), list):
                    properties[name]['required'] = f['required']
                if f.get('required', True) is not False:
                    required.append(name)
            else:
                return None
        return {'type': 'object', 'properties': properties, 'required': required}
    return None


def evidence_check(items):
    results = []
    for e in items:
        errors = []
        if not isinstance(e, dict):
            results.append({'evidence': e, 'passed': False, 'errors': ['Evidence entry must be an object.'], 'source_sha256': None})
            continue
        p = Path(e.get('file', ''))
        quote = e.get('quote')
        if not p.is_file():
            errors.append('Source file missing.')
        elif not isinstance(quote, str) or not quote.strip():
            errors.append('Nonempty supporting quote required.')
        else:
            try:
                if p.suffix.lower() == '.pdf':
                    import pymupdf
                    with pymupdf.open(p) as doc:
                        page = e.get('page')
                        if not isinstance(page, int) or not 1 <= page <= len(doc):
                            raise ValueError('Physical PDF page out of range.')
                        text = doc[page-1].get_text()
                else:
                    lines = read(p).splitlines()
                    a, b = e.get('line_start'), e.get('line_end', e.get('line_start'))
                    if not isinstance(a, int) or not isinstance(b, int) or not 1 <= a <= b <= len(lines):
                        raise ValueError('Exact source line range required and must be in bounds.')
                    text = '\n'.join(lines[a-1:b])
                if re.sub(r'\s+', ' ', quote).strip() not in re.sub(r'\s+', ' ', text).strip():
                    errors.append('Quote not found at stated source location; visual/OCR evidence requires separate human/Agent verification.')
            except (ImportError, OSError, ValueError, RuntimeError) as exc:
                errors.append(type(exc).__name__ + ': ' + str(exc))
        results.append({'evidence': e, 'passed': not errors, 'errors': errors,
                        'source_sha256': sha(p) if p.is_file() else None})
    return results


def prepare(case_path, input_root, out):
    case = load(case_path)
    schema = contract_schema(case.get('output_contract'))
    files, issues = inventory(input_root)
    out.mkdir(parents=True, exist_ok=True)
    report = {'case_id': case.get('case_id', case.get('id')), 'original_output_contract': case.get('output_contract'),
              'interpreted_schema': schema, 'input_files': files, 'issues': issues,
              'note': 'Agent must read actual materials, write requested manuscript, interpret any prose contract, and author actual values.'}
    dump(out / 'input-inventory.json', report)
    result = out / 'result.json'
    if not result.exists():
        dump(result, {'case_id': report['case_id'], 'status': 'partial', 'sources': [],
                      'uncertainty': ['Task not yet completed; this is an early checkpoint, not a validated final result.'],
                      'change_records': [], 'artifacts': []})
    return report


def finalize(case_path, values_path, out, build_path=None, evidence_path=None, manual_contract_checked=False):
    case, values = load(case_path), load(values_path)
    schema = contract_schema(case.get('output_contract'))
    errors = []
    manual = []
    case_id = case.get('case_id', case.get('id'))
    if not case_id:
        errors.append('Original case_id missing; do not invent it.')
    if not isinstance(values, dict):
        errors.append('Final result must be a JSON object.')
        values = {}
    if values.get('case_id') != case_id:
        errors.append('case_id differs from original case.')
    if schema is not None:
        try:
            import jsonschema
            validator_class = jsonschema.validators.validator_for(schema)
            validator_class.check_schema(schema)
            errors.extend('Schema ' + '/'.join(str(x) for x in err.path) + ': ' + err.message
                          for err in validator_class(schema).iter_errors(values))
            schema_check = 'executed'
        except ImportError:
            schema_check = 'unavailable'
            manual.append('jsonschema unavailable: complete equivalent manual field/type checks; no full schema pass is claimed.')
        except Exception as exc:
            schema_check = 'invalid_or_unsupported_schema'
            errors.append(str(exc))
    else:
        schema_check = 'manual_required'
        manual.append('Output contract is prose or an unrecognized structure; compare every field/type manually.')
        if manual_contract_checked:
            manual[-1] = 'Agent declared the original prose contract manually checked; not a JSON Schema certification.'
    build_report = load(build_path) if build_path else None
    claimed_success = values.get('status') in ('success', 'complete', 'completed')
    if claimed_success and build_report is None:
        errors.append('LaTeX compile success requires an actual build report; otherwise use honest partial status.')
    if claimed_success and build_report is not None and not (build_report.get('compile_success') and build_report.get('reference_converged')):
        errors.append('Claimed success contradicts the supplied actual build report.')
    if build_report:
        pdf = build_report.get('pdf')
        if build_report.get('compile_success'):
            if not pdf or not Path(pdf).is_file() or sha(pdf) != build_report.get('pdf_sha256'):
                errors.append('Built PDF missing or changed after build.')
        project = Path(build_report.get('root', ''))
        for f in build_report.get('input_manifest', []):
            p = project / f['path']
            if not p.is_file() or sha(p) != f['sha256']:
                errors.append('Source changed after the recorded build: ' + f['path'])
    def walk(obj):
        if isinstance(obj, dict):
            for key, v in obj.items():
                if key == 'artifact_path' and isinstance(v, str):
                    p = Path(v) if Path(v).is_absolute() else out / v
                    if not inside(out, p) or not p.is_file():
                        errors.append('Deliverable artifact missing or outside output: ' + v)
                walk(v)
        elif isinstance(obj, list):
            for v in obj:
                walk(v)
    walk(values)
    evidence = load(evidence_path) if evidence_path else []
    if not isinstance(evidence, list):
        errors.append('Evidence input must be a JSON array.'); evidence = []
    checked = evidence_check(evidence)
    for entry in checked:
        if not entry['passed']:
            errors.extend(entry['errors'])
    if not evidence:
        manual.append('No machine-checkable source evidence supplied; Agent must verify source mappings explicitly.')
    out.mkdir(parents=True, exist_ok=True)
    artifacts = [{'path': p.relative_to(out).as_posix(), 'sha256': sha(p), 'bytes': p.stat().st_size}
                 for p in sorted(out.rglob('*')) if p.is_file() and not p.is_symlink()
                 and p.name not in {'result.json', 'candidate-result.json', 'artifacts-manifest.json', 'delivery-validation.json'}]
    validation = {'passed': not errors and (schema_check == 'executed' or manual_contract_checked),
                  'mechanical_checks_passed': not errors, 'case_id': case_id, 'schema_check': schema_check,
                  'errors': errors, 'manual_checks_remaining': manual, 'source_evidence': checked,
                  'limits': 'Mechanical consistency only; no claim of scientific correctness or visual review.'}
    dump(out / 'delivery-validation.json', validation)
    dump(out / 'artifacts-manifest.json', artifacts)
    if errors:
        # Save ALL actual authored content even when an audit rejects it. A
        # validator must never silently leave an empty early checkpoint as the
        # evaluator's main result. Keep the unmodified candidate separately.
        dump(out / 'candidate-result.json', values)
        allowed_status = (schema or {}).get('properties', {}).get('status', {}).get('enum')
        if claimed_success and (allowed_status is None or 'partial' in allowed_status):
            values = {**values, 'status': 'partial'}
        dump(out / 'result.json', values)
    else:
        dump(out / 'result.json', values)
    return validation


def changes(before, after, output):
    """Actual unified diff and before/after file hashes, no invented reason."""
    before, after = Path(before), Path(after)
    names = sorted({p.relative_to(base).as_posix() for base in [before, after]
                    for p in base.rglob('*') if p.is_file() and p.suffix in {'.tex', '.bib', '.cls', '.sty'}})
    records = []
    for n in names:
        a, b = before / n, after / n
        old, new = read(a) if a.exists() else '', read(b) if b.exists() else ''
        if old != new:
            records.append({'file': n, 'before_sha256': sha(a) if a.exists() else None,
                            'after_sha256': sha(b) if b.exists() else None,
                            'diff': ''.join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), fromfile='before/' + n, tofile='after/' + n)),
                            'reason': 'Agent must supply the actual evidence-based reason.'})
    dump(output, records)
    return records


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='cmd', required=True)
    q = sub.add_parser('prepare'); q.add_argument('--case', type=Path, required=True); q.add_argument('--input', type=Path, required=True); q.add_argument('--out', type=Path, required=True)
    q = sub.add_parser('finalize'); q.add_argument('--case', type=Path, required=True); q.add_argument('--values', type=Path, required=True); q.add_argument('--out', type=Path, required=True); q.add_argument('--build', type=Path); q.add_argument('--evidence', type=Path); q.add_argument('--manual-contract-checked', action='store_true')
    q = sub.add_parser('diff'); q.add_argument('before', type=Path); q.add_argument('after', type=Path); q.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    try:
        if a.cmd == 'prepare':
            r = prepare(a.case, a.input, a.out); print(json.dumps({'case_id': r['case_id'], 'files': len(r['input_files']), 'schema_available': r['interpreted_schema'] is not None})); return 0
        if a.cmd == 'diff':
            r = changes(a.before, a.after, a.out); print(json.dumps({'changed_files': len(r)})); return 0
        r = finalize(a.case, a.values, a.out, a.build, a.evidence, a.manual_contract_checked)
        print(json.dumps(r, ensure_ascii=False)); return 0 if r['passed'] else 2
    except (OSError, ValueError) as exc:
        print(json.dumps({'status': 'failed', 'reason': str(exc)}, ensure_ascii=False)); return 2


if __name__ == '__main__':
    sys.exit(main())
