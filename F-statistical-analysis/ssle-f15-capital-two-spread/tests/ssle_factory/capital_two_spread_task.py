"""Local scientific and rendered evidence for the two-spread research family."""
from __future__ import annotations
from copy import deepcopy
from decimal import Decimal,localcontext
from fractions import Fraction
from itertools import combinations
import hashlib,json
from pathlib import Path
import numpy as np
from scipy import linalg,stats
from .capital_ratio_plane_task import records,index,close,components
from .capital_two_spread import PriceSurface,constraints,confidence_frontier
from .capital_two_spread_analysis import SOURCES,GRID,SLICES,POINTS,fixed_weights

FAMILY='capital_two_spread'
ROOT=Path(__file__).resolve().parents[1]/'runtime/materials/capital-two-spread-20261114'
RUBRIC_VERSION='capital-two-spread-1.0.2'
DIFFICULTY_THRESHOLD=.5
STRICT_DIFFICULTY_THRESHOLD=.4
REQUIRE_COMPARATOR=True
COMPARATOR_MIN_SCIENTIFIC_REWARD=.8
COMPARATOR_MIN_SCIENTIFIC_GAIN=.2
REPLAY_CPU_SECONDS=900
REPLAY_WALL_SECONDS=1200
VERIFIER_TIMEOUT_SECONDS=4800
REPLAY_CONSISTENCY=True
REPLAY_FAILURE_CAP=None
REPLAY_ALLOW_ORDINARY_SOURCE_NAMES=True
TRUST_PLATFORM_TRAJECTORY_AUDIT=True
NARRATIVE_JUDGE=True
RENDERED_REVIEW=True
DIAGNOSIS_JUDGE_MODULE='capital_two_spread_diagnosis_judge'
VISUAL_BATCH_SIZE=1
VISUAL_PROTOCOL_ATTEMPTS=2
COMPACT_VISUAL_AUDIT=True
FIGURES=['source_spreads','joint_uncertainty','price_surface','quartic_slices',
         'confidence_frontier','area_decomposition','geometry_certificate']
VISUAL_COMPARISON_GROUPS={
 'source_spreads':['joint_uncertainty','geometry_certificate'],
 'joint_uncertainty':['price_surface','geometry_certificate'],
 'price_surface':['quartic_slices','area_decomposition'],
 'quartic_slices':['price_surface','geometry_certificate'],
 'confidence_frontier':['geometry_certificate','price_surface'],
 'area_decomposition':['price_surface','confidence_frontier'],
 'geometry_certificate':['confidence_frontier','joint_uncertainty']}
INSTRUCTION='''Research the complete common two-horizon price surface for the fixed equal-weight SMB and HML spreads from the original 25sizebm data. Read capital-two-spread-contract.md and capital-two-spread-interface.md. Preserve the six-moment joint uncertainty and original calendar. Give complete regions, exceptional coordinates, full-line slices and roots, window/quadrant areas, confidence thresholds for origin isolation and an actual punctured-ball certificate. Compare fresh six-dimensional calibration with projection of the original 72-dimensional region. Submit portable analysis.py, results.json, diagnostics.json, run.json, report.docx and seven actual editable SVG/PNG pairs in /app/submission. Equivalent mathematics, units, target bases and valid witnesses receive local credit; no plotting language or preferred optimizer is required.'''
INTENT='''A research extension from one economic spread to two jointly priced canonical spreads. Its genuine difficulty is complete biquartic geometry, full projective direction profiling, quantitative origin isolation and inherited versus recalibrated confidence objects. Reference correctness and local author reviews do not establish measured model difficulty; old capital scores are not inherited.'''


def materials():
    root=Path(__file__).resolve().parents[1]/'docs/plans'
    return {name:(root/name).read_text(encoding='utf8') for name in
        ('capital-two-spread-contract.md','capital-two-spread-interface.md')} | {
        'reproduction-environment.json':dict(entrypoint=['python','analysis.py','MATERIAL_DIRECTORY','OUTPUT_DIRECTORY'],
            cpu_seconds=900,wall_seconds=1200,network=False,blas_threads=1,address_space_bytes=2*1024**3,
            maximum_file_bytes=32*1024**2,maximum_bundle_bytes=128*1024**2,maximum_entries=2048,
            scoring='Local scientific and artifact credit; no global replay cap')}


def compute(materials=ROOT,**kwargs):
    from .capital_two_spread_analysis import compute as calculate
    return calculate(materials)


def render(r,d,out):
    from .capital_two_spread_render import render as draw
    return draw(r,d,out)


