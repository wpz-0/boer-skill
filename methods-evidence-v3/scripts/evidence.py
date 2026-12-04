#!/usr/bin/env python3
"""Mechanical evidence checks, not scientific or semantic claim validation."""
import argparse
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import sys

TEXT_EXT = {'.txt', '.md', '.json', '.jsonl', '.yaml', '.yml', '.toml', '.ini',
            '.cfg', '.csv', '.tsv', '.py', '.r', '.m', '.tex', '.bib', '.log', '.sh'}
NUMBER = re.compile(r'(?<![A-Za-z0-9.])[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?(?![A-Za-z0-9.])')
MAX_FILE = 500_000
MAX_TOTAL = 8_000_000


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def root_path(root):
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError('root is not a directory')
    return root


def source_path(root, name):
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError('source.file must be a nonempty relative path')
    path = (root / name).resolve(strict=True)
    if not path.is_relative_to(root):
        raise ValueError('source escapes the input root')
    if not path.is_file() or path.stat().st_size > MAX_FILE:
        raise ValueError('source is not a bounded regular file')
    return path


def index(root):
    records, total = [], 0
    # Avoid following directory symlinks even when an iterator implementation changes.
    def walk(directory):
        for child in sorted(directory.iterdir()):
            if child.is_symlink():
                yield child
            elif child.is_dir():
                yield from walk(child)
            else:
                yield child
    for path in walk(root):
        record = {'file': path.relative_to(root).as_posix()}
        records.append(record)
        try:
            if path.is_symlink():
                record['status'] = 'skipped_symlink'
                continue
            if path.suffix.lower() not in TEXT_EXT:
                record['status'] = 'unsupported_format'
                continue
            size = path.stat().st_size
            if size > MAX_FILE or total + size > MAX_TOTAL:
                record['status'] = 'size_limit'
                continue
            data = path.read_bytes()
            total += len(data)
            text = data.decode('utf-8-sig')
            record.update(status='read', sha256=hashlib.sha256(data).hexdigest(),
                          size_bytes=len(data),
                          lines=[{'line': n, 'text': s} for n, s in enumerate(text.splitlines(), 1)])
            record['candidates'] = [line for line in record['lines']
                                    if re.search(r'\w\s*[:=]\s*\S', line['text'])]
        except (OSError, UnicodeError, ValueError) as exc:
            record.update(status='inaccessible', error=str(exc))
    return {'status': 'indexed', 'files': records, 'bytes_read': total,
            'note': 'Candidates are literal navigation hints, not extracted scientific facts.'}


