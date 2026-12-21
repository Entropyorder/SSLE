"""Independent C07 rubric checks. No solution imports and no cached expected outputs."""
import csv, hashlib, json, math, os, re, shutil, subprocess, tempfile, traceback, zipfile
from pathlib import Path
from collections import Counter
import openpyxl
from docx import Document
import fitz
from lxml.etree import XMLSyntaxError
from docx.opc.exceptions import PackageNotFoundError
from openpyxl.utils.exceptions import InvalidFileException
from verifier_runtime import CandidateFailure, run_candidate

WEIGHTS=[8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3]
COUNTRIES='BGD BRA COL EGY ETH IND IDN KEN MEX NPL NGA PAK PER PHL ZAF VNM'.split()
INDICATORS=['SE.SEC.ENRR.FE','SE.SEC.ENRR.MA','SE.SEC.ENRR','SP.POP.TOTL']
SHEETS=['ReadMe','Panel','DefinitionEvidence','GenderGap','SelectedYears','Coverage','Sources']
PUBLIC=Path('/tests/inputs/material')

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def norm(x):return re.sub(r'[^a-z0-9\u4e00-\u9fff]+','',str(x).lower())
def finite(x):return type(x) in (float,int) and math.isfinite(x)
def equal(a,b):
    if b is None:return a is None or a=='' or str(a).lower() in ('nan','na','none','null','missing','n/a')
    try:return not isinstance(a,bool) and math.isfinite(float(a)) and math.isclose(float(a),b,rel_tol=1e-8,abs_tol=1e-7)
    except (ValueError,TypeError):return False
ALIASES={
'country':['country','iso3','countryiso3code','country_code','entity','国家代码','国家'],
'year':['year','date','年份','年'], 'indicator':['indicator','indicator_code','indicator_id','原指标代码','指标代码'],
'value':['value','clean_value','normalized_value','清洗值','规范值'], 'raw_value':['raw_value','original_value','原值'],
'female':['female','female_rate','female_gross','女','女性'], 'male':['male','male_rate','male_gross','男','男性'],
'gap_pp':['gap_pp','gap','difference_pp','female_minus_male','百分点差','女减男'],
'ratio':['ratio','female_male_ratio','f_m_ratio','比值'],
'official_total':['official_total','total','total_rate','官方总率'],
'population_context_only':['population_context_only','population','total_population','总人口'],
'joint_valid':['joint_valid','both_valid','paired_valid','共同有效'],
'status':['status','quality_status','missing_status','质量状态','状态'],
'source_file':['source_file','filename','source_filename','源文件','文件名'],
'source_index':['source_index','record_index','source_row','源行'],
'source_locator':['source_locator','source_location','locator','来源定位'],
'record_exists':['record_exists','source_exists','源记录存在'],
'unit':['unit','units','单位'], 'actual_year':['actual_year','selected_year','nearest_year','实际年份'],
 'target_year':['target_year','endpoint','requested_year','目标年份'],
'selection':['selection','kind','type','选择类型'], 'sha256':['sha256','hash','sha_256'],
'url':['url','upstream_url','official_url','官方URL'], 'retrieved_at_utc':['retrieved_at_utc','retrieved_at','fetch_time','抓取时间']}

def get(row,key):
    for alias in ALIASES.get(key,[key]):
        for k,v in row.items():
            if norm(k)==norm(alias):return v
    return None

def oracle():
    files=json.loads((PUBLIC/'source_manifest.json').read_text())['files']
    for f in files:
        if sha(PUBLIC/'originals'/f['filename'])!=f['sha256']:raise RuntimeError('Baked public hash mismatch: '+f['filename'])
    countries={r['id']:r for r in json.loads((PUBLIC/'originals/wb_countries.json').read_text())[1]}
    assert len(COUNTRIES)==16 and all(countries[c]['region']['id']!='NA' for c in COUNTRIES)
    source={}; counts={}; domain={}
    for indicator in INDICATORS:
        file='wb_'+indicator+'.json';data=json.loads((PUBLIC/'originals'/file).read_text())[1];rows={}
        counts[file]=(len(data),sum(r['value'] is not None for r in data))
        for i,r in enumerate(data):
            c=r['countryiso3code'];y=int(r['date'])
            if c in COUNTRIES and 2000<=y<=2023:
                if (c,y) in rows:raise RuntimeError('Duplicate actual baked input key')
                assert r['indicator']['id']==indicator
                rows[c,y]=(r,i)
        source[indicator]=rows
        for c in COUNTRIES:
            for y in range(2000,2024):
                item=rows.get((c,y));r,index=item if item else ({},None)
                v=r.get('value');v=v if finite(v) and v>=0 else None
                domain[c,y,indicator]={'value':v,'raw':r.get('value'),'record_exists':bool(item),'index':index,'file':file,'record':r}
    paired={}
    for c in COUNTRIES:
        for y in range(2000,2024):
            f,m,t,p=[domain[c,y,k]['value'] for k in INDICATORS];joint=f is not None and m is not None
            paired[c,y]={'female':f,'male':m,'official_total':t,'population_context_only':p,'gap_pp':f-m if joint else None,'ratio':f/m if joint and m!=0 else None,'joint_valid':joint}
    return domain,paired,files,counts

