"""Independent artifact checks; parses candidate files without importing their code."""
import csv,hashlib,json,os,re,shutil,subprocess,tempfile,traceback
from collections import Counter
from pathlib import Path
import fitz
from verifier_runtime import CandidateFailure
def run_candidate(argv,timeout=30,cwd=None,env=None):
 require_sandbox()
 r=run_offline(argv,timeout=timeout,cwd=cwd,env=clean_environment(env or os.environ),preexec_fn=demote_offline)
 if r.returncode:raise CandidateFailure('Candidate execution failed: '+r.stderr[-2000:])
 return r
from scientific_contracts import bounded_submission, run_offline, visible_decision, require_sandbox, clean_environment
from verifier_runtime import CandidateFailure as SandboxFailure
from offline_sandbox import demote_offline

TASK='did2s-editable-methods-reconstruction'
APP=Path('/app');SUB=APP/'submission';TRUSTED=Path(__file__).resolve().parent/'trusted'
DID=TASK.startswith('did2s')
FIELDS='unit_id unit_type source_page source_location latex_location proof_page notes'.split()

def require(x,m):
 if not x:raise CandidateFailure(m)
def read(path):
 try:return path.read_text(encoding='utf-8')
 except (OSError,UnicodeError) as e:raise CandidateFailure('Unreadable native text '+str(path)+': '+str(e)) from e
def load(path):
 try:
  d=fitz.open(path);require(not d.is_encrypted and 1<=len(d)<=1000,'Invalid PDF page count or encryption');return d
 except (RuntimeError,ValueError,OSError) as e:raise CandidateFailure('Missing/malformed PDF: '+str(e)) from e
def words(s):
 s=re.sub(r'([A-Za-z])-\s*\n\s*([a-z])',r'\1\2',s)
 for a,b in [('ﬁ','fi'),('ﬂ','fl'),('ﬀ','ff'),('ﬃ','ffi'),('ﬄ','ffl')]:s=s.replace(a,b)
 return re.findall(r'[a-z]{3,}',s.lower())
def phrases(s):
 w=words(s);return Counter(zip(w,w[1:],w[2:]))
def text(d):return '\n'.join(p.get_text() for p in d)
def source_tex():
 files=[p for p in SUB.rglob('*.tex') if 'inconsolata' not in str(p) and p.name!='technical_note.tex']
 require(files,'No native LaTeX source');require(sum(p.stat().st_size for p in files)<2000000,'Unreasonable native source size')
 raw='\n'.join(read(p) for p in files)
 return raw,re.sub(r'(?<!\\)%[^\n]*','',raw)
def expand(tex):
 # Accept standard display/size encodings and explicit limits; these are not content.
 tex=re.sub(r'\\(?:limits|nolimits|left|right|bigl|bigr|Bigl|Bigr|displaystyle|textstyle)\b','',tex)
 tex=tex.replace('\\dfrac','\\frac').replace('\\tfrac','\\frac').replace('\\widehat','\\hat').replace('\\widetilde','\\tilde')
 return re.sub(r'\s+','',tex)
def range_pages(s,max_page):
 require(bool(re.fullmatch(r'\d+(?:\s*[-–,;]\s*\d+)*',s.strip())),'Malformed physical-page reference '+s)
 out=set()
 for g in re.split('[,;]',s):
  n=[int(x) for x in re.findall(r'\d+',g)]
  require(n and all(1<=x<=max_page for x in n),'Physical page out of range')
  if len(n)==2:require(n[0]<=n[1],'Reversed page range');out.update(range(n[0],n[1]+1))
  else:out.update(n)
 return out

