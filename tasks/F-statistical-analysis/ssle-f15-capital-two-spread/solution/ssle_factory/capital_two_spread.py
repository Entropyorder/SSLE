"""Joint two-spread price geometry, including its exceptional origin.

The complete nonorigin region is a biquartic inequality. Exact decimal-rational
elimination supplies a complete degree/discriminant partition of the real line.
"""
from __future__ import annotations
import numpy as np
from scipy import integrate,linalg,signal,stats,optimize


def polyadd(*terms):
    shape=np.max([a.shape for a in terms],axis=0);answer=np.zeros(shape)
    for a in terms:answer[:a.shape[0],:a.shape[1]]+=a
    return answer


def union(intervals,tolerance=0.):
    answer=[]
    for lo,hi in sorted(intervals):
        if answer and lo<=answer[-1][1]+tolerance:answer[-1][1]=max(answer[-1][1],hi)
        else:answer.append([float(lo),float(hi)])
    return answer


def constraints(a,b):
    I=np.eye(2);Z=np.zeros((2,2))
    return np.c_[I,Z,Z] if a==b==0 else np.block([[I,-a*I,Z],[I,Z,-b*I]])


def point(z,omega,cutoff,a,b):
    z=np.asarray(z,float);omega=np.asarray(omega,float);A=constraints(a,b)
    F=linalg.cholesky(omega,lower=True);B=A@F;r=A@z;sd=np.linalg.norm(B,axis=1)
    U,s,Vt=linalg.svd(B/sd[:,None],full_matrices=False)
    if min(s)<=64*np.finfo(float).eps*max(s):raise ValueError('Unresolved restriction rank')
    v=U.T@(r/sd);u=-Vt.T@(v/s);nu=(U@(v/s**2))/sd
    return dict(lambda4=float(a),lambda8=float(b),Q=float(u@u),accepted=bool(u@u<=cutoff+1e-9),
        nearest=(z+F@u),dual_multiplier=nu,constraint_rank=len(s),
        restriction_error=float(linalg.norm(A@(z+F@u))))


