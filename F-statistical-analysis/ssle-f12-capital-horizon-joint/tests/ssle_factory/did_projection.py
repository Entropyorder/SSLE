"""Numerical projection of one joint ellipsoid under disclosed trend restrictions.

SciPy proposes points. Independent primal/weak-dual certificates establish
endpoint precision; optimizer success never establishes it. This is conservative
joint-region projection, not the optimal HonestDiD confidence interval.
"""
from __future__ import annotations

import itertools
import numpy as np
from scipy import linalg, optimize, stats


def _inputs(beta,covariance,family,parameter,radius):
    b=np.asarray(beta,float);v=np.asarray(covariance,float)
    if (b.shape!=(4,) or v.shape!=(4,4) or not np.isfinite(b).all()
            or not np.isfinite(v).all() or not np.allclose(v,v.T,rtol=0,atol=1e-12)
            or family not in ('rm','sd') or not np.isfinite(parameter) or parameter<0):
        raise ValueError('Invalid fixed-cohort projection inputs')
    linalg.cholesky(v,lower=True)
    k=float(stats.chi2.ppf(.95,4) if radius is None else radius)
    if not np.isfinite(k) or k<=0:raise ValueError('Invalid ellipsoid squared radius')
    return b,v,k


def constraints(family,parameter):
    """A z <= h, z=(q,p,b0,b1,d0,d1); RM covers all four signed maxima."""
    m=float(parameter)
    if family=='sd':
        rows=np.array([[1,-2,0,0,0,0],[0,1,0,0,1,0],[0,0,0,0,-2,1]],float)
        return [(np.vstack([row for a in rows for row in (a,-a)]),np.full(6,m))]
    if family!='rm' or m<0:raise ValueError('Invalid restriction family')
    pre=np.array([[-1,1,0,0,0,0],[0,-1,0,0,0,0]],float)
    post=np.array([[0,0,0,0,1,0],[0,0,0,0,-1,1]],float)
    result=[]
    for j,s in itertools.product(range(2),(-1,1)):
        lead=s*pre[j]
        rows=[-lead,pre[1-j]-lead,-pre[1-j]-lead]
        rows += [sign*a-m*lead for a in post for sign in (-1,1)]
        result.append((np.asarray(rows),np.zeros(7)))
    return result


def deviation_bounds(beta,covariance,family,parameter,radius):
    b,v,k=_inputs(beta,covariance,family,parameter,radius)
    if family=='rm':
        pre=np.array([[-1,1,0,0],[0,-1,0,0]],float)
        worst=max(abs(a@b)+np.sqrt(k*(a@v@a)) for a in pre)
        return np.array([1.,2.])*parameter*worst
    first=parameter+abs(b[1])+np.sqrt(k*v[1,1])
    return np.array([first,parameter+2*first])


def dual_bound(c,multipliers,A,h,beta,covariance,radius,delta_bounds):
    """Valid lower bound for ANY nonnegative multipliers, including residuals.

    Taking an infimum over the ellipsoid and a containing deviation box makes
    no exact-stationarity assumption. Thus rounding a dual solution cannot
    hide an unbounded linear nuisance direction.
    """
    c=np.asarray(c,float);mu=np.asarray(multipliers,float)
    A,h,b,v=map(np.asarray,(A,h,beta,covariance))
    if mu.shape!=h.shape or not np.isfinite(mu).all() or (mu<0).any():
        raise ValueError('Invalid nonnegative dual witness')
    slope=c+A.T@mu
    variance=float(slope[:4]@v@slope[:4])
    return float(slope[:4]@b-mu@h-np.sqrt(max(0.,radius*variance))
                 -np.abs(slope[4:])@np.asarray(delta_bounds))


def identified_set(beta,family,parameter,l=(.5,.5)):
    b=np.asarray(beta,float);l=np.asarray(l,float);m=float(parameter)
    if b.shape!=(4,) or l.shape!=(2,) or m<0 or not np.isfinite(b).all():
        raise ValueError('Invalid population moments')
    center=float(l@b[2:])
    if family=='rm':
        width=m*max(abs(b[1]-b[0]),abs(b[1]))*(abs(l.sum())+abs(l[1]))
    elif family=='sd':
        if abs(b[0]-2*b[1])>m:return None
        center+=float((l[0]+2*l[1])*b[1])
        width=m*(abs(l[0]+2*l[1])+abs(l[1]))
    else:raise ValueError('Unknown restriction family')
    return [center-width,center+width]


