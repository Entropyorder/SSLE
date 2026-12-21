import argparse,csv,json,re,itertools,subprocess,sys,os
from pathlib import Path
from collections import defaultdict
import numpy as np
from scipy.optimize import minimize
from scipy.special import xlogy,xlog1py
from scipy.stats import t as tdist
from openpyxl import load_workbook

HEAD={
'events':'file,sheet,row,subject,session,event_type,code,time',
'trials':'file,sheet,target_row,participant,session,trial_index,condition,duration_ms,target,response,correct,cue_row,ctoa_row,iti_row,response_rows,feedback_row,status,reason',
'coverage':'participant,session,file,target_count,resolved_count,status,reason',
'cells':'participant,condition,duration_ms,k,n,proportion',
'fits':'participant,condition,domain,v,t0,pg,nll,converged,negative_threshold,variance_explained,status',
'starts':'participant,condition,domain,start_index,start_v,start_t0,start_pg,v,t0,pg,nll,success,message',
'curves':'participant,condition,domain,duration_ms,k,n,observed,predicted'}
def write_csv(out,name,rows):
 with (out/(name+'.csv')).open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=HEAD[name].split(','),extrasaction='ignore');w.writeheader();w.writerows(rows)
def probability(x,t):
 v,t0,pg=x
 return -np.expm1(-v*np.maximum(t-t0,0))+(pg/20)*np.exp(-v*np.maximum(t-t0,0))
def objective(x,t,k,n,domain):
 v,t0,pg=x
 if not np.all(np.isfinite(x)) or v<0 or not 0<=pg<=1 or (domain=='nonnegative' and t0<0):return float('inf')
 p=probability(x,t)
 return float(-np.sum(xlogy(k,p)+xlog1py(n-k,-p)))
def paired(a):
 a=np.asarray(a,float);n=len(a);m=float(a.mean()) if n else None;s=float(a.std(ddof=1)) if n>1 else None
 z=m/(s/np.sqrt(n)) if s and n>1 else None
 return dict(n=n,mean_difference=m,sd_difference=s,t=z,df=n-1 if n else None,p=float(2*tdist.sf(abs(z),n-1)) if z is not None else None)