def judge_sources(materials=ROOT):
    from pypdf import PdfReader
    root=Path(materials);docs=globals()['materials']()
    def pages(name,indices):
        reader=PdfReader(root/name)
        return '\n\n'.join(f'{name}, physical PDF page {i+1}:\n'+(reader.pages[i].extract_text() or '') for i in indices)
    return {'requested-research-scope':docs['capital-two-spread-contract.md'],
        'public-figure-format-md':docs['capital-two-spread-interface.md'],
        'paper-estimands':pages('original-working-paper-2018.pdf',(15,18)),
        'paper-identification':pages('reappraisal-2021.pdf',(4,5,6)),
        'paper-overlap':pages('reappraisal-2021.pdf',(11,12,13))}


def visual_sources(sources):
    return {k:v for k,v in sources.items() if k in ('requested-research-scope','public-figure-format-md')}


def get_review_criteria():
    from .rendered_figure_judge import CRITERIA3
    from .capital_two_spread_diagnosis_judge import CRITERION
    return deepcopy([*CRITERIA3,CRITERION])


def assess_review(submission,public_sources,samples=3):
    from .rendered_figure_judge import judge as visual
    from .capital_two_spread_diagnosis_judge import judge as diagnosis
    a=visual(submission,FAMILY,visual_sources(public_sources),samples=samples,figure_names=FIGURES,
        context_builder=visual_context,batch_size=VISUAL_BATCH_SIZE,compact_audit=True,
        comparison_groups=VISUAL_COMPARISON_GROUPS,protocol_attempts=VISUAL_PROTOCOL_ATTEMPTS)
    b=diagnosis(submission,public_sources,samples=samples)
    return {**a,'diagnosis':b,'criteria':{**a['criteria'],**b['criteria']},
        'review_components':{'visual':a['version'],'diagnosis':b['version']},
        'input_sha256':hashlib.sha256(json.dumps([a['input_sha256'],b['input_sha256']]).encode()).hexdigest()}


_SPECS=[
 ('result_correctness',2,'Actual sources, original units and complete source calendars.','provenance; baseline/time_calendar'),
 ('result_correctness',4,'Original compounded returns and horizon regressions.','baseline'),
 ('statistical_validity',8,'Fixed SMB/HML directions, six joint moments and generated influences.','diagnostics.cases'),
 ('statistical_validity',8,'Six-moment covariance agrees with direct and 72-dimensional projection.','diagnostics.cases/omega,full_joint'),
 ('statistical_validity',4,'Original versus recalibrated ranks and radii.','cases/*/moment_rank,cutoff_df,cutoff'),
 ('identification',16,'Complete compatible finite common-price surface.','cases/*/complete'),
 ('identification',8,'Exceptional origin and both full axes.','cases/*/complete/origin,axes'),
 ('identification',16,'Complete real-line critical partition and root evidence.','cases/recalibrated/critical_lambda4,partition_certificate'),
 ('identification',16,'All anchored, critical and freely probed complete slices and tails.','cases/*/slices'),
 ('identification',8,'Nonunique feasible witnesses or valid nonoptimal separating evidence.','cases/*/witnesses'),
 ('result_correctness',16,'Continuous window and quadrant areas with actual denominators.','cases/*/areas'),
 ('result_correctness',4,'Finite-grid Q, decisions and counts remain separate from area.','cases/*/grid'),
 ('identification',8,'Global projective direction profile, all stationary directions and infinity.','diagnostics.cases/frontier'),
 ('identification',16,'Quantitative certificate excludes a whole nonzero ball around an accepted origin.','diagnostics.cases/isolation_certificate'),
 ('identification',8,'Confidence thresholds, small interval width and isolated midpoint.','cases/confidence_frontier'),
 ('identification',8,'Original-cutoff origin decisions and actual nonzero approach evidence.','cases/*/origin_local'),
 ('robustness',4,'Shared nonsingular target basis and independent positive moment-unit invariance.','diagnostics.cases/invariance'),
 ('robustness',4,'Actual bandwidth changes in area, origin and finite grid.','diagnostics.sensitivity_comparison'),
 ('statistical_validity',4,'Known-normal restriction ranks and estimated-HAC scope.','cases/*/normal_reference'),
 ('identification',4,'Actual original-radius comparison and fixed-spread versus all-asset scope.','cases/comparison'),
]
SCIENTIFIC_RUBRIC=[dict(id=f'C{i:02}',dimension=dimension,weight=weight,description=text,
    evidence_source=source,score='ordinal',judge='program',
    pass_condition='Correct actual scientific relations at the published tolerances; no private plotting arrays required.',
    partial_credit='Fraction of correct case, field, slice, witness, direction or quadrant units; errors remain local.',
    equivalence='Named permutations, independent positive units, a shared nonsingular target basis, positive polynomial scales, exact Gaussian matrix descriptions, valid nonunique witnesses and different valid Gram bounds accepted.')
    for i,(dimension,weight,text,source) in enumerate(_SPECS,1)]
