#!/usr/bin/env python3
"""Deterministic numerical audit of the printed two-stage moment structure."""
from pathlib import Path
import itertools,json,numpy as np
R=Path('/app/submission');case=json.loads(Path('/app/materials/diagnostic_case.json').read_text())
rows=[]
for i,u in enumerate(case['units']):
 for j,t in enumerate(case['times']):rows.append((i,t,case['outcomes'][i][j],int(case['first_treated'][i] is not None and t>=case['first_treated'][i])))
a=np.array(rows);unit=a[:,0].astype(int);time=a[:,1].astype(int);Y=a[:,2];D=a[:,3]
X=np.column_stack([np.ones(len(Y)),*[(unit==i).astype(float) for i in range(1,6)],*[(time==t).astype(float) for t in [1,2,3]]]);M=1-D
beta=np.linalg.lstsq(X[M==1],Y[M==1],rcond=None)[0]
residual=Y-X@beta;theta=float(D@residual/(D@D));twfe=float(np.linalg.lstsq(np.column_stack([X,D]),Y,rcond=None)[0][-1]);e2=Y-X@beta-theta*D
A=X.T@(M[:,None]*X);C=D@X;dd=float(D@D)
H=np.block([[A,np.zeros((9,1))],[C.reshape(1,-1),np.array([[dd]])]])
scores=[];influence=[];naive=[];local_ranks=[]
for g in range(6):
 mask=unit==g;s1=X[mask].T@(M[mask]*residual[mask]);s2=float(D[mask]@e2[mask]);scores.append(np.r_[s1,s2]);influence.append(float((s2-C@np.linalg.solve(A,s1))/dd));naive.append(s2/dd);local_ranks.append(int(np.linalg.matrix_rank(X[mask].T@X[mask])))
