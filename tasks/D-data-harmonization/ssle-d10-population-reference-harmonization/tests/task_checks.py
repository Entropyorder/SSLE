"""Independent source oracle and twenty public weighted research checks."""
import csv, hashlib, itertools, json, math, os, re, shutil, subprocess, tempfile, traceback, zipfile
from pathlib import Path
from collections import Counter
from xml.etree import ElementTree as ET
import openpyxl
import fitz
from docx.opc.exceptions import PackageNotFoundError
from lxml.etree import XMLSyntaxError
from docx import Document
from verifier_runtime import run_candidate, CandidateFailure

M={'DE':'DEU','FR':'FRA','IT':'ITA','ES':'ESP','PL':'POL','NL':'NLD'}
Y=range(2015,2024)
W=[8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3]
INPUT=Path('/tests/inputs/material')
EU='full_eu_demo_pjan.json';WB='wb_SP.POP.TOTL.json'
REQUIRED=['ReadMe','Eurostat','WorldBank','PairedComparison','DefinitionEvidence','Exceptions','Sources']

def norm(s):return re.sub(r'[^a-z0-9\u4e00-\u9fff%+]+','',str(s).lower())
def text(rows):return '\n'.join(' | '.join(str(v) for v in r.values() if v is not None) for r in rows)
def has(s,*patterns):return any(re.search(p,str(s),re.I) for p in patterns)
def close(a,b,tol=1e-6):
    if a in (None,''):return b is None
    if isinstance(a,bool):return False
    try:return math.isfinite(float(a)) and b is not None and abs(float(a)-b)<=tol
    except (ValueError,TypeError):return False

def oracle():
    e=json.loads((INPUT/'originals'/EU).read_text()); wb=json.loads((INPUT/'originals'/WB).read_text());countries=json.loads((INPUT/'originals'/'wb_countries.json').read_text())[1]
    names=e['id'];codes=[]
    for d in names:
        cat=e['dimension'][d]['category']['index']
        codes.append({v:k for k,v in cat.items()} if isinstance(cat,dict) else dict(enumerate(cat)))
    raw={}; val=e['value'];flag=e.get('status',{})
    for idx in range(math.prod(e['size'])):
        remainder=idx; coordinates={}
        for dim,n,cd in reversed(list(zip(names,e['size'],codes))):
            remainder,pos=divmod(remainder,n);coordinates[dim]=cd[pos]
        v=val.get(str(idx)) if isinstance(val,dict) else val[idx]
        f=flag.get(str(idx),'') if isinstance(flag,dict) else (flag[idx] or '')
        key=(coordinates['geo'],int(coordinates['time']),coordinates['sex'],coordinates['age'])
        assert key not in raw
        raw[key]={'value':v,'status':f,'index':idx}
    assert len(raw)==16686 and all(k[0] in M and k[1] in Y for k in raw)
    wm={}
    for i,r in enumerate(wb[1]):
        if r['countryiso3code'] in M.values() and int(r['date']) in Y:
            key=(r['countryiso3code'],int(r['date']));assert key not in wm;wm[key]=(i,r)
    assert len(wm)==54
    assert all(any(c['iso2Code']==g and c['id']==iso for c in countries) for g,iso in M.items())
    groups={'0-14':['Y_LT1']+['Y'+str(n) for n in range(1,15)],'15-64':['Y'+str(n) for n in range(15,65)],'65+':['Y'+str(n) for n in range(65,100)]+['Y_OPEN']}
    summary={};sex={};pairs={}
    for g,y,s in itertools.product(M,Y,['T','M','F']):
        result={}
        for b,ages in groups.items():
            vv=[raw[g,y,s,a]['value'] for a in ages];result[b]=sum(vv) if all(v is not None for v in vv) else None
        vs=list(result.values());result['known_total']=sum(vs) if None not in vs else None
        total=raw[g,y,s,'TOTAL']['value'];u=raw[g,y,s,'UNK']['value'];result['total']=total;result['unknown']=u
        result['residual']=total-result['known_total'] if None not in (total,result['known_total']) else None
        result['closure_minus_unknown']=result['residual']-u if None not in (result['residual'],u) else None
        summary[g,y,s]=result
    for g,y,a in itertools.product(M,Y,[cd for cd in codes[names.index('age')].values()]):
        vv=[raw[g,y,s,a]['value'] for s in ('M','F','T')];sex[g,y,a]=sum(vv[:2])-vv[2] if None not in vv else None
    for g,y in itertools.product(M,Y):
        idx,w=wm[M[g],y];et=raw[g,y,'T','TOTAL'];ev=et['value'];wv=w['value'];diff=ev-wv if None not in (ev,wv) else None
        pairs[g,y]={'eurostat_total':ev,'wdi_total':wv,'difference':diff,'percent':100*diff/wv if diff is not None and wv not in (None,0) else None,'ei':et['index'],'wi':idx,'es':et['status'],'ws':w.get('obs_status','')}
    manifest=json.loads((INPUT/'source_manifest.json').read_text())
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (INPUT/'originals').iterdir()}
    assert all(hashes[m['filename']]==m['sha256'] for m in manifest['files'])
    return {'raw':raw,'summary':summary,'sex':sex,'pairs':pairs,'wm':wm,'hashes':hashes,'groups':groups,'wb_count':len(wb[1])}

