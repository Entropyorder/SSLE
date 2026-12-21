"""Task-specific final gates and arithmetic evidence, standard library only.

No oracle execution, private-answer hashes, coefficient targets or prose-keyword
scientific decisions. A complete artifact is not evidence of correct causality.
Scientific interpretation and unrecognized table layouts go to the final judge.
"""
import math
import re
from html.parser import HTMLParser

TASK_NUMBER = 11
EXPECTED = ['nomination_results.xlsx', 'nomination_analysis.Rmd']
GENERATED = ['nomination_results.xlsx']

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
        sheets=wb.get('value_matrices', wb.get('sheets',{})) if isinstance(wb,dict) else {}
        iterator=sheets.items() if isinstance(sheets,dict) else enumerate(sheets) if isinstance(sheets,list) else []
        for sheet,content in iterator:
            vals=_sheet_values(content)
            if vals: result.append((name+':'+str(sheet),vals))
    for name,nb in (extracted.get('notebooks') or {}).items():
        if isinstance(nb,dict):
            parser=_HTMLTables()
            parser.feed(_text(nb.get('outputs_text','')))
            result.extend((name,t) for t in parser.tables)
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
        # An unrelated all-text header starts a new subtable. Do not apply the
        # preceding effect-table columns to a later density/count table.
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

def evaluate(extracted, trusted_inputs, replay_result):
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

# Independent public-data anchor; no local-polynomial coefficient is prescribed.
_base_evaluate = evaluate

def _independent_anchor(extracted, trusted_inputs):
    import csv
    from pathlib import Path
    filename = 'fullRDDdataset20182020_analysis.csv'
    comparisons = []
    evidence = {'independent_computation': {'inputs':[filename],
        'method':'Read trusted CSV; remove exact duplicates ignoring export index; exclude missing/zero margins. Reconstruct full valid-margin left/right extended/contested/missing denominators and outcome support. Do not estimate or target a GS RD coefficient.',
        'computed':{}, 'comparisons':comparisons}}
    def result(passed, status=None):
        return {'id':'independent_anchor','weight':1,'passed':bool(passed),'status':status or ('pass' if passed else 'fail'),
                'message':'Trusted nomination/outcome support and actual candidate denominator arithmetic.', 'evidence':evidence}
    if not extracted.get('files'): return result(False)
    if not trusted_inputs.get('root') or filename not in (trusted_inputs.get('files') or {}): return result(False,'error')
    try:
        with (Path(trusted_inputs['root'])/filename).open(newline='',encoding='utf-8-sig') as f: raw=list(csv.DictReader(f))
        rows=[]; seen=set()
        for row in raw:
            key=tuple((k,v) for k,v in row.items() if k)
            if key not in seen: rows.append(row); seen.add(key)
        valid=[r for r in rows if _number(r.get('minorityprimarymargin')) not in (None,0)]
        def side(r):return 0 if _number(r['minorityprimarymargin'])<0 else 1
        predicates={
            'validmargin':lambda r:True,
            'extendedoutcomeobserved':lambda r:_number(r['general2palt']) is not None,
            'contestedoutcomeobserved':lambda r:_number(r['general2p']) is not None,
            'bothoutcomesobserved':lambda r:all(_number(r[k]) is not None for k in ('general2p','general2palt')),
            'flaggeduncontested':lambda r:_number(r['uncontestedgen'])==1,
            'extendedoutcomemissing':lambda r:_number(r['general2palt']) is None}
        counts={label:[sum(side(r)==s and fn(r) for r in valid) for s in (0,1)] for label,fn in predicates.items()}
        computed={'raw_records':len(raw),'unique_records':len(rows),'valid_margin_records':len(valid),
                  'left_right_counts':counts,'extended_values_outside_0_1':sum(not 0<=_number(r['general2palt'])<=1 for r in rows if _number(r['general2palt']) is not None)}
        evidence['independent_computation']['computed']=computed
        aliases={'population','sample','outcome','status'}
        for location,table in _tables(extracted):
            header=None
            for index,row in enumerate(table):
                labels=[_normal(v) for v in row]
                if 'leftn' in labels and 'rightn' in labels and any(v in aliases for v in labels):
                    header=(next(i for i,v in enumerate(labels) if v in aliases),labels.index('leftn'),labels.index('rightn'));continue
                if header and max(header)<len(row):
                    label=_normal(row[header[0]])
                    if label in counts:
                        for s,j in enumerate(header[1:]):
                            v=_number(row[j])
                            if v is not None:comparisons.append({'location':location+':row'+str(index+1),'field':label+('.left' if s==0 else '.right'),'observed':v,'expected':counts[label][s],'units':'primary records','support':'deduplicated full valid-margin population','tolerance':0,'passed':v==counts[label][s]})
        if not comparisons:return result(False,'unsupported')
        return result(computed['extended_values_outside_0_1']==0 and all(c['passed'] for c in comparisons))
    except (OSError,ValueError,KeyError,TypeError) as exc:
        evidence['error']=str(exc); return result(False,'error')

def evaluate(extracted, trusted_inputs, replay_result):
    ex=extracted if isinstance(extracted,dict) else {}
    return _base_evaluate(ex,trusted_inputs,replay_result)+[_independent_anchor(ex,trusted_inputs or {})]
