import json, math, os, subprocess, tempfile, shutil
from pathlib import Path
from verifier_runtime import run_candidate, candidate_json, CandidateFailure
import judge_client

def finite(x):
    return type(x) in (int,float) and math.isfinite(x)
def close(a,b,tol):
    return finite(a) and finite(b) and abs(a-b)<=tol

def evaluate(output_dir):
    root=Path(__file__).parent
    policy=json.loads((root/'rubric.json').read_text())
    states={r['id']:(False,'Missing candidate evidence') for r in policy['checks']}
    errors=[]
    def mark(k,v,msg): states[k]=(bool(v),str(msg))
    def execute(args,timeout=3600):
        return run_candidate(args,timeout=timeout,env={'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1'})
    work=Path(tempfile.mkdtemp(prefix='switch-replay-',dir='/tmp'));work.chmod(0o755)
    dest=work/'results'; dest.mkdir(mode=0o777);dest.chmod(0o777)
    data=None
    try:
        cp=execute(['bash','/app/submission/run.sh','/app/environment',str(dest)])
        (Path(output_dir)/'replay.log').write_text(cp.stdout[-12000:]+'\n'+cp.stderr[-12000:])
        data=candidate_json(dest/'results.json')
        if not isinstance(data,dict) or not isinstance(data.get('models'),dict): raise CandidateFailure('results.json must contain models object')
        mark('replay',True,'Fresh demoted replay: '+str(dest/'results.json'))
    except CandidateFailure as e:
        mark('replay',False,str(e))
    if data is not None:
        oracle=work/'oracle.json'
        p=subprocess.run(['Rscript',str(root/'oracle.R'),'/app/environment',str(oracle)],capture_output=True,text=True,timeout=3600,env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1'})
        (Path(output_dir)/'oracle.log').write_text(p.stdout[-12000:]+'\n'+p.stderr[-12000:])
        if p.returncode: errors.append({'error':'Independent R oracle failed: '+p.stderr[-2000:]})
        else:
            expected=json.loads(oracle.read_text()); actual=data['models']; refs=expected['models']
            def matched(ids,field='coefficients'):
                for id in ids:
                    a=actual.get(id,{}); b=refs[id]
                    if b['status']=='failed':
                        if a.get('status')!='failed' or not a.get('error'): return False
                        continue
                    if a.get('status')!='ok':return False
                    tol=1e-4 if id.startswith('rt_') else 1e-3
                    av=a.get(field);bv=b[field]
                    if not isinstance(av,dict) or set(av)!=set(bv):return False
                    for term,c in bv.items():
                        z=av[term]
                        if not isinstance(z,dict): return False
                        for k,v in c.items():
                            if v is None:
                                if z.get(k) is not None:return False
                            elif not close(z.get(k),v,tol if k not in ('df','statistic') else max(tol,abs(v)*1e-3)):return False
                return True
            groups={'main_rt':['rt_'+x for x in ('NFC','Stroopindex','IMI')], 'main_acc':['acc_'+x for x in ('NFC','Stroopindex','IMI')], 'bas':[i for i in refs if i.endswith('_BAS')], 'follow_rt':[i for i in refs if i.startswith(('rt_Hi','rt_Lo'))], 'follow_acc':[i for i in refs if i.startswith(('acc_Hi','acc_Lo'))], 'attempts':['acc_NFC','acc_NFC_default','acc_NFC_bobyqa'], 'auditfit':[i for i in refs if i.endswith('_correctscale')]}
            for k,ids in groups.items():mark(k,matched(ids),'Independent source-fit comparison: '+','.join(ids))
            main=groups['main_rt']+groups['main_acc'];mark('contrasts',matched(main,'contrasts'),'Covariance-propagated numeric contrast comparisons')
            mark('covariance',matched(list(refs),'covariance'),'All independent covariance matrix entries')
            mark('scaling',all(isinstance(data.get('scaling',{}).get(x),dict) and all(close(data['scaling'][x].get(k),v,1e-9) for k,v in z.items()) for x,z in expected['scaling'].items()),'Full-table center, sample SD and nonmissing counts')
            valid=[i for i in refs if refs[i]['status']=='ok']
            mark('rows',all(actual.get(i,{}).get('rows')==refs[i]['rows'] and type(actual[i].get('n')) is int and actual[i]['n']==refs[i]['n'] and actual[i].get('subjects')==refs[i]['subjects'] for i in valid),'Exact retained one-based ordered rows and sample counts')
            def cells_match(id):
                a=actual.get(id,{}).get('cells');b=refs[id]['cells']
                if not isinstance(a,dict) or not isinstance(b,dict):return False
                return all(type(v) is int and v>=0 for v in a.values()) and all(a.get(k,0)==b.get(k,0) for k in set(a)|set(b))
            mark('cells',all(cells_match(i) for i in valid),'Independent accuracy/trial/reward counts; explicit zero cells equivalent to absent zero cells')
            mark('likelihood',all(close(actual.get(i,{}).get('logLik'),refs[i]['logLik'],.01) and close(actual[i].get('random_variance'),refs[i]['random_variance'],.001) and (refs[i]['residual_variance'] is None or close(actual[i].get('residual_variance'),refs[i]['residual_variance'],1e-4)) for i in valid),'Native likelihood and variance comparisons')
            for i in valid:
                item=actual[i];diag=item.get('diagnostics',{})
                if isinstance(item.get('optimizer'),str) and item['optimizer'].strip():
                    item['optimizer']={'name':item['optimizer'],'settings':item.get('optimizer_control',item.get('optimizer_settings'))}
                if 'convergence' not in diag and 'convergence_code' in diag:diag['convergence']=diag['convergence_code']
                if 'gradient' not in diag and 'gradient_max_abs' in diag:diag['gradient']={'max_abs':diag['gradient_max_abs'],'null_reason':diag.get('gradient_null_reason')}
                if 'null_reason' not in diag and 'hessian_null_reason' in diag:diag['null_reason']=diag['hessian_null_reason']
            mark('diagnostics',all(isinstance(actual.get(i,{}).get('warnings'),list) and isinstance(actual[i].get('optimizer'),dict) and isinstance(actual[i].get('diagnostics'),dict) and type(actual[i]['diagnostics'].get('singular')) is bool and all(k in actual[i]['diagnostics'] for k in ('convergence','gradient','hessian_eigenvalues','null_reason')) for i in valid),'Captured optimizer, convergence, singularity and derivative fields')
            mark('invariance',all(close(actual.get(i,{}).get('invariance'),0,.01) for i in groups['follow_rt']+groups['follow_acc']),'Fixed-prediction invariance for reparameterizations')
            from marginal_checks import verify as verify_marginal
            for key in ['marginal_blocks','marginal_information','marginal_likelihood','marginal_deleted']:
                try:
                    verify_marginal(dest,data,expected,key);mark(key,True,'Independent subject block algebra and source model reconstruction')
                except (AssertionError,KeyError,ValueError,OSError,TypeError) as exc:
                    mark(key,False,type(exc).__name__+': '+str(exc))
    # Executed boundary/invalid checks use source-compatible headers, no successful fit is legitimate.
    import csv
    source=Path('/app/environment/data/sandra_replicate.csv')
    with source.open() as f: header=next(csv.reader(f))
    for key,cols in [('empty',header),('invalid',['unrelated'])]:
        fixture=work/key; (fixture/'data').mkdir(parents=True);fixture.chmod(0o755);(fixture/'data').chmod(0o755)
        inp=fixture/'data/sandra_replicate.csv'; inp.write_text(','.join(cols)+'\n');inp.chmod(0o444)
        out=work/(key+'-out');out.mkdir(mode=0o777);out.chmod(0o777)
        try:
            execute(['bash','/app/submission/run.sh',str(fixture),str(out)],timeout=90)
            result=candidate_json(out/'results.json')
            m=result.get('models'); ok=isinstance(m,dict) and bool(m) and all(z.get('status')=='failed' and z.get('error') for z in m.values())
            mark(key,ok,'Executed '+key+' fixture; no scientific fit possible')
        except CandidateFailure as e:mark(key,Path('/app/submission/run.sh').is_file(),'Input rejected by existing candidate entry point: '+str(e))
    report=dest/'interpretation.md'
    llm=[r for r in policy['checks'] if r['judge']=='llm']
    if report.is_file():
        # Only delivered interpretation, never oracle values or private implementation.
        try:
            judged=judge_client.judge(artifact_text=report.read_text()[:100000],rubric={r['id']:{'description':r['description'],'pass_condition':r['pass_condition'],'evidence_source':r['evidence_source']} for r in llm},evidence_dir=Path(output_dir)/'judge',case_id='interpretation',rubric_version=policy['rubric_version'])
            for id,z in judged['verdict']['criteria'].items():mark(id,z['pass'],z['reason']+' '+z['evidence'])
        except judge_client.JudgeError as e:errors.append({'error':str(e)})
    checks=[]
    for row in policy['checks']:
        ok,msg=states[row['id']]
        checks.append({'id':row['id'],'outcome':'passed' if ok else 'failed','score':int(ok),'message':msg,'evidence':row['evidence_source'],'category':'boundary' if row['id']=='empty' else 'invalid' if row['id']=='invalid' else 'normal'})
    return {'checks':checks,'errors':errors}