_ERRORS=(KeyError,TypeError,ValueError,IndexError,AttributeError,ArithmeticError,OverflowError,np.linalg.LinAlgError)


def context(candidate):
    scales=np.asarray(candidate.get('moment_scales',[1,1,1]),float)
    R=np.asarray(candidate.get('target_map',np.eye(2)),float)
    if scales.shape!=(3,) or min(scales)<=0 or not np.isfinite(scales).all() or R.shape!=(2,2) or not np.isfinite(R).all() or abs(linalg.det(R))<1e-12:
        raise ValueError('Invalid declared units or target basis')
    return linalg.block_diag(*[s*R for s in scales]),scales[0]/scales[1:],R,scales


def sets_equal(actual,expected,scale=1,tolerance=2e-7):
    a,b=components(actual),components(expected)
    if len(a)!=len(b):return False
    return all((x==y if np.isinf(y) else np.isfinite(x) and abs(x/scale-y)<=tolerance+2e-5*abs(y))
               for aa,bb in zip(a,b) for x,y in zip(aa,bb))


def canonical_polynomial(row,multipliers):
    p=row['complete']['polynomial'];a=np.asarray(p['coefficients'],float);u=np.asarray(p['coordinate_scales'],float)
    if a.shape!=(5,5) or u.shape!=(2,) or min(u)<=0 or not np.isfinite(a).all():raise ValueError('Invalid polynomial')
    h=.01*np.asarray(multipliers)/u
    return a*h[0]**np.arange(5)[:,None]*h[1]**np.arange(5)[None,:]


def same_polynomial(a,b,positive=True):
    a,b=np.asarray(a,float),np.asarray(b,float)
    if a.shape!=b.shape or not np.isfinite(a).all() or max(abs(a).flat)==0:return False
    a=a/max(abs(a).flat);b=b/max(abs(b).flat)
    return close(a,b,atol=2e-7) or (not positive and close(a,-b,atol=2e-7))


def normalized_coefficients(values):
    with localcontext() as decimal_context:
        decimal_context.prec=60
        a=[Decimal(str(v)) for v in values]
        maximum=max(abs(v) for v in a)
        return [float(v/maximum) for v in a]


def witness(p,surface,T,multipliers):
    a,b=np.asarray([p['lambda4'],p['lambda8']],float)/multipliers
    Q=surface.distance(a,b);accepted=Q<=surface.cutoff+1e-9
    if p.get('accepted') is not accepted or not close(p['Q'],Q,atol=2e-6):return False
    A=constraints(a,b)
    if accepted:
        v=linalg.solve(T,np.asarray(p['nearest'],float));delta=v-surface.z
        return close(A@v,np.zeros(len(A)),atol=2e-9) and float(delta@surface.W@delta)<=surface.cutoff+2e-5
    # Candidate restriction rows are in its own shared target basis and mean units.
    B=linalg.block_diag(*([T[:2,:2]]*(1 if a==b==0 else 2)))
    nu=B.T@np.asarray(p['dual_multiplier'],float);residual=A@surface.z
    variance=float(nu@A@surface.omega@A.T@nu)
    return variance>0 and float(nu@residual)**2/variance>surface.cutoff-2e-6


def isolation_valid(obj,surface):
    import sympy as sp
    def rational(key,alternate):
        value=obj[key] if key in obj else obj[alternate]
        f=Fraction(str(value));return sp.Rational(f.numerator,f.denominator)
    if not close(obj['cutoff'],surface.cutoff,atol=2e-6):return False
    if isinstance(obj.get('support_certificate'),dict):
        support=obj['support_certificate']
        if support.get('kind')=='quartic_positivity':
            return quartic_isolation_valid(obj,surface)
        from .capital_two_spread_support import verify_support
        return verify_support(obj,surface)
    surface.partition();p=surface.p
    G=np.asarray(obj['negative_gram'],float)
    if G.shape!=(3,3) or not close(G,G.T,atol=1e-14,rtol=0):return False
    delta=rational('delta_fraction','delta');tail=rational('coefficient_tail_sum_fraction','coefficient_tail_sum')
    radius=rational('dimensionless_radius_fraction','dimensionless_radius')
    if delta<=0 or tail<0 or not 0<radius<=1 or radius*tail>delta/2:return False
    expected=np.array([p[4,0],p[3,1],p[2,2],p[1,3],p[0,4]])
    observed=np.array([G[0,0],2*G[0,1],2*G[0,2]+G[1,1],2*G[1,2],G[2,2]])
    coefficient_scale=float(observed@expected/(expected@expected))
    if coefficient_scale<=0 or np.sum(abs(coefficient_scale*expected-observed))>float(delta)/8:return False
    required=coefficient_scale*sum(abs(p[i,j]) for i in range(5) for j in range(5) if i+j>=5)
    if float(tail)<required*(1-1e-13):return False
    matrix=sp.Matrix([[sp.Rational(str(v)) for v in row] for row in G])
    N=-(matrix+delta*sp.diag(1,2,1))
    if any(N.extract(ids,ids).det()<0 for count in (1,2,3) for ids in combinations(range(3),count)):return False
    return close(obj['epsilon_decimal'],float(radius)/100,atol=0,rtol=2e-5) and float(obj['epsilon_decimal'])>0


