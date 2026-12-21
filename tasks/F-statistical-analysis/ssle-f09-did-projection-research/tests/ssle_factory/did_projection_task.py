"""Fixed-target DID sensitivity research; artifacts only scientific checks."""
from copy import deepcopy
from pathlib import Path
import numpy as np

from . import did_projection_analysis as analysis
from . import did_projection as core

ROOT=analysis.ROOT
FIGURES=['support','dynamics','geometry','sensitivity','evidence']
NARRATIVE_JUDGE=True
RUBRIC_VERSION='did-joint-projection-1.0.1'
INSTRUCTION='''Prepare a scientific briefing on whether the minimum-wage employment evidence is robust to alternative restrictions on untreated trends. Use the supplied real county panel under /app/input/materials. Separate changing cohort composition from within-cohort dynamics, retain a fixed population with sufficient pre/post support for the main sensitivity analysis, and compare relative-magnitude and smoothness restrictions for first-period, second-period and average post effects. Use the public research contract's joint-region projection object, distinguish it from a population identified set and from optimal HonestDiD confidence intervals, and ground conclusions in the original data, full covariance and auditable numerical evidence. Deliver results.json, diagnostics.json, reproducible analysis.py and helpers, run.json with original input hashes, invocation and actual software versions, five complementary multipanel SVG figures with matching rendered PNGs named support, dynamics, geometry, sensitivity, evidence, and report.docx embedding the five figures and numerical evidence. Native SVG and exports from available plotting or graphics tools are accepted. Put all deliverables under /app/submission and figures under /app/submission/figures. The portable entry accepts MATERIALS_DIRECTORY OUTPUT_DIRECTORY. Describe exactly what can be inferred under county independence and what the supplied material cannot establish about policy effects. No direction of effect or robustness conclusion is prescribed.'''
INTENT='''Study a real empirical inference problem through linked figures: fixed-target event support, dynamic cohort composition, joint uncertainty and two distinct restrictions on trend violations. The projection object has a transparent primal/dual numerical certificate and known-normal coverage implication. Empirical inference remains conditional and approximate. Existing easier tasks are retained; this candidate must earn independent value/difficulty evidence, never hidden-format low scores. Instruction and this author intent remain separate.'''


def materials():
    path=Path(__file__).resolve().parents[1]/'docs/plans/did-projection-research-contract.md'
    return {'did-projection-research-contract.md':path.read_text(encoding='utf8')}


def judge_sources(materials=ROOT):
    return {'did-source-context':(Path(materials)/'source-notes.md').read_text(encoding='utf8')}


def compute(materials=ROOT):return analysis.compute(materials)


_SPECS=[
 ('result_correctness',4,'Original material hashes'),
 ('result_correctness',4,'Complete panel and cohort audit'),
 ('result_correctness',16,'Fixed-target four-dimensional mean-change contrast'),
 ('result_correctness',16,'Full joint covariance under the declared county approximation'),
 ('result_correctness',16,'Aligned original county change-vector evidence'),
 ('identification',8,'Actual cohort pre/post event support'),
 ('identification',8,'Unique fixed treated and never-treated county membership'),
 ('identification',8,'Cohort cells and dynamic composition weights'),
 ('identification',8,'Within-cohort and composition decomposition of the dynamic change'),
 ('identification',8,'Population plug-in identified-set diagnostics under both restrictions'),
 ('statistical_validity',8,'Joint four-dimensional confidence-region radius'),
 ('statistical_validity',8,'Post contrasts and covariance-based standard errors'),
 ('statistical_validity',16,'Relative-magnitude projected endpoint values'),
 ('statistical_validity',16,'Smoothness projected endpoint values'),
 ('statistical_validity',8,'Known-normal joint coverage and projection implication'),
 ('robustness',16,'Complete relative-magnitude endpoint certificates via feasible/dual or independent analytic support evidence'),
 ('robustness',16,'Smoothness endpoint certificates via feasible/dual or independent analytic slice evidence'),
 ('robustness',8,'Explicit diagonal-covariance diagnostic for the same target'),
 ('robustness',8,'Distinct zero-parameter analytic geometry of both restriction families'),
 ('robustness',4,'Employment-scale transformation preserves the declared inference objects')]
SCIENTIFIC_RUBRIC=[dict(id=f'C{i:02}',dimension=dim,weight=w,description=desc,
    evidence_source='results.json; diagnostics.json',judge='program',score='binary',
    pass_condition=desc+' satisfies the public mathematical/empirical definitions within numerical tolerance.',
    equivalence='Independent algorithms, nonunique feasible endpoints and nonnegative dual certificates are accepted; jointly permuted county rows and additional metadata are allowed.')
    for i,(dim,w,desc) in enumerate(_SPECS,1)]


def _close(a,b):
    if isinstance(b,dict):return isinstance(a,dict) and all(k in a and _close(a[k],v) for k,v in b.items())
    if b is None:return a is None
    if isinstance(b,(str,bool)):return type(a) is type(b) and a==b
    if isinstance(b,list) and (not b or isinstance(b[0],(dict,list)) or b[0] is None):
        return isinstance(a,list) and len(a)==len(b) and all(_close(x,y) for x,y in zip(a,b))
    try:
        x,y=np.asarray(a,float),np.asarray(b,float)
        return x.shape==y.shape and np.isfinite(x).all() and bool(np.allclose(x,y,rtol=2e-6,atol=2e-6))
    except (ValueError,TypeError):return False


