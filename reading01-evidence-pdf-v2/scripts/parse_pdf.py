#!/usr/bin/env python3
"""Geometry-first PDF extraction with lossless native lines and evidence IDs."""
import argparse
import collections
import hashlib
import html
import json
import math
from pathlib import Path
import re
import statistics
import sys
import time
from features import enrich

try:
    import pymupdf as fitz
except ImportError:
    import fitz


def dump(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def box(items):
    return [round(v, 3) for v in (min(i[0] for i in items), min(i[1] for i in items),
                                  max(i[2] for i in items), max(i[3] for i in items))]


def gaps(items, axis):
    intervals = sorted((i['bbox'][axis], i['bbox'][axis + 2]) for i in items)
    end = intervals[0][1]
    found = []
    for start, stop in intervals[1:]:
        if start > end:
            found.append((start - end, (start + end) / 2))
        end = max(end, stop)
    return sorted(found, reverse=True)


def reading_order(items, depth=0):
    """Recursive XY-cut: columns first; horizontal whitespace releases spanners."""
    if len(items) < 2 or depth > 40:
        return sorted(items, key=lambda i: (round(i['bbox'][1], 1), i['bbox'][0], i['source_order']))
    size = statistics.median(i['font_size'] for i in items) or 10
    for axis, threshold in ((0, max(12, size * 1.3)), (1, max(2, size * .2))):
        for gap, cut in gaps(items, axis):
            if gap < threshold:
                break
            left = [i for i in items if i['bbox'][axis + 2] <= cut]
            right = [i for i in items if i['bbox'][axis] >= cut]
            if left and right and len(left) + len(right) == len(items):
                # An isolated marginal note is not evidence of a whole column.
                return reading_order(left, depth + 1) + reading_order(right, depth + 1)
    return sorted(items, key=lambda i: (round(i['bbox'][1] / max(1, size * .35)), i['bbox'][0], i['source_order']))


def extract_lines(page, textpage=None):
    data = page.get_text('rawdict', textpage=textpage, flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)
    lines = []
    for bi, block in enumerate(data['blocks']):
        for li, line in enumerate(block.get('lines', [])):
            spans = []
            for s in line['spans']:
                span = {k: s[k] for k in ('bbox', 'origin', 'size', 'flags', 'font') if k in s}
                span['text'] = ''.join(c['c'] for c in s['chars'])
                # An inserted synthetic space may carry the preceding baseline.
                # Keep that native span origin, plus the actual glyph origin.
                glyphs = [c for c in s['chars'] if not c.get('synthetic') and c['c'].strip()]
                span['glyph_origin'] = glyphs[0]['origin'] if glyphs else s['origin']
                spans.append(span)
            if not spans:
                continue
            # Some PDFs merge columns in a single native line. Split only large
            # geometric gaps, retaining each original span and source line ID.
            groups = [[]]
            for s in spans:
                if groups[-1]:
                    prev = groups[-1][-1]
                    if s['bbox'][0] - prev['bbox'][2] > max(20, 2.5 * s['size']):
                        groups.append([])
                groups[-1].append(s)
            for gi, group in enumerate(groups):
                raw = ''.join(s['text'] for s in group)
                if not raw.strip():
                    continue
                lines.append({'source_order': len(lines), 'source_block': bi, 'source_line': li,
                              'source_segment': gi, 'text': raw, 'bbox': box([s['bbox'] for s in group]),
                              'spans': group, 'font_size': max(s['size'] for s in group),
                              'direction': line.get('dir'), 'writing_mode': line.get('wmode', 0)})
    return lines


def margin_key(text):
    return re.sub(r'\d+', '#', re.sub(r'\s+', ' ', text.strip())).casefold()


def classify(line, body_size, first_page):
    text = line['text'].strip()
    if re.match(r'^(?:Figure|Fig\.?|Table|图|表)\s*[\dIVX一二三四五六七八九十]+', text, re.I):
        return 'caption'
    if re.match(r'^(abstract|摘要|references|bibliography|参考文献|acknowledg\w*|appendix)\b', text, re.I):
        return 'section_candidate'
    if re.match(r'^\d+(?:\.\d+)*\.?\s+\S', text) and len(text) < 150 and (line['font_size'] > body_size * 1.03 or any(s['flags'] & 16 for s in line['spans'])):
        return 'section_candidate'
    math_font = any(re.search(r'math|symbol|cmmi|cmsy|msam|msbm', s['font'], re.I) for s in line['spans'])
    if (re.search(r'[=∑∫∏√≈≤≥∂∇]', text) and (math_font or re.search(r'\([\d.]+\)\s*$', text))) or (math_font and len(text) < 150):
        return 'equation_candidate'
    if len(text) < 160 and line['font_size'] > body_size * 1.2:
        return 'title_candidate' if first_page and line['font_size'] > body_size * 1.5 else 'section_candidate'
    return 'text'


def native_tables(page, mode, page_no):
    tables = []
    errors = []
    if not hasattr(page, 'find_tables'):
        return tables, ['Native table API unavailable; inspect table crops or use pdfplumber.']
    try:
        found = page.find_tables(strategy=mode)
        for idx, table in enumerate(found.tables):
            matrix = table.extract()
            if len(matrix) < 2 or max((len(r) for r in matrix), default=0) < 2:
                continue
            cells = []
            physical = [c for row in table.rows for c in row.cells if c is not None]
            xs = sorted(set(round(v, 2) for c in physical for v in (c[0], c[2])))
            ys = sorted(set(round(v, 2) for c in physical for v in (c[1], c[3])))
            for ri, row in enumerate(table.rows):
                for ci, rect in enumerate(row.cells):
                    if rect is None:
                        cells.append({'row': ri, 'column': ci, 'bbox': None, 'text': None,
                                      'status': 'covered_or_unresolved'})
                        continue
                    x0, y0, x1, y1 = [round(v, 2) for v in rect]
                    c0 = min(range(len(xs)), key=lambda j: abs(xs[j] - x0))
                    c1 = min(range(len(xs)), key=lambda j: abs(xs[j] - x1))
                    r0 = min(range(len(ys)), key=lambda j: abs(ys[j] - y0))
                    r1 = min(range(len(ys)), key=lambda j: abs(ys[j] - y1))
                    cells.append({'row': ri, 'column': ci, 'grid_row': r0, 'grid_column': c0,
                                  'rowspan': max(1, r1-r0), 'colspan': max(1, c1-c0),
                                  'bbox': list(rect), 'text': matrix[ri][ci], 'status': 'extracted_unverified'})
            header = table.header
            tables.append({'id': f'p{page_no:04d}-table{idx+1:03d}', 'page': page_no,
                           'bbox': list(table.bbox), 'matrix': matrix, 'cells': cells,
                           'header': {'names': header.names, 'external': header.external,
                                      'bbox': list(header.bbox) if header.bbox else None},
                           'method': f'pymupdf.find_tables/{mode}', 'status': 'extracted_unverified',
                           'grid_x': xs, 'grid_y': ys})
    except Exception as exc:
        errors.append('Table extraction: ' + str(exc)[:250])
    return tables, errors


def contained(inner, outer):
    x = (inner[0]+inner[2])/2
    y = (inner[1]+inner[3])/2
    return outer[0] <= x <= outer[2] and outer[1] <= y <= outer[3]


def parse(pdf, out, args):
    started = time.perf_counter()
    out.mkdir(parents=True, exist_ok=True)
    result = {'schema_version': '2.0', 'input': str(pdf), 'sha256': hashlib.sha256(pdf.read_bytes()).hexdigest(),
              'status': 'partial', 'pages': [], 'uncertainty': [], 'changes': [],
              'engine': {'name': 'PyMuPDF', 'version': fitz.VersionBind},
              'coordinate_system': 'PyMuPDF points; top-left of unrotated visible page; bbox uses rect; physical page is one-based. rotation_matrix maps bbox to source-oriented preview.'}
    doc = fitz.open(pdf)
    if doc.needs_pass and not (args.password and doc.authenticate(args.password)):
        result['reason'] = 'encrypted_pdf_password_required'
        dump(out/'parsed.json', result)
        return result
    selected = set(int(v) for v in args.pages.split(',')) if args.pages else set(range(1,len(doc)+1))
    if not selected or min(selected) < 1 or max(selected) > len(doc):
        raise ValueError('Requested physical page is out of range')
    preview = set(int(v) for v in args.preview_pages.split(',')) if args.preview_pages else selected
    result['page_count'] = len(doc)
    marginal = collections.defaultdict(set)
    source_rotations = {}
    # Native layer is extracted once per selected page, preserving source order.
    for index, page in enumerate(doc):
        pno = index + 1
        if pno not in selected:
            continue
        original_rotation = page.rotation
        display_rect = list(page.rect)
        rotation_matrix = list(page.rotation_matrix)
        source_rotations[pno] = original_rotation
        page.set_rotation(0)  # Normalize analysis without changing the source file.
        lines = extract_lines(page)
        native_chars = sum(len(l['text'].strip()) for l in lines)
        images = []
        try:
            images = [{'bbox': list(i['bbox']), 'width': i['width'], 'height': i['height']}
                      for i in page.get_image_info()]
        except Exception as exc:
            result['uncertainty'].append({'page': pno, 'reason': 'image_inventory_failed', 'detail': str(exc)[:200]})
        image_area = sum(max(0,i['bbox'][2]-i['bbox'][0])*max(0,i['bbox'][3]-i['bbox'][1]) for i in images)
        errors = []
        try:
            drawings = page.get_drawings()
        except Exception as exc:
            drawings = []
            errors.append('Vector inventory unavailable: ' + str(exc)[:160])
        blank_candidate = not lines and not images and not drawings
        method = 'native'
        if args.ocr == 'always' or (args.ocr == 'auto' and not blank_candidate and (native_chars < 30 or image_area > page.rect.get_area() * .35)):
            try:
                tp = page.get_textpage_ocr(language=args.language, dpi=300,
                                           full=(native_chars < 30 or args.ocr == 'always'),
                                           tessdata=args.tessdata)
                candidate = extract_lines(page, tp)
                if candidate:
                    lines = candidate
                    method = 'ocr' if native_chars < 30 or args.ocr == 'always' else 'native+ocr'
                else:
                    errors.append('OCR produced no readable text; inspect page, including whether legitimately blank.')
            except Exception as exc:
                errors.append('OCR unavailable or failed: ' + str(exc)[:250])
        fonts = [s['size'] for l in lines for s in l['spans'] for _ in range(max(1,min(100,len(s['text']))))]
        body_size = statistics.median(fonts) if fonts else 10
        for i, line in enumerate(lines):
            line.update(id=f'p{pno:04d}-l{i+1:05d}', page=pno, method=method,
                        kind=classify(line, body_size, pno == 1), status='extracted_unverified')
            line['superscript_candidate'] = any(s['flags'] & 1 for s in line['spans'])
            if line['kind'] == 'text' and line['font_size'] < body_size * .85 and line['bbox'][1] > page.rect.height * .72 and re.match(r'^\s*(?:\d+[.)]?\s+|[*†‡]|Note[:.]|Footnote)', line['text'], re.I):
                line['kind'] = 'footnote_candidate'
            if line['bbox'][1] < page.rect.y0 + page.rect.height * .075 or line['bbox'][3] > page.rect.y1 - page.rect.height * .065:
                marginal[margin_key(line['text'])].add(pno)
        tables, table_errors = native_tables(page,args.table_mode,pno)
        errors.extend(table_errors)
        vector_regions = []
        if drawings:
            groups = []
            for drawing in drawings[:5000]:
                rect = fitz.Rect(drawing['rect'])
                if any(fitz.Rect(t['bbox']).contains(rect) for t in tables):
                    continue
                expanded = rect + (-3, -3, 3, 3)
                matches = [i for i, g in enumerate(groups) if expanded.intersects(g)]
                if matches:
                    for i in reversed(matches):
                        rect |= groups.pop(i)
                groups.append(rect)
            vector_regions = [{'id': f'p{pno:04d}-vector{i+1}', 'bbox': list(r), 'kind': 'vector_region_candidate'}
                              for i, r in enumerate(groups) if r.width > 30 and r.height > 25]
            if len(drawings) > 5000:
                errors.append('Vector region grouping limited to first 5000 drawing objects; remaining objects need page review.')
        record = {'page': pno, 'page_label': page.get_label(), 'rect': list(page.rect),
                  'rotation': original_rotation, 'display_rect': display_rect, 'rotation_matrix': rotation_matrix,
                  'native_character_count': native_chars, 'method': method, 'blank_candidate': blank_candidate,
                  'body_font_size': body_size, 'lines': lines, 'tables': tables, 'images': images,
                  'vector_regions': vector_regions,
                  'issues': errors, 'visual_review': 'pending'}
        result['pages'].append(record)
        dump(out/'checkpoint.json',result)
    repeat_threshold = max(2, math.ceil(len(result['pages']) * .5))
    repeated = {key for key, pages in marginal.items() if len(pages) >= repeat_threshold}
    for record in result['pages']:
        pno = record['page']
        page = doc[pno-1]
        body_size = record['body_font_size']
        excluded = []
        main = []
        for line in record['lines']:
            near_top = line['bbox'][1] < page.rect.y0 + page.rect.height * .075
            near_bottom = line['bbox'][3] > page.rect.y1-page.rect.height*.065
            pure_page_number = bool(re.fullmatch(r'[-–— ]*\d+[-–— ]*',line['text'].strip()))
            is_small_margin = line['font_size'] <= body_size * 1.02
            if (near_top or near_bottom) and is_small_margin and line['kind'] != 'footnote_candidate' and ((margin_key(line['text']) in repeated) or pure_page_number):
                line['kind'] = 'marginalia_candidate'
                excluded.append(line['id'])
            else:
                main.append(line)
            if '\ufffd' in line['text'] or '\x00' in line['text']:
                record['issues'].append('Damaged character mapping at '+line['id'])
        record['excluded_marginalia'] = excluded
        for table in record['tables']:
            table['line_ids'] = [l['id'] for l in record['lines'] if contained(l['bbox'],table['bbox'])]
        # Treat a detected table as an atomic spanning layout object. Otherwise
        # its white cell gaps can be mistaken for a page-wide column gutter.
        assigned = set()
        atoms = []
        for table in record['tables']:
            members = [l for l in main if l['id'] in table['line_ids'] and l['id'] not in assigned]
            if not members:
                continue
            assigned.update(l['id'] for l in members)
            atoms.append({'bbox': table['bbox'], 'font_size': body_size,
                          'source_order': min(l['source_order'] for l in members),
                          'members': sorted(members,key=lambda l:(round(l['bbox'][1]/max(1,body_size*.35)),l['bbox'][0]))})
        layout = [l for l in main if l['id'] not in assigned] + atoms
        ordered = []
        for item in reading_order(layout):
            ordered.extend(item['members'] if 'members' in item else [item])
        record['reading_order'] = [l['id'] for l in ordered]
        record['paragraphs'] = []
        current = None
        for line in ordered:
            if current and line['source_block'] == current['source_block'] and line['kind'] == current['kind'] and abs(line['bbox'][0] - current['bbox'][0]) < 20 and 0 <= line['bbox'][1]-current['bbox'][3] < body_size:
                current['line_ids'].append(line['id'])
                current['raw_text'] += '\n' + line['text']
                current['bbox'] = box([current['bbox'],line['bbox']])
            else:
                current = {'id': f'p{pno:04d}-para{len(record["paragraphs"])+1:04d}', 'page': pno,
                           'source_block': line['source_block'], 'kind': line['kind'],
                           'bbox': line['bbox'], 'line_ids': [line['id']], 'raw_text': line['text']}
                record['paragraphs'].append(current)
        for table in record['tables']:
            dump(out/(table['id']+'.json'),table)
            rows = []
            for row in table['matrix']:
                rows.append('<tr>'+''.join('<td>'+html.escape('' if c is None else str(c)).replace('\n','<br>')+'</td>' for c in row)+'</tr>')
            # This is a rectangular review view; merged cells live in JSON.
            (out/(table['id']+'.html')).write_text('<meta charset="utf-8"><p>Unverified rectangular table view; inspect spans in JSON.</p><table border="1">'+''.join(rows)+'</table>',encoding='utf-8')
        if pno in preview:
            original = f'p{pno:04d}-original.png'
            overlay = f'p{pno:04d}-overlay.png'
            page.set_rotation(source_rotations[pno])
            page.get_pixmap(dpi=args.dpi,alpha=False).save(out/original)
            review = fitz.open()
            review.insert_pdf(doc,from_page=pno-1,to_page=pno-1)
            rp = review[0]
            for rank, line in enumerate(ordered,1):
                rp.draw_rect(fitz.Rect(line['bbox']),color=(0,.45,.85),width=.45,overlay=True)
                rp.insert_text((line['bbox'][0], max(6,line['bbox'][1])),str(rank),fontsize=5,color=(.8,0,0),overlay=True)
            for t in record['tables']:
                rp.draw_rect(fitz.Rect(t['bbox']),color=(0,.7,.15),width=1.5)
            rp.get_pixmap(dpi=args.dpi,alpha=False).save(out/overlay)
            review.close()
            page.set_rotation(0)
            record['preview'] = {'original': original, 'overlay': overlay}
        result['uncertainty'].extend({'page': pno, 'reason': e} for e in record['issues'])
    result['status'] = 'partial' if result['uncertainty'] else 'extracted_unverified'
    result['reason'] = 'Heuristic extraction; original-page verification and requested task completion remain with the agent.'
    result['elapsed_seconds'] = round(time.perf_counter()-started,4)
    result['structure_index'] = [{'id':l['id'],'page':r['page'],'kind':l['kind'],'text':l['text'],'bbox':l['bbox']}
                                 for r in result['pages'] for l in r['lines'] if l['kind'] != 'text']
    enrich(result, out)
    dump(out/'parsed.json',result)
    md = ['# Extracted document (unverified)', '', f'Input SHA256: {result["sha256"]}',
          'Raw line breaks and symbols are retained; see parsed.json for spans and excluded marginalia.', '']
    for r in result['pages']:
        md.extend([f'## Physical page {r["page"]} (label {r["page_label"]})',''])
        for p in r['paragraphs']:
            md.extend([f'[{p["id"]}; {", ".join(p["line_ids"])}; bbox={p["bbox"]}]',p['raw_text'],''])
        for t in r['tables']:
            md.extend([f'Table candidate [{t["id"]}]: {t["id"]}.json; bbox={t["bbox"]}', ''])
        for issue in r['issues']:
            md.extend(['UNRESOLVED: '+issue,''])
    (out/'document.md').write_text('\n'.join(md),encoding='utf-8')
    doc.close()
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('pdf',type=Path)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--ocr',choices=['auto','never','always'],default='auto')
    p.add_argument('--language',default='eng')
    p.add_argument('--tessdata',default=None,help='Directory containing language.traineddata; otherwise use runtime TESSDATA_PREFIX')
    p.add_argument('--password',default=None)
    p.add_argument('--pages',default='')
    p.add_argument('--preview-pages',default='')
    p.add_argument('--dpi',type=int,default=120)
    p.add_argument('--table-mode',choices=['lines','lines_strict','text'],default='lines')
    args=p.parse_args()
    try:
        result=parse(args.pdf,args.out,args)
        print(json.dumps({'status':result['status'],'pages':len(result['pages']),
                          'tables':sum(len(r['tables']) for r in result['pages']),
                          'issues':len(result['uncertainty']),'output':str(args.out/'parsed.json')}))
        return 0 if result['pages'] else 2
    except Exception as exc:
        args.out.mkdir(parents=True,exist_ok=True)
        dump(args.out/'error.json',{'status':'failed','input':str(args.pdf),'reason':str(exc),'type':type(exc).__name__})
        print('Extraction failed: '+str(exc),file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
