"""Independent source-fact, arithmetic and artifact checks. Candidate code is only
executed in a demoted offline child, never imported into the verifier process.
"""
from pathlib import Path
from collections import Counter
import json,math,hashlib,re,os,subprocess,tempfile,shutil,zipfile,traceback,unicodedata
import xml.etree.ElementTree as ET
from jsonschema import Draft202012Validator,ValidationError
import fitz
from docx import Document
from scientific_contracts import bounded_submission, run_offline, visible_decision, require_sandbox, clean_environment
from verifier_runtime import CandidateFailure as SandboxFailure
from offline_sandbox import demote_offline
S=Path('/app/submission');H=Path(__file__).resolve().parent
class Failure(Exception):pass
def need(ok,msg):
 if not ok:raise Failure(msg)
def num(x):return type(x) in (int,float) and math.isfinite(x)
def near(x,y,msg,tol=1e-5):need(num(x) and abs(x-y)<=tol*max(1,abs(y)),msg)
def text(d):return '\n'.join([p.text for p in d.paragraphs]+[c.text for t in d.tables for r in t.rows for c in r.cells])
def norm(s):return re.sub(r'[^a-z0-9]','',s.lower())
from numeric_display import contains_number

def citations(x):
 if isinstance(x,dict):
  if 'citations' in x:
   need(isinstance(x['citations'],list),'Candidate citations extension must be a list')
   for citation in x['citations']:
    need(isinstance(citation,dict),'Candidate citation must be an object')
    need(isinstance(citation.get('source_id'),str),'Candidate citation source ID must be a string')
    yield citation
  for k,v in x.items():
   if k!='citations':yield from citations(v)
 elif isinstance(x,list):
  for v in x:yield from citations(v)
