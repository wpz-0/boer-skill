#!/usr/bin/env python3
"""Prepare real LaTeX materials, safely unpack projects and expose runtime paths."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import zipfile

from texcheck import dump, inventory, inside, read, scan, sha


def unpack(archive, destination, max_bytes=250_000_000):
    destination = Path(destination).resolve()
    with zipfile.ZipFile(archive) as z:
        members = z.infolist()
        if len(members) > 5000 or sum(x.file_size for x in members) > max_bytes:
            raise ValueError('Archive exceeds bounded project size; extract a selected authorized subset instead.')
        for member in members:
            path = Path(member.filename.replace('\\', '/'))
            if re.match(r'^[A-Za-z]:', member.filename) or not inside(destination, destination / path):
                raise ValueError('Unsafe archive member: ' + member.filename)
            if (member.external_attr >> 16 & 0o170000) == 0o120000:
                raise ValueError('Archive symlink rejected: ' + member.filename)
            if member.flag_bits & 1:
                raise ValueError('Encrypted archive requires an authorized decrypted working copy.')
        destination.mkdir(parents=True, exist_ok=True)
        for member in members:
            path = destination / member.filename.replace('\\', '/')
            if member.is_dir():
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                with z.open(member) as source, path.open('wb') as target:
                    shutil.copyfileobj(source, target)
    return destination


def probe(manifests):
    executables = {name: shutil.which(name) for name in
                   ['pdflatex', 'xelatex', 'lualatex', 'tectonic', 'latexmk', 'bibtex', 'biber', 'kpsewhich', 'pdftotext', 'pdftoppm', 'fc-list']}
    declared = []
    for path in manifests:
        path = Path(path)
        if path.is_file():
            text = read(path)
            # Literal executable paths are candidates; a wrapper's invocation
            # must still be read from the manifest/tool documentation.
            quoted = re.findall(r'[\"\x27]((?:[A-Za-z]:[/\\]|/)[^\"\x27\r\n]+)[\"\x27]', text)
            candidates = quoted + re.findall(r'(?:[A-Za-z]:[/\\]|/)[^\s\"\x27,\]}]+', text)
            declared.append({'file': str(path.resolve()), 'text': text[:24000],
                             'existing_paths': [p for p in candidates if Path(p).exists()]})
    return {'on_path': executables, 'declared_resources': declared,
            'note': 'Use required engine first. --engine-path/--bib-path accept literal manifest executable paths; do not guess wrapper arguments.'}


def prepare(input_root, work, out, case=None, manifests=()):
    input_root, work, out = [Path(p).resolve() for p in [input_root, work, out]]
    work.mkdir(parents=True, exist_ok=True); out.mkdir(parents=True, exist_ok=True)
    roots = [input_root]
    files, issues = inventory(input_root)
    extracted = []
    for f in files:
        if f['path'].lower().endswith('.zip'):
            dest = work / 'unpacked' / (Path(f['path']).stem + '-' + f['sha256'][:8])
            try:
                unpack(input_root / f['path'], dest)
                roots.append(dest)
                extracted.append({'archive': str(input_root / f['path']), 'sha256': f['sha256'], 'directory': str(dest)})
            except (OSError, ValueError, zipfile.BadZipFile) as exc:
                issues.append({'file': f['path'], 'reason': str(exc)})
    projects, pdfs, text_materials = [], [], []
    for root in roots:
        listed, _ = inventory(root)
        if any(f['path'].endswith('.tex') for f in listed):
            inv = scan(root)
            projects.append({'directory': str(root), 'main_candidates': inv['roots'],
                             'recommended_main': inv['main'], 'engine_hint': inv['engine_hint'],
                             'scan_issues': inv['issues']})
        for f in listed:
            p = root / f['path']
            if p.suffix.lower() in {'.md', '.txt', '.csv', '.tsv', '.tex', '.bib', '.cls', '.sty'}:
                text_materials.append({'file': str(p), 'sha256': f['sha256'], 'lines': len(read(p).splitlines())})
            elif p.suffix.lower() == '.pdf':
                target = work / 'pdf-text' / (str(len(pdfs)+1) + '-' + p.stem)
                target.mkdir(parents=True, exist_ok=True)
                record = {'file': str(p), 'sha256': f['sha256'], 'text_directory': str(target)}
                try:
                    import pymupdf
                    with pymupdf.open(p) as doc:
                        if doc.needs_pass:
                            raise ValueError('Encrypted PDF needs an authorized password/decrypted copy.')
                        record['total_pages'] = len(doc)
                        pages = []
                        started = time.monotonic()
                        for i, page in enumerate(doc):
                            if i >= 200 or time.monotonic()-started > 30:
                                record['partial_reason'] = 'Bounded text extraction; remaining pages require targeted reading.'
                                break
                            text = page.get_text(sort=True)
                            (target / f'page-{i+1:03d}.txt').write_text(text, encoding='utf-8')
                            pages.append({'page': i+1, 'characters': len(text), 'ocr_or_visual_reading_needed': len(text.strip()) < 20})
                        record['pages'] = pages
                        doc[0].get_pixmap(dpi=100, alpha=False).save(target / 'first-page.png')
                except ImportError:
                    executable = shutil.which('pdftotext')
                    if executable:
                        r = subprocess.run([executable, '-layout', str(p), str(target / 'document.txt')], capture_output=True, timeout=30, text=True, errors='replace')
                        record.update(backend='pdftotext', exit_code=r.returncode, diagnostic=r.stderr[:1000])
                    else:
                        record['partial_reason'] = 'No PDF extraction backend; inspect with provided runtime tools.'
                except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
                    record['partial_reason'] = str(exc)
                pdfs.append(record)
    runtime = probe(manifests)
    result = {'input_root': str(input_root), 'unpacked': extracted, 'projects': projects,
              'text_materials': text_materials, 'pdf_materials': pdfs, 'runtime': runtime, 'issues': issues,
              'note': 'Preparation is not task completion. Read actual task and materials; write the requested editable manuscript.'}
    dump(work / 'project-inventory.json', result)
    if case:
        from delivery import prepare as prepare_delivery
        prepare_delivery(Path(case), input_root, out)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', type=Path, default=Path('/input')); p.add_argument('--work', type=Path, default=Path('/app/work'))
    p.add_argument('--out', type=Path, default=Path('/app/output')); p.add_argument('--case', type=Path)
    p.add_argument('--resources', type=Path, action='append', default=[])
    a = p.parse_args()
    try:
        result = prepare(a.input, a.work, a.out, a.case, a.resources)
        print(json.dumps({'inventory': str(a.work / 'project-inventory.json'), 'projects': result['projects'],
                          'pdf_count': len(result['pdf_materials']), 'runtime': result['runtime']['on_path'], 'issues': result['issues']}, ensure_ascii=False))
        return 0
    except (OSError, ValueError) as exc:
        print(json.dumps({'status': 'partial', 'reason': str(exc)}, ensure_ascii=False)); return 2


if __name__ == '__main__':
    sys.exit(main())
