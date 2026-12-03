"""Source-grounded structural candidates and compact evidence exports.

These are inspectable candidates, not semantic or scientific correctness verdicts.
"""
import html
import csv
import json
from pathlib import Path
import re
import statistics


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def span_markup(line, neighbors=()):
    spans = line['spans']
    if not spans:
        return ''
    largest = max(s['size'] for s in spans)
    baselines = [s.get('glyph_origin', s['origin'])[1] for s in spans if s['size'] >= largest * .94 and s.get('origin')]
    baseline = statistics.median(baselines) if baselines else None
    result = []
    for span in spans:
        role = 'baseline'
        reference, reference_size = baseline, largest
        if span['size'] >= largest * .86:
            # PDF producers sometimes put raised symbols on separate lines.
            # Only an immediately adjacent larger glyph is a baseline candidate.
            nearby = [s for s in neighbors if s['size'] > span['size'] / .86
                      and max(0, span['bbox'][0]-s['bbox'][2], s['bbox'][0]-span['bbox'][2]) < s['size'] * .8
                      and abs(s.get('glyph_origin', s['origin'])[1]-span.get('glyph_origin', span['origin'])[1]) < s['size'] * .8]
            if nearby:
                near = min(nearby, key=lambda s: abs(s['bbox'][2]-span['bbox'][0]))
                reference, reference_size = near.get('glyph_origin',near['origin'])[1], near['size']
        if reference is not None and span['size'] < reference_size * .86:
            offset = span.get('glyph_origin', span.get('origin', [0, reference]))[1] - reference
            if offset < -reference_size * .12 or span['flags'] & 1:
                role = 'superscript_candidate'
            elif offset > reference_size * .12:
                role = 'subscript_candidate'
        span['script_role'] = role
        span['baseline_offset'] = round(span.get('glyph_origin', span.get('origin', [0, reference]))[1] - reference, 3) if reference is not None else None
        text = html.escape(span['text'])
        tag = 'sup' if role == 'superscript_candidate' else 'sub' if role == 'subscript_candidate' else None
        result.append(f'<{tag}>{text}</{tag}>' if tag else text)
    return ''.join(result)


def table_html(table):
    """Render anchors with actual inferred spans, preserving covered slots."""
    anchors = {(c['grid_row'], c['grid_column']): c for c in table['cells'] if c.get('bbox') is not None}
    height, width = len(table['grid_y']) - 1, len(table['grid_x']) - 1
    rows = []
    for ri in range(height):
        columns = []
        for ci in range(width):
            anchor = anchors.get((ri, ci))
            if anchor:
                columns.append(f'<td rowspan="{anchor["rowspan"]}" colspan="{anchor["colspan"]}" data-page="{table["page"]}" data-bbox="{html.escape(json.dumps(anchor["bbox"]))}">' + html.escape(anchor.get('text') or '').replace('\n', '<br>') + '</td>')
                continue
            covering = next((c for (r, k), c in anchors.items() if r <= ri < r + c['rowspan'] and k <= ci < k + c['colspan']), None)
            if covering is None:
                columns.append('<td data-status="unresolved"></td>')
        rows.append('<tr>' + ''.join(columns) + '</tr>')
    return '<meta charset="utf-8"><p>Geometry-derived table; verify against the source crop.</p><table border="1">' + ''.join(rows) + '</table>'


def label_of(text):
    match = re.match(r'^(?:Table|表)\s*([0-9IVX一二三四五六七八九十]+)', text.strip(), re.I)
    return match.group(1).lower() if match else None


