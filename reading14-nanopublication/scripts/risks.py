"""Conservative review signals. These detect discrepancies, never scientific truth."""
from decimal import Decimal, InvalidOperation
import json
import re
import unicodedata

NUMBER = re.compile(r'(?<![\w.])[+\-−–]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+\-−]?\d+)?(?:\s*[×x]\s*10\s*\^\s*[+\-−]?\d+)?(?:\s*[%％])?(?![\w.])')
NEGATION = re.compile(r'\b(?:not|never|neither|cannot|without|no)\b|未能|没有|不显著|并未|未发现|未增加|未降低|不增加|不降低',re.I)
HEDGE = re.compile(r'\b(?:may|might|could|suggests?|possibly|potentially|hypothesizes?|hypothesized)\b|可能|或许|提示|推测',re.I)
ASSOCIATION = re.compile(r'\b(?:associat\w*|correlat\w*)\b|相关|关联',re.I)
CAUSAL = re.compile(r'\b(?:cause[sd]?|causal(?:ly)?|causation)\b|导致|因果',re.I)
CORE_RELATION = re.compile(r'\b(?:increase[sd]?|decrease[sd]?|improve[sd]?|reduce[sd]?|outperform[sd]?|inhibit[sd]?|activate[sd]?)\b|提高|降低|增加|减少|优于|抑制|激活',re.I)
UNIT = re.compile(r'(?<!\w)(?:\d+(?:\.\d+)?|\.\d+)\s*(mV|μM|µM|uM|mM|nm|mm|cm|μm|µm|um|mg|kg|ms|mL|ml|mol/s|g/cm3|K|V|M|s|h)\b')


def numbers(text):
    values=set()
    for m in NUMBER.finditer(unicodedata.normalize('NFKC',text).replace('−','-')):
        token=m.group().replace(' ','').replace('–','-')
        percent=token.endswith('%'); token=token.rstrip('%')
        try:
            if '×10^' in token or 'x10^' in token:
                base,power=re.split(r'[×x]10\^',token)
                value=Decimal(base)*(Decimal(10)**int(power))
            else:
                value=Decimal(token)
            values.add(str(value.normalize())+('%' if percent else ''))
        except (InvalidOperation,ValueError):
            values.add(token)
    return values


def scan(claim,bound):
    if claim.get('status') not in ('supported','inferred'):
        return []
    support='\n'.join(e['quote'] for e in bound if e['role']=='supports')
    all_quotes='\n'.join(e['quote'] for e in bound if e['role']!='contradicts')
    text=claim.get('text','')
    # Confidence/review rationale may contain numbers; they are not assertions.
    proposition=' '.join([text,str(claim.get('subject','')),str(claim.get('object','')),
                          json.dumps(claim.get('qualifiers',{}),ensure_ascii=False)])
    flags=[]
    def add(code,detail):
        flags.append({'code':code,'detail':detail})
    missing=numbers(proposition)-numbers(all_quotes)
    if missing:
        add('number_not_supported',sorted(missing))
    normal=lambda value:re.sub(r'\s+',' ',re.sub(r'(?<=\w)-\s+(?=\w)','-',str(value).replace('\u00ad',''))).strip().casefold()
    original=normal(all_quotes)
    mentions=claim.get('entity_mentions',{})
    for key in ('subject','object'):
        label=claim.get(key,'')
        if not isinstance(label,str) or not label.strip(): continue
        surface=mentions.get(key,label) if isinstance(mentions,dict) else label
        if normal(surface) not in original:
            add('entity_alignment_review',{'field':key,'label':label,'surface':surface})
    for key,value in claim.get('qualifiers',{}).items() if isinstance(claim.get('qualifiers'),dict) else []:
        if key in ('population','comparator','condition','time','dataset','model','scope') and isinstance(value,str) and normal(value) not in original:
            add('qualifier_alignment_review',{'field':key,'value':value})
    if HEDGE.search(support) and claim.get('modality')=='asserted':
        add('hedging_may_be_lost','Evidence contains a hedge; identify which proposition it modifies.')
    if NEGATION.search(support) and claim.get('polarity')=='positive' and claim.get('predicate')!='no_significant_difference':
        add('negation_scope_review','Evidence has negation; determine whether it modifies the asserted relation or a qualifier.')
    if claim.get('polarity')=='negative' and not (NEGATION.search(support) or NEGATION.search(text)):
        add('negative_polarity_unsupported','Negative polarity has no visible negative cue; inspect wording and direction.')
    if claim.get('predicate')=='causes' and claim.get('polarity')=='positive' and ASSOCIATION.search(support) and not CAUSAL.search(support):
        add('association_to_causation','Quoted association does not itself warrant causes.')
    verbs=CORE_RELATION.findall(text)
    if len(verbs)>1 and re.search(r'\b(?:and|but|whereas|while)\b|并且|而且|同时|且',text,re.I):
        add('compound_assertion',{'relation_cues':verbs})
    claimed_units={m.group(1).replace('µ','μ') for m in UNIT.finditer(proposition)}
    source_units={m.group(1).replace('µ','μ') for m in UNIT.finditer(all_quotes)}
    if claimed_units-source_units:
        add('unit_not_supported',sorted(claimed_units-source_units))
    for e in bound:
        if len(e['quote'])>700 and not e.get('minimality_basis'):
            add('long_evidence_needs_minimality',{'block_id':e['block_id'],'characters':len(e['quote'])})
    return flags


def reviewed(claim,flag):
    # Review cannot be auto-filled; specific calculations may justify conversion.
    reviews=claim.get('risk_reviews',{})
    note=reviews.get(flag['code'],{}) if isinstance(reviews,dict) else {}
    return (isinstance(note,dict) and note.get('decision')=='accepted_with_reason'
            and isinstance(note.get('basis'),str) and len(note['basis'].strip())>=20)