def _linear_constraints(G,h):
    # Opposite zero-width inequalities are equalities, rather than a failed
    # constraint qualification at the scientifically meaningful M=0 cases.
    used=set();eq=[];eqh=[];ineq=[];ineqh=[]
    for i in range(len(h)):
        if i in used:continue
        opposite=next((j for j in range(i+1,len(h)) if j not in used
            and np.array_equal(G[i],-G[j]) and abs(h[i]+h[j])<1e-14),None)
        if opposite is not None:
            eq.append(G[i]);eqh.append(h[i]);used.add(opposite)
        else:ineq.append(G[i]);ineqh.append(h[i])
    output=[]
    if eq:output.append(optimize.LinearConstraint(np.asarray(eq),eqh,eqh))
    if ineq:output.append(optimize.LinearConstraint(np.asarray(ineq),-np.inf,ineqh))
    return output


def _endpoint(c,A,h,b,v,k,db,tolerance):
    # Whitening keeps scientific units out of optimizer conditioning.
    B=linalg.cholesky(v,lower=True)*np.sqrt(k)
    scale=max(float(np.max(np.abs(b))),float(np.max(db)),float(np.max(abs(B))),1e-3)
    T=linalg.block_diag(B,np.eye(2)*scale)
    offset=np.r_[b,0.,0.];G=A@T;rhs=h-A@offset;objective=T.T@c
    cons=_linear_constraints(G,rhs)
    cons.append({'type':'ineq','fun':lambda x:1-float(x[:4]@x[:4]),
                 'jac':lambda x:np.r_[-2*x[:4],0.,0.]})
    candidate=optimize.minimize(lambda x:float(objective@x),np.zeros(6),
        jac=lambda x:objective,method='SLSQP',constraints=cons,
        options={'ftol':1e-12,'maxiter':1500})
    z=offset+T@candidate.x
    ell=float(candidate.x[:4]@candidate.x[:4])
    slack=h-A@z
    if ell>1+1e-7 or np.min(slack)<-1e-8:
        return {'resolved':False,'reason':'no_verified_primal','optimizer_status':int(candidate.status)}
    active=np.flatnonzero(slack<2e-7*max(1.,scale))
    columns=[G[i] for i in active]
    if ell>1-1e-6:columns.append(np.r_[2*candidate.x[:4],0.,0.])
    mu=np.zeros(len(h))
    if columns:
        coeff,_=optimize.nnls(np.column_stack(columns),-objective,maxiter=10000)
        mu[active]=coeff[:len(active)]
    lower=dual_bound(c,mu,A,h,b,v,k,db)
    value=float(c@z);gap=value-lower
    return {'resolved':bool(-1e-8<=gap<=tolerance),'point':z.tolist(),
            'multipliers':mu.tolist(),'value':value,'lower_bound':lower,
            'gap':gap,'optimizer_status':int(candidate.status)}


def project(beta,covariance,family,parameter,*,radius=None,l=(.5,.5),tolerance=2e-6):
    b,v,k=_inputs(beta,covariance,family,parameter,radius)
    l=np.asarray(l,float)
    if l.shape!=(2,) or not np.isfinite(l).all():raise ValueError('Invalid post contrast')
    c=np.r_[0.,0.,l,-l];db=deviation_bounds(b,v,family,parameter,k)
    branches=[]
    for A,h in constraints(family,parameter):
        lower=_endpoint(c,A,h,b,v,k,db,tolerance)
        upper=_endpoint(-c,A,h,b,v,k,db,tolerance)
        branches.append({'lower':lower,'upper':upper})
    resolved=all(z['lower']['resolved'] and z['upper']['resolved'] for z in branches)
    result={'family':family,'parameter':float(parameter),'radius':k,'l':l.tolist(),
        'resolved':resolved,'branches':branches,
        'scope':'Numerical conservative joint-region projection; not optimal HonestDiD CI'}
    if resolved:
        result['minimum']=float(np.nextafter(min(z['lower']['lower_bound'] for z in branches),-np.inf))
        result['maximum']=float(np.nextafter(-min(z['upper']['lower_bound'] for z in branches),np.inf))
    return result


