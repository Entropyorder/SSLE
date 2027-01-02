"""Public retirement research deliverables and artifact-only scientific grading."""
from copy import deepcopy
from pathlib import Path
import json
import numpy as np
from . import fuzzy_rd_analysis as analysis
from . import fuzzy_rd as core

ROOT = analysis.ROOT
RUBRIC_VERSION = 'fuzzy-rd-research-1.0.0'
NARRATIVE_JUDGE = True
RENDERED_REVIEW = True
DIFFICULTY_THRESHOLD = .5
REPLAY_CONSISTENCY = True
VISUAL_BATCH_SIZE = 1
FIGURES = ['support','weights','ar_profiles','confidence_sets','bandwidth_bias','joint_contrast','calibration_audit']
INSTRUCTION = '''Audit whether the empirical retirement-consumption conclusions and curvature calibration in the supplied original study and replication script are supported by their methods and data. Use the original observations and the research objects in /app/input/fuzzy-rd-research-contract.md, with the article and Figure 1 as a scientific anchor. Deliver a reproducible analysis, an evidence-based Word research briefing with the seven coordinated figure groups, editable SVGs and matching PNGs, machine-readable results and diagnostics, and a provenance record in /app/submission. The public result interface states the evidence fields; scientifically equivalent algorithms, row orderings and visual layouts are acceptable. Explain any implementation discrepancy, its actual inferential consequence, and which conclusions survive the support and smoothness comparisons. Keep research claims within the information and assumptions supported by these materials.'''
INTENT = '''A maintainer-ready statistical research audit anchored to a real archived replication script and its paper: diagnose whether coefficient-based smoothness calibration expresses the defined functional under equivalent regression bases, implement that functional reproducibly, and quantify its matched inferential consequence without claiming data-dependent heuristic curvature is known truth. Supporting research assesses actual discrete support, local smoothing bias, joint outcome/first-stage covariance, complete fixed-bandwidth test inversion and candidate-specific bandwidth profiles. Seven linked figures express what the actual data and uncertainty permit. The author's actual ln(c)/retirement analysis is distinguished from the new ln(cn)/contrast extensions. No model score or qualification is inherited from older DID/capital tasks. Scientific correctness is program-graded; visible encoding, occlusion and cross-figure/report meaning are independently reviewed without gold answers. Genuine difficulty remains to be measured, not guaranteed by output count or certificate volume.'''

def get_review_criteria():
    from .rendered_figure_judge import CRITERIA3
    from .research_diagnosis_judge import CRITERION
    return deepcopy([*CRITERIA3,CRITERION])

def assess_review(submission,public_sources,samples=3):
    import hashlib
    from .rendered_figure_judge import judge as visual_judge
    from .research_diagnosis_judge import judge as diagnosis_judge
    visual=visual_judge(submission,'fuzzy_rd',visual_sources(public_sources),samples=samples,
        figure_names=FIGURES,context_builder=visual_context,batch_size=VISUAL_BATCH_SIZE)
    diagnosis=diagnosis_judge(submission,public_sources,samples=samples)
    result=dict(visual)
    result['diagnosis']=diagnosis
    result['criteria']={**visual['criteria'],**diagnosis['criteria']}
    result['review_components']={'visual':visual['version'],'diagnosis':diagnosis['version']}
    result['input_sha256']=hashlib.sha256(json.dumps({'visual':visual['input_sha256'],
        'diagnosis':diagnosis['input_sha256']},sort_keys=True).encode('utf8')).hexdigest()
    return result


def visual_sources(public_sources):
    # Original code and paper-method auditing belongs to D01. These visual
    # checks need the public deliverable contract, candidate numbers and report.
    # Do not invite a second exact-science audit in every image request.
    names={'requested-research-scope','public-figure-format-md','public-fuzzy-rd-output-interface-md'}
    return {k:v for k,v in public_sources.items() if k in names}

def materials():
    path=Path(__file__).resolve().parents[1]/'docs/plans/fuzzy-rd-research-contract.md'
    return {'fuzzy-rd-research-contract.md':path.read_text(encoding='utf8'),
            'fuzzy-rd-output-interface.md': OUTPUT_INTERFACE}

