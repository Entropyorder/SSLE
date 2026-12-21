"""Artifact-only atomic checks. Does not import candidate Python or use gold prose matching.
All automated scores use deterministic artifact and scientific checks; human visual review remains separate.
"""
from pathlib import Path
import csv,hashlib,json,math,os,re,subprocess,traceback,zipfile,shutil,tempfile
from collections import Counter
from difflib import SequenceMatcher
import fitz
from docx import Document
from PIL import Image
from scientific_contracts import bounded_submission, run_offline, visible_decision, require_sandbox, clean_environment
from verifier_runtime import CandidateFailure as SandboxFailure
from offline_sandbox import demote_offline

APP=Path('/app');SUB=APP/'submission';HERE=Path(__file__).resolve().parent
FACTS=json.loads((HERE/'trusted/facts.json').read_text())
CATALOGUE=json.loads((HERE/'trusted/source_catalogue.json').read_text())
class CandidateFailure(Exception):pass

def need(x,message):
 if not x:raise CandidateFailure(message)
def candidate_docx(path):
 try:return Document(path)
 except Exception as exc:raise CandidateFailure('Missing or malformed candidate DOCX: '+str(exc)) from exc

def candidate_pdf(path):
 try:return fitz.open(path)
 except (OSError,ValueError,RuntimeError) as exc:raise CandidateFailure('Missing or malformed candidate PDF: '+str(exc)) from exc

def norm(x):return re.sub(r'[^a-z0-9]+','',str(x).lower())
def words(x):return re.findall('[a-z0-9]+',str(x).lower())
def close(a,b):return abs(a-b)<=1e-6
def load_csv(name):
 p=SUB/name
 try:
  with p.open(encoding='utf-8-sig',newline='') as f:
   reader=csv.DictReader(f);need(reader.fieldnames,'CSV header absent: '+name);rows=list(reader)
 except (OSError,UnicodeError,csv.Error) as e:raise CandidateFailure(str(e)) from e
 need(rows and len(rows)<20000,'Empty or unreasonable CSV: '+name);need(all(None not in r and all(v is not None for v in r.values()) for r in rows),'Malformed CSV: '+name)
 return rows

def col(row,*names,default=''):
 d={norm(k):v for k,v in row.items()}
 for k in names:
  if norm(k) in d:return d[norm(k)]
 return default

def number(x):
 try:v=float(str(x).replace(',','').replace('$','').strip())
 except (ValueError,TypeError) as e:raise CandidateFailure('Non-numeric quantity: '+str(x)) from e
 need(math.isfinite(v),'Nonfinite quantity');return v

def refs(text):
 out=[]
 for m in re.finditer(r'\b(caaa1990|epa1995|epa1996|epa1999|epa2000|gao1994|gao2000)\s*[: ]\s*(?:pp?\.?\s*)?((?:\d+\s*(?:[-–]\s*\d+)?)(?:\s*[,;]\s*\d+\s*(?:[-–]\s*\d+)?)*)',str(text),re.I):
  source=m.group(1).lower();page_set=set()
  for group in re.split('[,;]',m.group(2)):
   ns=[int(v) for v in re.findall(r'\d+',group)]
   if len(ns)==2:
    need(0<ns[0]<=ns[1]<1000,'Invalid source-page interval');page_set.update(range(ns[0],ns[1]+1))
   else:page_set.update(ns)
  out.append((source,page_set))
 return out

def sourcefield(row):return col(row,'sources','source_references','references','evidence','source_pages','citations')

def metric_index(rows):
 index={}
 aliases={'initialallocation':'initialallocation','phaseiextension':'phaseiextension','phase1extension':'phaseiextension','substitutionunits':'substitution','earlyreductioncredit':'earlyreductioncredits','allowanceauctions':'auction','auctionallowances':'auction','compensatingunits':'compensating','smalldieselallowances':'smalldiesel','conservationallowances':'conservation','totalallocation':'allocationtotal','allocationtotal':'allocationtotal','totaldeductions':'alldeductions','emissiondeductions':'emissionsdeductions','bankin':'incomingbank','bankout':'outgoingbank','currentyearallocation':'newallocation','totalallowable':'totalavailable','conservationrenewable':'priorvintageconservation','reportedtotal':'reportedunion','computedunion':'calculatedunion','uniondifference':'uniondiscrepancy','nextvintageoffsets':'penaltyoffsetsnextvintage'}
 for r in rows:
  key=norm(col(r,'metric','quantity','measure','item','category'));key=aliases.get(key,key)
  period=col(r,'period','year','compliance_year','measurement_period');year=re.search(r'19\d{2}|20\d{2}',period)
  if not year:continue
  pair=(year.group(),key)
  need(pair not in index,'Ambiguous duplicate metric/year: '+str(pair));index[pair]=r
 return index

