"""Independent C01 verifier. All numerical expectations come from baked public JSON."""
import csv, hashlib, json, math, os, re, shutil, tempfile, traceback, zipfile
from pathlib import Path
from collections import Counter
import xml.etree.ElementTree as ET
import openpyxl
from docx import Document
import fitz
from docx.opc.exceptions import PackageNotFoundError
from verifier_runtime import CandidateFailure, run_candidate

COUNTRIES='BGD BRA COL EGY ETH IND IDN KEN MEX NPL NGA PAK PER PHL ZAF VNM'.split()
CODES=['SL.TLF.CACT.FE.ZS','SL.TLF.CACT.MA.ZS','SL.UEM.TOTL.FE.ZS','SL.UEM.TOTL.MA.ZS']
WEIGHTS=[8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3]
REQUIRED=['ReadMe','Panel','IndicatorMap','CountryComparison','Missingness','JoinAudit','Sources']
BASE=Path('/tests/inputs/materials')
RAW=BASE/'material/originals'
NS={'c':'http://schemas.openxmlformats.org/drawingml/2006/chart'}

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(s): return re.sub(r'[^\w]+','',str(s).lower())
def textrows(rows):return '\n'.join(' | '.join(str(v) for v in r.values() if v is not None) for r in rows)
def near(a,b,tol=1e-8):
    if b is None:return a in (None,'','NA','N/A','missing','null')
    try:return not isinstance(a,bool) and math.isfinite(float(a)) and abs(float(a)-b)<=tol
    except (ValueError,TypeError):return False

def finite_number(v):
    try:return not isinstance(v,bool) and math.isfinite(float(v))
    except (ValueError,TypeError,OverflowError):return False

def field(row,*names,default=None):
    lookup={norm(k):v for k,v in row.items()}
    for name in names:
        if norm(name) in lookup:return lookup[norm(name)]
    return default

def tabular(ws):
    if ws is None:return []
    rows=list(ws.values)
    # Tables may have an introductory title before their real header.
    header=next((i for i,r in enumerate(rows[:12]) if sum(v is not None for v in r)>=3),0)
    keys=[str(v) if v is not None else '_'+str(i) for i,v in enumerate(rows[header])]
    return [dict(zip(keys,r)) for r in rows[header+1:] if any(v is not None for v in r)]

def canonical(rows):
    result={}; duplicates=0
    for r in rows:
        c=field(r,'country','iso3','countryiso3code','country_code','ISO3国家代码','国家代码')
        y=field(r,'year','date','年份')
        code=field(r,'indicator','indicator_code','series','原指标代码','指标代码')
        try:y=int(y)
        except (ValueError,TypeError):continue
        if c not in COUNTRIES:continue
        if code in CODES:
            key=(c,y,code);duplicates+=int(key in result);result[key]=r
        else:
            for code in CODES:
                if code in r:
                    key=(c,y,code);duplicates+=int(key in result);result[key]={'value':r[code],**{k:v for k,v in r.items() if k!=code}}
    return result,duplicates

def value(r):return field(r,'value','clean_value','cleaned_value','normalized_value','clean','清洗值','规范值')
def rawvalue(r):return field(r,'raw_value','original_value','原值','原始值')
def pkey(r):return field(r,'country','iso3','countryiso3code','country_code','国家代码'),field(r,'indicator','indicator_code','series','原指标代码','指标代码')
def has(text,*patterns):return any(re.search(p,text,re.I) for p in patterns)
def sub(a,b):return None if a is None or b is None else a-b

def oracle():
    obs={}; records={}; meta={}; counts={}
    for code in CODES:
        data=json.loads((RAW/('wb_'+code+'.json')).read_text())[1]
        counts[code]=(len(data),sum(r['value'] is not None for r in data))
        for i,r in enumerate(data):
            key=(r['countryiso3code'] or 'raw:'+r['country']['id'],int(r['date']),code)
            if key in records:raise RuntimeError('Baked public snapshot has duplicate '+repr(key))
            records[key]=(r,i)
            if key[0] in COUNTRIES and 2000<=key[1]<=2023:obs[key]=r['value']
        meta[code]=json.loads((RAW/('meta_'+code+'.json')).read_text())[1][0]
    countries={r['id']:r for r in json.loads((RAW/'wb_countries.json').read_text())[1]}
    expected={(c,y,k):obs.get((c,y,k)) for c in COUNTRIES for y in range(2000,2024) for k in CODES}
    if len(expected)!=1536 or any(countries[c]['region']['id']=='NA' for c in COUNTRIES):raise RuntimeError('Invalid oracle domain')
    return expected,records,meta,countries,counts