OUTPUT_INTERFACE = '''# Result interface

Provide valid finite JSON (no NaN/Infinity literals); null interval endpoints are
infinite tails. Additional metadata and object key order are unrestricted.
Within results.designs, identify each design by excluded_radius (0,1,2,4).
The conventional keys exclude_0 etc. may also be used. Within diagnostics.designs,
use the same keys or include excluded_radius explicitly. Order support rows and
bandwidth fits freely, with their numerical axes kept aligned.

results.json:
- audit: original_rows, analysis_rows, excluded_required_missing_or_nonpositive,
  cutoff_observations, survey_years, unused_food_missing, unused_food_nonpositive.
- designs.<design>: excluded_radius, rows, support (one object per observed x:
  x,count,mean_ln_cn,mean_ln_c,retired_rate), eligible_bandwidths, targets,
  joint_contrast.
- targets.<ln_cn|ln_c|ln_c_minus_ln_cn>: list of the three smoothness-profile
  objects, identified by profile=0,1,2. Each contains by,bd,fixed_ar,fixed_dm,adaptive.
- fixed_ar: intervals (list of [lower,upper] closed intervals, null meaning an
  infinite endpoint). Optional explanatory diagnostics: finite_endpoints,
  endpoint_residuals,tail_margin,tails_accepted,zero_accepted,topology,completeness.
  Scientifically equivalent proofs and interval-union decompositions are accepted;
  these optional descriptions are not literal matching requirements.
- fixed_dm: estimate,se,bias,critical,interval.
- adaptive: aligned arrays theta,h,estimate,se,bias,critical,half_length,accepted;
  theta covers all specified candidate effects. A scientifically equivalent
  minimizer is accepted at the public objective tolerance.
- joint_contrast: jump (ln_c minus ln_cn), variance of that jump,
  wrong_independence_variance (diagnostic that omits its covariance), first_stage,
  outcome_jump_covariance (ln_cn,ln_c order), effect_difference.
- curvature_audit: variable_order=[ln_cn,ln_c,retired],
  left_quadratic_coefficients and right_quadratic_coefficients (variable x 3,
  coefficients of 1,x,x²), interaction_quadratic_coefficient (length 3),
  script_rot2 and derivative_rot2 (length 3). impact.<design>.<target> contains
  script and derivative objects: by,bd,intervals,total_length,zero_accepted;
  length_change_derivative_minus_script, null for an unbounded length.
  basis_equivalence contains left_coefficients,right_coefficients (variable x 3),
  derivative_rot2 and maximum_function_difference from an equivalent separate-side
  quadratic fit evaluated on the original observed support.

diagnostics.json:
- source_sha256: original material filename -> SHA256, all material files.
- designs.<design>: excluded_radius, support_x, support_counts, nn_covariance
  (support x 3 x 3, variable order ln_cn,ln_c,retired), neighbor_count and
  linear_predictor diagnostics; fits (list, one per eligible bandwidth).
- fits[]: h,jump (length 3),covariance (3x3),bias_coefficient,wratio,
  weights_per_observation (support-indexed signed weight per raw observation).
  Optional effective_n metadata is unrestricted.

run.json: source_sha256,command,versions. Entry analysis.py takes material
directory and output directory. Use /app/input/materials and /app/submission for
the recorded portable invocation. Put the seven named SVG/PNG pairs in figures/.
report.docx must visibly embed those figures and numerical tables.
'''

def judge_sources(materials=ROOT):
    from pypdf import PdfReader
    root=Path(materials)
    return {'original-source-and-assumptions': (root/'source-notes.md').read_text(encoding='utf8'),
            'research-scope': materials_contract(),
            'replication-application-code':(root/'application_rcp.R').read_text(encoding='utf8'),
            'paper-rot2-definition':'Noack and Rothe (2024), PDF p.11 / journal p.697:\n'+(PdfReader(root/'paper.pdf').pages[10].extract_text() or '')}

def materials_contract():
    return materials()['fuzzy-rd-research-contract.md']

