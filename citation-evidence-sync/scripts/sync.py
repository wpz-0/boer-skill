#!/usr/bin/env python3
"""Stable-key citation compilation and independent mechanical audit (stdlib)."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from library import save, norm, doi

START = '<!-- citation-evidence:references -->'
END = '<!-- /citation-evidence:references -->'
KEY = re.compile(r'\[@([\w:.+/-]+)(?:\s*;\s*@([\w:.+/-]+))*\]')
KEY_GROUP = re.compile(r'\[@[\w:.+/-]+(?:\s*;\s*@[\w:.+/-]+)*\]')
NUM = re.compile(r'\[(\d+(?:\s*[-–,，;；]\s*\d+)*)\](?!\s*\()')


def managed_body(text):
    if START in text:
        if END not in text:
            raise ValueError('Unclosed managed references block')
        text = re.sub(re.escape(START) + r'.*?' + re.escape(END), '', text, flags=re.S)
    return text.rstrip()


def exclusions(text):
    # Offset-preserving masks, so source locations survive transformation.
    mask = list(text)
    pattern = r'```[^\n]*\n.*?```|~~~[^\n]*\n.*?~~~|`[^`\n]*`|\$\$.*?\$\$|\$[^$\n]+\$|\\\[.*?\\\]|<!--.*?-->|\[[^\]\n]+\]\([^\n)]*\)|!\[[^\]\n]*\]\([^\n)]*\)'
    for match in re.finditer(pattern, text, re.S):
        for i in range(match.start(), match.end()):
            if mask[i] != '\n':
                mask[i] = ' '
    return ''.join(mask)


def numbers(token):
    result = []
    for part in re.split(r'[,，;；]', token):
        limits = re.split('[-–]', part.strip())
        if len(limits) == 1:
            result.append(int(limits[0]))
        elif len(limits) == 2:
            a, b = map(int, limits)
            if b < a or b - a > 1000:
                raise ValueError('Invalid citation range ' + part)
            result.extend(range(a, b+1))
        else:
            raise ValueError('Invalid citation token ' + token)
    return result


def stage(text, mapping):
    masked = exclusions(text)
    edits = []
    for match in NUM.finditer(masked):
        old = numbers(match.group(1))
        missing = [n for n in old if str(n) not in mapping]
        if missing:
            raise ValueError('No reviewed old-number map for ' + str(missing))
        keys = list(dict.fromkeys(str(mapping[str(n)]) for n in old))
        if any(not re.fullmatch(r'[\w:.+/-]+', k) for k in keys):
            raise ValueError('Unsafe key; use explicit stable IDs')
        replacement = '[' + '; '.join('@' + k for k in keys) + ']'
        edits.append({'start': match.start(), 'end': match.end(), 'before': text[match.start():match.end()],
                      'after': replacement, 'old_numbers': old, 'keys': keys})
    for edit in reversed(edits):
        text = text[:edit['start']] + edit['after'] + text[edit['end']:]
    return text, edits


def author_names(record, apa=False):
    names = []
    for item in record.get('author', []):
        if item.get('literal'):
            names.append(item['literal'])
        else:
            family = item.get('family', '')
            given = item.get('given', '')
            if apa:
                initials = ' '.join(x[0].upper() + '.' for x in re.split(r'[\s-]+', given) if x)
                names.append(family + (', ' + initials if initials else ''))
            else:
                names.append((family + ' ' + given).strip())
    if not names:
        return '[author missing]'
    if apa:
        if len(names) > 20:
            return ', '.join(names[:19]) + ', … ' + names[-1]
        return ', '.join(names[:-1]) + ', & ' + names[-1] if len(names) > 1 else names[0]
    if len(names) > 3:
        cjk = bool(re.search(r'[\u3400-\u9fff]', ''.join(names)))
        return ', '.join(names[:3]) + (', 等' if cjk else ', et al.')
    return ', '.join(names)


def apa_label(record):
    names = [a.get('family') or a.get('literal') or '[author missing]' for a in record.get('author', [])]
    if not names:
        return record.get('title', '[author missing]')
    if len(names) > 2:
        return names[0] + ' et al.'
    return ' & '.join(names)


def format_reference(record, style, suffix=''):
    title = record.get('title') or '[title missing]'
    year = str(record.get('year') or 'n.d.') + suffix
    venue = record.get('container-title', '')
    volume, issue = str(record.get('volume', '')), str(record.get('issue', ''))
    pages = record.get('page') or record.get('article-number', '')
    pages = str(pages).replace('--', '–')
    identifier = doi(record.get('DOI', ''))
    url = 'https://doi.org/' + identifier if identifier else record.get('URL', '')
    kind = str(record.get('type', '')).lower()
    is_book = kind in ('book', 'm', 'booktype')
    if style == 'apa7':
        if is_book:
            return f'{author_names(record, True)} ({year}). *{title}*. {record.get("publisher", "[publisher missing]")}. {url}'.strip()
        tail = ('*' + venue + ('*, *' + volume + '*' if volume else '*')) if venue else '[venue missing]'
        tail += ('(' + issue + ')') if issue else ''
        tail += (', ' + pages) if pages else ''
        return f'{author_names(record, True)} ({year}). {title}. {tail}. {url}'.strip()
    code = 'M' if is_book else 'J' if kind in ('article', 'article-journal', 'jour', 'journal article', 'journalarticle') else None
    marker = '[' + (code or '?') + ']' if style == 'gb7714' else ''
    tail = record.get('publisher', '') if is_book else venue
    date = year + (', ' + volume if volume else '') + ('(' + issue + ')' if issue else '')
    date += (': ' + pages) if pages else ''
    return f'{author_names(record)}. {title}{marker}. {tail}, {date}. {url}'.strip()


def suffixes(records, cited):
    groups = {}
    for key in cited:
        rec = records[key]
        signature = (tuple(norm(a.get('family', a.get('literal', ''))) + ':' + norm(a.get('given', ''))
                           for a in rec.get('author', [])), str(rec.get('year', 'n.d.')))
        groups.setdefault(signature, []).append(key)
    result = {key: '' for key in cited}
    for group in groups.values():
        if len(group) > 1:
            for i, key in enumerate(sorted(group, key=lambda k: (norm(records[k].get('title', '')), k))):
                # Excel-style alphabetic suffixes cover libraries with >26 same-year entries.
                val, chars = i + 1, ''
                while val:
                    val, rem = divmod(val-1, 26)
                    chars = chr(97+rem) + chars
                result[key] = chars
    return result


def export_bib(records):
    entries = []
    for record in records:
        raw = record.get('raw_fields', {})
        fields = {k: v for k, v in raw.items() if isinstance(v, str) and re.fullmatch(r'[a-z][a-z0-9_-]*', k)}
        for field, key in [('title','title'), ('year','year'), ('container-title','journal'), ('volume','volume'),
                           ('issue','number'), ('page','pages'), ('article-number','eid'), ('DOI','doi'),
                           ('URL','url'), ('publisher','publisher')]:
            if record.get(field):
                fields[key] = str(record[field])
        av = []
        for a in record.get('author', []):
            if a.get('literal'):
                av.append('{' + a['literal'] + '}')
            else:
                av.append(a.get('family', '') + (', ' + a['given'] if a.get('given') else ''))
        if av:
            fields['author'] = ' and '.join(av)
        kind = str(record.get('type', 'article')).lower()
        kind = {'article-journal':'article','jour':'article','journal article':'article'}.get(kind, kind)
        if not re.fullmatch(r'[a-z]+', kind):
            kind = 'misc'
        entries.append('@' + kind + '{' + record['id'] + ',\n' + ',\n'.join('  ' + k + ' = {' + str(v) + '}' for k, v in sorted(fields.items())) + '\n}')
    return '\n\n'.join(entries) + '\n'


def export_ris(records):
    lines = []
    for record in records:
        kind = str(record.get('type', '')).lower()
        lines += ['TY  - ' + ('BOOK' if kind == 'book' else 'JOUR' if kind in ('article','article-journal','jour') else 'GEN'),
                  'ID  - ' + record['id']]
        for author in record.get('author', []):
            lines.append('AU  - ' + (author.get('literal') or (author.get('family','') + ', ' + author.get('given','')).rstrip(', ')))
        for field, tag in [('title','TI'),('year','PY'),('container-title','JO'),('volume','VL'),('issue','IS'),
                           ('page','SP'),('article-number','C7'),('DOI','DO'),('URL','UR'),('publisher','PB')]:
            if record.get(field):
                lines.append(tag + '  - ' + str(record[field]).replace('\n',' '))
        lines += ['ER  -', '']
    return '\n'.join(lines)


def compile_manuscript(text, library, style='numeric'):
    text = managed_body(text)
    masked = exclusions(text)
    records = {r['id']: r for r in library['records']}
    aliases = library.get('aliases', {})
    order, occurrences = [], []
    for match in KEY_GROUP.finditer(masked):
        original_keys = re.findall(r'@([\w:.+/-]+)', match.group())
        resolved = []
        for key in original_keys:
            seen = set()
            while key in aliases and aliases[key] != key:
                if key in seen:
                    raise ValueError('Alias cycle at ' + key)
                seen.add(key)
                key = aliases[key]
            if key not in records:
                raise ValueError('Unresolved citation key ' + key)
            if key not in resolved:
                resolved.append(key)
            if key not in order:
                order.append(key)
        occurrences.append({'source_start': match.start(), 'source_end': match.end(), 'original_keys': original_keys,
                            'canonical_keys': resolved, 'source_marker': text[match.start():match.end()],
                            'line': text.count('\n', 0, match.start())+1})
    numeric = {key: i+1 for i, key in enumerate(order)}
    suffix = suffixes(records, order)
    cursor, parts, offset = 0, [], 0
    for occ in occurrences:
        parts.append(text[cursor:occ['source_start']])
        keys = occ['canonical_keys']
        if style == 'apa7':
            rendered = '(' + '; '.join(apa_label(records[k]) + ', ' + str(records[k].get('year') or 'n.d.') + suffix[k]
                                        for k in keys) + ')'
        else:
            rendered = '[' + ', '.join(str(numeric[k]) for k in sorted(keys, key=numeric.get)) + ']'
        occ['rendered_marker'] = rendered
        occ['output_start'] = occ['source_start'] + offset
        occ['output_end'] = occ['output_start'] + len(rendered)
        offset += len(rendered) - (occ['source_end'] - occ['source_start'])
        parts.append(rendered)
        cursor = occ['source_end']
    parts.append(text[cursor:])
    body = ''.join(parts)
    cited_order = sorted(order, key=lambda k: (norm(apa_label(records[k])), str(records[k].get('year','')), norm(records[k].get('title','')))) if style == 'apa7' else order
    entries = []
    warnings = []
    for key in cited_order:
        r = records[key]
        entries.append({'id': key, 'number': numeric[key] if style != 'apa7' else None,
                        'text': format_reference(r, style, suffix[key])})
        missing = [f for f in ('title','author','year') if not r.get(f)]
        if not r.get('container-title') and str(r.get('type','')).lower() not in ('book',):
            missing.append('container-title')
        if missing:
            warnings.append({'id': key, 'missing_fields': missing})
        if str(r.get('type','')).lower() not in ('article','article-journal','jour','book','journal article'):
            warnings.append({'id': key, 'unsupported_type_needs_format_review': r.get('type')})
    rendered_list = '\n\n'.join(('['+str(e['number'])+'] ' if e['number'] is not None else '') + e['text'] for e in entries)
    final = body + '\n\n' + START + '\n## References\n\n' + rendered_list + '\n' + END + '\n'
    mapping = {'style': style, 'order': order, 'number_by_key': numeric if style != 'apa7' else {},
               'suffix_by_key': suffix, 'occurrences': occurrences, 'references': entries,
               'uncited_keys': sorted(set(records)-set(order)),
               'source_keyed_sha256': hashlib.sha256(text.encode()).hexdigest(),
               'body_sha256': hashlib.sha256(body.encode()).hexdigest()}
    warnings.append({'scope': 'limited_formatter', 'review': 'Task edition, typography, capitalization, locale, unsupported types and missing fields require Agent/CSL review. Mechanical success is not style certification.'})
    if not occurrences:
        warnings.append({'scope': 'no_citations', 'review': 'No stable-key citations found. Resolve real citations before claiming completion.'})
    return final, mapping, warnings


def check(text, mapping, library):
    errors, warnings = [], []
    records = {r['id']: r for r in library['records']}
    refs = mapping.get('references', [])
    cited = {k for occ in mapping.get('occurrences', []) for k in occ['canonical_keys']}
    listed = [r['id'] for r in refs]
    if len(listed) != len(set(listed)):
        errors.append('Duplicate bibliography keys')
    if cited != set(listed):
        errors.append('Cited/listed set mismatch')
    if cited - set(records):
        errors.append('Cited key absent from library')
    for occ in mapping.get('occurrences', []):
        actual = text[occ['output_start']:occ['output_end']]
        if actual != occ['rendered_marker']:
            errors.append('Citation marker changed at output offset ' + str(occ['output_start']))
    if text.count(START) != 1 or text.count(END) != 1:
        errors.append('Expected one managed bibliography block')
    else:
        block = text.split(START, 1)[1].split(END, 1)[0]
        for ref in refs:
            label = ('['+str(ref['number'])+'] ') if ref.get('number') is not None else ''
            if label + ref['text'] not in block:
                errors.append('Actual bibliography differs for key ' + ref['id'])
        if mapping.get('style') != 'apa7':
            labels = [int(n) for n in re.findall(r'^\[(\d+)\]\s', block, re.M)]
            if labels != list(range(1, len(refs)+1)):
                errors.append('Actual reference labels are not consecutive and unique')
    if KEY_GROUP.search(exclusions(managed_body(text))):
        errors.append('Unrendered stable-key citations remain')
    # Independently recover numbers at reviewed citation positions, not every array/equation.
    if mapping.get('style') != 'apa7':
        first = []
        for occ in mapping.get('occurrences', []):
            actual = text[occ['output_start']:occ['output_end']]
            match = NUM.fullmatch(actual)
            if not match:
                errors.append('Malformed numeric marker at ' + str(occ['output_start']))
                continue
            for n in numbers(match.group(1)):
                if n not in first:
                    first.append(n)
        if first != list(range(1, len(refs)+1)):
            errors.append('First-appearance numeric order does not cover the consecutive bibliography')
        if mapping.get('number_by_key') != {k: i+1 for i,k in enumerate(mapping.get('order',[]))}:
            errors.append('Number/key map inconsistent with order')
    if hashlib.sha256(managed_body(text).encode()).hexdigest() != mapping.get('body_sha256'):
        errors.append('Body differs from compiled snapshot; recompile after edits')
    if not cited:
        warnings.append('No citations: audit cannot establish that task-required citations were completed')
    return {'status': 'passed' if not errors else 'failed', 'errors': errors, 'warnings': warnings,
            'citation_occurrences': len(mapping.get('occurrences', [])), 'cited_records': len(cited),
            'claim_support_checked': False, 'style_conformance_certified': False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['stage','render','check'])
    p.add_argument('--manuscript', required=True)
    p.add_argument('--library')
    p.add_argument('--map')
    p.add_argument('--style', choices=['numeric','gb7714','apa7'], default='numeric')
    p.add_argument('--out', required=True)
    a = p.parse_args()
    text = Path(a.manuscript).read_text(encoding='utf-8-sig')
    if a.action == 'stage':
        if not a.map:
            p.error('stage requires --map with reviewed old-number-to-key mapping')
        result, edits = stage(text, json.loads(Path(a.map).read_text(encoding='utf-8')))
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(result, encoding='utf-8')
        save(str(a.out)+'.changes.json', edits)
        print(json.dumps({'staged': len(edits), 'out': a.out}))
        return
    if not a.library:
        p.error('--library is required')
    lib = json.loads(Path(a.library).read_text(encoding='utf-8'))
    if a.action == 'check':
        if not a.map:
            p.error('check requires --map')
        report = check(text, json.loads(Path(a.map).read_text(encoding='utf-8')), lib)
        save(a.out, report)
        print(json.dumps(report))
        raise SystemExit(0 if report['status'] == 'passed' else 2)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    final, mapping, warnings = compile_manuscript(text, lib, a.style)
    (out/'manuscript.md').write_text(final, encoding='utf-8')
    (out/'manuscript-keyed.md').write_text(managed_body(text)+'\n', encoding='utf-8')
    save(out/'citation-map.json', mapping)
    save(out/'library.json', lib)
    save(out/'format_warnings.json', warnings)
    (out/'references.bib').write_text(export_bib(lib['records']), encoding='utf-8')
    (out/'references.ris').write_text(export_ris(lib['records']), encoding='utf-8')
    csl = []
    for r in lib['records']:
        row = {k:v for k,v in r.items() if k not in ('raw_fields','provenance','source','record_index','inherited_fields','year')}
        if re.fullmatch(r'\d{4}', str(r.get('year',''))):
            row['issued'] = {'date-parts': [[int(r['year'])]]}
        row['type'] = {'article':'article-journal','jour':'article-journal','JOUR':'article-journal'}.get(row.get('type'),row.get('type','article'))
        csl.append(row)
    save(out/'references.csl.json', csl)
    report = check(final, mapping, lib)
    save(out/'mechanical-check.json', report)
    print(json.dumps(report))
    raise SystemExit(0 if report['status'] == 'passed' else 2)


if __name__ == '__main__':
    main()
