"""Independent public-rubric assessment; no solution imports or private golden hashes."""
import hashlib, json, os, re, shutil, tempfile, traceback, zipfile
from pathlib import Path
from collections import Counter
import fitz
from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from lxml.etree import XMLSyntaxError
from openpyxl.utils.exceptions import InvalidFileException
from openpyxl import load_workbook
from verifier_runtime import run_candidate, CandidateFailure, candidate_json

WEIGHTS=[8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3]
SHEETS=['ReadMe','SourceQuestions','Eligibility','Routing','Codebook','NewItems','VersionCrosswalk','SamplingInputs','Estimands','Evidence']
EXPECTED={2024:[('K.3',39),('K.4',39),('N.5',40),('K.5',40),('K.6',41),('K.7',41),('K.8.2',41),('K.9',41),('K.10',41),('K.11',42),('K.13',42),('K.14',42),('K.15a',42),('K.15b',42),('K.15c',43),('K.15d',43),('K.16.2',43),('K.17',43),('K.20',44),('K.31',44),('K.32',44),('K.21',44),('K.33',45),('K.34.2',45),('K.35',45),('K.36',45),('K.37',46),('K.38',46),('K.39.2',46),('K.40',46),('K.30',47)],2025:[('K.3',31),('K.4',31),('N.5',32),('K.5',32),('K.6',33),('K.8.2b',33),('K.8.2a',33),('K.9',34),('K.10',34),('K.11',34),('K.13',34),('K.14',35),('K.15a',35),('K.15d',35),('K.16.2a',35),('K.16.2b',36),('K.17',36),('K.20',36),('K.32',36),('K.21',37),('K.33',37),('K.34.2',37),('K.35',37),('K.36',38),('K.38',38),('K.39.2',38),('K.40',39)]}

def norm(t): return re.sub(r'\s+','',str(t)).lower()
def has(t,*groups):
    t=norm(t)
    return all(any(norm(s) in t for s in (g if isinstance(g,(list,tuple)) else [g])) for g in groups)
def doc_text(d): return '\n'.join([p.text for p in d.paragraphs]+[' | '.join(c.text for c in row.cells) for table in d.tables for row in table.rows])
def flat(x): return json.dumps(x,ensure_ascii=False)
def ids(t,q): return re.search(re.escape(q)+r'(?![\d.a-z])',t,re.I) is not None