def enrich(result, out):
    out = Path(out)
    outline, formulas, references, footnotes, figures, facts = [], [], [], [], [], []
    evidence = []
    heading_stack = []
    in_references = False
    front_matter = []
    abstract_lines = []
    for page in result['pages']:
        by_id = {line['id']: line for line in page['lines']}
        page_spans = [s for l in page['lines'] for s in l['spans']]
        for line in page['lines']:
            line['markup_html'] = span_markup(line, page_spans)
            evidence.append({'id': line['id'], 'source_sha256': result['sha256'], 'page': page['page'],
                             'page_label': page['page_label'], 'bbox': line['bbox'], 'quote': line['text'],
                             'method': line['method'], 'status': line['status']})
        page_captions = [l for l in page['lines'] if l['kind'] == 'caption']
        for ident in page['reading_order']:
            line = by_id[ident]
            text = line['text'].strip()
            if line['kind'] == 'section_candidate':
                numbered = re.match(r'^(\d+(?:\.\d+)*)\.?\s+', text)
                number = numbered.group(1) if numbered else None
                level = number.count('.') + 1 if number else 1
                while heading_stack and heading_stack[-1]['level'] >= level:
                    heading_stack.pop()
                section = {'id': 'section-' + ident, 'line_id': ident, 'page': page['page'], 'bbox': line['bbox'],
                           'title': line['text'], 'number': number, 'level': level,
                           'parent_id': heading_stack[-1]['id'] if heading_stack else None, 'status': 'candidate'}
                outline.append(section)
                heading_stack.append(section)
                in_references = bool(re.match(r'^(?:references|bibliography|参考文献)\b', text, re.I))
            elif heading_stack:
                heading_stack[-1].setdefault('body_line_ids',[]).append(ident)
                heading_stack[-1]['end_page'] = page['page']
                if re.match(r'^(?:abstract|摘要)\b',heading_stack[-1]['title'],re.I):
                    abstract_lines.append({'id':ident,'page':page['page'],'bbox':line['bbox'],'quote':line['text']})
            if page['page'] == 1 and not outline and line['kind'] != 'caption':
                front_matter.append(ident)
            if in_references and line['kind'] == 'text':
                if references and not re.match(r'^\s*(?:\[\d+\]|\d+\.)\s+', text) and references[-1]['page'] == page['page']:
                    references[-1]['line_ids'].append(ident)
                    references[-1]['raw_text'] += '\n' + line['text']
                    a, b = references[-1]['bbox'], line['bbox']
                    references[-1]['bbox'] = [min(a[0],b[0]),min(a[1],b[1]),max(a[2],b[2]),max(a[3],b[3])]
                else:
                    references.append({'id': 'reference-' + ident, 'page': page['page'], 'line_ids': [ident],
                                       'bbox': line['bbox'], 'raw_text': line['text'], 'status': 'candidate'})
            if line['kind'] == 'footnote_candidate':
                footnotes.append({'id': 'footnote-' + ident, 'page': page['page'], 'bbox': line['bbox'],
                                  'line_ids': [ident], 'raw_text': line['text'], 'status': 'candidate'})
            if line['kind'] == 'equation_candidate' or any(s.get('script_role') != 'baseline' for s in line['spans']):
                number = re.search(r'\(([\d.]+)\)\s*$', text)
                formulas.append({'id': 'equation-' + ident, 'page': page['page'], 'bbox': line['bbox'], 'line_ids': [ident],
                                 'number': number.group(1) if number else None, 'raw_text': line['text'],
                                 'markup_html': line['markup_html'], 'spans': line['spans'],
                                 'latex': None, 'status': 'needs_visual_review'})
            numbers = re.findall(r'[−+\-]?\d+(?:[.,]\d+)*(?:[eE][+\-]?\d+)?(?:\s*%)?', line['text'])
            if numbers and not in_references:
                facts.append({'id': 'fact-' + ident, 'line_id': ident, 'page': page['page'], 'bbox': line['bbox'],
                              'quote': line['text'], 'numbers_as_printed': numbers,
                              'section_id': heading_stack[-1]['id'] if heading_stack else None,
                              'status': 'candidate_not_a_verified_parameter'})
        regions = [{'id': f'p{page["page"]:04d}-image{i+1}', 'bbox': im['bbox'], 'kind': 'raster'} for i, im in enumerate(page['images'])]
        regions.extend(page.get('vector_regions', []))
        for caption in page_captions:
            if not re.match(r'^(?:Figure|Fig\.?|图)\s*', caption['text'], re.I):
                continue
            candidates = sorted(regions, key=lambda r: abs(r['bbox'][3] - caption['bbox'][1]) + abs((r['bbox'][0]+r['bbox'][2]) / 2 - (caption['bbox'][0]+caption['bbox'][2]) / 2))[:3]
            figures.append({'id': 'figure-' + caption['id'], 'page': page['page'], 'caption_id': caption['id'],
                            'caption': caption['text'], 'caption_bbox': caption['bbox'],
                            'region_candidates': candidates, 'status': 'needs_visual_review'})
        for table in page['tables']:
            candidates = [c for c in page_captions if label_of(c['text']) and c['bbox'][3] <= table['bbox'][1] + 5]
            candidates.sort(key=lambda c: abs(table['bbox'][1] - c['bbox'][3]))
            table['caption_id'] = candidates[0]['id'] if candidates and table['bbox'][1]-candidates[0]['bbox'][3] < 120 else None
            table['caption'] = by_id[table['caption_id']]['text'] if table['caption_id'] else None
            table['label'] = label_of(table['caption']) if table['caption'] else None
            table['html'] = table_html(table)
            save(out / (table['id'] + '.json'), table)
            (out / (table['id'] + '.html')).write_text(table['html'], encoding='utf-8')
            with (out/(table['id']+'.csv')).open('w',encoding='utf-8-sig',newline='') as handle:
                csv.writer(handle).writerows(table['matrix'])
    continuations = []
    all_tables = [t for p in result['pages'] for t in p['tables']]
    for first in all_tables:
        for second in all_tables:
            if second['page'] != first['page'] + 1:
                continue
            if first.get('label') and second.get('label') and first['label'] == second['label'] and first['matrix'][0] == second['matrix'][0]:
                continuations.append({'from': first['id'], 'to': second['id'], 'status': 'candidate_only',
                                      'basis': 'Adjacent physical pages, matching table label and first header row. Check all header levels, units and row continuity before merging.'})
    paragraph_links = []
    for first, second in zip(result['pages'], result['pages'][1:]):
        if not first['paragraphs'] or not second['paragraphs']:
            continue
        a, b = first['paragraphs'][-1], second['paragraphs'][0]
        if a['kind'] == b['kind'] == 'text' and not re.search(r'[.!?。！？:]\s*$', a['raw_text']) and re.match(r'^[a-z]', b['raw_text']):
            paragraph_links.append({'from': a['id'], 'to': b['id'], 'status': 'candidate_only', 'raw_text_merged': False})
    result['structure'] = {'title_candidates': [e for e in result['structure_index'] if e['kind'] == 'title_candidate'],
                           'front_matter_line_ids': front_matter, 'sections': outline,
                           'abstract_candidate': abstract_lines,
                           'equations': formulas, 'figures': figures, 'references': references, 'footnotes': footnotes,
                           'table_continuations': continuations, 'paragraph_continuations': paragraph_links}
    for name, value in result['structure'].items():
        save(out / (name + '.json'), value)
    for name, records in [('evidence', evidence), ('facts', facts)]:
        (out / (name + '.jsonl')).write_text(''.join(json.dumps(r, ensure_ascii=False)+'\n' for r in records), encoding='utf-8')
    digest = ['# Extraction brief (structural candidates require review)', f'Source SHA256: {result["sha256"]}',
              f'Physical pages: {len(result["pages"])}; lines: {len(evidence)}; tables: {len(all_tables)}; equations: {len(formulas)}; figures: {len(figures)}',
              'Use evidence.py to read targeted lines, facts or pages. Raw symbols and line IDs are retained.']
    digest.extend(f'p{s["page"]}: {s["title"]} [{s["line_id"]}]' for s in outline)
    digest.append('Table review: grids in figures can be false positives. Borderless tables can be missed. Match every table caption against actual page regions, not only detected grids.')
    for page in result['pages']:
        for caption in page['lines']:
            if caption['kind']=='caption' and label_of(caption['text']):
                matched=[t['id'] for t in page['tables'] if t.get('caption_id')==caption['id']]
                digest.append(f'p{page["page"]}: table caption [{caption["id"]}] {caption["text"]}; grid candidates={matched or "NONE: inspect crop and try targeted text mode"}')
    digest.extend(f'p{u.get("page", "?")}: {u["reason"]}' for u in result['uncertainty'])
    (out / 'brief.md').write_text('\n\n'.join(digest), encoding='utf-8')
    return result
