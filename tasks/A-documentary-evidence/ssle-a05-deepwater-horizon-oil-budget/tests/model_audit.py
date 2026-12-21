"""Independent scalar mass-balance implementation on the original daily records."""
import csv,json,os,subprocess,tempfile,math,datetime
from pathlib import Path
import numpy as np
from offline_sandbox import demote_offline
from scientific_contracts import require_sandbox,run_offline,clean_environment
HERE=Path(__file__).resolve().parent

def reference(records,k,q,b):
 totals=np.zeros(7);previous={'residual':0.,'available':0.};history=[]
 for t,r in enumerate(records):
  released=r['VRG']*(1+q);captured=r['VDT'];burned=r['VBU']*(1+b[t]);effective=released-captured
  chemical_b=(1-k[6])*min(90*k[1]*r['VCBg']/42,effective)
  natural_b=(1-k[6])*max(0,k[0]*(effective-chemical_b/(1-k[6])))
  surfaced=effective-(chemical_b+natural_b)/(1-k[6]);available=max(0,(1-k[3])*surfaced-burned)
  vapor=k[3]*surfaced+k[4]*previous['available']+k[6]/(1-k[6])*(chemical_b+natural_b)
  natural_s=max(0,k[7]*available);chemical_s=min(20*k[2]*r['VCSg']/42,previous['residual']);skim=k[5]*r['VOW']
  step=np.array([captured,natural_b+natural_s,vapor,chemical_b+chemical_s,burned,skim]);totals[:6]+=step
  totals[6]+=effective-float(step[1:].sum());history.append(totals.copy());previous={'residual':totals[6],'available':available}
 return np.array(history)

def read_records(submission):
 from task_checks import Failure,need
 records=list(csv.DictReader((HERE/'trusted_daily_inputs.csv').open()));records=[{k:float(v) if k!='date' else v for k,v in r.items()} for r in records]
 try:candidate=list(csv.DictReader((submission/'daily_inputs.csv').open()))
 except (OSError,ValueError) as exc:raise Failure('Daily transcription absent/malformed') from exc
 need(len(candidate)==86,'Daily transcription is not86realrecords')
 for a,b in zip(records,candidate):
  need(set(a)<=set(b),'Input columns missing')
  for k,v in a.items():
   if k=='date':
    def day(value):
     for pattern in ['%m/%d/%Y','%Y-%m-%d']:
      try:return datetime.datetime.strptime(value,pattern).date()
      except ValueError:pass
     raise Failure('Unrecognized actual recorddate')
    need(day(v)==day(b[k]),'Actual recorddate changed')
   else:
    try:need(abs(float(b[k])-v)<1e-7,'Original daily input changed '+str(a['date'])+'/'+k)
    except (ValueError,TypeError):raise Failure('Nonnumeric originalinput')
 return records

def audit(submission):
 from task_checks import Failure,need
 require_sandbox()
 records=read_records(submission)
 cases=[{'k':[.2,4/9,.1,.37,.04,.2,.075,.05],'q':0.,'b':[0.]*86},{'k':[.2,.3,.1,.37,.04,.2,.075,.05],'q':.02,'b':[.05 if i%2 else -.05 for i in range(86)]}]
 scratch=Path(tempfile.mkdtemp(prefix='actual-oil-probe-'));scratch.chmod(0o755)
 payload=scratch/'inputs.json';payload.write_text(json.dumps({'records':records,'cases':cases}));payload.chmod(0o644)
 script=scratch/'probe.py';script.write_text('''import sys,json,importlib.util,numpy as np
from pathlib import Path
root=Path(sys.argv[1]);sys.path.insert(0,str(root));spec=importlib.util.spec_from_file_location('candidate_model',root/'model_reconstruction.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
x=json.loads(Path(sys.argv[2]).read_text());out=[]
for c in x['cases']:
 a=np.asarray(mod.model(x['records'],np.asarray(c['k']),Q=c['q'],B=np.asarray(c['b'])[None,:]),dtype=float)
 if a.shape!=(1,86,7):raise ValueError('Callable model shape differs frompubliccontract')
 out.append(a[0].tolist())
print(json.dumps(out,allow_nan=False))
''');script.chmod(0o644)
 env={k:v for k,v in os.environ.items() if not any(t in k.upper() for t in ['KEY','TOKEN','SECRET','JUDGE_'])};env.update(HOME=str(scratch),TMPDIR=str(scratch),PYTHONDONTWRITEBYTECODE='1')
 r=run_offline(['python3',str(script),str(submission),str(payload)],env=env,cwd=scratch,preexec_fn=demote_offline,timeout=50)
 need(r.returncode==0,'Model callable failed: '+r.stderr[-1200:])
 try:results=json.loads(r.stdout)
 except ValueError as exc:raise Failure('Candidate model returned invalidJSON') from exc
 need(isinstance(results,list) and len(results)==len(cases),'Wrong probe resultcount')
 for case,result in zip(cases,results):
  a=np.asarray(result);wanted=reference(records,case['k'],case['q'],case['b']);need(a.shape==wanted.shape and np.isfinite(a).all() and np.max(abs(a-wanted))<.0001,'Model fails independent all-day massbalance/stateprobe')
  total=np.cumsum([r['VRG']*(1+case['q']) for r in records]);need(np.max(abs(a.sum(axis=1)-total))<.0001,'All-day conservation identity fails')
 return 'Actual86daytranscription and two parameter protocols match independent scalar equations, including full-path conservation'
