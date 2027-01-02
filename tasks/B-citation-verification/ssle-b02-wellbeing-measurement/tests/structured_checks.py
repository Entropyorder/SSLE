"""Deterministic editorial obligations; no external model or candidate execution.

Free prose is retained for a human reader. Scientific score is based on explicit
bibliographic identities, atomic passage assessments, authenticated originals,
source-located quotations and reader-visible matching decision summaries. The
checker does not claim to interpret every possible contradiction in free prose.
"""
import hashlib,json,re,urllib.parse
from pathlib import Path
import fitz
from frozen_scan_text import certified_scan_text


def locate_text_section(path,locator):
 """Return text at a real source locator; None means candidate locator invalid."""
 from html.parser import HTMLParser
 import xml.etree.ElementTree as ET
 try:
  raw=Path(path).read_text(encoding='utf-8-sig')
  if locator.startswith('xpath:'):
   expression=locator[6:]
   if not expression or len(expression)>300:return None
   root=ET.fromstring(raw);nodes=root.findall(expression)
   return ' '.join(' '.join(n.itertext()) for n in nodes) if nodes else None
  if locator.startswith('jsonpointer:'):
   pointer=locator[len('jsonpointer:'):]
   if pointer and not pointer.startswith('/'):return None
   value=json.loads(raw)
   for token in pointer.split('/')[1:]:
    token=token.replace('~1','/').replace('~0','~')
    value=value[int(token)] if isinstance(value,list) else value[token]
   return value if isinstance(value,str) else json.dumps(value,ensure_ascii=False)
  if locator.startswith('lines:'):
   m=re.fullmatch(r'lines:(\d+)-(\d+)',locator)
   if not m:return None
   a,b=map(int,m.groups());lines=raw.splitlines()
   if not 1<=a<=b<=len(lines):return None
   return '\n'.join(lines[a-1:b])
  if locator.startswith('html-id:'):
   anchor=locator[len('html-id:'):]
   class Anchor(HTMLParser):
    def __init__(self):super().__init__();self.depth=0;self.active=0;self.parts=[];self.found=False
    def handle_starttag(self,tag,attrs):
     if tag not in ('area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'):
      self.depth+=1
      if not self.active and dict(attrs).get('id')==anchor:self.active=self.depth;self.found=True
    def handle_endtag(self,tag):
     if self.active==self.depth:self.active=0
     self.depth=max(0,self.depth-1)
    def handle_data(self,text):
     if self.active:self.parts.append(text)
   parser=Anchor();parser.feed(raw)
   return ' '.join(parser.parts) if parser.found else None
 except (OSError,UnicodeError,ValueError,KeyError,IndexError,TypeError,ET.ParseError,SyntaxError):return None
 return None

