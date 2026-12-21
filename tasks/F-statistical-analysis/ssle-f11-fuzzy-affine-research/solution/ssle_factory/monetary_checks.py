"""Scientific checks accepting equivalent loading/ellipse/limit certificates."""
import math
import numpy as np

ARRAYS=('identified_sd','wald_sd','rate_dose','wald_rate_dose')


def number(x):
    try:return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
    except OverflowError:return False


def close(a,b,*,cov=False):
    if isinstance(b,str):return isinstance(a,str) and a==b
    return number(a) and number(b) and abs(a-b)<=(1e-10 if cov else 1e-7)+1e-5*abs(b)


def same(a,b,*,cov=False):
    if isinstance(b,bool) or b is None:return type(a) is type(b) and a==b
    if isinstance(b,int):return number(a) and a==b
    if isinstance(b,(int,float)):return close(a,b,cov=cov)
    if isinstance(b,str):return a==b
    if isinstance(b,list):return isinstance(a,list) and len(a)==len(b) and all(same(x,y,cov=cov) for x,y in zip(a,b))
    if isinstance(b,dict):return isinstance(a,dict) and all(k in a and same(a[k],v,cov=cov) for k,v in b.items())
    return False


def index(rows,keys,reference=None):
    if not isinstance(rows,list):return {}
    out={}
    try:
        for row in rows:
            if not isinstance(row,dict):return {}
            if any((type(row.get(k)) is not int if k=='horizon' else not isinstance(row.get(k),str)) for k in keys):return {}
            key=tuple(row[k] for k in keys)
            if key in out:return {}
            out[key]=row
        if reference is not None and set(out)!=set(reference):return {}
        return out
    except (KeyError,TypeError):return {}


def array(value,shape):
    try:
        a=np.asarray(value,dtype=object)
        if a.shape!=shape or not all(number(x) for x in a.flat):return None
        return a.astype(float)
    except (ValueError,TypeError):return None


def _loading(value,C):
    A=array(value,(2,2))
    if A is None:return None
    tolerance=1e-8*max(1.,float(np.max(np.abs(C))))
    if not np.allclose(A@A.T,C,atol=tolerance,rtol=1e-7):return None
    if min(A[0,0],A[0,1],-A[1,0],A[1,1]) < -tolerance:return None
    return A


def _ellipse(value,beta,V,radius):
    w=array(value,(len(beta),))
    if w is None:return None
    delta=w-beta
    if radius==0:return w if np.allclose(delta,0,atol=1e-8,rtol=0) else None
    inverse=np.linalg.pinv(V,rcond=1e-12)
    if not np.allclose(V@inverse@delta,delta,atol=1e-7,rtol=1e-6):return None
    return w if delta@inverse@delta<=radius*radius+1e-5 else None


def _sample(candidate,ref):
    if not isinstance(candidate,dict):return False
    if any(candidate.get(k)!=ref[k] for k in ('n','first_month','last_month','candidate_count')):return False
    months=candidate.get('included_months',[])
    return isinstance(months,list) and all(isinstance(x,str) for x in months) and len(months)==len(set(months)) and set(months)==set(ref['included_months'])


def _certificate(row,reference,beta,V,C,radius,dose=None):
    A=_loading(row.get('loading'),C)
    if A is None:return False
    w=_ellipse(row.get('coefficient_witness'),beta,V,radius)
    if w is None:return False
    j=0 if reference['shock']=='policy' else 1;a=A[:,j]
    value=reference['value']
    if dose is None:return close(float(w@a),value)
    if row.get('attained') is True:
        return number(value) and a[0]>1e-12 and close(float(dose*(w@a)/a[0]),value)
    if row.get('attained') is not False or abs(a[0])>1e-8:return False
    limit=float(w@a)
    if not close(row.get('numerator_limit'),limit):return False
    if isinstance(value,str):
        if (value=='pos_inf' and limit<=1e-10) or (value=='neg_inf' and limit>=-1e-10):return False
    else:
        # A finite non-attained cancellation requires a sequence agreeing with
        # that limit; it is not enough to divide by an arbitrarily small rate.
        if abs(limit)>1e-8:return False
    sequence=row.get('approach_loadings')
    if not isinstance(sequence,list) or len(sequence)<3 or len(sequence)>32:return False
    rates=[];distances=[];ratios=[]
    for item in sequence:
        B=_loading(item,C)
        if B is None or B[0,j]<=0:return False
        rates.append(float(B[0,j]));distances.append(float(np.linalg.norm(B-A)))
        ratios.append(float(dose*(w@B[:,j])/B[0,j]))
    if not all(b<a for a,b in zip(rates,rates[1:])) or not all(b<a for a,b in zip(distances,distances[1:])):return False
    if isinstance(value,str):
        sign=1 if value=='pos_inf' else -1
        return all(sign*b>sign*a for a,b in zip(ratios,ratios[1:])) and sign*ratios[-1]>0
    return abs(ratios[-1]-value)<=max(1e-5,abs(ratios[0]-value)/10)