ALIASES={
'geo':['geo','countrycode','country','eu2','iso2','国家','国家代码','国家code'],
'iso3':['iso3','countryiso3code','iso3code','wbcode','wdi_code'],
'year':['year','time','referenceyear','年度','年份','原参考期'],
'sex':['sex','gender','性别'], 'age':['age','agecode','年龄'],
'eurostat_total':['eurostattotal','eupopulation','eurostat','eutotal','人口eurostat','eupop','欧盟人口'],
'wdi_total':['wditotal','wditotalpopulation','worldbank','wdipopulation','wbtotal','wdi','wbpopulation'],
'difference':['difference','diff','absolutedifference','differencepersons','euminuswdi','gap','差额','绝对差','绝对人数差'],
'percent':['percent','pct','percentdifference','percentgap','differencepct','百分比差','差额百分比'],
'value':['value','population','rawvalue','数值','原值'],
'raw_value':['rawvalue','originalvalue','原值'],
'record_key':['recordkey','sourcekey','originalkey','原记录主键'],
'locator':['locator','sourcelocator','recordlocator','原件定位'],
'file':['file','sourcefile','filename','源文件'],
'eurostat_status':['eurostatstatus','eustatus','eststatus','欧盟状态'],
'wb_status':['wbstatus','wdistatus','obsstatus','wdi状态'],
'status':['status','flag','质量状态','状态码'],
'0-14':['014','age014','population014','pop014','人口014'],
'15-64':['1564','age1564','population1564','pop1564','人口1564'],
'65+':['65+','age65+','age65plus','population65plus','pop65plus','65plus'],
'known_total':['knowntotal','ageaggregatetotal','reconstructedtotal','sumknown','knownagesum','年龄聚合'],
'unknown':['unknown','unk','unknownage','未知年龄'],
'residual':['residual','unkresidual','unknownresidual','totalminusknown','未知残余'],
'closure_minus_unknown':['closureminusunknown','ageminusunknown','closureerror'],
'total':['total','publishedtotal','sourcetotal','原total'],
'mf_minus_t':['mfminust','sexresidual','maleplusfemaleminustotal','sexgap'],
}
def get(row,key):
    nd={norm(k):v for k,v in row.items()}
    for a in [key]+ALIASES.get(key,[]):
        if norm(a) in nd:return nd[norm(a)]
    return None

def geo(row):
    g=get(row,'geo');i=get(row,'iso3')
    if g in M:return g
    for k,v in M.items():
        if g==v or i==v:return k
    labels={'Germany':'DE','France':'FR','Italy':'IT','Spain':'ES','Poland':'PL','Netherlands':'NL','德国':'DE','法国':'FR','意大利':'IT','西班牙':'ES','波兰':'PL','荷兰':'NL'}
    return labels.get(str(g))
def rowkey(row,extra=()):
    try:
        g=geo(row);y=int(get(row,'year'))
        if g not in M or y not in Y:return None
        return (g,y)+tuple(str(get(row,k)) for k in extra)
    except (ValueError,TypeError):return None

def keyed(rows,extra=()):
    out={};duplicates=set()
    for r in rows:
        k=rowkey(r,extra)
        if k is not None:
            if k in out:duplicates.add(k)
            out[k]=r
    for k in duplicates:out.pop(k,None)
    return out

def table_rows(ws):
    rows=list(ws.iter_rows(values_only=True)); header=None;start=0
    for i,r in enumerate(rows[:20]):
        if sum(v is not None for v in r)>=2:header=[str(v) if v is not None else 'column_'+str(j) for j,v in enumerate(r)];start=i+1;break
    return [dict(zip(header,r)) for r in rows[start:] if any(v is not None for v in r)] if header else []

