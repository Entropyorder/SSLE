"""Small response-type transport LPs and solver-independent dual certificates.

Columns: six strata x two observed D x four (Y0,Y1) types, then seven
four-by-four transport plans. All variables are nonnegative. The same system
accepts exact observed margins or simultaneous probability intervals.
"""
from __future__ import annotations

import math
import numpy as np
from scipy.optimize import linprog

TYPES = [(0, 0), (0, 1), (1, 0), (1, 1)]
EDGES = [(0, 1), (1, 2), (3, 4), (4, 5), (0, 3), (1, 4), (2, 5)]
N = 160
TOL = 2e-7


def _dual_bound(a, b, g, h, u, v, objective=None):
    """Conservative weak duality including rounding and constraint residuals.

    Each of six latent strata and seven transport plans has unit mass. Thus
    every feasible x has sum(x)=13, which converts an approximate dual's
    positive constraint residual into an explicit, valid bound correction.
    """
    v = np.minimum(v, 0.)
    terms = np.r_[b*u, h*v]
    value = math.fsum(float(x) for x in terms)
    eps = np.finfo(float).eps
    error = 8*eps*(math.fsum(float(abs(x)) for x in terms)+abs(value)+1.)
    residual = a.T@u+g.T@v
    if objective is not None:
        residual = residual-objective
    gamma = 8*(len(u)+len(v)+2)*eps
    enclosure = gamma*(np.abs(a).T@np.abs(u)+np.abs(g).T@np.abs(v)+1.)
    violation = max(0., float(np.max(residual+enclosure)))
    return value-error-13.*violation, value, error


def system(observed, kappa=None, uncertain=False):
    p = np.asarray(observed['probabilities'])
    radius = np.asarray(observed['radius']) if uncertain else np.zeros_like(p)
    eq, rhs, ub, limit = [], [], [], []
    def equality(row, value):
        eq.append(row); rhs.append(value)
    def inequality(row, value):
        ub.append(row); limit.append(value)
    for j in range(6):
        row = np.zeros(N); row[j*8:j*8+8] = 1
        equality(row, 1.)
        for d in range(2):
            for y in range(2):
                row = np.zeros(N)
                for k, typ in enumerate(TYPES):
                    if typ[d] == y: row[j*8+d*4+k] = 1
                value = p[j, d*2+y]; rad = radius[j, d*2+y]
                if uncertain:
                    inequality(row, min(1., value+rad))
                    inequality(-row, -max(0., value-rad))
                else: equality(row, value)
    transport = np.zeros(N)
    for e, (i, j) in enumerate(EDGES):
        offset = 48+16*e
        for k in range(4):
            row = np.zeros(N); row[offset+4*k:offset+4*k+4] = 1
            row[i*8+k] -= 1; row[i*8+4+k] -= 1
            equality(row, 0)
            row = np.zeros(N); row[offset+k:offset+16:4] = 1
            row[j*8+k] -= 1; row[j*8+4+k] -= 1
            equality(row, 0)
        for k in range(4):
            for l in range(4):
                transport[offset+4*k+l] = float(k != l)/len(EDGES)
    harm = np.zeros(N)
    w = observed['age_standard']
    for j in range(6):
        harm[j*8+2] = harm[j*8+6] = w[j % 3]/2
    inequality(harm, .02)
    if kappa is not None: inequality(transport, kappa)
    return np.asarray(eq), np.asarray(rhs), np.asarray(ub), np.asarray(limit), transport


def objectives(observed):
    base, change = np.zeros(N), np.zeros(N)
    for j in range(6):
        weight = observed['age_standard'][j % 3] * (1 if j < 3 else -1)
        for d in range(2):
            for k, (y0, y1) in enumerate(TYPES):
                base[j*8+d*4+k] = weight*(y0 if d == 0 else y1)
                if d == 0: change[j*8+k] = .25*weight*(y1-y0)
    return base, change