class PriceSurface:
    def __init__(self,center,omega,cutoff=None,price_scale=.01):
        self.z=np.asarray(center,float);self.omega=np.asarray(omega,float)
        if self.z.shape!=(6,) or self.omega.shape!=(6,6):raise ValueError('Six joint moments required')
        linalg.cholesky(self.omega,lower=True)
        self.W=linalg.inv(self.omega);self.cutoff=float(stats.chi2.ppf(.95,6) if cutoff is None else cutoff)
        self.scale=float(price_scale);v=self.W@self.z;self.q0=float(self.z@v)
        self.origin_q=float(self.z[:2]@linalg.solve(self.omega[:2,:2],self.z[:2]))
        t=[np.array([[0,0],[0,self.scale**2]]),np.array([[0,self.scale]]),np.array([[0],[self.scale]])]
        mul=signal.convolve2d
        G=[[polyadd(*[self.W[2*j+i,2*k+l]*mul(t[j],t[k]) for j in range(3) for k in range(3)])
             for l in range(2)] for i in range(2)]
        h=[polyadd(*[v[2*j+i]*t[j] for j in range(3)]) for i in range(2)]
        determinant=polyadd(mul(G[0][0],G[1][1]),-mul(G[0][1],G[1][0]))
        P=polyadd(mul(mul(h[0],h[0]),G[1][1]),mul(mul(h[1],h[1]),G[0][0]),
            -mul(mul(h[0],h[1]),polyadd(G[0][1],G[1][0])),-(self.q0-self.cutoff)*determinant)
        self.p=P/np.max(abs(P));self._partition=None

    def distance(self,a,b):
        if a==b==0:return self.origin_q
        T=np.r_[np.eye(2)*a*b,np.eye(2)*b,np.eye(2)*a]
        G=T.T@self.W@T;h=T.T@self.W@self.z
        return max(0.,self.q0-float(h@linalg.solve(G,h,assume_a='pos')))

    def contains(self,a,b):return self.distance(a,b)<=self.cutoff+1e-9

    def axis_distance(self,axis):
        indices=[0,1,4,5] if axis=='lambda4_zero' else [0,1,2,3]
        z=self.z[indices]
        return float(z@linalg.solve(self.omega[np.ix_(indices,indices)],z,assume_a='pos'))

    def axis(self,axis):
        if self.axis_distance(axis)<=self.cutoff+1e-9:return [[-np.inf,np.inf]]
        return [[0.,0.]] if self.origin_q<=self.cutoff else []

    def vertical_slice(self,a):
        if a==0:return self.axis('lambda4_zero')
        if self.q0<=self.cutoff:return [[-np.inf,np.inf]]
        coeff=np.array([np.polynomial.polynomial.polyval(a/self.scale,self.p[:,j]) for j in range(5)])
        coeff=np.polynomial.polynomial.polytrim(coeff/max(abs(coeff)),tol=1e-12)
        roots=sorted(float(v.real)*self.scale for v in np.polynomial.polynomial.polyroots(coeff)
                     if abs(v.imag)<2e-5*(1+abs(v.real)))
        merged=[]
        for root in roots:
            if not merged or abs(root-merged[-1])>2e-7*(1+abs(root)):merged.append(root)
            else:merged[-1]=(root+merged[-1])/2
        if not merged:return [[-np.inf,np.inf]] if coeff[0]>=0 else []
        intervals=[];cuts=[-np.inf,*merged,np.inf]
        for lo,hi in zip(cuts[:-1],cuts[1:]):
            probe=hi-max(1.,abs(hi)) if np.isneginf(lo) else lo+max(1.,abs(lo)) if np.isposinf(hi) else (lo+hi)/2
            if np.polynomial.polynomial.polyval(probe/self.scale,coeff)>0:intervals.append([lo,hi])
        intervals.extend([r,r] for r in merged)
        return union(intervals,tolerance=2e-7)

    def partition(self):
        if self._partition is not None:return self._partition
        if self.q0<=self.cutoff:
            self._partition=dict(critical_lambda4=[0.],scope='Whole finite plane; zero retained as restriction-rank exception')
            return self._partition
        import sympy as sp
        x,y=sp.symbols('x y');R=lambda v:sp.Rational(str(float(v)))
        O=sp.Matrix([[R(v) for v in row] for row in self.omega]);W=O.inv()
        z=sp.Matrix([R(v) for v in self.z]);I=sp.eye(2);s=R(self.scale)
        T=(I*s*s*x*y).col_join(I*s*y).col_join(I*s*x);G=T.T*W*T;h=T.T*W*z
        q0=(z.T*W*z)[0];c=R(self.cutoff)
        expr=h[0]**2*G[1,1]+h[1]**2*G[0,0]-2*h[0]*h[1]*G[0,1]-(q0-c)*(G[0,0]*G[1,1]-G[0,1]**2)
        _,P=sp.Poly(expr,x,y).clear_denoms(convert=True);_,P=P.primitive()
        maximum=max(abs(v) for v in P.coeffs());exact=np.zeros((5,5))
        for (i,j),v in P.terms():exact[i,j]=float(v/maximum)
        if np.max(abs(exact-self.p))>1e-10:raise ArithmeticError('Exact and direct polynomial disagree')
        self.p=exact
        discriminant=sp.Poly(sp.discriminant(P.as_expr(),y),x)
        leading=sp.Poly(sp.Poly(P.as_expr(),y).LC(),x)
        partition=(discriminant*leading*sp.Poly(x,x)).sqf_part().primitive()[1]
        roots=partition.intervals(eps=sp.Rational(1,10**19))
        self._partition=dict(critical_lambda4=[float((lo+hi)/2)*self.scale for ((lo,hi),m) in roots],
            square_free_degree=partition.degree(),discriminant_degree=discriminant.degree(),
            root_polynomial_coefficients=[str(v) for v in partition.all_coeffs()],
            root_intervals=[dict(lower=str(lo),upper=str(hi),multiplicity=m) for ((lo,hi),m) in roots],
            exact_polynomial=[dict(x_power=i,y_power=j,coefficient=str(v)) for (i,j),v in P.terms()],
            coordinate_scale=self.scale,scope='Exact decimal-rational coefficient elimination; sufficient degree/discriminant partition, including exceptional zero')
        return self._partition

    def clipped_area(self,x_bounds=(-.02,.02),y_bounds=(-.02,.02)):
        left,right=x_bounds;bottom,top=y_bounds
        breaks=[left,right,*self.partition()['critical_lambda4']]
        for y in y_bounds:
            coeff=np.array([np.polynomial.polynomial.polyval(y/self.scale,row) for row in self.p])
            coeff=np.polynomial.polynomial.polytrim(coeff/max(abs(coeff)),tol=1e-13)
            breaks.extend(float(v.real)*self.scale for v in np.polynomial.polynomial.polyroots(coeff) if abs(v.imag)<1e-8)
        breaks=sorted(set(x for x in breaks if left<=x<=right))
        length=lambda x:sum(max(0.,min(hi,top)-max(lo,bottom)) for lo,hi in self.vertical_slice(x))
        values=[integrate.quad(length,a,b,epsabs=1e-12,epsrel=2e-9,limit=200) for a,b in zip(breaks[:-1],breaks[1:])]
        area=sum(v for v,error in values)
        return dict(area=area,fraction=area/((right-left)*(top-bottom)),x_bounds=list(x_bounds),y_bounds=list(y_bounds),
            quadrature_error_estimate=sum(error for v,error in values),split_abscissae=breaks,
            scope='Complete quartic slices, adaptive integration error estimate; geometric area is not parameter probability')

    def isolation_certificate(self):
        """An exact rational Gram bound excludes an entire punctured ball."""
        import sympy as sp
        partition=self.partition();rows=partition['exact_polynomial']
        maximum=max(abs(int(row['coefficient'])) for row in rows)
        coeff={(row['x_power'],row['y_power']):sp.Rational(row['coefficient'])/maximum for row in rows}
        value=lambda i,j:coeff.get((i,j),sp.Rational(0))
        def gram(tau):return np.array([[float(value(4,0)),float(value(3,1))/2,tau],
            [float(value(3,1))/2,float(value(2,2))-2*tau,float(value(1,3))/2],
            [tau,float(value(1,3))/2,float(value(0,4))]])
        scale=max(abs(float(v)) for (i,j),v in coeff.items() if i+j==4)
        fit=optimize.minimize_scalar(lambda tau:linalg.eigvalsh(gram(tau))[-1],
            method='bounded',bounds=(-8*scale,8*scale),options={'xatol':1e-15})
        tau=sp.Rational(str(float(fit.x)))
        delta=sp.Rational(str(float(-linalg.eigvalsh(gram(float(tau)))[-1]/4)))
        G=sp.Matrix([[value(4,0),value(3,1)/2,tau],
            [value(3,1)/2,value(2,2)-2*tau,value(1,3)/2],
            [tau,value(1,3)/2,value(0,4)]])
        N=-(G+delta*sp.diag(1,2,1))
        minors=[N[:j,:j].det() for j in (1,2,3)]
        if delta<=0 or not all(x>0 for x in minors):raise ArithmeticError('No verified strict Gram bound')
        tail=sum(abs(v) for (i,j),v in coeff.items() if i+j>=5)
        radius=min(sp.Rational(1),delta/(2*tail)) if tail else sp.Rational(1)
        return dict(cutoff=self.cutoff,confidence=float(stats.chi2.cdf(self.cutoff,6)),
            tau_fraction=str(tau),delta_fraction=str(delta),coefficient_tail_sum_fraction=str(tail),
            dimensionless_radius_fraction=str(radius),epsilon_decimal=float(radius*sp.Rational(str(self.scale))),
            negative_gram=np.array(G,float),strict_positive_principal_minors=[str(v) for v in minors],
            proof='Degree-four term <= -delta on the unit circle; higher-degree absolute coefficient sum times radius <= delta/2. Every nonzero price in the stated ball is excluded.')


