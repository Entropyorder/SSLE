"""Artifact and independent archival fact checks, never importing candidate code."""
import json,hashlib,math,re,os,subprocess,tempfile,shutil,traceback
from pathlib import Path
from collections import Counter
import fitz
from docx import Document
from jsonschema import Draft202012Validator,ValidationError
from scientific_contracts import bounded_submission, run_offline, visible_decision, require_sandbox, clean_environment
from verifier_runtime import CandidateFailure as SandboxFailure
from offline_sandbox import demote_offline
from numeric_display import contains_number
S=Path('/app/submission');H=Path(__file__).resolve().parent
class Failure(Exception):pass
def need(ok,msg):
 if not ok:raise Failure(msg)
def text(d):return '\n'.join([p.text for p in d.paragraphs]+[c.text for t in d.tables for r in t.rows for c in r.cells])
def norm(t):return re.sub(r'\s+',' ',t).strip()
def refs(x):
 if isinstance(x,dict):
  if 'citations' in x:
   need(isinstance(x['citations'],list),'Citations must be an array')
   for c in x['citations']:need(isinstance(c,dict),'Citation must be an object');yield c
  for k,v in x.items():
   if k!='citations':yield from refs(v)
 elif isinstance(x,list):
  for v in x:yield from refs(v)
def evaluate(output_dir, *, submission=None, materials=None, allow_rebuild=True):
 global S
 S=Path(submission) if submission is not None else Path('/app/submission')
 MAT=Path(materials) if materials is not None else Path('/app/materials')
 checks=[];errors=[];cache={};out=Path(output_dir)
 expected=json.loads((H/'audit_facts.json').read_text());cat=json.loads((H/'inputs/catalogue.json').read_text());byid={r['source_id']:r for r in cat}
 for r in cat:
  if hashlib.sha256((H/'inputs'/r['filename']).read_bytes()).hexdigest()!=r['sha256']:raise RuntimeError('Trusted source changed '+r['filename'])

 try:
  bounded_submission(S)
  if any(not (S/name).is_file() or (S/name).stat().st_size==0 for name in ['report.docx', 'report.pdf', 'evidence.json', 'run.sh', 'handoff.md']):raise SandboxFailure('Required handoff artifacts are missing or empty')
 except SandboxFailure as exc:return {'checks':[{'id':i,'outcome':'failed','message':str(exc)} for i in ['S01', 'S02', 'S03', 'S04', 'S05', 'S06', 'S07', 'S08', 'S09', 'S10', 'S11', 'S12', 'S13-actual-daily-inputs', 'S14-callable-model-behavior']],'errors':[]}
 def check(i,fn):
  try:checks.append({'id':i,'outcome':'passed','message':str(fn() or 'Satisfied')})
  except (Failure,SandboxFailure,KeyError,TypeError,ValueError,IndexError,UnicodeError) as exc:checks.append({'id':i,'outcome':'failed','message':str(exc)})
  except Exception:errors.append({'error':i+': '+traceback.format_exc()[-8000:]})
 def data():
  if 'data' not in cache:
   try:
    v=json.loads((S/'evidence.json').read_text());schema=json.loads((H/'inputs/evidence-schema.json').read_text());Draft202012Validator(schema).validate(v);cache['data']=v
   except (OSError,ValueError,ValidationError) as exc:raise Failure('Missing/malformed ledger: '+str(exc)[:600]) from exc
  return cache['data']
 def doc():
  if 'doc' not in cache:
   try:cache['doc']=Document(S/'report.docx')
   except Exception as exc:raise Failure('Missing/malformed native DOCX') from exc
  return cache['doc']
 def required():
  for n in ['report.docx','report.pdf','evidence.json','run.sh','handoff.md']:need((S/n).is_file() and (S/n).stat().st_size>0,'Missing '+n)
  need(os.access(S/'run.sh',os.X_OK),'run.sh must be executable');data()
 check('S01',required)
 def sources():
  rr=data()['sources'];need(len(rr)==len(cat) and {r['source_id'] for r in rr}==set(byid),'Incomplete source register')
  for r in rr:
   c=byid[r['source_id']]
   for key in ['filename','pages','sha256']:need(r[key]==c[key],'Wrong source edition '+r['source_id'])
   p=MAT/c['filename'];need(p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==c['sha256'],'Agent original changed')
 check('S02',sources)
 def citations():
  allrefs=list(refs(data()));covered=set()
  for c in allrefs:
   need(isinstance(c.get('source_id'),str) and c['source_id'] in byid,'Unknown source citation');covered.add(c['source_id']);need(type(c.get('page'))is int and 1<=c['page']<=byid[c['source_id']]['pages'],'Physical page outside source');need(isinstance(c.get('anchor'),str) and 2<=len(c['anchor'])<=350,'Visible evidence anchor missing')
  need(covered==set(byid),'A supplied source has no evidence role')
 check('S03',citations)
 def events():
  rr=data()['events'];dd={r['id']:r for r in rr};need(len(dd)==len(rr),'Duplicate event IDs')
  for k,date in expected['events'].items():
   need(k in dd,'Missing event '+k)
   got=re.sub(r'(T\d{2}:\d{2}):00Z$',r'\1Z',dd[k]['date']);date=re.sub(r'(T\d{2}:\d{2}):00Z$',r'\1Z',date);compatible=(got==date or any(long.startswith(short) and long[len(short):len(short)+1] in ['-','T'] for short,long in [(got,date),(date,got)]))
   need(compatible,'Wrong event/time role '+k)
  # A legitimate year/month/day precision variant is judged against its cited source,
  # rather than silently forcing the author's chosen date resolution.
  for r in rr:need(re.fullmatch(r'\d{4}(?:-\d{2}(?:-\d{2})?)?(?:T\d{2}:\d{2}(?::\d{2})?Z)?',r['date']) and r['citations'] and r['date_kind'],'Missing event precision, role or evidence')
 check('S04',events)
 def group(g):
  for key,y in expected['groups'][g].items():
   tid,rid,metric=key.split('/');need(tid in data()['tables'],'Missing evidence table '+tid);rows={r['id']:r for r in data()['tables'][tid]['rows']};need(rid in rows,'Missing evidence row '+rid);v=rows[rid]['values'].get(metric)
   
   if key.endswith(('/robust_at_printed','/robust_with_rounding')) and isinstance(v,str) and v.strip().lower() in ['yes','no']:v=int(v.strip().lower()=='yes')
   need(type(v) in [int,float] and math.isfinite(v),'Nonfinite/nonnumeric quantity '+key)
   difference=abs(abs(v)-abs(y)) if key in expected.get('sign_free_metrics',[]) else abs(v-y)
   need(difference<=max(1e-6,abs(y)*expected.get('relative_tolerance',.00005),expected.get('absolute_tolerances',{}).get(key,0)),'Incorrect source quantity or calculation '+key)
  
  return 'Independent quantities and arithmetic verified'
 for i,g in enumerate(['source1','source2','source3','derived'],5):check(f'S{i:02}',lambda g=g:group(g))

 def actual_daily_inputs():
  from model_audit import read_records
  read_records(S)
  return 'Actual original 86-day input records verified independently'
 check('S13-actual-daily-inputs',actual_daily_inputs)
 def callable_model():
  from model_audit import audit
  return audit(S)
 if allow_rebuild:
  if any(c['outcome']!='passed' for c in checks) or errors:checks.append({'id':'S14-callable-model-behavior','outcome':'failed','message':'Candidate artifact/scientific prerequisites failed; executable replay not attempted'})
  else:check('S14-callable-model-behavior',callable_model)
 else:checks.append({'id':'S14-callable-model-behavior','outcome':'skipped','message':'Local diagnostic omitted Linux candidate model execution; not an acceptance pass'})

 def issues():
  rr=data()['issues'];dd={r['id']:r for r in rr};need(len(dd)==len(rr),'Duplicate issue ID')
  for k in expected['issues']:
   need(k in dd and dd[k]['verdict'] in ['qualified','contradicted'] and len(dd[k]['decision'])>50 and dd[k]['citations'],'Missing or scientifically unsupported adjudication '+k)
   visible_decision(dd[k]['decision'],text(doc()))
 check('S09',issues)
 def native():
  d=doc();need(len(d.tables)>=4,'Native analytical tables absent');need(len(d.inline_shapes)>=2,'Two embedded evidence graphics absent');tt='\n'.join(c.text for t in d.tables for r in t.rows for c in r.cells)
  for v in expected['native_numbers']:need(contains_number(tt,v,absolute=.001,relative=.00005),'Numeric finding appears only in sidecar '+str(v))
  need(len(text(d))>1500,'Insufficient native analytical content')
  for r in cat:need(r['source_id'] in text(d),'Visible source identity missing')
 check('S10',native)
 def pdf():
  try:d=fitz.open(S/'report.pdf')
  except Exception as exc:raise Failure('Missing/malformed print PDF') from exc
  need(2<=len(d)<=26,'Print exceeds public editorial budget');a=Counter(re.findall(r'[a-z0-9]{3,}',text(doc()).lower()));b=Counter(re.findall(r'[a-z0-9]{3,}',' '.join(p.get_text() for p in d).lower()));need(sum((a&b).values())/max(1,sum(a.values()))>=.94,'Print loses native report content')
  for p in d:
   p.get_pixmap(matrix=fitz.Matrix(.2,.2));need(len(p.get_text().strip())>30,'Empty print page')
   for block in p.get_text('dict')['blocks']:
    for line in block.get('lines',[]):
     for span in line['spans']:
      x0,y0,x1,y1=span['bbox'];need(x0>=-2 and y0>=-2 and x1<=p.rect.width+2 and y1<=p.rect.height+2,'Print text outside page')
  return f'{len(d)} pages; print/native agreement checked'
 check('S11',pdf)
 def rebuild():
  require_sandbox()
  need((S/'run.sh').is_file(),'Missing offline entry');saved=Path(tempfile.mkdtemp(prefix='dossier-backup-'));backup=saved/'original';shutil.copytree(S,backup)
  for n in ['report.docx','report.pdf','evidence.json','handoff.md']:(S/n).unlink(missing_ok=True)
  shutil.rmtree(S/'figures',ignore_errors=True)
  for root,dirs,files in os.walk(S):
   os.chown(root,65534,65534);os.chmod(root,0o755)
   for n in files:p=Path(root)/n;need(not p.is_symlink(),'Source symlink');os.chown(p,65534,65534);p.chmod(0o755 if p.suffix=='.sh' else 0o644)
  home=Path(tempfile.mkdtemp(prefix='dossier-offline-'));home.chmod(0o777)
  clean={k:v for k,v in os.environ.items() if not any(t in k.upper() for t in ['KEY','TOKEN','SECRET','JUDGE_'])};clean.update(HOME=str(home),TMPDIR=str(home),MPLCONFIGDIR=str(home/'mpl'),PYTHONDONTWRITEBYTECODE='1')
  try:
   r=run_offline(['bash',str(S/'run.sh')],cwd='/app',env=clean,preexec_fn=demote_offline,timeout=200)
   need(r.returncode==0,'Rebuild nonzero: '+r.stderr[-1500:]);need(json.loads((S/'evidence.json').read_text())==data(),'Rebuild ledger drift');need(norm(text(Document(S/'report.docx')))==norm(text(doc())),'Rebuild native content drift');need((S/'report.pdf').is_file(),'Rebuild omitted print PDF');pdf()
   need(len(list((S/'figures').glob('*.svg')))>=2 and len(list((S/'figures').glob('*.csv')))>=2,'Editable graphics or plot data not regenerated')
  except (OSError,ValueError) as exc:raise Failure('Rebuild output invalid: '+str(exc)) from exc
  finally:shutil.rmtree(S,ignore_errors=True);shutil.copytree(backup,S)
  return 'Clean rebuild with UID65534, no IP sockets, no verifier credentials'
 if allow_rebuild:
  if any(c['outcome']!='passed' for c in checks) or errors:checks.append({'id':'S12','outcome':'failed','message':'Candidate artifact/scientific prerequisites failed; executable replay not attempted'})
  else:check('S12',rebuild)
 else:checks.append({'id':'S12','outcome':'skipped','message':'Local diagnostic omitted Linux offline rebuild; not an acceptance pass'})
 return {'checks':checks,'errors':errors}