def visual_context(r,d):
    """Locate submitted arrays for every permitted seven-figure layout, never gold.

    The assessor resolves these pointers independently; a missing block remains
    missing. Compact labels do not replace the original candidate evidence.
    """
    paths=['results.json:/audit','results.json:/curvature_audit']
    common=[]
    if 'config' in r:
        paths.append('results.json:/config')
        common.append('results.json:/config')
    figure_paths={name:list(common) for name in FIGURES}
    figure_paths['support'].append('results.json:/audit')
    figure_paths['calibration_audit'].append('results.json:/curvature_audit')
    summary={'figures':FIGURES,'confidence_level':.95,
        'local_fit_variable_order':['ln_cn','ln_c','retired'],
        'scope':'Fixed-h sets are complete real-line objects; adaptive profiles are only evaluated nodes. Numeric values here are candidate data, not trusted reference answers.',
        'roles':{'support':'Original empirical support and conditional means',
            'weights':'Signed per-observation local-linear weights',
            'ar_profiles':'Candidate-specific auxiliary intervals and acceptance',
            'confidence_sets':'Complete fixed-bandwidth AR sets; null endpoints are infinite tails',
            'bandwidth_bias':'Candidate-specific bandwidth and worst-case bias',
            'joint_contrast':'Full covariance of total and nondurable log jumps; difference is not independent',
            'calibration_audit':'Original replication implementation versus derivative-defined ROT2 and the matched inferential consequence'},
        'located_designs':{},'located_diagnostics':{},'derived_scale_ranges':[],
        'derived_range_scope':'Ranges are derived only from the submitted arrays to locate plotted scales, not reference answers. Cite the original object for numerical evidence; exact algebra and scientific correctness are program-graded.'}
    for key,block in (r.get('designs',{}).items() if isinstance(r.get('designs'),dict) else []):
        if not isinstance(block,dict):continue
        try: radius=int(block.get('excluded_radius',str(key).removeprefix('exclude_')))
        except (ValueError,TypeError):continue
        escaped=str(key).replace('~','~0').replace('/','~1');prefix='results.json:/designs/'+escaped
        summary['located_designs'][str(radius)]=prefix
        # A candidate may illustrate any required outcome/profile, so select the
        # entire original target object. Picking the reference plot's preferred
        # six adaptive profiles would remove valid alternative-layout evidence.
        paths.extend([prefix+'/support',prefix+'/joint_contrast',prefix+'/targets',prefix+'/rows'])
        figure_paths['support'].extend([prefix+'/support',prefix+'/rows'])
        figure_paths['weights'].append(prefix+'/rows')
        figure_paths['joint_contrast'].append(prefix+'/joint_contrast')
        for name in ['ar_profiles','bandwidth_bias']:
            figure_paths[name].append(prefix+'/targets')
        for target,rows in (block.get('targets',{}).items() if isinstance(block.get('targets'),dict) else []):
            if target not in analysis.TARGETS or not isinstance(rows,list):continue
            for index,row in enumerate(rows):
                if not isinstance(row,dict) or row.get('profile') not in [0,1,2]:continue
                escaped_target=str(target).replace('~','~0').replace('/','~1')
                stem=prefix+'/targets/'+escaped_target+'/'+str(index)
                # The fixed-set figure may compare AR with DM, or label the
                # smoothness assumptions. Keep every required fixed object and
                # bound for every outcome/profile, independently of layout.
                for field in ['fixed_ar','fixed_dm','by','bd']:
                    paths.append(stem+'/'+field)
                    figure_paths['confidence_sets'].append(stem+'/'+field)
                try:
                    ap=row['adaptive']
                    theta,h,estimate,half,bias=[np.asarray(ap[k],float) for k in
                        ['theta','h','estimate','half_length','bias']]
                    accepted=np.asarray(ap['accepted'],bool)
                    if not len(theta) or any(a.shape!=theta.shape for a in [h,estimate,half,bias,accepted]) or np.any(half<=0):continue
                    margin=np.abs(estimate)-half
                    bounds=lambda a:[float(np.min(a)),float(np.max(a))]
                    summary['derived_scale_ranges'].append({'source':prefix+'/targets',
                        'target':target,'profile':row['profile'],'excluded_radius':radius,
                        'tested_nodes':len(theta),'accepted_nodes':int(accepted.sum()),
                        'theta_range':bounds(theta),'h_range':bounds(h),'margin_range':bounds(margin),
                        'margin_over_half_length_range':bounds(margin/half),
                        'bias_over_half_length_range':bounds(bias/half)})
                except (KeyError,ValueError,TypeError,IndexError):
                    continue  # Original objects remain visible for partial candidates.
    for key,block in (d.get('designs',{}).items() if isinstance(d.get('designs'),dict) else []):
        if not isinstance(block,dict):continue
        escaped=str(key).replace('~','~0').replace('/','~1')
        try:
            radius=int(block.get('excluded_radius',str(key).removeprefix('exclude_')))
            summary['located_diagnostics'][str(radius)]='diagnostics.json:/designs/'+escaped
        except (ValueError,TypeError):pass
        # A valid weight figure can illustrate any eligible bandwidth, including
        # an adaptive choice. Supply all fits instead of assuming h=8.25.
        selected=['diagnostics.json:/designs/'+escaped+'/support_x',
                  'diagnostics.json:/designs/'+escaped+'/support_counts',
                  'diagnostics.json:/designs/'+escaped+'/fits']
        paths.extend(selected)
        figure_paths['weights'].extend(selected)
        # The joint ellipse needs component jumps as well as their covariance;
        # the scalar contrast alone cannot locate its centre.
        figure_paths['joint_contrast'].append(selected[-1])
    return {'summary':summary,'paths':paths,'figure_paths':figure_paths}