S=np.array(scores);bread=np.linalg.inv(H);cov=bread@(S.T@S)@bread.T;full=float(cov[-1,-1]);naive_var=float(np.dot(naive,naive));infl_var=float(np.dot(influence,influence))
# Linear-estimator weights supply an independently checkable equivalence verdict.
Mmat=np.diag(M);two_weights=(D-D@X@np.linalg.solve(A,X.T@Mmat))/dd
z=D-X@np.linalg.lstsq(X,D,rcond=None)[0];twfe_weights=z/float(z@D)
# A deliberately heterogeneous treated-effect vector: two late observations of early adopters carry effect 2.
effect=np.zeros(len(Y));effect[[3,7]]=2.;counter_y=D*effect
weight_diagnostic={'two_stage_outcome_weights':two_weights.tolist(),'twfe_outcome_weights':twfe_weights.tolist(),'two_stage_treated_effect_weights':(two_weights*D).tolist(),'twfe_treated_effect_weights':(twfe_weights*D).tolist(),'two_stage_annihilates_design':(two_weights@X).tolist(),'twfe_annihilates_design':(twfe_weights@X).tolist(),'two_stage_treatment_normalization':float(two_weights@D),'twfe_treatment_normalization':float(twfe_weights@D),'counterexample_effect':effect.tolist(),'counterexample_two_stage':float(two_weights@counter_y),'counterexample_twfe':float(twfe_weights@counter_y),'max_weight_difference':float(np.max(np.abs(two_weights-twfe_weights)))}
result={'n':len(Y),'untreated_n':int(M.sum()),'design_columns':9,'first_stage_indices':np.flatnonzero(M==1).tolist(),'first_stage_rank':int(np.linalg.matrix_rank(X[M==1])),'first_stage_beta':beta.tolist(),'two_stage_theta':theta,'twfe_theta':twfe,'cluster_scores':S.tolist(),'jacobian_bread':H.tolist(),'cluster_theta_influence':influence,'full_cluster_variance':full,'full_cluster_se':float(np.sqrt(full)),'fixed_gamma_naive_variance':naive_var,'fixed_gamma_naive_se':float(np.sqrt(naive_var)),'influence_variance':infl_var,'cluster_local_gram_rank':local_ranks,'cluster_local_gram_dimension':9,'estimator_weights':weight_diagnostic,'diagnostic_not_observed_data':True}
(R/'diagnostics_results.json').write_text(json.dumps(result,indent=2)+'\n')
# A separately editable native note, not an alteration to the reconstructed article.
f=lambda v:format(float(v),'.10g')
tex=r'''\documentclass[11pt,a4paper]{article}
\usepackage[margin=25mm]{geometry}\usepackage{amsmath,amssymb,booktabs}
\title{Technical transcription audit: two-stage DiD moments}\author{}\date{}
\begin{document}\maketitle
This note audits the mathematical interpretation of the supplied article's physical page 4, Equations (3)--(6) and the definition of $W_g$. The input diagnostic case is a deterministic benchmark-authored six-unit panel, not observed research data or an empirical result. No calculation changes the original reconstruction.
\section*{1. Fitting sample and parameter interpretation}
Let $X$ contain an intercept, five unit indicators and three time indicators, let $d$ be the post-treatment indicator, and let $M=\operatorname{diag}(1-d)$. The first stage solves
\[\hat\gamma=(X'MX)^{-1}X'My,\qquad \hat\theta=(d'd)^{-1}d'(y-X\hat\gamma).\]
The first-stage zero-based row indices in unit-major, then time-major order are INDICES. Using only untreated observations is an identification feature of the two-stage construction. It is not equivalent to fitting the fixed effects on every observation and then regressing residualized $y$ on $d$. Nor is it generally the simultaneous TWFE coefficient when effects vary by adoption group and duration. The numerical case gives $n=24$, $n_0=18$, rank$(X_0)=9$, and
\[\hat\theta_{2s}=THETA,\qquad \hat\theta_{TWFE}=TWFE.\]
These values are internal mathematical checks, not estimates of a real policy effect. The input case imposes no claim of parallel trends or of a known true treatment effect.
\subsection*{Estimands, weights and equivalence conditions}
Write $P_0=\operatorname{diag}(1-d)$ and $A=X'P_0X$, assuming $A$ has full rank. Because $P_0d=0$, the two-stage estimator is linear in the outcome with
\[a_{2s}'=\frac{d'-d'X A^{-1}X'P_0}{d'd},\qquad \hat\theta_{2s}=a_{2s}'y.\]
For TWFE, let $R_X=I-X(X'X)^{-1}X'$ and $z=R_Xd$. The Frisch--Waugh--Lovell theorem gives
\[a_{FE}'=\frac{z'}{z'd},\qquad \hat\theta_{FE}=a_{FE}'y.\]
Both weight vectors annihilate $X$ and normalize treatment to one, but they need not equal each other. Exact finite-sample equality for every outcome vector holds if and only if $a_{2s}=a_{FE}$. For one realized outcome, the weaker condition $(a_{2s}-a_{FE})'y=0$ is sufficient and necessary; accidental agreement therefore does not establish estimator equivalence.
To interpret the policy target, suppose $y=X\gamma+d\odot\tau+\varepsilon$ with no anticipation and a correctly specified additive untreated counterfactual. Under the required mean-zero/parallel-trends restrictions, the first stage identifies the untreated group/time terms from observations for which $d=0$, including not-yet-treated and never-treated observations. The two-stage estimand is then the observation-weighted ATT over the treated cells: every such cell receives $1/(d'd)$. TWFE instead weights cell effects by $z_id_i/(z'd)$, which sums to one but can be nonuniform and, in other staggered designs, negative. The six treated cells in this fixture all get $1/6$ under two-stage fitting. Their TWFE weights are $(.25,.05,.25,.05,.20,.20)$ in unit-major order. They happen to be nonnegative here; this case does not demonstrate the possibility of negative weights.
If the treated effects are homogeneous, $\tau_i=\tau$, both population targets equal $\tau$, subject to the same counterfactual and error restrictions. More generally, their targets coincide when $\sum_{i:d_i=1}(z_i/(z'd)-1/(d'd))\tau_i=0$; a sufficient stronger condition is identical treated-effect weights. This is a statement about target/expectation equality, not exact finite-sample equality of the two estimates in the presence of arbitrary noise. When treated units share a common adoption date and the weighting restrictions yield equal group-time weights, the usual common-timing case is another relevant special case; it does not justify the arbitrary staggered-adoption substitution proposed here.
For an explicit counterexample using the same design, set untreated outcomes to zero and set treated effects to 2 only at A/time3 and B/time3, and to zero at the other treated cells. Then $\hat\theta_{2s}=2/3$ whereas $\hat\theta_{FE}=1/5$. No noisy fitting or invented population outcome is needed for this algebraic counterexample. Thus identical fixed-effect controls do not establish the proposed equivalence, and the observed difference in the supplied panel must not be interpreted as a causal policy finding. The saved outcome-weight arrays and their products with $X$ and $d$ provide a reproducible check of every weight and normalization assertion.

\section*{2. Generated-dependent-variable uncertainty}
The stacked unnormalized moments and negative derivative are
\[s_g=\begin{pmatrix}X_g'M_g(y_g-X_g\gamma)\\d_g'(y_g-X_g\gamma-d_g\theta)\end{pmatrix},\qquad
H=\begin{pmatrix} A&0\\C&b\end{pmatrix},\quad A=X'MX,\ C=d'X,\ b=d'd.\]
With one cluster per unit, the CR0 covariance is
\[\widehat{\operatorname{Var}}\begin{pmatrix}\hat\gamma\\\hat\theta\end{pmatrix}=H^{-1}\left(\sum_gs_gs_g'\right)H^{-T}.\]
The treatment influence is $\ell_g=b^{-1}(s_{2g}-CA^{-1}s_{1g})$. Thus $\sum_g\ell_g^2$ supplies an independent scalar check of the lower-right covariance element. Treating $\hat\gamma$ as fixed deletes $CA^{-1}s_{1g}$, giving $b^{-2}\sum_gs_{2g}^2$, which can differ in either direction because cross-covariances matter. For this diagnostic:
\begin{center}\begin{tabular}{lrr}\toprule Method&Variance&Standard error\\\midrule
Full stacked CR0&FULLVAR&FULLSE\\
Fixed-$\gamma$ naive&NAIVEVAR&NAIVESE\\
Scalar influence check&INFLVAR&FULLSE\\\bottomrule\end{tabular}\end{center}
There are six clusters, so these uncorrected values are algebra checks only. They are not a demonstration of calibrated small-cluster confidence coverage.
\section*{3. Inverse, transpose and the printed cluster expression}
Dimensions alone do not prove invertibility. In the displayed expression for $W_g$, a literal cluster-local $(X_{1g}'X_{1g})^{-1}$ would be $9\times9$ in this fixed-effects parameterization, whereas each cluster has only four rows and each local Gram rank is at most four. The observed local ranks are RANKS, so the literal inverse does not exist for this diagnostic design. Using a pseudoinverse without explaining it would change the formula's meaning.
The global first-stage bread $A=X'MX$ is full rank here and yields the stacked-moment audit above. This clarifies which interpretation is executable; it is not a silent correction of the published formula. The original manuscript retains its printed subscripts and inverse/transposition notation, and this note separately flags the ambiguity. For vectors, $s_gs_g'$ is $10\times10$; $H^{-1}(\cdot)H^{-T}$ preserves covariance symmetry. Replacing the final inverse transpose with an ordinary inverse is generally invalid for nonsymmetric $H$.
\end{document}
'''
for old,v in [('THETA',theta),('TWFE',twfe),('FULLVAR',full),('FULLSE',np.sqrt(full)),('NAIVEVAR',naive_var),('NAIVESE',np.sqrt(naive_var)),('INFLVAR',infl_var)]:tex=tex.replace('='+old,'='+f(v)) if old=='TWFE' else tex.replace(old,f(v))
tex=tex.replace('RANKS',str(local_ranks)).replace('INDICES',str(np.flatnonzero(M==1).tolist()))
(R/'technical_note.tex').write_text(tex)
