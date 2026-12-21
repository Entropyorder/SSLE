"""Compare submitted with actual rebuilt quantities, never with private gold.
This is a reproducibility check, not proof of identification/scientific validity.
Independent task checks and the final scientific rubric remain mandatory.
"""
from __future__ import annotations
import math
import re
from html.parser import HTMLParser

class ScientificHTML(HTMLParser):
    """Inert visible output text, omitting only markup/style/script/table bodies.
    Parsed table cell values are compared separately; attributes (random IDs,
    CSS rules, base64 figures) are never scientific numeric evidence.
    """
    def __init__(self):
        super().__init__(convert_charrefs=True);self.parts=[];self.hidden=[]
    def handle_starttag(self,tag,attrs):
        if tag in {'style','script','table'}:self.hidden.append(tag)
        elif not self.hidden and tag in {'br','p','div','li','h1','h2','h3'}:self.parts.append('\n')
    def handle_endtag(self,tag):
        if self.hidden and tag==self.hidden[-1]:self.hidden.pop()
        elif not self.hidden:self.parts.append(' ')
    def handle_data(self,data):
        if not self.hidden:self.parts.append(data)

def scientific_text(text,artifact):
    # Remove only known non-scientific runtime diagnostics, not candidate claims.
    patterns={
      'analysis_seconds':r'^Analysis seconds: [0-9]+(?:\.[0-9]+)?\s*$',
    }
    for name in artifact.get('exclude_output_lines',[]):
        if name not in patterns:raise Invalid('contract_invalid','unknown numeric diagnostic exclusion')
    text=re.sub(r'<(?:IPython\.[^>]*|pandas\.[^>]*Styler[^>]*) object(?: at 0x[0-9a-fA-F]+)?>','',text)
    parser=ScientificHTML();parser.feed(text);parser.close()
    text=''.join(parser.parts)
    for name in artifact.get('exclude_output_lines',[]):text=re.sub(patterns[name],'',text,flags=re.M)
    # Known library diagnostic caused by sandbox-denied multiprocessing semaphores.
    # Exact source/message only: not a blanket stderr/numeric/warning exclusion.
    text=re.sub(r'^/opt/venv/lib/python[0-9]+\.[0-9]+/site-packages/joblib/_multiprocessing_helpers\.py:44: UserWarning: \[Errno 13\] Permission denied\.  joblib will operate in serial mode\s*$','',text,flags=re.M)
    # A labeled SHA-256 provenance digest is not a floating-point outcome: a
    # hex substring such as 8e999 otherwise overflows into spurious infinity.
    text=re.sub(r'^Input SHA256: [a-f0-9]{64}\s*$','',text,flags=re.M)
    return text
from common import Invalid

NUMBER = re.compile(r'(?<![A-Za-z0-9_])[-+]?(?:\d+(?:,\d{3})*(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?')


def numeric_tokens(text):
    text=text.replace('\u2212','-')
    return [float(match.group().replace(',','')) for match in NUMBER.finditer(text)]


def projections(extracted,artifact):
    path=artifact['path']
    if artifact['type'] in {'docx','pdf'}:
        doc=extracted['documents'].get(path,{})
        # Tables are already represented in OOXML/PDF body but append their
        # explicit cell order to protect against dropped table-only quantities.
        return numeric_tokens(doc.get('text','')) + numeric_tokens(str(doc.get('tables',[])))
    if artifact['type']=='xlsx':
        book=extracted['workbooks'].get(path,{})
        return {sheet:matrix for sheet,matrix in book.get('value_matrices',{}).items()}
    if artifact['type']=='notebook':
        nb=extracted['notebooks'].get(path,{})
        tables=[[[numeric_tokens(str(cell)) for cell in row] for row in table] for table in nb.get('output_tables',[])]
        text=numeric_tokens(scientific_text(nb.get('outputs_text',''),artifact))
        if not text and not any(cell for table in tables for row in table for cell in row):
            raise Invalid('consistency_unsupported','notebook has no meaningful scientific output numeric values')
        return {'tables':tables,'scientific_text':text,
                'document_labels':numeric_tokens(scientific_text(nb.get('markdown',''),artifact))}
    return None


def close(a,b,atol=1e-8,rtol=1e-6):
    if type(a) in (int,float) and type(b) in (int,float):
        return math.isfinite(a) and math.isfinite(b) and abs(a-b)<=atol+rtol*max(abs(a),abs(b))
    if type(a)!=type(b): return False
    if isinstance(a,list): return len(a)==len(b) and all(close(x,y,atol,rtol) for x,y in zip(a,b))
    if isinstance(a,dict): return set(a)==set(b) and all(close(a[k],b[k],atol,rtol) for k in a)
    return a==b


def numeric_count(value):
    if type(value) in (int,float):return 1
    if isinstance(value,list):return sum(numeric_count(v) for v in value)
    if isinstance(value,dict):return sum(numeric_count(v) for v in value.values())
    return 0


def reconcile(submitted,rebuilt,artifacts):
    checks=[]
    for artifact in artifacts:
        if artifact['type'] in {'source','directory'} or not artifact.get('required',True): continue
        a,b=projections(submitted,artifact),projections(rebuilt,artifact)
        if a is None or b is None: raise Invalid('consistency_unsupported','unsupported quantitative artifact projection')
        if not a or not b:
            raise Invalid('consistency_unsupported','quantitative report evidence unavailable for complete reconciliation')
        checks.append({'path':artifact['path'],'passed':close(a,b),
                       'submitted_numeric_entries':numeric_count(a),'rebuilt_numeric_entries':numeric_count(b),
                       'method':'same-candidate numeric structure comparison; no gold matching','atol':1e-8,'rtol':1e-6})
    if not checks: raise Invalid('consistency_unsupported','no quantitative objects reconciled')
    return {'passed':all(c['passed'] for c in checks),'objects':checks}
