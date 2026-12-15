"""Source-preserving revision for a prior Art output, including anonymous labels."""
import json,sys
from graphic import Art,Path,digest,save,E
from bindings import verify,check

def structure(e):
    return e.tag,e.attrib,e.text,e.tail,[structure(child) for child in e]

def revise(svg,files,request,edits,dest,dpi=300):
    svg=Path(svg)
    dest=Path(dest)
    check(not dest.exists(),'Use a fresh revision directory')
    prior=svg.with_suffix('.audit.json')
    old=json.loads(prior.read_text(encoding='utf8'))
    check(digest(svg)==old['svg_sha256'],'Stale prior ledger')
    verify(svg,files)
    a=Art(old['case_id'],original=svg)
    a.log.update(sources=old['sources'],elements=old['elements'],prior_audit_sha256=digest(prior),
                 prior_edits=old.get('prior_edits',[])+[old['changes']])
    check(edits,'No changes requested')
    req=Path(request)
    if req.name in files:
        check(digest(files[req.name])==digest(req),'Ambiguous instruction basename')
    files=dict(files)
    files[req.name]=req
    protected=set()
    for el in a.root.iter():
        if a.log['elements'].get(el.get('id'),{}).get('encoding',{}).get('channel'):
            protected.update(el.iter())
    for i,c in enumerate(edits):
        key=c['id']
        g,=[e for e in a.root.iter() if e.get('id')==key]
        check(g not in protected,'Rebuild quantitative layers from sources')
        index=c['text_index']
        check(isinstance(index,int) and index>=0,'Use zero-based child index')
        node=g.findall('{*}text')[index]
        check(not len(node),'Nested text requires tspan-level review')
        field=c['field']
        check(field in ('#text','font-size','font-weight','fill','x','y'),'Unsupported text property')
        before=node.text if field=='#text' else node.get(field)
        after=c['after']
        check(before==c['before'] and before!=after and isinstance(after,str) and after.strip(),'Stale or empty change')
        ref='revision-'+str(len(a.log['prior_edits']))+'-'+str(i)
        a.passage(ref,req,c['first'],c['last'],c['quote'])
        if field=='#text':
            check(c.get('science_refs') and all(k in old['sources'] for k in c['science_refs']),'Cite scientific support for wording')
            node.text=after
        else:node.set(field,after)
        a.log['changes'].append(dict(c,ref=ref))
    a.write(dest,dpi=dpi)
    new=dest/'abstract.svg'
    audit=verify(new,files)
    save(dest/'abstract.bindings.json',audit)
    return a.log

if __name__=='__main__':
    s,manifest,req,patch,dest=sys.argv[1:]
    read=lambda f:json.loads(Path(f).read_text(encoding='utf8'))
    print(revise(s,read(manifest),req,read(patch),dest)['export'])
