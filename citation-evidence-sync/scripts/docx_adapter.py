#!/usr/bin/env python3
"""Inspect and patch exact Word text while retaining package content and run styles."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile
from xml.etree import ElementTree as ET
from library import save

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
M = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
NS = {'w': W}
XML = '{http://www.w3.org/XML/1998/namespace}'
PART = re.compile(r'^word/(?:document|footnotes|endnotes|header\d+|footer\d+)\.xml$')


def parse_xml(data):
    if re.search(br'<!DOCTYPE|<!ENTITY', data, re.I):
        raise ValueError('XML declarations with entities are unsupported')
    # Register the source prefixes so mc:Ignorable keeps real namespace bindings.
    import io
    for _, (prefix, uri) in ET.iterparse(io.BytesIO(data), events=['start-ns']):
        if not re.fullmatch(r'ns\d+', prefix):
            try:
                ET.register_namespace(prefix, uri)
            except ValueError:
                pass
    return ET.fromstring(data)


def paragraph_text(paragraph):
    # Includes tabs/breaks for faithful inspected context; patching these needs explicit support.
    result = []
    for element in paragraph.iter():
        if element.tag == '{'+W+'}t':
            result.append(element.text or '')
        elif element.tag == '{'+W+'}tab':
            result.append('\t')
        elif element.tag == '{'+W+'}br':
            result.append('\n')
    return ''.join(result)


def inspect(path):
    path = Path(path)
    report = {'source': str(path.resolve()), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'parts': {}}
    with zipfile.ZipFile(path) as package:
        for name in sorted(package.namelist()):
            if PART.fullmatch(name):
                tree = parse_xml(package.read(name))
                paragraphs = []
                for i, p in enumerate(tree.findall('.//w:p', NS)):
                    paragraphs.append({'paragraph': i, 'text': paragraph_text(p),
                                       'math': [{'tokens': ''.join(x.itertext()), 'xml': ET.tostring(x,encoding='unicode'),
                                                 'status': 'native_OMML_not_verified_LaTeX'} for x in p.findall('.//{'+M+'}oMath')],
                                       'drawing_count': len(p.findall('.//w:drawing',NS)),
                                       'has_fields': any(p.find('.//w:'+tag,NS) is not None for tag in ('instrText','fldChar','fldSimple')),
                                       'has_tracked_changes': any(p.find('.//w:'+tag,NS) is not None for tag in ('ins','del'))})
                report['parts'][name] = paragraphs
    if 'word/document.xml' not in report['parts']:
        raise ValueError('DOCX has no word/document.xml')
    return report


def replace_runs(paragraph, before, after, occurrence=None):
    if not before:
        raise ValueError('Empty match is not an edit')
    if any(paragraph.find('.//w:'+tag,NS) is not None for tag in ('instrText','fldChar','fldSimple','ins','del')):
        raise ValueError('Reference-manager fields or tracked changes require a field-aware document tool')
    if paragraph.find('.//w:p', NS) is not None:
        raise ValueError('Nested text-box paragraphs require a dedicated edit')
    if paragraph.find('.//{'+M+'}oMath') is not None:
        raise ValueError('Paragraph with native equation requires dedicated text/math mapping')
    if any(paragraph.find('.//w:'+tag,NS) is not None for tag in ('tab','br')):
        raise ValueError('Paragraph with tabs/line breaks requires dedicated mapping')
    nodes = list(paragraph.iter('{'+W+'}t'))
    text = ''.join(node.text or '' for node in nodes)
    hits = [m.start() for m in re.finditer(re.escape(before), text)]
    if not hits or (len(hits) != 1 and occurrence is None):
        raise ValueError('Expected a unique exact match; observed ' + str(len(hits)))
    if occurrence is None:
        index = hits[0]
    elif not isinstance(occurrence,int) or not 0 <= occurrence < len(hits):
        raise ValueError('occurrence must be a valid zero-based index')
    else:
        index = hits[occurrence]
    end = index + len(before)
    offset, affected = 0, []
    for node in nodes:
        content = node.text or ''
        node_start, node_end = offset, offset+len(content)
        offset = node_end
        if node_start < end and node_end > index:
            affected.append((node, content, max(0,index-node_start), min(len(content),end-node_start)))
    if not affected:
        raise ValueError('No Word text runs found for match')
    for i,(node,content,a,b) in enumerate(affected):
        node.text = content[:a] + (after if i == 0 else '') + content[b:]
        if node.text.startswith(' ') or node.text.endswith(' '):
            node.set(XML+'space','preserve')
    actual = ''.join(node.text or '' for node in nodes)
    expected = text[:index]+after+text[end:]
    if actual != expected:
        raise ValueError('Run patch did not preserve surrounding text')
    return {'before_paragraph':text, 'after_paragraph':actual, 'match_start':index, 'changed_runs':len(affected)}


def patch(source, edits, target):
    source, target = Path(source), Path(target)
    if source.resolve() == target.resolve():
        raise ValueError('Write a separate revised copy; original must be preserved')
    with zipfile.ZipFile(source) as package:
        contents = {item.filename: package.read(item.filename) for item in package.infolist()}
        infos = {item.filename:item for item in package.infolist()}
    trees, changes = {}, []
    for edit in edits:
        name = edit.get('part','word/document.xml')
        if name not in contents or not PART.fullmatch(name):
            raise ValueError('Unsupported or missing part ' + name)
        if name not in trees:
            trees[name] = parse_xml(contents[name])
        paragraphs = trees[name].findall('.//w:p',NS)
        index = edit['paragraph']
        if not isinstance(index,int) or not 0 <= index < len(paragraphs):
            raise ValueError('Invalid paragraph index')
        change = replace_runs(paragraphs[index],edit['before'],edit['after'],edit.get('occurrence'))
        changes.append({'part':name,'paragraph':index,**change})
    for name, tree in trees.items():
        contents[name] = serialize_preserving_namespaces(tree, contents[name])
    target.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as package:
        for name, data in contents.items():
            package.writestr(infos[name],data)
    # Reopen and verify archive plus preserved unedited members.
    with zipfile.ZipFile(target) as package:
        if package.testzip():
            raise ValueError('Revised DOCX package failed CRC check')
        for name, data in contents.items():
            if name not in trees and package.read(name) != data:
                raise ValueError('Unedited DOCX member changed ' + name)
    return {'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
            'output_sha256':hashlib.sha256(target.read_bytes()).hexdigest(), 'changes':changes,
            'unchanged_members':len(contents)-len(trees),
            'limits':'Text edits preserve existing run properties. No field regeneration, structural bibliography insertion, footnote creation or visual rendering is performed.'}


def serialize_preserving_namespaces(tree, original):
    import io
    declarations = list(dict.fromkeys(pair for _,pair in ET.iterparse(io.BytesIO(original),events=['start-ns'])))
    for prefix,uri in declarations:
        if not re.fullmatch(r'ns\d+',prefix):
            try:
                ET.register_namespace(prefix,uri)
            except ValueError:
                pass
    data = ET.tostring(tree,encoding='utf-8',xml_declaration=True)
    # ElementTree removes unused namespace declarations; mc:Ignorable is a string
    # of prefixes, so retain original declarations at the root even if only referenced there.
    match = re.search(br'<(?!\?)[A-Za-z_][^>]*',data)
    if not match:
        raise ValueError('Cannot locate XML root')
    root = match.group()
    extra = b''
    from xml.sax.saxutils import quoteattr
    for prefix,uri in declarations:
        if prefix == 'xml':
            continue
        attr = ('xmlns:'+prefix if prefix else 'xmlns').encode()
        if not re.search(rb'\s'+re.escape(attr)+rb'=',root):
            extra += b' '+attr+b'='+quoteattr(uri).encode()
    return data[:match.end()]+extra+data[match.end():]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['dump','patch'])
    p.add_argument('source')
    p.add_argument('--edits')
    p.add_argument('--out',required=True)
    a = p.parse_args()
    if a.action == 'dump':
        result = inspect(a.source)
        save(a.out,result)
        print(json.dumps({'parts':len(result['parts']),'paragraphs':sum(map(len,result['parts'].values())),'out':a.out}))
    else:
        if not a.edits:
            p.error('patch requires --edits JSON array')
        result = patch(a.source,json.loads(Path(a.edits).read_text(encoding='utf-8')),a.out)
        save(a.out+'.changes.json',result)
        print(json.dumps({'edits':len(result['changes']),'out':a.out}))


if __name__ == '__main__':
    main()
