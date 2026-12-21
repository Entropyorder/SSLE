"""Citation auditing: parse bounded artifacts only; never execute candidate code."""
import hashlib,html,json,math,re,unicodedata,urllib.parse,subprocess,tempfile
from pathlib import Path
from html.parser import HTMLParser
import fitz
from frozen_scan_text import certified_scan_text
from jsonschema import Draft202012Validator,ValidationError
from source_auth import authenticate_snapshot,EvidenceAuthenticationFailure,EvidenceAuthenticationInfrastructureError
H=Path(__file__).resolve().parent
S=Path('/app/submission')
class CandidateFailure(ValueError):pass
class InfrastructureError(RuntimeError):pass

def need(ok,message):
 if not ok:raise CandidateFailure(message)
def normalized(value):
 value=str(value)
 for _ in range(3):value=html.unescape(value)
 value=re.sub(r'</?[A-Za-z][A-Za-z0-9:_-]*(?:\s+[^<>]*)?\s*/?>','',value)
 value=unicodedata.normalize('NFKD',value).casefold()
 return ''.join(c for c in value if c.isalnum())
def doi(value):return re.sub(r'^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)','',str(value).strip(),flags=re.I).rstrip(' .').casefold()
def surname(value):
 s=str(value).strip()
 if ',' in s:return normalized(s.split(',')[0])
 return normalized(s.split()[-1]) if s.split() else ''
def person(value):
 s=re.sub(r'(?:,?\s+(?:jr\.?|sr\.?|iii|ii))$','',str(value).strip(),flags=re.I)
 if ',' in s:family,given=s.split(',',1)
 else:
  parts=s.split();family=parts[-1] if parts else '';given=' '.join(parts[:-1])
 return normalized(family),[normalized(x) for x in re.findall(r"[A-Za-zÀ-ÿ]+",given)]
def authors_equivalent(a,b):
 if isinstance(a,str):a=re.split(r';|\band\b',a)
 if isinstance(b,str):b=re.split(r';|\band\b',b)
 if not isinstance(a,list) or not isinstance(b,list) or len(a)!=len(b):return False
 for x,y in zip(a,b):
  if normalized(x)==normalized(y):continue
  fx,gx=person(x);fy,gy=person(y)
  if fx!=fy or not gx or not gy:return False
  if not all(u==v or (min(len(u),len(v))==1 and u[0]==v[0]) for u,v in zip(gx,gy)):return False
 return True
def equivalent(field,actual,wanted,entry):
 choices=[wanted,*entry.get('accepted_alternatives',{}).get(field,[])]
 for choice in choices:
  if field=='authors':ok=authors_equivalent(actual,choice)
  elif field=='doi':ok=doi(actual)==doi(choice)
  elif field=='pages':
   def pg(v):
    z=re.sub(r'[–—]','-',str(v)).strip().casefold();parts=z.split('-')
    if len(parts)==2 and parts[0]==parts[1]:return parts[0]
    if len(parts)==2 and parts[0].isdigit() and parts[1].isdigit() and len(parts[1])<len(parts[0]):parts[1]=parts[0][:-len(parts[1])]+parts[1];z='-'.join(parts)
    return normalized(z)
   ok=pg(actual)==pg(choice)
  elif field=='url':ok=str(actual).rstrip('/').casefold()==str(choice).rstrip('/').casefold()
  elif field=='venue':
   def venue(v):
    v=str(v)
    for pattern,replacement in [(r"\bint[’']?l\b",'international'),(r'\bJ\.?\s+(?=[A-Z])','Journal '),(r'\bProc\.?\b','Proceedings'),(r'\bNatl\.?\b','National'),(r'\bAcad\.?\b','Academy'),(r'\bSci\.?\b','Sciences')]:v=re.sub(pattern,replacement,v,flags=re.I)
    v=v.replace('(Methodological)','(Statistical Methodology)').replace('(methodological)','(Statistical Methodology)')
    return normalized(v)
   ok=venue(actual)==venue(choice)
   if str((entry.get('canonical') or {}).get('doi','')).lower().startswith('10.3386/'):
    nber={'nber','nberworkingpaper','nberworkingpaperseries','nationalbureauofeconomicresearch','nationalbureauofeconomicresearchworkingpaperseries'}
    ok=ok or (venue(actual) in nber and venue(choice) in nber)
  elif field=='title':
   def title(v):return normalized(re.sub(r'\[\s*translated and annotated by[^\]]*\]','',str(v),flags=re.I))
   ok=title(actual)==title(choice)
  else:ok=normalized(actual)==normalized(choice)
  if ok:return True
 return False