def analytic_projection(beta,covariance,family,parameter,*,radius=None,l=(.5,.5)):
    """Independent support/slice solution for this bounded two-pre/two-post model.

    Used to audit optimization evidence and admit an equivalent algebraic route.
    No optimizer, branch-status assumption or reference endpoint is used here.
    """
    b,V,k=_inputs(beta,covariance,family,parameter,radius)
    l=np.asarray(l,float)
    if l.shape!=(2,) or not np.isfinite(l).all():raise ValueError('Invalid target')
    v=np.r_[0.,0.,l];m=float(parameter);r=np.sqrt(k)
    result={'family':family,'parameter':m,'radius':k,'l':l.tolist(),
        'method':'analytic_support_slice','resolved':True,'empty':False}
    if family=='rm':
        axes=np.array([[-1,1,0,0],[0,-1,0,0]],float)
        axes=np.array([s*a for a in axes for s in (-1,1)])
        gamma=m*(abs(l.sum())+abs(l[1]))
        upper=[];lower=[];up_points=[];low_points=[]
        for a in axes:
            t=v+gamma*a;norm=np.sqrt(t@V@t)
            bu=b+r*V@t/norm;upper.append(float(t@b+r*norm));up_points.append(bu)
            t=v-gamma*a;norm=np.sqrt(t@V@t)
            bl=b-r*V@t/norm;lower.append(float(t@b-r*norm));low_points.append(bl)
        i,j=int(np.argmin(lower)),int(np.argmax(upper))
        def point(pop,sign):
            mass=m*max(abs(pop[1]-pop[0]),abs(pop[1]))
            u=sign*np.sign(l.sum())*mass;w=sign*np.sign(l[1])*mass
            return np.r_[pop,u,u+w].tolist()
        result.update(minimum=float(np.nextafter(lower[i],-np.inf)),
            maximum=float(np.nextafter(upper[j],np.inf)),
            support_lower=lower,support_upper=upper,
            lower_point=point(low_points[i],1),upper_point=point(up_points[j],-1))
    else:
        a=np.array([1.,-2.,0.,0.]);H=float(a@V@a);A=float(a@b)
        margin=abs(A)-r*np.sqrt(H)-m
        if margin>1e-12:
            result.update(empty=True,separation_margin=margin)
            return result
        w=v+np.array([0.,l[0]+2*l[1],0.,0.])
        width=m*(abs(l[0]+2*l[1])+abs(l[1]))
        def support(t):
            T=float(t@V@t);K=float(a@V@t)
            uncon=b+r*V@t/np.sqrt(T)
            if abs(float(a@uncon))<=m:
                return float(t@uncon),uncon
            target=float(np.clip(a@uncon,-m,m))
            remain=k-(target-A)**2/H
            if remain<-1e-10:raise ValueError('Ambiguous near-empty slab')
            remain=max(0.,remain);var=max(0.,T-K*K/H)
            pop=b+V@a*((target-A)/H)
            if var>1e-20 and remain>0:pop+=np.sqrt(remain/var)*(V@t-V@a*K/H)
            return float(t@pop),pop
        high,bhi=support(w);negative,blo=support(-w)
        def point(pop,sign):
            u=sign*m*np.sign(l[0]+2*l[1]);z=sign*m*np.sign(l[1])
            return np.r_[pop,-pop[1]+u,-2*pop[1]+2*u+z].tolist()
        result.update(minimum=float(np.nextafter(-negative-width,-np.inf)),
            maximum=float(np.nextafter(high+width,np.inf)),
            support_lower=-negative,support_upper=high,
            lower_point=point(blo,1),upper_point=point(bhi,-1))
    return result