def stationary_certificate(center,omega):
    import sympy as sp
    r=sp.symbols('r');R=lambda v:sp.Rational(str(float(v)))
    O=sp.Matrix([[R(v) for v in row] for row in omega]);z=sp.Matrix([R(v) for v in center])
    M=O[:2,:2];beta=z[2:,:]-O[2:,:2]*M.inv()*z[:2,:]
    S=O[2:,2:]-O[2:,:2]*M.inv()*O[:2,2:]
    A=sp.eye(2).row_join(-r*sp.eye(2));v=A*beta;V=A*S*A.T
    D=sp.Poly(V.det(),r)
    N=sp.Poly(v[0]**2*V[1,1]+v[1]**2*V[0,0]-2*v[0]*v[1]*V[0,1],r)
    derivative=N.diff()*D-N*D.diff();_,primitive=derivative.clear_denoms(convert=True)
    _,primitive=primitive.primitive()
    intervals=primitive.intervals(eps=sp.Rational(1,10**19))
    normalization=max(abs(v) for v in D.all_coeffs())
    def coefficients(P):return [float(P.nth(j)/normalization) for j in range(5)]
    return dict(profile_numerator=coefficients(N),profile_denominator=coefficients(D),
        real_stationary_ratios=[float((a+b)/2) for ((a,b),m) in intervals],
        derivative_degree=primitive.degree(),derivative_integer_coefficients=[str(v) for v in primitive.all_coeffs()],
        root_intervals=[dict(lower=str(a),upper=str(b),multiplicity=m) for ((a,b),m) in intervals],
        scope='Exact decimal-rational Schur profile; all real derivative roots isolated, projective infinite point handled separately')