class Artifacts:
    def __init__(self,out):
        self.out=Path(out);self.issues=[];self.wb=None;self.formulas=None;self.rows={};self.doc=None;self.doc_text='';self.tables=[];self.pdf=None;self.pdf_text='';self.clean=[];self.audit={}
        self.delivered_hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in self.out.iterdir() if p.is_file()} if self.out.is_dir() else {}
        p=self.out/'population_source_bridge.xlsx'
        if p.exists():
            try:
                self.wb=openpyxl.load_workbook(p,data_only=True);self.formulas=openpyxl.load_workbook(p,data_only=False)
                self.rows={s:table_rows(self.wb[s]) for s in self.wb.sheetnames}
            except (OSError,ValueError,KeyError,zipfile.BadZipFile,ET.ParseError) as exc:self.issues.append('XLSX parse: '+str(exc))
        p=self.out/'research_note.docx'
        if p.exists():
            try:
                self.doc=Document(p);self.tables=[[[c.text for c in r.cells] for r in t.rows] for t in self.doc.tables]
                self.doc_text='\n'.join([p.text for p in self.doc.paragraphs]+[' | '.join(r) for t in self.tables for r in t])
            except (OSError,ValueError,KeyError,zipfile.BadZipFile,ET.ParseError,PackageNotFoundError,XMLSyntaxError) as exc:self.issues.append('DOCX parse: '+str(exc))
        p=self.out/'research_note.pdf'
        if p.exists():
            try:self.pdf=fitz.open(p);self.pdf_text='\n'.join(page.get_text() for page in self.pdf)
            except (OSError,ValueError,RuntimeError) as exc:self.issues.append('PDF parse: '+str(exc))
        try:
            if (self.out/'clean_data.csv').exists():
                with (self.out/'clean_data.csv').open(newline='',encoding='utf-8-sig') as f:self.clean=list(csv.DictReader(f))
            elif (self.out/'clean_data.parquet').exists():
                import pandas as pd
                self.clean=pd.read_parquet(self.out/'clean_data.parquet').replace({float('nan'):None}).to_dict('records')
        except (OSError,ValueError,UnicodeError,csv.Error) as exc:self.issues.append('clean data parse: '+str(exc))
        try:
            self.audit=json.loads((self.out/'audit.json').read_text())
            if not isinstance(self.audit,dict):self.audit={};self.issues.append('audit must be an object')
        except (OSError,ValueError,UnicodeError) as exc:self.issues.append('audit parse: '+str(exc))
        # Malformed candidate audit fields are failures, not verifier exceptions.
        for field in ['aggregation','join','read_counts','execution']:
            if not isinstance(self.audit.get(field,{}),dict):
                self.audit[field]={};self.issues.append('audit '+field+' must be an object')
        if not isinstance(self.audit.get('execution',{}).get('pdf_conversion',{}),dict):
            self.audit['execution']['pdf_conversion']={};self.issues.append('audit PDF conversion must be an object')
        if not isinstance(self.audit.get('files',[]),list):
            self.audit['files']=[];self.issues.append('audit files must be a list')
        self.alltext='\n'.join(text(r) for r in self.rows.values())+'\n'+self.doc_text
        self.pairs=keyed(self.rows.get('PairedComparison',[]))
        self.summ=keyed(self.rows.get('Eurostat',[]),('sex',))
        self.sex=keyed(self.rows.get('SexCheck',[]),('age',))


def ratio(count,total):return count/total if total else 0

def numeric_pairs(a,o,columns):
    good=0
    for k,p in o['pairs'].items():
        row=a.pairs.get(k,{})
        if all(close(get(row,c),p[c],1e-6 if c=='percent' else 0) for c in columns):good+=1
    return good,54

def raw_coverage(a,o):
    rows=a.clean; eu=[];wr=[]
    for r in rows:
        f=str(get(r,'file') or '')
        if f==EU or has(str(r.get('source','')),'eurostat'):eu.append(r)
        elif f==WB or has(str(r.get('source','')),'worldbank','wdi'):wr.append(r)
    er=keyed(eu,('sex','age'));w=keyed(wr)
    valid=0
    for k,expected in o['raw'].items():
        r=er.get(k,{})
        v=get(r,'raw_value')
        if close(v,expected['value'],0) and close(get(r,'value'),expected['value'],0) and str(expected['index']) in str(get(r,'locator')) and get(r,'record_key') and (get(r,'status') or '')==expected['status'] and get(r,'file')==EU:valid+=1
    vw=0
    for (g,y),p in o['pairs'].items():
        r=w.get((g,y),{})
        if close(get(r,'raw_value'),p['wdi_total'],0) and close(get(r,'value'),p['wdi_total'],0) and str(p['wi']) in str(get(r,'locator')) and get(r,'record_key') and get(r,'file')==WB:vw+=1
    return valid,vw,len(er),len(w)