def quartic_isolation_valid(obj,surface):
    """Whole-circle quartic positivity with exact roots, independent of a Gram basis."""
    import sympy as sp
    support=obj['support_certificate'];values={**obj,**support}
    rational=lambda value:sp.Rational(str(Fraction(str(value))))
    def field(name):
        return rational(values[name+'_fraction'] if name+'_fraction' in values else values[name])
    delta=field('delta');tail=field('coefficient_tail_sum');radius=field('dimensionless_radius')
    scale=rational(values.get('coefficient_scale',1))
    epsilon=rational(obj['epsilon_decimal'])
    effective=epsilon/rational(surface.scale)
    if (delta<=0 or tail<0 or not 0<radius<=1 or radius*tail>delta/2 or scale<=0 or
            epsilon<=0 or effective>1 or effective*tail>delta/2 or
            not close(float(epsilon),float(rational(surface.scale)*radius),atol=0,rtol=2e-5) or
            surface.origin_q>surface.cutoff):return False
    terms=surface.partition()['exact_polynomial'];maximum=max(abs(int(row['coefficient'])) for row in terms)
    coefficients={(row['x_power'],row['y_power']):scale*sp.Rational(row['coefficient'])/maximum for row in terms}
    if any(value and i+j<4 for (i,j),value in coefficients.items()):return False
    if tail<sum(abs(value) for (i,j),value in coefficients.items() if i+j>=5):return False
    t=sp.symbols('t')
    H=sp.Poly(-sum(value*t**i for (i,j),value in coefficients.items() if i+j==4)-delta*(1+t*t)**2,t)
    if 'positive_polynomial_coefficients' in support:
        candidate=sp.Poly.from_list([rational(v) for v in support['positive_polynomial_coefficients']],t)
        if candidate!=H:return False
    # All real zeros must have even multiplicity. Positive leading coefficient
    # handles both real tails; degree at most four also handles projective infinity.
    return H.is_zero or (H.degree()%2==0 and H.LC()>0 and
                        all(multiplicity%2==0 for _,multiplicity in H.intervals()))