class Artifacts:
    def __init__(self,root):
        self.root=Path(root);self.problems={};self.book=None;self.formulas=None;self.tables={};self.doc=None;self.pdf=None;self.pdf_text='';self.doc_text='';self.rows=[];self.audit={}
        p=self.root/'secondary_enrolment.xlsx'
        if p.is_file():
            try:
                self.book=openpyxl.load_workbook(p,data_only=True);self.formulas=openpyxl.load_workbook(p,data_only=False)
                for ws in self.book:
                    rows=list(ws.values)
                    if rows:
                        # Public layout is not fixed: locate a header row containing a recognized key, or first nonempty row.
                        start=next((i for i,r in enumerate(rows[:20]) if sum(norm(v) in ('country','iso3','indicator','topic','filename','countrycode','国家代码') for v in r if v is not None)>0),0)
                        headers=[str(x) if x is not None else 'column_'+str(i) for i,x in enumerate(rows[start])]
                        self.tables[ws.title]=[dict(zip(headers,r)) for r in rows[start+1:] if any(v is not None for v in r)]
            except (OSError,ValueError,KeyError,zipfile.BadZipFile,TypeError,XMLSyntaxError,InvalidFileException) as exc:
                self.problems['xlsx']=str(exc);self.book=None;self.formulas=None;self.tables={}
        else:self.problems['xlsx']='missing secondary_enrolment.xlsx'
        p=self.root/'clean_data.csv';q=self.root/'clean_data.parquet'
        try:
            if p.is_file():
                with p.open(newline='') as f:self.rows=list(csv.DictReader(f))
            elif q.is_file():
                import pandas as pd
                self.rows=pd.read_parquet(q).astype(object).where(lambda x:x.notna(),None).to_dict('records')
            else:self.problems['data']='missing clean CSV/parquet'
        except (OSError,ValueError,TypeError,csv.Error) as exc:self.problems['data']=str(exc)
        p=self.root/'research_note.docx'
        try:
            if p.is_file():
                self.doc=Document(p);self.doc_text='\n'.join([p.text for p in self.doc.paragraphs]+[' | '.join(c.text for c in row.cells) for table in self.doc.tables for row in table.rows])
            else:self.problems['docx']='missing research_note.docx'
        except (OSError,ValueError,KeyError,zipfile.BadZipFile,XMLSyntaxError,PackageNotFoundError) as exc:
            self.problems['docx']=str(exc);self.doc=None;self.doc_text=''
        p=self.root/'research_note.pdf'
        try:
            if p.is_file():self.pdf=fitz.open(p);self.pdf_text='\n'.join(page.get_text() for page in self.pdf)
            else:self.problems['pdf']='missing research_note.pdf'
        except (OSError,ValueError,RuntimeError) as exc:self.problems['pdf']=str(exc)
        try:
            p=self.root/'audit.json';self.audit=json.loads(p.read_text())
            if not isinstance(self.audit,dict):self.audit={};self.problems['audit']='audit must be an object'
        except (OSError,ValueError) as exc:self.problems['audit']=str(exc)
        self.work_text='\n'.join(str(v) for rows in self.tables.values() for row in rows for v in row.values() if v is not None)
        self.text=(self.doc_text+'\n'+self.work_text).lower()
    def index(self,name):
        out={}
        for row in self.tables.get(name,[]):
            c=get(row,'country');y=get(row,'year');k=get(row,'indicator')
            try:y=int(y)
            except (ValueError,TypeError):continue
            key=(str(c),y,str(k)) if name in ('Panel','Coverage') else (str(c),y)
            if key in out:out[key]=None
            else:out[key]=row
        return out
    def close(self):
        if self.pdf:self.pdf.close()
        if self.book:self.book.close()
        if self.formulas:self.formulas.close()