def metric(index,period,key):
 need((period,norm(key)) in index,'Missing metric '+period+' '+key);r=index[period,norm(key)]
 value=number(col(r,'value','amount','quantity_value','estimate'))
 expected=next((x for x in FACTS['metrics'] if re.search(r'19\d{2}|20\d{2}',x['period']).group()==period and norm(x['metric'])==norm(key)),None)
 if expected:
  actual_unit=col(r,'unit','units').lower();expected_unit=expected['unit'].lower()
  if 'billion' in expected_unit:
   if any(w in actual_unit for w in ['million','mn']):value/=1000
   elif not any(w in actual_unit for w in ['billion','bn']):value/=1e9
  elif 'million' in expected_unit:
   if any(w in actual_unit for w in ['billion','bn']):value*=1000
   elif not any(w in actual_unit for w in ['million','mn']):value/=1e6
  elif 'million' in actual_unit:value*=1e6
  elif 'thousand' in actual_unit:value*=1000
 return value

def check_metrics(index,keys):
 expected={(re.search(r'19\d{2}|20\d{2}',r['period']).group(),norm(r['metric'])):r for r in FACTS['metrics']}
 for period,key in keys:
  r=expected[period,norm(key)];actual=metric(index,period,key);tol=1e-7 if isinstance(r['value'],int) else .001
  need(abs(actual-r['value'])<=tol,f'{period} {key}: {actual} differs from source quantity')
  row=index[period,norm(key)];need(col(row,'unit','units').strip(),'Quantity without units: '+key);need(col(row,'population','scope','cohort').strip(),'Quantity without population: '+key)
 return 'Source quantities, explicit units and populations checked: '+str(len(keys))