def mapped_location(loc):
 require(isinstance(loc,str) and len(loc)<=1000,'Unbounded correspondence locator')
 head,*annotations=loc.split(';');head=head.strip();labels=[]
 m=re.fullmatch(r'([^:;]+\.tex)\s*:\s*(\d+)(?:\s*[-–]\s*(\d+))?(?:\s*\(\s*label\s*[:=]?\s*([^;)]+)\s*\))?',head,re.I)
 if m:
  p=SUB/m[1].strip();require(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(SUB.resolve()),'Inaccessible mapped source file')
  raw=read(p);lines=raw.splitlines();require(1<=int(m[2])<=int(m[3] or m[2])<=len(lines),'Invalid mapped line range')
  if m[4]:labels.append(m[4].strip())
 else:
  raw,_=source_tex();labels.append(re.sub(r'^label\s*[:=]?\s*','',head,flags=re.I).strip())
 for annotation in annotations:
  tag=re.fullmatch(r'\s*label\s*[:=]?\s*(\S+)\s*',annotation,re.I)
  if tag:labels.append(tag[1])
 for label in labels:require(bool(label) and re.search(r'\\label\s*\{'+re.escape(label)+r'\}',raw) is not None,'Missing mapped native label '+label)


def evaluate(output_dir, *, submission=None, materials=None, allow_rebuild=True):
 global SUB
 SUB=Path(submission) if submission is not None else Path('/app/submission')
 material_root=Path(materials) if materials is not None else Path('/app/materials')
 output_dir=Path(output_dir);output_dir.mkdir(parents=True,exist_ok=True)
 checks=[];errors=[];cache={}

 try:
  bounded_submission(SUB)
  if any(not (SUB/name).is_file() or (SUB/name).stat().st_size==0 for name in ['reconstruction.tex', 'reconstruction.pdf', 'run.sh', 'correspondence.csv', 'handoff.md', 'technical_note.tex', 'technical_note.pdf', 'diagnostics.py', 'diagnostics_results.json']):raise SandboxFailure('Required handoff artifacts are missing or empty')
 except SandboxFailure as exc:return {'checks':[{'id':i,'outcome':'failed','message':str(exc)} for i in ['P01-artifact-contract', 'P02-source-content-coverage', 'P03-native-math-and-no-flattening', 'P04-object-completeness', 'P05-task-specific-identities', 'P06-reference-and-scope', 'P07-correspondence-locations', 'P08-render-and-page-bounds', 'P09-provenance-and-command', 'P10-independent-native-compilation', 'P11-offline-clean-rebuild', 'P12-offline-stale-rebuild']],'errors':[]}
 def check(k,fn):
  try:m=fn();checks.append(dict(id=k,outcome='passed',message=m or 'Verified'))
  except (CandidateFailure,SandboxFailure,AssertionError,KeyError,TypeError,ValueError,IndexError,UnicodeError) as e:checks.append(dict(id=k,outcome='failed',message=str(e)[-2500:]))
  except Exception:errors.append(dict(error=k+': '+traceback.format_exc()[-5000:]))
 source=TRUSTED/'source.pdf';digest=(TRUSTED/'source.sha256').read_text().strip()
 if hashlib.sha256(source.read_bytes()).hexdigest()!=digest:return {'checks':[],'errors':[{'error':'Trusted source hash mismatch'}]}
 def inventory():
  require(SUB.is_dir(),'Missing submission project')
  for p in [SUB,*SUB.rglob('*')]:require(not p.is_symlink(),'Symlink cannot be a self-contained project')
  for n in ['reconstruction.tex','reconstruction.pdf','run.sh','correspondence.csv','handoff.md','technical_note.tex','technical_note.pdf','diagnostics.py','diagnostics_results.json']:require((SUB/n).is_file() and (SUB/n).stat().st_size>0,'Missing '+n)
  require(os.access(SUB/'run.sh',os.X_OK),'run.sh is not executable');require(sum(p.stat().st_size for p in SUB.rglob('*') if p.is_file())<40000000,'Unreasonably large project')
  try:cache['delivered_diagnostic']=json.loads((SUB/'diagnostics_results.json').read_text())
  except (OSError,UnicodeError,ValueError) as e:raise CandidateFailure('Malformed delivered diagnostic JSON: '+str(e)) from e
  d=load(SUB/'reconstruction.pdf');cache['delivered_pages']=len(d);cache['delivered_text']=text(d);d.close();return 'Complete bounded non-symlink editable project'
 check('P01-artifact-contract',inventory)
 def prose():
  a=load(source);b=load(SUB/'reconstruction.pdf');aa=phrases(text(a));bb=phrases(text(b));recall=sum((aa&bb).values())/max(1,sum(aa.values()));extras=sum((bb-aa).values())/max(1,sum(bb.values()));a.close();b.close()
  require(recall>=.94,'Missing/changed source prose, trigram recall='+str(round(recall,4)));require(extras<.12,'Outside-scope/substitute prose, extras='+str(round(extras,4)));return f'Source prose recall={recall:.4f}; extras={extras:.4f}'
 check('P02-source-content-coverage',prose)
 def native():
  raw,tex=source_tex();require('\\documentclass' in tex and '\\begin{document}' in tex,'Missing editable master document')
  for p in SUB.rglob('*'):
   if p.suffix in ('.tex','.sty') and p.is_file() and p.stat().st_size<200000:
    z=re.sub(r'(?<!\\)%[^\n]*','',read(p));require(not re.search(r'\\(?:includepdf|pdfximage|pdfrefximage)\b',z),'Imported source pages or flattened formulae')
  require(not re.search(r'\\(?:input|include|includegraphics)(?:\[[^\]]*\])?\s*\{(?:/|\.\./|[^}]*://)',tex),'External manuscript dependency')
  require(len(re.findall(r'\\(?:frac|sum|psi|tau|gamma|eta|theta|hat|tilde|check|sigma|sqrt|mu)\b',tex))>60,'Insufficient native editable mathematics')
  if not DID:require(not re.search(r'\\includegraphics\b',tex),'Mathematical chapter must be native, without graphical replacements')
  return 'Native editable mathematical manuscript, no embedded source pages'
 check('P03-native-math-and-no-flattening',native)
 def objects():
  raw,tex=source_tex();d=load(SUB/'reconstruction.pdf');s=' '.join(words(text(d)));d.close()
  if DID:
   require(len(re.findall(r'\\begin\{(?:tabular\*?|tabularx|longtable)\}',tex))>=2,'Both comparison tables must be native')
   require(len(re.findall(r'\\footnote\b|\\footnotetext\b',tex))>=6,'Footnotes not native or incomplete')
   require(len(re.findall(r'\\begin\{(?:verbatim|Verbatim|alltt|lstlisting|Shaded|Sinput|Soutput)',tex))>=6 or tex.count('\\texttt')>20,'Code/output not editable')
   for k in ['frisch','negative weighting','gardner','conclusion']:
    require(k in s,'Missing article object '+k)
  else:
   require(len(re.findall(r'\\begin\{(?:enumerate|itemize|algorithmic|algorithm)',tex))>=4,'Algorithm structure must be editable')
   for j in range(1,5):require('algorithm '+['one','two','three','four'][j-1] in s or bool(re.search(r'algorithm\s*'+str(j),cache.get('delivered_text',''),re.I)),'Missing Algorithm '+str(j))
   for j in range(1,8):require(bool(re.search(r'remark\s*'+str(j),cache.get('delivered_text',''),re.I)),'Missing Remark '+str(j))
   require(tex.count('\\begin{theorem}')>=2 or len(re.findall(r'Theorem\s*[12]',tex))>=2,'Both native theorem units required')
  return 'All mandatory native object families represented'
 check('P04-object-completeness',objects)
 def precise():
  raw,tex=source_tex();compact=expand(tex)
  if DID:
   for tok in ['Gardner','Borusyak','Callaway','Roth','Sun','TWFE','didimputation','staggered','sunab']:require(tok.lower() in tex.lower(),'Missing estimator/package identity '+tok)
   # Published static estimate & SE must remain attached to the native table.
   for tok in ['2.230','0.0214']:
    require(tok in tex,'Published Table1 numeric content absent '+tok)
   require('\\gamma' in tex and 'G_\\theta' in compact and 'G_\\gamma' in compact,'Missing first-stage variance adjustment notation')
  else:
   for tok in ['PLR','PLIV','IRM','IIVM','partialling','IV-type','ATE','ATTE','LATE']:require(tok in tex,'Missing model/score label '+tok)
   require(compact.count('\\psi_a')>=9 and compact.count('\\psi_b')>=8,'Seven paired native score representations absent')
   require('\\xi' in tex and '\\sigma' in tex and '\\sqrt' in tex and '\\Phi' in tex,'Missing bootstrap or interval mathematics')
   require(bool(re.search(r'\\(?:tag\s*\{12\}|setcounter\s*\{equation\}\s*\{11\})',tex)) or '(12)' in cache.get('delivered_text',''),'Printed Equation12 numbering absent')
  return 'Published identities, native components and printed numeric/numbering anchors retained'
 def diagnostic_one():
  from diagnostic_checks import validate
  precise()
  return validate(1,'did' if DID else 'dml',TRUSTED,cache.get('delivered_diagnostic',{}))
 check('P05-task-specific-identities',diagnostic_one)
 def scopes():
  s=cache.get('delivered_text','');require('??' not in s,'Unresolved reference or citation in compiled PDF')
  if DID:
   require('References' in s or 'Bibliography' in s,'Article reference list missing');require('Kyle Butts' in s and 'John Gardner' in s,'Authors missing')
  else:
   require('Implementation details' not in s and 'Suppressed code output' not in s,'Out-of-scope material added')
   require('Romano' in s and 'Wolf' in s,'Final section endpoint or citations missing')
  return 'Resolved references and correct natural chapter/article scope'
 check('P06-reference-and-scope',scopes)
 def mapping():
  require((SUB/'correspondence.csv').is_file(),'Missing correspondence CSV');require(cache.get('delivered_pages'),'No readable proof for correspondence')
  try:
   with (SUB/'correspondence.csv').open(newline='',encoding='utf-8-sig') as f:r=csv.DictReader(f);require(set(FIELDS)<=set(r.fieldnames or []),'Correspondence schema');rows=list(r)
  except (OSError,UnicodeError,csv.Error) as e:raise CandidateFailure('Malformed correspondence: '+str(e)) from e
  require(len(rows)>=(27 if DID else 37),'Correspondence omits required native units');require(len({r['unit_id'] for r in rows})==len(rows),'Duplicate mapping identifiers')
  n=12 if DID else 6;seen=set();types=[]
  for row in rows:
   require(all(row[k].strip() for k in FIELDS if k!='notes'),'Empty correspondence location');seen.update(range_pages(row['source_page'],n));range_pages(row['proof_page'],cache['delivered_pages']);types.append(row['unit_type'].lower())
   mapped_location(row['latex_location'].strip())
  required=['figure','table','footnote','heading'] if DID else ['algorithm','algorithm_step','model_score','theorem','remark','heading']
  require(all(any(k in ty for ty in types) for k in required),'Missing object classes in map');return f'{len(rows)} native units mapped with valid source/proof pages and source locations'
 check('P07-correspondence-locations',mapping)
 def bounds():
  d=load(SUB/'reconstruction.pdf');bad=[]
  for i,p in enumerate(d,1):
   require(abs(p.rect.width-595.276)<4 and abs(p.rect.height-841.89)<4,'Expected A4 portrait page')
   p.get_pixmap(matrix=fitz.Matrix(.4,.4))
   for b in p.get_text('dict')['blocks']:
    for l in b.get('lines',[]):
     for span in l.get('spans',[]):
      r=fitz.Rect(span['bbox'])
      if span['text'].strip() and (r.x0<-2 or r.y0<-2 or r.x1>p.rect.width+2 or r.y1>p.rect.height+2):bad.append(i)
  require(not bad,'Out-of-page native text '+str(sorted(set(bad))));d.close();return 'Every A4 proof page rendered without out-of-page native text'
 check('P08-render-and-page-bounds',bounds)
 def handoff():
  h=read(SUB/'handoff.md');require(len(h)>250,'Incomplete source/build handoff');require(digest in h,'Original source SHA256 not recorded');require('run.sh' in h and re.search('latex|texlive|tex live',h,re.I),'Build/toolchain not documented');return 'Concrete source hash and offline command recorded'
 def diagnostic_two():
  require_sandbox()
  from diagnostic_checks import validate
  handoff()
  validate(2,'did' if DID else 'dml',TRUSTED,cache.get('delivered_diagnostic',{}))
  require((SUB/'diagnostics.py').is_file(),'Missing executable diagnostic implementation')
  temp=Path(tempfile.mkdtemp(prefix='diagnostic-exec-',dir='/tmp'));temp.chmod(0o777)
  for p in [SUB,*SUB.rglob('*')]:os.chown(p,65534,65534);p.chmod(0o755 if p.is_dir() or p.suffix=='.sh' else 0o644)
  (SUB/'diagnostics_results.json').unlink(missing_ok=True)
  run_candidate(['python3',str(SUB/'diagnostics.py')],timeout=60,cwd=str(SUB),env={**os.environ,'HOME':str(temp),'TMPDIR':str(temp)})
  return validate(2,'did' if DID else 'dml',TRUSTED)
 if allow_rebuild:
  if any(c['outcome']!='passed' for c in checks) or errors:checks.append({'id':'P09-provenance-and-command','outcome':'failed','message':'Candidate artifact/scientific prerequisites failed; executable replay not attempted'})
  else:check('P09-provenance-and-command',diagnostic_two)
 else:checks.append({'id':'P09-provenance-and-command','outcome':'skipped','message':'Local diagnostic omitted Linux candidate execution; not an acceptance pass'})
 def independent_compile():
  require_sandbox()
  require((SUB/'reconstruction.tex').is_file(),'Missing native master source');temp=Path(tempfile.mkdtemp(prefix='independent-tex-',dir='/tmp'));temp.chmod(0o777)
  for p in SUB.rglob('*'):
   if p.is_file() and p.suffix.lower() not in ('.pdf','.aux','.log','.out','.py','.sh','.png','.jpg','.jpeg') or p.is_file() and p.suffix.lower() in ('.pdf','.png','.jpg','.jpeg') and p.name!='reconstruction.pdf':
    rel=p.relative_to(SUB);dest=temp/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
  for p in [temp,*temp.rglob('*')]:os.chown(p,65534,65534);p.chmod(0o755 if p.is_dir() else 0o644)
  env={**os.environ,'HOME':str(temp),'TMPDIR':str(temp),'TEXMFVAR':str(temp/'texmf-var'),'TEXMFCONFIG':str(temp/'texmf-config')}
  font=temp/'inconsolata'
  if font.exists():
   for key in ('TEXINPUTS','TFMFONTS','T1FONTS','ENCFONTS','TEXFONTMAPS'):env[key]=str(font)+'//:'
  run_candidate(['pdflatex','-interaction=nonstopmode','-halt-on-error','-no-shell-escape','reconstruction.tex'],timeout=150,cwd=str(temp),env=env)
  if (temp/'reconstruction.aux').exists() and '\\bibdata' in (temp/'reconstruction.aux').read_text() and any(temp.glob('*.bib')) and '\\citation' in (temp/'reconstruction.aux').read_text():run_candidate(['bibtex','reconstruction'],timeout=90,cwd=str(temp),env=env)
  for _ in range(2):run_candidate(['pdflatex','-interaction=nonstopmode','-halt-on-error','-no-shell-escape','reconstruction.tex'],timeout=150,cwd=str(temp),env=env)
  a=load(temp/'reconstruction.pdf');b=load(SUB/'reconstruction.pdf');pa=phrases(text(a));pb=phrases(text(b));require(len(a)==len(b) and sum((pa&pb).values())/max(1,sum((pa|pb).values()))>.995,'Delivered PDF is not compiled from delivered native source');a.close();b.close()
  for _ in range(2):run_candidate(['pdflatex','-interaction=nonstopmode','-halt-on-error','-no-shell-escape','technical_note.tex'],timeout=90,cwd=str(temp),env=env)
  a=load(temp/'technical_note.pdf');b=load(SUB/'technical_note.pdf');pa=phrases(text(a));pb=phrases(text(b));require(len(a)==len(b) and sum((pa&pb).values())/max(1,sum((pa|pb).values()))>.995,'Technical audit PDF does not compile from delivered native source');a.close();b.close();return 'Both delivered native TeX documents independently compiled offline and matched delivered proofs'
 if allow_rebuild:
  if any(c['outcome']!='passed' for c in checks) or errors:checks.append({'id':'P10-independent-native-compilation','outcome':'failed','message':'Candidate artifact/scientific prerequisites failed; executable replay not attempted'})
  else:check('P10-independent-native-compilation',independent_compile)
 else:checks.append({'id':'P10-independent-native-compilation','outcome':'skipped','message':'Local diagnostic omitted Linux candidate execution; not an acceptance pass'})
 def replay(stale=False):
  require_sandbox()
  require((SUB/'run.sh').is_file(),'No offline entry');temp=Path(tempfile.mkdtemp(prefix='candidate-replay-',dir='/tmp'));temp.chmod(0o777);saved=temp/'project';shutil.copytree(SUB,saved)
  # Re-run in its declared absolute /app/submission, while private tests stay unreadable.
  for p in [SUB,*SUB.rglob('*')]:os.chown(p,65534,65534);p.chmod(0o755 if p.is_dir() or p.suffix=='.sh' else 0o644)
  target=SUB/'reconstruction.pdf';target.unlink(missing_ok=True)
  if stale:target.write_bytes(b'stale sentinel');target.chmod(0o666)
  env={**os.environ,'HOME':str(temp),'TMPDIR':str(temp),'PYTHONDONTWRITEBYTECODE':'1'}
  run_candidate(['bash',str(SUB/'run.sh')],timeout=200,cwd=str(SUB),env=env)
  d=load(target);require(text(d)==cache['delivered_text'],'Rebuilt native proof text changed or did not overwrite stale PDF');d.close();require(hashlib.sha256((material_root/'source.pdf').read_bytes()).hexdigest()==digest,'Original source mutated');return 'Clean/stale offline source rebuild recreated same proof and preserved original'
 def replay_both():
  replay(False);return replay(True)
 if allow_rebuild:
  if any(c['outcome']!='passed' for c in checks) or errors:checks.append({'id':'P11-offline-clean-rebuild','outcome':'failed','message':'Candidate artifact/scientific prerequisites failed; executable replay not attempted'})
  else:check('P11-offline-clean-rebuild',replay_both)
 else:checks.append({'id':'P11-offline-clean-rebuild','outcome':'skipped','message':'Local diagnostic omitted Linux candidate execution; not an acceptance pass'})
 def diagnostic_three():
  from diagnostic_checks import validate
  note=load(SUB/'technical_note.pdf');require(len(text(note))>1800,'Technical audit note missing/substantive content absent');note.close();require('\\begin{document}' in read(SUB/'technical_note.tex'),'Technical audit must have editable native TeX')
  validate(3,'did' if DID else 'dml',TRUSTED,cache.get('delivered_diagnostic',{}))
  return validate(3,'did' if DID else 'dml',TRUSTED,cache.get('delivered_diagnostic',{}))
 check('P12-offline-stale-rebuild',diagnostic_three)
 return {'checks':checks,'errors':errors}
