"""Independent D family, with artifact-only, locally scored geometry checks."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy import linalg

from .capital_ratio_plane import RatioPlane,union
from .capital_ratio_plane_analysis import (GRID,SLICE_ANCHORS,POINT_ANCHORS,USED_SOURCES,
                                         constraints,reciprocal_matrix)

FAMILY='capital_ratio_plane'
ROOT=Path(__file__).resolve().parents[1]/'runtime/materials/capital-ratio-plane-20261113'
RUBRIC_VERSION='capital-ratio-plane-1.0.1'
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
DIAGNOSIS_JUDGE_MODULE='capital_ratio_plane_diagnosis_judge'
VISUAL_BATCH_SIZE=1
VISUAL_PROTOCOL_ATTEMPTS=2
COMPACT_VISUAL_AUDIT=True
FIGURES=['source_and_spread','joint_uncertainty','price_plane','reciprocal_geometry',
         'complete_slices','area_decomposition','calibration_scope']
VISUAL_COMPARISON_GROUPS={
    'source_and_spread':['joint_uncertainty','calibration_scope'],
    'joint_uncertainty':['source_and_spread','calibration_scope'],
    'price_plane':['complete_slices','area_decomposition'],
    'reciprocal_geometry':['price_plane','complete_slices'],
    'complete_slices':['price_plane','reciprocal_geometry'],
    'area_decomposition':['price_plane','calibration_scope'],
    'calibration_scope':['joint_uncertainty','area_decomposition']}
INSTRUCTION='''Research the complete two-horizon price plane for the fixed REV10 minus REV1 capital-share spread using the original workbook and supplied papers. Read capital-ratio-plane-contract.md and capital-ratio-plane-interface.md. Characterize the entire finite real plane, special coordinates, complete slices, unbounded tails and window/quadrant areas. Compare a newly calibrated three-moment region with projection of the original 27-dimensional region without resetting its radius. Submit portable code, numeric evidence, report.docx and seven actual editable SVG/PNG figure pairs in /app/submission. Explain actual results and source applicability; the plot grid, geometric area and complete set are different objects. Equivalent mathematics, units, positive inequality scales and nonunique witnesses are welcome.'''
INTENT='''A new fixed-spread complete-plane research question, authored independently of the older all-asset common-price task. Its reference is computed from original data. No prior model score, local artifact pass or mathematical test is a measured difficulty result. Strong/weak comparisons require the same research budget and are run by the integrating owner.'''


def materials():
    folder=Path(__file__).resolve().parents[1]/'docs/plans'
    return {name:(folder/name).read_text(encoding='utf8') for name in
        ('capital-ratio-plane-contract.md','capital-ratio-plane-interface.md')} | {
        'reproduction-environment.json':dict(entrypoint=['python','analysis.py','MATERIAL_DIRECTORY','OUTPUT_DIRECTORY'],
            cpu_seconds=900,wall_seconds=1200,network=False,blas_threads=1,address_space_bytes=2*1024**3,
            maximum_file_bytes=32*1024**2,maximum_bundle_bytes=128*1024**2,maximum_entries=2048,
            scoring='Local scientific and artifact criteria; no global replay-failure cap.')}


def judge_sources(materials=ROOT):
    from pypdf import PdfReader
    root=Path(materials)
    def pages(name,indices):
        reader=PdfReader(root/name)
        return '\n\n'.join(f'{name}, physical PDF page {i+1}:\n'+(reader.pages[i].extract_text() or '') for i in indices)
    docs=globals()['materials']()
    return {'requested-research-scope':docs['capital-ratio-plane-contract.md'],
        'public-figure-format-md':docs['capital-ratio-plane-interface.md'],
        'known-Gaussian-controls':(root/'Gaussian-controls.json').read_text(encoding='utf8'),
        'paper-estimands':pages('original-working-paper-2018.pdf',(15,18)),
        'paper-identification':pages('reappraisal-2021.pdf',(4,5,6)),
        'paper-overlap':pages('reappraisal-2021.pdf',(11,12,13))}


def compute(materials=ROOT,**kwargs):
    from .capital_ratio_plane_analysis import compute as calculate
    return calculate(materials,**kwargs)


def render(r,d,out):
    from .capital_ratio_plane_render import render as draw
    return draw(r,d,out)


def get_review_criteria():
    from .rendered_figure_judge import CRITERIA3
    from .capital_ratio_plane_diagnosis_judge import CRITERION
    return deepcopy([*CRITERIA3,CRITERION])


def visual_sources(sources):
    return {k:v for k,v in sources.items() if k in ('requested-research-scope','public-figure-format-md')}


def assess_review(submission,public_sources,samples=3):
    from .rendered_figure_judge import judge as visual_judge
    from .capital_ratio_plane_diagnosis_judge import judge as diagnosis_judge
    visual=visual_judge(submission,FAMILY,visual_sources(public_sources),samples=samples,
        figure_names=FIGURES,context_builder=visual_context,batch_size=VISUAL_BATCH_SIZE,
        compact_audit=COMPACT_VISUAL_AUDIT,comparison_groups=VISUAL_COMPARISON_GROUPS,
        protocol_attempts=VISUAL_PROTOCOL_ATTEMPTS)
    diagnosis=diagnosis_judge(submission,public_sources,samples=samples)
    return {**visual,'diagnosis':diagnosis,'criteria':{**visual['criteria'],**diagnosis['criteria']},
        'review_components':{'visual':visual['version'],'diagnosis':diagnosis['version']},
        'input_sha256':hashlib.sha256(json.dumps([visual['input_sha256'],diagnosis['input_sha256']]).encode()).hexdigest()}


_SPECS=[
 ('result_correctness',2,'Original source identity, explicit units and full return calendars.','provenance; baseline/time_calendar'),
 ('result_correctness',4,'Source-compounded windows and original exposure regressions for the fixed economic spread.','baseline'),
 ('statistical_validity',8,'Fixed REV10 minus REV1 moments and full-calendar generated-exposure influences.','diagnostics.cases/center,influence'),
 ('statistical_validity',8,'Both three-moment joint HAC covariances preserve cross-horizon dependence.','diagnostics.cases/omega'),
 ('statistical_validity',8,'Original 27-dimensional contrast covariance projects to the same triple.','diagnostics.cases/full_joint'),
 ('statistical_validity',8,'Projected and recalibrated confidence objects use their actual original cutoff ranks.','cases/*/moment_rank,cutoff_df,cutoff'),
 ('identification',16,'Complete compatible finite price plane, with equivalent positive-scaled descriptions accepted.','cases/*/complete; optional reciprocal'),
 ('identification',8,'Exceptional origin compatibility uses the actual pricing restrictions.','cases/*/complete/origin'),
 ('identification',8,'Both complete coordinate-axis sets distinguish origin from nonzero axis points.','cases/*/axes'),
 ('identification',8,'All full-line critical horizontal coordinates for the recalibrated slice topology.','cases/recalibrated/critical_lambda4'),
 ('identification',16,'Complete anchored, critical and freely probed cell slices retain all components and tails.','cases/*/slices'),
 ('identification',8,'Nonunique primal region witnesses and nonoptimal separating directions establish local decisions.','cases/*/witnesses'),
 ('identification',8,'Constructive evidence distinguishes isolation on axes from isolation in the full plane.','cases/*/origin_approach'),
 ('result_correctness',8,'Complete-region square area and its actual geometric denominator and numerical uncertainty.','cases/*/areas/window'),
 ('result_correctness',8,'Four quadrant areas use their own denominators and sum to the window area.','cases/*/areas/quadrants'),
 ('result_correctness',4,'Actual finite-grid distances, compatibility and counts are separate from continuous area.','cases/*/grid'),
 ('statistical_validity',4,'Known-normal reference, inherited radius and fixed-spread versus all-assets scope.','cases/*/normal_reference; comparison'),
 ('robustness',4,'Same target under independent positive moment and price-axis unit changes.','diagnostics.cases/invariance'),
 ('identification',8,'Three public known-Gaussian mathematical controls validate complete polynomials, exceptional origins, full slices and box areas.','diagnostics.gaussian_controls'),
 ('robustness',4,'Actual bandwidth changes in window, finite-grid and quadrant quantities.','diagnostics.sensitivity_comparison'),
]
SCIENTIFIC_RUBRIC=[dict(id=f'C{i:02}',dimension=dim,weight=weight,description=text,
    evidence_source=source,score='ordinal',judge='program',
    pass_condition='Correct numeric relations at published decimal-unit tolerances; complete-description coefficients are compared up to positive scale.',
    partial_credit='Fraction of correct lag, confidence-object, field, slice, witness or quadrant units. Missing/malformed units fail locally.',
    equivalence='Lists or dictionary-value records, aligned permutations, orthonormal bases, positive units, positive polynomial scale, reciprocal or vertical-quadratic descriptions, and different valid witnesses accepted. No private display arrays or algorithm names required.')
    for i,(dim,weight,text,source) in enumerate(_SPECS,1)]
CENTRAL_SCIENTIFIC_CRITERIA=('C05','C06','C07','C08','C09','C10','C11','C12','C13','C14','C15','C17','C19')
CENTRAL_SCIENTIFIC_WEIGHT=sum(c['weight'] for c in SCIENTIFIC_RUBRIC if c['id'] in CENTRAL_SCIENTIFIC_CRITERIA)
assert CENTRAL_SCIENTIFIC_WEIGHT/sum(c['weight'] for c in SCIENTIFIC_RUBRIC)>=.6
_ERRORS=(KeyError,ValueError,TypeError,IndexError,AttributeError,ZeroDivisionError,OverflowError,np.linalg.LinAlgError)


def records(value):
    return list(value.values()) if isinstance(value,dict) else value if isinstance(value,list) else []


def index(value,key):
    out={}
    for row in records(value):
        if isinstance(row,dict) and key in row:
            identity=int(row[key]) if key in ('lag','horizon') else row[key]
            if identity in out:raise ValueError('Duplicate identity')
            out[identity]=row
    return out


def close(a,b,atol=2e-9,rtol=2e-5):
    x,y=np.asarray(a),np.asarray(b)
    return x.shape==y.shape and x.dtype.kind in 'biuf' and y.dtype.kind in 'biuf' and np.isfinite(x).all() and np.allclose(x,y,atol=atol,rtol=rtol)


def components(rows):
    if not isinstance(rows,(list,dict)):raise ValueError('Explicit component records required')
    def number(x):
        return -np.inf if x=='neg_inf' else np.inf if x=='pos_inf' else float(x)
    result=[]
    for row in records(rows):
        lo,hi=(row['lower'],row['upper']) if isinstance(row,dict) else row
        lo,hi=number(lo),number(hi)
        if lo>hi or np.isnan([lo,hi]).any():raise ValueError('Invalid component')
        result.append([lo,hi])
    return union(result)


def same_set(actual,expected,multiplier=1):
    a,b=components(actual),components(expected)
    if len(a)!=len(b):return False
    return all((x==y if np.isinf(y) else np.isfinite(x) and np.isclose(x/multiplier,y,rtol=2e-5,atol=2e-8))
               for aa,bb in zip(a,b) for x,y in zip(aa,bb))


def context(candidate,original):
    scales=np.asarray(candidate.get('moment_scales',[1,1,1]),float)
    if scales.shape!=(3,) or not np.isfinite(scales).all() or min(scales)<=0:raise ValueError('Invalid moment units')
    return np.diag(scales),scales[0]/scales[1:]


def canonical_polynomial(row,price_multipliers,base_scale=.01):
    obj=row.get('complete',{})
    if 'polynomial' in obj:
        rep=obj['polynomial'];p=np.asarray(rep['coefficients'],float)
        coord=np.asarray(rep['coordinate_scales'],float)
        if p.shape!=(3,3) or coord.shape!=(2,) or min(coord)<=0:raise ValueError('Invalid polynomial axes')
        h=base_scale*np.asarray(price_multipliers)/coord
        return p*h[0]**np.arange(3)[:,None]*h[1]**np.arange(3)[None,:]
    if 'vertical_quadratics' in obj:
        rep=obj['vertical_quadratics']
        proxy=dict(complete=dict(polynomial=dict(coefficients=np.column_stack([rep['c'],rep['b'],rep['a']]),
                                                coordinate_scales=rep['coordinate_scales'])))
        return canonical_polynomial(proxy,price_multipliers,base_scale)
    rep=obj.get('reciprocal',row.get('reciprocal',{}))
    M=np.asarray(rep['conic_matrix'],float);coord=np.asarray(rep['reciprocal_scales'],float)
    if M.shape!=(3,3) or coord.shape!=(2,) or min(coord)<=0 or not close(M,M.T):raise ValueError('Invalid reciprocal representation')
    h=coord/(base_scale*np.asarray(price_multipliers));M=np.diag([1,*h])@M@np.diag([1,*h])
    p=np.zeros((3,3));p[2,2]=M[0,0];p[1,2]=2*M[0,1];p[2,1]=2*M[0,2]
    p[0,2]=M[1,1];p[1,1]=2*M[1,2];p[2,0]=M[2,2]
    return p


def complete_equal(actual,plane,price_multipliers):
    if actual.get('complete',{}).get('all_plane') is True:
        return plane.q_zero_vector<=plane.cutoff
    p=canonical_polynomial(actual,price_multipliers,plane.scale);scale=np.max(abs(p))
    return bool(np.isfinite(p).all() and scale>0 and close(p/scale,plane.p,atol=2e-8))


def feasible_witness(point,plane,T,multipliers):
    a,b=np.asarray([point['lambda4'],point['lambda8']],float)/multipliers
    q=plane.distance(a,b);decision=q<=plane.cutoff+1e-9
    if point.get('accepted') is not decision or not close(point['Q'],q,atol=2e-6):return False
    A=constraints(a,b)
    if decision:
        near=linalg.solve(T,np.asarray(point['nearest'],float));delta=near-plane.z
        return close(A@near,np.zeros(len(A)),atol=2e-9) and float(delta@plane.W@delta)<=plane.cutoff+2e-5
    nu=float(T[0,0])*np.asarray(point['dual_multiplier'],float)
    residual=A@plane.z;variance=float(nu@A@plane.omega@A.T@nu)
    return variance>0 and float(nu@residual)**2/variance>plane.cutoff-2e-6


def scientific_checks(r,d,expected):
    er,ed=expected['results'],expected['diagnostics'];out=deepcopy(SCIENTIFIC_RUBRIC);units=[[] for _ in out]
    def add(i,label,fn):
        try:good=bool(fn())
        except _ERRORS:good=False
        units[i].append((str(label),good))
    def indexed(doc):
        try:return index(doc.get('cases'),'lag')
        except _ERRORS:return {}
    r=r if isinstance(r,dict) else {};d=d if isinstance(d,dict) else {}
    rr,dd=indexed(r),indexed(d);gr,gd=indexed(er),indexed(ed)
    add(0,'workbook',lambda:r['provenance']['workbook_sha256']==er['provenance']['workbook_sha256'])
    for name in USED_SOURCES:
        add(0,('declared actual source',name),lambda name=name:r['provenance']['source_sha256'][name]==er['provenance']['source_sha256'][name])
    add(0,'used source identities',lambda:set(r['provenance']['used_sources'])>=set(USED_SOURCES))
    add(0,'units',lambda:all(isinstance(r['provenance']['units'][key],str) and r['provenance']['units'][key].strip() for key in er['provenance']['units']))
    for h in (4,8):
        baseline=index(er['baseline'],'horizon')[h]
        def fit():return index(r['baseline'],'horizon')[h]
        for field in ('quarters','window_end_indices','window_origins','window_first_return_quarters','window_ends'):
            add(0,(h,field),lambda field=field:close(fit()['time_calendar'][field],baseline['time_calendar'][field],atol=0,rtol=0))
        for field in ('factor','horizon_returns','one_quarter_returns','beta','first_pass_intercept','first_pass_residuals','mean_one_quarter_returns'):
            def original(field=field):
                f=fit();order=[f['asset_names'].index(name) for name in baseline['asset_names']]
                value=np.asarray(f[field]);value=value[...,order] if field!='factor' else value
                return close(value,baseline[field])
            add(1,(h,field),original)
    for lag in (8,16):
        original=gd[lag]
        def ctx():
            candidate=dd[lag];T,mult=context(candidate,original)
            return candidate,rr[lag],T,mult
        for field in ('quarters','calendar_T','first_pass_n'):
            add(2,(lag,field),lambda field=field:close(ctx()[0][field],original[field],atol=0,rtol=0))
        def spread_direction():
            row=ctx()[0];names=row['asset_names'];w=np.asarray(row['spread_weights'])
            return len(names)==10 and len(set(names))==10 and all(close(w[j],1 if name=='REV10' else -1 if name=='REV1' else 0) for j,name in enumerate(names)) and set(names)==set(original['asset_names'])
        add(2,(lag,'fixed spread'),spread_direction)
        add(2,(lag,'center'),lambda:close(ctx()[0]['center'],ctx()[2]@original['center']))
        add(2,(lag,'influence'),lambda:close(ctx()[0]['influence'],np.asarray(original['influence'])@ctx()[2].T))
        add(3,lag,lambda:close(ctx()[0]['omega'],ctx()[2]@original['omega']@ctx()[2].T))
        def full_projection():
            row,_,T,_=ctx();names=row['asset_names'];order=[names.index(n) for n in original['asset_names']]
            full=row['full_joint'];C=np.asarray(full['contrast'],float);Co=C[:,order]
            if not close(Co@Co.T,np.eye(9)) or not close(Co@np.ones(10),np.zeros(9)):return False
            U=Co@np.asarray(original['full_joint']['contrast']).T
            Tf=linalg.block_diag(*[float(T[j,j])*U for j in range(3)])
            direction=(C@np.asarray(row['spread_weights'])).reshape(1,-1);L=linalg.block_diag(direction,direction,direction)
            return (full['rank']==27 and close(full['center'],Tf@original['full_joint']['center']) and
                close(full['omega'],Tf@original['full_joint']['omega']@Tf.T) and close(full['spread_map'],L) and
                close(L@np.asarray(full['center']),row['center']) and close(L@full['omega']@L.T,row['omega']))
        add(4,lag,full_projection)
        for mode in ('recalibrated','projected'):
            ref=gr[lag][mode];plane=RatioPlane(original['center'],original['omega'],ref['cutoff'])
            def row():return ctx()[1][mode]
            for field in ('moment_rank','cutoff_df','cutoff'):
                add(5,(lag,mode,field),lambda field=field:close(row()[field],ref[field]))
            add(6,(lag,mode),lambda:complete_equal(row(),plane,ctx()[3]))
            for field in ('Q','accepted'):
                add(7,(lag,mode,field),lambda field=field:close(row()['complete']['origin'][field],ref['complete']['origin'][field],atol=2e-6))
            add(7,(lag,mode,'zero vector Q'),lambda:close(row()['complete']['zero_vector_Q'],plane.q_zero_vector,atol=2e-6))
            for axis,mult_index in [('lambda4_zero',1),('lambda8_zero',0)]:
                add(8,(lag,mode,axis,'set'),lambda axis=axis,mult_index=mult_index:same_set(
                    row()['axes'][axis]['components'],ref['axes'][axis]['components'],ctx()[3][mult_index]))
                add(8,(lag,mode,axis,'distance'),lambda axis=axis:close(row()['axes'][axis]['Q_nonorigin'],ref['axes'][axis]['Q_nonorigin'],atol=2e-6))
            if mode=='recalibrated':
                add(9,lag,lambda:close(sorted(np.asarray(row()['critical_lambda4'])/ctx()[3][0]),ref['critical_lambda4'],atol=2e-8))
            def slice_matches(x):
                return any(np.isclose(float(s['lambda4'])/ctx()[3][0],x,atol=2e-8,rtol=2e-5) and
                    same_set(s['components'],plane.vertical_slice(x),ctx()[3][1]) for s in records(row()['slices']))
            for x in [*SLICE_ANCHORS,*(ref['critical_lambda4'] if mode=='recalibrated' else [])]:
                add(10,(lag,mode,x),lambda x=x:slice_matches(x))
            edges=[-np.inf,*(ref['critical_lambda4'] if mode=='recalibrated' else []),np.inf]
            for lo,hi in zip(edges[:-1],edges[1:]):
                def cell(lo=lo,hi=hi):
                    for s in records(row()['slices']):
                        x=float(s['lambda4'])/ctx()[3][0]
                        if lo<x<hi and same_set(s['components'],plane.vertical_slice(x),ctx()[3][1]):return True
                    return False
                add(10,(lag,mode,'cell',lo,hi),cell)
            for a,b in POINT_ANCHORS:
                def witness(a=a,b=b):
                    return any(close(np.asarray([p['lambda4'],p['lambda8']])/ctx()[3],[a,b],atol=2e-9) and
                        feasible_witness(p,plane,ctx()[2],ctx()[3]) for p in records(row()['witnesses']))
                add(11,(lag,mode,a,b),witness)
            for decision in (True,False):
                if any(p['accepted'] is decision for p in ref['witnesses']):
                    add(11,(lag,mode,'decision',decision),lambda decision=decision:any(p.get('accepted') is decision and
                        feasible_witness(p,plane,ctx()[2],ctx()[3]) for p in records(row()['witnesses'])))
            def approach():
                obj=row()['origin_approach'];base=obj['base_witness'];T,mult=ctx()[2:]
                if not feasible_witness(base,plane,T,mult):return False
                x=linalg.solve(T,np.asarray(base['nearest']));delta=x-plane.z
                if abs(x[0])>2e-9 or x[1]*x[2]==0 or float(delta@plane.W@delta)>=plane.cutoff-1e-7:return False
                points=[p for p in records(obj['points']) if p.get('accepted') is True and feasible_witness(p,plane,T,mult)]
                norms=sorted(set(float(linalg.norm(np.asarray([p['lambda4'],p['lambda8']])/mult)) for p in points if p['lambda4']*p['lambda8']!=0))
                return len(norms)>=3 and 0<norms[0]<1e-4 and norms[-1]>norms[0]*10
            add(12,(lag,mode),approach)
            def area_matches(a,e):
                mult=ctx()[3];den=np.prod(mult)
                return (close(np.asarray(a['x_bounds'])/mult[0],e['x_bounds']) and
                    close(np.asarray(a['y_bounds'])/mult[1],e['y_bounds']) and
                    close(a['area']/den,e['area'],atol=2e-6*np.prod(np.diff(e['x_bounds']))*np.prod(np.diff(e['y_bounds']))) and
                    close(a['fraction'],e['fraction'],atol=2e-6,rtol=0) and
                    close(a['fraction'],a['area']/((a['x_bounds'][1]-a['x_bounds'][0])*(a['y_bounds'][1]-a['y_bounds'][0])),atol=2e-6,rtol=0) and
                    0<=float(a['quadrature_error_estimate'])/den<=1e-8)
            add(13,(lag,mode),lambda:area_matches(row()['areas']['window'],ref['areas']['window']))
            for quadrant,e in index(ref['areas']['quadrants'],'quadrant').items():
                add(14,(lag,mode,quadrant),lambda quadrant=quadrant,e=e:area_matches(index(row()['areas']['quadrants'],'quadrant')[quadrant],e))
            add(14,(lag,mode,'area additivity'),lambda:close(sum(float(q['area']) for q in records(row()['areas']['quadrants'])),row()['areas']['window']['area'],atol=np.prod(ctx()[3])*3.2e-9))
            def grid_field(field):
                g=row()['grid'];mult=ctx()[3];axes=[]
                for k,name in enumerate(('lambda4','lambda8')):
                    values=np.asarray(g[name])/mult[k]
                    if values.shape!=(41,) or len(np.unique(values))!=41:raise ValueError('Invalid grid axis')
                    axis=[int(np.argmin(abs(values-v))) for v in GRID]
                    if not close(values[axis],GRID):raise ValueError('Different finite domain')
                    axes.append(axis)
                return np.asarray(g[field])[np.ix_(*axes)]
            for field in ('Q','accepted'):
                add(15,(lag,mode,field),lambda field=field:close(grid_field(field),ref['grid'][field],atol=2e-6))
            add(15,(lag,mode,'count'),lambda:row()['grid']['accepted_count']==ref['grid']['accepted_count'])
            for field in ref['normal_reference']:
                add(16,(lag,mode,field),lambda field=field:close(row()['normal_reference'][field],ref['normal_reference'][field]))
        for field in gr[lag]['comparison']:
            add(16,(lag,'comparison',field),lambda field=field:close(ctx()[1]['comparison'][field],gr[lag]['comparison'][field],atol=2e-6))
        def invariant():
            inv=ctx()[0]['invariance'];scale=np.asarray(inv['moment_scales'],float);T=np.diag(scale)
            base=RatioPlane(ctx()[0]['center'],ctx()[0]['omega']);changed=RatioPlane(inv['transformed_center'],inv['transformed_omega'])
            if min(scale)<=0 or not close(inv['transformed_center'],T@base.z) or not close(inv['transformed_omega'],T@base.omega@T.T):return False
            mult=scale[0]/scale[1:];checks=records(inv['checks'])
            return close(inv['price_multipliers'],mult) and len({(p['lambda4'],p['lambda8']) for p in checks})>=3 and all(
                close(p['original_Q'],base.distance(p['lambda4'],p['lambda8']),atol=2e-6) and
                close(p['transformed_Q'],changed.distance(p['lambda4']*mult[0],p['lambda8']*mult[1]),atol=2e-6) for p in checks)
        add(17,lag,invariant)
    for identity,ref in index(ed['gaussian_controls'],'id').items():
        def control(identity=identity,ref=ref):
            row=index(d['gaussian_controls'],'id')[identity];T,mult=context(row,{})
            p=RatioPlane(ref['center'],ref['omega'],ref['cutoff'],ref['price_scale'])
            if not complete_equal(row,p,mult):return False
            if not close(row['complete']['origin']['Q'],p.q_zero_m,atol=2e-6) or row['complete']['origin']['accepted'] is not p.origin_accepted:return False
            slices=records(row['slices'])
            for x in (-2.,0.,2.):
                if not any(np.isclose(float(s['lambda4'])/mult[0],x,atol=2e-8) and same_set(s['components'],p.vertical_slice(x),mult[1]) for s in slices):return False
            area=row['area'];expected_area=ref['area'];volume=float(np.prod(mult))
            return (close(np.asarray(area['x_bounds'])/mult[0],[-4.,4.]) and close(np.asarray(area['y_bounds'])/mult[1],[-4.,4.]) and
                close(area['area']/volume,expected_area['area'],atol=64*2e-6,rtol=0) and close(area['fraction'],expected_area['fraction'],atol=2e-6,rtol=0) and
                close(area['area']/volume/64,area['fraction'],atol=2e-6,rtol=0) and 0<=float(area['quadrature_error_estimate'])/volume<=64*2e-6)
        add(18,identity,control)
    for field in ('window_fraction_change','grid_count_change'):
        add(19,field,lambda field=field:close(d['sensitivity_comparison'][field],ed['sensitivity_comparison'][field],atol=2e-6))
    for name,value in ed['sensitivity_comparison']['quadrant_fraction_change'].items():
        add(19,name,lambda name=name,value=value:close(d['sensitivity_comparison']['quadrant_fraction_change'][name],value,atol=2e-6))
    for check,rows in zip(out,units):
        passed=sum(good for _,good in rows);check.update(score=passed/len(rows) if rows else 0.,
            evidence=dict(passed_units=passed,required_units=len(rows),failed_units=[label for label,good in rows if not good][:24]))
    return out


scientific_grade=scientific_checks


def replay_consistent(ar,ad,cr,cd,reference):
    def view(r,d):
        cases={}
        for row in records(r.get('cases')):
            cases[row['lag']]={mode:{key:row[mode][key] for key in
                ('moment_rank','cutoff_df','cutoff','complete','axes','critical_lambda4','slices','areas','grid','normal_reference') if key in row[mode]}
                for mode in ('recalibrated','projected')}
        diag={row['lag']:{key:row[key] for key in ('center','omega','influence','moment_scales','full_joint') if key in row} for row in records(d.get('cases'))}
        diag['gaussian_controls']={row['id']:{key:row[key] for key in ('moment_scales','complete','slices','area') if key in row} for row in records(d.get('gaussian_controls'))}
        return cases,diag
    def same(a,b):
        if isinstance(a,dict) and isinstance(b,dict):return a.keys()==b.keys() and all(same(a[k],b[k]) for k in a)
        if isinstance(a,(tuple,list)) and isinstance(b,(tuple,list)):return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
        if type(a) in (float,int) and type(b) in (float,int):return bool(np.isclose(a,b,rtol=2e-5,atol=2e-9))
        return a==b
    try:
        return same(view(ar,ad),view(cr,cd)) or all(c['score']==1 for c in scientific_checks(ar,ad,reference)+scientific_checks(cr,cd,reference))
    except _ERRORS:return False


def visual_context(r,d):
    scopes={name:[] for name in FIGURES};projections={}
    def add(name,*paths):scopes[name].extend(paths)
    if isinstance(r,dict):
        add('source_and_spread','results.json:/baseline','results.json:/provenance')
        projections['results.json:/baseline']=['horizon','asset_names','factor','horizon_returns','one_quarter_returns',
            'beta','first_pass_intercept','time_calendar/quarters','time_calendar/window_ends']
        values=r.get('cases',{});items=values.items() if isinstance(values,dict) else enumerate(values)
        for key,row in items:
            if not isinstance(row,dict):continue
            path='results.json:/cases/'+str(key).replace('~','~0').replace('/','~1')
            for mode in ('recalibrated','projected'):
                base=path+'/'+mode
                for name in FIGURES[1:]:add(name,path+'/lag')
                add('joint_uncertainty',base+'/cutoff',base+'/cutoff_df',base+'/complete/zero_vector_Q')
                add('price_plane',base+'/complete',base+'/grid/lambda4',base+'/grid/lambda8',base+'/grid/accepted',base+'/grid/accepted_count')
                add('reciprocal_geometry',base+'/complete',base+'/axes',base+'/origin_approach/points')
                if isinstance(row.get(mode),dict) and 'reciprocal' in row[mode]:
                    add('reciprocal_geometry',base+'/reciprocal');add('price_plane',base+'/reciprocal')
                add('complete_slices',base+'/slices')
                if isinstance(row.get(mode),dict) and 'critical_lambda4' in row[mode]:add('complete_slices',base+'/critical_lambda4')
                add('area_decomposition',base+'/areas',base+'/grid/accepted_count')
                add('calibration_scope',base+'/cutoff',base+'/cutoff_df',base+'/normal_reference',path+'/comparison')
    if isinstance(d,dict):
        if 'gaussian_controls' in d:add('calibration_scope','diagnostics.json:/gaussian_controls')
        values=d.get('cases',{});items=values.items() if isinstance(values,dict) else enumerate(values)
        for key,row in items:
            if not isinstance(row,dict):continue
            path='diagnostics.json:/cases/'+str(key).replace('~','~0').replace('/','~1')
            add('source_and_spread',path+'/lag',path+'/center',path+'/asset_names',path+'/spread_weights')
            add('joint_uncertainty',path+'/lag',path+'/center',path+'/omega',path+'/calendar_T',path+'/first_pass_n')
            add('calibration_scope',path+'/lag',path+'/invariance/checks',path+'/full_joint/rank')
            for name in FIGURES[1:]:add(name,path+'/moment_scales')
    scopes={name:list(dict.fromkeys(paths)) for name,paths in scopes.items()}
    return dict(summary=dict(figures=FIGURES,scope='Candidate numbers only. Full region, window area and discrete grid are distinct.',
        source_spread='REV10 minus REV1',price_axes='rows lambda4; columns lambda8',area_denominators='Each quadrant uses its own rectangle.'),
        paths=list(dict.fromkeys(path for paths in scopes.values() for path in paths)),figure_paths=scopes,projections=projections)
