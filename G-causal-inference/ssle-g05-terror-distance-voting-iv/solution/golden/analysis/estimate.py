"""Linear distance response, clustered moments, and direct-path sensitivity.
Y is percentage points; D and Z are in ten kilometres. No frequency weights.
"""
import numpy as np
import pandas as pd
from scipy.stats import t

CONTROLS = ['attack_hist01', 'quall4plus_sh_growth', 'ManufacturingShareGrowth',
            'MigrantEUAccessionGrowth', 'MigrantOldEUMemberGrowth',
            'MigrantElsewhereGrowth', 'muslim_sh_growth', 'pensionergrowth20012011']
# Gamma is percentage points in Y per additional ten kilometres of historical distance.
GAMMA_BOUNDS = [0.0, 0.05, 0.10, 0.20, 0.40]
SEED = 20261116
BOOTSTRAPS = 19999


def design(frame, controls=CONTROLS):
    n = len(frame)
    c = frame.attack_cluster_cent.to_numpy()
    x = frame[controls].to_numpy(float)
    if x.shape[1]:
        x = (x-x.mean(0))/x.std(0)
    fe = pd.get_dummies(frame.attack_cluster_cent, dtype=float).to_numpy()
    w = np.column_stack([fe, x])
    # Orthonormal projection avoids scaling problems and includes all FE in rank.
    u, s, _ = np.linalg.svd(w, full_matrices=False)
    q = u[:, s > s[0]*1e-11]
    residual = lambda a: a-q@(q.T@a)
    y, d, z = (frame.remain.to_numpy(float), frame.dist_cent.to_numpy(float)/10,
               frame.dist_hist7079.to_numpy(float)/10)
    yr, dr, zr = map(residual, [y, d, z])
    k = q.shape[1]+1
    groups = [np.flatnonzero(c==g) for g in np.unique(c)]
    g = len(groups)
    factor = g/(g-1)*(n-1)/(n-k)
    return dict(n=n,g=g,k=k,groups=groups,factor=factor,q=q,y=y,d=d,z=z,
                yr=yr,dr=dr,zr=zr,critical=float(t.ppf(.975,g-1)))


def cluster_var(a, u, s):
    return s['factor']*sum(float(a[i]@u[i])**2 for i in s['groups'])


def fit(frame, controls=CONTROLS):
    s = design(frame,controls)
    y,d,z = s['yr'],s['dr'],s['zr']
    zz=z@z; zd=z@d
    pi=float(zd/zz); rho=float(z@y/zz); beta=rho/pi
    ud=d-pi*z; uy=y-rho*z
    a=z/zz
    vpi=cluster_var(a,ud,s); vrho=cluster_var(a,uy,s)
    cov=s['factor']*sum(float(a[i]@uy[i])*float(a[i]@ud[i]) for i in s['groups'])
    biv_se=np.sqrt(cluster_var(z/zd,y-beta*d,s))
    bols=float(d@y/(d@d)); ols_se=np.sqrt(cluster_var(d/(d@d),y-bols*d,s))
    s.update(pi=pi,rho=rho,beta=float(beta),se_pi=float(np.sqrt(vpi)),
             se_rho=float(np.sqrt(vrho)),se_beta=float(biv_se),ols=bols,
             se_ols=float(ols_se),F=float(pi*pi/vpi),partial_R2=float((z@d)**2/zz/(d@d)),
             A=float(vrho),B=float(cov),C=float(vpi))
    return s


def roots(a,b,c):
    # Preserve near-zero leading coefficients: only exact linear cases are linear.
    if a == 0:
        return [] if b == 0 else [-c/b]
    disc=b*b-4*a*c
    if disc < -1e-12*max(b*b,abs(4*a*c),1e-30):
        return []
    disc=max(0.,disc)
    if disc == 0:
        return [-b/(2*a)]
    q=-.5*(b+np.copysign(np.sqrt(disc),b))
    return sorted([q/a,c/q])


def confidence_set(s,lo=0.,hi=0.):
    """Union over a prespecified gamma interval of inverted clustered AR tests.
    Closed-form boundary enumeration, with no finite beta grid truncation.
    Returns a list of closed intervals, allowing empty, disconnected and infinite.
    """
    assert lo<=hi
    r,p=s['rho'],s['pi']; c=s['critical']**2
    points=[]
    for gamma in [lo,hi]:
        a=p*p-c*s['C']
        b=-2*p*(r-gamma)+2*c*s['B']
        v=(r-gamma)**2-c*s['A']
        points.extend(roots(a,b,v))
        if p!=0: points.append((r-gamma)/p)
    cuts=[-np.inf]+sorted(set(points))+[np.inf]
    def accepted(beta):
        m=r-p*beta
        distance=max(lo-m,0.,m-hi)
        var=max(0.,s['A']-2*beta*s['B']+beta*beta*s['C'])
        return distance*distance <= c*var+1e-13
    segments=[]
    for l,h in zip(cuts[:-1],cuts[1:]):
        if np.isneginf(l) and np.isposinf(h): mid=0.
        elif np.isneginf(l): mid=h-max(1.,abs(h))
        elif np.isposinf(h): mid=l+max(1.,abs(l))
        else: mid=(l+h)/2
        if accepted(mid): segments.append([l,h])
    for v in points:
        if accepted(v): segments.append([v,v])
    result=[]
    for l,h in sorted(segments):
        if result and l<=result[-1][1]+1e-9:
            result[-1][1]=max(result[-1][1],h)
        else: result.append([float(l),float(h)])
    return result


