"""Task-specific final gates and arithmetic evidence, standard library only.

No oracle execution, private-answer hashes, coefficient targets or prose-keyword
scientific decisions. A complete artifact is not evidence of correct causality.
Scientific interpretation remains with the final judge. The required independent
anchor returns unsupported/grading_invalid for unrecognized numeric methods/layouts.
"""
import math
import re
from html.parser import HTMLParser

TASK_NUMBER = 10
EXPECTED = ['context_experiment.ipynb']
GENERATED = ['context_experiment.ipynb']

def _text(value):
    if isinstance(value, str): return value
    if isinstance(value, list): return '\n'.join(_text(x) for x in value)
    return ''

def _number(value):
    if isinstance(value, bool): return None
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(value) else None
    try:
        v = float(str(value).strip().replace('−','-').replace(',',''))
        return v if math.isfinite(v) else None
    except (TypeError,ValueError): return None

def _normal(value):
    return re.sub(r'[^a-z0-9]+','',str(value).lower())

class _HTMLTables(HTMLParser):
    def __init__(self):
        super().__init__(); self.tables=[]; self.table=None; self.row=None; self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=='table': self.table=[]
        elif tag=='tr' and self.table is not None: self.row=[]
        elif tag in ('td','th') and self.row is not None: self.cell=[]
    def handle_data(self,data):
        if self.cell is not None: self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ('td','th') and self.cell is not None:
            self.row.append(''.join(self.cell)); self.cell=None
        elif tag=='tr' and self.row is not None:
            self.table.append(self.row); self.row=None
        elif tag=='table' and self.table is not None:
            self.tables.append(self.table); self.table=None

def _sheet_values(sheet):
    if isinstance(sheet,dict):
        for key in ('values','rows','data'):
            if isinstance(sheet.get(key),list): return sheet[key]
        return []
    return sheet if isinstance(sheet,list) else []

def _tables(extracted):
    result=[]
    for name,doc in (extracted.get('documents') or {}).items():
        if isinstance(doc,dict):
            for table in doc.get('tables') or []:
                if isinstance(table,list): result.append((name,table))
    for name,wb in (extracted.get('workbooks') or {}).items():
        # Actual extraction schema: sheets is a name list, value_matrices holds cells.
        matrices=wb.get('value_matrices',{}) if isinstance(wb,dict) else {}
        iterator=matrices.items() if isinstance(matrices,dict) else []
        for sheet,content in iterator:
            vals=_sheet_values(content)
            if vals: result.append((name+':'+str(sheet),vals))
    for name,nb in (extracted.get('notebooks') or {}).items():
        if isinstance(nb,dict):
            parser=_HTMLTables()
            parser.feed(_text(nb.get('outputs_text','')))
            result.extend((name,t) for t in parser.tables)
            result.extend((name,t) for t in nb.get('output_tables',[]) if isinstance(t,list))
    return result

def _row_dicts(table):
    # A table or workbook sheet may contain narrative rows before multiple headers.
    # Only numerical relationships under semantically recognized column labels
    # are audited. Unknown schemas do not become a scientific fail.
    headers=None
    recognized={'se','standarderror','95lower','95upper','lowerpp','upperpp',
                '90lower','90upper','setlowerpp','setupperpp','outerlowerpp',
                'outerupperpp','observed','adjustedcf','gap','lowerboundp',
                'upperboundp','tostp','borough','wardmean','difference'}
    for i,row in enumerate(table):
        if not isinstance(row,(list,tuple)): continue
        normalized=[_normal(x) for x in row]
        if len(recognized.intersection(normalized))>=2:
            headers=normalized; continue
        populated=[v for v in row if v is not None and str(v).strip()]
        if len(populated)>=2 and all(_number(v) is None for v in populated):
            headers=None; continue
        if headers is not None:
            yield i,{k:_number(v) for k,v in zip(headers,row) if k}