def has(text,*patterns):return all(re.search(p,text,re.I|re.S) for p in patterns)
def anyof(text,*patterns):return any(re.search(p,text,re.I|re.S) for p in patterns)
def keyed_clean(rows):
    result={}
    for r in rows:
        try:k=(str(get(r,'country')),int(get(r,'year')),str(get(r,'indicator')))
        except (TypeError,ValueError):continue
        result[k]=None if k in result else r
    return result

def status_matches(row,expected):
    value=str(get(row,'status')).lower()
    if expected['value'] is None:return anyof(value,r'source.?missing|null|missing|源缺失|缺失')
    return anyof(value,r'obtained|valid|available|ok|取得|有效') and not anyof(value,r'invalid|not.?valid|无效')

def report_tables(artifact,paired):
    """Every reported numeric table row is checked, not a handful of matching tokens."""
    observations=[];correct=0;eligible=0;tables=0
    if not artifact.doc:return tables,correct,eligible,observations
    names={r['id']:r['name'] for r in json.loads((PUBLIC/'originals/wb_countries.json').read_text())[1]}
    numeric_fields=['female','male','gap_pp','ratio']
    aliases={'female':['female','female %','女性','女'], 'male':['male','male %','男性','男'], 'gap_pp':['gap pp','gap','difference','百分点差','女减男'], 'ratio':['f/m','ratio','比值']}
    for ti,table in enumerate(artifact.doc.tables,1):
        if len(table.rows)<2:continue
        header=[norm(c.text) for c in table.rows[0].cells]
        mapping={}
        for field,options in aliases.items():
            found=[j for j,h in enumerate(header) if any(h==norm(option) for option in options)]
            if found:mapping[field]=found[0]
        if not mapping:continue
        country_col=next((j for j,h in enumerate(header) if h in ('iso3','country','countrycode','国家','国家代码')),None)
        year_col=next((j for j,h in enumerate(header) if h in ('year','actualyear','年份','实际年份')),None)
        if country_col is None or year_col is None:continue
        tables+=1;local_good=0;local_total=0
        for row in table.rows[1:]:
            cells=[c.text.strip() for c in row.cells];country=cells[country_col]
            country=next((c for c in COUNTRIES if country==c or norm(country)==norm(names[c])),country)
            try:year=int(cells[year_col])
            except ValueError:year=None
            expected=paired.get((country,year));eligible+=1;local_total+=1
            if expected is None:continue
            ok=True
            for field,index in mapping.items():
                value=cells[index].replace(',','').rstrip('%');want=expected[field]
                if want is None:ok=ok and equal(value,None)
                else:
                    try:
                        number=float(value);decimals=len(value.split('.')[1]) if '.' in value else 0
                        # Half of the printed last decimal place, bounded to prevent a coarse rounded non-result.
                        tolerance=max(1e-7,min(.0051,.51*10**(-decimals)))
                        ok=ok and math.isfinite(number) and math.isclose(number,want,rel_tol=1e-8,abs_tol=tolerance)
                    except ValueError:ok=False
            correct+=int(ok);local_good+=int(ok)
        observations.append(f'Word table {ti}: independently matched country/actual-year/printed quantities {local_good}/{local_total}; displayed rounding tolerance <=0.0051.')
    return tables,correct,eligible,observations

def ownership(path):
    for root,dirs,files in os.walk(path):
        os.chown(root,65534,65534);os.chmod(root,0o755)
        for f in files:
            p=Path(root)/f
            if p.is_symlink():raise CandidateFailure('Submission source symlink is not a portable standalone source file')
            os.chown(p,65534,65534);os.chmod(p,0o755 if p.suffix in ('.sh','.py') else 0o644)