def compute(materials=ROOT): return analysis.compute(materials)

_SPECS = [
 ('result_correctness',4,'The empirical sample audit preserves all required-outcome observations and distinguishes unused food missingness from analysis exclusions.', 'results.json:/audit'),
 ('result_correctness',4,'The support-count and conditional-mean evidence is correct for each actual support design, retaining the threshold gap without artificial jitter.', 'results.json:/designs/*/support'),
 ('result_correctness',8,'The support-indexed signed weights reproduce the declared local-linear jump operator at every eligible bandwidth.', 'diagnostics.json:/designs/*/fits/*/weights_per_observation'),
 ('result_correctness',16,'The joint outcome and retirement jumps are computed from the original observations at every eligible local bandwidth.', 'diagnostics.json:/designs/*/fits/*/jump'),
 ('statistical_validity',8,'The tie-aware nearest-neighbor conditional covariance retains the dependence of both log outcomes and retirement within each support cell.', 'diagnostics.json:/designs/*/nn_covariance'),
 ('statistical_validity',16,'The local jump covariance combines raw-observation squared weights with the joint conditional covariance, preserving off-diagonal elements.', 'diagnostics.json:/designs/*/fits/*/covariance'),
 ('identification',16,'The declared smoothness class produces the correct worst-case bias coefficient for the actual local-linear weights and support gaps.', 'diagnostics.json:/designs/*/fits/*/bias_coefficient'),
 ('identification',4,'The eligible bandwidth policy correctly applies local rank and per-observation concentration to each retained support design.', 'results.json:/designs/*/eligible_bandwidths; diagnostics.json:/designs/*/fits/*/wratio'),
 ('identification',16,'The non-durable-consumption auxiliary intervals use a valid candidate-specific bandwidth minimizer and the correct bias-aware uncertainty.', 'results.json:/designs/*/targets/ln_cn/*/adaptive'),
 ('identification',16,'The total-consumption auxiliary intervals use a valid candidate-specific bandwidth minimizer and the correct bias-aware uncertainty.', 'results.json:/designs/*/targets/ln_c/*/adaptive'),
 ('robustness',16,'The within-record outcome contrast has its own candidate-specific inference profile under its declared conservative curvature bound.', 'results.json:/designs/*/targets/ln_c_minus_ln_cn/*/adaptive'),
 ('robustness',16,'The complete fixed-bandwidth non-durable-consumption confidence set retains every finite endpoint and any infinite tail or excluded gap.', 'results.json:/designs/*/targets/ln_cn/*/fixed_ar'),
 ('robustness',16,'The complete fixed-bandwidth total-consumption confidence set retains every finite endpoint and any infinite tail or excluded gap.', 'results.json:/designs/*/targets/ln_c/*/fixed_ar'),
 ('robustness',16,'The fixed-bandwidth contrast confidence set uses the common first stage and the contrast-specific uncertainty and smoothness bound.', 'results.json:/designs/*/targets/ln_c_minus_ln_cn/*/fixed_ar'),
 ('statistical_validity',8,'The same-bandwidth delta-method comparison reports the local Wald ratio with its full covariance standard error and linearized bias.', 'results.json:/designs/*/targets/*/*/fixed_dm'),
 ('statistical_validity',16,'The joint outcome contrast subtracts the covariance term and uses the same first-stage denominator as the component effects.', 'results.json:/designs/*/joint_contrast'),
 ('result_correctness',16,'The original replication script and derivative-defined ROT2 are audited using the actual fitted quadratic functions on both sides, preserving parameterization invariance.', 'results.json:/curvature_audit'),
 ('robustness',16,'The effect of the curvature-calibration implementation is quantified using matched fixed-bandwidth confidence sets and their actual change in length and zero inclusion.', 'results.json:/curvature_audit/impact'),
]
SCIENTIFIC_RUBRIC = [dict(id=f'C{i:02}',dimension=dim,weight=w,description=desc,
    evidence_source=source,score='ordinal',judge='program',
    pass_condition='All independently specified empirical units for this assertion agree within the public tolerances.',
    partial_credit='Score = number of correct units / number of required units; missing or invalid units score zero and do not erase independent units.',
    equivalence='Equivalent estimators, numerical algorithms, jointly permuted axes, near-tied minimizers, descriptive metadata and legitimate uncertainty representations are accepted.')
    for i,(dim,w,desc,source) in enumerate(_SPECS,1)]