def _arithmetic(extracted):
    examined=[]; violations=[]
    def record(location,rule,ok,values):
        examined.append({'location':location,'rule':rule,'values':values})
        if not ok: violations.append(examined[-1])
    for name,table in _tables(extracted):
        for i,row in _row_dicts(table):
            location=name+':row'+str(i+1)
            for lo,hi in (('95lower','95upper'),('90lower','90upper'),('lowerpp','upperpp'),('setlowerpp','setupperpp'),('outerlowerpp','outerupperpp')):
                a,b=row.get(lo),row.get(hi)
                if a is not None and b is not None:
                    record(location,'ordered interval: '+lo+'/'+hi,a<=b+1e-9,[a,b])
            for key in ('se','standarderror'):
                v=row.get(key)
                if v is not None: record(location,'nonnegative standard error',v>=0,[v])
            if TASK_NUMBER==10:
                ps=[row.get(k) for k in ('lowerboundp','upperboundp','tostp')]
                if all(v is not None for v in ps):
                    record(location,'TOST p is max of two one-sided p values',all(0<=v<=1 for v in ps) and abs(max(ps[:2])-ps[2])<=max(5e-4,5e-3*abs(ps[2])),ps)
            elif TASK_NUMBER==11:
                vals=[row.get(k) for k in ('setlowerpp','setupperpp','outerlowerpp','outerupperpp')]
                if all(v is not None for v in vals):
                    l,u,ol,ou=vals
                    record(location,'bounded effect-set support and containing outer interval',-100.02<=l<=u<=100.02 and ol<=l+.02 and ou>=u-.02,vals)
            elif TASK_NUMBER==12:
                a,b,g=(row.get(k) for k in ('observed','adjustedcf','gap'))
                if all(v is not None for v in (a,b,g)):
                    record(location,'reported adjusted-path gap = observed - counterfactual',abs(a-b-g)<=.031,[a,b,g])
                a,b,g=(row.get(k) for k in ('borough','wardmean','difference'))
                if all(v is not None for v in (a,b,g)):
                    record(location,'measurement difference = ward mean - borough turnout',abs(b-a-g)<=.031,[a,b,g])
    return {'relationships_examined':len(examined),'violations':violations,'examples':examined[:12],'interpretation':'Evidence-only arithmetic audit. No table schema is mandated; unidentified relationships require final scientific review. No causal claim is accepted from a word occurrence.'}

def _existing_evaluate(extracted, trusted_inputs, replay_result):
    extracted=extracted if isinstance(extracted,dict) else {}
    replay_result=replay_result if isinstance(replay_result,dict) else {}
    files=extracted.get('files') or []
    if isinstance(files,dict): files=list(files)
    names=set(x for x in files if isinstance(x,str))
    notebooks=extracted.get('notebooks') or {}; workbooks=extracted.get('workbooks') or {}
    documents=extracted.get('documents') or {}; sources=extracted.get('source_text') or {}
    def row(ident,passed,weight,message,evidence):
        return {'id':ident,'passed':bool(passed),'weight':weight,'message':message,'evidence':evidence}
    present=all(x in names for x in EXPECTED)
    if TASK_NUMBER==10:
        nb=notebooks.get(EXPECTED[0]) or {}
        parsed=bool(_text(nb.get('code','')).strip()) and bool(_text(nb.get('markdown','')).strip())
        complete=parsed and isinstance(nb.get('executed_cells'),int) and nb['executed_cells']>0 and not nb.get('error_outputs') and bool(_text(nb.get('outputs_text','')).strip())
        evidence={'executed_cells':nb.get('executed_cells'),'error_outputs':nb.get('error_outputs'),'note':'Judge verifies complete sequential computation, design, estimands, uncertainty, threshold and actual figure; metadata is not science.'}
    elif TASK_NUMBER==11:
        wb=workbooks.get(EXPECTED[0]) or {}
        parsed=bool(wb) and bool(_text(sources.get(EXPECTED[1],'')).strip())
        numeric=sum(_number(v) is not None for name,t in _tables({'workbooks':{EXPECTED[0]:wb}}) for r in t if isinstance(r,(list,tuple)) for v in r)
        complete=parsed and numeric>0
        evidence={'numeric_cells':numeric,'note':'Judge assesses actual RDD, units, denominators, selection and missingness; sheet names/counts are not fixed.'}
    else:
        doc=documents.get(EXPECTED[0]) or {}
        parsed=bool(_text(doc.get('text','')).strip()) and bool(_text(sources.get(EXPECTED[1],'')).strip())
        complete=parsed
        evidence={'parsed_report':bool(_text(doc.get('text','')).strip()),'note':'Judge assesses actual policy target, counterfactual path/weights, assignment-level inference and sensitivities; no figure count or method quota.'}
    generated=set(x for x in (replay_result.get('output_files') or []) if isinstance(x,str))
    replay_ok=present and replay_result.get('attempted') is True and replay_result.get('success') is True and replay_result.get('exit_code')==0 and all(x in generated for x in GENERATED)
    arithmetic=_arithmetic(extracted)
    return [row('artifacts',present and parsed,1,'Required task artifacts are present and parse as scientific product/source; hard integrity gate only.',{'expected':EXPECTED,'found':sorted(names),'parsed':parsed}),
            row('content',present and complete,1,'Task artifact is materially nonempty/executed as required; this is not a correctness claim.',evidence),
            row('replay',replay_ok,1,'Trusted unprivileged sandbox must actually regenerate final scientific product; hard replay gate.',{'attempted':replay_result.get('attempted'),'exit_code':replay_result.get('exit_code'),'success':replay_result.get('success'),'output_files':sorted(generated),'error':replay_result.get('error'),'numeric_consistency':replay_result.get('numeric_consistency')}),
            row('arithmetic_audit',not arithmetic['violations'],0,'Evidence-only numeric identities from recognized tables; no answer target or phrase matching.',arithmetic)]