def _ids(d,prefix):
    ids=d[prefix+'_ids']
    if (not isinstance(ids,list) or not ids or not all(isinstance(i,str) for i in ids)
            or len(set(ids))!=len(ids)):
        raise ValueError('Invalid county IDs')
    return ids


def _rows(d,prefix):
    ids=_ids(d,prefix);x=np.asarray(d[prefix+'_changes'],float)
    if x.shape!=(len(ids),4) or not np.isfinite(x).all():
        raise ValueError('Invalid county witness axis')
    order=np.argsort(ids)
    return [ids[i] for i in order],x[order]


def _normalize(r,d):
    """Only evidenced semantic aliases; never fill values from expected data."""
    r,d=deepcopy(r),deepcopy(d)
    def families(value):
        if not isinstance(value,dict):return
        for key in list(value):
            if key in ('RM','SD'):
                low=key.lower()
                if low in value:raise ValueError('Conflicting family keys')
                value[low]=value.pop(key)
    for name in ['curves','plugin']:
        for target in r.get(name,{}).values():families(target)
    for name in ['diagonal','unit_check']:families(r.get(name,{}))
    for target in d.get('certificates',{}).values():families(target)
    audit=r.get('audit',{})
    if isinstance(audit.get('years'),(int,float)) and 'year_values' in audit:
        if audit['years']!=len(audit['year_values']):raise ValueError('Inconsistent year count')
        audit['years']=audit['year_values']
    support=r.get('support',[])
    if not isinstance(support,list):
        raise ValueError('Invalid support event records')
    for row in support:
        if not isinstance(row,dict):
            raise ValueError('Invalid support event record')
        for key in ['nonreference_pre','post']:
            if isinstance(row.get(key),(int,float)) and key+'_events' in row:
                if row[key]!=len(row[key+'_events']):raise ValueError('Inconsistent event count')
                row[key]=row[key+'_events']
    if 'k' in r and 'radius' in r and np.isclose(r['radius']**2,r['k'],rtol=1e-9,atol=1e-12):
        old=r['radius'];r['radius']=r['k']
        for target in d.get('certificates',{}).values():
            for rows in target.values():
                for cert in rows:
                    if cert.get('radius')==old:cert['radius']=r['k']
    for target in d.get('certificates',{}).values():
        for rows in target.values():
            for cert in rows:
                if isinstance(cert.get('family'),str):cert['family']=cert['family'].lower()
    for family,row in r.get('unit_check',{}).items():
        if 'scaled_parameter' in row:
            expected=row['parameter'] if family=='rm' else row['parameter']*row['scale']
            if np.isclose(row['scaled_parameter'],expected,rtol=1e-9,atol=1e-12):
                row['parameter']=row['scaled_parameter']
    return r,d


def scientific_checks(r,d,expected):
    e,f=expected['results'],expected['diagnostics']
    checks=deepcopy(SCIENTIFIC_RUBRIC)
    try:r,d=_normalize(r,d)
    except (KeyError,ValueError,TypeError,IndexError,OverflowError):
        # Invalid aliases stay invalid for the fields they actually affect.
        r,d=deepcopy(r),deepcopy(d)
    def bounds(family):
        return all(_close(r['curves'][target][family],e['curves'][target][family]) for target in analysis.TARGETS)
    def certificates(family):
        for target,l in analysis.TARGETS.items():
            submitted=d['certificates'][target][family];grid=analysis.GRIDS[family]
            if len(submitted)!=len(grid):return False
            for m,z,interval in zip(grid,submitted,r['curves'][target][family]['bounds']):
                if not core.verify_projection(z,e['beta'],e['covariance'],family,m,l=l):return False
                if not _close([z['minimum'],z['maximum']],interval):return False
        return True
    attempts=[
        lambda:_close(d['source_sha256'],f['source_sha256']),
        lambda:_close(r['audit'],e['audit']),
        lambda:_close(r['beta'],e['beta']) and _close(r['event_times'],e['event_times']),
        lambda:_close(r['covariance'],e['covariance']),
        lambda:all(_close(_rows(d,s)[1],_rows(f,s)[1]) and _rows(d,s)[0]==_rows(f,s)[0] for s in ['treated','control']),
        lambda:_close(r['support'],e['support']),
        lambda:all(sorted(_ids(d,s))==sorted(_ids(f,s)) for s in ['treated','control']) and r['baseline_year']==2005 and r['treated_cohort']==2006,
        lambda:all(_close(r[k],e[k]) for k in ['cohort_cells','dynamic']),
        lambda:_close(r['decomposition'],e['decomposition']) and _close(r['decomposition']['within']+r['decomposition']['composition'],r['decomposition']['total']),
        lambda:_close(r['plugin'],e['plugin']),
        lambda:_close(r['radius'],e['radius']),
        lambda:_close(r['ordinary'],e['ordinary']),
        lambda:bounds('rm'),lambda:bounds('sd'),
        lambda:_close(r['normal_calibration'],e['normal_calibration']),
        lambda:certificates('rm'),lambda:certificates('sd'),
        lambda:_close(r['diagonal'],e['diagonal']),
        lambda:_close(r['zero_geometry'],e['zero_geometry']),
        lambda:_close(r['unit_check'],e['unit_check'])]
    for item,fn in zip(checks,attempts):
        try:item['score']=int(bool(fn()))
        except (KeyError,ValueError,TypeError,IndexError,OverflowError):item['score']=0
    return checks


def render(r,d,out):
    from .did_projection_render import render as draw
    return draw(r,d,out)
