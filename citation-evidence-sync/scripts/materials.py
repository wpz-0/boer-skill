#!/usr/bin/env python3
"""Inventory real input bytes and extract a bounded, source-located text view."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import zipfile
from library import save
from docx_adapter import inspect

TEXT = {'.txt','.md','.json','.yaml','.yml','.bib','.ris','.enw','.tex','.csv','.tsv','.html','.xml','.log'}


def extract_zip(source,target):
    target = Path(target).resolve()
    target.mkdir(parents=True,exist_ok=True)
    outputs, total = [], 0
    with zipfile.ZipFile(source) as archive:
        if len(archive.infolist()) > 2000:
            raise ValueError('Archive exceeds 2000 member budget')
        for member in archive.infolist():
            path = PurePosixPath(member.filename.replace('\\','/'))
            mode = member.external_attr >> 16
            if path.is_absolute() or '..' in path.parts or any(':' in x for x in path.parts) or stat.S_ISLNK(mode):
                raise ValueError('Unsafe ZIP member '+member.filename)
            total += member.file_size
            if total > 300_000_000 or member.file_size > 100_000_000:
                raise ValueError('Archive exceeds uncompressed byte budget')
            dest = target.joinpath(*path.parts).resolve()
            if not dest.is_relative_to(target):
                raise ValueError('ZIP member escapes work directory')
            if member.is_dir():
                dest.mkdir(parents=True,exist_ok=True)
            else:
                dest.parent.mkdir(parents=True,exist_ok=True)
                with archive.open(member) as src,dest.open('wb') as dst:
                    shutil.copyfileobj(src,dst)
                outputs.append(dest)
    return outputs


def extract(path,out):
    path,out = Path(path),Path(out)
    suffix = path.suffix.lower()
    if suffix == '.docx':
        report = inspect(path)
        save(out.with_suffix('.docx-parts.json'),report)
        text = '\n\n'.join(name+' paragraph '+str(p['paragraph'])+'\n'+p['text']+
                           ('\n[Native equation tokens; inspect original OMML: '+str([m['tokens'] for m in p['math']])+']' if p.get('math') else '')+
                           ('\n[Drawing(s) present: inspect original document]' if p.get('drawing_count') else '')
                           for name,paragraphs in report['parts'].items() for p in paragraphs)
    elif suffix == '.pdf':
        try:
            import fitz
        except ImportError:
            import subprocess
            tool = shutil.which('pdftotext')
            if not tool:
                raise RuntimeError('PDF text backend unavailable; use runtime PDF tool or original-page inspection')
            result = subprocess.run([tool,'-layout',str(path),'-'],capture_output=True,timeout=60)
            if result.returncode:
                raise RuntimeError(result.stderr.decode(errors='replace')[:1000])
            text = result.stdout.decode('utf-8',errors='replace')
        else:
            with fitz.open(path) as doc:
                if doc.needs_pass:
                    raise ValueError('Encrypted PDF requires authorized password')
                pages = []
                for i,page in enumerate(doc):
                    if i >= 500:
                        pages.append('[extraction stopped at 500-page budget; remaining pages unreviewed]')
                        break
                    pages.append('Physical page '+str(i+1)+'\n'+page.get_text(sort=True))
                text = '\n\n'.join(pages)
        if len(re.sub(r'\s','',text)) < 50:
            raise ValueError('PDF has little extractable text; inspect originals and use OCR as needed')
    elif suffix in TEXT:
        if path.stat().st_size > 20_000_000:
            raise ValueError('Text input exceeds 20MB extraction budget; read targeted ranges')
        data = path.read_bytes()
        for encoding in ('utf-8-sig','utf-16','gb18030'):
            try:
                text = data.decode(encoding)
                break
            except UnicodeError:
                continue
        else:
            raise ValueError('Unsupported text encoding')
    else:
        raise ValueError('No text extractor for '+suffix+'; inspect with appropriate native tool')
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(text,encoding='utf-8')
    return {'extracted_text':str(out.resolve()),'characters':len(text),'status':'extracted_unreviewed'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',required=True)
    p.add_argument('--work',required=True)
    a = p.parse_args()
    root,work = Path(a.input).resolve(),Path(a.work).resolve()
    work.mkdir(parents=True,exist_ok=True)
    files = sorted(f for f in root.rglob('*') if f.is_file() and not f.is_symlink() and not f.is_relative_to(work))
    inventory, seen = [],set()
    pending = [(f,0) for f in files]
    while pending:
        path,depth = pending.pop(0)
        if path.resolve() in seen:
            continue
        seen.add(path.resolve())
        item = {'path':str(path),'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
        token = hashlib.sha256(str(path).encode()).hexdigest()[:10]
        if path.suffix.lower() == '.zip':
            try:
                if depth > 1:
                    raise ValueError('Nested archive depth budget reached')
                members = extract_zip(path,work/'archives'/token)
                pending.extend((f,depth+1) for f in members)
                item.update(status='archive_staged',members=len(members))
            except Exception as exc:
                item.update(status='needs_review',error=str(exc))
        else:
            try:
                item.update(extract(path,work/'text'/(token+'-'+path.name+'.txt')))
            except Exception as exc:
                item.update(status='needs_review',error=type(exc).__name__+': '+str(exc))
        inventory.append(item)
        save(work/'inventory.json',inventory)
    save(work/'inventory.json',inventory)
    print(json.dumps({'files':len(inventory),'needs_review':sum(x['status']=='needs_review' for x in inventory),
                      'inventory':str(work/'inventory.json'),'note':'Read actual task and extracted text; this is not an answer or a source-support judgment.'}))


if __name__ == '__main__':
    main()