def confidence_frontier(center,omega):
    z=np.asarray(center,float);omega=np.asarray(omega,float);p=np.polynomial.polynomial
    O=omega[:2,:2];beta=z[2:]-omega[2:,:2]@linalg.solve(O,z[:2])
    S=omega[2:,2:]-omega[2:,:2]@linalg.solve(O,omega[:2,2:])
    v=[np.array([beta[j],-beta[j+2]]) for j in range(2)]
    V=[[np.array([S[i,j],-S[i,j+2]-S[i+2,j],S[i+2,j+2]]) for j in range(2)] for i in range(2)]
    denominator=p.polysub(p.polymul(V[0][0],V[1][1]),p.polymul(V[0][1],V[1][0]))
    numerator=p.polyadd(p.polymul(p.polymul(v[0],v[0]),V[1][1]),p.polymul(p.polymul(v[1],v[1]),V[0][0]))
    numerator=p.polysub(numerator,p.polymul(p.polymul(v[0],v[1]),p.polyadd(V[0][1],V[1][0])))
    derivative=p.polysub(p.polymul(p.polyder(numerator),denominator),p.polymul(numerator,p.polyder(denominator)))
    derivative=p.polytrim(derivative/max(abs(derivative)),tol=1e-12)
    exact=stationary_certificate(z,omega)
    roots=exact['real_stationary_ratios']
    numerator=np.asarray(exact['profile_numerator']);denominator=np.asarray(exact['profile_denominator'])
    qm=float(z[:2]@linalg.solve(O,z[:2]))
    candidates=[dict(ratio=r,Q=qm+float(p.polyval(r,numerator)/p.polyval(r,denominator))) for r in roots]
    candidates.append(dict(ratio='infinity',Q=qm+float(beta[2:]@linalg.solve(S[2:,2:],beta[2:]))))
    best=min(candidates,key=lambda row:row['Q']);q0=float(z@linalg.solve(omega,z))
    ratio=best['ratio']
    J=np.c_[np.eye(2),np.zeros((2,4))]
    relation=np.c_[np.zeros((2,2)),np.eye(2),-ratio*np.eye(2)] if ratio!='infinity' else np.c_[np.zeros((2,4)),np.eye(2)]
    A=np.r_[J,relation];residual=A@z
    witness=z-omega@A.T@linalg.solve(A@omega@A.T,residual)
    angles=np.linspace(-np.pi/2,np.pi/2,361);angular=[]
    for theta in angles:
        R=np.c_[np.zeros((2,2)),np.cos(theta)*np.eye(2),-np.sin(theta)*np.eye(2)]
        B=np.r_[J,R];b=B@z
        angular.append(float(b@linalg.solve(B@omega@B.T,b)))
    return dict(origin_Q=qm,limiting_minimum_Q=best['Q'],zero_vector_Q=q0,
        confidence_thresholds=dict(origin=float(stats.chi2.cdf(qm,6)),nonisolated=float(stats.chi2.cdf(best['Q'],6)),
            full_plane=float(stats.chi2.cdf(q0,6)),isolated_interval_width=float(stats.chi2.cdf(best['Q'],6)-stats.chi2.cdf(qm,6))),
        conditional_beta=beta,conditional_covariance=S,profile_numerator=numerator,profile_denominator=denominator,
        stationary_polynomial=derivative,real_stationary_ratios=roots,candidates=candidates,best_ratio=ratio,
        stationary_certificate=exact,
        limiting_witness=witness,angular_profile=dict(theta=angles,Q=angular),
        isolated_cutoff=(qm+best['Q'])/2,
        scope='Whole real projective direction profile, including its infinite point; strict threshold regimes distinguished')
