#!/usr/bin/env python3
"""Render actual PDFs; optional reference comparison is mechanical, not semantic."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from texcheck import dump, sha


def inspect(pdf, out, pages=None, reference=None, dpi=120):
    import pymupdf
    out.mkdir(parents=True, exist_ok=True)
    result = {'pdf': str(pdf.resolve()), 'sha256': sha(pdf), 'visual_review': 'pending', 'pages': []}
    with pymupdf.open(pdf) as doc:
        result['page_count'] = len(doc)
        selected = pages or list(range(1, len(doc)+1))
        if any(p < 1 or p > len(doc) for p in selected):
            raise ValueError('Physical page out of range.')
        for p in selected:
            page = doc[p-1]
            pix = page.get_pixmap(dpi=dpi, alpha=False)
            target = out / f'page-{p:03d}.png'
            pix.save(target)
            text = page.get_text()
            (out / f'page-{p:03d}.txt').write_text(text, encoding='utf-8')
            record = {'page': p, 'preview': target.name, 'rect': list(page.rect),
                      'text_sha256': hashlib.sha256(text.encode()).hexdigest(),
                      'pixel_sha256': hashlib.sha256(pix.samples).hexdigest(),
                      'unresolved_marker_candidate': '??' in text,
                      'replacement_character_candidate': '\ufffd' in text,
                      'fonts': [list(f) for f in page.get_fonts()]}
            if reference:
                with pymupdf.open(reference) as ref:
                    result['reference'] = {'file': str(reference.resolve()), 'sha256': sha(reference), 'page_count': len(ref)}
                    if p <= len(ref):
                        rp = ref[p-1]
                        rimage = rp.get_pixmap(dpi=dpi, alpha=False)
                        rimage.save(out / f'reference-{p:03d}.png')
                        record['reference_comparison'] = {
                            'same_rect': list(rp.rect) == list(page.rect),
                            'same_extracted_text': rp.get_text() == text,
                            'same_rendered_pixels': rimage.width == pix.width and rimage.height == pix.height and rimage.samples == pix.samples,
                            'note': 'Same physical page indices only; no semantic alignment. Intentional edits can differ.'}
                    else:
                        record['reference_comparison'] = {'reason': 'No corresponding reference page.'}
            result['pages'].append(record)
    dump(out / 'pdf-inspection.json', result)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('pdf', type=Path); p.add_argument('--out', type=Path, required=True)
    p.add_argument('--pages', help='Comma-separated one-based physical page numbers; default all')
    p.add_argument('--reference', type=Path); p.add_argument('--dpi', type=int, default=120)
    a = p.parse_args()
    try:
        pages = [int(n) for n in a.pages.split(',')] if a.pages else None
        result = inspect(a.pdf, a.out, pages, a.reference, a.dpi)
        print(json.dumps({'page_count': result['page_count'], 'rendered': len(result['pages']), 'visual_review': 'pending'}))
        return 0
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        dump(a.out / 'pdf-inspection.json', {'status': 'failed', 'reason': str(exc), 'visual_review': 'not_performed'})
        print(str(exc), file=sys.stderr); return 2


if __name__ == '__main__':
    sys.exit(main())
