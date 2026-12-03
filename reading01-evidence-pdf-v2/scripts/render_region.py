#!/usr/bin/env python3
"""Render an actual PDF region; no image synthesis or guessed contents."""
import argparse
from pathlib import Path
try:
    import pymupdf as fitz
except ImportError:
    import fitz

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('pdf')
p.add_argument('--page',type=int,required=True)
p.add_argument('--bbox',help='x0,y0,x1,y1 in unrotated PyMuPDF points (parsed.json rect)')
p.add_argument('--out',type=Path,required=True)
p.add_argument('--dpi',type=int,default=220)
a=p.parse_args()
with fitz.open(a.pdf) as doc:
    if doc.needs_pass:
        p.error('encrypted PDF requires an authorized decrypted working copy')
    if not 1 <= a.page <= len(doc):
        p.error('physical page out of range')
    page=doc[a.page-1]
    page.set_rotation(0)
    clip=fitz.Rect([float(v) for v in a.bbox.split(',')]) if a.bbox else page.rect
    if clip.is_empty or not page.rect.contains(clip):
        p.error('bbox must be nonempty and within page.rect')
    a.out.parent.mkdir(parents=True,exist_ok=True)
    page.get_pixmap(dpi=a.dpi,clip=clip,alpha=False).save(a.out)
print(str(a.out))