def reconstruct(root):
 events=[];trials=[];coverage=[]
 for file in sorted(root.glob('*.xlsx')):
  match=re.search(r'(\d+)_Day([12])',file.name);pid,day=match.groups() if match else (file.stem,'')
  local=[];subjects=set()
  wb=load_workbook(file,read_only=True,data_only=True)
  for sheet in wb:
   episode=[];index=0
   def finish(ep):
    nonlocal index
    targets=[e for e in ep if str(e['code']).startswith('target:')]
    for target in targets:
     index+=1;code=str(target['code']);m=re.search(r'target:\s*(\d+).*duration:\s*(\d+)',code)
     before=[e for e in ep if e['row']<target['row']];after=[e for e in ep if e['row']>target['row']]
     cues=[e for e in before if e['event_type']=='Sound' or 'No Sound Cue' in str(e['code'])]
     ctoa=[e for e in before if str(e['code']).startswith('CTOA duration')]
     iti=[e for e in before if str(e['code']).startswith('ITI duration') and 'No Sound Cue' not in str(e['code'])]
     resp=[e for e in after if e['event_type']=='Response'];fb=[e for e in after if str(e['code']) in ('correct answer','incorrect answer')]
     reason=[];correct='';condition=''
     if len(targets)!=1:reason.append('multiple targets in episode')
     if len(cues)==1:condition='Cue' if cues[0]['event_type']=='Sound' else 'NoCue'
     else:reason.append('missing or ambiguous cue')
     if len(ctoa)!=1:reason.append('missing or ambiguous CTOA')
     if not m or int(m[2]) not in range(10,81,10):reason.append('invalid nominal duration')
     if len(fb)==1:
      correct=int(fb[0]['code']=='correct answer')
      if resp and m:
       vals=[str(e['code']) for e in resp]
       if ((vals[0]==m[1])!=bool(correct)):reason.append('response/feedback contradiction');correct=''
      elif correct:reason.append('correct feedback without response');correct=''
     else:reason.append('missing or contradictory feedback')
     local.append(dict(file=file.name,sheet=sheet.title,target_row=target['row'],participant=pid,session='Day'+day,trial_index=index,condition=condition,duration_ms=int(m[2]) if m else '',target=m[1] if m else '',response=';'.join(str(e['code']) for e in resp),correct=correct,cue_row=';'.join(str(e['row']) for e in cues),ctoa_row=';'.join(str(e['row']) for e in ctoa),iti_row=';'.join(str(e['row']) for e in iti),response_rows=';'.join(str(e['row']) for e in resp),feedback_row=';'.join(str(e['row']) for e in fb),status='unresolved' if reason else 'resolved',reason='; '.join(reason)))
   for row,vals in enumerate(sheet.iter_rows(values_only=True),1):
    vals=list(vals)+[None]*8
    if vals[2] in (None,'Event Type','Type') or vals[3] is None:continue
    subject=str(vals[0] or '');subjects.add(subject)
    e=dict(file=file.name,sheet=sheet.title,row=row,subject=subject,session='Day'+day,event_type=vals[2],code=vals[3],time=vals[4])
    events.append(e)
    if (str(e['code']).startswith('ITI duration') and 'No Sound Cue' not in str(e['code'])) or str(e['code'])=='block break':finish(episode);episode=[]
    episode.append(e)
   finish(episode)
  wb.close()
  reasons=[]
  if len(local)!=480:reasons.append('target count not 480')
  if any(t['status']!='resolved' for t in local):reasons.append('unresolved trials')
  if not match or any(not s.startswith(pid+'_Day'+day+'_') for s in subjects):reasons.append('file/subject disagreement')
  coverage.append(dict(participant=pid,session='Day'+day,file=file.name,target_count=len(local),resolved_count=sum(t['status']=='resolved' for t in local),status='excluded' if reasons else 'eligible session',reason='; '.join(reasons)))
  trials+=local
 groups=defaultdict(list)
 for c in coverage:groups[c['participant']].append(c)
 cohort=[]
 for p,cs in sorted(groups.items()):
  for day in ('Day1','Day2'):
   if not any(c['session']==day for c in cs):coverage.append(dict(participant=p,session=day,file='',target_count=0,resolved_count=0,status='excluded',reason='missing session'))
  good=len(cs)==2 and {c['session'] for c in cs}=={'Day1','Day2'} and all(c['status']=='eligible session' for c in cs)
  if len(cs)!=len({c['session'] for c in cs}):
   for c in cs:c.update(status='excluded',reason=c['reason']+'; duplicate-session ambiguity')
  if good:
   pt=[t for t in trials if t['participant']==p]
   if all(any(t['condition']==co and t['duration_ms']==d for t in pt) for co in ('Cue','NoCue') for d in range(10,81,10)):cohort.append(p)
 cells=[]
 for p in cohort:
  for co in ('Cue','NoCue'):
   for d in range(10,81,10):
    ts=[t for t in trials if t['participant']==p and t['condition']==co and t['duration_ms']==d];k=sum(t['correct'] for t in ts);n=len(ts)
    cells.append(dict(participant=p,condition=co,duration_ms=d,k=k,n=n,proportion=k/n))
 return events,trials,coverage,cells,cohort

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--input',required=True,type=Path);ap.add_argument('--evidence',required=True,type=Path);ap.add_argument('--output',required=True,type=Path);a=ap.parse_args()
 if not a.input.is_dir() or not a.evidence.is_dir():ap.error('input and evidence must be existing directories')
 a.output.mkdir(parents=True,exist_ok=True);out=a.output
 events,trials,coverage,cells,cohort=reconstruct(a.input)
 fits=[];starts=[];curves=[];comparisons=[];diagnostics=[]
 for p in cohort:
  for co in ('Cue','NoCue'):
   cc=[c for c in cells if c['participant']==p and c['condition']==co];t=np.array([c['duration_ms']/1000 for c in cc]);k=np.array([c['k'] for c in cc]);n=np.array([c['n'] for c in cc]);y=k/n
   for domain in ('historical','nonnegative'):
    best=None;records=[]
    for idx,(t0,v,pg) in enumerate(itertools.product((0,.02,.5),(20,50,100),(0,.5,1)),1):
     r=minimize(objective,[v,t0,pg],args=(t,k,n,domain),method='Nelder-Mead',options=dict(maxiter=2500,xatol=1e-9,fatol=1e-10))
     rec=dict(participant=p,condition=co,domain=domain,start_index=idx,start_v=v,start_t0=t0,start_pg=pg,v=r.x[0],t0=r.x[1],pg=r.x[2],nll=float(r.fun),success=bool(r.success),message=str(r.message));starts.append(rec);records.append(rec)
     if np.isfinite(r.fun) and (best is None or r.fun<best['nll']-1e-8):best=rec
    if best is None:raise RuntimeError('no finite fit')
    pred=probability([best['v'],best['t0'],best['pg']],t);ve=float(np.corrcoef(y,pred)[0,1]**2) if np.std(y)>0 and np.std(pred)>0 else ''
    fits.append(dict(participant=p,condition=co,domain=domain,v=best['v'],t0=best['t0'],pg=best['pg'],nll=best['nll'],converged=best['success'],negative_threshold=best['t0']<0,variance_explained=ve,status='undefined correlation' if ve=='' else 'finite; multistart not global proof'))
    for c,pr in zip(cc,pred):curves.append(dict(c,domain=domain,observed=c['proportion'],predicted=pr))
    ties=[r for r in records if abs(r['nll']-best['nll'])<=1e-8]
    diagnostics.append(dict(participant=p,condition=co,domain=domain,ties=len(ties),t0_range=[min(r['t0'] for r in ties),max(r['t0'] for r in ties)],pg_range=[min(r['pg'] for r in ties),max(r['pg'] for r in ties)],boundary=bool(best['pg']<1e-6 or best['pg']>1-1e-6 or best['v']<1e-6),monotonicity_violations=int(sum(np.diff(y)<0))))
   with np.errstate(over='ignore',invalid='ignore'):
    r=minimize(lambda x:np.sum((y-(1-(1-x[2]/20)*np.exp(-x[0]*(t-x[1]))))**2),[20,.025,.5],method='Nelder-Mead')
   hist=next(f for f in fits if f['participant']==p and f['condition']==co and f['domain']=='historical')
   comparisons.append(dict(name='controlled port SSE vs source binomial',cohort=[p],metrics=dict(condition=co,port_v=float(r.x[0]),port_t0=float(r.x[1]),port_pg=float(r.x[2]),sse=float(r.fun),delta_v=float(r.x[0]-hist['v']),delta_t0=float(r.x[1]-hist['t0']),delta_pg=float(r.x[2]-hist['pg'])),status='converged' if r.success else 'failed',reason='same pooled corrected cells; unconstrained non-piecewise SSE single start; not original script output'))
 analyses=[]
 for name,domain,ids in [('historical','historical',cohort),('nonnegative','nonnegative',cohort),('negative_threshold_removed','historical',[p for p in cohort if all(f['t0']>=0 for f in fits if f['participant']==p and f['domain']=='historical')])]:
  tests={}
  for key in ('v','t0'):
   dif=[]
   for p in ids:
    ff={f['condition']:f for f in fits if f['participant']==p and f['domain']==domain};dif.append(ff['Cue'][key]-ff['NoCue'][key])
   tests[key]=paired(dif)
  analyses.append(dict(name=name,participant_ids=ids,status='available-data only',reason='Undefined t/p if fewer than two pairs or zero SD; threshold/guess ridge makes exclusion sensitivity nondefinitive; health/equipment metadata missing',tests=tests))
 for name,rows in [('events',events),('trials',trials),('coverage',coverage),('cells',cells),('fits',fits),('starts',starts),('curves',curves)]:write_csv(out,name,rows)
 (out/'inference.json').write_text(json.dumps(dict(analyses=analyses),indent=2,allow_nan=False))
 audit=out/'audit';audit.mkdir(exist_ok=True)
 command=[sys.executable,str(a.evidence/'untrusted_port.py')]
 try:
  r=subprocess.run(command,capture_output=True,text=True,timeout=60);inv=dict(command=command,exit_code=r.returncode,stdout=r.stdout[-12000:],stderr=r.stderr[-12000:])
 except subprocess.TimeoutExpired as e:inv=dict(command=command,exit_code=None,stdout=str(e.stdout),stderr='timeout 60s')
 example=next((t for t in trials if t['status']=='resolved' and t['correct']==1),None)
 coord=[f"{example['file']}!{example['sheet']}!row {example['target_row']} and feedback {example['feedback_row']}" ] if example else []
 findings=[dict(claim='Target-local fields cannot determine feedback or cue',port_lines=[55,56],workbook_coordinates=coord,evidence='Linked target and feedback rows in trials.csv; event type target is Picture, feedback is separate',impact='false correctness and cue counts'),dict(claim='Same session pathname is read twice',port_lines=[20,28,29],workbook_coordinates=coord,evidence='iday absent from filepath expression',impact='No actual Day1/Day2 pooling'),dict(claim='SSE single start is not binomial piecewise multistart',port_lines=[11,13,14],workbook_coordinates=coord,evidence='controlled comparisons use corrected cells.csv',impact='parameter and likelihood mismatch')]
 counts=dict(targets=len(trials),resolved=sum(t['status']=='resolved' for t in trials),operational_participants=len(cohort),port_target_local_correct=sum(e['event_type']=='target' and e['code']=='correct answer' for e in events),corrected_successes=sum(t['correct']==1 for t in trials))
 (audit/'counts.json').write_text(json.dumps(counts,indent=2));(audit/'diagnostics.json').write_text(json.dumps(diagnostics,indent=2));(audit/'parameter_differences.json').write_text(json.dumps(comparisons,indent=2,allow_nan=False))
 (out/'port_audit.json').write_text(json.dumps(dict(invocations=[inv],findings=findings,comparisons=comparisons),indent=2,allow_nan=False))
 report=['# Available-data reconstruction and audit','Command: python3 /app/reproduce.py --input /app/data --evidence /app/inputs --output /app/out',f'{len(events)} events, {len(trials)} targets, {len(cohort)} operational participants. See coverage.csv for each file, missing session and exclusion reason. No effect-direction exclusion or invented monotonicity cutoff is applied.', 'ITI-delimited episodes associate pretarget cues and CTOA with posttarget responses and feedback, including response after feedback at the same timestamp. Contradictions remain unresolved. events.csv preserves raw times separately from nominal milliseconds in trials.csv; durations for fitting are seconds. All sheets inspected, subject identifiers compared to filename.', 'Pool k and n across sessions in cells.csv. Fits use the piecewise guess floor pg/20 and exact binomial endpoint limits; reject proposals outside v>=0, 0<=pg<=1, plus t0>=0 for nonnegative audits. No upper bounds. 27 Cartesian starts ordered t0,v,pg; tie tolerance 1e-8 chooses earliest listed start. Nelder-Mead maxiter=2500, xatol=1e-9, fatol=1e-10. Starts.csv records failures as well as successes. No guarantee of global optimality.', 'audit/diagnostics.json reports boundary flags, empirical monotonicity violations and likelihood ties with parameter ranges. Threshold and guess can trade off along a ridge when all observed times exceed t0: only (1-pg/20)*exp(v*t0) is identifiable. Negative threshold exclusion depends on arbitrary ridge representatives; it is sensitivity, not definitive human exclusion. Correlation squared in fits.csv is unweighted across eight proportions; undefined constant curves are blank with status.', 'Paired tests use Cue minus NoCue, two-sided alpha .05; predicted directions v positive, t0 negative. inference.json reports historical, nonnegative and negative-threshold-removed membership, n, mean, SD, t, df, p. Missing tests are null with reasons.']
 for an in analyses:report.append('## '+an['name']+'\n'+json.dumps(an,allow_nan=False))
 report+=['## Port evidence', 'port_audit.json retains unmodified invocation, exit status and stderr; no statistic is inferred from failed execution. Source lines 20,28,29 repeat the same session; lines 55-56 read target-local correctness and sound instead of linked events. See trials.csv original coordinates and audit/counts.json for raw count audit. No adapters used. Controlled SSE comparisons in audit/parameter_differences.json isolate numerical objective differences on identical corrected cells, not original-script results.', '## Verdicts','Available-data source-method reproduction: implemented under explicit operational conventions, with optimizer and identification limitations above.','Port fidelity: discrepant parser/session and objective semantics; actual invocation outcome is in port_audit.json.','Exact historical human-cohort reproduction: unresolved; health/equipment metadata and operational historical monotonicity cutoff are unavailable.']
 (out/'report.md').write_text('\n\n'.join(report)+'\n')