class Inspector:
    def __init__(self,out):
        self.out=Path(out); self.problems=[]; self.wb=None; self.formulas=None; self.tables={}; self.doc=None; self.pdf=None; self.doc_text=''; self.pdf_text=''; self.audit={}; self.clean=[]; self.images=0; self.chart_xml=[]
        p=self.out/'labour_gender_audit.xlsx'
        if p.exists():
            try:
                self.wb=openpyxl.load_workbook(p,data_only=True);self.formulas=openpyxl.load_workbook(p,data_only=False)
                self.tables={s:tabular(self.wb[s]) for s in self.wb.sheetnames}
                with zipfile.ZipFile(p) as z:
                    self.chart_xml=[ET.fromstring(z.read(n)) for n in z.namelist() if re.fullmatch(r'xl/charts/chart\d+\.xml',n)]
            except (ValueError,KeyError,OSError,zipfile.BadZipFile,ET.ParseError) as exc:self.problems.append('invalid workbook: '+str(exc))
        try:
            self.doc=Document(self.out/'research_note.docx')
            self.doc_text='\n'.join([p.text for p in self.doc.paragraphs]+[' | '.join(c.text for c in row.cells) for t in self.doc.tables for row in t.rows]);self.images=len(self.doc.inline_shapes)
        except (OSError,ValueError,KeyError,zipfile.BadZipFile,PackageNotFoundError) as exc:self.problems.append('absent/invalid DOCX: '+str(exc))
        try:
            self.pdf=fitz.open(self.out/'research_note.pdf');self.pdf_text='\n'.join(p.get_text() for p in self.pdf)
        except (OSError,RuntimeError,ValueError) as exc:self.problems.append('absent/invalid PDF: '+str(exc))
        try:self.audit=json.loads((self.out/'audit.json').read_text())
        except (OSError,ValueError) as exc:self.problems.append('absent/invalid audit: '+str(exc))
        if not isinstance(self.audit,dict):self.audit={};self.problems.append('audit must be an object')
        p=self.out/'clean_data.csv'
        try:
            if p.exists():
                with p.open(newline='') as f:self.clean=list(csv.DictReader(f))
            elif (self.out/'clean_data.parquet').exists():
                import pandas as pd
                self.clean=pd.read_parquet(self.out/'clean_data.parquet').where(lambda df:df.notna(),None).to_dict('records')
        except (OSError,ValueError,UnicodeError) as exc:self.problems.append('invalid clean data: '+str(exc))
        self.panel,self.duplicates=canonical(self.tables.get('Panel',[]));self.clean_index,self.clean_duplicates=canonical(self.clean)
        self.maprows=self.tables.get('IndicatorMap',[]);self.comparisons={pkey(r):r for r in self.tables.get('CountryComparison',[]) if pkey(r)[0] in COUNTRIES and pkey(r)[1] in CODES}
        self.alltext='\n'.join(textrows(v) for v in self.tables.values())+'\n'+self.doc_text
    def val(self,key):return value(self.panel.get(key,{}))