class PlainHTML(HTMLParser):
 def __init__(self):super().__init__();self.parts=[];self.skip=0
 def handle_starttag(self,tag,attrs):
  if tag in ('script','style'):self.skip+=1
 def handle_endtag(self,tag):
  if tag in ('script','style') and self.skip:self.skip-=1
 def handle_data(self,data):
  if not self.skip:self.parts.append(data)

def snapshot_text(path):
 try:
  if path.suffix.lower()=='.pdf':
   d=fitz.open(path);need(not d.is_encrypted and len(d)<=500,'Unusable evidence PDF');text='\n'.join(p.get_text() for p in d)
   if len(normalized(text))<50:
    # OCR authentic image-only evidence; never execute submitted source code.
    pages=min(len(d),5);parts=[]
    with tempfile.TemporaryDirectory(prefix='citation-evidence-ocr-') as scratch:
     for i in range(pages):
      image=Path(scratch)/f'page-{i+1}.png';d[i].get_pixmap(matrix=fitz.Matrix(1.8,1.8),alpha=False).save(image)
      try:run=subprocess.run(['tesseract',str(image),'stdout','-l','eng','--psm','3'],capture_output=True,text=True,timeout=45)
      except (OSError,subprocess.TimeoutExpired) as exc:raise InfrastructureError('Evidence OCR unavailable: '+type(exc).__name__) from exc
      if run.returncode:raise InfrastructureError('Evidence OCR failed')
      parts.append(run.stdout)
    text+='\n'+'\n'.join(parts)
   # Only short, visually verified facts bound to the exact unchanged original
   # scan are supplemented; candidate-provided text never becomes authority.
   text+='\n'+certified_scan_text(hashlib.sha256(path.read_bytes()).hexdigest())
   return text
  raw=path.read_text(encoding='utf-8-sig')
  if path.suffix.lower()=='.json':
   x=json.loads(raw);parts=[]
   def walk(v):
    if isinstance(v,dict):
     if isinstance(v.get('title'),list) and v['title'] and isinstance(v.get('subtitle'),list) and v['subtitle']:parts.append(str(v['title'][0])+': '+str(v['subtitle'][0]))
     for k,z in v.items():parts.append(str(k));walk(z)
    elif isinstance(v,list):
     for z in v:walk(z)
    else:parts.append(str(v))
   walk(x);return raw+'\n'+' '.join(parts)
  if path.suffix.lower() in ('.html','.htm','.xml'):
   p=PlainHTML();p.feed(raw);return raw+'\n'+' '.join(p.parts)
  return raw
 except (CandidateFailure,InfrastructureError):raise
 except Exception as exc:raise CandidateFailure('Unreadable evidence snapshot '+path.name+': '+type(exc).__name__) from exc

