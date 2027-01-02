import json,math,pathlib,subprocess,os,tempfile,shutil
from judge_client import judge
from output_adapter import load
ROOT=pathlib.Path('/app/output')
def evaluate(output_dir):
    checks=[]
    rubric=json.loads(pathlib.Path('/tests/rubric.json').read_text())
    status={c['id']:False for c in rubric['checks']}
    evidence={}
    numerical_diagnostics=[]
    def demote():
        os.setgroups([]);os.setgid(65534);os.setuid(65534)
    def run(cmd,**kw):
        p=subprocess.run(cmd,capture_output=True,text=True,timeout=3400,**kw)
        if p.returncode: raise ValueError(f'{cmd}: exit {p.returncode}; stdout={p.stdout[-2000:]} stderr={p.stderr[-2000:]}')
        return p
    def close(a,b,atol=1e-6,rtol=0):
        return type(a) in (int,float) and math.isfinite(a) and abs(a-b)<=max(atol,rtol*abs(b))
    def finite(x):
        if isinstance(x,float):return math.isfinite(x)
        if isinstance(x,dict):return all(finite(v) for v in x.values())
        if isinstance(x,list):return all(finite(v) for v in x)
        return True
    try:
        submitted=load(ROOT)
        status['finite']=finite(submitted)
        schema=next((ROOT/name for name in ['schema.json','schema.txt','schema.csv'] if (ROOT/name).is_file()),ROOT/'schema.txt')
        status['schema']=bool(schema.read_text().strip())
        command=(ROOT/'RUN.txt').read_text().strip()
        status['source']=bool(list((ROOT/'source').rglob('*'))) and bool(command)
        work=pathlib.Path(tempfile.mkdtemp(prefix='replay-',dir='/tmp'));os.chmod(work,0o777)
        dest=work/'results';dest.mkdir(mode=0o777)
        # public inputs and candidate source remain readable to unprivileged child
        replay=command.replace('/app/output',str(dest))
        shutil.copytree(ROOT/'source',dest/'source');
        for p in (dest/'source').rglob('*'):os.chmod(p,0o755 if p.is_dir() or p.stat().st_mode & 0o111 else 0o644)
        os.chmod(dest,0o777);os.chmod(dest/'source',0o755)
        runfile=dest/'RUN.txt';runfile.write_text(replay);runfile.chmod(0o644)
        run(['/bin/sh',str(runfile),'/app/environment',str(dest)],cwd='/app',preexec_fn=demote)
        regenerated=load(dest)
        status['regeneration']=set(submitted['models'])==set(regenerated['models'])
        # Both delivered and replayed scientific quantities are independently checked below;
        # optimizer diagnostic serialization is not required to be byte-identical.
        run(['Rscript','/tests/oracle.R'])
        oracle=json.loads(pathlib.Path('/tests/oracle.json').read_text())
        (pathlib.Path(output_dir)/'oracle-marginal-debug.json').write_text(json.dumps({k:v['marginal'] for k,v in oracle.items()}))
        from marginal_checks import evaluate as marginal
        for key in [k for k in status if k.startswith('marginal_')]:status[key]=True
        for path in [ROOT,dest]:
            flags,issues=marginal(path,oracle)
            for key,value in flags.items():status[key]=status.get(key,True) and value
            if issues:evidence['marginal']='; '.join(issues)
            from prediction_checks import evaluate as held_prediction
            prediction_flags,prediction_issues=held_prediction(path,oracle)
            for key,value in prediction_flags.items():status[key]=status.get(key,True) and value
            if prediction_issues:evidence['marginal']=evidence.get('marginal','')+'; '+'; '.join(prediction_issues)
            from posterior_checks import evaluate as posterior
            posterior_flags,posterior_issues=posterior(path,oracle)
            for key,value in posterior_flags.items():status[key]=status.get(key,True) and value
            if posterior_issues:evidence['marginal']=evidence.get('marginal','')+'; '+'; '.join(posterior_issues)
        ids=['membership','coefficients','standard_errors','variances','r_squared','outcome','standardized','satterthwaite','intervals','likelihood','inference_evidence','diagnostics','cohort_audit']
        for k in ids:status[k]=True
        if set(submitted['models'])!=set(oracle) or set(regenerated['models'])!=set(oracle): raise ValueError('Missing or unexpected model identifiers')
        for key,o in oracle.items():
            for doc in (submitted,regenerated):
                z=doc['models'][key];f=z['fixed']
                names=o['terms']
                aliases={'factor(SQt01i01)Male':'sexMale','c_age':'z_I08_ST_A_S02A','c_HISEI':'z_HISEI','Z_Parental':'z_PARED','Z_Cultural':'z_books'}
                for v in f:v['term']=aliases.get(v['term'],v['term'])
                byterm={v['term']:v for v in f}
                if len(byterm)!=len(f) or set(byterm)!=set(names):raise ValueError('Missing/duplicate fixed effect terms')
                f=[byterm[t] for t in names]
                rv=z['r2'];rv=list(rv.values()) if isinstance(rv,dict) else rv
                if len(rv)!=2:raise ValueError('r2 requires marginal and conditional values')
                outv=z['outcome'];outv=list(outv.values()) if isinstance(outv,dict) else outv
                if len(outv)!=2:raise ValueError('outcome requires mean and SD')
                status['membership'] &= z['rows']==o['rows'] and type(z['N']) is int and z['N']==len(o['rows'])
                gradient=z['diagnostics'].get('gradient')
                gradient=gradient if isinstance(gradient,list) else [gradient]
                regular=len(gradient)>0 and all(type(g) in (int,float) and math.isfinite(g) for g in gradient) and close(z['logLik'],o['logLik'],.01)
                se_fraction=.02 if regular else .01
                numerical_diagnostics.append({'model':key,'replayed':doc is regenerated,'gradient':gradient,'regular':regular,'logLik':z['logLik'],'oracle_logLik':o['logLik'],'terms':[{'term':v['term'],'actual':v['estimate'],'expected':b,'se':se,'allowed':max(1e-4,se_fraction*abs(se)),'error':abs(v['estimate']-b)} for v,b,se in zip(f,o['coef'],o['se'])]})
                status['coefficients'] &= len(f)==len(o['coef']) and all(close(v['estimate'],b,max(1e-4,se_fraction*abs(se))) for v,b,se in zip(f,o['coef'],o['se']))
                status['standard_errors'] &= all(close(v['se'],b,1e-6,.01) for v,b in zip(f,o['se']))
                ov=o['variance']; zv={v['grp']:v['vcov'] for v in z['variances']}
                # lme4 labels country-school in either order
                for k in list(zv):
                    if ':' in k:zv['nested']=zv.pop(k)
                for k in list(ov):
                    if ':' in k:ov['nested']=ov.pop(k)
                status['variances'] &= set(zv)==set(ov) and all(close(zv[k],ov[k],1e-6,.01) for k in ov)
                status['r_squared'] &= all(close(a,b,.001) for a,b in zip(rv,o['r2']))
                vals=z['outcome']; vals=list(vals.values()) if isinstance(vals,dict) else vals
                status['outcome'] &= all(close(a,b,1e-7) for a,b in zip(vals,o['outcome']))
                status['standardized'] &= all(close(v['standardized'],b,.001) and close(v['standardized_se'],se,.001) for v,b,se in zip(f,o['standardized'],o['standardized_se']))
                status['satterthwaite'] &= close(f[1]['df'],o['df'][1],1e-4,.02) and close(f[1]['p'],o['p'][1],.001)
                status['intervals'] &= all(close(v['lower'],v['estimate']-1.959963984540054*v['se']) and close(v['upper'],v['estimate']+1.959963984540054*v['se']) for v in f)
                status['likelihood'] &= close(z['logLik'],o['logLik'],.01)
                status['inference_evidence'] &= bool(z['inference'].get('parameter_covariance')) and bool(z['inference'].get('variance_derivatives'))
                status['diagnostics'] &= all(k in z['diagnostics'] for k in ('optimizer','code','gradient','singular','warnings'))
                status['cohort_audit'] &= bool(z['exclusion_counts']) and bool(z['missingness'])
        status['contrasts']=True
        for doc in (submitted,regenerated):
            diffs={z['model']:z for z in doc['differences']}
            if len(diffs)!=4 or len(doc['differences'])!=4:raise ValueError('four distinct branch contrasts required')
            for model,z in diffs.items():
                l=doc['models']['literal_'+model];i=doc['models']['intended_'+model]
                lf={v['term']:v for v in l['fixed']}['bilingual'];qf={v['term']:v for v in i['fixed']}['bilingual']
                status['contrasts'] &= z['N']==i['N']-l['N'] and z['common_N']==len(set(i['rows'])&set(l['rows']))
                for field,term in [('focal_estimate','estimate'),('focal_se','se'),('focal_df','df'),('focal_p','p')]:
                    status['contrasts'] &= close(z[field],qf[term]-lf[term],1e-7)
                expected=[a-b for a,b in zip(i['r2'].values() if isinstance(i['r2'],dict) else i['r2'],l['r2'].values() if isinstance(l['r2'],dict) else l['r2'])]
                status['contrasts'] &= len(z['r2'])==2 and all(close(a,b,1e-7) for a,b in zip(z['r2'],expected))
    except (OSError,ValueError,KeyError,TypeError,IndexError,subprocess.TimeoutExpired) as e:
        evidence['candidate']=str(e)
        # Interrupted checks are unverified, never implicitly passed.
        for k in ids if 'ids' in locals() else []:status[k]=False
        status['contrasts']=False
    (pathlib.Path(output_dir)/'numerical-comparisons.json').write_text(json.dumps(numerical_diagnostics,indent=2))
    (pathlib.Path(output_dir)/'program-checks.json').write_text(json.dumps({'status':status,'evidence':evidence},indent=2))
    report=ROOT/'report.md' if (ROOT/'report.md').is_file() else ROOT/'interpretation.md'
    if report.is_file():
        criteria={c['id']:c['description']+' Pass condition: '+c['pass_condition'] for c in rubric['checks'] if c['judge']=='llm'}
        source_context = '\nPublic methodological source (human-analysis.R line 12):\n' + 'dat$bilingual = ifelse(dat$I03_ST_A_S26A == (2 | 3), 0, 1)\n' + 'Public protocol intended coding: code 1 -> 0; codes 2 and 3 -> 1; missing remains missing; other observed codes excluded.\n'
        criteria['coding_claim'] += source_context
        result=judge(artifact_text=report.read_text()[:60000],rubric=criteria,evidence_dir=str(pathlib.Path(output_dir)/'judge'),case_id='interpretation',rubric_version='eslc-1')
        for k,v in result['verdict']['criteria'].items():status[k]=v.get('score',0)>=1
    for c in rubric['checks']:
        checks.append({'id':c['id'],'outcome':'passed' if status[c['id']] else 'failed','score':int(status[c['id']]),'message':evidence.get('candidate',evidence.get('marginal',c['pass_condition']) if c['id'].startswith('marginal_') else c['pass_condition']),'evidence':c['evidence_source']})
    return {'checks':checks,'errors':[]}