def rebuild(boundary_keys):
    """Actual separate-image CLI runs; source artifacts are never imported into the verifier."""
    entry=Path('/app/submission/run.sh')
    if not entry.is_file():return {'normal':False,'boundary':False,'evidence':['/app/submission/run.sh absent']}
    result={'normal':False,'boundary':False,'evidence':[]}
    scratch=Path(tempfile.mkdtemp(prefix='c07-rebuild-',dir='/tmp'));os.chmod(scratch,0o755)
    saved_out=scratch/'delivered-out';saved_code=scratch/'delivered-code'
    # Rename to preserve the delivered bytes and compare their parsed values above.
    shutil.move('/app/out',saved_out);shutil.move('/app/submission',saved_code)
    try:
        shutil.copytree(saved_code,'/app/submission');ownership('/app/submission')
        Path('/app/out').mkdir(mode=0o777);os.chmod('/app/out',0o777)
        home=scratch/'home';home.mkdir();ownership(home)
        env=dict(os.environ,HOME=str(home),TMPDIR=str(home),XDG_CACHE_HOME=str(home/'cache'),XDG_CONFIG_HOME=str(home/'config'))
        for variant in ['normal','boundary']:
            for p in Path('/app/out').iterdir():
                if p.is_dir():shutil.rmtree(p)
                else:p.unlink()
            if variant=='boundary':
                file=Path('/app/materials/material/originals/wb_SE.SEC.ENRR.MA.json');data=json.loads(file.read_text())
                for key,newvalue in zip(boundary_keys,[0,None]):
                    matches=[r for r in data[1] if (r['countryiso3code'],int(r['date']))==key]
                    if len(matches)!=1:raise RuntimeError('Boundary fixture did not locate exactly one male source record')
                    matches[0]['value']=newvalue
                os.chmod(file,0o644);file.write_text(json.dumps(data));os.chmod(file,0o444)
                manifest=Path('/app/materials/material/source_manifest.json');obj=json.loads(manifest.read_text())
                record=next(r for r in obj['files'] if r['filename']==file.name);record['sha256']=sha(file);record['bytes']=file.stat().st_size;record['non_null']=sum(r['value'] is not None for r in data[1])
                os.chmod(manifest,0o644);manifest.write_text(json.dumps(obj));os.chmod(manifest,0o444)
                result['evidence'].append('Fixture proved two actual joint-valid country-years before intervention: '+repr(boundary_keys)+'; male set to 0 and null, manifest updated for copied validation inputs.')
            cmd=['/bin/bash','/app/submission/run.sh']
            try:
                run=run_candidate(cmd,timeout=95,cwd='/app/materials',env=env)
                result['evidence'].append(f'{variant}: command={cmd!r}; exit={run.returncode}; stdout={run.stdout[-1000:]!r}; stderr={run.stderr[-1000:]!r}')
                a=Artifacts('/app/out');idx=a.index('GenderGap')
                if variant=='normal':
                    _,expected,_,_=oracle();correct=sum(bool(idx.get(k)) and all(equal(get(idx[k],field),row[field]) for field in ['female','male','gap_pp','ratio']) for k,row in expected.items())
                    normal_domain,_,_,_=oracle();rebuilt_clean=keyed_clean(a.rows)
                    clean_ok=len(rebuilt_clean)==1536 and all(bool(rebuilt_clean.get(k)) and equal(get(rebuilt_clean[k],'value'),r['value']) for k,r in normal_domain.items())
                    result['normal']=correct==384 and bool(a.doc) and bool(a.pdf) and bool(a.audit) and clean_ok
                    result['evidence'].append(f'Fresh normal rebuild independent numeric agreement: {correct}/384 country-years; no delivered outputs were in the output directory.')
                else:
                    _,expected,_,_=oracle();correct=0
                    for k,new in zip(boundary_keys,[0,None]):
                        row=idx.get(k);f=expected[k]['female'];want_gap=f if new==0 else None
                        if row and equal(get(row,'male'),new) and equal(get(row,'gap_pp'),want_gap) and equal(get(row,'ratio'),None):correct+=1
                    result['boundary']=correct==2;result['evidence'].append(f'Zero/null male guard: {correct}/2; zero permits difference but neither case permits ratio.')
                a.close()
            except CandidateFailure as exc:result['evidence'].append(variant+': '+str(exc))
    finally:
        if Path('/app/out').exists():shutil.rmtree('/app/out')
        if Path('/app/submission').exists():shutil.rmtree('/app/submission')
        shutil.move(saved_out,'/app/out');shutil.move(saved_code,'/app/submission')
        # Restore the original baked public bytes, never candidate-provided input files.
        for rel in ['material/originals/wb_SE.SEC.ENRR.MA.json','material/source_manifest.json']:
            dst=Path('/app/materials')/rel;os.chmod(dst,0o644);shutil.copyfile(Path('/tests/inputs')/rel,dst);os.chmod(dst,0o444)
        shutil.rmtree(scratch)
    return result

