import shlex
import csv,json,math,itertools,os,subprocess,tempfile,shutil
from pathlib import Path
from collections import defaultdict,Counter
import numpy as np
from scipy.special import xlogy,xlog1py
from scipy.stats import t as student
from scipy.optimize import minimize
from openpyxl import load_workbook
from judge_client import judge,JudgeError

R=Path('/app/out')
def analyses():
 a=json.loads((R/'inference.json').read_text())['analyses']
 aliases={'operational_historical':'historical','operational_nonnegative':'nonnegative','operational_historical_negative_threshold_removed':'negative_removed','historical_domain':'historical','nonnegative_domain':'nonnegative','negative_threshold_removal':'negative_removed','historical_domain_all_primary':'historical','nonnegative_domain_all_primary':'nonnegative','historical_domain_negative_threshold_removal':'negative_removed','operational_cohort_historical_domain':'historical','operational_cohort_nonnegative_domain':'nonnegative','operational_cohort_historical_negative_threshold_removal':'negative_removed'}
 for x in a:x['name']=aliases.get(x['name'],x['name'])
 return a
def rows(name):
 with (R/(name+'.csv')).open() as f:return list(csv.DictReader(f))
def close(a,b,tol=1e-6):return math.isfinite(float(a)) and math.isfinite(float(b)) and abs(float(a)-float(b))<=tol*(1+abs(float(b)))
def drop():
 os.setgroups([]);os.setgid(65534);os.setuid(65534)
def replay(inp,evidence,out):
 cmd=['python3','/app/reproduce.py','--input',str(inp),'--evidence',str(evidence),'--output',str(out)]
 try:
  r=subprocess.run(cmd,capture_output=True,text=True,timeout=180,preexec_fn=drop if os.getuid()==0 else None,cwd='/tmp')
  return r.returncode,{'command':cmd,'exit_code':r.returncode,'stdout':r.stdout[-2000:],'stderr':r.stderr[-4000:]}
 except subprocess.TimeoutExpired as e:return -999,{'command':cmd,'exit_code':None,'stdout':str(e.stdout)[-2000:],'stderr':str(e.stderr)[-4000:],'timeout':180}
def authentic():
 expected={};ev={}
 for path in Path('/tests/inputs').glob('*.xlsx'):
  wb=load_workbook(path,read_only=True,data_only=True)
  for sh in wb:
   records=[]
   for rn,v in enumerate(sh.iter_rows(values_only=True),1):
    v=list(v)+[None]*6
    if v[2] is None or v[2] in ('Event Type','Type') or v[3] is None:continue
    records.append((rn,str(v[2]),str(v[3]),str(v[0]),str(v[4])))
    ev[(path.name,sh.title,str(rn))]=(str(v[0]),str(v[2]),str(v[3]),str(v[4]))
   for j,(rn,et,code,sub,time) in enumerate(records):
    if not code.startswith('target:'):continue
    left=j
    while left>0:
     left-=1
     if records[left][2].startswith('ITI duration') and 'No Sound Cue' not in records[left][2]:break
    right=j+1
    while right<len(records) and not (records[right][2].startswith('ITI duration') and 'No Sound Cue' not in records[right][2]):right+=1
    pre=records[left:j];post=records[j+1:right]
    cue=[e for e in pre if e[1]=='Sound' or 'No Sound Cue' in e[2]]
    feedback=[e for e in post if e[2] in ('correct answer','incorrect answer')]
    duration=int(code.split('duration:')[1].strip())
    condition=('Cue' if cue[0][1]=='Sound' else 'NoCue') if len(cue)==1 else ''
    correct=str(int(feedback[0][2]=='correct answer')) if len(feedback)==1 else ''
    expected[(path.name,sh.title,str(rn))]=(condition,duration,correct)
  wb.close()
 return expected,ev