def scientific_checks(results,diagnostics,expected):
    """Return named independent unit outcomes for C01..C16 and C21.

    A broken reference raises. Malformed submissions lose the affected units;
    they are never imported or executed by this function.
    """
    R=expected['results'];D=expected['diagnostics'];B=R['baseline'];J=R['joint_summary']
    if R['schema']!='ssle-monetary-results-v1' or len(B['responses'])!=50:raise RuntimeError('Invalid trusted monetary fixture')
    C=np.asarray(D['moment']['covariance']);dose=D['moment']['rate_dose']
    if not isinstance(results,dict):results={}
    if not isinstance(diagnostics,dict):diagnostics={}
    b=results.get('baseline',{});b=b if isinstance(b,dict) else {}
    joint=results.get('joint_summary',{});joint=joint if isinstance(joint,dict) else {}
    wanted=index(B['responses'],('outcome','horizon'));provided=index(b.get('responses'),('outcome','horizon'),wanted)
    checks={f'C{i:02d}':[] for i in range(1,17)}
    for key,ref in wanted.items():
        row=provided.get(key,{})
        checks['C01'].append(_sample(row.get('sample'),ref['sample']))
        checks['C03'].extend([same(row.get('beta'),ref['beta']),same(row.get('design'),ref['design'])])
        checks['C05'].append(same(row.get('hac_cov'),ref['hac_cov'],cov=True) and type(row.get('bandwidth')) is int and row['bandwidth']==ref['bandwidth'])
        raw=row.get('rawrate_only',{});raw=raw if isinstance(raw,dict) else {}
        checks['C04'].append(all(close(raw.get(k),ref['rawrate_only'][k]) for k in ('beta','sd_response')))
        checks['C06'].append(all(close(raw.get(k),ref['rawrate_only'][k],cov=True) for k in ('hac_variance','sd_variance')))
    checks['C01'].extend([_sample(b.get('sample_audit'),B['sample_audit']),_sample(joint.get('sample'),J['sample'])])
    checks['C03'].append(same(joint.get('beta'),J['beta']))
    checks['C07'].extend([same(joint.get('hac_cov'),J['hac_cov'],cov=True),same(joint.get('design'),J['design'])])
    wald=diagnostics.get('wald',{});wald=wald if isinstance(wald,dict) else {}
    checks['C07'].extend(close(wald.get(k),D['wald'][k]) for k in ('radius_2','radius_4','level'))
    audit=b.get('aggregation_audit',{});audit=audit if isinstance(audit,dict) else {}
    wa=index(B['aggregation_audit']['months'],('month',));pa=index(audit.get('months'),('month',),wa)
    for key,ref in wa.items():checks['C02'].append(same(pa.get(key),ref))
    checks['C02'].extend(audit.get(k)==B['aggregation_audit'][k] for k in ('event_count','month_count','no_event_month_count'))
    moment=diagnostics.get('moment',{});moment=moment if isinstance(moment,dict) else {}
    checks['C04'].extend([same(moment.get('covariance'),D['moment']['covariance'],cov=True),
                          same(moment.get('mean'),D['moment']['mean']),close(moment.get('rate_dose'),dose),
                          moment.get('paired_n')==D['moment']['paired_n']])
    all_domains=True
    for name in ARRAYS:
        desired=index(D[name],('outcome','horizon','shock','bound'))
        submitted=index(diagnostics.get(name),('outcome','horizon','shock','bound'),desired)
        all_domains &= bool(submitted)
        numeric_id={'identified_sd':'C09','wald_sd':'C08','rate_dose':'C13','wald_rate_dose':'C14'}[name]
        for key,ref in desired.items():
            row=submitted.get(key,{})
            checks[numeric_id].append(close(row.get('value'),ref['value']))
            base=wanted[key[:2]];beta=np.asarray(base['beta']);V=np.asarray(base['hac_cov'])
            radius=D['wald']['radius_2'] if name in ('wald_sd','wald_rate_dose') else 0.
            try:valid=_certificate(row,ref,beta,V,C,radius,dose if name in ('rate_dose','wald_rate_dose') else None)
            except (TypeError,ValueError,KeyError,IndexError,OverflowError,np.linalg.LinAlgError):valid=False
            if name in ('identified_sd','wald_sd'):checks['C12'].append(valid)
            elif isinstance(ref['value'],str) or not ref['attained']:checks['C16'].append(valid)
            else:checks['C15'].append(valid)
    region=diagnostics.get('region',{});region=region if isinstance(region,dict) else {}
    checks['C10'].append(same(region.get('rate_share_interval'),D['region']['rate_share_interval']))
    ends=region.get('endpoint_loadings',[])
    if isinstance(ends,list) and len(ends)==2:
        rate_shares=[]
        for value in ends:
            A=_loading(value,C)
            if A is None:break
            rate_shares.append(float(A[0,0]**2/C[0,0]))
        checks['C10'].append(len(rate_shares)==2 and np.allclose(sorted(rate_shares),D['region']['rate_share_interval'],rtol=1e-6,atol=1e-8))
    else:checks['C10'].append(False)
    pattern=diagnostics.get('joint_pattern',{});pattern=pattern if isinstance(pattern,dict) else {}
    for key in ('feasible_rate_share_intervals','weakly_compatible_at_point','strictly_compatible_at_point',
                'uniform_angle_mass','uniform_rate_share_mass','joint_wald_robust'):
        checks['C11'].append(same(pattern.get(key),D['joint_pattern'][key]))
    example=pattern.get('example_loading')
    if D['joint_pattern']['weakly_compatible_at_point']:
        A=_loading(example,C);fit=np.asarray(J['beta']).reshape(2,2)@A if A is not None else None
        checks['C11'].append(fit is not None and max(fit[0,0],fit[1,0],-fit[0,1],-fit[1,1])<=1e-7)
    else:checks['C11'].append(example is None)
    wp=index(D['joint_pattern']['worst_margins'],('outcome','shock'))
    sp=index(pattern.get('worst_margins'),('outcome','shock'),wp)
    for key,ref in wp.items():
        row=sp.get(key,{});A=_loading(row.get('loading'),C)
        witness=_ellipse(row.get('coefficient_witness'),np.asarray(J['beta']),np.asarray(J['hac_cov']),D['wald']['radius_4'])
        j=0 if key[0]=='us_rgdp' else 1;k=0 if key[1]=='policy' else 1;sign=-1 if k==0 else 1
        attained= A is not None and witness is not None and close(sign*float(witness[2*j:2*j+2]@A[:,k]),ref['margin'])
        checks['C12'].append(attained and close(row.get('margin'),ref['margin']))
    counter=pattern.get('counterexample')
    if D['joint_pattern']['joint_wald_robust']:
        checks['C12'].append(counter is None)
    elif (isinstance(counter,dict) and isinstance(counter.get('outcome'),str) and
          isinstance(counter.get('shock'),str) and (counter['outcome'],counter['shock']) in wp):
        A=_loading(counter.get('loading'),C)
        witness=_ellipse(counter.get('coefficient_witness'),np.asarray(J['beta']),np.asarray(J['hac_cov']),D['wald']['radius_4'])
        j=0 if counter['outcome']=='us_rgdp' else 1;k=0 if counter['shock']=='policy' else 1
        value=((-1 if k==0 else 1)*float(witness[2*j:2*j+2]@A[:,k])) if A is not None and witness is not None else None
        checks['C12'].append(value is not None and value < -1e-10 and close(counter.get('margin'),value))
    else:checks['C12'].append(False)
    schemas=(results.get('schema')==R['schema'] and diagnostics.get('schema')==D['schema'] and
             b.get('schema')==B['schema'] and joint.get('schema')==J['schema'] and len(provided)==50 and all_domains)
    checks['C21']=[bool(schemas)]
    return checks


def all_scientific_pass(results,diagnostics,expected):
    checks=scientific_checks(results,diagnostics,expected)
    return all(units and all(units) for name,units in checks.items())