def workbook_chart(a,o):
    if not a.wb:return False,'no workbook'
    try:
        with zipfile.ZipFile(a.out/'population_source_bridge.xlsx') as z:
            charts=[n for n in z.namelist() if re.match(r'xl/charts/chart\d+.xml$',n)]
            if not charts:return False,'no native chart'
            ns={'c':'http://schemas.openxmlformats.org/drawingml/2006/chart'}
            full=[];labels=[];haszero=False
            for n in charts:
                node=ET.fromstring(z.read(n));labels.extend(node.itertext())
                haszero=haszero or any(t.tag.endswith('crosses') and t.get('val')=='autoZero' for t in node.iter()) or any(t.tag.endswith('crossesAt') and t.get('val')=='0' for t in node.iter())
                for s in node.findall('.//c:ser',ns):
                    cache=s.find('c:val/c:numRef/c:numCache',ns)
                    if cache is not None:
                        vals=[float(v.text) for v in cache.findall('c:pt/c:v',ns)];full.append(vals)
                    else:
                        f=s.find('c:val/c:numRef/c:f',ns)
                        if f is not None:
                            m=re.match(r"'?([^']+?)'?!\$?([A-Z]+)\$?(\d+):\$?([A-Z]+)\$?(\d+)",f.text or '')
                            if m and m.group(1) in a.wb:
                                full.append([float(c.value) for row in a.wb[m.group(1)][f'{m.group(2)}{m.group(3)}:{m.group(4)}{m.group(5)}'] for c in row])
            good=sum(any(len(v)==9 and all(close(x,o['pairs'][g,y]['difference'],0) for x,y in zip(v,Y)) for v in full) for g in M)
            label=' '.join(labels)+' '+a.alltext
            return good==6 and has(label,'1 january','1月1','年初') and has(label,'midyear','年中') and has(label,'person','人数'),f'chart series matching six signed nine-year trajectories: {good}/6; zero crossing explicit={haszero}; chart XML={charts}'
    except (ValueError,KeyError,zipfile.BadZipFile,ET.ParseError) as exc:return False,'chart parse failure '+str(exc)


def pdf_consistency(a):
    if not a.pdf or not a.doc:return False,'missing/malformed DOCX or PDF'
    dt=norm(a.doc_text);pt=norm(a.pdf_text)
    # A search-print version must preserve the words and all result-table numbers, not exact pagination.
    paras=[norm(p.text) for p in a.doc.paragraphs if len(norm(p.text))>25]
    present=sum(p in pt for p in paras)
    cells=[norm(c) for table in a.tables for row in table for c in row if norm(c)]
    same=sum(c in pt for c in cells)
    clipped=[];visible=0
    for i,page in enumerate(a.pdf):
        pix=page.get_pixmap(matrix=fitz.Matrix(.35,.35),alpha=False);visible+=sum(x<245 for x in pix.samples)>50
        for block in page.get_text('dict')['blocks']:
            if block['type']==0:
                for line in block.get('lines',[]):
                    for span in line.get('spans',[]):
                        box=fitz.Rect(span['bbox'])
                        if span['text'].strip() and not (page.rect+(-1,-1,1,1)).contains(box):clipped.append((i+1,span['text'][:60]))
            elif block['type']==1:
                if not (page.rect+(-1,-1,1,1)).contains(fitz.Rect(block['bbox'])):clipped.append((i+1,'image'))
    good=len(pt)>1000 and present==len(paras) and same==len(cells) and not clipped and visible==len(a.pdf)
    return good,f'PDF {len(a.pdf)} pages; paragraphs {present}/{len(paras)}, table cells {same}/{len(cells)}; rendered nonblank {visible}/{len(a.pdf)}; clipped={clipped[:4]}'