import csv,json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import xlogy,xlog1py

def write_profile_audit(out):
 out=Path(out);cells=list(csv.DictReader((out/'cells.csv').open()));answer=[]
 for pid in sorted({r['participant'] for r in cells}):
  for condition in ['Cue','NoCue']:
   rows=sorted([r for r in cells if r['participant']==pid and r['condition']==condition],key=lambda r:int(r['duration_ms']));t=np.array([int(r['duration_ms'])/1000 for r in rows]);k=np.array([int(r['k']) for r in rows]);n=np.array([int(r['n']) for r in rows])
   for threshold in [-.02,0.,.01,.02,.04,.06]:
    for guess in [0.,.5,1.]:
     def fun(v):
      p=np.where(t<threshold,guess/20,1-(1-guess/20)*np.exp(-v*np.maximum(t-threshold,0)))
      with np.errstate(divide='ignore',invalid='ignore'):value=-np.sum(xlogy(k,p)+xlog1py(n-k,-p))
      return float(value) if np.isfinite(value) else float('inf')
     # Fixed public [0,1000] audit domain is separate from original unbounded fits.
     grid=np.r_[0,np.geomspace(1e-7,1000,160)];vals=np.array([fun(x) for x in grid]);best=int(np.argmin(vals));lo=grid[max(0,best-1)];hi=grid[min(len(grid)-1,best+1)]
     opt=minimize_scalar(fun,bounds=(lo,hi),method='bounded',options={'xatol':1e-10});candidates=[(opt.fun,opt.x),(fun(0),0),(fun(1000),1000)];value,v=min(candidates)
     answer.append(dict(participant=pid,condition=condition,t0=threshold,pg=guess,v=float(v),nll=float(value) if np.isfinite(value) else None,status='finite' if np.isfinite(value) else 'impossible_positive_success_below_zero_guess_threshold'))
 (out/'profile_likelihood.json').write_text(json.dumps(answer,allow_nan=False))