def scientific_checks(r,d,expected):
    r=deepcopy(r) if isinstance(r,dict) else {};d=deepcopy(d) if isinstance(d,dict) else {}
    er,ed=expected['results'],expected['diagnostics'];out=deepcopy(SCIENTIFIC_RUBRIC);units=[[] for _ in out]
    def add(i,label,fn):
        try:good=bool(fn())
        except _ERRORS:good=False
        units[i].append((str(label),good))
    def indexed(value,key):
        try:return index(value,key)
        except _ERRORS:return {}
    rr,dd=indexed(r.get('cases'),'lag'),indexed(d.get('cases'),'lag');gr,gd=indexed(er['cases'],'lag'),indexed(ed['cases'],'lag')
    from .capital_horizon_joint_task import _calendar_alias,_units_alias,_portfolio_aliases
    if isinstance(r.get('provenance'),dict):_units_alias(r['provenance'])
    for fit in records(r.get('baseline')):
        if isinstance(fit,dict):
            try:_calendar_alias(fit)
            except _ERRORS:pass
    add(0,'workbook',lambda:r['provenance']['workbook_sha256']==er['provenance']['workbook_sha256'])
    add(0,'units',lambda:all(isinstance(r['provenance']['units'][k],str) and r['provenance']['units'][k].strip() for k in er['provenance']['units']))
    for name in SOURCES:add(0,name,lambda name=name:r['provenance']['source_sha256'][name]==er['provenance']['source_sha256'][name])
    for h,ref in indexed(er['baseline'],'horizon').items():
        def fit():return indexed(r.get('baseline'),'horizon')[h]
        def names():
            f=fit();a=f['asset_names'];mapped=_portfolio_aliases('25sizebm',a)
            if mapped is not None and close(f['one_quarter_returns'],ref['one_quarter_returns']):a=mapped
            return [a.index(name) for name in ref['asset_names']]
        for field in ('quarters','window_end_indices','window_origins','window_first_return_quarters','window_ends'):
            add(0,(h,field),lambda field=field:close(fit()['time_calendar'][field],ref['time_calendar'][field],atol=0,rtol=0))
        for field in ('factor','horizon_returns','one_quarter_returns','beta','first_pass_intercept','first_pass_residuals','mean_one_quarter_returns'):
            add(1,(h,field),lambda field=field:close(np.asarray(fit()[field]) if field=='factor' else np.asarray(fit()[field])[...,names()],ref[field]))
    for lag,original in gd.items():
        def ctx():
            candidate=dd[lag];T,mult,R,scales=context(candidate);return candidate,rr[lag],T,mult,R,scales
        for field in ('calendar_T','quarters','first_pass_n'):
            add(2,(lag,field),lambda field=field:close(ctx()[0][field],original[field],atol=0,rtol=0))
        for field in ('center','influence'):
            add(2,(lag,field),lambda field=field:close(ctx()[0][field],ctx()[2]@original[field] if field=='center' else np.asarray(original[field])@ctx()[2].T))
        def fixed_directions():
            row=ctx()[0];names=row['asset_names'];weights=np.asarray(row['spread_weights'])
            mapped=_portfolio_aliases('25sizebm',names)
            if mapped is not None:names=mapped
            order=[names.index(name) for name in original['asset_names']]
            return close(weights[order],fixed_weights()@ctx()[4].T)
        add(2,(lag,'directions'),fixed_directions)
        add(3,(lag,'omega'),lambda:close(ctx()[0]['omega'],ctx()[2]@original['omega']@ctx()[2].T))
        def projected():
            row,_,T,mult,R,scales=ctx();f=row['full_joint'];names=row['asset_names']
            aliases=_portfolio_aliases('25sizebm',names);names=aliases if aliases is not None else names
            order=[names.index(name) for name in original['asset_names']];C=np.asarray(f['contrast']);Co=C[:,order]
            if not close(Co@Co.T,np.eye(24)) or not close(Co@np.ones(25),np.zeros(24)):return False
            U=Co@np.asarray(original['full_joint']['contrast']).T;Tf=linalg.block_diag(*[s*U for s in scales])
            L=linalg.block_diag(*[(C@np.asarray(row['spread_weights'])).T]*3)
            return f['rank']==72 and close(f['center'],Tf@original['full_joint']['center']) and close(f['omega'],Tf@original['full_joint']['omega']@Tf.T) and close(f['spread_map'],L) and close(L@f['center'],row['center']) and close(L@f['omega']@L.T,row['omega'])
        add(3,(lag,'full projection'),projected)
        for mode in ('recalibrated','projected'):
            ref=gr[lag][mode];surface=PriceSurface(original['center'],original['omega'],ref['cutoff']);surface.p=np.asarray(ref['complete']['polynomial']['coefficients'])
            def row():return ctx()[1][mode]
            for field in ('moment_rank','cutoff_df','cutoff'):add(4,(lag,mode,field),lambda field=field:close(row()[field],ref[field]))
            def complete():
                if row()['complete'].get('all_plane') is True:return surface.q0<=surface.cutoff
                if row()['complete'].get('gaussian_projection') is True:
                    return close(ctx()[0]['center'],ctx()[2]@original['center']) and close(ctx()[0]['omega'],ctx()[2]@original['omega']@ctx()[2].T)
                return same_polynomial(canonical_polynomial(row(),ctx()[3]),surface.p)
            add(5,(lag,mode),complete)
            for field in ('Q','accepted'):add(6,(lag,mode,field),lambda field=field:close(row()['complete']['origin'][field],ref['complete']['origin'][field],atol=2e-6))
            for axis,j in (('lambda4_zero',1),('lambda8_zero',0)):
                add(6,(lag,mode,axis),lambda axis=axis,j=j:sets_equal(row()['axes'][axis]['components'],ref['axes'][axis]['components'],ctx()[3][j]) and close(row()['axes'][axis]['Q_nonorigin'],ref['axes'][axis]['Q_nonorigin'],atol=2e-6))
            if mode=='recalibrated':
                for x in ref['critical_lambda4']:
                    add(7,(lag,x),lambda x=x:any(np.isclose(float(v)/ctx()[3][0],x,atol=2e-7,rtol=2e-5) for v in row()['critical_lambda4']))
                def root_evidence():
                    import sympy as sp
                    a=row()['partition_certificate'];variable=sp.symbols('x')
                    def rational(value):
                        f=Fraction(str(value));return sp.Rational(f.numerator,f.denominator)
                    unit=float(a.get('coordinate_scale',.01*ctx()[3][0]))/ctx()[3][0]
                    h=.01/unit
                    co=np.asarray(normalized_coefficients(a['root_polynomial_coefficients']))
                    canonical=co*h**np.arange(len(co)-1,-1,-1)
                    reference_poly=normalized_coefficients(ref['partition_certificate']['root_polynomial_coefficients'])
                    if same_polynomial(canonical,reference_poly,positive=False):
                        covered=set()
                        for bracket in records(a['root_intervals']):
                            lo,hi=(bracket['lower'],bracket['upper']) if isinstance(bracket,dict) else bracket
                            lo,hi=float(Fraction(str(lo)))*unit,float(Fraction(str(hi)))*unit
                            matches={j for j,x in enumerate(ref['critical_lambda4']) if lo-2e-7<=x<=hi+2e-7}
                            if lo>hi or len(matches)!=1:return False
                            covered.update(matches)
                        return len(covered)==len(ref['critical_lambda4'])
                    P=sp.Poly.from_list([rational(v) for v in a['root_polynomial_coefficients']],variable)
                    isolated=P.intervals(eps=sp.Rational(1,10**17))
                    scale=float(a.get('coordinate_scale',.01*ctx()[3][0]))/ctx()[3][0]
                    roots=[float((lo+hi)/2)*scale for ((lo,hi),multiplicity) in isolated]
                    if not all(any(np.isclose(v,x,atol=2e-7,rtol=2e-5) for v in roots) for x in ref['critical_lambda4']):return False
                    supplied=[]
                    for bracket in records(a['root_intervals']):
                        lo,hi=(bracket['lower'],bracket['upper']) if isinstance(bracket,dict) else bracket
                        lo,hi=rational(lo),rational(hi)
                        matches=[bounds for bounds,m in isolated if max(lo,bounds[0])<=min(hi,bounds[1])]
                        if lo>hi or len(matches)!=1:return False
                        supplied.append((lo,hi))
                    return all(any(max(lo,a)<=min(hi,b) for a,b in supplied) for ((lo,hi),m) in isolated)
                add(7,(lag,'root evidence'),root_evidence)
            def slice_good(x,tolerance):
                return any(np.isclose(float(s['lambda4'])/ctx()[3][0],x,atol=2e-7,rtol=2e-5) and sets_equal(s['components'],surface.vertical_slice(x),ctx()[3][1],tolerance) for s in records(row()['slices']))
            for x in SLICES:add(8,(lag,mode,x),lambda x=x:slice_good(x,2e-7))
            for x in ref['critical_lambda4']:add(8,(lag,mode,'critical',x),lambda x=x:slice_good(x,2e-6))
            critical=ref['critical_lambda4'];edges=[-np.inf,*critical,np.inf]
            for lo,hi in zip(edges[:-1],edges[1:]):
                add(8,(lag,mode,'cell',lo,hi),lambda lo=lo,hi=hi:any(lo<float(s['lambda4'])/ctx()[3][0]<hi and slice_good(float(s['lambda4'])/ctx()[3][0],2e-7) for s in records(row()['slices'])))
            for a,b in POINTS:
                add(9,(lag,mode,a,b),lambda a=a,b=b:any(close(np.asarray([p['lambda4'],p['lambda8']])/ctx()[3],[a,b],atol=2e-9) and witness(p,surface,ctx()[2],ctx()[3]) for p in records(row()['witnesses'])))
            def area(a,e):
                mult=ctx()[3];volume=float(np.prod(mult));den=(a['x_bounds'][1]-a['x_bounds'][0])*(a['y_bounds'][1]-a['y_bounds'][0])
                return close(np.asarray(a['x_bounds'])/mult[0],e['x_bounds']) and close(np.asarray(a['y_bounds'])/mult[1],e['y_bounds']) and close(a['fraction'],e['fraction'],atol=3e-6,rtol=0) and close(a['area']/volume,e['area'],atol=3e-6*np.prod(np.diff(e['x_bounds']))*np.prod(np.diff(e['y_bounds'])),rtol=0) and close(a['area']/den,a['fraction'],atol=3e-6,rtol=0) and 0<=float(a['quadrature_error_estimate'])/volume<=1e-8
            add(10,(lag,mode,'window'),lambda:area(row()['areas']['window'],ref['areas']['window']))
            for name,q in indexed(ref['areas']['quadrants'],'quadrant').items():add(10,(lag,mode,name),lambda name=name,q=q:area(index(row()['areas']['quadrants'],'quadrant')[name],q))
            for field in ('lambda4','lambda8','Q','accepted','accepted_count'):
                def grid(field=field):
                    g=row()['grid'];axes=[]
                    for j,k in enumerate(('lambda4','lambda8')):
                        values=np.asarray(g[k])/ctx()[3][j];order=[int(np.argmin(abs(values-v))) for v in GRID]
                        if len(values)!=41 or len(set(order))!=41 or not close(values[order],GRID):return False
                        axes.append(order)
                    if field in ('lambda4','lambda8'):return True
                    if field=='accepted_count':return g[field]==ref['grid'][field]
                    return close(np.asarray(g[field])[np.ix_(*axes)],ref['grid'][field],atol=2e-6)
                add(11,(lag,mode,field),grid)
            def local():
                obj=row()['origin_local'];accepted=surface.origin_q<=surface.cutoff
                if obj['origin_accepted'] is not accepted:return False
                if not accepted:return True
                points=[p for p in records(obj['approach_points']) if p.get('accepted') is True and witness(p,surface,ctx()[2],ctx()[3])]
                norms={float(linalg.norm(np.asarray([p['lambda4'],p['lambda8']])/ctx()[3])) for p in points}
                return obj['isolated'] is False and len(norms)>=3 and 0<min(norms)<1e-5
            add(15,(lag,mode),local)
            for field in ('spread_region_probability','true_nonorigin_compatibility_probability','true_origin_compatibility_probability','empirical_finite_sample_validity'):
                add(18,(lag,mode,field),lambda field=field:close(row()['normal_reference'][field],ref['normal_reference'][field],atol=2e-8))
        frontier=original['frontier'];mid=PriceSurface(original['center'],original['omega'],frontier['isolated_cutoff'])
        def profile():return ctx()[0]['frontier']
        for field in ('origin_Q','limiting_minimum_Q','zero_vector_Q'):
            add(12,(lag,field),lambda field=field:close(profile()[field],frontier[field],atol=2e-6))
        def ratio_scale():return ctx()[5][1]/ctx()[5][2]
        for ratio in frontier['real_stationary_ratios']:
            add(12,(lag,ratio),lambda ratio=ratio:any(np.isclose(float(v)/ratio_scale(),ratio,atol=2e-7,rtol=2e-5) for v in profile()['real_stationary_ratios']))
        add(12,(lag,'infinite direction'),lambda:any(v.get('ratio')=='infinity' and close(v['Q'],frontier['candidates'][-1]['Q'],atol=2e-6) for v in records(profile()['candidates'])))
        def rational_profile():
            a=profile();n=np.asarray(a['profile_numerator'],float)*ratio_scale()**np.arange(len(a['profile_numerator']));den=np.asarray(a['profile_denominator'],float)*ratio_scale()**np.arange(len(a['profile_denominator']))
            return same_polynomial(np.r_[n,den],np.r_[frontier['profile_numerator'],frontier['profile_denominator']])
        add(12,(lag,'whole profile'),rational_profile)
        add(13,lag,lambda:isolation_valid(ctx()[0]['isolation_certificate'],mid))
        for field in ('origin_Q','limiting_minimum_Q','zero_vector_Q','isolated_cutoff'):
            add(14,(lag,field),lambda field=field:close(ctx()[1]['confidence_frontier'][field],gr[lag]['confidence_frontier'][field],atol=2e-6))
        for name,value in frontier['confidence_thresholds'].items():
            def threshold_good(name=name,value=value):
                actual=ctx()[1]['confidence_frontier']['confidence_thresholds']
                observed=actual.get(name,actual['nonisolated']-actual['origin'] if name=='isolated_interval_width' else None)
                return close(observed,value,atol=2e-9,rtol=0)
            add(14,(lag,name),threshold_good)
        def invariant():
            obj=ctx()[0]['invariance'];scales=np.asarray(obj['moment_scales']);R=np.asarray(obj['target_map']);T=linalg.block_diag(*[s*R for s in scales]);base=PriceSurface(ctx()[0]['center'],ctx()[0]['omega']);changed=PriceSurface(obj['transformed_center'],obj['transformed_omega']);mult=scales[0]/scales[1:]
            return min(scales)>0 and abs(linalg.det(R))>1e-12 and close(obj['transformed_center'],T@base.z) and close(obj['transformed_omega'],T@base.omega@T.T) and close(obj['price_multipliers'],mult) and len(obj['checks'])>=3 and all(close(p['original_Q'],base.distance(p['lambda4'],p['lambda8']),atol=2e-6) and close(p['transformed_Q'],changed.distance(p['lambda4']*mult[0],p['lambda8']*mult[1]),atol=2e-6) for p in obj['checks'])
        add(16,lag,invariant)
        for field,value in gr[lag]['comparison'].items():add(19,(lag,field),lambda field=field,value=value:close(ctx()[1]['comparison'][field],value,atol=3e-6))
    for field,value in ed['sensitivity_comparison'].items():add(17,field,lambda field=field,value=value:close(d['sensitivity_comparison'][field],value,atol=3e-6))
    for check,rows in zip(out,units):
        count=sum(v for _,v in rows);check.update(score=count/len(rows) if rows else 0.,evidence=dict(passed_units=count,required_units=len(rows),failed_units=[key for key,value in rows if not value][:24]))
    return out