def _close(a,b,atol=1e-7,rtol=1e-5):
    if isinstance(b,dict): return isinstance(a,dict) and all(k in a and _close(a[k],v,atol,rtol) for k,v in b.items())
    if b is None: return a is None
    if isinstance(b,(str,bool)): return a == b
    try:
        x,y=np.asarray(a,float),np.asarray(b,float)
        return x.shape==y.shape and np.isfinite(x).all() and bool(np.allclose(x,y,atol=atol,rtol=rtol))
    except (ValueError,TypeError,OverflowError): return False

def _designs(value):
    items=value['designs']
    if isinstance(items,dict):
        return {int(v.get('excluded_radius',str(k).removeprefix('exclude_'))):v for k,v in items.items()}
    return {int(v['excluded_radius']):v for v in items}

def _profile(design,target,index):
    rows=design['targets'][target]
    if isinstance(rows,dict): return rows.get(str(index),rows.get(index))
    found=[r for r in rows if isinstance(r,dict) and r.get('profile')==index]
    if len(found)!=1: raise ValueError('Duplicate/missing smoothness profile')
    return found[0]

def _fit(design,h):
    rows=design['fits'];rows=rows.values() if isinstance(rows,dict) else rows
    found=[f for f in rows if np.isclose(float(f['h']),h,atol=1e-9,rtol=0)]
    if len(found)!=1: raise ValueError('Duplicate/missing bandwidth fit')
    return found[0]

def _impact(value,radius):
    """Use the submitted design's own label, not an internal canonical key."""
    impacts=value['curvature_audit']['impact']
    designs=value['designs']
    if isinstance(designs,dict):
        for key,block in designs.items():
            if not isinstance(block,dict):continue
            try: current=int(block.get('excluded_radius',str(key).removeprefix('exclude_')))
            except (ValueError,TypeError):continue
            if current==radius and key in impacts:return impacts[key]
    return impacts['exclude_'+str(radius)]

def _axis(design,field):
    x=np.asarray(design['support_x'],float)
    if x.ndim!=1 or len(np.unique(x))!=len(x): raise ValueError('Duplicate support')
    arr=np.asarray(design[field],float)
    if len(arr)!=len(x): raise ValueError('Unaligned support axis')
    return x[np.argsort(x)],arr[np.argsort(x)]

def _same_axis(a,b,field):
    x,v=_axis(a,field);y,w=_axis(b,field)
    return _close(x,y) and _close(v,w)

def _support(design):
    rows=design['support']
    if len({row['x'] for row in rows})!=len(rows):raise ValueError('Duplicate support row')
    return [[row[k] for k in ['x','count','mean_ln_cn','mean_ln_c','retired_rate']] for row in sorted(rows,key=lambda r:r['x'])]