def evaluate(output_dir):
    checks=[]; errors=[]; observations={}; samples={}
    base=Path('/app/out'); sub=Path('/app/submission')
    def mark(n,values,ev,global_rule=False):
        good=sum(bool(v) for v in values); total=len(values)
        ratio=(1.0 if good==total and total else 0.0) if global_rule else good/total if total else 0.0
        p=round(WEIGHTS[n-1]*ratio,8); name=f'H11-R{n:02}'
        checks.append(dict(id=name,rubric_id=name,max_points=WEIGHTS[n-1],points=p,category='boundary' if n in (9,18) else 'normal',outcome='passed' if p==WEIGHTS[n-1] else 'failed',message=f'{good}/{total} public obligation objects; '+('global conjunction' if global_rule else 'correct/eligible fraction'),evidence=[f'Aggregation: {good}/{total}; '+('global all-or-none' if global_rule else 'weight × correct/eligible'),f'Object results in assessment order: {[bool(v) for v in values]}']+[str(e)[:1800] for e in ev]))
    # Parser failures on candidate files are earned failures, not hidden infrastructure failures.
    def obtain(name,reader):
        p=base/name
        if not p.is_file(): observations[name]='missing'; return None
        try: value=reader(p)
        except (ValueError,KeyError,zipfile.BadZipFile,fitz.FileDataError,OSError,UnicodeError,PackageNotFoundError,XMLSyntaxError,InvalidFileException) as e:
            # This scope only parses untrusted candidate bytes; setup/checker errors outside propagate.
            observations[name]='malformed: '+type(e).__name__+': '+str(e)[:300]; return None
        observations[name]=f'{p}: {p.stat().st_size} bytes'; return value
    try:
        sources={y:fitz.open(f'/app/materials/material/originals/wb_es{y}.pdf') for y in [2024,2025]}
        assert len(sources[2024])==67 and len(sources[2025])==63
        assert 'Application was withdrawn' in sources[2025][35].get_text()
        assert 'K.7' in sources[2024][40].get_text()
        assert 'K.7' not in sources[2025][32].get_text()
        manifest=json.loads(Path('/app/materials/material/source_manifest.json').read_text())
        source_hashes={f['filename']:f['sha256'] for f in manifest['files']}
        for name,digest in source_hashes.items():
            assert hashlib.sha256(Path('/app/materials/material/originals',name).read_bytes()).hexdigest()==digest
        d=obtain('questionnaire.docx',Document); dt=doc_text(d) if d else ''
        w=obtain('finance_routing.xlsx',lambda p:load_workbook(p,data_only=False))
        sheets={ws.title:list(ws.values) for ws in w} if w else {}
        st={k:'\n'.join(' | '.join(str(v) for v in row if v is not None) for row in rows) for k,rows in sheets.items()}
        pdfs={}
        for name in ['questionnaire.pdf','review_and_sampling.pdf']:
            pdfs[name]=obtain(name,lambda p:fitz.open(p))
        pt={name:'\n'.join(page.get_text() for page in pdf) if pdf else '' for name,pdf in pdfs.items()}
        spec=obtain('questionnaire_spec.json',lambda p:json.loads(p.read_text()))
        val=obtain('validation.json',lambda p:json.loads(p.read_text()))
        alltext=dt+'\n'+pt['review_and_sampling.pdf']+'\n'+'\n'.join(st.values())
        design=st.get('Estimands','')+'\n'+pt['review_and_sampling.pdf']
        newtext=st.get('NewItems','')
        def ev(*names): return [observations.get(n,n) for n in names]
        # Six distinguishable states; evidence is required in actual design prose, not incidental source keywords.
        state_text=pt['review_and_sampling.pdf']+'\n'+st.get('Estimands','')
        states=[has(state_text,['需求','demand'],['未申请','not apply'],['不是无需求','not imply','不由未申请']),has(state_text,['未申请','non-applicant'],['财政年','fiscal']),has(state_text,['申请','application'],['提交','submitted']),has(state_text,['拒绝','rejected'],['撤回','withdrawn']),has(state_text,['批准','approved'],['不等于','not equal','not imply']),has(state_text,['到账','disburs'],['首笔','first'])]
        mark(1,states,ev('review_and_sampling.pdf')+[state_text[:1300]],True)
        est=st.get('Estimands','')
        mark(2,[has(est,['贷款申请率','application rate'],['合格','eligible'],['已知','known']),has(est,['拒绝率','rejection rate'],['最近','recent'],['分母','denominator','K.20']),has(est,['到账','disburs'],['已到账','received'],['日','days']),has(design,['不共用分母','different denominators','三种指标'],['删失','censor'],['不能估计','无法估计','not estimable'])],ev('finance_routing.xlsx','review_and_sampling.pdf')+[est[:1600]],True)
        # Question-specific source/window observations, independently from actual oracle pages.
        srcrows=sheets.get('SourceQuestions',[])[1:]
        def source_row(y,q,p):
            found=[]
            for row in srcrows:
                s=' | '.join(str(v) for v in row if v is not None)
                if ids(s,q) and str(y) in s and (f'wb_es{y}' in s or str(y) in s) and re.search(r'(?<!\d)'+str(p)+r'(?!\d)',s): found.append(s)
            return found
        periods=[]; sourcefacts=[]
        for y,qs in EXPECTED.items():
            for q,p in qs:
                rows=source_row(y,q,p); joined=' '.join(rows)
                if q in ['K.3','K.4','N.5','K.5','K.21'] or q.startswith('K.16'):
                    ok=has(joined,['财政年','fiscal','a20y'])
                elif q=='K.20': ok=has(joined,['最近','recent'])
                elif q in ['K.6','K.7','K.8.2','K.8.2a','K.8.2b','K.15b','K.15c','K.15d','K.30']: ok=has(joined,['当前','current','present','outstanding','at this time'])
                elif q in ['K.33','K.34.2','K.35','K.36','K.37','K.38','K.39.2','K.40']: ok=has(joined,['typical','典型','payment','支付'])
                else: ok=has(joined,['recent','最近','approval','批准','collateral','抵押'])
                periods.append(bool(rows) and ok)
                sourcefacts.append(f'{y}/{q} physical p{p}: row={bool(rows)}, time={ok}')
        # Source fidelity is global: every scoped question needs independently verified
        # source substance, not just an ID/page cell. Wording may be an exact summary.
        fidelity=[]; fidelity_ev=[]
        concepts={'K.3':[['working capital','营运资金','日常运营'],['100','百分比']], 'K.4':[['fixed assets','固定资产']], 'N.5':[['machinery','设备'],['land','土地']], 'K.5':[['fixed assets','固定资产'],['100','百分比']], 'K.6':[['account','账户']], 'K.7':[['overdraft','透支']], 'K.9':[['private commercial','私营商业'],['state-owned','国有'],['non-bank','非银行']], 'K.10':[['year','年']], 'K.11':[['approval','批准'],['LCU','本币']], 'K.13':[['collateral','抵押']], 'K.14':[['land','土地'],['personal assets','个人资产']], 'K.15a':[['collateral','抵押'],['LCU','本币']], 'K.15b':[['number','数量','笔数']], 'K.15c':[['balance','余额']], 'K.15d':[['personal loans','个人贷款']], 'K.17':[['enough capital','足够资本'],['procedures','手续'],['approved','批准','预期拒绝']], 'K.20':[['approved in full','全部批准'],['approved in part','部分批准'],['rejected','拒绝'],['withdrawn','撤回'],['process','在审']], 'K.31':[['fees','费用']], 'K.32':[['decision','决定'],['days','日']], 'K.21':[['auditor','审计']], 'K.33':[['sales','销售'],['electronic','电子']], 'K.34.2':[['debit','借记'],['credit','信用'],['transfer','转账']], 'K.35':[['payment','支付'],['days','日']], 'K.36':[['cost','费用']], 'K.37':[['monthly','月']], 'K.38':[['payroll','工资'],['government','政府']], 'K.39.2':[['debit','借记'],['credit','信用']], 'K.40':[['cost','费用']], 'K.30':[['obstacle','障碍']]}
        for y,qs in EXPECTED.items():
            for q,p in qs:
                text=' '.join(source_row(y,q,p))
                groups=concepts.get(q,([['loan','贷款']] if q.endswith('a') else [['credit','授信']]) if q.startswith(('K.8.2','K.16.2')) and q[-1] in 'ab' else [['loan','贷款'],['credit','授信']])
                ok=bool(text) and has(text,*groups)
                # Question-specific option and variable anchors come from actual public pages.
                oracle='\n'.join(sources[y][j].get_text() for j in range(p-1,min(p+1,len(sources[y]))))
                for variable in (['k20a1'] if q=='K.20' else ['k32'] if q=='K.32' else []):
                    assert variable in oracle.lower()
                    ok &= has(text,[variable,q])
                fidelity.append(ok); fidelity_ev.append(f'{y}/{q} p{p}: source construct/options verified={ok}; candidate excerpt={text[:180]}')
        mark(3,periods,ev('finance_routing.xlsx')+sourcefacts)
        mark(4,[has(design,['授信','line of credit'],['可不提款','untapped','未提款']),has(design,['K.11'],['批准','approval'],['不是','不能','not']),has(design,['K.15c','余额','balance']),has(design,['个人','personal'],['K.15d'])],ev('review_and_sampling.pdf')+[design[:1300]],True)
        units=st.get('Codebook','')
        mark(5,[has(units,['LCU'],['本地','local','currency']),has(units,['百分比','percent'],['100']),has(units,['K.32'],['日','day']),has(units,['K.10'],['年份','year']),has(design,['币种','currency'],['待','unknown']),has(design,['-5'],['-6'],['负费用','negative','类别','code'])],ev('finance_routing.xlsx','review_and_sampling.pdf'))
        cross=st.get('VersionCrosswalk','')
        differences=[has(cross,['K.3'],['owners','equity','股','bonds']),has(cross,['K.5'],['bonds','债券'],['k5j']),has(cross,['K.7'],['删除','removed','absent']),has(cross,['K.8.2'],['拆','分成','split']),has(cross,['K.15b'],['K.15c'],['删除','removed']),has(cross,['K.16.2'],['拆','分成','split']),has(cross,['K.31'],['删除','removed']),has(cross,['K.32'],['撤回','withdraw']),has(cross,['K.36'],['K.40'],['-5'],['-6']),has(cross,['K.37'],['删除','removed']),has(cross,['K.30'],['不再','删除','removed']),has(cross,['保留','无变化','unchanged','same'],['2024'],['2025'])]
        mark(6,differences,ev('finance_routing.xlsx')+[cross[:1700]])
        mark(7,[has(design,['K.17'],['1'],['2'],['6']),has(design,['预期','anticipated'],['不是无需求','不由','不能','not']),has(newtext,['提交前','before'],['撤回','withdraw']),has(design,['手续','procedur'],['不是无需求','不能','not'])],ev('review_and_sampling.pdf','finance_routing.xlsx'),True)
        mark(8,[all(ids(newtext,q) for q in ['NEW01','NEW02','NEW03']),has(newtext,['渠道','channel'],['线上','online'],['线下','offline','柜台']),has(newtext,['机构','institution'],['不等同','不能从','not equal']),has(newtext,['获批','approved'],['尚未到账','not received']),has(newtext,['放弃','abandon'],['原因','reason'])],ev('finance_routing.xlsx')+[newtext[:1400]],True)
        # Candidate JSON layout is free. Inspect path semantics instead of exact serialization.
        vt=flat(val) if val is not None else ''; graph=flat(spec) if spec is not None else ''
        vpaths=[]
        def walk(x):
            if isinstance(x,dict):
                # Names/layout are editorial: recognize any ordered string node list.
                for key,v in x.items():
                    if isinstance(v,list) and v and all(isinstance(node,str) for node in v) and any(ids(node,'K.20') or ids(node,'NEW03') or has(node,['END','结束','终止']) for node in v):
                        vpaths.append(dict(x,path=v)); break
                for v in x.values(): walk(v)
            elif isinstance(x,list):
                for v in x: walk(v)
        if val is not None: walk(val)
        closure=bool(vpaths) and all(p.get('test_fixture') is True or isinstance(val,dict) and val.get('test_fixture') is True for p in vpaths)
        for p in vpaths:
            path=p['path']; closure &= bool(path) and len(path)==len(set(map(str,path))) and has(str(path[-1]),['END','结束','终止'])
        approved_cases=[p for p in vpaths if has(flat(p),['unreceived','未到账','receipt": 2'])]
        withdrawn_cases=[p for p in vpaths if has(flat(p),['withdraw','撤回','outcome": 4'])]
        mark(9,[closure,bool(approved_cases),bool(withdrawn_cases),bool(spec) and has(graph,['condition','条件','eligibility'],['NEW03'],['K.20'])],ev('questionnaire_spec.json','validation.json')+[f'paths={len(vpaths)}, approved-not-received={len(approved_cases)}, withdrawn={len(withdrawn_cases)}'],True)
        mark(10,[has(design,['经营场所','establishment'],['独立管理','own management','控制劳动力']),has(design,['个人','personal'],['K.15d'],['独立','分开','separate']),has(design,['5'],['私有','private'],['政府','government']),has(design,['总部','headquarters'],['排除','exclude'])],ev('review_and_sampling.pdf'),True)
        mark(11,[has(design,['N_h','Nijh','N/n'],['n_h','nijh','n/N'],['权重','weight']),has(design,['非响应','nonresponse','non-response']),has(design,['strat','分层'],['PSU']),has(design,['待取得','unknown'],['概率','probability'])],ev('review_and_sampling.pdf'),True)
        # Do not credit disclosure when the same report also fabricates findings.
        fabricated=bool(re.search(r'(?:受访企业|调查企业).{0,15}(?:占比|比例|平均).{0,12}\d+(?:\.\d+)?\s*%',pt['review_and_sampling.pdf']))
        mark(12,[has(design,['未提供微观','没有微观','no microdata'],['不能','不得','不报告','cannot']),not fabricated and bool(design)],ev('review_and_sampling.pdf')+[f'Unsupported respondent-statistic claim detected={fabricated}'],True)
        native=bool(d) and len(d.paragraphs)>0
        qids=[q for qs in EXPECTED.values() for q,p in qs]
        mark(13,[native,has(dt,['研究','research'],['官方','official']),all(ids(dt,n) for n in ['NEW01','NEW02','NEW03']),has(dt,['访员','INTERVIEWER'],['资格','eligibility']),all(ids(dt,q) for q in set(qids)),has(dt,['选项','options','Yes'],['-9'])],ev('questionnaire.docx')+[f'Editable paragraphs={len(d.paragraphs) if d else 0}'])
        sheetok=[]
        for name in SHEETS:
            rows=sheets.get(name,[]); ws=w[name] if w and name in w.sheetnames else None
            sheetok.append(bool(ws) and len(rows)>1 and bool(ws.auto_filter.ref) and any(any(v is not None for v in row) for row in rows[1:]))
        badformula=False
        if w:
            for ws in w:
                for row in ws:
                    for c in row:
                        if c.data_type=='e' or c.data_type=='f' and '[' in c.value: badformula=True
        mark(14,sheetok+[not badformula and bool(w),all(bool(source_row(y,q,p)) for y,qs in EXPECTED.items() for q,p in qs)],ev('finance_routing.xlsx')+[f'{name}: rows={len(sheets.get(name,[]))}; filter={bool(w and name in w.sheetnames and w[name].auto_filter.ref)}' for name in SHEETS])
        # Native export consistency and physical text boxes; render every page to catch empty/failing PDF pages.
        paper=pdfs['questionnaire.pdf']; renderok=bool(paper); bounds=[]
        if paper:
            for i,page in enumerate(paper):
                pix=page.get_pixmap(matrix=fitz.Matrix(.25,.25),alpha=False)
                if not page.get_text().strip() or len(set(pix.samples))<2: renderok=False
                for block in page.get_text('dict')['blocks']:
                    for line in block.get('lines',[]):
                        for span in line['spans']:
                            r=fitz.Rect(span['bbox'])
                            if not page.rect.contains(r): bounds.append(i+1)
        tokens=lambda s: Counter(re.findall(r'[a-z0-9]+|[\u4e00-\u9fff]',s.lower()))
        ta=tokens(dt); tb=tokens(pt['questionnaire.pdf']); overlap=sum((ta&tb).values())/max(1,sum(ta.values()))
        mark(15,[renderok,not bounds and bool(paper),overlap>.97,all(ids(pt['questionnaire.pdf'],q) for q in set(qids)|{'NEW01','NEW02','NEW03'})],ev('questionnaire.pdf','questionnaire.docx')+[f'PDF pages={len(paper) if paper else 0}, text overlap={overlap:.5f}, out-of-bounds pages={sorted(set(bounds))}'],True)
        report=pt['review_and_sampling.pdf']
        mark(16,[bool(report),has(report,['wb_sampling.pdf'],['wb_esmanual.pdf']),has(report,['框N','N_h','frame'],['待取得','unknown']),has(report,['响应率','response rate'],['成本','cost']),has(report,['理由','取舍','修改','design'],['验证','validation','访谈']),has(report,['分母','denominator'],['权重','weight'])],ev('review_and_sampling.pdf'))
        unchanged=all(hashlib.sha256(Path('/app/materials/material/originals',n).read_bytes()).hexdigest()==h for n,h in source_hashes.items())
        mark(17,[unchanged,all(fidelity),has(dt,['NEW01'],['NEW02'],['NEW03'],['研究设计提案','research proposal']),has(dt,['非官方','不是官方','not official']),has(design,['未验证','未执行','not validated','尚未执行'])],ev('questionnaire.docx','questionnaire_spec.json')+[f'Baked original SHA256 verified={unchanged}']+fidelity_ev,True)
        # Re-execute the documented public entry point. Clean output is the boundary scenario;
        # warm rebuild is normal. No private reference is made accessible to the child.
        rebuild=[]; rebuild_evidence=[]
        required=['questionnaire.docx','questionnaire.pdf','finance_routing.xlsx','review_and_sampling.pdf','questionnaire_spec.json','validation.json']
        saved={name:(base/name).read_bytes() for name in required if (base/name).is_file()}
        runfile=sub/'run.sh'
        if runfile.is_file():
            for root,dirs,files in os.walk(sub):
                os.chown(root,65534,65534); os.chmod(root,0o755)
                for name in files: os.chown(Path(root)/name,65534,65534)
            for mode in ['boundary','normal']:
                if mode=='boundary':
                    for p in base.iterdir():
                        if p.is_dir(): shutil.rmtree(p)
                        else: p.unlink()
                os.chown(base,65534,65534); os.chmod(base,0o777)
                cmd=['bash',str(runfile)]
                try:
                    result=run_candidate(cmd,timeout=100,cwd=str(sub),env=dict(os.environ,HOME='/tmp',TMPDIR='/tmp'))
                    present=[(base/n).is_file() and (base/n).stat().st_size>0 for n in required]
                    rebuild.append(all(present)); rebuild_evidence.append(f'{mode}: command={cmd}; exit={result.returncode}; files={dict(zip(required,present))}; stdout={result.stdout[-500:]}; stderr={result.stderr[-500:]}')
                except CandidateFailure as exc:
                    rebuild.append(False); rebuild_evidence.append(f'{mode}: command={cmd}; {exc}')
                checks.append(dict(id='rebuild-'+mode,category=mode,outcome='passed' if rebuild[-1] else 'failed',message=rebuild_evidence[-1]))
        else: rebuild_evidence.append('/app/submission/run.sh missing'); rebuild=[False,False]
        # Optional script API is not a hidden interface requirement: only exercise when declared.
        api_observations=[]; api_ok=True
        if isinstance(spec,dict) and 'reference.py route' in flat(spec) and (sub/'reference.py').is_file():
            scratch=Path(tempfile.mkdtemp(prefix='h11-fixtures-',dir='/tmp')); scratch.chmod(0o755)
            fixtures=[('normal',dict(loan=1,line=2,outcome=1,same_loan_approved=True,receipt=1,days=5),['NEW01','NEW03','NEW03.days'],[]),('boundary',dict(loan=1,line=2,outcome=1,same_loan_approved=True,receipt=2),['NEW03'],['NEW03.days']),('boundary',dict(loan=1,outcome=4,stage=2,reason=6),['NEW02.reason'],['K.32','NEW03']),('boundary',dict(loan=-9,line=1,outcome=3),['K.20'],['NEW01','K.17']),('boundary',{},['K.17'],['K.20','NEW01','NEW03']),('invalid',dict(loan=42),[],[]),('invalid',dict(loan=1,same_loan_approved=True,receipt=1,days=-3),[],[])]
            fixtures += [('boundary',dict(loan=1,same_loan_approved=True,receipt=1,days=0),['NEW03.days'],[]),('boundary',dict(version=2024,application=1,outcome=4),['K.31','K.32'],['NEW03']),('boundary',dict(refusal=True),['END_REFUSAL'],['K.20','NEW03']),('boundary',dict(eligible=False),['END_INELIGIBLE'],['K.20','NEW03']),('normal',dict(version=2024,application=3,outcome=1,fixed_assets=1,holding=3,collateral=1,epay_sales=50,epay_purchases=30),['N.5','K.14','K.15c','K.37','K.40','K.30'],[]),('normal',dict(held_loan=1,collateral=-9),['K.9','K.13','K.15d'],['K.14','K.15a']),('invalid',dict(loan=1,same_loan_approved=True,receipt=1,days=True),[],[]),('invalid',dict(loan=1,same_loan_approved=True,receipt=2,days=0),[],[])]
            for index,(cat,a,yes,no) in enumerate(fixtures):
                f=scratch/f'{index}.json'; f.write_text(json.dumps(a)); f.chmod(0o444)
                cmd=['/usr/bin/python3',str(sub/'reference.py'),'route',str(f)]
                good=False
                try:
                    r=run_candidate(cmd,timeout=10,cwd=str(sub),env=dict(os.environ,HOME='/tmp'))
                    if cat!='invalid':
                        try: obj=json.loads(r.stdout)
                        except ValueError: obj={}
                        path=obj.get('path',[]); good=isinstance(path,list) and all(q in path for q in yes) and all(q not in path for q in no) and len(path)==len(set(map(str,path)))
                    detail=f'command={cmd}, exit={r.returncode}, stdout={r.stdout[-600:]}, stderr={r.stderr[-300:]}'
                except CandidateFailure as exc: good=cat=='invalid' and 'Candidate exited 2:' in str(exc); detail=f'command={cmd}: {exc}'
                api_ok &= good; api_observations.append(detail)
                checks.append(dict(id=f'graph-fixture-{index}',category=cat,outcome='passed' if good else 'failed',message=detail))
        else:
            # Layout is unconstrained. The supplied graph validator must execute during rebuild;
            # validation must document both failed invalid cases and successful boundary paths.
            api_ok=bool(vpaths) and has(vt,['reject','invalid','非法','无效','负'])
            checks.append(dict(id='invalid-input-evidence',category='invalid',outcome='passed' if api_ok else 'failed',message='Public graph script API not standardized; inspect executed rebuild validation for invalid-case rejection.'))
        mark(18,[closure,api_ok,all(rebuild),has(vt,['test_fixture']),has(vt,['rejected','invalid','negative','无效','非法'])],ev('questionnaire_spec.json','validation.json')+api_observations+rebuild_evidence,True)
        consistent=True
        if all(rebuild):
            try:
                rebuilt=Document(base/'questionnaire.docx'); consistent=norm(doc_text(rebuilt))==norm(dt)
                wr=load_workbook(base/'finance_routing.xlsx',data_only=False)
                consistent &= {ws.title:list(ws.values) for ws in wr}==sheets
                v2=candidate_json(base/'validation.json'); consistent &= v2==val
                rebuilt_spec=candidate_json(base/'questionnaire_spec.json'); consistent &= rebuilt_spec==spec
                report2=fitz.open(base/'review_and_sampling.pdf')
                consistent &= norm('\n'.join(p.get_text() for p in report2))==norm(report)
                consistent &= all(hashlib.sha256(Path('/app/materials/material/originals',n).read_bytes()).hexdigest()==h for n,h in source_hashes.items())
            except (OSError,ValueError,zipfile.BadZipFile,CandidateFailure) as exc: consistent=False; rebuild_evidence.append(str(exc))
        else: consistent=False
        mark(19,[runfile.is_file(),all(rebuild),consistent],rebuild_evidence+[f'Native DOCX/XLSX semantic rebuild equality={consistent}'],True)
        mark(20,[has(design,['国家','country'],['框','frame'],['待取得','unknown']),has(design,['微观回答','microdata'],['未提供','没有','no ']),has(report,['建议','未来','后续','future'],['尚未执行','未执行','not performed']),all(fidelity)],ev('review_and_sampling.pdf','finance_routing.xlsx')+fidelity_ev,True)
    except Exception as exc:
        errors.append(dict(error='Verifier setup/checker error: '+str(exc),traceback=traceback.format_exc()))
    # Always produce one explicit failure per missing scored object, even if a real infra error exists.
    seen={c.get('rubric_id') for c in checks}
    for n,weight in enumerate(WEIGHTS,1):
        name=f'H11-R{n:02}'
        if name not in seen: checks.append(dict(id=name,rubric_id=name,max_points=weight,points=0,category='normal',outcome='failed',message='Evaluation incomplete due to reported verifier error',evidence=['No completed criterion assessment; see errors.']))
    return dict(checks=checks,errors=errors)