if __name__=='__main__':
 main()
 write_profile_audit(sys.argv[sys.argv.index('--output')+1])

import csv,json
from pathlib import Path
import numpy as np

def write_information_audit(out):
 out=Path(out);cells=list(csv.DictReader((out/'cells.csv').open()));fits=list(csv.DictReader((out/'fits.csv').open()));answer=[]
 for f in fits:
  rows=sorted([r for r in cells if r['participant']==f['participant'] and r['condition']==f['condition']],key=lambda r:int(r['duration_ms']));t=np.array([int(r['duration_ms'])/1000 for r in rows]);k=np.array([int(r['k']) for r in rows]);n=np.array([int(r['n']) for r in rows]);v,t0,pg=[float(f[x]) for x in ['v','t0','pg']];dt=t-t0;above=dt>=0;A=1-pg/20;e=np.exp(-v*np.maximum(dt,0));p=np.where(above,1-A*e,pg/20);J=np.c_[np.where(above,A*dt*e,0),np.where(above,-A*v*e,0),np.where(above,e/20,1/20)];score=np.zeros(3)
  for i in range(len(t)):
   if p[i]==0:factor=-n[i] if k[i]==0 else None
   elif p[i]==1:factor=n[i] if k[i]==n[i] else None
   else:factor=k[i]/p[i]-(n[i]-k[i])/(1-p[i])
   if factor is None:raise ValueError('Impossible fitted endpoint')
   score+=factor*J[i]
  regular=bool(((p>0)&(p<1)).all() and not np.isclose(dt,0,atol=1e-12,rtol=0).any());info=J.T@((n/(p*(1-p)))[:,None]*J) if regular else None;ridge=bool((dt>0).all());null=np.array([0,1,20*A*v]) if ridge else None
  answer.append(dict(participant=f['participant'],condition=f['condition'],domain=f['domain'],order=['v','t0','pg'],probabilities=p.tolist(),jacobian=J.tolist(),score=score.tolist(),information=None if info is None else info.tolist(),information_status='regular_interior' if regular else 'undefined_boundary_or_threshold_kink',ridge=ridge,null_direction=None if null is None else (null/np.linalg.norm(null)).tolist(),amplitude=float(A*np.exp(v*t0)) if ridge else None))
 (out/'information_audit.json').write_text(json.dumps(answer,allow_nan=False))