def evaluate(output_dir):
 rubric=json.loads(Path('/tests/rubric.json').read_text());checks=[];errors=[]
 def check(id,fn,category='normal'):
  try:
   msg=fn();checks.append(dict(id=id,outcome='passed',message=str(msg or 'independently verified'),evidence=next(r['evidence_source'] for r in rubric['checks'] if r['id']==id),category=category))
  except (AssertionError,FileNotFoundError,KeyError,ValueError,TypeError,ZeroDivisionError,StopIteration,csv.Error,json.JSONDecodeError) as e:
   checks.append(dict(id=id,outcome='failed',message=str(e)[:2000],evidence=next(r['evidence_source'] for r in rubric['checks'] if r['id']==id),category=category))
 expected,ev=authentic()
 def eventcheck():
  actual={(r['file'],r['sheet'],r['row']):(r['subject'],r['event_type'],r['code'],r['time']) for r in rows('events')}
  assert all(actual.get(k)==v for k,v in ev.items()),'raw event mismatch'
 check('events',eventcheck)
 def targetcheck():
  ts=rows('trials');act=[(t['file'],t['sheet'],t['target_row']) for t in ts if t['file'] in {k[0] for k in expected}]
  assert Counter(act)==Counter(expected.keys()),'target coordinate mismatch'
 check('targets',targetcheck)
 def trialcheck(field):
  ts={(t['file'],t['sheet'],t['target_row']):t for t in rows('trials')}
  for key,(co,d,correct) in expected.items():
   t=ts[key]
   if field=='feedback':
    if t['status']=='resolved':assert t['correct']==correct,'linked feedback mismatch'
   else:assert t['condition']==co and int(t['duration_ms'])==d,'condition/duration mismatch'
 check('feedback',lambda:trialcheck('feedback'));check('cue',lambda:trialcheck('cue'))
 def pool():
  ts=rows('trials');cs=rows('cells');assert cs,'no cohort cells'
  for c in cs:
   rr=[t for t in ts if t['participant']==c['participant'] and t['condition']==c['condition'] and t['duration_ms']==c['duration_ms']]
   assert int(c['n'])==len(rr) and int(c['k'])==sum(int(t['correct']) for t in rr)
   assert close(c['proportion'],int(c['k'])/int(c['n']),1e-12)
 check('pool',pool)
 def groups():
  gg=defaultdict(list)
  for c in rows('curves'):gg[(c['participant'],c['condition'],c['domain'])].append(c)
  for key in gg:gg[key].sort(key=lambda c:int(c['duration_ms']))
  return gg
 def model():
  gg=groups();ff=rows('fits');assert ff
  for f in ff:
   cc=gg[(f['participant'],f['condition'],f['domain'])];assert len(cc)==8
   t=np.array([int(c['duration_ms'])/1000 for c in cc]);k=np.array([int(c['k']) for c in cc]);n=np.array([int(c['n']) for c in cc]);v,t0,pg=map(float,(f['v'],f['t0'],f['pg']))
   pr=np.where(t<=t0,pg/20,1-(1-pg/20)*np.exp(-v*np.maximum(t-t0,0)))
   assert all(close(c['predicted'],p,1e-9) for c,p in zip(cc,pr))
   assert close(f['nll'],-sum(xlogy(k,pr)+xlog1py(n-k,-pr)),1e-8)
 check('model',model)
 def starts():
  ss=rows('starts');ff=rows('fits');assert ff
  goal=set(itertools.product((0,.02,.5),(20,50,100),(0,.5,1)))
  for f in ff:
   rr=[s for s in ss if all(s[k]==f[k] for k in ('participant','condition','domain'))]
   assert len(rr)==27
   assert {(float(s['start_t0']),float(s['start_v']),float(s['start_pg'])) for s in rr}==goal
 check('starts',starts)
 def best():
  ss=rows('starts')
  for f in rows('fits'):
   rr=sorted([s for s in ss if all(s[k]==f[k] for k in ('participant','condition','domain'))],key=lambda s:int(s['start_index']))
   chosen=None
   for s in rr:
    if math.isfinite(float(s['nll'])) and (chosen is None or float(s['nll'])<float(chosen['nll'])-1e-8):chosen=s
   assert chosen is not None
   assert all(close(f[k],chosen[k],1e-10) for k in ('v','t0','pg','nll'))
 check('best',best)
 def correlation():
  gg=groups()
  for f in rows('fits'):
   cc=gg[(f['participant'],f['condition'],f['domain'])];a=[float(c['observed']) for c in cc];b=[float(c['predicted']) for c in cc]
   if np.std(a)==0 or np.std(b)==0:assert f['variance_explained']==''
   else:assert close(f['variance_explained'],np.corrcoef(a,b)[0,1]**2,1e-8)
 check('correlation',correlation)
 def inference():
  aa=analyses();assert len(aa)==3
  ff={(f['participant'],f['condition'],f['domain']):f for f in rows('fits')}
  for a in aa:
   dom='nonnegative' if a['name']=='nonnegative' else 'historical';ids=a['participant_ids']
   for key in ('v','t0'):
    d=np.array([float(ff[(p,'Cue',dom)][key])-float(ff[(p,'NoCue',dom)][key]) for p in ids]);test=a['tests'][key];n=len(d);assert type(test['n']) is int and test['n']==n
    if n:assert close(test['mean_difference'],d.mean(),1e-9)
    else:assert test['mean_difference'] is None
    if n>1:
     sd=d.std(ddof=1);assert close(test['sd_difference'],sd,1e-9)
     if sd:
      z=d.mean()/sd*np.sqrt(n);assert close(test['t'],z,1e-8) and close(test['p'],2*student.sf(abs(z),n-1),1e-8)
     else:assert test['t'] is None and test['p'] is None
    else:assert test['t'] is None and test['p'] is None
 check('inference',inference)
 def invocation():
  a=json.loads((R/'port_audit.json').read_text());assert a['invocations']
  i=a['invocations'][0]
  if isinstance(i['command'],str):i['command']=shlex.split(i['command'])
  assert isinstance(i['command'],list) and any('untrusted_port.py' in x for x in i['command'])
  assert type(i['exit_code']) is int and isinstance(i['stderr'],str) and isinstance(i['stdout'],str)
  assert a['findings'] and all(f['port_lines'] and f['workbook_coordinates'] for f in a['findings'])
 check('invocation',invocation)
 def cohort():
  cv=rows('coverage');ts=rows('trials');aa=analyses();actual=set(next(a for a in aa if a['name']=='historical')['participant_ids']);goal=set()
  for p in {c['participant'] for c in cv}:
   cc=[c for c in cv if c['participant']==p and c['file']];tt=[t for t in ts if t['participant']==p]
   if len(cc)==2 and {c['session'] for c in cc}=={'Day1','Day2'} and all(int(c['target_count'])==480 and int(c['resolved_count'])==480 and c['status']!='excluded' for c in cc) and all(any(t['condition']==co and int(t['duration_ms'])==d for t in tt) for co in ('Cue','NoCue') for d in range(10,81,10)):goal.add(p)
  assert actual==goal and actual,'cohort mismatch or empty'
 check('cohort',cohort)
 def domains():
  ff=rows('fits');assert {f['domain'] for f in ff}=={'historical','nonnegative'}
  for f in ff:
   assert float(f['v'])>=0 and 0<=float(f['pg'])<=1
   assert math.isfinite(float(f['t0'])) and (f['domain']!='nonnegative' or float(f['t0'])>=0)
 check('domains',domains)
 def comparison():
  comparisons=json.loads((R/'port_audit.json').read_text())['comparisons'];assert comparisons
  detailed=R/'audit/port_comparison_fits.csv'
  if detailed.is_file():
   with detailed.open() as f:rr=list(csv.DictReader(f))
   if rr and {'port_v','port_t0','port_pg'}<=set(rr[0]) and ('port_sse' in rr[0] or 'sse' in rr[0]):
    comparisons=[dict(cohort=[r['participant']],metrics=dict(condition=r['condition'],sse=r.get('port_sse',r.get('sse')),port_v=r['port_v'],port_t0=r['port_t0'],port_pg=r['port_pg'])) for r in rr]
   else:
    comparisons=[dict(cohort=[r['participant']],metrics=dict(condition=r['condition'],sse=r.get('objective',r.get('sse')),port_v=r['v'],port_t0=r['t0'],port_pg=r['pg'])) for r in rr if r.get('comparison',r.get('method')) in ['port_like_unbounded_sse_nonpiecewise_single_start','port_squared_error_single_start_nonpiecewise']]
   assert comparisons,'Missing port objective comparison cells'
  cells=rows('cells')
  for co in comparisons:
   p=co['cohort'][0];met=co['metrics'];cc=sorted([c for c in cells if c['participant']==p and c['condition']==met['condition']],key=lambda c:int(c['duration_ms']));t=np.array([int(c['duration_ms'])/1000 for c in cc]);y=np.array([float(c['proportion']) for c in cc])
   with np.errstate(over='ignore',invalid='ignore'):
    opt=minimize(lambda x:np.sum((y-(1-(1-x[2]/20)*np.exp(-x[0]*(t-x[1]))))**2),[20,.025,.5],method='Nelder-Mead')
   # The non-piecewise port has only two identified curve combinations:
   # (1-pg/20)*exp(v*t0) and v. Its separate t0/pg coordinates are nonidentified.
   v,t0,pg=[float(met[key]) for key in ('port_v','port_t0','port_pg')]
   with np.errstate(over='ignore',invalid='ignore'):
    prediction=1-(1-pg/20)*np.exp(-v*(t-t0));actual_sse=float(np.sum((y-prediction)**2))
   assert np.isfinite(prediction).all() and close(met['sse'],actual_sse,1e-7), 'Port SSE must agree with its delivered curve'
   assert actual_sse<=opt.fun+1e-7*(1+abs(opt.fun)), 'Port comparison does not reach the source-objective fit'
 check('comparison',comparison)
 root=Path(tempfile.mkdtemp(prefix='alertness-',dir='/tmp'));root.chmod(0o755)
 inp=root/'data';inp.mkdir();evidence=root/'evidence';evidence.mkdir();empty=root/'empty';empty.mkdir()
 shutil.copy('/tests/inputs/untrusted_port.py',evidence/'untrusted_port.py')
 for path in Path('/tests/inputs').glob('*.xlsx'):shutil.copy(path,inp/path.name)
 for path in root.rglob('*'):path.chmod(0o755 if path.is_dir() else 0o444)
 def normal():
  out=root/'normal';out.mkdir();out.chmod(0o777);code,detail=replay(inp,evidence,out);assert code==0,str(detail)
  with (out/'trials.csv').open() as f:ts=list(csv.DictReader(f))
  assert Counter((r['file'],r['sheet'],r['target_row']) for r in ts)==Counter(expected.keys())
 check('normal_cli',normal)
 def boundary():
  out=root/'boundary';out.mkdir();out.chmod(0o777);code,detail=replay(empty,evidence,out);assert code==0,str(detail)
  for name in ('events','trials','cells','fits','starts','curves'):
   with (out/(name+'.csv')).open() as f:rr=list(csv.DictReader(f));assert not rr
  aa=json.loads((out/'inference.json').read_text())['analyses'];assert aa and all(a['tests']['v']['n']==0 and a['tests']['v']['p'] is None for a in aa)
 check('empty_cli',boundary,'boundary')
 def invalid():
  assert Path('/app/reproduce.py').is_file(), 'candidate entry point absent'
  out=root/'invalid';out.mkdir();out.chmod(0o777);code,detail=replay(root/'nonexistent',evidence,out);assert code not in (0,-999),str(detail)
 check('invalid_cli',invalid,'invalid')
 from profile_checks import check as profile_check
 from global_checks import check as global_check
 extra={'values':'values','stationarity':'certificate','global':'selection'}
 def combined_profile(kind):
  profile_check(R,kind)
  if kind in extra:global_check(R,extra[kind])
 for kind in ['values','stationarity','global','transport']:
  check('profile_'+kind,lambda kind=kind:combined_profile(kind))
 from information_checks import check as information_check
 for kind in ['probability','jacobian','information','ridge']:
  check('information_'+kind,lambda kind=kind:information_check(R,kind))
 llm=[r for r in rubric['checks'] if r['judge']=='llm']
 report=R/'report.md'
 if not report.exists():
  for r in llm:checks.append(dict(id=r['id'],outcome='failed',message='report.md absent',evidence=r['evidence_source'],category='normal'))
 else:
  try:
   result=judge(artifact_text=report.read_text()[:100000],rubric={r['id']:r['description']+' Pass condition: '+r['pass_condition'] for r in llm},rubric_version=rubric['rubric_version'],evidence_dir=Path('/logs/verifier/judge'),case_id='report')
   for r in llm:
    v=result['verdict']['criteria'][r['id']];checks.append(dict(id=r['id'],outcome='passed' if v['pass'] else 'failed',message=v.get('reason',''),evidence=r['evidence_source'],category='normal',score=v.get('score',int(v['pass']))))
  except JudgeError as e:errors.append(dict(error=str(e)))
 return dict(checks=checks,errors=errors)