# Independently recomputed public-data anchor. No source/notebook code execution.
import hashlib
from pathlib import Path


def _trusted_path(trusted, relative):
    """Only the controller's verified manifest/root may select input bytes."""
    if not isinstance(trusted, dict) or not isinstance(trusted.get('files'), dict):
        raise ValueError('verified trusted input manifest unavailable')
    entry = trusted['files'].get(relative)
    if not isinstance(entry, dict) or not trusted.get('root'):
        raise ValueError('trusted input not in verified manifest')
    root = Path(trusted['root']).resolve()
    path = (root / relative).resolve()
    if root not in path.parents or path.is_symlink() or not path.is_file():
        raise ValueError('invalid trusted input path')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != entry.get('sha256') or (entry.get('bytes') is not None and len(raw) != entry['bytes']):
        raise ValueError('trusted manifest digest/size mismatch')
    return path


def _anchor_norm(value):
    return ' '.join(str(value).replace('\u2212', '-').replace('\u2013', '-').replace('\u2014', '-').lower().split())


def _anchor_num(value):
    if isinstance(value, bool):
        return None
    token = re.search(r'[-+]?(?:\d[\d,]*(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?', str(value).replace('\u2212', '-'))
    if token is None:
        return None
    number = float(token.group().replace(',', ''))
    return number if math.isfinite(number) else None


def _anchor_tolerance(value):
    """Half a displayed last digit (not an arbitrary effect-size tolerance)."""
    match = re.search(r'[-+]?(?:\d[\d,]*(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?', str(value).replace('\u2212', '-'))
    if not match:
        return 0.0
    mantissa, _, exponent = match.group().replace(',', '').lower().partition('e')
    return 0.5 * 10 ** (int(exponent or 0) - len(mantissa.partition('.')[2]))


def _anchor_comparison(observed, expected, units, support, label):
    value = _anchor_num(observed)
    tolerance = _anchor_tolerance(observed) + 1e-10
    return {'quantity': label, 'observed': value, 'expected': float(expected),
            'units': units, 'support': support, 'tolerance': tolerance,
            'passed': value is not None and abs(value - expected) <= tolerance}