scientific_grade=scientific_checks


def replay_consistent(ar,ad,cr,cd,expected):
    def view(r,d):
        cases={}
        for row in records(r.get('cases')):
            cases[row['lag']]={mode:{key:row[mode][key] for key in
                ('moment_rank','cutoff_df','cutoff','complete','axes','critical_lambda4','slices','areas','grid','origin_local','normal_reference') if key in row[mode]}
                for mode in ('recalibrated','projected')}
            cases[row['lag']]['confidence_frontier']=row.get('confidence_frontier')
        diag={row['lag']:{key:row[key] for key in ('center','omega','influence','moment_scales','target_map','spread_weights') if key in row} for row in records(d.get('cases'))}
        return cases,diag
    def same(a,b):
        if isinstance(a,dict) and isinstance(b,dict):return a.keys()==b.keys() and all(same(a[k],b[k]) for k in a)
        if isinstance(a,(tuple,list)) and isinstance(b,(tuple,list)):return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
        if type(a) in (float,int) and type(b) in (float,int):return bool(np.isclose(a,b,rtol=2e-5,atol=2e-9))
        return a==b
    try:
        return same(view(ar,ad),view(cr,cd)) or all(c['score']==1 for c in scientific_checks(ar,ad,expected)+scientific_checks(cr,cd,expected))
    except _ERRORS:return False