def evaluate(output_dir):
    checks=[];errors=[]
    try:
        domain,paired,files,counts=oracle()
        a=Artifacts('/app/out');panel=a.index('Panel');gaps=a.index('GenderGap');coverage=a.index('Coverage');clean=keyed_clean(a.rows)
        text=a.text;doc=a.doc_text.lower();n=384;long_n=1536
        # Fixed IDs, global gates where public scientific identity/closure is indivisible.
        def score(i,num,den,evidence,category='normal',global_rule=False):
            w=WEIGHTS[i-1];num=max(0,min(num,den));points=w*(num/den) if den else 0
            ident=f'C07-R{i:02d}'
            checks.append({'id':ident,'rubric_id':ident,'max_points':w,'points':points,'category':category,'outcome':'passed' if points==w else 'failed','message':f'{num}/{den} public eligible objects; '+('global all-or-nothing obligation' if global_rule else 'proportional correct/eligible aggregation'),'evidence':[f'Aggregation: {num}/{den}; '+('global' if global_rule else 'row/object proportion')]+[str(e) for e in evidence]})
        identity=has(text,r'secondary|中学',r'gross|毛入学率') and all('SE.SEC.ENRR' in str(get(r,'indicator')) or str(get(r,'indicator'))=='SP.POP.TOTL' for r in panel.values() if r) and len(panel)==long_n
        score(1,int(identity),1,[f'Panel unique domain keys={len(panel)}; metadata identity found={bool(re.search("secondary|中学",text))}'],global_rule=True)
        denominator=has(text,r'regardless of age|不论年龄|不分年龄|实际入学',r'official.*age|理论适龄|官方.*年龄',r'above 100|over.?100|超过100',r'under.age|over.age|超龄|低龄')
        score(2,int(bool(denominator)),1,['DefinitionEvidence/ReadMe/report checked for age-independent enrollment numerator, official age-group denominator, over/under-age mechanism.'],global_rule=True)
        total_num=sum(bool(gaps.get(k)) and equal(get(gaps[k],'official_total'),r['official_total']) for k,r in paired.items())
        noavg=has(text,r'not.*(?:average|平均)|cannot.*average|不能.*平均|不.*平均',r'denominator|分母') and has(text,r'unavailable|缺|不强算|cannot be reconstructed')
        score(3,int(total_num==384 and bool(noavg)),1,[f'Official totals retained exactly: {total_num}/384; separate denominator/no-simple-average explanation={bool(noavg)}'],global_rule=True)
        gapgood=sum(bool(gaps.get(k)) and equal(get(gaps[k],'gap_pp'),r['gap_pp']) and equal(get(gaps[k],'ratio'),r['ratio']) for k,r in paired.items())
        units=has(text,r'percentage points|百分点',r'dimensionless|无量纲|比值')
        score(4,gapgood if units else 0,n,[f'GenderGap independent female-minus-male and female/male agreement={gapgood}/384; units={bool(units)}; tolerance abs 1e-7, rel 1e-8.'])
        invalid_keys=[k for k,r in paired.items() if r['male'] is None or r['male']==0 or r['female'] is None]
        guard=sum(bool(gaps.get(k)) and equal(get(gaps[k],'ratio'),None) for k in invalid_keys)
        # Boundary validation necessarily executes the submitted CLI, not reference code.
        keys=[k for k,r in paired.items() if r['joint_valid'] and r['male']!=0][:2]
        assert len(keys)==2
        replay=rebuild(keys)
        score(5,guard+int(replay['boundary']),len(invalid_keys)+1,[f'Delivered missing/zero guard={guard}/{len(invalid_keys)}']+replay['evidence'],category='boundary')
        over=[(k,r) for k,r in domain.items() if k[2]!='SP.POP.TOTL' and r['value'] is not None and r['value']>100]
        assert over,'Actual fixture must contain >100 values'
        overgood=sum(bool(panel.get(k)) and equal(get(panel[k],'value'),r['value']) for k,r in over)
        example=any(k[0].lower() in text and str(k[1]) in text and (str(round(r['value'],3)) in text or f'{r["value"]:.6f}' in text or str(r['value']) in text) for k,r in over)
        score(6,overgood if example and denominator else 0,len(over),[f'Uncapped observed >100 values={overgood}/{len(over)}; real country/year/value example located={example}.'])
        calendar=has(text,r'school.year|学年',r'not.*same day|no common.*date|不能.*同|不.*统一|不能.*推定')
        score(7,int(bool(calendar)),1,['Report/DefinitionEvidence checked for annual-label versus school-year-calendar caveat; no uniform school opening date inferred.'],global_rule=True)
        selected=a.tables.get('SelectedYears',[]);sel_good=0;sel_e=[]
        for c in COUNTRIES:
            avail=[y for (cc,y),r in paired.items() if cc==c and r['joint_valid']]
            for target in [2000,2023]:
                nearest=min(avail,key=lambda y:(abs(y-target),y)) if avail else None
                rows=[r for r in selected if str(get(r,'country'))==c and equal(get(r,'target_year'),target)]
                # Tolerate explicit endpoint and nearest rows or an equivalent wide row.
                e=[r for r in rows if anyof(str(get(r,'selection')),r'endpoint|端点')]
                q=[r for r in rows if anyof(str(get(r,'selection')),r'nearest|最近')]
                eok=any(equal(get(r,'actual_year'),target) and all(equal(get(r,f),paired[c,target][f]) for f in ['female','male','gap_pp','ratio']) for r in e)
                qok=any(equal(get(r,'actual_year'),nearest) and all(equal(get(r,f),paired[c,nearest][f] if nearest is not None else None) for f in ['female','male','gap_pp','ratio']) for r in q)
                sel_good+=int(eok)+int(qok)
                if not eok or not qok:sel_e.append(f'{c}/{target}: endpoint={eok}, nearest actual {nearest}={qok}')
        noimpute=has(text,r'no .*imputation|not.*imput|不插补|不.*插值',r'nearest|最近')
        score(8,sel_good if noimpute else 0,64,[f'Endpoint and actual nearest-year objects={sel_good}/64, rule absolute distance with earlier tie; no imputation explanation={bool(noimpute)}']+sel_e[:6],category='boundary')
        pop=has(text,r'total population|总人口',r'not.*(?:school.age|适龄).*denominator|not.*denominator|不是.*分母|不.*适龄.*分母')
        score(9,int(bool(pop)),1,['ReadMe/report population context and denominator boundary checked.'],global_rule=True)
        joint_n=sum(r['joint_valid'] for r in paired.values());joint_ok=sum(bool(gaps.get(k)) and str(get(gaps[k],'joint_valid')).lower() in (str(r['joint_valid']).lower(),str(int(r['joint_valid']))) for k,r in paired.items())
        chart_count=len(a.doc.inline_shapes) if a.doc else 0
        if a.book:chart_count+=sum(len(ws._charts) for ws in a.book)
        coverage_note=has(text,r'country.year|国年',r'valid.?n|有效.?n|n=|joint_valid')
        score(10,int(joint_ok==384 and bool(coverage_note) and (chart_count==0 or has(doc,r'membership|集合|country.year',r'n\s*='))),1,[f'Explicit paired-valid eligibility={joint_ok}/384; independent joint n={joint_n}; chart objects={chart_count}; membership and n disclosure={bool(coverage_note)}'],global_rule=True)
        revision=has(text,r'snapshot|快照',r'no.*(?:older|cross.release|revision comparison)|无.*旧|不.*修订比较')
        score(11,int(bool(revision)),1,['ReadMe/report single-snapshot and no cross-release-comparison limits checked.'],global_rule=True)
        interpretation=has(doc,r'(?:does not|not|不能|不意味着|不代表).{0,100}(?:all school.age|所有适龄|全部适龄)',r'completion|完成',r'attendance|出勤|在学')
        score(12,int(bool(interpretation)),1,['Current Word report checked: high gross rate does not establish universal age-appropriate enrollment.'],global_rule=True)
        excel_good=0;excel_e=[]
        for name in SHEETS:
            ws=a.book[name] if a.book and name in a.book else None
            ok=bool(ws and ws.max_row>1 and ws.freeze_panes and ws.auto_filter.ref)
            excel_good+=int(ok);excel_e.append(f'{name}: rows={ws.max_row if ws else 0}, freeze={ws.freeze_panes if ws else None}, filter={ws.auto_filter.ref if ws else None}')
        numeric=sum(bool(panel.get(k)) and (r['value'] is None or finite(get(panel[k],'value'))) for k,r in domain.items())
        score(13,excel_good+int(numeric==1536 and has(text,r'unit|单位',r'missing|缺失')),8,excel_e+[f'Numerical cell types (nonmissing)={numeric}/1536.'])
        formula_bad=[];formulas=0
        if a.formulas:
            for ws in a.formulas:
                for row in ws:
                    for cell in row:
                        if cell.data_type=='e' or (isinstance(cell.value,str) and any(e in cell.value for e in ['#REF!','#VALUE!','#DIV/0!'])):formula_bad.append(f'{ws.title}!{cell.coordinate}:{cell.value}')
                        if cell.data_type=='f':
                            formulas+=1
                            if '[' in cell.value:formula_bad.append('external formula '+str(cell.value))
            if a.formulas._external_links:formula_bad.append('external workbook links')
        trace=has(text,r'female\s*-\s*male|女\s*减\s*男',r'female\s*/\s*male|女.*除.*男') and has(text,r'input_keys|source.*cell|源单元格|panel')
        score(14,int(bool(a.formulas) and not formula_bad and gapgood==384 and bool(trace or formulas)),1,[f'Formula count={formulas}; numeric displayed agreement={gapgood}/384; trace explanation={bool(trace)}; errors={formula_bad[:6]}'],global_rule=True)
        # Native Word evidence: at least two filled result objects, current numerical results, research narrative and sources.
        result_count,report_correct,report_eligible,report_observations=report_tables(a,paired)
        matches=report_correct
        narrative=has(doc,r'research question|研究问题',r'clean|清洗|处理',r'finding|发现',r'limit|限制',r'source|来源',r'cannot answer|不可回答|不能回答')
        report_valid=bool(a.doc) and result_count>=2 and report_eligible>0 and report_correct==report_eligible and bool(narrative)
        score(15,int(report_valid),1,[f'Word verified result tables={result_count}; matching current country/year/quantities={report_correct}/{report_eligible}; narrative sections={bool(narrative)}; text characters={len(a.doc_text)}']+report_observations,global_rule=True)
        pdf_ok=False;pdf_e=[]
        if a.pdf and a.doc:
            dt=Counter(re.findall(r'[\w.]+',a.doc_text.lower()));pt=Counter(re.findall(r'[\w.]+',a.pdf_text.lower()));common=sum((dt&pt).values());den=sum(dt.values())
            content_ratio=common/den if den else 0
            clipped=[]
            for i,page in enumerate(a.pdf):
                page.get_pixmap(matrix=fitz.Matrix(.6,.6))
                for word in page.get_text('words'):
                    if word[0]<-1 or word[1]<-1 or word[2]>page.rect.width+1 or word[3]>page.rect.height+1:clipped.append((i+1,word[4]))
            # Re-export current Word independently: verifies not an unrelated PDF with merely similar prose.
            with tempfile.TemporaryDirectory(prefix='c07-print-') as tmp:
                cmd=['libreoffice','-env:UserInstallation='+Path(tmp,'profile').as_uri(),'--headless','--convert-to','pdf','--outdir',tmp,str(a.root/'research_note.docx')]
                proc=subprocess.run(cmd,capture_output=True,text=True,timeout=60)
                path=Path(tmp)/'research_note.pdf'
                if proc.returncode or not path.exists():raise RuntimeError(f'Independent Word conversion failed: command={cmd!r}, exit={proc.returncode}, stdout={proc.stdout[-1000:]!r}, stderr={proc.stderr[-1000:]!r}')
                with fitz.open(path) as printed:
                    reproduced=norm('\n'.join(p.get_text() for p in printed));consistent=reproduced==norm(a.pdf_text)
            pdf_ok=content_ratio>.96 and not clipped and consistent and report_eligible>0 and report_correct==report_eligible
            pdf_e=[f'Searchable PDF pages={len(a.pdf)}, Word token inclusion={common}/{den} ({content_ratio:.4f}); independent current-Word printed text agrees={consistent}; out-of-page word boxes={clipped[:5]}; all pages rasterized.']
        score(16,int(pdf_ok),1,pdf_e or [a.problems.get('pdf','Missing/malformed Word or PDF')],global_rule=True)
        authentic=0
        for k,r in domain.items():
            row=clean.get(k)
            if not row:continue
            loc=get(row,'source_locator');idx=get(row,'source_index')
            location=(str(r['index']) in str(loc) or equal(idx,r['index'])) if r['index'] is not None else True
            if equal(get(row,'raw_value'),r['raw']) and equal(get(row,'value'),r['value']) and get(row,'source_file')==r['file'] and location and status_matches(row,r):authentic+=1
        panel_authentic=sum(bool(panel.get(k)) and equal(get(panel[k],'raw_value'),r['raw']) and equal(get(panel[k],'value'),r['value']) and get(panel[k],'source_file')==r['file'] and status_matches(panel[k],r) for k,r in domain.items())
        authenticity=authentic==1536 and panel_authentic==1536 and len(panel)==1536 and len(clean)==1536 and len(a.rows)==1536
        score(17,int(authenticity),1,[f'Clean source-located original/raw/normalized/status objects={authentic}/1536; workbook raw/normalized/source/status agreement={panel_authentic}/1536; total unique clean keys={len(clean)}; actual rows={len(a.rows)}; no synthetic extra observations.'],global_rule=True)
        source_rows=a.tables.get('Sources',[]);src_good=0
        for f in files:
            matched=[r for r in source_rows if get(r,'source_file')==f['filename']]
            if any(get(r,'sha256')==f['sha256'] and get(r,'url')==f['upstream_url'] and get(r,'retrieved_at_utc')==f['retrieved_at_utc'] for r in matched):src_good+=1
        coverage_good=sum(bool(coverage.get(k)) and str(get(coverage[k],'record_exists')).lower() in (str(r['record_exists']).lower(),str(int(r['record_exists']))) and status_matches(coverage[k],r) for k,r in domain.items())
        statuses=has(text,r'obtained|取得',r'source_missing|源缺失',r'parse_failure|解析失败',r'incomparable|不可比')
        score(18,int(src_good==9 and coverage_good==1536 and len(coverage)==1536 and bool(statuses)),1,[f'Official URLs/retrieval timestamps/hash source rows={src_good}/9; record presence/status domain={coverage_good}/1536; four-state taxonomy={bool(statuses)}'],global_rule=True)
        score(19,int(replay['normal']),1,replay['evidence'] or ['No submitted rebuild entrypoint.'],global_rule=True)
        audit=a.audit;readgood=0
        for file,(nread,nnull) in counts.items():
            row=audit.get('reads',{}).get(file,{}) if isinstance(audit.get('reads',{}),dict) else {}
            if isinstance(row,dict) and row.get('read_rows')==nread and row.get('non_null')==nnull and finite(row.get('selected_records')) and finite(row.get('excluded_records')) and row['selected_records']+row['excluded_records']==nread and row.get('duplicate_selected_keys')==0:readgood+=1
        inv=audit.get('join_invariants',{});audit_good=(audit.get('panel_rows')==1536 and audit.get('unique_panel_keys')==1536 and audit.get('country_year_rows')==384 and audit.get('joint_valid_n')==joint_n and isinstance(inv,dict) and bool(inv) and all(v is True for v in inv.values()))
        hgood=isinstance(audit.get('source_hashes'),dict) and all(audit['source_hashes'].get(f['filename'])==f['sha256'] for f in files)
        filelist=audit.get('files',[]);listed=0
        if isinstance(filelist,list):
            for row in filelist:
                if not isinstance(row,dict):continue
                p=a.root/str(row.get('filename',''))
                if p.is_file() and p.parent==a.root and row.get('sha256')==sha(p) and row.get('bytes')==p.stat().st_size:listed+=1
        conversion=audit.get('conversion',{})
        executed=bool(audit.get('started_at_utc') and audit.get('finished_at_utc') and finite(audit.get('elapsed_sec')) and isinstance(conversion,dict) and conversion.get('exit_code')==0)
        score(20,int(readgood==4)+int(audit_good)+int(hgood)+int(listed>=4 and executed),4,[f'Actual file read/filter/duplicate accounts={readgood}/4; join/domain invariants={audit_good}; original hashes={hgood}; verified output file hashes={listed}; timestamps/elapsed/conversion={executed}.'])
        # Invalid artifact behavior is independently exercised without changing the scored IDs.
        with tempfile.TemporaryDirectory(prefix='c07-empty-') as temp:
            empty=Artifacts(temp);empty_ok=not empty.book and not empty.doc and not empty.pdf and not empty.rows and not empty.audit
            Path(temp,'audit.json').write_text('{malformed')
            malformed=Artifacts(temp);invalid_ok=empty_ok and not malformed.audit and 'audit' in malformed.problems
            Path(temp,'audit.json').write_text('{"reads": [], "conversion": null}')
            malformed_structure=Artifacts(temp)
            invalid_ok=invalid_ok and isinstance(malformed_structure.audit,dict)
            Path(temp,'research_note.docx').write_text('not a zip')
            malformed_doc=Artifacts(temp)
            invalid_ok=invalid_ok and malformed_doc.doc is None and 'docx' in malformed_doc.problems
            Path(temp,'secondary_enrolment.xlsx').write_text('not a zip')
            malformed_book=Artifacts(temp)
            invalid_ok=invalid_ok and malformed_book.book is None and 'xlsx' in malformed_book.problems
            malformed_structure.close();malformed_doc.close();malformed_book.close()
            checks.append({'id':'diagnostic-invalid-artifacts','category':'invalid','outcome':'passed' if invalid_ok else 'failed','message':'Missing and malformed artifacts are candidate failures, not infrastructure errors.','evidence':[f'Empty-artifact problems={empty.problems}; malformed audit problem={malformed.problems.get("audit")}']})
            empty.close();malformed.close()
        a.close()
    except Exception as exc:
        errors.append({'error':str(exc),'traceback':traceback.format_exc()})
    return {'checks':checks,'errors':errors}