def ar_p(s,beta=0.,gamma=0.):
    v=s['A']-2*beta*s['B']+beta*beta*s['C']
    stat=(s['rho']-beta*s['pi']-gamma)/np.sqrt(max(v,1e-30))
    return float(2*t.sf(abs(stat),s['g']-1))


def wild_null(s,response):
    """Restricted wild cluster bootstrap-t for coefficient on Z = 0.
    Each replicate applies one Rademacher draw to every member of a cluster.
    Nuisance W fitted under the null; unrestricted bootstrap variance uses CR1.
    """
    rng=np.random.default_rng(SEED)
    q=s['q']; z=s['zr']; a=z/(z@z)
    yr=response-q@(q.T@response)
    coef=a@yr; e=yr-coef*z
    se=np.sqrt(cluster_var(a,e,s)); obs=abs(coef/se)
    signs=rng.choice([-1.,1.],size=(s['g'],BOOTSTRAPS))
    draws=np.zeros((s['n'],BOOTSTRAPS))
    for j,i in enumerate(s['groups']): draws[i,:]=yr[i,None]*signs[j,:]
    draws-=q@(q.T@draws)
    b=a@draws
    errors=draws-z[:,None]*b[None,:]
    vv=np.zeros(BOOTSTRAPS)
    for i in s['groups']: vv+=(a[i]@errors[i])**2
    vv*=s['factor']
    stats=np.abs(b/np.sqrt(np.maximum(vv,1e-30)))
    return float((1+np.sum(stats>=obs))/(1+BOOTSTRAPS))


def public_numbers(s):
    keys=['n','g','k','critical','pi','rho','beta','se_pi','se_rho','se_beta',
          'ols','se_ols','F','partial_R2','A','B','C']
    return {k:s[k] for k in keys}


def analyze(frame):
    data=frame.loc[frame.attack01.eq(0)].copy()
    needed=['remain','dist_cent','dist_hist7079','attack_cluster_cent']+CONTROLS
    if data[needed].isna().any().any():
        raise ValueError('Core sample contains missing data; do not silently drop units.')
    assert data.lad.is_unique
    s=fit(data); raw=fit(data,[])
    result=public_numbers(s)
    result['ar_zero_p']=ar_p(s)
    result['wild_ar_zero_p']=wild_null(s,s['y'])
    result['wild_first_stage_p']=wild_null(s,s['d'])
    result['ar_set']=confidence_set(s)
    result['point_flip_gamma']=s['rho']
    result['zero_first_gamma']=max(0.,abs(s['rho'])-s['critical']*s['se_rho'])
    result['scenarios']=[]
    for h in GAMMA_BOUNDS:
        pts=sorted([(s['rho']+h)/s['pi'],(s['rho']-h)/s['pi']])
        result['scenarios'].append(dict(h=h,estimate_set=pts,confidence_set=confidence_set(s,-h,h)))
    result['minimal']=public_numbers(raw)
    result['minimal']['ar_set']=confidence_set(raw)
    sizes=data.groupby('attack_cluster_cent').size()
    result['cluster_sizes']={'min':int(sizes.min()),'median':float(sizes.median()),'max':int(sizes.max()),'singletons':int((sizes==1).sum())}
    result['varying']={c:int((data.groupby('attack_cluster_cent')[c].nunique()>1).sum()) for c in ['dist_cent','dist_hist7079']}
    result['ranges']={c:[float(data[c].min()),float(data[c].max())] for c in ['remain','dist_cent','dist_hist7079']}
    spans=data.groupby('attack_cluster_cent').dist_cent.agg(lambda x: x.max()-x.min())
    result['ten_km_support_clusters']=int((spans>=10).sum())
    result['ten_km_support_units']=int(sizes[spans>=10].sum())
    result['leave_one_out']=[]
    # Own FE/support is recomputed after each deletion; these are influence checks.
    for g in sorted(data.attack_cluster_cent.unique()):
        a=fit(data.loc[data.attack_cluster_cent.ne(g)])
        result['leave_one_out'].append(dict(cluster=float(g),n=a['n'],g=a['g'],beta=a['beta'],F=a['F'],rho=a['rho'],ar_set=confidence_set(a)))
    return result,s,data