def scalar(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def canon(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def value_key(value):
    if scalar(value):
        return 'number:' + str(Decimal(str(value)).normalize())
    return canon(value)


def audit(root, ledger):
    root = root_path(root)
    if not isinstance(ledger, dict) or not isinstance(ledger.get('facts'), list):
        raise ValueError('ledger must be an object containing a facts array')
    if not isinstance(ledger.get('case_id'), str) or not ledger['case_id']:
        raise ValueError('original nonempty case_id is required')
    issues, facts, checked, active = [], {}, {}, set()

    def issue(code, fact=None, **detail):
        row = {'code': code, **detail}
        if fact is not None:
            row['fact_id'] = fact
        issues.append(row)

    def anchor(source, fid):
        try:
            if not isinstance(source, dict):
                raise ValueError('source object missing')
            path = source_path(root, source.get('file'))
            start, end = source.get('line_start'), source.get('line_end')
            lines = path.read_text(encoding='utf-8-sig').splitlines()
            if type(start) is not int or type(end) is not int or not 1 <= start <= end <= len(lines):
                raise ValueError('invalid source line range')
            quote = source.get('quote')
            if not isinstance(quote, str) or not quote.strip():
                raise ValueError('nonempty quotation required')
            if quote not in '\n'.join(lines[start - 1:end]):
                raise ValueError('exact quotation absent from declared lines')
            return quote
        except (OSError, ValueError, UnicodeError, TypeError) as exc:
            issue('source_anchor_failed', fid, detail=str(exc))
            return None

    for fact in ledger['facts']:
        if not isinstance(fact, dict):
            issue('invalid_fact', detail='fact must be an object')
            continue
        fid = fact.get('id')
        if not isinstance(fid, str) or not fid or fid in facts:
            issue('invalid_or_duplicate_id', str(fid))
            continue
        if not isinstance(fact.get('key'), str) or not fact['key'] or not isinstance(fact.get('scope'), dict):
            issue('invalid_fact_shape', fid, detail='key and explicit scope object required')
            continue
        facts[fid] = fact

    def verify(fid):
        if fid in checked:
            return checked[fid]
        if fid in active:
            issue('derivation_cycle', fid)
            return False
        if fid not in facts:
            issue('unknown_fact_reference', fid)
            return False
        fact, ok = facts[fid], True
        active.add(fid)
        state = fact.get('state')
        if state == 'supported':
            quote = anchor(fact.get('source'), fid)
            ok = quote is not None
            value_quote = (fact.get('source') or {}).get('value_quote')
            if ok and value_quote is not None:
                if not isinstance(value_quote, str) or not value_quote.strip() or value_quote not in quote:
                    issue('invalid_value_quote', fid)
                    ok = False
                else:
                    quote = value_quote
            if ok:
                quote = re.sub(r'^(?:L\d+|PDF p\.\d+|row \d+|/\S+)\s*\|\s*', '', quote)
            if ok and 'value' not in fact:
                issue('value_missing', fid)
                ok = False
            if ok and scalar(fact['value']):
                numbers = [float(m.group()) for m in NUMBER.finditer(quote)]
                if not any(math.isclose(float(fact['value']), x, rel_tol=1e-9, abs_tol=1e-12) for x in numbers):
                    issue('numeric_value_absent_from_quote', fid, value=fact['value'])
                    ok = False
            elif ok and isinstance(fact.get('value'), float) and not scalar(fact['value']):
                issue('nonfinite_value', fid)
                ok = False
            elif ok and isinstance(fact.get('value'), str) and value_quote is None and fact['value'] not in quote:
                issue('categorical_value_needs_literal_support', fid,
                      detail='Supply the actual value_quote span for an explicitly reviewed paraphrase.')
                ok = False
        elif state == 'derived':
            try:
                derivation = fact['derivation']
                ids = derivation['inputs']
                if not isinstance(ids, list) or not ids or not all(isinstance(x, str) for x in ids):
                    raise ValueError('nonempty list of input IDs required')
                support = [verify(x) for x in ids]
                if not all(support):
                    raise ValueError('unsupported derivation input')
                values = [facts[x]['value'] for x in ids]
                if not all(scalar(x) for x in values) or not scalar(fact.get('value')):
                    raise ValueError('derivation values must be finite scalars')
                op = derivation['op']
                if op == 'sum':
                    expected = sum(values)
                elif op == 'mean':
                    expected = statistics.mean(values)
                elif op == 'sample_sd' and len(values) >= 2:
                    expected = statistics.stdev(values)
                elif op == 'difference' and len(values) == 2:
                    expected = values[0] - values[1]
                elif op == 'ratio' and len(values) == 2:
                    expected = values[0] / values[1]
                else:
                    raise ValueError('unknown operator or invalid operand count')
                if not math.isclose(expected, fact['value'], rel_tol=1e-9, abs_tol=1e-12):
                    raise ValueError('computed value differs from stated derivation')
            except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError) as exc:
                issue('derivation_failed', fid, detail=str(exc))
                ok = False
        elif state == 'not_applicable':
            ok = False  # An exemption is not affirmative factual support.
            if not isinstance(fact.get('reason'), str) or not fact['reason'].strip():
                issue('exemption_reason_missing', fid)
        else:
            issue('unresolved_fact', fid, state=state)
            ok = False
        active.remove(fid)
        checked[fid] = ok
        return ok

    for fid in facts:
        verify(fid)
    groups = {}
    for fid, fact in facts.items():
        if fact.get('state') in {'supported', 'derived'}:
            group = (fact['key'], canon(fact.get('unit')), canon(fact['scope']))
            groups.setdefault(group, []).append(fid)
    conflicted = set()
    for (key, unit, scope), ids in groups.items():
        if len({value_key(facts[fid].get('value')) for fid in ids}) <= 1:
            continue
        resolutions = [r for r in ledger.get('resolutions', []) if isinstance(r, dict)
                       and r.get('key') == key and canon(r.get('unit')) == unit
                       and canon(r.get('scope')) == scope]
        resolved = False
        if len(resolutions) == 1:
            r = resolutions[0]
            selected = r.get('selected_id')
            if selected in ids and checked.get(selected) and isinstance(r.get('reason'), str) and r['reason'].strip():
                if anchor(r.get('source'), 'resolution:' + key) is not None:
                    resolved = True
                    conflicted.update(set(ids) - {selected})
        if not resolved:
            conflicted.update(ids)
            issue('same_scope_conflict', key=key, fact_ids=ids, scope=json.loads(scope))

    # Propagate unresolved or rejected candidates through derived facts.
    def usable(fid, trail=None):
        trail = set() if trail is None else trail
        if fid in trail or not checked.get(fid) or fid in conflicted:
            return False
        fact = facts[fid]
        if fact.get('state') != 'derived':
            return True
        return all(usable(x, trail | {fid}) for x in fact['derivation']['inputs'])

    for required in ledger.get('required', []):
        if not isinstance(required, dict) or not isinstance(required.get('scope', {}), dict):
            issue('invalid_requirement')
            continue
        matching = [fid for fid, f in facts.items() if f['key'] == required.get('key')
                    and all(f['scope'].get(k) == v for k, v in required.get('scope', {}).items())]
        exempt = [fid for fid in matching if facts[fid].get('state') == 'not_applicable'
                  and isinstance(facts[fid].get('reason'), str) and facts[fid]['reason'].strip()]
        if not any(usable(fid) for fid in matching) and not exempt:
            issue('required_fact_unavailable', key=required.get('key'), scope=required.get('scope', {}))
    selected = ledger.get('selected', [])
    if not isinstance(selected, list):
        raise ValueError('selected must be an array of fact IDs')
    for fid in selected:
        if not isinstance(fid, str) or not usable(fid):
            issue('selected_fact_unsupported', str(fid))
    for mapping in ledger.get('prose_map', []):
        if not isinstance(mapping, dict) or not isinstance(mapping.get('fact_ids'), list):
            issue('invalid_prose_mapping')
            continue
        for fid in mapping['fact_ids']:
            if not isinstance(fid, str) or not usable(fid):
                issue('prose_fact_unsupported', str(fid), location=mapping.get('location'))
    return {'case_id': ledger['case_id'], 'status': 'needs_review' if issues else 'passed',
            'fact_count': len(facts), 'usable_fact_count': sum(usable(fid) for fid in facts),
            'usable_ids': [fid for fid in facts if usable(fid)],
            'issues': issues, 'issue_count': len(issues),
            'limits': ['Exact source anchors and scalar occurrence do not establish semantic support.',
                       'Scope, units, categorical values and manuscript completeness need agent review.',
                       'This is not an official-case evaluation or a benchmark-quality score.']}


def demo(out):
    out = Path(out)
    source = out / 'input' / 'run.txt'
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text('train.batch_size = 16\ninference.batch_size = 4\nseed = 7\n', encoding='utf-8')
    facts = []
    for n, (key, value, stage) in enumerate([('batch_size', 16, 'train'), ('batch_size', 4, 'inference'), ('seed', 7, 'train')], 1):
        facts.append({'id': 'P%02d' % n, 'key': key, 'value': value,
                      'unit': 'samples' if key == 'batch_size' else None,
                      'scope': {'run': 'synthetic-demo', 'stage': stage}, 'state': 'supported',
                      'source': {'file': 'run.txt', 'line_start': n, 'line_end': n,
                                 'quote': source.read_text(encoding='utf-8').splitlines()[n-1]}})
    ledger = {'case_id': 'synthetic-demo-not-official', 'facts': facts,
              'required': [{'key': 'batch_size', 'scope': {'stage': 'train'}}],
              'selected': [f['id'] for f in facts], 'resolutions': []}
    write_json(out / 'ledger.json', ledger)
    return {'status': 'created', 'synthetic': True, 'directory': str(out)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for command in ('index', 'audit'):
        p = sub.add_parser(command)
        p.add_argument('--root', required=True)
        p.add_argument('--out', required=True)
        if command == 'audit':
            p.add_argument('--ledger', required=True)
    sub.add_parser('demo').add_argument('--out', required=True)
    args = parser.parse_args()
    try:
        if args.command == 'demo':
            result = demo(args.out)
        elif args.command == 'index':
            result = index(root_path(args.root))
        else:
            ledger = json.loads(Path(args.ledger).read_text(encoding='utf-8-sig'))
            result = audit(root_path(args.root), ledger)
        if args.command != 'demo':
            write_json(args.out, result)
        print(json.dumps({k: v for k, v in result.items() if k not in {'issues', 'files', 'limits'}}, ensure_ascii=False))
        return 2 if result['status'] == 'needs_review' else 0
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        result = {'status': 'failed', 'error': str(exc), 'error_type': type(exc).__name__}
        try:
            if args.command != 'demo':
                write_json(args.out, result)
        except OSError:
            pass
        print(json.dumps(result, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