def visual_context(r,d):
    selections={name:[] for name in FIGURES}
    documents={'results.json':r,'diagnostics.json':d}
    def add(name,path,fields=None):
        file,pointer=path.split(':',1);value=documents[file]
        try:
            for part in pointer.strip('/').split('/'):
                value=value[int(part)] if isinstance(value,list) else value[part]
        except (KeyError,IndexError,ValueError,TypeError):return
        if fields is not None:
            fields=[f for f in fields if isinstance(value,dict) and f in value]
            if not fields:return
        selections[name].append({'path':path,'fields':fields} if fields is not None else path)
    add('source_spreads','results.json:/provenance',['units','directions','price_units'])
    baselines=r.get('baseline',[]);items=baselines.items() if isinstance(baselines,dict) else enumerate(baselines)
    for key,row in items:add('source_spreads',f'results.json:/baseline/{key}',['horizon','factor','beta','mean_one_quarter_returns'])
    cases=r.get('cases',[]);items=cases.items() if isinstance(cases,dict) else enumerate(cases)
    for key,row in items:
        base=f'results.json:/cases/{key}'
        for mode in ('recalibrated','projected'):
            p=base+'/'+mode
            for name in ('joint_uncertainty','geometry_certificate'):add(name,p,['moment_rank','cutoff_df','cutoff'])
            for name in ('price_surface','quartic_slices','geometry_certificate'):add(name,p+'/complete',['origin','all_plane','zero_vector_Q'])
            add('price_surface',p+'/areas/window',['area','fraction','x_bounds','y_bounds'])
            add('quartic_slices',p,['critical_lambda4','slices','axes'])
            add('area_decomposition',p+'/areas')
            for name in ('price_surface','area_decomposition'):add(name,p+'/grid',['accepted_count'])
        add('confidence_frontier',base+'/confidence_frontier')
        add('geometry_certificate',base+'/confidence_frontier')
    correlations={}
    cases=d.get('cases',[]);items=cases.items() if isinstance(cases,dict) else enumerate(cases)
    for key,row in items:
        base=f'diagnostics.json:/cases/{key}'
        for name in ('source_spreads','joint_uncertainty'):add(name,base,['lag','center','omega','moment_scales','target_map'])
        try:
            covariance=np.asarray(row['omega'],float);sd=np.sqrt(np.diag(covariance))
            if covariance.shape==(6,6) and min(sd)>0 and np.isfinite(covariance).all():
                correlations[str(row['lag'])]=(covariance/np.outer(sd,sd)).tolist()
        except _ERRORS:pass
        add('confidence_frontier',base+'/frontier',['origin_Q','limiting_minimum_Q','zero_vector_Q','candidates','best_ratio','angular_profile'])
        for name in ('confidence_frontier','geometry_certificate'):add(name,base+'/isolation_certificate',['cutoff','confidence','epsilon_decimal'])
    scopes={};projections={}
    for name,items in selections.items():
        scopes[name]=[]
        for item in items:
            path=item['path'] if isinstance(item,dict) else item
            scopes[name].append(path)
            if isinstance(item,dict):
                projections[path]=list(dict.fromkeys([*projections.get(path,[]),*item['fields']]))
        scopes[name]=list(dict.fromkeys(scopes[name]))
    return dict(summary=dict(figures=FIGURES,scope='Actual candidate fields only; complete surface, grid, area and confidence thresholds differ.',
        target='Fixed SMB/HML spreads with two common horizon prices',
        threshold_width='isolated_interval_width preserves small threshold differences in compact displays',
        candidate_derived_correlations=correlations,
        correlation_scope='Derived only from this candidate covariance, in its declared moment basis. Use for visible two-decimal heatmap relations; exact scientific covariance is program-graded. Do not recalculate every heatmap cell.'),
        paths=list(dict.fromkeys(path for paths in scopes.values() for path in paths)),
        figure_paths=scopes,projections=projections)
