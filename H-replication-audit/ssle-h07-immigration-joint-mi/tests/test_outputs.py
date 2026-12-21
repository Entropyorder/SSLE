import csv,json,os,pathlib,subprocess,tempfile
import numpy as np
import pytest
P=pathlib.Path('/app/results')
def table(p):
    with open(p,newline='') as f: rows=list(csv.DictReader(f))
    if pathlib.Path(p).name in ['pooled.csv','pool_covariances.csv']:
        for r in rows:
            r['model']={'imp_pooled_weighted':'weighted','imp_pooled_unweighted':'unweighted'}.get(r.get('model'),r.get('model'))
            if 'convention' in r:r['convention']={'barnard_rubin':'finite','barnard_rubin1999':'finite','finite_barnard_rubin':'finite','finite_df_barnard_rubin':'finite','rubin1987':'large','large_rubin1987':'large','large_sample_rubin1987':'large'}.get(r['convention'],r['convention'])
    aliases={'likelihood.csv':{'logdetXVX':'logdetXtViX','rVr':'quadratic','reml_criterion':'reconstructed_REML','lme4_reml_criterion':'fit_REML'},'completion_integrity.csv':{'n_filled':'filled','n_unresolved':'unresolved'}}
    for r in rows:
        for old,new in aliases.get(pathlib.Path(p).name,{}).items():
            if old in r and new not in r:r[new]=r[old]
        if pathlib.Path(p).name=='likelihood.csv' and 'constant' not in r and 'n' in r and 'p' in r:r['constant']=str((float(r['n'])-float(r['p']))*np.log(2*np.pi))
    if pathlib.Path(p).name=='selection.csv':
        for r in rows:
            if r['selected'].lower() in ['0','1','false','true']:r['selected']='TRUE' if r['selected'].lower() in ['1','true'] else 'FALSE'
    if pathlib.Path(p).name=='contrasts.csv':
        for r in rows:
            if 'comparison' in r:
                r['comparison']=r['comparison'].replace('_minus_',' minus ')
                mapping={}
                for w in ['weighted','unweighted']:
                    mapping[f'full_vs_small_{w}']=f'full_{w} minus small_{w}'
                    mapping[f'mi_vs_small_{w}']='MI minus small '+w
                for sample in ['full','small']:mapping[f'weights_on_off_{sample}']=f'{sample}_weighted minus {sample}_unweighted'
                r['comparison']=mapping.get(r['comparison'],r['comparison'])
                for w in ['weighted','unweighted']:
                    if r['comparison'] in [f'imp_pooled_{w} minus small_{w}',f'pooled_{w} minus small_{w}']:r['comparison']='MI minus small '+w
                for w in ['weighted','unweighted']:
                    if r['comparison']==f'small_{w} minus full_{w}':
                        r['comparison']=f'full_{w} minus small_{w}';r['difference']=str(-float(r['difference']))
            if 'comparison' not in r and 'model_a' in r and 'model_b' in r:
                a,b=r['model_a'],r['model_b']
                if a.startswith('small_') and b.startswith('full_'):
                    a,b=b,a;r['difference']=str(-float(r['difference']))
                r['comparison']=('MI minus small '+a.removeprefix('imp_pooled_')) if a.startswith('imp_pooled_') and b.startswith('small_') else a+' minus '+b
    if pathlib.Path(p).name=='completion_integrity.csv':
        for r in rows:r['imputation']=r['imputation'].removeprefix('imp')
    return rows
def indexed(rows,keys):
    d={tuple(r[k] for k in keys):r for r in rows}
    assert len(d)==len(rows),'duplicate identifiers'
    return d
def compare(actual,expected,keys,fields,rtol=.001,atol=1e-6):
    a=indexed(actual,keys);b=indexed(expected,keys);assert a.keys()==b.keys()
    for k,r in b.items():
        for f in fields:
            if f=='dfcom' and r.get('convention')=='large' and a[k].get(f,'')=='':continue
            if r[f]=='':assert a[k][f]==''
            else:
                x=float(a[k][f]);y=float(r[f]);assert np.isfinite(x);assert np.isclose(x,y,rtol=rtol,atol=atol),(k,f,x,y)