def solve(observed, objective, *, kappa=None, uncertain=False, signs=None, method='highs-ds'):
    a, b, g, h, _ = system(observed, kappa, uncertain)
    if signs is not None:
        base, change = objectives(observed)
        g = np.vstack([g, -signs[0]*(base+change), -signs[1]*base])
        h = np.r_[h, 0., 0.]
    c = np.asarray(objective)
    res = linprog(c, A_ub=g, b_ub=h, A_eq=a, b_eq=b, bounds=(0, None), method=method)
    if res.status == 4:
        # HiGHS IPM occasionally rejects degenerate presolved sign regions.
        # Keep the requested algorithm and cross-check the unreduced system.
        res=linprog(c,A_ub=g,b_ub=h,A_eq=a,b_eq=b,bounds=(0,None),method=method,options={'presolve':False})
    if res.status == 2:
        # Normalized Farkas separation: v<=0, A'u+G'v<=0, b'u+h'v>0.
        ne, ng = len(b), len(h)
        obj = np.r_[-b,b,h]
        mat = np.vstack([np.c_[a.T,-a.T,-g.T],np.ones((1,2*ne+ng))])
        sep=linprog(obj,A_ub=mat,b_ub=np.r_[np.zeros(N),1.],bounds=(0,None),method=method)
        if not sep.success or sep.fun>=-1e-9: raise RuntimeError('No infeasibility separator')
        scale=-sep.fun
        return {'infeasible':True,'equality_dual':((sep.x[:ne]-sep.x[ne:2*ne])/scale).tolist(),
                'inequality_dual':(-sep.x[2*ne:]/scale).tolist(),'value':1.}
    if not res.success: raise RuntimeError(res.message)
    return {'value': float(res.fun), 'x': res.x.tolist(),
            'equality_dual': res.eqlin.marginals.tolist(),
            'inequality_dual': res.ineqlin.marginals.tolist()}


def verify(observed, certificate):
    """Check primal/dual feasibility and equality of bounds; no optimizer required."""
    try:
        a,b,g,h,_ = system(observed, certificate.get('kappa'), certificate['uncertain'])
        signs = certificate.get('signs')
        if signs is not None:
            base, change = objectives(observed)
            g = np.vstack([g, -signs[0]*(base+change), -signs[1]*base]); h = np.r_[h,0.,0.]
        c = objective_for(observed, certificate['kind'], signs)
        u = np.asarray(certificate['equality_dual'],dtype=float)
        v = np.asarray(certificate['inequality_dual'],dtype=float)
        if certificate.get('infeasible') is True:
            if not (u.shape==b.shape and v.shape==h.shape and np.isfinite(u).all()
                    and np.isfinite(v).all()): return False
            scale=max(1.,float(np.max(np.abs(u))),float(np.max(np.abs(v))))
            lower,value,error=_dual_bound(a,b,g,h,u/scale,v/scale)
            declared=float(certificate['value'])/scale
            return bool(math.isfinite(declared) and lower>1e-10 and
                        abs(value-declared)<=TOL)
        x = np.asarray(certificate['x'],dtype=float)
        if not all(np.isfinite(z).all() for z in [x,u,v]): return False
        if not (x.shape==(N,) and u.shape==b.shape and v.shape==h.shape): return False
        lower,dual,error=_dual_bound(a,b,g,h,u,v,c)
        primal=float(c@x)
        return bool(min(x)>=-TOL and max(abs(a@x-b))<=TOL
                    and max(g@x-h)<=TOL and primal-lower<=TOL
                    and lower<=primal+TOL and abs(primal-certificate['value'])<=TOL)
    except (KeyError,ValueError,TypeError,IndexError,OverflowError,FloatingPointError): return False


def objective_for(observed, kind, signs=None):
    base, change = objectives(observed)
    if kind == 'minimum_transport': return system(observed)[4]
    if kind == 'signed_lower': return change
    if kind == 'signed_upper': return -change
    if kind == 'absolute_lower': return signs[0]*(base+change)-signs[1]*base
    if kind == 'absolute_upper': return -signs[0]*(base+change)+signs[1]*base
    raise ValueError('Unknown objective')


def certificate(observed, kind, kappa=None, uncertain=False, signs=None, method='highs-ds'):
    c = solve(observed, objective_for(observed,kind,signs), kappa=kappa,
              uncertain=uncertain, signs=signs, method=method)
    if c is not None: c.update(kind=kind,kappa=kappa,uncertain=uncertain,signs=signs)
    return c


def interval(observed, kappa, uncertain=False, method='highs-ds'):
    certs=[]; output={}
    for quantity in ['signed','absolute']:
        values=[]
        for bound in ['lower','upper']:
            options=[None] if quantity=='signed' else [(a,b) for a in [-1,1] for b in [-1,1]]
            group=[]
            for signs in options:
                c=certificate(observed,quantity+'_'+bound,kappa,uncertain,signs,method)
                if c is not None: group.append(c)
            certs.extend(group)
            feasible=[c for c in group if not c.get('infeasible')]
            if not feasible: raise RuntimeError('No feasible sign regions')
            values.append(min(c['value'] for c in feasible)*(1 if bound=='lower' else -1))
        output[quantity]=values
    return output, certs
