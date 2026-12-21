"""Independent corpus and artifact checks; no candidate module is imported.
Automated acceptance uses deterministic source, artifact and rebuild checks.
"""
from pathlib import Path
import csv,hashlib,json,math,os,re,shutil,subprocess,tempfile,traceback,zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime
from difflib import SequenceMatcher
import fitz
from docx import Document
from scientific_contracts import bounded_submission, run_offline, visible_decision, require_sandbox, clean_environment
from verifier_runtime import CandidateFailure as SandboxFailure
from offline_sandbox import restrict_network

SUB=Path('/app/submission');MAT=Path('/app/materials');HERE=Path(__file__).resolve().parent
class Invalid(Exception):pass

def need(ok,msg):
 if not ok:raise Invalid(msg)

def check_image_relationships(payload):
 try:relationships=ET.fromstring(payload)
 except ET.ParseError as e:raise Invalid('Malformed DOCX relationships XML: '+str(e)) from e
 for rel in relationships:
  need(not (rel.attrib.get('Type','').endswith('/image') and rel.attrib.get('TargetMode','').lower()=='external'),'Externally linked image is not self-contained')

def norm(s):return re.sub(r'[^a-z0-9]','',str(s).lower())
def text(d):return '\n'.join([p.text for p in d.paragraphs]+[c.text for t in d.tables for r in t.rows for c in r.cells])
def allstr(x):return json.dumps(x,ensure_ascii=False).lower()
def cites(x):return x.get('citations',x.get('evidence',[]))
def refs(x):return {r['source_id'] for r in cites(x) if isinstance(r,dict) and 'source_id' in r}
def numeric(v):return isinstance(v,(float,int)) and not isinstance(v,bool) and math.isfinite(v)
from numeric_display import contains_number as contained_num

def load():
 try:
  x=json.loads((SUB/'evidence.json').read_text());need(isinstance(x,dict),'Evidence companion must be an object');return x
 except (OSError,ValueError,UnicodeError) as e:raise Invalid('Missing/malformed evidence.json: '+str(e)) from e

def walkrefs(data):
 for key in ('events','comparisons','issues','series'):
  for row in data.get(key,[]):yield key,row
 if isinstance(data.get('finance'),dict):yield 'finance',data['finance']

