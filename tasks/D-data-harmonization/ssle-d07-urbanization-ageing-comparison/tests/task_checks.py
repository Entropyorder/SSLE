"""C08 independent public-rubric evaluator. Candidate code runs only in subprocesses."""
import collections, csv, hashlib, json, math, os, re, shutil, subprocess, tempfile, traceback, zipfile
from pathlib import Path
from datetime import datetime
import openpyxl
import pandas as pd
from docx import Document
from lxml import etree
import fitz
from verifier_runtime import run_candidate, CandidateFailure

INPUT = Path('/tests/inputs/material')
COUNTRIES = ('BGD','BRA','COL','EGY','ETH','IND','IDN','KEN','MEX','NPL','NGA','PAK','PER','PHL','ZAF','VNM')
IND = ('SP.POP.TOTL','SP.URB.TOTL.IN.ZS','SP.POP.0014.TO.ZS','SP.POP.65UP.TO.ZS')
MET = ('urban_pct','young_pct','old_pct','working_pct')
WEIGHTS = (8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3)
SHEETS = ('ReadMe','Panel','DerivedCounts','CountryMeans','PopulationWeighted','DefinitionLimits','Sources')

def load(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def norm(s):return re.sub(r'[\s_\-()%./:]+','',str(s).lower())
def near(a,b,tol=2e-8):
    if b is None:return a is None or a=='' or (isinstance(a,float) and math.isnan(a))
    try:return not isinstance(a,bool) and math.isfinite(float(a)) and abs(float(a)-b)<=tol*max(1,abs(b))
    except (ValueError,TypeError):return False

def number(v):
    try:return float(v) if v not in (None,'') else None
    except (ValueError,TypeError):return None

def metric(v):
    n=norm(v)
    if str(v) in IND:return ('population',)+MET[:3] if False else dict(zip(IND,('population','urban_pct','young_pct','old_pct')))[str(v)]
    if any(x in n for x in ['working','1564','15—64','15–64','劳动年龄','剩余']):return 'working_pct'
    if any(x in n for x in ['young','0014','014','0—14','0–14','少儿']):return 'young_pct'
    if any(x in n for x in ['old','65up','65+','65岁','老龄']):return 'old_pct'
    if any(x in n for x in ['urban','城市','城镇']):return 'urban_pct'
    if any(x in n for x in ['population','poptotl','人口总','总人口']):return 'population'
    return str(v)

ALIASES={
 'iso3':['iso3','countryiso3code','iso3code','country_code','国家代码','实体代码','code'],
 'country':['country','country_name','国家','国家名称','name'],
 'year':['year','date','年份','年'],
 'indicator':['indicator','indicator_code','原指标代码','指标代码','code_indicator'],
 'metric':['metric','measure','variable','指标','指标名称'],
 'raw_value':['raw_value','original_value','原值','value_raw'],
 'clean_value':['clean_value','normalized_value','value','cleaned_value','清洗值','规范值'],
 'mean_pct':['mean_pct','mean','country_mean','equal_mean','等权平均','mean_value'],
 'weighted_pct':['weighted_pct','weighted_mean','weighted','population_weighted','加权平均','weighted_value'],
 'valid_n':['valid_n','n','n_valid','有效n','n_countries'],
 'included_iso3':['included_iso3','support','countries','valid_countries','共同有效集合','input_countries'],
 'denominator_population':['denominator_population','denominator','weight_sum','sum_population','人口分母'],
 'numerator':['numerator','weighted_sum','分子'],
 'status':['status','quality_status','missing_status','状态','质量状态'],
 'source_file':['source_file','filename','源文件','file'],
 'record_index_zero_based':['record_index_zero_based','record_index','source_index','record_locator','源记录定位'],
 'unit':['unit','units','单位'],
 'population':['population','population_total','pop','人口总量','SP.POP.TOTL'],
 'urban_pct':['urban_pct','urban_share','urban_percent','城市人口比例','SP.URB.TOTL.IN.ZS'],
 'young_pct':['young_pct','age_0_14_pct','young_share','share_0_14','SP.POP.0014.TO.ZS'],
 'old_pct':['old_pct','age_65_plus_pct','old_share','share_65plus','SP.POP.65UP.TO.ZS'],
 'working_pct':['working_pct','working_age_pct','age_15_64_pct','residual_pct','share_15_64'],
 'urban_count':['urban_count','urban_population','urban_persons'],
 'young_count':['young_count','population_0_14','young_persons'],
 'old_count':['old_count','population_65_plus','old_persons'],
 'working_count':['working_count','population_15_64','working_persons'],
 'dependency_per_100':['dependency_per_100','dependency_ratio','age_dependency_ratio','抚养比'],
}
LOOKUP={norm(a):k for k,vs in ALIASES.items() for a in vs}

def keyname(k):return LOOKUP.get(norm(k),str(k))

def records(ws):
    if ws is None:return []
    rows=list(ws.iter_rows(values_only=True));best=None
    for idx,row in enumerate(rows[:15]):
        score=sum(norm(v) in LOOKUP for v in row if v is not None)
        if best is None or score>best[0]:best=(score,idx,row)
    if not best or best[0]<1:return []
    keys=[keyname(v) if v is not None else '_'+str(i) for i,v in enumerate(best[2])]
    return [{k:v for k,v in zip(keys,row)} for row in rows[best[1]+1:] if any(v is not None for v in row)]

def canonical_country(v,names):
    if v is None:return ''
    s=str(v)
    if s in COUNTRIES:return s
    return names.get(norm(s),s)

def keyed(rows,names,summary=False):
    result={};duplicates=[]
    for r in rows:
        try:y=int(r.get('year'))
        except (ValueError,TypeError):continue
        if summary:
            m=metric(r.get('metric',r.get('indicator','')))
            if m in MET:
                k=(y,m)
                if k in result:duplicates.append(k)
                result[k]=r
            else:
                for m in MET:
                    if m in r:result[y,m]={**r,'mean_pct':r[m],'weighted_pct':r[m]}
        else:
            c=canonical_country(r.get('iso3',r.get('country')),names)
            k=(c,y)
            if k in result:duplicates.append(k)
            result[k]=r
    return result,duplicates

class Oracle:
    def __init__(self,root):
        self.root=Path(root);self.raw={};self.loc={};self.counts={};self.names={};self.country_names={}
        codes=load(self.root/'originals/wb_countries.json')[1]
        for r in codes:
            self.names[norm(r['name'])]=r['id'];self.country_names[r['id']]=r['name']
        for c in COUNTRIES:
            hits=[r for r in codes if r['id']==c]
            assert len(hits)==1 and hits[0]['region']['id']!='NA', 'Oracle country domain not established'
        for i in IND:
            data=load(self.root/('originals/wb_'+i+'.json'))[1];self.counts[i]=len(data)
            assert len(data)>6000
            seen=set()
            for pos,r in enumerate(data):
                assert r['indicator']['id']==i
                c=r['countryiso3code'];y=int(r['date']);k=(c,y,i)
                if c in COUNTRIES and 2000<=y<=2023:
                    assert k not in seen,'Public duplicate record';seen.add(k)
                    self.raw[k]=r['value'];self.loc[k]=pos
        self.domain={(c,y) for c in COUNTRIES for y in range(2000,2024)}
        self.expected={}
        for c,y in sorted(self.domain):
            vals=[]
            for j,i in enumerate(IND):
                v=self.raw.get((c,y,i));ok=type(v) in (int,float) and math.isfinite(v) and (v>0 if j==0 else 0<=v<=100)
                vals.append(v if ok else None)
            p,u,a,b=vals
            w=100-a-b if a is not None and b is not None and a+b<=100 else None
            d=dict(zip(('population',)+MET,(p,u,a,b,w)))
            for m in MET:d[m.replace('_pct','_count')]=p*d[m]/100 if p is not None and d[m] is not None else None
            d['dependency_per_100']=100*(a+b)/w if w is not None and w>0 else None
            self.expected[c,y]=d
        self.means={};self.weighted={}
        for y in range(2000,2024):
            for m in MET:
                eq=[(c,self.expected[c,y][m]) for c in COUNTRIES if self.expected[c,y][m] is not None]
                sup=[(c,v,self.expected[c,y]['population']) for c,v in eq if self.expected[c,y]['population'] is not None]
                den=math.fsum(p for c,v,p in sup);num=math.fsum(v*p for c,v,p in sup)
                self.means[y,m]={'value':math.fsum(v for c,v in eq)/len(eq) if eq else None,'n':len(eq),'support':{c for c,v in eq}}
                self.weighted[y,m]={'value':num/den if den else None,'n':len(sup),'support':{c for c,v,p in sup},'den':den,'num':num}

class Artifacts:
    def __init__(self,root):
        self.root=Path(root);self.wb=None;self.formulas=None;self.doc=None;self.pdf=None;self.problems=[]
        self.audit={};self.sheets={};self.clean=[]
        def parse(name,callback):
            p=self.root/name
            if not p.is_file():self.problems.append(name+': missing');return None
            try:return callback(p)
            except (OSError,ValueError,KeyError,zipfile.BadZipFile,etree.XMLSyntaxError,fitz.FileDataError,TypeError) as e:
                self.problems.append(name+': '+str(e));return None
        self.wb=parse('population_structure.xlsx',lambda p:openpyxl.load_workbook(p,data_only=True))
        self.formulas=parse('population_structure.xlsx',lambda p:openpyxl.load_workbook(p,data_only=False))
        if self.wb:
            self.sheets={s:records(self.wb[s]) if s in self.wb else [] for s in SHEETS}
        self.doc=parse('research_note.docx',Document)
        self.pdf=parse('research_note.pdf',fitz.open)
        self.audit=parse('audit.json',load) or {}
        if not isinstance(self.audit,dict):self.audit={};self.problems.append('audit.json: not an object')
        if (self.root/'clean_data.csv').is_file():
            data=parse('clean_data.csv',lambda p:list(csv.DictReader(p.open(newline=''))))
            self.clean=[{keyname(k):v for k,v in r.items()} for r in data or []]
        elif (self.root/'clean_data.parquet').is_file():
            data=parse('clean_data.parquet',lambda p:pd.read_parquet(p).to_dict('records'))
            self.clean=[{keyname(k):v for k,v in r.items()} for r in data or []]
        else:self.problems.append('clean_data.csv/parquet: missing')
        self.text='';self.wbtext='';self.doctext='';self.pdftext=''
        if self.wb:self.wbtext='\n'.join(str(c.value) for s in self.wb for row in s for c in row if c.value is not None)
        if self.doc:
            self.doctext='\n'.join([p.text for p in self.doc.paragraphs]+[c.text for t in self.doc.tables for r in t.rows for c in r.cells])
        if self.pdf:self.pdftext='\n'.join(p.get_text() for p in self.pdf)
        self.text=(self.wbtext+'\n'+self.doctext).lower()

def has(text,*groups):
    s=text.lower();return all(any(term.lower() in s for term in alternatives) for alternatives in groups)

def support(value):
    if isinstance(value,(list,tuple)):return set(value)
    return set(re.findall(r'\b[A-Z]{3}\b',str(value)))

def fractions(rows,expect,fields):
    good=0;total=0;bad=[]
    for k,e in expect.items():
        r=rows.get(k,{})
        for f in fields:
            total+=1
            if near(r.get(f),e[f]):good+=1
            elif len(bad)<5:bad.append(str(k)+' '+f+': '+str(r.get(f))+' expected '+str(e[f]))
    return good,total,bad

def panel_check(rows,oracle,provenance=False):
    mapped={};dups=0
    for r in rows:
        try:k=(canonical_country(r.get('iso3',r.get('country')),oracle.names),int(r.get('year')),str(r.get('indicator')))
        except (TypeError,ValueError):continue
        if k in mapped:dups+=1
        mapped[k]=r
    expected={(c,y,i) for c,y in oracle.domain for i in IND};good=0;bad=[]
    for k in sorted(expected):
        r=mapped.get(k,{});v=oracle.raw.get(k)
        ok=near(r.get('raw_value'),v) and near(r.get('clean_value'),v)
        if provenance:
            fname='wb_'+k[2]+'.json'
            ok=ok and fname in str(r.get('source_file','')) and r.get('status') not in (None,'') and r.get('unit') not in (None,'')
            loc=r.get('record_index_zero_based')
            if loc is not None and loc!='':ok=ok and near(loc,oracle.loc[k])
            else:ok=ok and bool(any('key' in str(a).lower() and b for a,b in r.items()))
        if ok:good+=1
        elif len(bad)<3:bad.append(str(k)+' '+str(r))
    return good,len(expected),bad, set(mapped)==expected and not dups

def compare_summary(rows,expected,valuekey):
    good=0;bad=[]
    for k,e in expected.items():
        r=rows.get(k,{})
        ok=near(r.get(valuekey,r.get('clean_value')),e['value']) and near(r.get('valid_n'),e['n'])
        if ok:good+=1
        elif len(bad)<4:bad.append(str(k)+' '+str(r)+' expected '+str(e['value']))
    return good,len(expected),bad

class Scores:
    def __init__(self):self.checks=[];self.errors=[]
    def add(self,n,good,total,message,observations,global_ok=True,category='normal'):
        weight=WEIGHTS[n-1];ratio=good/total if total else 0;points=weight*ratio if global_ok else 0
        points=min(weight,max(0,points));id='C08-R%02d'%n
        self.checks.append({'id':id,'rubric_id':id,'max_points':weight,'points':points,'category':category,'outcome':'passed' if points==weight else 'failed','message':message,'evidence':[f'Public aggregation: {good}/{total} eligible objects; '+('global closure satisfied' if global_ok else 'global closure FAILED')]+[str(x) for x in observations]})


def inspect_report_tables(a,oracle):
    observations=[];matched=0;total=0
    if not a.doc:return 0,1,['DOCX absent'],False
    # Associate each table with preceding text to establish the estimand independently.
    tables=iter(a.doc.tables);method=None
    for el in a.doc.element.body:
        tag=etree.QName(el).localname
        if tag=='p':
            text=''.join(el.itertext()).lower()
            if has(text,['weighted','加权']):method='weighted'
            elif has(text,['equal','countrymeans','等权']):method='equal'
        elif tag=='tbl':
            t=next(tables);rs=[[c.text.strip() for c in row.cells] for row in t.rows]
            if not rs:continue
            headers=[metric(x) for x in rs[0]]
            for row in rs[1:]:
                yr=next((int(x) for x in row if re.fullmatch(r'20(?:0[0-9]|1[0-9]|2[0-3])',x)),None)
                if yr is None:continue
                for m,val in zip(headers,row):
                    if m not in MET:continue
                    total+=1
                    v=number(val.replace(',','').rstrip('%'));methods=[oracle.weighted] if method=='weighted' else [oracle.means] if method=='equal' else [oracle.means,oracle.weighted]
                    ok=any(near(v,d[yr,m]['value'],1e-6) for d in methods)
                    matched+=ok
                    observations.append(f'DOCX table {method} {yr} {m}: {val}, correct={ok}')
    # At least two genuine populated result tables; method presence established in text.
    closed=total>=4 and len(a.doc.tables)>=2 and has(a.doctext,['weighted','加权'],['equal','等权'])
    return matched,total or 1,observations[:20],closed


def prepare_run():
    dest=Path('/app/submission')
    if not (dest/'run.sh').is_file():raise CandidateFailure('/app/submission/run.sh absent')
    for p in [dest,*dest.rglob('*')]:
        if p.is_symlink():raise CandidateFailure('Submission symlink not accepted for rebuild: '+str(p))
        os.chown(p,65534,65534)
        if p.is_dir():p.chmod(0o755)
        else:p.chmod(p.stat().st_mode|0o444)
    out=Path('/app/out')
    if out.exists():shutil.rmtree(out)
    out.mkdir(mode=0o777);out.chmod(0o777);os.chown(out,65534,65534)
    home=Path(tempfile.mkdtemp(prefix='c08-home-'));home.chmod(0o700);os.chown(home,65534,65534)
    env=dict(os.environ,HOME=str(home),TMPDIR='/tmp',XDG_CACHE_HOME=str(home/'cache'))
    return env

def rebuild(root,scenario):
    # This mutates only a scratch copy of public inputs in the verifier container.
    materials=Path('/app/materials/material')
    if materials.exists():shutil.rmtree(materials)
    shutil.copytree(INPUT,materials)
    changes={}
    if scenario=='boundary':
        changes={('BGD',2023,IND[2]):0,('BGD',2023,IND[3]):100,('BRA',2000,IND[0]):None,('IND',2000,IND[2]):None}
    elif scenario=='invalid':
        changes={('BGD',2000,IND[2]):70,('BGD',2000,IND[3]):40,('BRA',2023,IND[1]):-1}
    for i in IND:
        path=materials/('originals/wb_'+i+'.json');data=load(path);count=0
        for r in data[1]:
            k=(r['countryiso3code'],int(r['date']),i)
            if k in changes:r['value']=changes[k];count+=1
        expected_count=sum(k[2]==i for k in changes)
        assert count==expected_count, f'Fixture did not reach records {scenario} {i}: {count}/{expected_count}'
        if count:path.write_text(json.dumps(data,separators=(',',':')))
    oracle=Oracle(materials)
    if scenario=='boundary':
        assert oracle.expected['BGD',2023]['working_pct']==0 and oracle.expected['BGD',2023]['dependency_per_100'] is None
        assert 'BRA' not in oracle.weighted[2000,'urban_pct']['support'] and 'BRA' in oracle.means[2000,'urban_pct']['support']
        assert oracle.expected['IND',2000]['working_pct'] is None
    if scenario=='invalid':assert oracle.expected['BGD',2000]['working_pct'] is None and oracle.expected['BRA',2023]['urban_pct'] is None
    # Update scratch manifest to describe actual scratch inputs, not original snapshot.
    manifest=load(materials/'source_manifest.json')
    for e in manifest['files']:
        e['sha256']=sha(materials/'originals'/e['filename']);e['bytes']=(materials/'originals'/e['filename']).stat().st_size
    (materials/'source_manifest.json').write_text(json.dumps(manifest))
    for p in [materials,*materials.rglob('*')]:p.chmod(0o755 if p.is_dir() else 0o444)
    cmd=['bash','/app/submission/run.sh']
    try:
        env=prepare_run()
        result=run_candidate(cmd,timeout=65,cwd='/app/materials',env=env)
        receipt=f'{scenario}: command={cmd}, exit={result.returncode}, stdout={result.stdout[-1500:]!r}, stderr={result.stderr[-1500:]!r}'
        retained=Path(tempfile.mkdtemp(prefix='c08-'+scenario+'-',dir='/tests'))
        if Path('/app/out').is_dir():shutil.copytree('/app/out',retained/'out')
        else:(retained/'out').mkdir()
        return Artifacts(retained/'out'),oracle,receipt
    except CandidateFailure as exc:return None,oracle,f'{scenario}: command={cmd}; {exc}'


def evaluate(output_dir):
    s=Scores()
    try:
        oracle=Oracle(INPUT)
        # Preserve delivered files privately before any rebuild clears /app/out.
        delivered=Path('/app/out');snapshot=Path(tempfile.mkdtemp(prefix='c08-delivered-',dir='/tests'))
        if delivered.is_dir():shutil.copytree(delivered,snapshot/'out')
        else:(snapshot/'out').mkdir()
        snapshot.chmod(0o700)
        a=Artifacts(snapshot/'out')
        derived,dups=keyed(a.sheets.get('DerivedCounts',[]),oracle.names)
        means,md=keyed(a.sheets.get('CountryMeans',[]),oracle.names,True)
        weighted,wd=keyed(a.sheets.get('PopulationWeighted',[]),oracle.names,True)
        eq=compare_summary(means,oracle.means,'mean_pct');wt=compare_summary(weighted,oracle.weighted,'weighted_pct')
        # End-to-end tests are grouped into public IDs, not new scored IDs.
        runs={}
        for scenario in ('normal','boundary','invalid'):
            runs[scenario]=rebuild(INPUT,scenario)
        def run_fields(scenario,fields,keys=None):
            art,o,receipt=runs[scenario]
            if art is None:return False,[receipt]
            rows,dup=keyed(art.sheets.get('DerivedCounts',[]),o.names)
            expect=o.expected if keys is None else {k:o.expected[k] for k in keys}
            good,total,bad=fractions(rows,expect,fields)
            return good==total and not dup,[receipt,f'{scenario} arithmetic {good}/{total}']+bad
        normal_ok,normal_ev=run_fields('normal',MET)
        boundary_ok,boundary_ev=run_fields('boundary',('working_pct','working_count','dependency_per_100'),[('BGD',2023),('IND',2000)])
        invalid_ok,invalid_ev=run_fields('invalid',('working_pct',),[('BGD',2000)])
        good,total,bad=fractions(derived,oracle.expected,('young_pct','old_pct','working_pct'))
        s.add(1,good,total,'Age definitions and source-derived percentages',bad or ['DerivedCounts: all 384 country-years and three age shares compared'])
        good,total,bad=fractions(derived,oracle.expected,('working_pct',))
        disclosure=has(a.text,['100','100−','100-'],['young','0-14','0—14'],['old','65+','65岁'])
        s.add(2,good,total,'Residual validity, missing components, and illegal sums',bad+boundary_ev+invalid_ev,global_ok=disclosure and boundary_ok and invalid_ok,category='invalid')
        limits='\n'.join(str(v) for r in a.sheets.get('DefinitionLimits',[]) for v in r.values()).lower()
        definition=has(limits,['national','国家','统计局'],['definition','定义'],['not','no ','absent','unknown','未','不','缺'])
        urban_source=has(a.text,['smoothed','平滑'],['un population','united nations','联合国'])
        no_uniform=has(a.text,['no unified','not a unified','no uniform','not uniform','不统一','没有统一','并不统一','不宣称统一'])
        s.add(3,sum([definition,urban_source,no_uniform]),3,'National urban definitions and limits retained',[f'DefinitionLimits rows={len(a.sheets.get("DefinitionLimits",[]))}, national-gap={definition}, UN smoothing={urban_source}, no unified threshold={no_uniform}'])
        good,total,bad=fractions(derived,oracle.expected,tuple(m.replace('_pct','_count') for m in MET))
        estimated=has(a.text,['estimat','估计','推算'],['not independently','not independent','非独立','不是独立','并非独立'])
        s.add(4,good,total,'Derived counts are population times share, not independent headcounts',bad or ['All four counts × 384 country-years checked'],global_ok=estimated)
        # Common support is globally checked, including missing-weight fixture.
        support_good=0;support_bad=[]
        for k,e in oracle.weighted.items():
            r=weighted.get(k,{})
            ok=near(r.get('denominator_population'),e['den']) and near(r.get('numerator'),e['num']) and support(r.get('included_iso3'))==e['support']
            if ok:support_good+=1
            elif len(support_bad)<3:support_bad.append(f'{k}: observed {r}, expected support {sorted(e["support"])} denominator {e["den"]}')
        ba,bo,receipt=runs['boundary'];boundary_weight=False
        if ba:
            bm,_=keyed(ba.sheets.get('CountryMeans',[]),bo.names,True);bw,_=keyed(ba.sheets.get('PopulationWeighted',[]),bo.names,True)
            b1=compare_summary(bm,bo.means,'mean_pct');b2=compare_summary(bw,bo.weighted,'weighted_pct')
            boundary_weight=b1[0]==b1[1] and b2[0]==b2[1]
            boundary_ev.append(f'Boundary both summary methods: equal {b1[0]}/{b1[1]}, weighted {b2[0]}/{b2[1]}')
        s.add(5,eq[0]+wt[0],eq[1]+wt[1],'Separate equal-country and population-weighted means',eq[2]+wt[2]+boundary_ev,global_ok=boundary_weight)
        s.add(6,support_good,len(oracle.weighted),'Global common-support numerator and denominator',support_bad+[receipt,f'Boundary missing population reaches 15-member weighted urban support: {boundary_weight}'],global_ok=support_good==len(oracle.weighted) and boundary_weight)
        panelrows=a.sheets.get('Panel',[])
        pg,pt,pbad,domainok=panel_check(panelrows,oracle)
        domainok=domainok and set(derived)==oracle.domain and not dups and not md and not wd
        s.add(7,1,1,'Selected-country identity excludes aggregate double counting',[f'Panel exact scientific domain={domainok}; derived keys={len(derived)}, duplicates={dups[:3]}'],global_ok=domainok)
        coverage=sum(k in derived for k in oracle.domain)
        s.add(8,coverage,len(oracle.domain),'Complete 2000–2023 request domain without synthetic filling',[f'Derived endpoint keys BGD/2000={ ("BGD",2000) in derived}, VNM/2023={ ("VNM",2023) in derived}']+boundary_ev,global_ok=boundary_ok,category='boundary')
        computed=any(r.get('dependency_per_100') not in (None,'') for r in derived.values())
        dep_disc=has(a.text,['age proxy','age-dependency proxy','年龄代理'],['not actual economic burden','not economic burden','不等于经济负担','不等于实际经济负担'])
        if computed:
            good,total,bad=fractions(derived,oracle.expected,('dependency_per_100',))
            s.add(9,good,total,'Age-based dependency is not economic burden',bad+[f'Dependency computed={computed}, disclosure={dep_disc}'],global_ok=dep_disc)
        else:s.add(9,1,1,'No dependency-ratio inference required when not computed',['No dependency field populated'],global_ok=bool(derived))
        good,total,bad=fractions(derived,oracle.expected,MET)
        s.add(10,good,total,'Unrounded share arithmetic maintained',bad or ['Relative tolerance 2e-8; full precision cached workbook values compared, not formatted display'])
        causal=has(a.doctext,['descriptive','描述'],['not causal','non-causal','not infer caus','不推断因果','不能推断因果','非因果'])
        s.add(11,int(causal),1,'Co-change is descriptive rather than causal',[f'DOCX noncausal co-change statement={causal}'])
        rg,rt,rev,rclose=inspect_report_tables(a,oracle)
        s.add(12,rg,rt,'Current report cells reconcile with the two workbook estimands',rev or ['No parseable result cells'],global_ok=rclose and eq[0]==eq[1] and wt[0]==wt[1])
        excel_checks=[]
        for name in SHEETS:
            ok=bool(a.wb and name in a.wb and a.wb[name].max_row>1 and a.wb[name].freeze_panes and a.wb[name].auto_filter.ref)
            excel_checks.append(ok)
        typed=bool(derived) and all(type(r.get('year')) is int for r in derived.values()) and any(r.get('unit') for r in panelrows)
        excel_checks.append(typed)
        s.add(13,sum(excel_checks),len(excel_checks),'Workbook has native operable sheets and typed scientific keys',[f'{name}: data/filter/freeze={v}' for name,v in zip(SHEETS,excel_checks)]+[f'numeric year and unit fields={typed}'])
        formula_count=0;formula_errors=[];external=[];cached_missing=0
        if a.formulas:
            for ws in a.formulas:
                for row in ws:
                    for cell in row:
                        if cell.data_type=='e':formula_errors.append(f'{ws.title}!{cell.coordinate}={cell.value}')
                        if cell.data_type=='f':
                            formula_count+=1
                            if '[' in str(cell.value):external.append(str(cell.value))
                            if a.wb[ws.title][cell.coordinate].value is None:cached_missing+=1
        explicit=has(a.wbtext,['sum(','sum (','Σ'],['population','人口']) and has(a.wbtext,['Panel!','source cell','源单元格'])
        ftrace=formula_count>0 or explicit
        s.add(14,sum([ftrace,not formula_errors and not external and not cached_missing]),2,'Calculations traceable and displayed values valid',[f'formula cells={formula_count}, missing caches={cached_missing}, errors={formula_errors[:3]}, external calculation links={external[:3]}'],global_ok=bool(a.wb))
        note_checks=[bool(a.doc and len(a.doctext)>1400),bool(a.doc and len(a.doc.tables)>=2 and rg==rt and rclose),has(a.doctext,['source','来源'],['missing','缺失'],['limit','限制'],['findings','发现']),has(a.doctext,['world bank','world development','世界银行'],['2000'],['2023'])]
        s.add(15,sum(note_checks),len(note_checks),'Editable research note has current results, processing, sources and limitations',[f'DOCX length={len(a.doctext)}, tables={len(a.doc.tables) if a.doc else 0}, content checks={note_checks}'])
        # Compare actual DOCX re-export, not a candidate claim that it was exported.
        pdf_checks=[False,False,False,False];pev=[]
        if a.pdf and a.doc:
            pdf_checks[0]=len(a.pdftext)>1000
            off=[];rendered=0
            for i,p in enumerate(a.pdf):
                for word in p.get_text('words'):
                    if word[0]<-1 or word[1]<-1 or word[2]>p.rect.width+1 or word[3]>p.rect.height+1:off.append((i,word[:5]))
                pix=p.get_pixmap(matrix=fitz.Matrix(.5,.5));rendered+=len(set(pix.samples))>4
            pdf_checks[1]=not off and rendered==len(a.pdf)
            exportdir=Path(tempfile.mkdtemp(prefix='c08-doc-export-'))
            cmd=['libreoffice','-env:UserInstallation=file:///tmp/c08-verify-lo','--headless','--convert-to','pdf','--outdir',str(exportdir),str(a.root/'research_note.docx')]
            proc=subprocess.run(cmd,capture_output=True,text=True,timeout=55)
            if proc.returncode or not (exportdir/'research_note.pdf').is_file():
                raise RuntimeError(f'DOCX export failed: command={cmd}, exit={proc.returncode}, stdout={proc.stdout[-1000:]}, stderr={proc.stderr[-1000:]}')
            fresh=fitz.open(exportdir/'research_note.pdf');freshtext='\n'.join(p.get_text() for p in fresh)
            def tokens(t):return collections.Counter(re.findall(r'\w+',t.lower()))
            original=tokens(freshtext);submitted=tokens(a.pdftext)
            similarity=sum((original&submitted).values())/max(1,sum(original.values()))
            pdf_checks[2]=similarity>=.98
            nums=lambda t:collections.Counter(re.findall(r'(?<!\w)\d+\.\d{3,}',t))
            pdf_checks[3]=nums(freshtext)==nums(a.pdftext) and rg==rt and rclose
            pev=[f'PDF pages={len(a.pdf)}, rendered nonblank={rendered}, out-of-page words={off[:3]}, regenerated DOCX-token coverage={similarity:.5f}, numeric multiset equal={pdf_checks[3]}']
        s.add(16,sum(pdf_checks),4,'Searchable PDF is faithful to current editable Word, including result numbers',pev or ['DOCX or PDF missing'])
        cg,ct,cbad,cclosed=panel_check(a.clean,oracle,True)
        s.add(17,cg,ct,'Clean analysis observations preserve authentic values and source locators',cbad or [f'clean data source component records={len(a.clean)}'],global_ok=cclosed)
        audits=json.dumps(a.audit,ensure_ascii=False);source_text='\n'.join(str(v) for r in a.sheets.get('Sources',[]) for v in r.values())
        manifest=load(INPUT/'source_manifest.json')['files'];hash_good=0
        for e in manifest:
            actual=sha(INPUT/'originals'/e['filename']);assert actual==e['sha256'],'Staged source hash mismatch'
            hash_good+=actual in audits and actual in source_text and e['upstream_url'] in source_text and e['retrieved_at_utc'] in source_text
        gaps=has(a.wbtext,['acquired','取得'],['source_missing','源缺失'],['parse_failure','解析失败'],['incomparable','不可比'])
        s.add(18,hash_good+int(gaps),len(manifest)+1,'Original hashes and all four gap classes are recorded',[f'Actual source hashes present in audit and Sources={hash_good}/9; all gap states={gaps}'],global_ok=coverage==len(oracle.domain))
        normal_a,normal_o,receipt=runs['normal'];rebuild_ok=normal_ok
        rebuilt_files=[]
        if normal_a:
            nm,_=keyed(normal_a.sheets.get('CountryMeans',[]),normal_o.names,True);nw,_=keyed(normal_a.sheets.get('PopulationWeighted',[]),normal_o.names,True)
            n1=compare_summary(nm,normal_o.means,'mean_pct');n2=compare_summary(nw,normal_o.weighted,'weighted_pct')
            rebuilt_files=[p.name for p in normal_a.root.iterdir() if p.is_file()]
            rebuild_ok=rebuild_ok and n1[0]==n1[1] and n2[0]==n2[1] and bool(normal_a.doc and normal_a.pdf and normal_a.audit and normal_a.clean)
        s.add(19,int(rebuild_ok),1,'Public offline run.sh independently reconstructs all deliverables',normal_ev+[receipt,f'rebuilt files={rebuilt_files}'],global_ok=rebuild_ok)
        audit_checks=[]
        # Audit must contain actual counts, domain cardinality, recorded execution and actual output inventory.
        audit_checks.append(all(str(v) in audits for v in oracle.counts.values()) and all(i in audits for i in IND))
        audit_checks.append(has(audits,['384'],['1536'],['join','联接']) and has(audits,['support','支持'],['denominator','分母']))
        audit_checks.append(has(audits,['started','start_time','开始'],['finished','end_time','结束'],['command','命令']))
        inventory=a.audit.get('artifacts',{})
        inventory_ok=isinstance(inventory,dict) and all(name in inventory for name in ['population_structure.xlsx','research_note.docx','research_note.pdf'])
        if inventory_ok:
            for name,entry in inventory.items():
                if isinstance(entry,dict) and 'sha256' in entry:
                    inventory_ok=inventory_ok and (a.root/name).is_file() and sha(a.root/name)==entry['sha256']
        audit_checks.append(inventory_ok)
        s.add(20,sum(audit_checks),4,'Execution, joins, aggregation support and output hashes substantiate audit',[f'audit invariants/counts/execution/inventory={audit_checks}; parse observations={a.problems}'])
    except Exception as exc:
        s.errors.append({'error':str(exc),'traceback':traceback.format_exc()[-8000:]})
    return {'checks':s.checks,'errors':s.errors}