def evaluate(output_dir, *, submission=None, materials=None, allow_rebuild=True):
 global S
 S=Path(submission) if submission is not None else Path('/app/submission')
 MAT=Path(materials) if materials is not None else Path('/app/materials')
 out=Path(output_dir);out.mkdir(parents=True,exist_ok=True);checks=[];errors=[];cache={}
 cats=json.loads((H/'inputs/catalogue.json').read_text());cat={r['source_id']:r for r in cats}
 # Trusted originals must be genuine and fixed even if a submitted tree is invalid.
 for r in cats:
  if hashlib.sha256((H/'inputs'/r['filename']).read_bytes()).hexdigest()!=r['sha256']:raise RuntimeError('Baked original changed '+r['filename'])

 try:
  bounded_submission(S)
  if any(not (S/name).is_file() or (S/name).stat().st_size==0 for name in ['report.docx', 'report.pdf', 'evidence.json', 'run.sh', 'handoff.md']):raise SandboxFailure('Required handoff artifacts are missing or empty')
 except SandboxFailure as exc:return {'checks':[{'id':i,'outcome':'failed','message':str(exc)} for i in ['S01-deliverables', 'S02-source-register', 'S03-immutable-corpus', 'S04-page-evidence', 'S05-date-roles', 'S06-adjudication-coverage', 'S07-regulation-ledger', 'S08-household-city-values', 'S09-laboratory-table', 'S10-filter-chart-extraction', 'S11-surveillance-accounting', 'S12-blood-comparisons', 'S13-editable-visible-evidence', 'S14-print-agreement', 'S15-offline-rebuild']],'errors':[]}
 def check(i,f):
  try:message=f();checks.append(dict(id=i,outcome='passed',message=str(message or 'Requirement satisfied')))
  except (Failure,SandboxFailure,AssertionError,KeyError,TypeError,ValueError,IndexError,UnicodeError) as e:checks.append(dict(id=i,outcome='failed',message=str(e)))
  except Exception:errors.append(dict(error=i+': '+traceback.format_exc()[-9000:]))
 def data():
  if 'data' not in cache:
   try:
    x=json.loads((S/'evidence.json').read_text());need(isinstance(x,dict),'Ledger must be object')
    schema=json.loads((H/'inputs/evidence-schema.json').read_text())
    Draft202012Validator.check_schema(schema)
    try:Draft202012Validator(schema).validate(x)
    except ValidationError as exc:raise Failure('Candidate ledger violates public structural schema at '+str(list(exc.absolute_path))+': '+exc.message[:450]) from exc
    cache['data']=x
   except (OSError,ValueError,UnicodeError) as e:raise Failure('Missing/malformed evidence.json: '+str(e)) from e
  return cache['data']
 def doc():
  if 'doc' not in cache:
   try:cache['doc']=Document(S/'report.docx')
   except Exception as e:raise Failure('Malformed DOCX: '+str(e)) from e
  return cache['doc']
 def required():
  for n in ['report.docx','report.pdf','evidence.json','run.sh','handoff.md']:need((S/n).is_file() and (S/n).stat().st_size>0,'Missing '+n)
  need(os.access(S/'run.sh',os.X_OK),'run.sh not executable')
  for k in ['sources','events','issues','regulation','household','filters','blood']:need(k in data(),'Missing ledger component '+k)
 check('S01-deliverables',required)
 def sources():
  rr=data().get('sources');need(isinstance(rr,list) and len(rr)==len(cat),'Five-source identity register required');need({r.get('source_id') for r in rr}==set(cat),'Unknown/missing source')
  for r in rr:
   c=cat[r['source_id']]
   for k in ['filename','sha256','pages']:need(r.get(k)==c[k],'Wrong source identity '+r['source_id']+' '+k)
  return 'Five fixed official editions accounted for'
 check('S02-source-register',sources)
 def immutable():
  for r in cats:
   p=MAT/r['filename'];need(p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==r['sha256'],'Agent original modified '+r['filename'])
  return '131 original pages unchanged; scans were not fabricated'
 check('S03-immutable-corpus',immutable)
 def refs():
  refs=list(citations(data()));need(len(refs)>=30,'Insufficient claim-level citations');covered=set()
  for r in refs:
   need(isinstance(r,dict) and r.get('source_id') in cat,'Unknown citation source');c=cat[r['source_id']];covered.add(r['source_id']);need(type(r.get('page'))is int and 1<=r['page']<=c['pages'],'Physical citation page out of range');need(isinstance(r.get('anchor'),str) and 2<=len(r['anchor'].strip())<=350,'Missing/implausible visible anchor')
  need(covered==set(cat),'Corpus source omitted from support');return 'Physical-page references valid; source-page and corpus bounds checked without a model'
 check('S04-page-evidence',refs)
 def chronology():
  rows=data().get('events',[]);need(isinstance(rows,list) and len(rows)>=12,'Chronology too coarse');need(len({r.get('id') for r in rows})==len(rows),'Duplicate event IDs')
  for r in rows:need(re.fullmatch(r'\d{4}(?:-\d{2}(?:-\d{2})?)?',str(r.get('date',''))) and r.get('date_kind') and r.get('event') and r.get('citations'),'Incomplete or invalid date-role event; preserve original year/month/day precision')
  dates={r['date'] for r in rows}
  for date in ['2015-02-18','2015-02-26','2015-03-03','2015-04-02','2015-04-24','2015-04-28','2015-06-24','2015-10-16','2015-10-21','2015-11-04','2016-01-21','2016-06-22','2016-06-24','2016-07-01','2018-07-19']:need(date in dates,'Missing sample/knowledge/document chronology date '+date)
  # Either source-switch reading can head the narrative; discrepancy is semantic.
  need('2014-04-25' in dates or '2014-04-30' in dates,'Initial source switch omitted')
  return 'Event, notification, final/transmittal and publication landmarks retained'
 check('S05-date-roles',chronology)
 def issues():
  rr=data().get('issues',[]);need(isinstance(rr,list),'Issues must be array');dd={r.get('id'):r for r in rr}
  for i in ['date-conflicts','contemporaneous-knowledge','regulatory-risk','household-protocol','filter-comparability','conditional-advice','blood-denominators','odds-not-risk','attribution']:
   need(i in dd,'Missing adjudication '+i);r=dd[i];need(isinstance(r.get('decision'),str) and r['decision'].strip() and r.get('claim') and len(r.get('citations',[]))>=1,'Missing adjudication or support '+i);visible_decision(r['decision'],text(doc()))
  return 'Nine substantive questions have explicit source-linked decisions; candidate-written decisions are visible in the native report'
 check('S06-adjudication-coverage',issues)
 def regulation():
  x=data().get('regulation',{});near(x.get('action_level_ppb'),15,'Wrong historical action level');near(x.get('quantitation_ppb'),5,'Wrong audit PQL');c=x.get('compliance',[]);need(len(c)==2,'Two compliance periods required')
  lookup={r.get('period_start'):r for r in c}
  for start,end,n in [('2014-07-01','2014-12-31',6),('2015-01-01','2015-06-30',11)]:need(start in lookup and lookup[start].get('period_end')==end,'Compliance period mismatch');near(lookup[start].get('lead_90th_ppb'),n,'Wrong90th percentile')
  o=x.get('order',{});need(o.get('signed_date')=='2016-01-21','Wrong signed order date');need(isinstance(o.get('recipients'),list) and len(o['recipients'])>=3,'Order respondents absent');need(len(o.get('requirements',[]))>=3,'Operative order requirements absent')
  return 'Regulatory values and dates checked; legal source and source-defined numeric account checked'
 check('S07-regulation-ledger',regulation)
 def city():
  x=data().get('household',{});rr=x.get('city_samples',[]);need(len(rr)==3,'Three city sample records required');lookup={r.get('date'):r for r in rr}
  for date,value in [('2015-02-18',104),('2015-03-03',397),('2015-04-02',707)]:need(date in lookup,'Missing city sample date');near(lookup[date].get('lead'),value,'Wrong city lead value');need(any(c['source_id']=='residences-2015' and c['page'] in [3,13] for c in lookup[date].get('citations',[])),'City sample lacks supporting scan page')
  need(re.search('microgram|µg|μg|ug',str(x.get('units','')),re.I),'Household lead units ambiguous');return 'Selected-home city dates and concentrations certified'
 check('S08-household-city-values',city)
 def vt():
  x=data().get('household',{});rr=x.get('vt_low_flow',[]);need(len(rr)==10,'First low-flow table has10bottles');lookup={r.get('sample_id'):r for r in rr}
  wanted=[('M-1',1000,2171),('M-2',1000,3550),('M-3',1000,5224),('M-4',1000,1412),('M-5',1000,3735),('M-6',1000,1038),('M-7',1000,2542),('M-21',125,1759),('M-22',125,552),('M-23',125,1857)]
  for sid,v,pb in wanted:need(sid in lookup,'Bottle identifier missing '+sid);near(lookup[sid].get('volume_ml'),v,'Wrong bottle volume');near(lookup[sid].get('lead'),pb,'Wrong Pb cell '+sid)
  avg=sum(v[2] for v in wanted)/10;weighted=sum(v[1]*v[2] for v in wanted)/sum(v[1] for v in wanted);near(x.get('arithmetic_mean'),avg,'Wrong equal-bottle mean');near(x.get('volume_weighted_mean'),weighted,'Wrong volume weighting');need(str(x.get('calculation_scope','')).strip(),'Calculation applicability missing');return 'Scanned row and actual collected-volume arithmetic independently certified'
 check('S09-laboratory-table',vt)
 def filters():
  rr=data().get('filters',{}).get('groups',[]);need(len(rr)==6,'Six separate filter groups required');lookup={(r.get('program'),r.get('condition')):r for r in rr}
  for p,c,n,m,a,q in [('FG','unfiltered',290,4080,37.7,52),('FG','new',214,1,.2,.5),('FG','used',215,2.9,.3,.5),('FH','unfiltered',51,350,13.9,15),('FH','new',10,.4,.2,.2),('FH','used',46,1.1,.2,.3)]:
   need((p,c) in lookup,'Filter condition missing');r=lookup[p,c]
   for k,v in [('taps',n),('maximum',m),('mean',a),('p90',q)]:near(r.get(k),v,'Wrong filter '+p+'/'+c+'/'+k)
  need(str(data()['filters'].get('protocol','')).strip(),'Filter protocols/censoring missing');return 'All chart counts/maxima/means/percentiles checked independently'
 check('S10-filter-chart-extraction',filters)
 def bloodflow():
  x=data().get('blood',{}).get('record_flow',{})
  for k,v in [('estimated_children',9622),('tested_children',7306),('pre_exclusion_tests',9672),('excluded_subsequent_tests',250),('analyzed_tests',9422),('elevated_results',284)]:near(x.get(k),v,'Wrong surveillance '+k)
  need(x['pre_exclusion_tests']-x['excluded_subsequent_tests']==x['analyzed_tests'],'Record flow fails arithmetic');return 'Children and pre/postexclusion test counts distinguishable'
 check('S11-surveillance-accounting',bloodflow)
 def bloodperiods():
  b=data().get('blood',{});rr=b.get('periods',[]);need(len(rr)==4,'Four periods required');lookup={r.get('id'):r for r in rr}
  wanted=[('before','2013-04-25','2014-04-24',2408,74,3.1,None,None,None,None),('early','2014-04-25','2015-01-02',1694,84,5.,1.65,[1.2,2.26],1.46,[1.06,2.01]),('late','2015-01-03','2015-10-15',1990,78,3.9,1.29,[.93,1.78],1.28,[.92,1.76]),('return','2015-10-16','2016-03-16',3330,48,1.4,.46,[.32,.67],.75,[.51,1.12])]
  for i,s,e,n,v,p,o,oc,a,ac in wanted:
   need(i in lookup,'Period ID missing');r=lookup[i];need(r.get('start')==s and r.get('end')==e,'Period boundaries wrong '+i)
   for k,num2 in [('tests',n),('elevated',v),('reported_percent',p)]:near(r.get(k),num2,'Wrong period '+i+' '+k)
   for k,num2 in [('published_OR',o),('adjusted_OR',a)]:
    if num2 is None:need(r.get(k) in [None,1],'Baseline must be referent')
    else:near(r.get(k),num2,'Wrong odds estimate '+i)
   for k,expected in [('published_OR_CI',oc),('adjusted_OR_CI',ac)]:
    if expected is not None:
     vals=r.get(k);need(isinstance(vals,list) and len(vals)==2,'Missing confidence interval')
     for u,v2 in zip(vals,expected):near(u,v2,'Wrong CI endpoint')
  c=b.get('early_vs_before',{})
  for k,y in [('risk_difference_pp',100*(84/1694-74/2408)),('crude_risk_ratio',(84/1694)/(74/2408)),('crude_odds_ratio',(84/1610)/(74/2334))]:near(c.get(k),y,'Wrong independently derived '+k)
  return 'Four windows, source estimates and independent crude comparisons certified'
 check('S12-blood-comparisons',bloodperiods)
 def editable():
  d=doc();t=text(d);need(len(t)>=1000,'Report lacks visible research content');need(len(d.tables)>=4,'Native analytical tables missing');tabletext='\n'.join(c.text for tab in d.tables for row in tab.rows for c in row.cells)
  for n in [104,397,707,2171,3550,5224,290,214,215,51,10,46,9622,7306,9672,9422,250,284,2408,1694,1990,3330]:need(contains_number(tabletext,n),'Required numeric evidence exists only in sidecar '+str(n))
  need(all(r['source_id'] in t for r in cats),'Visible source register absent');need(len(d.inline_shapes)>=2,'Two embedded evidence graphics required')
  with zipfile.ZipFile(S/'report.docx') as z:
   need(len([n for n in z.namelist() if n.startswith('word/media/')])>=2,'Chart image resources missing')
   for n in z.namelist():
    if n.endswith('.rels'):
     try:rels=ET.fromstring(z.read(n))
     except ET.ParseError as e:raise Failure('Invalid relationships XML') from e
     for rel in rels:need(not (rel.attrib.get('Type','').endswith('/image') and rel.attrib.get('TargetMode','').lower()=='external'),'External image is not self-contained')
  return 'Substantive paragraphs, native tables, graphics and references are editable and embedded'
 check('S13-editable-visible-evidence',editable)
 def pdfcheck():
  try:d=fitz.open(S/'report.pdf')
  except Exception as e:raise Failure('Invalid report PDF: '+str(e)) from e
  need(9<=len(d)<=16,'Unusable print report length');pt=' '.join(p.get_text() for p in d);dt=text(doc());a=Counter(re.findall(r'[a-z0-9]{3,}',dt.lower()));b=Counter(re.findall(r'[a-z0-9]{3,}',pt.lower()));recall=sum((a&b).values())/max(1,sum(a.values()));need(recall>=.94,'Print export omits editable report content')
  for p in d:
   p.get_pixmap(matrix=fitz.Matrix(.2,.2));need(len(p.get_text().strip())>40,'Empty print page')
   for block in p.get_text('dict')['blocks']:
    for line in block.get('lines',[]):
     for span in line['spans']:
      x0,y0,x1,y1=span['bbox'];need(x0>=-2 and y0>=-2 and x1<=p.rect.width+2 and y1<=p.rect.height+2,'Printed text outside page')
  return f'{len(d)} print pages; content agreement {recall:.3f}'
 check('S14-print-agreement',pdfcheck)
 def rebuild():
  require_sandbox()
  need((S/'run.sh').is_file(),'Missing rebuild entry');saved=Path(tempfile.mkdtemp(prefix='flint-rebuild-',dir='/tmp'));backup=saved/'original';shutil.copytree(S,backup)
  for n in ['report.docx','report.pdf','evidence.json','blood_periods.png','filter_groups.png']:(S/n).unlink(missing_ok=True)
  for root,dirs,files in os.walk(S):
   os.chown(root,65534,65534);os.chmod(root,0o755)
   for n in files:
    p=Path(root)/n;need(not p.is_symlink(),'Source symlink');os.chown(p,65534,65534);p.chmod(0o755 if p.suffix=='.sh' else 0o644)
  home=Path(tempfile.mkdtemp(prefix='flint-offline-',dir='/tmp'));home.chmod(0o777);env={k:v for k,v in os.environ.items() if not any(t in k.upper() for t in ['KEY','TOKEN','SECRET','JUDGE_'])};env.update(HOME=str(home),TMPDIR=str(home),PYTHONDONTWRITEBYTECODE='1')
  try:
   r=run_offline(['bash',str(S/'run.sh')],cwd='/app',env=env,preexec_fn=demote_offline,timeout=180)
   need(r.returncode==0,'Offline rebuild nonzero: '+r.stderr[-1600:])
   for n in ['report.docx','report.pdf','evidence.json']:need((S/n).is_file() and (S/n).stat().st_size>0,'Rebuild omitted '+n)
   need(json.loads((S/'evidence.json').read_text())==data(),'Rebuild changed audited ledger');need(norm(text(Document(S/'report.docx')))==norm(text(doc())),'Rebuilt editable content changed');pdfcheck()
  finally:
   shutil.rmtree(S,ignore_errors=True);shutil.copytree(backup,S)
  return 'UID65534 offline clean rebuild regenerated matching report, export and ledger'
 if allow_rebuild:
  if any(c['outcome']!='passed' for c in checks) or errors:checks.append({'id':'S15-offline-rebuild','outcome':'failed','message':'Candidate artifact/scientific prerequisites failed; executable replay not attempted'})
  else:check('S15-offline-rebuild',rebuild)
 else:checks.append({'id':'S15-offline-rebuild','outcome':'skipped','message':'Local diagnostic omitted Linux offline rebuild; not an acceptance pass'})
 return dict(checks=checks,errors=errors)