def verify_projection(result,beta,covariance,family,parameter,*,radius=None,l=(.5,.5),tolerance=2e-6):
    """Data-only check of each primal and weak-dual certificate, no optimization."""
    try:
        b,v,k=_inputs(beta,covariance,family,parameter,radius)
        c=np.r_[0.,0.,l,-np.asarray(l)]
        contrast=np.asarray(result['l'],float)
        if contrast.shape!=(2,) or not np.array_equal(contrast,np.asarray(l)):return False
        if result.get('method')=='analytic_support_slice':
            actual=analytic_projection(b,v,family,parameter,radius=k,l=l)
            if result.get('empty',False)!=actual['empty']:return False
            if actual['empty']:
                return (result['resolved'] is True and result['family']==family
                    and result['parameter']==parameter and result['radius']==k
                    and np.isfinite(result['separation_margin']) and
                    abs(result['separation_margin']-actual['separation_margin'])<1e-10)
            if not np.isfinite([result['minimum'],result['maximum']]).all():return False
            if not -1e-12<=actual['minimum']-result['minimum']<=tolerance:return False
            if not -1e-12<=result['maximum']-actual['maximum']<=tolerance:return False
            for key in ['support_lower','support_upper']:
                x,y=np.asarray(result[key],float),np.asarray(actual[key],float)
                if x.shape!=y.shape or not np.isfinite(x).all() or not np.allclose(x,y,rtol=0,atol=1e-8):return False
            for key,sign in [('lower_point',1),('upper_point',-1)]:
                z=np.asarray(result[key],float)
                if z.shape!=(6,) or not np.isfinite(z).all():return False
                delta=z[:4]-b
                if delta@linalg.solve(v,delta,assume_a='pos')>k+1e-7:return False
                if not any(np.max(A@z-h)<=1e-7 for A,h in constraints(family,parameter)):return False
                endpoint=result['minimum'] if sign==1 else result['maximum']
                if abs(float(c@z)-endpoint)>tolerance:return False
            return result['resolved'] is True and result['family']==family and result['parameter']==parameter and result['radius']==k
        if not np.isfinite([result['minimum'],result['maximum']]).all():return False
        db=deviation_bounds(b,v,family,parameter,k)
        cases=constraints(family,parameter);bounds=[]
        if not result['resolved'] or len(result['branches'])!=len(cases):return False
        if result['family']!=family or result['parameter']!=parameter or result['radius']!=k:return False
        for branch,(A,h) in zip(result['branches'],cases):
            if 'A' in branch or 'h' in branch:
                aa=np.asarray(branch['A'],float);hh=np.asarray(branch['h'],float)
                if aa.shape!=A.shape or hh.shape!=h.shape or not np.isfinite(aa).all() or not np.isfinite(hh).all():return False
                actual=np.column_stack([aa,hh]);trusted=np.column_stack([A,h])
                an=np.max(abs(actual),axis=1);tn=np.max(abs(trusted),axis=1)
                if (an<=0).any() or (tn<=0).any():return False
                cost=np.max(abs(actual[:,None,:]/an[:,None,None]-trusted[None,:,:]/tn[None,:,None]),axis=2)
                left,right=optimize.linear_sum_assignment(cost)
                if np.max(cost[left,right])>1e-9:return False
                A,h=aa,hh
            row=[]
            for field,sign in [('lower',1),('upper',-1)]:
                evidence=branch[field];z=np.asarray(evidence['point'],float)
                if z.shape!=(6,) or not np.isfinite(z).all():return False
                delta=z[:4]-b
                if float(delta@linalg.solve(v,delta,assume_a='pos'))>k+1e-7:return False
                # Normalize by row magnitude so a positive rescaling cannot
                # change the scientific feasibility tolerance.
                if np.max((A@z-h)/np.maximum(1.,np.max(abs(A),axis=1)))>1e-7:return False
                bound=dual_bound(sign*c,evidence['multipliers'],A,h,b,v,k,db)
                value=float(sign*c@z)
                if not -1e-8<=value-bound<=tolerance:return False
                if not np.isfinite([evidence['value'],evidence['lower_bound']]).all():return False
                if 'gap' in evidence and (not np.isfinite(evidence['gap']) or abs(evidence['gap']-(value-bound))>1e-9):return False
                if abs(evidence['value']-value)>1e-9 or abs(evidence['lower_bound']-bound)>1e-9:return False
                row.append(bound)
            bounds.append(row)
        return (abs(result['minimum']-min(z[0] for z in bounds))<1e-9 and
                abs(result['maximum']+min(z[1] for z in bounds))<1e-9)
    except (KeyError,ValueError,TypeError,IndexError,linalg.LinAlgError):return False