def evaluate(output_dir, *, submission=None, materials=None, allow_rebuild=True):
 global SUB
 SUB=Path(submission) if submission is not None else Path('/app/submission')
 global MAT
 MAT=Path(materials) if materials is not None else Path('/app/materials')
 checks=[];errors=[];cache={}

 try:
  bounded_submission(SUB)
  if any(not (SUB/name).is_file() or (SUB/name).stat().st_size==0 for name in ['report.docx', 'report.pdf', 'evidence.json', 'run.sh']):raise SandboxFailure('Required handoff artifacts are missing or empty')
 except SandboxFailure as exc:return {'checks':[{'id':i,'outcome':'failed','message':str(exc)} for i in ['S01-artifact-contract', 'S02-original-integrity', 'S03-citation-localization', 'S04-timeline-date-accounting', 'S05-event-stage-accounting', 'S06-original-rule-evidence', 'S07-amended-rule-evidence', 'S08-tax-schedule', 'S09-lump-sum-transition', 'S10-court-scope', 'S11-early-series-values', 'S12-trustees-finance', 'S13-visible-docx-contract', 'S14-rendered-report-agreement', 'S16-issue-findings-visible', 'S15-offline-source-rebuild']],'errors':[]}
 def check(ident,fn):
  try:
   msg=fn();checks.append(dict(id=ident,outcome='passed',message=msg or 'Independent requirement satisfied',hard_gate=True))
  except (Invalid,SandboxFailure,AssertionError,KeyError,TypeError,ValueError,IndexError,UnicodeError) as e:checks.append(dict(id=ident,outcome='failed',message=str(e),hard_gate=True))
  except Exception:errors.append(dict(error=ident+': '+traceback.format_exc()[-6500:]))
 def data():
  if 'data' not in cache:cache['data']=load()
  return cache['data']
 def cat():return json.loads((HERE/'trusted/source_catalogue.json').read_text())['sources']
 def doc():
  if 'doc' not in cache:
   try:cache['doc']=Document(SUB/'report.docx')
   except Exception as e:raise Invalid('Missing/malformed editable DOCX: '+str(e)) from e
  return cache['doc']
 def inventory():
  need(SUB.is_dir() and not SUB.is_symlink(),'No self-contained submission directory')
  for p in SUB.rglob('*'):
   need(not p.is_symlink(),'Submission symlink is not a portable handoff')
   if p.is_file():need(p.stat().st_size<=100*1024*1024,'Unreasonably large submitted file')
  for name in ('report.docx','report.pdf','evidence.json','run.sh'):
   p=SUB/name;need(p.is_file() and p.stat().st_size>0,'Missing/empty '+name)
  need(os.access(SUB/'run.sh',os.X_OK),'run.sh must be executable')
  need(any(p.suffix in ('.py','.sh','.js','.tex') and p.name!='run.sh' for p in SUB.rglob('*') if p.is_file()),'No complete editable source handoff')
  need(len(doc().tables)>=3,'Timeline, comparison and evidence/data must be native editable tables')
  return 'DOCX/PDF/ledger/source entry and native tables present'
 check('S01-artifact-contract',inventory)
 def source_hashes():
  declared={x.get('source_id'):x for x in data().get('sources',[]) if isinstance(x,dict)}
  need(len(declared)==8,'Record all eight source identities and actual hashes')
  for x in cat():
   actual=hashlib.sha256((MAT/x['filename']).read_bytes()).hexdigest()
   if actual!=x['sha256']:raise RuntimeError('Verifier original was altered or incorrectly baked: '+x['source_id'])
   need(x['source_id'] in declared and declared[x['source_id']].get('sha256')==actual,'Missing or fabricated source hash '+x['source_id'])
  return 'Eight originals match trusted catalogue and candidate source ledger'
 check('S02-original-integrity',source_hashes)
 def anchors():
  catalogue={x['source_id']:x for x in cat()};opened={};used=set();count=0
  for kind,row in walkrefs(data()):
   need(isinstance(row,dict),'Malformed '+kind+' record');cs=cites(row);need(isinstance(cs,list) and cs,'Uncited '+kind+' record')
   for c in cs:
    need(isinstance(c,dict),'Malformed citation');s=c.get('source_id');p=c.get('pdf_page');a=c.get('anchor')
    need(s in catalogue,'Unknown source ID');need(type(p) is int and p>0,'Physical page must be positive integer')
    need(isinstance(a,str) and 15<=len(a)<=450,'Provide bounded recoverable source anchor')
    if s not in opened:opened[s]=fitz.open(MAT/catalogue[s]['filename'])
    d=opened[s];need(p<=len(d),'Citation page beyond original');page=norm(d[p-1].get_text());q=norm(a)
    if q not in page:
     # Hyphenation/ligature extraction differences are tolerated without allowing a wrong page.
     ratio=max((SequenceMatcher(None,q,page[i:i+len(q)]).ratio() for i in range(0,max(1,len(page)-len(q)+1),max(1,len(q)//12))),default=0)
     need(ratio>=.90,'Anchor is not recoverable at cited page: '+s+' p'+str(p))
    used.add(s);count+=1
  need(used==set(catalogue),'All eight source types must support an actual conclusion')
  return f'{count} localized source anchors checked against frozen PDFs'
 check('S03-citation-localization',anchors)
 def events():
  e=data().get('events');need(isinstance(e,list) and 12<=len(e)<=30,'Provide a bounded substantive chronology')
  dates=[x.get('date') for x in e];need(all(isinstance(x,str) and re.fullmatch(r'\d{4}-\d{2}(?:-\d{2})?',x) for x in dates),'Chronology dates must retain explicit precision')
  need([d if len(d)==10 else d+'-01' for d in dates]==sorted(d if len(d)==10 else d+'-01' for d in dates),'Chronology must be sorted at supported precision')
  expected=['1934-06-08','1934-06-29','1935-01-17','1935-04-19','1935-06-19','1935-08-14','1936-11-24','1937-01-01','1937-01','1937-03-11','1937-05-24','1939-04-25','1939-07-01','1939-08-10','1940-01-01','1940-01-31']
  need(set(expected)<=set(dates),'A required formation, legal or operational milestone is absent/misdated')
  for row in e:
   precision=row.get('precision');need(precision in ('day','month'),'Date precision missing')
   need((precision=='day')==(len(row['date'])==10),'Date precision disagrees with the provided date')
   need(isinstance(row.get('claim'),str) and len(row['claim'])>=35,'Timeline row lacks a substantive claim')
  return 'All required event dates and genuine month-only precision represented'
 check('S04-timeline-date-accounting',events)
 def phases():
  e=data().get('events',[])
  def row(date):
   x=[x for x in e if x.get('date')==date];need(x,'Missing event '+date);return allstr(x)
  for date,pat in [('1934-06-08',r'proposal|recommend|intent'),('1935-04-19',r'passage|chamber|house'),('1935-08-14',r'enact|signature|signed'),('1936-11-24',r'administr|registr|application'),('1937-01-01',r'contribut|tax|wage'),('1937-01',r'application'),('1937-03-11',r'payment|paid'),('1937-05-24',r'judg|court|decision'),('1939-04-25',r'transmi|propos'),('1939-07-01',r'effective|took effect'),('1939-08-10',r'enact|law|approv'),('1940-01-01',r'entitl|payable|effective|took effect'),('1940-01-31',r'payment|cheque|check')]:
   need(re.search(pat,row(date)),'Historical stage confused at '+date)
  return 'Legislation, administration, entitlement and payment phases distinguished'
 check('S05-event-stage-accounting',phases)
 def original():
  rows=data().get('comparisons',[]);s=allstr(rows)
  need(len(rows)>=5,'Insufficient institutional comparison')
  for pat in (r'1942',r'2,?000',r'five|\b5\b',r'65|sixty.five',r'cumulative|lifetime.*wage|total.*wage',r'title\s*(?:i|1)\b',r'title\s*(?:ii|2)\b'):
   need(re.search(pat,s),'Missing original institutional requirement '+pat)
  need(any('1935-act' in refs(r) and any(c.get('pdf_page') in (4,6) for c in cites(r)) for r in rows),'Original design must be grounded in statute, not retrospective keywords only')
  return 'Original deferred monthly design, qualification and programme separation recovered'
 check('S06-original-rule-evidence',original)
 def amended():
  rows=data().get('comparisons',[]);s=allstr(rows)
  for pat in (r'1940',r'average monthly|monthly average',r'quarter|\bqc\b|\bqcs\b',r'six|\b6\b',r'forty|\b40\b',r'\b50\b',r'half|1\s*/\s*2|0\.5|50\s*(?:percent|%)',r'three.quarters|3\s*/\s*4|0\.75|75\s*(?:percent|%)'):
   need(re.search(pat,s),'Amended design missing '+pat)
  need(any('1939-amendments' in refs(r) and any(c.get('pdf_page')==17 for c in cites(r)) for r in rows),'Insured-status and benefit-base evidence must cite the enacted rule')
  return 'Amended insured-status, benefit base and conditional family benefits covered'
 check('S07-amended-rule-evidence',amended)
 def taxes():
  rows=data().get('comparisons',[]);s=allstr(rows)
  for pat in (r'1\.5|one.and.a.half|1\s*1\s*/\s*2|3\s*/\s*2',r'1\s*percent|one.percent|1\s*%',r'1937',r'1940',r'1942',r'3,?000',r'employee',r'employer'):
   need(re.search(pat,s),'Tax schedule comparison missing '+pat)
  need(any({'1935-act','1939-amendments'}<=refs(r) for r in rows),'Tax before/after needs direct citations from both laws')
  return 'Scheduled and amended rates separated, per side and wage base identified'
 check('S08-tax-schedule',taxes)
 def transition():
  s=allstr(data().get('comparisons',[]))+allstr(data().get('issues',[]))
  need(re.search(r'204',s) and re.search(r'902',s),'Identify original lump-sum route and transitional provision')
  for pat in (r'enactment',r'estate',r'1939|1940',r'not.*all|different|residual'):
   need(re.search(pat,s),'Lump-sum transition missing '+pat)
  need(any(c.get('source_id')=='1939-amendments' and c.get('pdf_page')==41 for _,r in walkrefs(data()) for c in cites(r)),'Transitional clause not evidenced at its original page')
  return 'Old section 204 cutoff and continuing distinct death lump sums distinguished'
 check('S09-lump-sum-transition',transition)
 def courts():
  rows=data().get('comparisons',[]);s=allstr(rows)
  for pat in (r'helvering',r'steward',r'title\s*(?:ix|9)\b',r'title\s*(?:ii|2)\b',r'viii|title\s*8\b',r'credit|unemployment'):
   need(re.search(pat,s),'Court scope missing '+pat)
  need(any({'helvering-davis','steward-machine'}<=refs(r) for r in rows),'Both original judgments must support comparative court analysis')
  return 'Judgments assigned to different statutory mechanisms'
 check('S10-court-scope',courts)
 def series():
  rr=data().get('series',[]);need(len(rr)==4,'Early series requires the four original years, without SSI rows')
  expected={1937:(53236,1278000),1938:(213670,10478000),1939:(174839,13896000),1940:(222488,35000000)}
  for r in rr:
   y=r.get('year');need(y in expected,'Wrong early programme year');b,d=expected[y]
   need(numeric(r.get('beneficiaries')) and r['beneficiaries']==b and numeric(r.get('benefit_dollars')) and r['benefit_dollars']==d,'Wrong programme count/dollars or extracted SSI column at '+str(y))
   for k in ('payment_type','period','accounting'):need(isinstance(r.get(k),str) and r[k].strip(),'Missing series definition '+k)
   need('ssa-history-2005' in refs(r),'Programme series missing source evidence')
  need(len({r['year'] for r in rr})==4,'Duplicate early series years')
  return 'Four source-year counts and benefit dollars independently certified'
 check('S11-early-series-values',series)
 def finance():
  f=data().get('finance',{});need(f.get('period_start')=='1940-01-01' and f.get('period_end')=='1940-06-30','Trustees 1940 period must follow its footnote')
  u=str(f.get('units','')).lower()
  need(any(x in u for x in ('usd','dollar','$')),'Financial currency must be explicit USD')
  if re.search(r'million|\bmn\b|\busd\s*m\b|\bm\s*usd\b',u):scale=1
  elif re.search(r'thousand|\busd\s*k\b',u):scale=.001
  else:scale=.000001
  for k,n in [('benefit_payments',9.9),('administration',12.3),('total_disbursements',22.2)]:need(numeric(f.get(k)) and abs(f[k]*scale-n)<.00001,'Wrong trustees amount '+k)
  need(re.search(r'cash',str(f.get('benefit_accounting','')),re.I) and re.search(r'treasury',str(f.get('benefit_accounting','')),re.I),'Accounting footnote omitted')
  need('trustees-1947' in refs(f),'Financial evidence missing original report')
  need(len(str(f.get('comparability','')))>=20,'State the comparability decision, including unresolved basis')
  return 'Period, units, benefits versus administration and cash basis correct'
 check('S12-trustees-finance',finance)
 def actual_doc():
  d=doc();s=text(d);need(len(s)>13000,'Visible DOCX lacks substantive briefing')
  tabletext='\n'.join(c.text for t in d.tables for r in t.rows for c in r.cells)
  for x in data().get('events',[]):need(x['date'] in tabletext,'Event appears only in sidecar, not native timeline: '+x['date'])
  for r in data().get('series',[]):
   for k in ('year','beneficiaries','benefit_dollars'):need(contained_num(tabletext,r[k]),'Native data table disagrees with sidecar '+k)
  # Report and JSON may use different explicit monetary scales. Require a
  # single native table with the equivalent complete bridge, not raw-value equality.
  financial_ok=False
  for tab in d.tables:
   ts=' '.join(c.text for row in tab.rows for c in row.cells)
   for divisor,unit_pattern in [(1e6,r'million|\bmn\b'),(1e3,r'thousand'),(1,r'usd|dollar|\$')]:
    if re.search(unit_pattern,s,re.I) and all(contained_num(ts,v/divisor) for v in (9900000,12300000,22200000)):
     financial_ok=True
  need(financial_ok,'Native financial table does not show an explicitly scaled equivalent benefit/administration/total bridge')
  need(len(d.inline_shapes)>=1,'Embedded chart is missing')
  with zipfile.ZipFile(SUB/'report.docx') as z:
   need(any(n.startswith('word/media/') for n in z.namelist()),'No embedded chart resource')
   for name in z.namelist():
    if name.endswith('.rels'):
     check_image_relationships(z.read(name))
  need(all(x['source_id'] in s for x in cat()),'DOCX must visibly identify all corpus sources')
  return 'Findings, native tables, chart resources and source IDs are in the editable report'
 check('S13-visible-docx-contract',actual_doc)
 def pdf_matches():
  try:p=fitz.open(SUB/'report.pdf')
  except Exception as e:raise Invalid('Malformed PDF '+str(e)) from e
  need(7<=len(p)<=15,'Unusable report length (target roughly 8–12 pages)');pdf=' '.join(x.get_text() for x in p);ds=text(doc())
  # Content agreement rather than exact font, pagination or wording from gold.
  aw=Counter(re.findall(r'[a-z0-9]{3,}',ds.lower()));bw=Counter(re.findall(r'[a-z0-9]{3,}',pdf.lower()));recall=sum((aw&bw).values())/max(1,sum(aw.values()))
  need(recall>=.94,'Print PDF does not contain the submitted editable report')
  for page in p:
   page.get_pixmap(matrix=fitz.Matrix(.3,.3))
   for b in page.get_text('dict')['blocks']:
    for ln in b.get('lines',[]):
     for sp in ln.get('spans',[]):
      if not sp['text'].strip():continue
      x0,y0,x1,y1=sp['bbox'];need(x0>=-2 and y0>=-2 and x1<=page.rect.width+2 and y1<=page.rect.height+2,'Printed text is outside page bounds')
  return f'{len(p)} pages rendered; native-text agreement {recall:.3f}'
 check('S14-rendered-report-agreement',pdf_matches)

 def visible_issue_findings():
  rows=data().get('issues',[]);need({r.get('id') for r in rows}=={'I01','I02','I03','I04','I05','I06'} and len(rows)==6,'Six distinct source-critical decisions required')
  for row in rows:
   visible_decision(row.get('finding',''),text(doc()))
   visible_decision(row.get('resolution',''),text(doc()))
  return 'Six substantive candidate findings and resolutions are actually in the native report'
 check('S16-issue-findings-visible',visible_issue_findings)

 def rebuild():
  require_sandbox()
  need((SUB/'run.sh').exists(),'No rebuild entry')
  saved=Path(tempfile.mkdtemp(prefix='ssa-source-',dir='/tmp'));candidate=saved/'candidate';shutil.copytree(SUB,candidate)
  for p in (candidate/'report.docx',candidate/'report.pdf',candidate/'evidence.json',candidate/'comparison_chart.png'):p.unlink(missing_ok=True)
  for root,dirs,files in os.walk(candidate):
   os.chown(root,65534,65534);os.chmod(root,0o755)
   for n in files:
    p=Path(root)/n;need(not p.is_symlink(),'Source symlink');os.chown(p,65534,65534);os.chmod(p,0o755 if p.suffix=='.sh' else 0o644)
  # Rebuild uses the advertised /app/submission working path, never imports candidate code.
  backup=saved/'original';shutil.move(SUB,backup);shutil.copytree(candidate,SUB)
  for root,dirs,files in os.walk(SUB):
   os.chown(root,65534,65534);os.chmod(root,0o755)
   for n in files:os.chown(Path(root)/n,65534,65534)
  home=Path('/tmp/ssa-candidate-home');home.mkdir(mode=0o777,exist_ok=True);home.chmod(0o777)
  def demote():
   restrict_network();os.setgroups([]);os.setgid(65534);os.setuid(65534)
  try:
   p=run_offline(['bash','/app/submission/run.sh'],cwd='/app',env={**{k:v for k,v in os.environ.items() if not any(w in k.upper() for w in ('KEY','TOKEN','SECRET','JUDGE_'))},'HOME':str(home),'TMPDIR':str(home),'PYTHONDONTWRITEBYTECODE':'1'},preexec_fn=demote,timeout=150)
   need(p.returncode==0,'Offline source rebuild failed: '+p.stderr[-1800:])
   for n in ('report.docx','report.pdf','evidence.json'):need((SUB/n).is_file() and (SUB/n).stat().st_size>0,'Rebuild did not recreate '+n)
   again=load();need(again.get('series')==data().get('series') and again.get('finance')==data().get('finance'),'Rebuild changed the audited numerical ledger')
   rdoc=Document(SUB/'report.docx');need(norm(text(rdoc))==norm(text(doc())),'Rebuilt report differs from delivered editable content');pdf_matches()
  finally:
   shutil.rmtree(SUB,ignore_errors=True);shutil.move(backup,SUB)
  return 'Unprivileged offline clean rebuild regenerated matching documents and ledger'
 if allow_rebuild:
  if any(c['outcome']!='passed' for c in checks) or errors:checks.append({'id':'S15-offline-source-rebuild','outcome':'failed','message':'Candidate artifact/scientific prerequisites failed; executable replay not attempted'})
  else:check('S15-offline-source-rebuild',rebuild)
 else:checks.append({'id':'S15-offline-source-rebuild','outcome':'skipped','message':'Local diagnostic omitted Linux offline rebuild; not an acceptance pass'})
 return dict(checks=checks,errors=errors)