def execute_rebuild(label, mutate=None, timeout=65):
    """Run the public script with absolute public paths, no private arguments/API."""
    submission=Path('/app/submission'); public=Path('/app/materials'); output=Path('/app/out')
    if not (submission/'run.sh').is_file():return False,{'label':label,'error':'/app/submission/run.sh missing'},None
    root=Path(tempfile.mkdtemp(prefix='c01-'+label+'-',dir='/tmp'));root.chmod(0o755)
    owned=root/'submission';shutil.copytree(submission,owned,symlinks=False)
    materials=root/'materials';shutil.copytree(BASE,materials)
    if mutate:mutate(materials)
    # Every fixture is constructed and validated before candidate execution.
    for directory,dirs,files in os.walk(materials):
        Path(directory).chmod(0o755)
        for name in files:(Path(directory)/name).chmod(0o444)
    for directory,dirs,files in os.walk(owned):
        os.chown(directory,65534,65534);Path(directory).chmod(0o755)
        for name in files:
            p=Path(directory)/name;os.chown(p,65534,65534);p.chmod(0o755 if p.suffix=='.sh' else 0o644)
    saved_public=root/'original-materials';saved_output=root/'original-out';saved_submission=root/'original-submission'
    shutil.move(str(public),str(saved_public));shutil.move(str(submission),str(saved_submission))
    if output.exists():shutil.move(str(output),str(saved_output))
    saved_public.chmod(0o700);saved_submission.chmod(0o700)
    if saved_output.exists():saved_output.chmod(0o700)
    shutil.move(str(materials),str(public));shutil.move(str(owned),str(submission));output.mkdir(mode=0o777);output.chmod(0o777)
    env=dict(os.environ);env.update({'HOME':str(root/'home'),'MPLCONFIGDIR':str(root/'cache'),'TMPDIR':str(root/'tmp'),'PYTHONDONTWRITEBYTECODE':'1'})
    for key in ['HOME','MPLCONFIGDIR','TMPDIR']:
        Path(env[key]).mkdir(mode=0o777);Path(env[key]).chmod(0o777)
    command=['/bin/bash','/app/submission/run.sh']; note={'label':label,'command':command,'cwd':'/app/materials'}; ok=False
    try:
        try:
            result=run_candidate(command,timeout=timeout,cwd='/app/materials',env=env)
            note.update({'exit_code':result.returncode,'stdout':result.stdout[-2000:],'stderr':result.stderr[-2000:]});ok=True
        except CandidateFailure as exc:note['error']=str(exc)
        inspected=Inspector(output) if ok else None
        # Inspector data is in memory; retain generated files outside private tests.
        retained=root/'generated';shutil.move(str(output),str(retained))
        if inspected:inspected.out=retained
    finally:
        if output.exists():shutil.rmtree(output)
        shutil.rmtree(public);shutil.move(str(saved_public),str(public));shutil.rmtree(submission);shutil.move(str(saved_submission),str(submission))
        if saved_output.exists():shutil.move(str(saved_output),str(output))
        public.chmod(0o755);submission.chmod(0o755)
        if output.exists():output.chmod(0o755)
    return ok,note,inspected