def _evaluate(submission=None,*,authenticate_live=True,materials=None):
 sub=Path(submission) if submission else S
 trusted=json.loads((H/'trusted/case.json').read_text());public=json.loads((H/'inputs/audit-input.json').read_text());schema=json.loads((H/'inputs/audit-schema.json').read_text())
 # Reject unsafe trees before any artifact parsing or source reads.
 if not sub.is_dir() or sub.is_symlink():return {'checks':[{'id':f'P{i:02}','outcome':'failed','message':'Missing or linked submission'} for i in range(1,19)],'errors':[],'candidate_report':''}
 files=list(sub.rglob('*'))
 if any(p.is_symlink() for p in files) or len(files)>1000 or sum(p.stat().st_size for p in files if p.is_file())>150_000_000 or any(p.is_file() and p.stat().st_size>30_000_000 for p in files):
  return {'checks':[{'id':f'P{i:02}','outcome':'failed','message':'Unsafe or oversized artifact tree'} for i in range(1,19)],'errors':[],'candidate_report':''}
 expected={r['item_id']:r for r in trusted['reference_entries']};ids=set(expected);checks=[];cache={}
 def check(ident,fn):
  try:msg=fn();checks.append({'id':ident,'outcome':'passed','message':str(msg or 'Verified')})
  except (CandidateFailure,KeyError,TypeError,ValueError,IndexError,UnicodeError) as exc:checks.append({'id':ident,'outcome':'failed','message':str(exc)[:2400]})
 def load():
  if 'data' not in cache:
   try:data=json.loads((sub/'audit.json').read_text());Draft202012Validator(schema).validate(data)
   except (OSError,ValueError,ValidationError) as exc:raise CandidateFailure('Missing/malformed audit.json: '+str(exc)[:500]) from exc
   cache['data']=data
  return cache['data']
 def rows():
  rr=load()['entries'];need({r['item_id'] for r in rr}==ids and len(rr)==len(ids),'Every scoped reference needs exactly one audit entry');return {r['item_id']:r for r in rr}
 def report():
  if 'report' not in cache:
   try:s=(sub/'report.md').read_text(encoding='utf-8')
   except (OSError,UnicodeError) as exc:raise CandidateFailure('Missing/readable Markdown report') from exc
   need(len(s.strip())>=1500 and '\x00' not in s,'Empty or placeholder Markdown report');cache['report']=s
  return cache['report']
 def inventory():
  need(sub.is_dir() and not sub.is_symlink(),'Missing portable submission');total=0;count=0
  for p in sub.rglob('*'):
   need(not p.is_symlink(),'Symlink cannot be audited')
   if p.is_file():total+=p.stat().st_size;count+=1;need(p.stat().st_size<=30_000_000,'Oversized evidence file')
  need(count<=500 and total<=150_000_000,'Unbounded evidence handoff');report();load()
 check('P01',inventory)
 check('P02',rows)
 def preserved():
  for rel,sha in trusted['public_sha256'].items():
   p=(Path(materials) if materials else Path('/app/materials'))/rel
   need(p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==sha,'Altered task input '+rel)
 check('P03',preserved)
 def statuses():
  rr=rows()
  for i,e in expected.items():
   okay=rr[i]['status']==e['status']
   if e['status']=='verified' and rr[i]['status']=='corrected' and set(rr[i]['error_fields'])=={'title'} and isinstance(rr[i].get('corrected'),dict):okay=equivalent('title',rr[i]['corrected'].get('title',''),e['canonical'].get('title',''),e)
   need(okay,'Incorrect verified/corrected/unverifiable decision '+i)
 check('P04',statuses)
 def errors():
  rr=rows()
  for i,e in expected.items():
   actual=set(rr[i]['error_fields']);wanted=set(e['error_fields'])
   # Adding an explicitly registered subtitle is a bibliographic expansion, not
   # a different work. Do not reject a correct source audit for that convention.
   if actual-wanted=={'title'} and 'title' not in wanted and isinstance(rr[i].get('corrected'),dict) and equivalent('title',rr[i]['corrected'].get('title',''),e['canonical'].get('title',''),e):actual.remove('title')
   need(actual==wanted,'Missed or spurious field-level error '+i)
 check('P05',errors)
 def field(name):
  rr=rows()
  for i,e in expected.items():
   if e['status']=='unverifiable':continue
   if name in e['canonical'] and e['canonical'][name] not in (None,'',[]):
    c=rr[i]['corrected'];need(isinstance(c,dict) and name in c,'Missing resolved '+name+' '+i)
    need(equivalent(name,c[name],e['canonical'][name],e),'Wrong '+name+' '+i)
 for ident,name in [('P06','authors'),('P07','title'),('P08','year'),('P09','venue'),('P10','volume'),('P11','issue'),('P12','pages'),('P13','doi')]:check(ident,lambda name=name:field(name))
 def unresolved():
  rr=rows()
  for i,e in expected.items():
   if e['status']!='unverifiable':continue
   r=rr[i];need(r['corrected'] in (None,{}),'Do not replace an unverified combination with a guessed source '+i)
   log=r.get('search_log',[]);need(len(log)>=2 and all(x.get('query') and x.get('url') and x.get('outcome') for x in log),'Unresolved reference needs bounded searches '+i)
 check('P14',unresolved)
 def snapshots():
  ee=load()['evidence'];lookup={x['id']:x for x in ee};need(len(lookup)==len(ee),'Duplicate evidence IDs');paths={}
  for e in ee:
   url=urllib.parse.urlsplit(e['url']);need(url.scheme=='https' and url.hostname and not url.username and not url.password,'Invalid evidence URL')
   rel=Path(e['path']);need(not rel.is_absolute() and '..' not in rel.parts,'Evidence path traversal');p=sub/rel;need(p.is_file() and p.resolve().is_relative_to(sub.resolve()),'Missing evidence snapshot')
   need(hashlib.sha256(p.read_bytes()).hexdigest()==e['sha256'],'Fabricated snapshot hash '+e['id']);key=(str(p.resolve()),e['sha256']);text_cache=cache.setdefault('snapshot_text',{});content=text_cache.get(key)
   if content is None:content=snapshot_text(p);text_cache[key]=content
   need(normalized(e['quote']) in normalized(content),'Quote absent from saved source '+e['id']);paths[e['id']]=content
  cache['evidence']=lookup;cache['evidence_text']=paths
  for i,r in rows().items():need(set(r['evidence_ids'])<=set(lookup),'Unresolved evidence pointer '+i)
 check('P15',snapshots)
 def source_identity():
  if 'evidence_text' not in cache:snapshots()
  source_cache={}
  for i,e in expected.items():
   rr=rows()[i]
   for evidence_id in rr['evidence_ids']:
    ev=cache['evidence'][evidence_id]
    try:
     auth=authenticate_snapshot(ev,sub/ev['path'],trusted,allow_live=authenticate_live,cache=source_cache)
     if auth.get('authentication')=='live-crossref-bibliographic-match':
      need(normalized(ev['quote']) in normalized(auth['authenticated_text']),'Quoted content was not authenticated by the DOI-registry metadata comparison '+i)
      cache['evidence_text'][evidence_id]=auth['authenticated_text']
    except EvidenceAuthenticationFailure as exc:raise CandidateFailure('Unauthenticated source '+i+': '+str(exc)) from exc
   if e['status']=='unverifiable':continue
   texts='\n'.join(cache['evidence_text'][k] for k in rr['evidence_ids']);canonical=e['canonical'];need(normalized(canonical['title']) in normalized(texts),'Saved evidence does not contain the resolved source title '+i)
   if canonical.get('doi'):need(normalized(doi(canonical['doi'])) in normalized(texts),'Saved source identifier missing '+i)
 check('P16',source_identity)
 def visible():
  s=report();rr=rows()
  for i,e in expected.items():
   need(re.search(r'\b'+re.escape(i)+r'\b',s),'Reference absent from primary Markdown '+i)
   if e['status']!='unverifiable':need(normalized(e['canonical']['title']) in normalized(s),'Resolved reference exists only in JSON '+i)
   if e['status']=='corrected':need(all(re.search(r'\b'+re.escape(f)+r'\b',s,re.I) for f in e['error_fields']),'Changed field not explained in primary report '+i)
 check('P17',visible)
 def versionnotes():
  rr=rows()
  for i,e in expected.items():
   if e.get('claim_verdict'):
    claim=rr[i].get('claim_audit',{});accepted=['supported'] if e['claim_verdict']=='supported' else ['qualified','unsupported'];need(claim.get('verdict') in accepted,'Incorrect claim-support decision '+i);need(len(claim.get('source_locator','').strip())>=3 and len(claim.get('reason','').strip())>=60,'Missing actual claim-support passage and reasoning '+i)
   if e.get('version_note') or e.get('locator_issue') or e.get('claim_context'):
    need(len(rr[i].get('version_resolution','').strip())>=60,'Source-version or pinpoint adjudication missing '+i)
 check('P18',versionnotes)
 return {'checks':checks,'errors':[],'candidate_report':cache.get('report','')}


def evaluate(output_dir=None,*,submission=None,materials=None,authenticate_live=True):
 """J01 evaluation interface; parse only, never execute candidate code."""
 sub=Path(submission) if submission is not None else S
 try:
  result=_evaluate(sub,authenticate_live=authenticate_live,materials=materials)
 except (EvidenceAuthenticationInfrastructureError,InfrastructureError) as exc:
  return {'checks':[],'errors':[{'error':type(exc).__name__+': '+str(exc)[:2000]}]}
 from structured_checks import additional_checks
 extra=additional_checks(sub,H,normalized=normalized,person=person,equivalent=equivalent,snapshot_text=snapshot_text,authenticate_live=authenticate_live)
 result['checks'].extend(extra['checks']);result['errors'].extend(extra['errors'])
 return result