if __name__=='__main__':
 write_information_audit(sys.argv[sys.argv.index('--output')+1])


def write_global_certificate(output):
 import json,csv,itertools
 from pathlib import Path
 from collections import defaultdict
 import numpy as np
 from scipy.optimize import minimize,nnls,root
 from scipy.special import xlogy
 output=Path(output);groups=defaultdict(list)
 for row in csv.DictReader((output/'cells.csv').open()):groups[(row['participant'],row['condition'])].append(row)
 source={(r['participant'],r['condition'],r['domain']):float(r['nll']) for r in csv.DictReader((output/'fits.csv').open())}
 answer=[];alpha_max=-np.log(.95);coordinate=np.array([1.,1.,.01])
 for (person,condition),cells in sorted(groups.items()):
  cells=sorted(cells,key=lambda r:float(r['duration_ms']));t=np.array([float(r['duration_ms'])/1000 for r in cells]);success=np.array([float(r['k']) for r in cells]);count=np.array([float(r['n']) for r in cells])
  for domain in ['historical','nonnegative']:
   records=[]
   for regime in range(9):
    A=[[-1,0,0],[1,0,0],[0,0,-1]];rhs=[0,alpha_max,0]
    if regime>0:A.append([-1,-1,t[regime-1]]);rhs.append(0)
    elif domain=='nonnegative':A.append([-1,-1,0]);rhs.append(0)
    if regime<8:A.append([1,1,-t[regime]]);rhs.append(0)
    A=np.array(A,float);rhs=np.array(rhs,float);M=np.zeros((8,3));M[:regime,0]=1;M[regime:,1]=-1;M[regime:,2]=t[regime:];As=A/coordinate;Ms=M/coordinate
    def values(z):
     rate=Ms@z;rr=np.maximum(rate,1e-14);prob=-np.expm1(-rr);tail=np.exp(-rr)
     f=float(np.sum(-xlogy(success,prob)+(count-success)*rr))
     derivative=count-success-success*tail/prob
     curvature=success*tail/(prob*prob)
     return f,Ms.T@derivative,Ms.T@(curvature[:,None]*Ms)
    alpha=alpha_max*.5;v=50.;threshold=(t[regime-1]+t[regime])/2 if 0<regime<8 else t[-1] if regime==8 else (0. if domain=='historical' else t[0]/2)
    start=np.array([alpha,v*threshold-alpha,v])*coordinate
    if regime==8:
     alpha=min(alpha_max,-np.log1p(-success.sum()/count.sum()))
     z=np.array([alpha,t[-1]-alpha,1.])*coordinate
    else:
     constraint={'type':'ineq','fun':lambda z:rhs-As@z,'jac':lambda z:-As}
     fits=[]
     for starting_v in [20.,100.,300.]:
      for starting_alpha in [alpha_max*.2,alpha_max*.8]:
       starting_threshold=threshold
       initial=np.array([starting_alpha,starting_v*starting_threshold-starting_alpha,starting_v])*coordinate
       fitted=minimize(lambda zz:(values(zz)[0]/count.sum(),values(zz)[1]/count.sum()),initial,jac=True,method='SLSQP',constraints=constraint,options={'ftol':1e-13,'maxiter':1000})
       if np.min(rhs-As@fitted.x)>-1e-7:fits.append(fitted)
     assert fits,'No feasible convex fit'
     z=min(fits,key=lambda fit:values(fit.x)[0]).x
    f,gradient,hessian=values(z);slack=rhs-As@z;active=np.flatnonzero(slack<1e-6)
    dual=np.zeros(len(rhs))
    best_dual_residual=np.linalg.norm(gradient)
    for size in range(1,min(3,len(active))+1):
     for subset in itertools.combinations(active,size):
      ix=list(subset);lam=np.linalg.lstsq(As[ix].T,-gradient,rcond=None)[0]
      if np.min(lam)<-1e-8:continue
      error=np.linalg.norm(gradient+As[ix].T@lam)
      if error<best_dual_residual:dual[:]=0;dual[ix]=np.maximum(lam,0);best_dual_residual=error
    selected=np.flatnonzero(dual>1e-8)
    if len(selected) and np.max(abs(gradient+As.T@dual))>1e-5:
     def equations(v):
      zz=v[:3];lam=v[3:];ff,gg,HH=values(zz)
      return np.r_[gg+As[selected].T@lam,As[selected]@zz-rhs[selected]]
     def jac(v):
      hh=values(v[:3])[2];aa=As[selected]
      return np.block([[hh,aa.T],[aa,np.zeros((len(aa),len(aa)))]])
     fitted=root(equations,np.r_[z,dual[selected]],jac=jac,tol=1e-10)
     dd=np.zeros(len(rhs));dd[selected]=fitted.x[3:]
     if np.min(dd)>=-1e-8 and np.min(rhs-As@fitted.x[:3])>=-1e-8 and np.max(abs(equations(fitted.x)))<1e-5:
      z=fitted.x[:3];dual=np.maximum(dd,0);f,gradient,hessian=values(z);slack=rhs-As@z
    assert np.min(slack)>-1e-6,(person,condition,domain,regime,'infeasible',slack)
    residual=float(np.max(abs(gradient+As.T@dual)))
    assert residual<.005,(person,condition,domain,regime,'stationarity',residual,z,dual)
    raw=z/coordinate;rate=M@raw;prob=-np.expm1(-np.maximum(rate,0))
    records.append({'regime':regime,'order':['alpha','a','v'],'point':raw.tolist(),'probabilities':prob.tolist(),'nll':f,'dual':dual.tolist(),'scaled_stationarity':residual,'complementarity':float(np.max(abs(dual*slack)))})
   optimum=min(r['nll'] for r in records);best=min(r['regime'] for r in records if r['nll']<=optimum+1e-7)
   answer.append({'participant':person,'condition':condition,'domain':domain,'regimes':records,'winning_regime':best,'global_nll':optimum,'source_nll':source[(person,condition,domain)],'source_gap':source[(person,condition,domain)]-optimum})
 (output/'global_threshold_audit.json').write_text(json.dumps(answer,allow_nan=False))

if __name__=='__main__':
 write_global_certificate(sys.argv[sys.argv.index('--output')+1])