def _anchor_result(inputs, method, computed, comparisons, unsupported=None, empty=False):
    passed = bool(comparisons) and all(x['passed'] for x in comparisons) and not unsupported and not empty
    return {'id': 'independent_anchor', 'passed': bool(passed), 'weight': 1,
            'status': 'unsupported' if unsupported and not empty else 'pass' if passed else 'fail',
            'message': unsupported or ('Independent public-input arithmetic agrees with reported role-labelled quantities.' if passed else 'Missing or inconsistent independent numeric evidence.'),
            'evidence': {'independent_computation': {'inputs': inputs, 'method': method,
                         'computed': computed, 'comparisons': comparisons},
                         'coverage': 'missing-method' if unsupported and not empty else 'checked'}}


def evaluate(extracted, trusted_inputs, replay_result):
    extracted = extracted if isinstance(extracted, dict) else {}
    checks = _existing_evaluate(extracted, trusted_inputs, replay_result)
    # Errors in trusted readers/runtime are attribution failures, never a pass.
    try:
        anchor = _independent_anchor(extracted, trusted_inputs)
    except (ImportError, OSError, ValueError, KeyError, TypeError, ZeroDivisionError) as exc:
        anchor = _anchor_result([], 'Trusted input unavailable; independent computation not performed.', {}, [], str(exc), empty=not extracted.get('files'))
    return checks + [anchor]


def _beta_fraction(a, b, x):
    # Continued fraction for regularized incomplete beta (fixed trusted arithmetic).
    qab = a + b; qap = a + 1; qam = a - 1
    c = 1.0; d = 1.0 - qab * x / qap
    d = 1.0 / max(abs(d), 1e-300) * (1 if d >= 0 else -1)
    h = d
    for m in range(1, 301):
        aa = m * (b - m) * x / ((qam + 2 * m) * (a + 2 * m))
        d = 1 + aa * d; d = d if abs(d) > 1e-300 else 1e-300
        c = 1 + aa / c; c = c if abs(c) > 1e-300 else 1e-300
        d = 1 / d; h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + 2 * m) * (qap + 2 * m))
        d = 1 + aa * d; d = d if abs(d) > 1e-300 else 1e-300
        c = 1 + aa / c; c = c if abs(c) > 1e-300 else 1e-300
        d = 1 / d; delta = d * c; h *= delta
        if abs(delta - 1) < 3e-14: return h
    raise ValueError('trusted beta arithmetic did not converge')


def _student_cdf(t, df):
    x = df / (df + t * t); a = df / 2; b = 0.5
    if x >= 1: return 0.5
    factor = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x))
    beta = factor * _beta_fraction(a, b, x) / a if x < (a + 1) / (a + b + 2) else 1 - factor * _beta_fraction(b, a, 1 - x) / b
    return 1 - beta / 2 if t >= 0 else beta / 2