def _intervals(value):
    rows=[]
    for pair in value:
        if len(pair)!=2:raise ValueError('Invalid interval')
        bounds=[]
        for index,end in enumerate(pair):
            allowed={'-inf','-infinity'} if index==0 else {'inf','+inf','infinity','+infinity'}
            if end is None or (isinstance(end,str) and end.lower() in allowed): bounds.append(None)
            else:
                num=float(end)
                if not np.isfinite(num): raise ValueError('Nonfinite bound')
                bounds.append(num)
        if bounds[0] is not None and bounds[1] is not None and bounds[0]>bounds[1]:raise ValueError('Reversed interval')
        rows.append(bounds)
    rows=sorted(rows,key=lambda p:float('-inf') if p[0] is None else p[0])
    merged=[]
    for pair in rows:
        if merged and (merged[-1][1] is None or pair[0] is None or pair[0]<=merged[-1][1]+1e-10):
            merged[-1][1]=None if merged[-1][1] is None or pair[1] is None else max(merged[-1][1],pair[1])
        else:merged.append(list(pair))
    return merged

def _set_equal(a,b):
    aa,bb=_intervals(a),_intervals(b)
    return len(aa)==len(bb) and all(all(x is None and y is None or x is not None and y is not None and abs(x-y)<=5e-4 for x,y in zip(p,q)) for p,q in zip(aa,bb))

def _replay_view(r,d):
    """Canonical declared scientific content, excluding optional prose metadata."""
    rr={'audit':{k:deepcopy(r['audit'][k]) for k in ['original_rows','analysis_rows',
        'excluded_required_missing_or_nonpositive','cutoff_observations','survey_years',
        'unused_food_missing','unused_food_nonpositive'] if k in r.get('audit',{})},'designs':{}}
    dd={'designs':{}}
    try:rd=_designs(r)
    except (KeyError,ValueError,TypeError,AttributeError):rd={}
    try:dc=_designs(d)
    except (KeyError,ValueError,TypeError,AttributeError):dc={}
    for radius,a in rd.items():
        if radius not in analysis.RADII:continue
        block={k:deepcopy(a[k]) for k in ['rows','eligible_bandwidths'] if k in a}
        if isinstance(a.get('joint_contrast'),dict):
            block['joint_contrast']={k:deepcopy(a['joint_contrast'][k]) for k in ['jump','variance',
                'wrong_independence_variance','first_stage','outcome_jump_covariance','effect_difference'] if k in a['joint_contrast']}
        if 'eligible_bandwidths' in block:block['eligible_bandwidths']=sorted(block['eligible_bandwidths'])
        if 'support' in a:block['support']=_support(a)
        targets={}
        for target,rows in a.get('targets',{}).items():
            if target not in analysis.TARGETS:continue
            parsed={}
            iterator=rows.values() if isinstance(rows,dict) else rows
            for row in iterator:
                if not isinstance(row,dict) or row.get('profile') not in [0,1,2]:continue
                value={k:deepcopy(row[k]) for k in ['by','bd'] if k in row}
                if isinstance(row.get('fixed_dm'),dict):
                    value['fixed_dm']={k:deepcopy(row['fixed_dm'][k]) for k in ['estimate','se','bias','critical','interval'] if k in row['fixed_dm']}
                if isinstance(row.get('fixed_ar'),dict) and 'intervals' in row['fixed_ar']:
                    value['fixed_ar_intervals']=_intervals(row['fixed_ar']['intervals'])
                if isinstance(row.get('adaptive'),dict):
                    adapt=row['adaptive'];tt=np.asarray(adapt.get('theta',[]),float);order=np.argsort(tt)
                    value['adaptive']={k:np.asarray(adapt[k])[order].tolist() for k in
                        ['theta','h','estimate','se','bias','critical','half_length','accepted'] if k in adapt}
                parsed[str(row['profile'])]=value
            targets[target]=parsed
        block['targets']=targets
        rr['designs'][str(radius)]=block
    for radius,a in dc.items():
        if radius not in analysis.RADII:continue
        block={}
        if 'support_x' in a:
            order=np.argsort(a['support_x'])
            for field in ['support_x','support_counts','nn_covariance']:
                if field in a:block[field]=np.asarray(a[field])[order].tolist()
            fits={}
            rows=a.get('fits',[]);rows=rows.values() if isinstance(rows,dict) else rows
            for f in rows:
                row={k:deepcopy(f[k]) for k in ['jump','covariance','bias_coefficient','wratio'] if k in f}
                if 'weights_per_observation' in f:row['weights_per_observation']=np.asarray(f['weights_per_observation'])[order].tolist()
                fits[str(float(f['h']))]=row
            block['fits']=fits
        dd['designs'][str(radius)]=block
    if isinstance(r.get('curvature_audit'),dict):
        audit=r['curvature_audit']
        rr['curvature_audit']={k:deepcopy(audit[k]) for k in ['left_quadratic_coefficients',
            'right_quadratic_coefficients','interaction_quadratic_coefficient','script_rot2','derivative_rot2'] if k in audit}
        if isinstance(audit.get('basis_equivalence'),dict):
            rr['curvature_audit']['basis_equivalence']={k:deepcopy(audit['basis_equivalence'][k]) for k in
                ['left_coefficients','right_coefficients','derivative_rot2','maximum_function_difference'] if k in audit['basis_equivalence']}
        impacts={}
        for radius in rd:
            if radius not in analysis.RADII:continue
            try: actual=_impact(r,radius)
            except (KeyError,ValueError,TypeError):continue
            targets={}
            for target,pair in actual.items():
                if target not in analysis.TARGETS:continue
                value={k:deepcopy(pair[k]) for k in ['length_change_derivative_minus_script'] if k in pair}
                for method in ['script','derivative']:
                    if not isinstance(pair.get(method),dict):continue
                    value[method]={k:deepcopy(pair[method][k]) for k in ['by','bd','total_length','zero_accepted'] if k in pair[method]}
                    if 'intervals' in pair[method]:value[method]['intervals']=_intervals(pair[method]['intervals'])
                targets[target]=value
            impacts[str(radius)]=targets
        rr['curvature_audit']['impact']=impacts
    return rr,dd