def rebuild(a,o):
    script=Path('/app/submission/run.sh')
    if not script.is_file():return False,'missing /app/submission/run.sh',None
    # /tests is private. /app contains only public inputs, candidate code and scratch output.
    submission=Path('/app/submission')
    for p in [submission,*submission.rglob('*')]:
        if p.is_symlink():return False,'candidate source contains a symlink',None
        os.chown(p,65534,65534)
        p.chmod(0o755 if p.is_dir() or p.name.endswith('.sh') else 0o644)
    saved=Path(tempfile.mkdtemp(prefix='c12-original-',dir='/tmp'));saved.chmod(0o700)
    out=Path('/app/out')
    if out.exists():shutil.move(str(out),str(saved/'out'))
    out.mkdir(mode=0o777);out.chmod(0o777);os.chown(out,65534,65534)
    home=Path(tempfile.mkdtemp(prefix='c12-child-',dir='/tmp'));home.chmod(0o755);os.chown(home,65534,65534)
    env={'PATH':'/usr/bin:/bin','HOME':str(home),'TMPDIR':str(home),'XDG_CACHE_HOME':str(home/'cache'),'MPLCONFIGDIR':str(home/'mpl'),'LANG':'C.UTF-8','LC_ALL':'C.UTF-8','PYTHONPATH':'/opt/research-python:/opt/pdf-engine','PYTHONDONTWRITEBYTECODE':'1'}
    cmd=['/bin/bash',str(script)]
    try:
        result=run_candidate(cmd,timeout=180,cwd='/app/materials',env=env)
        msg=f'command={cmd}; exit={result.returncode}; stdout={result.stdout[-1600:]}; stderr={result.stderr[-1600:]}'
    except CandidateFailure as exc:return False,f'command={cmd}: {exc}',None
    b=Artifacts(out)
    good,total=numeric_pairs(b,o,['eurostat_total','wdi_total','difference','percent'])
    needed=['population_source_bridge.xlsx','research_note.docx','research_note.pdf','audit.json']
    created=all((out/n).is_file() for n in needed) and bool(b.clean)
    cv=raw_coverage(b,o)
    if b.pdf and a.pdf:consistent=norm(b.doc_text)==norm(a.doc_text) and norm(b.pdf_text)==norm(a.pdf_text)
    else:consistent=False
    return created and good==total and cv[:2]==(16686,54) and consistent,msg+f'; fresh rebuilt bridge {good}/{total}; raw {cv}; same DOCX/PDF content={consistent}',b