def _independent_anchor(extracted, trusted_inputs):
    import csv
    import statistics
    with _trusted_path(trusted_inputs, 'context_ratings.csv').open(encoding='utf-8-sig', newline='') as stream:
        raw = list(csv.DictReader(stream))
    people = {}
    for row in raw:
        key = (row['online'], row['public'])
        person = people.setdefault(row['ID'], {})
        if key in person: raise ValueError('duplicate respondent condition')
        person[key] = row
    required = {(a, p) for a in ('online', 'offline') for p in ('public', 'private')}
    if len(people) < 2 or any(set(p) != required for p in people.values()): raise ValueError('incomplete within-person factorial cells')
    contrasts = {}
    computed = {'respondents': len(people), 'rating_rows': len(raw)}
    for outcome in ('offensive', 'inappropriate', 'rare'):
        ate = []; moderation = []
        for person in people.values():
            private = float(person['online', 'private'][outcome]) - float(person['offline', 'private'][outcome])
            public = float(person['online', 'public'][outcome]) - float(person['offline', 'public'][outcome])
            ate.append(6 * (private + public) / 2)
            moderation.append(6 * (public - private))
        for kind, values in (('ate', ate), ('interaction', moderation)):
            mean = statistics.fmean(values); se = statistics.stdev(values) / math.sqrt(len(values))
            contrasts[outcome, kind] = (mean, se)
            computed[outcome + '_' + kind + '_points'] = mean
            computed[outcome + '_' + kind + '_se'] = se
    comparisons = []; tost_count = 0
    tables = _tables(extracted)
    for location, table in tables:
        if not table: continue
        h = [_normal(c) for c in table[0]]
        difference = next((i for i, x in enumerate(h) if x in {'differencepoints', 'difference', 'estimatepoints', 'estimate'}), None)
        outcome_col = h.index('outcome') if 'outcome' in h else None
        contrast_col = h.index('contrast') if 'contrast' in h else None
        if None not in (difference, outcome_col, contrast_col):
            for ri, row in enumerate(table[1:], 1):
                if len(row) <= max(difference, outcome_col, contrast_col): continue
                outcome = {'offensiveness': 'offensive', 'offensive': 'offensive', 'inappropriateness': 'inappropriate', 'rarity': 'rare'}.get(_anchor_norm(row[outcome_col]))
                label = _anchor_norm(row[contrast_col])
                kind = 'ate' if label in {'online-offline', 'ate', 'online minus offline'} else 'interaction' if ('public-private' in label and 'difference' in label) or label == 'interaction' else None
                if outcome and kind:
                    mean, se = contrasts[outcome, kind]
                    support = {'artifact': location, 'row': ri + 1, 'outcome': outcome, 'contrast': kind, 'respondent_equal_n': len(people), 'target': 'four complete within-person cells; original-scale differences =6*native differences'}
                    comparisons.append(_anchor_comparison(row[difference], mean, 'original rating points (1-7 scale)', support, outcome + '_' + kind + '_points'))
                    if 'se' in h and len(row) > h.index('se'):
                        comparisons.append(_anchor_comparison(row[h.index('se')], se, 'original rating points', support, outcome + '_' + kind + '_se'))
        bound = next((i for i, x in enumerate(h) if x in {'boundspoints', 'equivalencebound', 'sesoipoints', 'marginpoints'}), None)
        if bound is not None and all(x in h for x in ('lowerboundp', 'upperboundp', 'tostp')):
            for ri, row in enumerate(table[1:], 1):
                if len(row) < len(h): continue
                margin = _anchor_num(row[bound])
                if margin is None or margin <= 0: continue
                mean, se = contrasts['offensive', 'ate']
                if se <= 0: raise ValueError('degenerate respondent contrast variance')
                lowerp = 1 - _student_cdf((mean + margin) / se, len(people) - 1)
                upperp = _student_cdf((mean - margin) / se, len(people) - 1)
                computed.update({'candidate_declared_equivalence_margin_points': margin, 'offensive_tost_lower_p': lowerp,
                                 'offensive_tost_upper_p': upperp, 'offensive_tost_p': max(lowerp, upperp)})
                support = {'artifact': location, 'row': ri + 1, 'outcome': 'offensive', 'respondents': len(people), 'degrees_of_freedom': len(people) - 1, 'candidate_margin': margin}
                for name, expected in [('lowerboundp', lowerp), ('upperboundp', upperp), ('tostp', max(lowerp, upperp))]:
                    comparisons.append(_anchor_comparison(row[h.index(name)], expected, 'probability', support, 'offensive_' + name))
                tost_count += 1
    nb = (extracted.get('notebooks') or {}).get(EXPECTED[0]) or {}
    covered = {c['quantity'] for c in comparisons}
    unknown = None if 'offensive_ate_points' in covered and tost_count else 'Missing recognized raw within-respondent primary contrast or candidate-margin TOST table; alternate methods/layouts require independent adapter, not automatic acceptance.'
    return _anchor_result(['context_ratings.csv'],
        'Verified CSV: form online-minus-offline for each publicity level within each respondent; average the two for ATE, subtract for moderation, multiply by6. Independently average people and estimate mean SE from respondent contrasts. Recompute Student-t TOST from raw primary mean/variance and reported positive candidate margin using fixed incomplete-beta arithmetic (no candidate execution, no fixed GS threshold).',
        computed, comparisons, unknown, empty=not extracted.get('files') or not nb.get('outputs_text'))