def replay_consistent(actual_r,actual_d,claimed_r,claimed_d,reference):
    """A reproducible scientific mistake is scored locally, not as failed replay."""
    def same(actual,wanted,key=''):
        if isinstance(wanted,dict):
            return isinstance(actual,dict) and all(k in actual and same(actual[k],v,k) for k,v in wanted.items())
        if isinstance(wanted,list):
            return isinstance(actual,list) and len(actual)==len(wanted) and all(same(a,b,key) for a,b in zip(actual,wanted))
        return _close(actual,wanted,atol=5e-4 if key.endswith('intervals') else 1e-7)
    try:
        # Different near-tied optimizers and equivalent witnesses can be valid
        # on each run. Compare those by the same scientific obligations.
        actual_checks=scientific_checks(actual_r,actual_d,reference)
        claimed_checks=scientific_checks(claimed_r,claimed_d,reference)
        if all(c['score']==1 for c in actual_checks+claimed_checks):return True
        actual=_replay_view(actual_r,actual_d);claimed=_replay_view(claimed_r,claimed_d)
        return bool(same(actual[0],claimed[0]) and same(actual[1],claimed[1]))
    except (ValueError,TypeError,KeyError,IndexError,AttributeError):return False

def scientific_checks(r,d,expected):
    er,ed=expected['results'],expected['diagnostics']
    checks=deepcopy(SCIENTIFIC_RUBRIC)
    try: designs=_designs(r)
    except (KeyError,TypeError,ValueError,AttributeError): designs={}
    try: diagnostics=_designs(d)
    except (KeyError,TypeError,ValueError,AttributeError): diagnostics={}
    ref_r,ref_d=_designs(er),_designs(ed)
    units=[[] for _ in checks]
    auxiliary_cache={}
    def add(index,label,fn):
        try: ok=bool(fn())
        except (ValueError,KeyError,TypeError,IndexError,AttributeError,OverflowError,np.linalg.LinAlgError): ok=False
        units[index].append((label,ok))
    add(0,'original sample',lambda:_close(r['audit'],er['audit']))
    for radius in analysis.RADII:
        a=designs.get(radius,{});b=diagnostics.get(radius,{})
        e=ref_r[radius];f=ref_d[radius]
        add(1,str(radius),lambda a=a,e=e:_close(_support(a),_support(e)) and _close(a['rows'],e['rows']))
        add(4,str(radius),lambda b=b,f=f:_same_axis(b,f,'nn_covariance'))
        add(7,str(radius),lambda a=a,e=e:_close(sorted(a['eligible_bandwidths']),sorted(e['eligible_bandwidths'])))
        for ef in f['fits']:
            h=ef['h'];label=f'donut={radius},h={h}'
            def weights(b=b,ef=ef,h=h,f=f):
                xx=np.asarray(b['support_x'],float); ww=np.asarray(_fit(b,h)['weights_per_observation'],float)
                order=np.argsort(xx)
                return _close(xx[order],f['support_x']) and _close(ww[order],ef['weights_per_observation'])
            add(2,label,weights)
            add(3,label,lambda b=b,ef=ef,h=h:_close(_fit(b,h)['jump'],ef['jump']))
            add(5,label,lambda b=b,ef=ef,h=h:_close(_fit(b,h)['covariance'],ef['covariance']))
            add(6,label,lambda b=b,ef=ef,h=h:_close(_fit(b,h)['bias_coefficient'],ef['bias_coefficient']))
            add(7,label,lambda b=b,ef=ef,h=h:_close(_fit(b,h)['wratio'],ef['wratio']))
        for target in analysis.TARGETS:
            for index in range(3):
                ep=_profile(e,target,index);label=f'donut={radius},{target},profile={index}'
                # Each effect node is an independent inference unit. A valid
                # near-tied minimizer is checked at its own h, not gold's h.
                try:
                    ap=_profile(a,target,index);aa=ap['adaptive'];tt=np.asarray(aa['theta'],float)
                    if len(np.unique(tt))!=len(tt): raise ValueError('Duplicate effect grid')
                except (KeyError,TypeError,ValueError): ap={};aa={};tt=np.array([])
                ci={'ln_cn':8,'ln_c':9,'ln_c_minus_ln_cn':10}[target]
                for j,theta in enumerate(analysis.THETA):
                    def node(j=j,theta=theta,aa=aa,tt=tt,ep=ep,f=f,target=target):
                        idx=np.flatnonzero(np.isclose(tt,theta,atol=1e-9,rtol=0))
                        if len(idx)!=1:return False
                        at=int(idx[0]);h=float(aa['h'][at]);ff=_fit(f,h)
                        key=(radius,target,index,h)
                        if key not in auxiliary_cache:
                            auxiliary_cache[key]=core.auxiliary(ff,analysis.TARGETS[target],ep['by'],ep['bd'],analysis.THETA)
                        calc={k:v[j] for k,v in auxiliary_cache[key].items()}
                        minimum=ep['adaptive']['half_length'][j]
                        if calc['half_length']>minimum+max(1e-6,abs(minimum)*1e-5):return False
                        return all(_close(aa[key][at],calc[key]) for key in ['estimate','se','bias','critical','half_length','accepted'])
                    add(ci,label+f',c={theta}',node)
                idx={'ln_cn':11,'ln_c':12,'ln_c_minus_ln_cn':13}[target]
                add(idx,label,lambda ap=ap,ep=ep:_set_equal(ap['fixed_ar']['intervals'],ep['fixed_ar']['intervals']))
                add(14,label,lambda ap=ap,ep=ep:_close(ap['fixed_dm'],ep['fixed_dm']))
        add(15,str(radius),lambda a=a,e=e:_close(a['joint_contrast'],e['joint_contrast']))
        for target in analysis.TARGETS:
            def impact(radius=radius,target=target):
                actual=_impact(r,radius)[target]
                wanted=_impact(er,radius)[target]
                for method in ['script','derivative']:
                    for field in ['by','bd','total_length','zero_accepted']:
                        if not _close(actual[method][field],wanted[method][field]):return False
                    if not _set_equal(actual[method]['intervals'],wanted[method]['intervals']):return False
                return _close(actual['length_change_derivative_minus_script'],wanted['length_change_derivative_minus_script'])
            add(17,f'donut={radius},{target}',impact)
    for key in ['left_quadratic_coefficients','right_quadratic_coefficients','interaction_quadratic_coefficient','script_rot2','derivative_rot2','basis_equivalence']:
        add(16,key,lambda key=key:_close(r['curvature_audit'][key],er['curvature_audit'][key]))
    for check,rows in zip(checks,units):
        passed=sum(ok for _,ok in rows)
        check['score']=passed/len(rows) if rows else 0.
        check['evidence']={'passed_units':passed,'required_units':len(rows),
            'failed_units':[label for label,ok in rows if not ok][:20]}
    return checks

def render(r,d,out):
    from .fuzzy_rd_render import render as draw
    return draw(r,d,out)
