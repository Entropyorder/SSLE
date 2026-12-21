"""Task-specific mechanical gates. Scientific interpretation belongs to the rubric.

Only trusted parser/launcher evidence is consumed; no candidate code is executed here.
Statuses unsupported/error mean grading-invalid, never a fabricated candidate zero.
"""
import csv
import datetime as dt
from pathlib import Path
import re


def evaluate(extracted, trusted_inputs, replay_result):
    extracted = extracted or {}
    trusted_inputs = trusted_inputs or {}
    replay_result = replay_result or {}
    results = []

    def add(key, passed, message, evidence=None, status=None, weight=1):
        results.append({'id': key, 'passed': passed, 'status': status or ('pass' if passed else 'fail'),
                        'weight': weight, 'message': message, 'evidence': evidence or {}})

    files = extracted.get('files') or []
    docs = extracted.get('documents') or {}
    notebooks = extracted.get('notebooks') or {}
    name = 'reopening_analysis.ipynb'
    report = docs.get('reopening_report.pdf') or {}
    notebook = notebooks.get(name) or {}
    report_text = report.get('text') or ''
    code = notebook.get('code') or ''
    if isinstance(code, list):
        code = '\n'.join(map(str, code))
    output_text = notebook.get('outputs_text') or ''
    if isinstance(output_text, list):
        output_text = '\n'.join(map(str, output_text))
    add('artifacts', 'reopening_report.pdf' in files and name in files,
        'Both specified final artifact paths exist.', {'files': files})
    add('parsed_content', bool(report_text.strip()) and bool(code.strip()),
        'PDF text and notebook code parse as nonempty content; not a science score.',
        {'pdf_text_chars': len(report_text), 'code_chars': len(code)})
    add('executed_notebook', bool(notebook.get('executed_cells')) and not notebook.get('error_outputs'),
        'Notebook includes executed code cells without recorded error outputs.',
        {'executed_cells': notebook.get('executed_cells'), 'errors': notebook.get('error_outputs')})
    if replay_result.get('error') and 'infrastructure' in str(replay_result['error']):
        add('clean_replay', False, 'Launcher infrastructure failed; grading invalid.',
            {'error': replay_result['error']}, 'error')
    else:
        generated = replay_result.get('output_files') or []
        add('clean_replay', replay_result.get('attempted') is True and
            replay_result.get('exit_code') == 0 and replay_result.get('success') is True and not replay_result.get('error') and
            all(x in generated for x in ('reopening_report.pdf', name)),
            'Trusted isolated replay must generate both products from empty output.',
            {'attempted': replay_result.get('attempted'), 'exit_code': replay_result.get('exit_code'),
             'output_files': generated, 'error': replay_result.get('error')})
    consistency = replay_result.get('numeric_consistency') or {}
    # No candidate stdout/metadata is treated as a trusted consistency verdict.
    if files and consistency.get('passed') is True:
        add('report_replay_consistency', True, 'Trusted controller reconciled submitted and rebuilt scientific objects.', consistency)
    elif consistency.get('passed') is False:
        add('report_replay_consistency', False, 'Trusted scientific-object reconciliation found a mismatch.', consistency)
    elif not files:
        add('report_replay_consistency', False, 'No candidate scientific objects to reconcile.')
    else:
        add('report_replay_consistency', False, 'Controller must supply scientific-object reconciliation, not byte-identical PDF checks.',
            consistency, 'unsupported')

    # Independent anchor: original event text -> actual implementation dates ->
    # fully post-policy trailing-spending windows and complete employment Fridays.
    # It does not prescribe donor method, support rule, weights, ATT or significance.
    if not files:
        add('policy_measurement_calendar', False, 'Missing policy/calendar evidence.')
        return results
    root = trusted_inputs.get('root')
    manifest = trusted_inputs.get('files') or {}
    inputs = ['Policy Milestones - State.csv', 'GeoIDs - State.csv']
    if not root or not all(x in manifest for x in inputs):
        add('policy_measurement_calendar', False, 'Trusted source input manifest unavailable.', status='error')
        return results
    try:
        with (Path(root) / inputs[1]).open(newline='', encoding='utf-8-sig') as f:
            names = {r['statefips']: r['statename'] for r in csv.DictReader(f)}
        first = {}
        with (Path(root) / inputs[0]).open(newline='', encoding='utf-8-sig') as f:
            for row in csv.DictReader(f):
                text = row['policy_description'].lower()
                date = dt.date.fromisoformat(row['date'][:10])
                if not dt.date(2020, 3, 1) <= date <= dt.date(2020, 5, 31):
                    continue
                if 'statewide' in text and 'reopened' in text and 'business' in text:
                    s = row['statefips']
                    first[s] = min(date, first.get(s, date))
        dates = {s: d for s, d in first.items() if dt.date(2020, 4, 20) <= d <= dt.date(2020, 4, 27)}
        computed = {}
        for state, date in dates.items():
            end = date + dt.timedelta(days=6)
            while end.weekday() != 4 or end - dt.timedelta(days=6) < date:
                end += dt.timedelta(days=1)
            computed[names[state]] = {'implementation': str(date),
                'spending_start': str(date+dt.timedelta(days=6)),
                'spending_end': str(date+dt.timedelta(days=13)),
                'employment_fridays': [str(end), str(end+dt.timedelta(days=7))]}
        text = re.sub(r'\s+', ' ', report_text + '\n' + output_text)
        found, mismatches = {}, []
        # Original policy-coding tables may cover candidates excluded for support.
        # Recognize state + ISO implementation date, not a fixed GS phrase/table heading.
        for state, values in computed.items():
            pattern = re.escape(state).replace(r'\ ', r'\s+') + r'\s+(2020-\d{2}-\d{2})'
            reported = re.findall(pattern, text, flags=re.I)
            if reported:
                found[state] = reported
                if values['implementation'] not in reported:
                    mismatches.append(state)
        evidence = {'independent_computation': {'inputs': inputs,
            'method': 'Read all spring event records; earliest explicit statewide reopened-business implementation per state; cohort April20–27. Add6/13 days for trailing spending and find first two Friday endpoints whose Saturday start is not before implementation.',
            'computed': computed, 'reported': found, 'units': 'calendar dates; implementation day0',
            'tolerance': 'exact event date; arbitrary justified pretreatment support exclusions allowed'},
            'mismatches': mismatches}
        if not found:
            add('policy_measurement_calendar', False, 'No unambiguous state/date pairs extracted; require semantic calendar extraction, not guessed success.', evidence, 'unsupported')
        else:
            add('policy_measurement_calendar', not mismatches,
                'Independently derived actual policy dates agree with extracted policy calendar; windows supplied for judge review.', evidence)
    except (OSError, ValueError, KeyError) as exc:
        add('policy_measurement_calendar', False, 'Trusted input/calendar parsing failed.', {'error': str(exc)}, 'error')
    return results