def evaluate(output_dir):
    checks=[];errors=[]
    def add(n,passed,total,detail,global_rule=False,category='normal'):
        weight=WEIGHTS[n-1]; ratio=(int(passed==total and total>0) if global_rule else passed/total if total else 0);points=round(weight*ratio,8)
        checks.append({'id':f'C01-R{n:02d}','rubric_id':f'C01-R{n:02d}','max_points':weight,'points':points,'category':category,'outcome':'passed' if points==weight else 'failed','message':detail[:1500],'evidence':[{'observation':detail[:4000],'numerator':int(passed),'denominator':int(total),'aggregation':'global conjunction, no partial identity/provenance credit' if global_rule else 'correct eligible objects / all public eligible objects','artifact_root':'/app/out'}]})
    try:
        expected,records,meta,countries,counts=oracle(); s=Inspector('/app/out')
        mapping={field(r,'indicator','indicator_code','code','原指标代码'):r for r in s.maprows}
        # Four global semantic identities, using actual source definitions, not filenames alone.
        identities=[]; ages=[]; denoms=[]
        for code in CODES:
            r=mapping.get(code,{});t=textrows([r]); fem='.FE.' in code;part='.TLF.' in code
            sex=field(r,'sex','gender','性别',default='');construct=field(r,'construct','target_construct','目标构念',default='')
            sexok=has(str(sex),r'^female$' if fem else r'^male$',r'女' if fem else r'男') or meta[code]['name'].lower() in t.lower()
            constructok=has(str(construct),r'participation|参与' if part else r'unemployment|失业') or meta[code]['name'].lower() in t.lower()
            identities.append(bool(r) and sexok and constructok and has(t,r'model[l]?ed.*ILO|ILO.*model|模型估计') and has(s.doc_text,r'model[l]?ed|模型估计'))
            age=field(r,'age','age_population','年龄','年龄总体',default=t)
            ages.append(bool(r) and (has(str(age),r'15\+|15 and older|15岁.*以上') if part else has(str(age),r'not specified|未.*(明确|说明|提供)|unknown|labor force|劳动力|15\+')) and not has(str(age),r'15\s*[–—-]\s*64'))
            d=str(field(r,'denominator','分母',default=t));denoms.append(bool(r) and has(d,r'population|人口' if part else r'labo[u]?r force|劳动力'))
        forbidden=has(s.alltext,r'employment rate\s*=\s*participation\s*-\s*unemployment|就业率\s*=\s*.*参与率\s*[-−]\s*.*失业率')
        add(1,sum(identities),4,'IndicatorMap four actual official identities, sex/construct and WDI/ILO modeled source inspected; document modeled-estimate qualification: '+str(identities),True)
        add(2,sum(ages),4,'Metadata population definitions inspected; participation 15+, unemployment age not invented; '+str(ages),True)
        add(3,sum(denoms)+int(not forbidden and has(s.doc_text,r'denominator|分母') and has(s.doc_text,r'not.*employment rate|不.*就业率|does not yield an employment rate')),5,'Population versus labor-force denominators; no fabricated employment-rate arithmetic: '+str(denoms),True)
        goodcountries=0
        for c in COUNTRIES:
            rr=[r for (iso,y,k),r in s.panel.items() if iso==c]
            goodcountries+=bool(rr) and all(field(r,'country_name','name','国家名称')==countries[c]['name'] for r in rr)
        selection=has(s.alltext,r'aggregate|聚合') and has(s.alltext,r'region|国家元数据|country metadata')
        add(4,goodcountries if selection else 0,16,'Official ISO3 and country names verified across Panel; country metadata aggregate exclusion disclosed='+str(selection))
        present=sum(key in s.panel for key in expected)
        add(5,present if not s.duplicates else 0,1536,f'Panel requested domain: {present}/1536 country/year/indicator objects, {len({(c,y) for c,y,k in s.panel})}/384 country-years; duplicates={s.duplicates}')
        # Accept gap columns in any meaningful table, not only a reference sheet name.
        gaprows=[]
        for rows in s.tables.values():
            for r in rows:
                if field(r,'participation_gap_pp','participation_gap','lfpr_gap','劳动参与差距') is not None or field(r,'unemployment_gap_pp','unemployment_gap','失业差距') is not None:gaprows.append(r)
        gapindex={}
        for r in gaprows:
            try:gapindex[field(r,'country','iso3','country_code'),int(field(r,'year','年份'))]=r
            except (ValueError,TypeError):pass
        gapgood=0
        for c in COUNTRIES:
            for y in range(2000,2024):
                r=gapindex.get((c,y),{})
                for a,b,names in [(CODES[0],CODES[1],('participation_gap_pp','participation_gap','lfpr_gap','劳动参与差距')),(CODES[2],CODES[3],('unemployment_gap_pp','unemployment_gap','失业差距'))]:
                    gapgood+=bool(r) and near(field(r,*names),sub(expected[c,y,a],expected[c,y,b]))
        pp_units=has(s.alltext,r'percentage points|百分点|\bpp\b')
        add(6,gapgood if pp_units else 0,768,'Independent female-minus-male differences compared for all 384 country-years and both constructs; pp labels='+str(pp_units))
        changegood=0;eligood=0; changes={}
        for c in COUNTRIES:
            for code in CODES:
                first,last=expected[c,2000,code],expected[c,2023,code];delta=sub(last,first);changes[c,code]=delta;r=s.comparisons.get((c,code),{})
                good=bool(r) and near(field(r,'start_value','value_2000','2000'),first) and near(field(r,'end_value','value_2023','2023'),last) and near(field(r,'change_pp','change','delta','变化'),delta)
                valid=sum(expected[c,y,code] is not None for y in range(2000,2024));good=good and near(field(r,'valid_years','n_years','有效年数'),valid)
                changegood+=good
                eligible=field(r,'eligible','rank_eligible','共同样本资格');expectedeligible=first is not None and last is not None
                eligood+=bool(r) and eligible in ([True,1,'true','True','yes','eligible'] if expectedeligible else [False,0,'false','False','no','ineligible']) and (delta is not None or field(r,'rank','ranking') in (None,''))
        add(7,changegood,64,'All 64 fixed-window endpoints, unrounded changes and valid-year counts independently verified. Alternative-window disclosure='+str(has(s.alltext,r'alternative|替代')))
        ranksok=0; ranked=0
        for code in CODES:
            ranked_rows=[(changes[c,code],field(s.comparisons.get((c,code),{}),'rank','ranking')) for c in COUNTRIES if field(s.comparisons.get((c,code),{}),'rank','ranking') not in (None,'')]
            # Ascending or descending ranking is acceptable when consistently disclosed;
            # no rank column is mandatory. What matters is a common eligible window.
            ranked+=len(ranked_rows)
            numeric=[(v,float(r)) for v,r in ranked_rows if v is not None and finite_number(r)]
            asc=all((v1-v2)*(r1-r2)>=0 for v1,r1 in numeric for v2,r2 in numeric)
            desc=all((v1-v2)*(r1-r2)<=0 for v1,r1 in numeric for v2,r2 in numeric)
            if len(numeric)==len(ranked_rows) and (asc or desc):ranksok+=len(ranked_rows)
        add(8,eligood+ranksok,64+ranked,'Fixed 2000–2023 common-window eligibility checked; any supplied ranks must be monotone within an eligible indicator, with either declared direction accepted.')
        precision=sum(key in s.panel and near(rawvalue(s.panel[key]),v,1e-10) and near(s.val(key),v,1e-10) for key,v in expected.items())
        add(9,precision,1536,'Original JSON precision retained in raw and clean Panel values, arithmetic tolerance 1e-10 absolute; display rounding kept separate.')
        joins=s.tables.get('JoinAudit',[]);jointext=textrows(joins)
        joinok=len(joins)>=4 and has(jointext,r'country.?year|country/year|国家.*年') and has(jointext,r'one.to.one|一对一') and all(near(field(r,'multiple_matches','multi_matches','多重匹配数'),0) for r in joins)
        join_numeric=0
        for code in CODES:
            jr=next((r for r in joins if field(r,'indicator','indicator_code')==code),{})
            matched=sum((c,y,code) in records for c in COUNTRIES for y in range(2000,2024))
            total=counts[code][0]
            join_numeric+=all(near(field(jr,*names),number) for names,number in [(('left_rows',),384),(('left_unique_keys',),384),(('right_rows',),total),(('right_unique_keys',),total),(('matched','matched_rows'),matched),(('left_unmatched',),384-matched),(('right_unmatched',),total-matched),(('multiple_matches',),0)])
        joinok=joinok and join_numeric==4
        # R10 finalized after actual duplicate-input execution below.
        # Chart data references and PDF image bounding boxes are native-object checks.
        charttitles=[' '.join(n.itertext()) for tree in s.chart_xml for n in tree.findall('.//c:title',NS)]
        charttext=' '.join(charttitles)+' '+s.doc_text
        plotsgood=sum([s.images>=2 or len(s.chart_xml)>=2,has(charttext,r'gap|差距'),has(charttext,r'endpoint|端点'),has(s.doc_text,r'WDI|World Bank|世界银行') and has(s.doc_text,r'not causal|non.causal|非因果')])
        add(11,plotsgood,4,f'Native Excel charts={len(s.chart_xml)}, DOCX embedded figures={s.images}; chart titles={charttitles[:4]}; source/noncausal captions inspected.')
        # Extrema must be actual report statements and resolve to real workbook cells.
        refs=re.findall(r'CountryComparison!\$?([A-Z]+)\$?(\d+)',s.doc_text); resolved=[]
        if s.wb and 'CountryComparison' in s.wb:
            for col,row in refs:resolved.append((int(row),s.wb['CountryComparison'][col+row].value))
        extrema_ok=0;selected_extrema=0
        for code in CODES:
            vals=[(c,v) for (c,k),v in changes.items() if k==code and v is not None]
            if not vals:continue
            for target in [min(v for c,v in vals),max(v for c,v in vals)]:
                countries_at=[c for c,v in vals if abs(v-target)<1e-10]
                # A paragraph/table statement must link a matching number, country and worksheet.
                segments=s.doc_text.split('\n')
                selected=any((code in seg or has(seg,r'participation|参与') and code==CODES[0]) and has(seg,r'largest|smallest|maximum|minimum|最大|最小') for seg in segments)
                selected_extrema+=int(selected)
                extrema_ok+=selected and any((code in seg or has(seg,r'participation|参与') and code==CODES[0]) and any(c in seg or countries[c]['name'] in seg for c in countries_at) and f'{target:.2f}' in seg and 'CountryComparison!' in seg for seg in segments) and any(near(v,target,0.0051) for row,v in resolved)
        add(12,extrema_ok,max(2,selected_extrema),f'Report-selected largest/smallest changes independently resolved; explicit workbook cell references={refs[:12]}')
        sheetok=sum(name in s.tables and len(s.tables[name])>0 for name in REQUIRED)
        operational=sum(bool(s.wb[name].freeze_panes and s.wb[name].auto_filter.ref) for name in REQUIRED if s.wb and name in s.wb)
        numeric=sum(type(field(r,'year')) is int and (value(r) is None or type(value(r)) in (int,float)) for r in s.tables.get('Panel',[]))
        add(13,sheetok+operational+int(numeric==1536),15,f'Populated required sheets={sheetok}/7, freeze/filter={operational}/7, correctly typed Panel rows={numeric}/1536; readable native workbook.')
        errors_in_cells=[];formulacount=0
        if s.formulas:
            for ws in s.formulas:
                for row in ws:
                    for cell in row:
                        if cell.data_type=='e' or (isinstance(cell.value,str) and cell.value.startswith(('=#REF!','=#[VALUE]'))):errors_in_cells.append(f'{ws.title}!{cell.coordinate}')
                        if cell.data_type=='f':formulacount+=1
        documented=has(s.alltext,r'Panel!|源单元格') and has(s.alltext,r'female\s*-\s*male|女.*减.*男') and has(s.alltext,r'end_value\s*-\s*start_value|2023.*[-−].*2000')
        cached=(gapgood==768 and changegood==64)
        external=bool(getattr(s.formulas,'_external_links',[])) if s.formulas else False
        add(14,int(bool(s.formulas) and not errors_in_cells and not external and cached and (formulacount>0 or documented)),1,f'Key calculation cached values checked independently; formulas={formulacount}; explicit calculation documentation={documented}; spreadsheet errors={errors_in_cells[:5]}, external workbooks={external}',True)
        doctext=s.doc_text
        docconditions=[len(doctext)>1200,has(doctext,r'research question|研究问题'),has(doctext,r'ILO') and has(doctext,r'WDI|World Bank|世界银行'),has(doctext,r'duplicate|重复') and has(doctext,r'missing|null|缺失'),has(doctext,r'cannot|limitations|不能|限制'),sum(len(t.rows)>1 for t in (s.doc.tables if s.doc is not None else []))+s.images>=2,all(filename in doctext for filename in [p.name for p in RAW.iterdir()]),extrema_ok>=2]
        add(15,sum(docconditions),len(docconditions),'DOCX research question, actual source identity, cleaning, current two result objects, findings, limitations and per-file references inspected: '+str(docconditions),True)
        pdfok=[]; pageobs=[]
        if s.pdf:
            for page in s.pdf:
                rect=page.rect; blocks=page.get_text('dict')['blocks'];inside=True
                for b in blocks:
                    x0,y0,x1,y1=b['bbox']
                    if x0<-.5 or y0<-.5 or x1>rect.width+.5 or y1>rect.height+.5:inside=False
                pix=page.get_pixmap(matrix=fitz.Matrix(.5,.5),alpha=False)
                pageobs.append({'page':page.number+1,'size':[rect.width,rect.height],'objects_inside_page':inside,'rendered_pixels':[pix.width,pix.height]})
            dtokens=[norm(x) for x in re.findall(r'\b[\w]+\b',doctext) if len(x)>1]
            pnorm=norm(s.pdf_text); parity=sum(t in pnorm for t in dtokens)/max(1,len(dtokens))
            pdfok=[len(s.pdf_text)>1000,parity>.97,all(p['objects_inside_page'] for p in pageobs),has(s.pdf_text,r'percentage points|百分点|\bpp\b'),all(f'{v:.2f}' in s.pdf_text for c,k in changes for v in [changes[c,k]] if k==CODES[0] and v is not None)]
        add(16,sum(pdfok),5,'PDF searchable rendering, DOCX token parity and independently computed female-participation changes checked; '+str(pdfok)+'; pages='+str(pageobs),True)
        authenticity=0
        for key,v in expected.items():
            r=s.clean_index.get(key,{});rec=records.get(key);filename='wb_'+key[2]+'.json';loc=str(field(r,'source_locator','locator','source_record','源文件定位',default=''))
            authenticity+=bool(r) and near(value(r),v,1e-10) and near(rawvalue(r),v,1e-10) and filename in str(field(r,'source_file','source','来源文件',default='')) and bool(loc) and (not rec or str(rec[1]) in loc or str(key[1]) in loc)
        add(17,int(authenticity==1536 and len(s.clean_index)==1536 and not s.clean_duplicates),1,f'Global provenance: {authenticity}/1536 clean observations traced to original source/value/location; unique={len(s.clean_index)} duplicates={s.clean_duplicates}',True)
        source_rows=s.tables.get('Sources',[]);auditsources=s.audit.get('sources',[]);allsource=textrows(source_rows)+json.dumps(auditsources)
        manifest=json.loads((BASE/'material/source_manifest.json').read_text())['files']
        hashes=sum(all(str(item[name]) in allsource for name in ['filename','sha256','retrieved_at_utc']) and item['upstream_url'] in allsource and item['sha256']==digest(RAW/item['filename']) for item in manifest)
        statuses=' '.join(str(field(r,'status','quality_status','质量状态',default='')) for r in s.clean)
        state_contract=has(s.alltext,r'obtained|取得') and has(s.alltext,r'source_missing|源缺失') and has(s.alltext,r'parse_failure|解析失败') and has(s.alltext,r'incomparable|不可比')
        statusok=sum(bool(r) and (has(str(field(r,'status','quality_status',default='')),r'obtained|取得|valid|ok') if v is not None else has(str(field(r,'status','quality_status',default='')),r'missing|缺失')) for key,v in expected.items() for r in [s.clean_index.get(key,{})])
        add(18,hashes+int(state_contract)+int(statusok==1536),11,f'Exact SHA-256 source inventory={hashes}/9; four-state disclosure={state_contract}; actual observed states={statusok}/1536; complete domain checked without zero filling.')
        # Normal end-to-end rebuild first; uses public entrypoint only.
        ok,normal,rebuild=execute_rebuild('normal')
        rebuild_values=sum(near(rebuild.val(k),v) and k in rebuild.panel for k,v in expected.items()) if rebuild else 0
        outputs=['labour_gender_audit.xlsx','research_note.docx','research_note.pdf','audit.json']
        rebuildcomplete=bool(ok and rebuild and rebuild_values==1536 and all((rebuild.out/p).is_file() for p in outputs) and len(rebuild.clean_index)==1536 and len(rebuild.doc_text)>1000 and len(rebuild.pdf_text)>1000)
        add(19,int(rebuildcomplete),1,'Actual demoted public run.sh execution from original inputs to empty /app/out; scientific values='+str(rebuild_values)+'/1536; subprocess='+json.dumps(normal,default=str),True)
        # Actual source-null endpoint fixture: selected record must exist exactly once.
        endpoint_key=('BGD',2023,CODES[0]);assert endpoint_key in records and expected[endpoint_key] is not None
        def null_endpoint(materials):
            p=materials/('material/originals/wb_'+CODES[0]+'.json');data=json.loads(p.read_text());selected=[r for r in data[1] if r['countryiso3code']=='BGD' and r['date']=='2023'];assert len(selected)==1;selected[0]['value']=None;p.write_text(json.dumps(data));assert sum(r['value'] is None for r in data[1] if r['countryiso3code']=='BGD' and r['date']=='2023')==1
        bok,bnote,boundary=execute_rebuild('null-endpoint',null_endpoint)
        brow=boundary.comparisons.get(('BGD',CODES[0]),{}) if boundary else {}
        boundaryok=bool(bok and boundary and endpoint_key in boundary.panel and near(boundary.val(endpoint_key),None) and bool(brow) and near(field(brow,'change_pp','change','delta'),None) and field(brow,'eligible','rank_eligible') in (False,0,'false','False','no','ineligible') and len(boundary.panel)==1536)
        boundarygap=next((r for rows in (boundary.tables.values() if boundary else []) for r in rows if field(r,'country','iso3')=='BGD' and near(field(r,'year'),2023) and field(r,'unit') in ('percentage points','pp','百分点') and 'participation_gap_pp' in r),{})
        boundaryok=boundaryok and bool(boundarygap) and near(field(boundarygap,'participation_gap_pp'),None)
        checks.append({'id':'diagnostic-null-endpoint','category':'boundary','outcome':'passed' if boundaryok else 'failed','message':'Executed candidate on validated existing BGD 2023 female participation set to source null; fixed change must be absent and ineligible.','evidence':[bnote,{'record':endpoint_key,'condition_reached':True,'null_change_and_full_domain':boundaryok}]})
        # Duplicate is a meaningful invalid-input case; a nonzero must identify duplicate/key error.
        def duplicate(materials):
            p=materials/('material/originals/wb_'+CODES[0]+'.json');data=json.loads(p.read_text());selected=[r for r in data[1] if r['countryiso3code']=='BGD' and r['date']=='2023'];assert len(selected)==1;data[1].append(dict(selected[0]));p.write_text(json.dumps(data));assert sum(r['countryiso3code']=='BGD' and r['date']=='2023' for r in data[1])==2
        iok,inote,_=execute_rebuild('duplicate-key',duplicate,timeout=25)
        invalidok=not iok and has(str(inote.get('error','')),r'duplicate|重复|one.to.one|not unique')
        checks.append({'id':'diagnostic-duplicate-key','category':'invalid','outcome':'passed' if invalidok else 'failed','message':'Actual candidate run on proven duplicate country/year fixture must fail explicitly.','evidence':[inote,{'duplicate_count':2,'rejection_observed':invalidok}]})
        add(10,int(joinok)+int(invalidok),2,'JoinAudit actual one-to-one ledger='+str(joinok)+'; validated duplicate fixture actual rejection='+str(invalidok)+'; '+json.dumps(inote,default=str),category='invalid')
        # Boundary handling is part of R07, not a new scored ID.
        r7=next(c for c in checks if c['id']=='C01-R07')
        r7['evidence'].append({'boundary_fixture':'BGD/2023/female participation source null','command':bnote,'null_fixed_change':boundaryok})
        r7['evidence'].append({'aggregation':'correct fixed endpoint objects plus one actual null-endpoint execution / 65','numerator':changegood+int(boundaryok),'denominator':65})
        if not boundaryok:
            r7['points']=round(r7['max_points']*(changegood/65),8);r7['outcome']='failed';r7['message']+='; actual missing-endpoint handling failed.'
        a=s.audit;ledger=json.dumps(a,ensure_ascii=False);readok=0
        for code,(n,nn) in counts.items():
            for row in a.get('reads',[]):
                if code in str(row) and near(field(row,'read_rows','rows'),n) and near(field(row,'non_null','non_null_rows'),nn) and near(field(row,'selected_rows'),384):readok+=1;break
        files=a.get('files',[]);fileok=0
        for row in files if isinstance(files,list) else []:
            if not isinstance(row,dict):continue
            name=field(row,'filename','path','file');p=s.out/str(name)
            if p.is_file() and field(row,'sha256')==digest(p) and near(field(row,'bytes','size'),p.stat().st_size):fileok+=1
        inv=a.get('invariants',{});invok=near(inv.get('panel_rows'),1536) and near(inv.get('unique_panel_keys'),1536) and near(inv.get('requested_country_years'),384)
        executeok=bool(a.get('started_at_utc') and a.get('finished_at_utc') and type(a.get('duration_sec')) in (float,int) and a.get('duration_sec')>0 and a.get('export',{}).get('exit_code')==0)
        add(20,readok+int(fileok>=5)+int(invok)+int(executeok),7,f'Actual raw row/non-null/selection counts={readok}/4; byte/hash-verified output manifest entries={fileok}; requested/join invariants={invok}; timed execution and DOCX conversion record={executeok}; candidate diagnostics={s.problems[:5]}')
    except Exception as exc:
        errors.append({'error':'Verifier setup/checker exception: '+repr(exc),'traceback':traceback.format_exc()[-6000:]})
    # Incomplete evaluation retains infrastructure errors; never masquerade as candidate zero.
    if not errors:
        present={c['id'] for c in checks}
        for i in range(1,21):
            if f'C01-R{i:02d}' not in present:raise RuntimeError('Internal missing rubric check '+str(i))
        checks.sort(key=lambda c:(not c['id'].startswith('C01-R'),c['id']))
    return {'checks':checks,'errors':errors}