def additional_checks(submission,here,*,normalized,person,equivalent,snapshot_text,authenticate_live):
 sub=Path(submission);here=Path(here);checks=[];errors=[]
 class Invalid(ValueError):pass
 class OCRInfrastructureError(RuntimeError):pass
 def need(condition,message):
  if not condition:raise Invalid(message)
 def check(ident,fn):
  try:fn();checks.append({'id':ident,'outcome':'passed','message':'Verified structured editorial obligation'})
  except (Invalid,KeyError,TypeError,ValueError,IndexError,OSError,UnicodeError) as exc:checks.append({'id':ident,'outcome':'failed','message':str(exc)[:2000]})
  except Exception as exc:errors.append({'check_id':ident,'error':type(exc).__name__+': '+str(exc)[:1500]})
 # Never read a linked/oversized candidate tree, even for feedback-only checks.
 if not sub.is_dir() or sub.is_symlink():return {'checks':[{'id':f'Q{i:02}','outcome':'failed','message':'Missing/linked submission'} for i in range(1,7)],'errors':[]}
 files=list(sub.rglob('*'))
 if len(files)>1000 or any(x.is_symlink() for x in files) or sum(x.stat().st_size for x in files if x.is_file())>150_000_000 or any(x.is_file() and x.stat().st_size>30_000_000 for x in files):return {'checks':[{'id':f'Q{i:02}','outcome':'failed','message':'Unsafe/unbounded submission'} for i in range(1,7)],'errors':[]}
 private=json.loads((here/'trusted/claim_expectations.json').read_text());case=json.loads((here/'trusted/case.json').read_text());public=json.loads((here/'inputs/claim-checks.json').read_text());cache={}
 expected={e['item_id']:e for e in case['reference_entries']}
 def load():
  if 'audit' not in cache:
   try:cache['audit']=json.loads((sub/'audit.json').read_text());need(isinstance(cache['audit'],dict),'audit.json must be an object')
   except (OSError,ValueError) as exc:raise Invalid('Missing/malformed audit.json') from exc
  return cache['audit']
 def rows():
  values=load()['entries'];need(isinstance(values,list),'entries must be a list');r={x['item_id']:x for x in values};need(set(r)==set(expected) and len(values)==len(r),'Exact scoped reference IDs required');return r
 def evidence():
  values=load()['evidence'];need(isinstance(values,list),'evidence must be a list');r={x['id']:x for x in values};need(len(r)==len(values),'Unique evidence IDs required');return r
 def report():
  if 'report' not in cache:
   try:cache['report']=(sub/'report.md').read_text()
   except (OSError,UnicodeError) as exc:raise Invalid('Missing/unreadable report.md') from exc
  return cache['report']
 def segments():
  if 'segments' not in cache:
   # Headings, plain labelled paragraphs, and Markdown table rows accepted.
   # Inline references to another ID do not accidentally create a boundary.
   pattern=r'(?m)^\s*(?:#{1,6}\s*|\|\s*|[-*+]\s*)?(?:\*\*)?(R\d{2,3})\b'
   matches=list(re.finditer(pattern,report()));values={}
   for j,m in enumerate(matches):
    rid=m.group(1);end=matches[j+1].start() if j+1<len(matches) else len(report())
    values.setdefault(rid,[]).append(report()[m.start():end])
   cache['segments']={k:'\n'.join(v) for k,v in values.items()}
  return cache['segments']
 def findings(rid):
  values=rows()[rid]['claim_audit']['findings'];need(isinstance(values,list),'findings must be a list '+rid);r={x['id']:x for x in values};need(len(r)==len(values),'Duplicate atomic proposition IDs '+rid);return r
 def atoms():
  pub={x['id']:x for x in public['items']};wanted={i for c in private.values() for i in c['assertions']};need(set(pub)==wanted,'Public/private proposition scope mismatch')
  for rid,truth in private.items():
   ff=findings(rid);need(set(ff)==set(truth['assertions']),'Every public atomic proposition must be judged exactly once '+rid)
   for ident,item in truth['assertions'].items():need(ff[ident]['assessment']==item['assessment'],'Incorrect source-support assessment '+ident)
 check('Q01',atoms)
 def located_quotes():
  ee=evidence();rr=rows()
  for rid,truth in private.items():
   for ident,f in findings(rid).items():
    need(ident in truth['assertions'],'Unscoped atomic proposition '+ident)
    anchor_pages=[normalized(p['text']) for p in truth['assertions'][ident]['passages']]
    support=f['support'];need(isinstance(support,list) and 1<=len(support)<=5,'Missing/bounded actual support '+ident)
    has_target=False
    for s in support:
     eid=s['evidence_id'];need(eid in rr[rid]['evidence_ids'] and eid in ee,'Support must name linked evidence '+ident);ev=ee[eid]
     host=urllib.parse.urlsplit(ev['url']).hostname or ''
     need(not (host in ('api.crossref.org','api.datacite.org','api.openalex.org') or host.endswith('.crossref.org')),'Registry metadata is not an original substantive passage '+ident)
     rel=Path(ev['path'])
     need(not rel.is_absolute() and '..' not in rel.parts,'Evidence path traversal');p=sub/rel;need(p.is_file() and p.resolve().is_relative_to(sub.resolve()),'Missing evidence file')
     digest=hashlib.sha256(p.read_bytes()).hexdigest()
     need(digest==ev['sha256'],'Wrong evidence digest '+ident)
     q=normalized(s['quote']);need(60<=len(q)<=3000,'Source support needs substantive exact quotation '+ident)
     if p.suffix.lower()=='.pdf':
      pn=s.get('physical_page');need(type(pn)is int and pn>=1,'One-based physical PDF page required '+ident)
      try:
       with fitz.open(p) as doc:
        need(not doc.is_encrypted and pn<=len(doc),'Physical page outside PDF '+ident);text=doc[pn-1].get_text()
        # Exact original bytes + physical page make a tiny, visually checked
        # scan quotation deterministic across Tesseract versions/layout order.
        # This does not add text for a new PDF or an unrelated source page.
        certified=certified_scan_text(digest,pn)
        if len(normalized(text))<50 and q not in normalized(certified):
         # Use the same bounded OCR as the evidence reader; OCR of one page only.
         import subprocess,tempfile
         with tempfile.TemporaryDirectory(prefix='citation-page-') as scratch:
          im=Path(scratch)/'page.png';doc[pn-1].get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).save(im)
          try:run=subprocess.run(['tesseract',str(im),'stdout','-l','eng','--psm','3'],capture_output=True,text=True,timeout=45)
          except (OSError,subprocess.TimeoutExpired) as exc:raise OCRInfrastructureError('Evidence page OCR unavailable') from exc
          if run.returncode:raise OCRInfrastructureError('Evidence page OCR failed')
          text=run.stdout
        text+='\n'+certified
      except (OCRInfrastructureError,Invalid):raise
      except Exception as exc:raise Invalid('Malformed evidence PDF '+ident) from exc
     else:
      section=s.get('section');need(isinstance(section,str),'Text/XML support needs an executable section locator '+ident)
      text=locate_text_section(p,section)
      need(text is not None,'Section locator absent from original '+ident)
     need(q in normalized(text),'Quotation absent from specified original page/section '+ident)
     # The same original substantive passage can come from a different URL,
     # PDF pagination or textual edition. No candidate ID/path is compared.
     if any(q in a for a in anchor_pages):has_target=True
    need(has_target,'No quotation from the scoped original substantive passages '+ident)
 check('Q02',located_quotes)
 def reader_atoms():
  ss=segments();rr=rows();ee=evidence()
  for rid in private:
   need(rid in ss,'Locally readable reference section required '+rid);segment=ss[rid]
   for ident,f in findings(rid).items():
    positions=list(re.finditer(r'\b'+re.escape(ident)+r'\b',segment));need(positions,'Atomic decision absent from Markdown '+ident)
    decision_lines=[line for line in segment.splitlines() if re.search(r'\b'+re.escape(ident)+r'\b',line) and re.search(r'(?<![\w-])(?:supported|not-established)(?![\w-])',line,re.I)]
    need(decision_lines,'Atomic report decision must occupy a labelled line/table row '+ident)
    for line in decision_lines:
     tokens=re.findall(r'(?<![\w-])(supported|not-established)(?![\w-])',line,re.I)
     need(tokens and all(x.casefold()==f['assessment'] for x in tokens),'Atomic report/audit decision conflict '+ident)
     need(len(re.findall(r'\bR\d{2,3}-A\d+\b',line))==1,'One atomic decision per line or table row '+ident)
    need(any(eid in segment or ee[eid]['path'] in segment or ee[eid]['url'] in segment for eid in [s['evidence_id'] for s in f['support']]),'Reader cannot recover atomic source '+ident)
 check('Q03',reader_atoms)
 def full_citations():
  ss=segments()
  for rid,row in rows().items():
   need(rid in ss,'Missing per-reference section '+rid);text=ss[rid];n=normalized(text)
   need(re.search(r'\b'+re.escape(row['status'])+r'\b',text,re.I),'Decision absent from reference section '+rid)
   for field in row['error_fields']:need(re.search(r'\b'+re.escape(field)+r'\b',text,re.I),'Changed field absent from own section '+rid+':'+field)
   if row['status']=='unverifiable':continue
   record=row['corrected'];need(isinstance(record,dict),'Resolved record required '+rid)
   for field,value in record.items():
    if field=='url' or value in (None,'',[]):continue
    if field=='authors':
     need(isinstance(value,list),'Ordered author list required '+rid)
     for author in value:
      family,_=person(author);need(family and family in n,'Resolved author absent from own report section '+rid)
    elif field=='pages':
     # Single-page and abbreviated terminal-page styles remain acceptable.
     candidates=[str(value),expected[rid].get('canonical',{}).get('pages',''),*expected[rid].get('accepted_alternatives',{}).get('pages',[])]
     if '-' in str(value):
      a,b=str(value).split('-',1)
      if a==b:candidates.append(a)
      if a.isdigit() and b.isdigit() and len(a)==len(b):
       k=0
       while k<min(len(a),len(b)) and a[k]==b[k]:k+=1
       if k:candidates.append(a+'-'+b[k:])
     need(any(normalized(v) in n for v in candidates),'Resolved page span absent from own section '+rid)
    elif field=='doi':
     short=re.sub(r'^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)','',str(value).strip(),flags=re.I).rstrip(' .')
     need(normalized(short) in n,'Resolved DOI absent from own report section '+rid)
    else:
     choices=[value,expected[rid].get('canonical',{}).get(field,''),*expected[rid].get('accepted_alternatives',{}).get(field,[])]
     choices=[v for v in choices if v not in (None,'',[])]
     if field=='venue':
      for v in list(choices):
       for a,b in [('Proceedings','Proc'),('National','Natl'),('Academy','Acad'),('Sciences','Sci'),('Journal','J'),('International','Int')]:v=re.sub(r'\b'+a+r'\b',b,str(v),flags=re.I)
       choices.append(v)
     need(any(normalized(v) in n for v in choices),'Resolved '+field+' absent from own report section '+rid)
   need(any(eid in text or evidence()[eid]['path'] in text or evidence()[eid]['url'] in text for eid in row['evidence_ids']),'Source link absent from own section '+rid)
 check('Q04',full_citations)
 def bounded_searches():
  ee=evidence();ss=segments()
  for rid,e in expected.items():
   if e['status']!='unverifiable':continue
   r=rows()[rid];need(r.get('search_conclusion')=='bounded-not-verified','Unresolved finding must be explicitly bounded '+rid);need('bounded-not-verified' in ss[rid],'Reader-visible bounded search conclusion required '+rid)
   log=r['search_log'];urls=set()
   for search in log:
    parsed=urllib.parse.urlsplit(search['url']);need(parsed.scheme=='https' and parsed.hostname,'HTTPS search source required '+rid);need(not parsed.username and not parsed.password,'Credential-free search source required')
    url=urllib.parse.urlunsplit((parsed.scheme,parsed.netloc,parsed.path,urllib.parse.urlencode(sorted(urllib.parse.parse_qsl(parsed.query))),''));urls.add(url)
    candidates=[ee[k] for k in r['evidence_ids'] if ee[k]['url']==search['url']];need(candidates,'Every search must have a linked saved response '+rid)
    query=normalized(search['query']);need(len(query)>=12,'Specific documented query required '+rid)
    decoded=urllib.parse.unquote_plus(parsed.query);need(query in normalized(decoded),'Logged query not represented by the saved search URL '+rid)
    need(len(str(search['outcome']).strip())>=25,'Bounded search outcome required '+rid)
   need(len(urls)>=2,'At least two distinct actual search URLs required '+rid)
 check('Q05',bounded_searches)
 def bounded_claims():
  # Confirm the machine-readable scope is visible; no model is asked to infer
  # an access claim or a proof from arbitrary report prose.
  rr=rows();ss=segments()
  for rid,e in expected.items():
   row=rr[rid]
   if e.get('version_note') or e.get('locator_issue') or e.get('claim_context'):
    note=row.get('version_resolution','');need(len(note.strip())>=60,'Substantive edition/pinpoint adjudication required '+rid)
    need(normalized(note) in normalized(ss[rid]),'Edition/pinpoint explanation hidden or altered between report and audit '+rid)
   if e.get('claim_context'):
    claim=row['claim_audit'];need(normalized(claim['reason']) in normalized(ss[rid]),'Claim reasoning hidden or differs between report and audit '+rid)
    need(normalized(claim['source_locator']) in normalized(ss[rid]),'Claim source locator missing from report '+rid)
 check('Q06',bounded_claims)
 return {'checks':checks,'errors':errors}