_base_evaluate=evaluate

def _real_calendar_anchor(extracted,trusted_inputs):
    import math
    filenames=['Policy Milestones - State.csv','GeoIDs - State.csv','Affinity - State - Daily.csv','Employment - State - Weekly.csv','COVID - State - Daily.csv']
    comparisons=[];comp={'inputs':filenames,'method':'Read all five trusted CSVs. Token-level event actions distinguish actual statewide reopened-business implementation from announcements/regional events and extended restrictions (not ended). Independently compute days6..13 and complete Saturday-Friday employment windows, March-May observed/missing counts and Pennsylvania first real easing; compare actual rendered calendar and notebook numerical tables. No candidate source execution or ATT estimator target.','computed':{},'comparisons':comparisons}
    def result(ok,status=None):return {'id':'policy_measurement_calendar','weight':1,'passed':bool(ok),'status':status or ('pass' if ok else 'fail'),'message':'Independent original-input policy semantics, complete measurement windows and missingness arithmetic.','evidence':{'independent_computation':comp}}
    if not extracted.get('files'):return result(False)
    if not trusted_inputs.get('root') or not all(p in (trusted_inputs.get('files') or {}) for p in filenames):return result(False,'error')
    try:
        root=Path(trusted_inputs['root'])
        def read(name):
            with (root/name).open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))
        geos=read(filenames[1]);names={r['statefips']:r['statename'] for r in geos}
        events=[]
        for r in read(filenames[0]):
            d=dt.date.fromisoformat(r['date'][:10])
            if dt.date(2020,3,1)<=d<=dt.date(2020,5,31):events.append((r['statefips'],d,r['policy_description'].lower()))
        first={};easing={}
        for s,d,text in events:
            if re.search(r'\breopened\b',text) and re.search(r'\bbusiness(?:es)?\b',text) and re.search(r'\bstatewide\b',text):first[s]=min(first.get(s,d),d)
            # Exact action tokens intentionally do NOT match extENDed.
            if re.search(r'\b(reopened|reopening|ended|eased|relaxed|lifted|downgraded|unveiled)\b',text) and re.search(r'business|stay at home|reopening',text):easing[s]=min(easing.get(s,d),d)
        cohort={s:d for s,d in first.items() if dt.date(2020,4,20)<=d<=dt.date(2020,4,27)}
        windows={}
        for s,d in cohort.items():
            end=d+dt.timedelta(days=6)
            while end.weekday()!=4:end+=dt.timedelta(days=1)
            windows[names[s]]={'implementation_ordinal':d.toordinal(),'spending_start_ordinal':(d+dt.timedelta(days=6)).toordinal(),'spending_end_ordinal':(d+dt.timedelta(days=13)).toordinal(),'employment_friday1_ordinal':end.toordinal(),'employment_friday2_ordinal':(end+dt.timedelta(days=7)).toordinal()}
        coverage={}
        for name,label,field,day in [(filenames[2],'Spending','spend_all','day'),(filenames[3],'Employment','emp','day_endofweek'),(filenames[4],'COVID-19 cases','new_case_count','day')]:
            rows=[r for r in read(name) if (int(r['year']),int(r['month']))>=(2020,3) and (int(r['year']),int(r['month']))<=(2020,5)]
            missing=sum(r[field] in ('','.','NA','NaN') for r in rows)
            coverage[label]={'rows':len(rows),'observed':len(rows)-missing,'missing':missing}
        comp['computed']={'candidate_cohort_windows':windows,'coverage':coverage,'Pennsylvania_easing_ordinal':easing['42'].toordinal(),'spring_policy_events':len(events)}
        def compare(loc,field,observed,expected,units,support):
            comparisons.append({'location':loc,'field':field,'observed':observed,'expected':expected,'units':units,'support':support,'tolerance':0,'passed':observed==expected})
        def date(value):
            return dt.date.fromisoformat(value) if len(value)==10 else dt.datetime.strptime('2020/'+value,'%Y/%m/%d').date()
        documents=extracted.get('documents') or {};nbs=extracted.get('notebooks') or {}
        text='\n'.join(str(d.get('text') or '') for d in documents.values())
        outputs='\n'.join(str(n.get('outputs_text') or '') for n in nbs.values())
        # A labelled row: STATE ... windows START END ['Friday1','Friday2'].
        # This parses genuine printed numerical output, never candidate source.
        for state,expected in windows.items():
            pat=re.escape(state)+r'[^\n]*?\bwindows\s+(2020-\d\d-\d\d)\s+(2020-\d\d-\d\d)\s+\[\s*[\"\'](\d\d/\d\d)[\"\']\s*,\s*[\"\'](\d\d/\d\d)[\"\']\s*\]'
            for m in re.finditer(pat,outputs,re.I):
                fields=['spending_start_ordinal','spending_end_ordinal','employment_friday1_ordinal','employment_friday2_ordinal']
                for key,value in zip(fields,m.groups()):compare('notebook:calendar:'+state,key,date(value).toordinal(),expected[key],'Gregorian date ordinal','implementation day0; trailing index / complete Saturday-Friday weeks')
        # Reconcile all explicit coverage rows; numerical zero missingness is valid.
        for label,values in coverage.items():
            pat=r'(?:^|\n)\s*(?:\d+\s+)?'+re.escape(label)+r'\s+(\d+)\s+(\d+)\s+(\d+)\s*(?:\n|$)'
            for m in re.finditer(pat,outputs+'\n'+text,re.I):
                for field,value in zip(('rows','observed','missing'),m.groups()):compare('report:coverage:'+label,field,int(value),values[field],'records','March1-May31 2020 original observation frequency')
        flat=re.sub(r'\s+',' ',text)
        # Full policy appendix columns: State, Code, restrictions-start,
        # statewide-start, eligibility-end. A dash in statewide-start is real.
        pa=re.search(r'Pennsylvania\s+PA\s+(?:\d\d/\d\d|[—–-])\s+(?:\d\d/\d\d|[—–-])\s+(\d\d/\d\d)',flat,re.I)
        if pa:compare('report:policy-calendar:Pennsylvania','first_easing',date(pa.group(1)).toordinal(),easing['42'].toordinal(),'Gregorian date ordinal','earliest actual business reopening or stay-home easing, including regional action; extended is not ended')
        # Compare explicit actual implementation dates for every printed cohort row.
        for state,expected in windows.items():
            pat=re.escape(state).replace(r'\ ',r'\s+')+r'\s+(2020-\d\d-\d\d)'
            for m in re.finditer(pat,text+'\n'+outputs,re.I):compare('report:implementation:'+state,'implementation_ordinal',date(m.group(1)).toordinal(),expected['implementation_ordinal'],'Gregorian date ordinal','first statewide actual reopened-business action')
        covered=any(c['field']=='spending_start_ordinal' for c in comparisons) and any(c['field']=='employment_friday1_ordinal' for c in comparisons) and any(c['location'].startswith('report:coverage') for c in comparisons) and pa is not None
        if not comparisons or not covered:return result(False,'unsupported')
        return result(all(c['passed'] for c in comparisons))
    except (OSError,ValueError,KeyError,TypeError,OverflowError) as exc:comp['error']=str(exc);return result(False,'error')

def evaluate(extracted,trusted_inputs,replay_result):
    ex=extracted if isinstance(extracted,dict) else {}
    results=[r for r in _base_evaluate(ex,trusted_inputs,replay_result) if r['id']!='policy_measurement_calendar']
    return results+[_real_calendar_anchor(ex,trusted_inputs or {})]