def run(cmd,timeout=2400,demote=False):
    def restrict():
        os.setgroups([]);os.setgid(65534);os.setuid(65534)
    return subprocess.run(cmd,capture_output=True,text=True,timeout=timeout,preexec_fn=restrict if demote and os.getuid()==0 else None,env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'})
@pytest.fixture(scope='session')
def oracle():
    p=pathlib.Path(tempfile.mkdtemp(prefix='oracle-',dir='/tmp'))
    r=run(['Rscript','/tests/oracle.R',str(p)])
    assert r.returncode==0,('Independent oracle failed',r.returncode,r.stdout[-3000:],r.stderr[-6000:])
    return p
@pytest.fixture(scope='session')
def replay():
    if not pathlib.Path('/app/submission/run.sh').is_file():
        return None
    root=pathlib.Path(tempfile.mkdtemp(prefix='candidate-',dir='/tmp'));os.chmod(root,0o777)
    out=root/'fresh';out.mkdir(mode=0o777);os.chmod(out,0o777)
    try:r=run(['/app/submission/run.sh','/app/environment/data',str(out)],demote=True)
    except (OSError,subprocess.TimeoutExpired) as e:pytest.fail('Candidate launcher failed: '+str(e))
    assert r.returncode==0,('candidate replay',r.returncode,r.stdout[-3000:],r.stderr[-6000:])
    return out
@pytest.mark.parametrize('location',['delivered','replayed'])
def test_fixed_effects(location,replay,oracle,record_property):
    record_property('category','normal');p=P if location=='delivered' else replay
    assert replay is not None, 'missing runnable source'
    compare(table(p/'coefficients.csv'),table(oracle/'cc.csv'),['model','term'],['estimate','se','t'])
@pytest.mark.parametrize('location',['delivered','replayed'])
def test_covariance(location,replay,oracle,record_property):
    record_property('category','normal');p=P if location=='delivered' else replay
    assert replay is not None, 'missing runnable source'
    compare([r for r in table(p/'covariances.csv') if r['kind']=='fit'],table(oracle/'vv.csv'),['model','term','term2'],['value'],.002,1e-8)
@pytest.mark.parametrize('name,fields',[('pooled',['estimate','se','riv','lambda','fmi','df','dfcom','p','lower','upper']),('pool_covariances',['value'])])
def test_pooling(name,fields,replay,oracle,record_property):
    record_property('category','normal');keys=['model','term','convention'] if name=='pooled' else ['model','term','term2','kind'];expected=table(oracle/('pp.csv' if name=='pooled' else 'mm.csv'))
    assert replay is not None, 'missing runnable source'
    for p in (P,replay):compare(table(p/(name+'.csv')),expected,keys,fields,.002,1e-8)
def test_samples(replay,oracle,record_property):
    record_property('category','normal')
    assert replay is not None, 'missing runnable source'
    for p in (P,replay):
        compare(table(p/'fits.csv'),table(oracle/'ss.csv'),['model'],['n','countries','sigma2','tau2','reml','dfcom'])
        a=indexed(table(p/'selection.csv'),['model','row']);b=indexed(table(oracle/'sel.csv'),['model','row']);assert a.keys()==b.keys();assert all(a[k]['selected']==v['selected'] for k,v in b.items())
def test_likelihood(replay,oracle,record_property):
    record_property('category','normal')
    assert replay is not None, 'missing runnable source'
    for p in (P,replay):
        rows=table(p/'likelihood.csv');assert len(rows)==14
        compare(rows,table(oracle/'lik.csv'),['model'],['logdetV','logdetXtViX','quadratic','constant','reconstructed_REML','fit_REML'],.002,.05)
        for r in rows:
            assert abs(float(r['criterion_error']))<.05
            assert np.isclose(float(r['criterion_error']),float(r['reconstructed_REML'])-float(r['fit_REML']),atol=1e-7)
            assert np.isclose(float(r['reconstructed_REML']),sum(float(r[k]) for k in ['logdetV','logdetXtViX','quadratic','constant']),atol=1e-6)
            assert float(r['max_beta_error'])<.002
            assert float(r['max_cov_error'])<.002
        compare([r for r in table(p/'covariances.csv') if r['kind']=='block_reconstruction'],table(oracle/'vv.csv'),['model','term','term2'],['value'],.002,1e-8)
def test_completion(replay,oracle,record_property):
    record_property('category','normal')
    assert replay is not None, 'missing runnable source'
    for p in (P,replay):
        rows=table(p/'completion_integrity.csv');compare(rows,table(oracle/'integrity.csv'),['imputation','variable'],['mismatches','observed_changes','filled','unresolved'],0,0);assert len(rows)>=5*23;assert {r['imputation'] for r in rows}==set('12345')
        assert all(int(r['mismatches'])==0 and int(r['observed_changes'])==0 for r in rows)
        assert (p/'imputation_metadata.txt').read_text().strip()
        assert table(p/'lineage.csv');assert table(p/'country_samples.csv');assert table(p/'missingness.csv')
        wanted=table(oracle/'contrasts.csv');keys={(x['comparison'],x['term']) for x in wanted}
        actual=[x for x in table(p/'contrasts.csv') if (x['comparison'],x['term']) in keys]
        compare(actual,wanted,['comparison','term'],['difference'])
def test_documentation(record_property):
    record_property('category','normal')
    assert (P/'audit.md').read_text().strip()
    for name in ['manifest','versions','coding','source_pool']:assert json.loads((P/(name+'.json')).read_text())
def test_invalid_cli(record_property):
    record_property('category','invalid')
    assert pathlib.Path('/app/submission/run.sh').is_file()
    r=run(['/app/submission/run.sh','/tmp/does-not-exist-input','/tmp/invalid-out'],timeout=60,demote=True)
    assert r.returncode!=0,(r.returncode,r.stdout,r.stderr)
def test_empty_input_rejection(record_property):
    record_property('category','boundary')
    # Execute delivered analysis entry point on empty input directory: no silently reused outputs.
    assert pathlib.Path('/app/submission/run.sh').is_file()
    root=pathlib.Path(tempfile.mkdtemp(dir='/tmp'));os.chmod(root,0o777);empty=root/'empty';empty.mkdir(mode=0o755)
    r=run(['/app/submission/run.sh',str(empty),str(root/'out')],timeout=60,demote=True)
    assert r.returncode!=0 and not (root/'out'/'coefficients.csv').exists()

@pytest.mark.parametrize('kind',['spectrum','direction','directional','blocks','leave_mean','leave_covariance','leave_functional'])
def test_joint_imputation_audit(replay,oracle,record_property,kind):
 record_property('category','normal');assert replay is not None
 from joint_mi_checks import check
 for root in [P,replay]:check(root,oracle,kind)