def evaluate(output_dir, *, submission=None, materials=None, allow_rebuild=True):
 global SUB
 SUB=Path(submission) if submission is not None else Path('/app/submission')
 material_root=Path(materials) if materials is not None else Path('/app/materials')
 checks=[];errors=[];cache={}

 try:
  bounded_submission(SUB)
  if any(not (SUB/name).is_file() or (SUB/name).stat().st_size==0 for name in ['dossier.docx', 'dossier.pdf', 'timeline.csv', 'evidence.csv', 'reconciliation.csv', 'run.sh']):raise SandboxFailure('Required handoff artifacts are missing or empty')
 except SandboxFailure as exc:return {'checks':[{'id':i,'outcome':'failed','message':str(exc)} for i in ['S01', 'S02', 'S03', 'S04', 'S05', 'S06', 'S07', 'S08', 'S09', 'S10', 'S11', 'S13-claim-decisions-visible', 'S12']],'errors':[]}
 def check(id,fn):
  try:message=fn();checks.append(dict(id=id,outcome='passed',message=message or 'Passed'))
  except (CandidateFailure,SandboxFailure,AssertionError,KeyError,TypeError,ValueError,IndexError,UnicodeError) as e:checks.append(dict(id=id,outcome='failed',message=str(e)))
  except Exception:errors.append(dict(error=id+': '+traceback.format_exc()))
 def document():
  need(SUB.is_dir() and not SUB.is_symlink(),'Submission directory absent/unsafe')
  for p in SUB.rglob('*'):
   need(not p.is_symlink(),'Submission symlink: '+str(p))
   if p.is_file():need(p.stat().st_size<100*1024*1024,'Unreasonable submitted file size')
  for name in ['dossier.docx','dossier.pdf','timeline.csv','evidence.csv','reconciliation.csv','run.sh']:
   p=SUB/name;need(p.is_file() and p.stat().st_size>0,'Required artifact absent: '+name)
  need(zipfile.is_zipfile(SUB/'dossier.docx'),'Not a DOCX package');d=candidate_docx(SUB/'dossier.docx');need(len(d.tables)>=4,'Insufficient native editable evidence tables')
  text='\n'.join([p.text for p in d.paragraphs]+[c.text for t in d.tables for r in t.rows for c in r.cells]);need(len(text)>7000,'Report lacks substantive native text')
  pdf=candidate_pdf(SUB/'dossier.pdf');need(not pdf.is_encrypted and 4<=len(pdf)<=35,'Unusable report PDF');pt='\n'.join(p.get_text() for p in pdf)
  a,b=Counter(words(text)),Counter(words(pt));coverage=sum((a&b).values())/max(1,sum(a.values()));need(coverage>.94,'DOCX/PDF text disagreement')
  for p in pdf:
   pix=p.get_pixmap(matrix=fitz.Matrix(.3,.3));need(pix.width>100 and pix.height>100,'Page did not render')
   for block in p.get_text('dict')['blocks']:
    for line in block.get('lines',[]):
     for span in line.get('spans',[]):
      r=fitz.Rect(span['bbox']);need(r.x0>=-2 and r.y0>=-2 and r.x1<=p.rect.width+2 and r.y1<=p.rect.height+2,'PDF text outside page')
  need(sum(len(p.get_images()) for p in pdf)>=2,'No embedded timeline/accounting figures');cache.update(doc=d,text=text,pdf=pdf)
  return f'{len(pdf)} pages rendered; DOCX has native tables; PDF word coverage={coverage:.3f}'
 check('S01',document)
 def originals():
  for x in CATALOGUE:
   p=material_root/x['file']
   if not p.is_file():raise RuntimeError('Verifier baked source absent: '+str(p))
   if hashlib.sha256(p.read_bytes()).hexdigest()!=x['sha256']:raise RuntimeError('Verifier baked source hash mismatch')
  return 'Seven original source hashes agree with frozen catalogue'
 check('S02',originals)
 def csvs():
  for key in ('timeline','evidence','reconciliation'):cache[key]=load_csv(key+'.csv')
  cache['metrics']=metric_index(cache['reconciliation']);return 'Three machine-readable companions parsed without broken boundaries'
 check('S03',csvs)
 def chronology():
  rows=cache.get('timeline') or load_csv('timeline.csv');dates=[]
  for r in rows:
   date=col(r,'date','event_date');need(re.fullmatch(r'\d{4}(?:-\d{2}(?:-\d{2})?)?',date),'Invalid/overprecise date syntax');dates.append(date)
   precision=col(r,'date_precision','precision').lower();need(precision in ('day','month','year'),'Date precision not explicit');need(len(date)=={'day':10,'month':7,'year':4}[precision],'Date syntax conflicts with declared precision')
   need(col(r,'event','description').strip() and col(r,'event_type','type','track').strip(),'Timeline event or type empty')
  need(dates==sorted(dates),'Timeline not chronological');need(len(rows)>=10,'Timeline omits requested stages')
  for exp in ['1990-11-15','1993-03','1994-03','1995-01-01','1996-01-01','1999-12-31','2000-01-01','2001-03-01']:
   need(any(v==exp or (len(exp)==7 and v.startswith(exp+'-')) for v in dates),'Missing dated stage '+exp)
  return 'Required dated stages and honest precision fields are present in chronological order'
 check('S04',chronology)
 def citations():
  used=set();counts={x['source_id']:len(fitz.open(material_root/x['file'])) for x in CATALOGUE}
  for kind in ['timeline','evidence','reconciliation']:
   for r in cache.get(kind) or load_csv(kind+'.csv'):
    rr=refs(sourcefield(r));need(rr,'No recoverable source/page citation in '+kind+' row')
    for source,pages in rr:
     need(pages and min(pages)>0 and max(pages)<=counts[source],'Cited physical page outside original');used.add(source)
  need(used==set(counts),'Not all seven originals inform the evidence companions')
  return 'Every companion row identifies valid physical source pages; all seven sources are used'
 check('S05',citations)
 def coverage():
  idx=cache.get('metrics') or metric_index(load_csv('reconciliation.csv'))
  keys=[('1995',k) for k in ['statutory_core_units','core_plants','additional_units','so2_units']]+[(y,k) for y in ['1996','1999'] for k in ['so2_units','nox_units','overlap_units','reported_union','calculated_union']]+[('1996','union_discrepancy')]+[('2000',k) for k in ['so2_units','nox_units']]
  msg=check_metrics(idx,keys)
  for y in ['1996','1999']:
   need(close(metric(idx,y,'calculated_union'),metric(idx,y,'so2_units')+metric(idx,y,'nox_units')-metric(idx,y,'overlap_units')),'Set union does not reconcile')
  need(close(metric(idx,'1996','calculated_union')-metric(idx,'1996','reported_union'),metric(idx,'1996','union_discrepancy')),'1996 source inconsistency hidden')
  return msg+'; 1996 discrepancy retained and 1999 set arithmetic closes'
 check('S06',coverage)
 def allocation():
  idx=cache.get('metrics') or metric_index(load_csv('reconciliation.csv'));names=['initial_allocation','phase_i_extension','substitution','early_reduction_credits','auction','compensating','small_diesel','conservation'];msg=check_metrics(idx,[('1995',k) for k in names+['allocation_total']]);need(close(sum(metric(idx,'1995',k) for k in names),metric(idx,'1995','allocation_total')),'1995 scanned allocation table does not sum');return msg
 check('S07',allocation)
 def deductions():
  idx=cache.get('metrics') or metric_index(load_csv('reconciliation.csv'));names=['emissions_deductions','all_deductions','other_deductions','unused_after_all_deductions','unused_if_emissions_only'];msg=check_metrics(idx,[('1995',k) for k in names]);need(close(metric(idx,'1995','all_deductions')-metric(idx,'1995','emissions_deductions'),metric(idx,'1995','other_deductions')),'Other deductions not reconciled');need(close(metric(idx,'1995','allocation_total')-metric(idx,'1995','all_deductions'),metric(idx,'1995','unused_after_all_deductions')),'Wrong unused-issued balance');return msg
 check('S08',deductions)
 def bank():
  idx=cache.get('metrics') or metric_index(load_csv('reconciliation.csv'));names=['new_allocation','incoming_bank','prior_vintage_conservation','total_available','emissions_deductions','penalty_offsets_next_vintage','all_deductions','outgoing_bank','excess_emissions','noncompliant_units','penalty_rate','monetary_penalty','bridge_residual'];msg=check_metrics(idx,[('2000',k) for k in names]);need(close(sum(metric(idx,'2000',k) for k in ['new_allocation','incoming_bank','prior_vintage_conservation']),metric(idx,'2000','total_available')),'Incoming vintage bridge does not sum');need(close(metric(idx,'2000','total_available')-metric(idx,'2000','emissions_deductions'),metric(idx,'2000','outgoing_bank')),'Outgoing bank confuses next-vintage offsets');need(close(metric(idx,'2000','excess_emissions')*metric(idx,'2000','penalty_rate'),metric(idx,'2000','monetary_penalty')),'Monetary penalty does not reconcile');return msg
 check('S09',bank)
 def forecasts():
  idx=cache.get('metrics') or metric_index(load_csv('reconciliation.csv'));names=['command_control_cost','intrautility_cost','maximum_interutility_cost','extra_interutility_saving'];msg=check_metrics(idx,[('2002',k) for k in names]);need(abs(metric(idx,'2002','intrautility_cost')-metric(idx,'2002','maximum_interutility_cost')-metric(idx,'2002','extra_interutility_saving'))<1e-8,'Scenario difference incorrect')
  for key in names:
   r=idx['2002',norm(key)];unit=col(r,'unit','units').lower();need('1992' in unit and any(x in unit for x in ['usd','dollar','$']),'Price year or dollar units missing from forecast quantities')
  return msg+'; 2002 forecast year and 1992 price-year units retained'
 check('S10',forecasts)
 def outcomes():
  idx=cache.get('metrics') or metric_index(load_csv('reconciliation.csv'));keys=[('1980',k) for k in ['phase_i_1980_emissions','phase_i_1995_emissions']]+[('1990',k) for k in ['national_utility_1990_emissions','national_utility_1995_emissions','national_utility_1998_emissions']]+[('1989',k) for k in ['eastern_sulfur_deposition_change','eastern_nitrogen_deposition_change']];return check_metrics(idx,keys)
 check('S11',outcomes)

 def claim_decisions():
  claims=cache.get('evidence') or load_csv('evidence.csv')
  ids=[col(r,'claim_id','claim','id').upper() for r in claims]
  need(set(ids)=={'C'+str(i) for i in range(1,9)} and len(ids)==8,'Claim assessments absent/duplicated')
  if 'text' not in cache:document()
  for r in claims:
   need(col(r,'verdict','assessment').lower() in ['qualified','contradicted'],'Supplied research-note overclaim cannot be endorsed')
   visible_decision(col(r,'reasoning','rationale','explanation','correction'),cache['text'])
  return 'Eight rejected/qualified overclaims and their candidate-written explanations are visible in the native report'
 check('S13-claim-decisions-visible',claim_decisions)

 def charts_and_handoff():
  require_sandbox()
  p=SUB/'run.sh';need(p.is_file() and p.stat().st_mode&0o111,'Rebuild entry absent/not executable');need(any(p.suffix=='.py' for p in SUB.rglob('*') if p.is_file()),'Complete editable implementation absent')
  figures=SUB/'figures';need(figures.is_dir(),'No chart handoff');need(len(list(figures.glob('*.svg')))>=2,'No editable vector figures');need(len(list(figures.glob('*data.csv')))>=2,'No chart data')
  for p in figures.glob('*.png'):
   try:
    im=Image.open(p);im.load();need(im.width>=700 and im.height>=200,'Unusable chart size')
   except (OSError,ValueError) as e:raise CandidateFailure(str(e)) from e
  claims=cache.get('evidence') or load_csv('evidence.csv');ids=[col(r,'claim_id','claim','id').upper() for r in claims];need(set(ids)=={'C'+str(i) for i in range(1,9)} and len(ids)==8,'Claim assessments absent/duplicated')
  for r in claims:
   need(col(r,'verdict','assessment').lower() in ['supported','qualified','contradicted'],'Missing claim verdict');need(len(col(r,'reasoning','rationale','explanation','correction'))>100,'Unsubstantiated claim correction')
  # Rebuild from a source copy after removing every declared generated output.
  # The candidate executes with no IP sockets and no verifier credentials.
  before_tables={name:load_csv(name+'.csv') for name in ('timeline','evidence','reconciliation')}
  before_doc=cache.get('text')
  if before_doc is None:
   d=candidate_docx(SUB/'dossier.docx');before_doc='\n'.join([x.text for x in d.paragraphs]+[c.text for t in d.tables for row in t.rows for c in row.cells])
  scratch=Path(tempfile.mkdtemp(prefix='acid-source-rebuild-',dir='/tmp'));scratch.chmod(0o755)
  source_copy=scratch/'source';shutil.copytree(SUB,source_copy)
  for name in ('dossier.docx','dossier.pdf','timeline.csv','evidence.csv','reconciliation.csv'):(source_copy/name).unlink(missing_ok=True)
  shutil.rmtree(source_copy/'figures',ignore_errors=True)
  backup=scratch/'original';shutil.move(SUB,backup);shutil.copytree(source_copy,SUB)
  for base,dirs,files in os.walk(SUB):
   os.chown(base,65534,65534);os.chmod(base,0o755)
   for name in files:
    path=Path(base)/name;need(not path.is_symlink(),'Rebuild source symlink')
    os.chown(path,65534,65534);os.chmod(path,0o755 if path.suffix=='.sh' else 0o644)
  home=scratch/'home';home.mkdir(mode=0o777);home.chmod(0o777)
  clean={k:v for k,v in os.environ.items() if not any(w in k.upper() for w in ('KEY','TOKEN','SECRET','JUDGE_'))}
  clean.update(HOME=str(home),TMPDIR=str(home),PYTHONDONTWRITEBYTECODE='1',MPLBACKEND='Agg')
  try:
   try:
    proc=run_offline(['bash',str(SUB/'run.sh')],cwd='/app',env=clean,preexec_fn=demote_offline,timeout=180)
   except subprocess.TimeoutExpired as e:raise CandidateFailure('Offline source rebuild timed out') from e
   need(proc.returncode==0,'Offline source rebuild failed: '+proc.stderr[-1800:])
   for name in ('dossier.docx','dossier.pdf','timeline.csv','evidence.csv','reconciliation.csv'):
    need((SUB/name).is_file() and (SUB/name).stat().st_size>0,'Clean source rebuild did not recreate '+name)
   for name,previous in before_tables.items():need(load_csv(name+'.csv')==previous,'Clean rebuild changed audited '+name+' content')
   rebuilt=candidate_docx(SUB/'dossier.docx');again='\n'.join([x.text for x in rebuilt.paragraphs]+[c.text for t in rebuilt.tables for row in t.rows for c in row.cells])
   need(norm(again)==norm(before_doc),'Clean rebuild changed delivered native report content')
   proof=candidate_pdf(SUB/'dossier.pdf');need(len(proof)>0 and not proof.is_encrypted,'Rebuilt PDF is unusable');document()
   need(len(list((SUB/'figures').glob('*.svg')))>=2 and len(list((SUB/'figures').glob('*data.csv')))>=2,'Clean source rebuild did not recreate editable figures/data')
  finally:
   shutil.rmtree(SUB,ignore_errors=True);shutil.move(backup,SUB)
  return 'Executable complete source recreated all documents, three audited companions and editable figures after removal; no IP sockets, UID65534, no verifier credentials'
 if allow_rebuild:
  if any(c['outcome']!='passed' for c in checks) or errors:checks.append({'id':'S12','outcome':'failed','message':'Candidate artifact/scientific prerequisites failed; executable replay not attempted'})
  else:check('S12',charts_and_handoff)
 else:checks.append({'id':'S12','outcome':'skipped','message':'Local diagnostic omitted Linux offline rebuild; not an acceptance pass'})
 return dict(checks=checks,errors=errors)