def evaluate(output_dir):
    checks=[];errors=[]
    try:
        o=oracle();a=Artifacts('/app/out')
        # Negative parser fixtures contain no observations and never enter scored data.
        negative=Path(tempfile.mkdtemp(prefix='c12-invalid-',dir='/tmp'))
        for name in ['population_source_bridge.xlsx','research_note.docx','research_note.pdf']:
            (negative/name).write_bytes(b'not a valid office document')
        (negative/'audit.json').write_text('{invalid')
        malformed=Artifacts(negative)
        malformed_rejected=malformed.wb is None and malformed.doc is None and malformed.pdf is None and len(malformed.issues)>=4
        dt=a.alltext;report=a.doc_text;defs=text(a.rows.get('DefinitionEvidence',[]));readme=text(a.rows.get('ReadMe',[]));pairs_text=text(a.rows.get('PairedComparison',[]))
        observations={}
        def award(n,score,message,evidence,category='normal'):
            weight=W[n-1];score=max(0,min(1,score));points=round(weight*score,8)
            checks.append({'id':f'C12-R{n:02d}','rubric_id':f'C12-R{n:02d}','max_points':weight,'points':points,'category':category,'outcome':'passed' if points==weight else 'failed','message':message,'evidence':[str(x) for x in evidence] or ['No candidate evidence found']})
        timing=has(dt,'1 january','1月1','年初') and has(dt,'midyear','mid-year','年中') and has(dt,'de facto','事实人口') and has(defs+report,'meta_SP.POP.TOTL.json')
        award(1,int(timing),'Different reference instants grounded in actual source metadata',[f'Global definition identity: {int(timing)}/1; DefinitionEvidence and report inspected; Eurostat label is Population on 1 January; WDI sourceNote says de facto residents and midyear estimates.'])
        good=0
        for k,expected in o['summary'].items():
            r=a.summ.get(k,{})
            if all(close(get(r,c),expected[c],0) for c in ['0-14','15-64','65+','known_total','unknown','residual']):good+=1
        # Raw coverage prevents summarizing only total sex or ignoring source ages.
        rawstats=raw_coverage(a,o)
        rule=has(dt,'Y_OPEN') and has(dt,'Y_LT1') and has(dt,'UNK') and has(dt,'exclude','排除')
        award(2,ratio(good,162)*int(rule)*int(rawstats[2]>=16686),'Disjoint age aggregation, all sexes, unknown retained',[f'Correct group/unknown/residual tuples {good}/162; source ages represented={rawstats[2]}/16686; disjoint/open-age exclusion rule disclosed={rule}; boundary Y14,Y15,Y64,Y65,Y_OPEN independently enumerated.'],'boundary')
        mapping=text(a.rows.get('EntityMap',[]))+readme+report+pairs_text
        mapok=all(any(g in ' '.join(str(v) for v in r.values()) and iso in ' '.join(str(v) for v in r.values()) for rows in a.rows.values() for r in rows) for g,iso in M.items()) and has(mapping,'wb_countries','iso2')
        award(3,int(mapok),'Global explicit country-code identity',[f'All six code pairs with wb_countries identity evidence {int(mapok)}/1: {M}'])
        n,d=numeric_pairs(a,o,['eurostat_total','wdi_total'])
        align=n==d and len(a.pairs)==54 and has(dt,'no.*shift','不.*平移','原参考','same.year','同年')
        award(4,int(align),'Unshifted full requested domain',[f'Global alignment {int(align)}/1; same-year raw value pairs {n}/{d}; unique requested keys={len(a.pairs)}/54; includes 2015 and 2023.'],'boundary')
        n,d=numeric_pairs(a,o,['difference','percent'])
        denom=has(pairs_text+readme,'100.*WDI','100.*wdi','分母.*WDI','WDI.*denominator') and has(dt,'Eurostat.*WDI','EU.*WDI') and has(dt,'persons','人数')
        award(5,int(n==d and denom),'Global signed persons and WDI percentage denominator',[f'Global units/direction/denominator {int(n==d and denom)}/1; numeric differences and percentages {n}/{d}; tolerance 1e-6 percentage points, exact persons.'])
        n,d=numeric_pairs(a,o,['eurostat_total','wdi_total','difference'])
        award(6,ratio(n,d),'Preserve both source totals and observed differences',[f'Unmodified source-value bridges {n}/{d}; all values compared to separate source oracle, including nonzero gaps.'])
        n=0
        for k,p in o['pairs'].items():
            r=a.pairs.get(k,{})
            # Require independently labeled columns even if flags are blank.
            nd={norm(c) for c in r}
            exist=any(norm(x) in nd for x in ALIASES['eurostat_status']) and any(norm(x) in nd for x in ALIASES['wb_status'])
            if exist and (get(r,'eurostat_status') or '')==p['es'] and (get(r,'wb_status') or '')==p['ws']:n+=1
        flag_note=has(dt,'blank.*not','no flag.*not','缺.*不等','不.*核实') and has(dt,'estimate','估计')
        award(7,ratio(n,54)*int(flag_note),'Independent source flags and missing-flag interpretation',[f'Correct separately labeled flags {n}/54; missing-flag and estimated-definition disclosure={flag_note}.'])
        pending=has(dt,'pending verification','待核') and has(dt,'territor','领土') and has(dt,'not established','not demonstrated','不足','未证','未证明')
        award(8,int(pending),'Conservative territorial/population comparability',[f'Global conservative comparability {int(pending)}/1; workbook/report explicitly inspected for pending territory and population-equivalence evidence.'])
        ageok=sum(all(close(get(a.summ.get(k,{}),c),p[c],0) for c in ['total','known_total','residual','unknown','closure_minus_unknown']) for k,p in o['summary'].items())
        sexok=sum(close(get(a.sex.get(k,{}),'mf_minus_t'),v,0) for k,v in o['sex'].items())
        award(9,(ratio(ageok,162)+ratio(sexok,len(o['sex'])))/2,'Independent age closure and sex closure, no correction',[f'Public two closure families equally weighted: age checks {ageok}/162; M+F−T checks {sexok}/{len(o["sex"])}; zeros derived from inputs, not assumed.'])
        chartok,chartmsg=workbook_chart(a,o)
        award(10,int(chartok),'Actual six-country signed difference trajectories',[f'Global chart integrity {int(chartok)}/1; '+chartmsg])
        causal=has(report,'hypothes','假说') and has(report,'not.*caus','not.*establish','cannot.*caus','未.*证','不能.*因') and has(report,'document','文档') and timing
        award(11,int(causal),'Evidence supports definitions, not quantified gap attribution',[f'Global attribution discipline {int(causal)}/1; report distinguishes documented timing from hypotheses and unestablished causal amounts.'])
        bound=0
        # Every reported numeric difference must be attached to an independently verifiable pair.
        for (g,y),p in o['pairs'].items():
            r=a.pairs.get((g,y),{});s=' '.join(str(v) for v in r.values())
            if EU in s and WB in s and str(p['ei']) in s and str(p['wi']) in s and close(get(r,'difference'),p['difference'],0):bound+=1
        reportlinks=EU in report and WB in report and has(report,'locator','定位','record key','记录') and all(str(y) in report for y in Y)
        reportbound=sum(str(p['difference']) in report and str(p['ei']) in report and str(p['wi']) in report for p in o['pairs'].values())
        award(12,ratio(min(bound,reportbound),54)*int(reportlinks),'Difference cases bound to both source records',[f'Paired case bindings {bound}/54; report numeric cases with both source locators {reportbound}/54; names both files and record keys={reportlinks}.'])
        present=sum(s in a.rows and len(a.rows[s])>0 for s in REQUIRED);usable=0
        if a.wb:
            usable=sum(bool(a.wb[s].freeze_panes) and bool(a.wb[s].auto_filter.ref) for s in REQUIRED if s in a.wb)
        invalid_rejected=Artifacts(Path('/nonexistent-c12-negative')).wb is None
        types=sum(isinstance(get(r,'year'),int) and not isinstance(get(r,'year'),bool) and isinstance(get(r,'eurostat_total'),(int,float)) for r in a.pairs.values())
        units=has(readme,'person','人数') and has(readme,'missing','缺失')
        award(13,(present/7+usable/7+int(types==54)+int(units))/4,'Native filled operational workbook with real types',[f'Four equally weighted public usability dimensions: sheets {present}/7; frozen/filter {usable}/7; scientific year/numeric types {types}/54; units/missing disclosure {int(units)}/1. Missing-file negative parser rejected={invalid_rejected}; issues={a.issues[:3]}.'],'invalid')
        bad=[];formula_count=0
        if a.formulas:
            for ws in a.formulas:
                for row in ws:
                    for c in row:
                        if c.data_type=='e' or (isinstance(c.value,str) and any(e in c.value for e in ['#REF!','#VALUE!','#DIV/0!'])):bad.append(c.coordinate)
                        if c.data_type=='f':
                            formula_count+=1
                            if '[' in c.value or a.wb[ws.title][c.coordinate].value is None:bad.append(c.coordinate)
        trace=has(readme,'RawEurostat','source.*cell','源单元格') and has(readme,'sum','求和') and has(readme,'residual','残余') and (formula_count>=54 or has(readme,'100.*WDI','100.*F','脚本公式'))
        nn,dd=numeric_pairs(a,o,['difference','percent'])
        award(14,int(bool(a.formulas) and not bad and trace and nn==dd),'Recalculable key computations and valid displayed values',[f'Global traceability {int(bool(a.formulas) and not bad and trace and nn==dd)}/1; formula cells {formula_count}; invalid/error/external formula cells={bad[:5]}; correct cached differences {nn}/{dd}.'])
        tables_good=0
        for table in a.tables:
            body=' '.join(' '.join(r) for r in table)
            if len(table)>2 and has(body,'person','人数'):
                matches=sum(str(p['difference']) in body for p in o['pairs'].values())
                if matches>=2:tables_good+=1
        reportcore=all(has(report,*pat) for pat in [('Research','研究'),('Source','来源'),('Cleaning','清洗'),('limit','限制'),('unknown','不明'),('hypothes','假说')])
        result_good=all(str(o['pairs'][g,2023]['difference']) in report for g in M)
        award(15,int(a.doc is not None and reportcore and tables_good>=2 and result_good),'Editable current research narrative and at least two actual result objects',[f'Global report coherence {int(a.doc is not None and reportcore and tables_good>=2 and result_good)}/1; independently checked numeric result tables={tables_good}; current six-country 2023 results={result_good}; research/source/rules/findings/limits topics={reportcore}.'])
        pdfok,pdfmsg=pdf_consistency(a)
        pdf_result=all(str(p['difference']) in a.pdf_text for (g,y),p in o['pairs'].items() if y==2023)
        award(16,int(pdfok and pdf_result),'Current Word searchable PDF, consistent tables and unclipped rendering',[f'Global document consistency {int(pdfok and pdf_result)}/1; '+pdfmsg+f'; 2023 result differences match oracle={pdf_result}.'])
        valid,vw,ne,nw=rawstats
        authentic=valid==16686 and vw==54 and ne==16686 and nw==54 and len(a.clean)==16740
        award(17,int(authentic),'All analysis observations retain real source values and keys',[f'Global authenticity {int(authentic)}/1; exact Eurostat value/status/location records {valid}/16686; WDI records {vw}/54; clean rows {len(a.clean)}/16740.'])
        src=text(a.rows.get('Sources',[]));audit_text=json.dumps(a.audit,ensure_ascii=False)
        hashok=all(h in src and n in src for n,h in o['hashes'].items())
        gaps=all(has(readme+audit_text,p) for p in ['obtained|取得','source_missing|源缺失','parse_failure|解析失败','incomparable|不可比']) and len(a.pairs)==54
        urls=src.count('https://')>=5
        award(18,int(hashok and gaps and urls),'Original hashes, five sources, complete domain and explicit gap classes',[f'Global source/domain integrity {int(hashok and gaps and urls)}/1; hash matches={sum(h in src for h in o["hashes"].values())}/5; four gap classes={gaps}; URLs={urls}.'])
        rebuilt,rebuildmsg,b=rebuild(a,o)
        award(19,int(rebuilt),'Demoted offline run.sh rebuild from empty output directory',[f'Global source-to-artifact closure {int(rebuilt)}/1; '+rebuildmsg])
        # Same real candidate invocation reaches both sequence endpoints and the top age.
        if b:
            endpoints=sum((g,y) in b.pairs and close(get(b.pairs[g,y],'difference'),o['pairs'][g,y]['difference'],0) for g,y in itertools.product(M,[2015,2023]))
            br=keyed([r for r in b.clean if get(r,'file')==EU],('sex','age'))
            openok=sum(close(get(br.get((g,y,s,'Y_OPEN'),{}),'value'),o['raw'][g,y,s,'Y_OPEN']['value'],0) for g,y,s in itertools.product(M,[2015,2023],['T','M','F']))
            checks.append({'id':'rebuild-boundary-diagnostic','category':'boundary','outcome':'passed' if endpoints==12 and openok==36 else 'failed','message':f'Actual run.sh output endpoints {endpoints}/12 and open-age sex cells {openok}/36','evidence':[rebuildmsg]})
        checks.append({'id':'absent-artifact-diagnostic','category':'invalid','outcome':'passed' if invalid_rejected else 'failed','message':'Missing workbook is rejected as candidate absence, not infrastructure error','evidence':['Loaded a nonexistent artifact directory and verified workbook parser yields no usable workbook.']})
        checks.append({'id':'malformed-artifact-diagnostic','category':'invalid','outcome':'passed' if malformed_rejected else 'failed','message':f'Malformed office/JSON formats rejected without infrastructure error={malformed_rejected}','evidence':malformed.issues})
        aj=a.audit;ag=aj.get('aggregation',{});jc=aj.get('join',{});rc=aj.get('read_counts',{})
        age_nz=sum(p['closure_minus_unknown']!=0 for p in o['summary'].values());sex_nz=sum(v!=0 for v in o['sex'].values())
        auditgood=rc.get('Eurostat')==16686 and rc.get('WorldBank')==o['wb_count'] and jc.get('matched')==54 and ag.get('age_checks')==162 and ag.get('sex_checks')==len(o['sex']) and ag.get('age_nonzero')==age_nz and ag.get('sex_nonzero')==sex_nz
        filetotal=len(aj.get('files',[]));filegood=sum(isinstance(f,dict) and a.delivered_hashes.get(f.get('name'))==f.get('sha256') and bool(f.get('sha256')) for f in aj.get('files',[]))
        executed=bool(aj.get('started_utc')) and bool(aj.get('finished_utc')) and isinstance(aj.get('elapsed_seconds'),(int,float)) and aj.get('elapsed_seconds',-1)>=0 and bool(aj.get('execution',{}).get('pdf_conversion',{}).get('command')) and aj.get('execution',{}).get('pdf_conversion',{}).get('returncode')==0
        inventory=all(n in audit_text for n in ['population_source_bridge.xlsx','research_note.docx','research_note.pdf','clean_data'])
        inventory=inventory and filetotal>=4 and filegood==filetotal
        award(20,int(auditgood and executed and inventory),'Actual read/filter/join/aggregation execution audit',[f'Global audit integrity {int(auditgood and executed and inventory)}/1; source counts/54 joins/162 age and {len(o["sex"])} sex checks against oracle={auditgood}; timestamps/PDF command execution={executed}; output inventory={inventory}; hashes of original transferred files {filegood}/{filetotal}.'])
    except Exception as exc:
        errors.append({'error':'Verifier defect: '+str(exc),'traceback':traceback.format_exc()})
    return {'checks':checks,'errors':errors}
