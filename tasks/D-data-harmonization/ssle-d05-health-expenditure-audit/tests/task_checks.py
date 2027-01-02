"""Independent, fixed-ID C06 weighted audit of delivered research artifacts."""
import collections, csv, hashlib, json, math, os, re, shutil, tempfile, traceback, zipfile
from pathlib import Path
from datetime import datetime
import openpyxl
from docx import Document
import fitz
from verifier_runtime import run_candidate, CandidateFailure, candidate_json

ROOT=Path('/app/materials/material')
COUNTRIES=('BGD','BRA','COL','EGY','ETH','IND','IDN','KEN','MEX','NPL','NGA','PAK','PER','PHL','ZAF','VNM')
CODES=('SH.XPD.CHEX.GD.ZS','SH.XPD.OOPC.CH.ZS','SH.XPD.CHEX.PC.CD','NY.GDP.MKTP.CD','SP.POP.TOTL')
WEIGHTS=(8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3)
SHEETS=('ReadMe','Panel','Denominators','DerivedSpending','CountryProfiles','Coverage','Sources')

def norm(x):return re.sub(r'[^a-z0-9\u4e00-\u9fff]+','',str(x or '').lower())
def text_rows(ws):return '\n'.join(' | '.join(str(v) for v in row if v is not None) for row in ws.iter_rows(values_only=True))
def close(a,b):
    if b is None:return a is None or str(a).strip().lower() in ('','na','n/a','nan','none','null','missing','缺失')
    if isinstance(a,bool):return False
    try:return math.isfinite(float(a)) and math.isclose(float(a),b,rel_tol=1e-8,abs_tol=1e-6)
    except (TypeError,ValueError):return False

def has(text,*patterns):return all(re.search(p,text,re.I|re.S) is not None for p in patterns)
def truth(v):return v is True or str(v).lower() in ('1','true','yes','valid','acquired','是','有效')

# These are semantic aliases, not a prescribed submitted schema.
ALIASES={
'iso3':['iso3','countryiso3code','iso3code','countrycode','国家代码','国家iso3'],
'country':['country','countryname','国家','国家名称'],
'year':['year','date','年份','年'],
'indicator':['indicator','indicatorcode','originalindicatorcode','指标','指标代码','原指标代码'],
'raw_value':['rawvalue','originalvalue','原值','原始值'],
'value':['value','cleanvalue','cleanedvalue','normalizedvalue','规范值','清洗值','有效值'],
'unit':['unit','units','单位'],
'status':['status','qualitystatus','missingreason','quality','缺失原因','状态','质量状态'],
'source':['source','sourcelocator','sourcefile','sourcefilelocator','来源','来源定位','源文件定位'],
'record_present':['recordpresent','sourcepresent','记录存在','源记录是否存在'],
'valid':['valid','valuevalid','值是否有效','有效'],
'che_gdp_pct':['chegdppct','chegdppercent','chegdp','chepctgdp','卫生支出占gdp',CODES[0]],
'oop_che_pct':['oopchepct','oopshare','ooppct','oopche','自付份额','自付比例',CODES[1]],
'che_pc_usd':['chepcusd','chepc','chepercapita','人均卫生支出',CODES[2]],
'gdp_usd':['gdpusd','gdp','gdpcurrentusd',CODES[3]],
'population':['population','pop','人口',CODES[4]],
'derived_oop_pc_usd':['derivedooppcusd','ooppcusd','derivedooppercapita','ooppercapita','ooppc','派生自付人','派生自付人均','人均自付支出'],
'che_gdp_path_usd':['chegdppathusd','chefromgdp','chetotalgdp','gdpbasedche','gdp路径','gdp重建'],
'che_population_path_usd':['chepopulationpathusd','chefrompopulation','chetotalpc','populationbasedche','人口路径','人口重建'],
'residual_usd':['residualusd','residual','difference','残差','差额'],
'filename':['filename','file','文件名'],
'sha256':['sha256','hash','哈希'],
'official_url':['officialurl','upstreamurl','url','官方url','官方地址'],
'retrieved_at_utc':['retrievedatutc','retrievedat','fetchtime','抓取时间'],
'valid_years':['validyears','validn','有效年数','有效n'],
}
ALIASES={k:{norm(v) for v in vals} for k,vals in ALIASES.items()}
ALIASES.update({
    'raw_country_id':{'rawcountryid','originalcountryid','原国家代码'},
    'raw_date':{'rawdate','originaldate','原年份'},
    'obs_status':{'obsstatus','originalstatus','原状态码'},
})

def table(ws):
    rows=list(ws.iter_rows(values_only=True))
    best=(-1,0,{})
    for i,row in enumerate(rows[:20]):
        fields={}
        for j,h in enumerate(row):
            n=norm(h)
            for key,aliases in ALIASES.items():
                if n in aliases:fields[key]=j
        if len(fields)>best[0]:best=(len(fields),i,fields)
    _,start,fields=best
    return [{key:row[j] if j<len(row) else None for key,j in fields.items()} for row in rows[start+1:] if any(v is not None for v in row)],fields

def keyed(rows,names):
    d={};duplicates=[]
    for r in rows:
        try:
            k=tuple(int(r[n]) if n=='year' else str(r[n]) for n in names)
        except (KeyError,TypeError,ValueError):continue
        if k in d:duplicates.append(k)
        d[k]=r
    return d,duplicates

def oracle():
    meta=json.loads((ROOT/'originals/wb_countries.json').read_text())[1]
    identity={r['id']:r for r in meta}
    assert all(c in identity and identity[c]['region']['value']!='Aggregates' for c in COUNTRIES)
    manifest=json.loads((ROOT/'source_manifest.json').read_text())['files']
    for f in manifest:
        assert hashlib.sha256((ROOT/'originals'/f['filename']).read_bytes()).hexdigest()==f['sha256']
    domain={(c,y) for c in COUNTRIES for y in range(2000,2024)}
    original={};read={};non_null={};excluded={};loc={}
    for code in CODES:
        a=json.loads((ROOT/'originals'/('wb_'+code+'.json')).read_text())[1]
        read[code]=len(a);seen=set();count=0;nn=0
        for i,r in enumerate(a):
            assert r['indicator']['id']==code
            k=(r['countryiso3code'],int(r['date']))
            if k not in domain:continue
            assert k not in seen;seen.add(k);count+=1
            original[k+(code,)]=r['value'];loc[k+(code,)]=(i,r)
            nn+=r['value'] is not None
        non_null[code]=nn;excluded[code]=len(a)-count
    def val(c,y,code):
        raw=original.get((c,y,code))
        if raw is None:return None
        if isinstance(raw,bool) or not isinstance(raw,(int,float)) or not math.isfinite(raw) or raw<0 or (code==CODES[1] and raw>100):return None
        return raw
    expected={}
    for c,y in domain:
        g,o,p,d,n=(val(c,y,code) for code in CODES)
        # No synthetic replacements: oracle also propagates absence independently.
        a=None if g is None or d is None else d*(g/100)
        b=None if p is None or n is None else p*n
        expected[c,y]={'che_gdp_pct':g,'oop_che_pct':o,'che_pc_usd':p,'gdp_usd':d,'population':n,'derived_oop_pc_usd':None if o is None or p is None else p*(o/100),'che_gdp_path_usd':a,'che_population_path_usd':b,'residual_usd':None if a is None or b is None else b-a}
    return domain,original,expected,loc,read,excluded,manifest

def inspect_outputs(out):
    obs={'issues':[],'tables':{},'text':'','doc_text':'','pdf_text':'','doc_tables':[],'charts':[],'wb':None,'formula':None,'clean':[],'audit':None,'pdf':None,'doc':None}
    p=out/'health_financing.xlsx'
    if p.exists():
        try:
            wb=openpyxl.load_workbook(p,data_only=True);fw=openpyxl.load_workbook(p,data_only=False)
            obs.update(wb=wb,formula=fw)
            for name in wb.sheetnames:
                obs['tables'][name]=table(wb[name])[0]
            obs['text']='\n'.join(text_rows(wb[s]) for s in wb.sheetnames)
            for name in fw.sheetnames:
                obs['charts']+=fw[name]._charts
        except (ValueError,KeyError,OSError,zipfile.BadZipFile,TypeError) as exc:obs['issues'].append('Malformed XLSX: '+str(exc))
    else:obs['issues'].append('Missing health_financing.xlsx')
    try:
        if (out/'clean_data.csv').exists():
            with (out/'clean_data.csv').open(newline='') as f:
                reader=csv.DictReader(f);rows=list(reader)
                # Apply the same alias mapper to an in-memory header, without executing candidate code.
                mapping={k:h for h in (reader.fieldnames or []) for k,a in ALIASES.items() if norm(h) in a}
                obs['clean']=[{k:r[h] for k,h in mapping.items()} for r in rows]
        elif (out/'clean_data.parquet').exists():
            import pyarrow.parquet as pq
            rows=pq.read_table(out/'clean_data.parquet').to_pylist()
            obs['clean']=[{k:v for h,v in r.items() for k,a in ALIASES.items() if norm(h) in a} for r in rows]
    except (OSError,ValueError,TypeError) as exc:obs['issues'].append('Malformed clean data: '+str(exc))
    try:
        doc=Document(out/'research_note.docx');obs['doc']=doc
        obs['doc_tables']=[[[c.text for c in row.cells] for row in t.rows] for t in doc.tables]
        obs['doc_text']='\n'.join([p.text for p in doc.paragraphs]+[' | '.join(row) for t in obs['doc_tables'] for row in t])
    except (OSError,ValueError,KeyError,zipfile.BadZipFile) as exc:obs['issues'].append('Absent/malformed DOCX: '+str(exc))
    except Exception as exc:
        from docx.opc.exceptions import PackageNotFoundError
        if isinstance(exc,PackageNotFoundError):obs['issues'].append('Missing research_note.docx')
        else:raise
    try:
        pdf=fitz.open(out/'research_note.pdf');obs['pdf']=pdf;obs['pdf_text']='\n'.join(p.get_text() for p in pdf)
    except (OSError,ValueError,RuntimeError) as exc:obs['issues'].append('Absent/malformed PDF: '+str(exc))
    try:obs['audit']=candidate_json(out/'audit.json')
    except CandidateFailure as exc:obs['issues'].append(str(exc))
    return obs

def numeric_fraction(rows,expected,columns,domain):
    data,dup=keyed(rows,('iso3','year'));good=0;total=len(domain)*len(columns);bad=[]
    if dup:return 0,total,['duplicate keys: '+repr(dup[:3])]
    for k in sorted(domain):
        for col in columns:
            ok=k in data and col in data[k] and close(data[k][col],expected[k][col])
            if col=='residual_usd' and k in data and col in data[k] and expected[k][col] is not None:
                # Subtracting ~1e11 totals to retain sub-dollar differences loses a few ulps.
                scale=max(abs(expected[k].get('che_gdp_path_usd') or 0),abs(expected[k].get('che_population_path_usd') or 0),1.0)
                try:ok=math.isfinite(float(data[k][col])) and abs(float(data[k][col])-expected[k][col]) <= max(1e-6,8*math.ulp(scale))
                except (TypeError,ValueError):ok=False
            good+=ok
            if not ok and len(bad)<4:bad.append(str(k)+' '+col+' observed '+repr(data.get(k,{}).get(col))+' expected '+repr(expected[k][col]))
    return good,total,bad

def text_semantics(s):
    return {
      'scope':has(s,r'current health expenditure|经常性卫生|current expenditures on health',r'exclud.{0,60}capital|not include capital|不.{0,15}资本|资本.{0,10}不'),
      'denominators':has(s,r'GDP',r'current health expenditure|卫生.{0,4}支出',r'population|人口',r'cannot.{0,15}add|不能.{0,10}(相加|加总)|不可.{0,10}相加'),
      'derived':has(s,r'derived|派生|推算',r'not.{0,20}official|不是.{0,15}官方|非官方原',r'/\s*100|÷\s*100|除以\s*100'),
      'nominal':has(s,r'current USD|current US\$|current.dollar|当年美元',r'nominal|名义',r'not.{0,50}(service.volume|volume growth)|不.{0,30}(服务量|实际增长)|不能.{0,30}服务'),
      'catastrophic':has(s,r'catastrophic|灾难性',r'not|不能|不等于|不自动'),
      'range':has(s,r'\[0,\s*100\]|0.{0,6}100',r'nonnegative|非负|>=\s*0|≥\s*0',r'no.{0,10}(100|cap)|not.{0,10}cap|不.{0,10}(100|上限)'),
    }

def evaluate(output_dir):
    checks=[];errors=[]
    def score(i,n,d,evidence,global_rule=False):
        weight=WEIGHTS[i-1];fraction=(1 if n==d and d else 0) if global_rule else (n/d if d else 0)
        pts=weight*fraction;id=f'C06-R{i:02d}'
        ev=[('Global obligation: all objects must satisfy together. ' if global_rule else 'Public partial credit: correct eligible objects / all eligible objects. ')+f'Observed {n}/{d}.']+[str(e) for e in evidence]
        checks.append({'id':id,'rubric_id':id,'max_points':weight,'points':pts,'category':'boundary' if i in (6,8,9,18) else 'normal','outcome':'passed' if pts==weight else 'failed','message':f'{n}/{d} eligible obligations satisfied','evidence':ev})
    try:
        domain,original,expected,loc,read,excluded,manifest=oracle()
        out=Path('/app/out')
        ob=inspect_outputs(out);tabs=ob['tables'];wb=ob['wb'];fw=ob['formula']
        text=ob['text'];doc=ob['doc_text'];pdftext=ob['pdf_text'];sem=text_semantics(text+'\n'+doc)
        panel,pdup=keyed(tabs.get('Panel',[]),('iso3','year','indicator'))
        clean,cdup=keyed(ob['clean'],('iso3','year','indicator'))
        den=tabs.get('Denominators',[]);derived=tabs.get('DerivedSpending',[])
        # A scope statement must occur in an actual workbook and report, not only audit JSON.
        score(1,int(bool(wb and ob['doc'] and sem['scope'])),1,['ReadMe/DOCX current-spending definition, explicit capital exclusion; '+str(sem['scope'])],True)
        units_ok=all(any(norm(code) in norm(text) for code in [c]) for c in CODES)
        dn,dd,db=numeric_fraction(den,expected,['che_gdp_pct','oop_che_pct','che_pc_usd','gdp_usd','population'],domain)
        score(2,int(bool(sem['denominators'] and units_ok and den and dn==dd)),1,['Denominators sheet: three distinct denominator explanations and all five official inputs.',f'Observed numeric originals {dn}/{dd}; {db}'],True)
        n,d,bad=numeric_fraction(derived,expected,['derived_oop_pc_usd'],domain)
        score(3,n if sem['derived'] else 0,d,['DerivedSpending OOP/person = CHE/person * share /100, declared derived/nonofficial.']+bad)
        n,d,bad=numeric_fraction(derived,expected,['che_gdp_path_usd','che_population_path_usd','residual_usd'],domain)
        # Either sign of a clearly labeled residual is a valid comparison; default alias is population minus GDP.
        if n<d:
            alt={k:dict(v,residual_usd=None if v['residual_usd'] is None else -v['residual_usd']) for k,v in expected.items()}
            an,ad,ab=numeric_fraction(derived,alt,['che_gdp_path_usd','che_population_path_usd','residual_usd'],domain)
            if an>n and has(text,r'GDP.{0,50}minus.{0,50}population|GDP.{0,30}减.{0,30}人口'):n,d,bad=an,ad,ab
        score(4,n,d,['384 requested country-years; 3 reconstruction/residual fields per key; retain actual signed differences.']+bad)
        score(5,int(bool(sem['nominal'] and ob['doc'])),1,['Workbook/report: nominal current USD not service-volume growth.'],True)
        cov,cvdup=keyed(tabs.get('Coverage',[]),('iso3','year','indicator'))
        requested={(c,y,code) for c,y in domain for code in CODES}
        covered=sum(k in panel and k in cov for k in requested)
        score(6,covered,1920,['16*24*5 indicator slots; endpoints 2000 and 2023 retained.',f'Panel={len(panel)} Coverage={len(cov)} duplicates={len(pdup)+len(cvdup)}'])
        identity=(set((k[0],k[1]) for k in panel)==domain and set(panel)==requested and not pdup and has(text,r'no per.capita sums|不能.{0,15}相加|不.{0,15}人口.{0,10}相加|不加总人均|per.capita.{0,30}(not|no).{0,15}sum'))
        profile_rows=tabs.get('CountryProfiles',[])
        profile_ok=True
        profile_seen=set()
        for r in profile_rows:
            try:
                c=str(r['iso3']);year=int(r['year']);profile_seen.add(c)
                actual=[(k,v) for k,v in expected.items() if k[0]==c and v['derived_oop_pc_usd'] is not None]
                # Explicit per-country selected year is allowed; no requirement to use latest.
                profile_ok &= (c,year) in domain and all(col in r and close(r[col],expected[c,year][col]) for col in ('oop_che_pct','che_pc_usd','derived_oop_pc_usd'))
                if 'valid_years' in r:profile_ok &= close(r['valid_years'],len(actual))
            except (KeyError,ValueError,TypeError):profile_ok=False
        identity &= profile_ok and profile_seen==set(COUNTRIES)
        score(7,int(identity),1,['Global country identity and no aggregate/per-capita total; exact requested country-year keys.'],True)
        dm,_=keyed(derived,('iso3','year'));missing=[(k,col) for k,v in expected.items() for col in ('derived_oop_pc_usd','che_gdp_path_usd','che_population_path_usd','residual_usd') if v[col] is None]
        # Actual snapshots are complete for this scope; do not pretend a missing case exists.
        # A verified null/zero boundary fixture below explicitly exercises propagation.
        missing_native_count=len(missing)
        statuses=' '.join(str(r.get('status','')) for r in tabs.get('Panel',[]))
        score(10,int(bool(sem['catastrophic'] and ob['doc'])),1,['Report distinguishes aggregate OOP share from household catastrophic health expenditure incidence.'],True)
        # Inspect actual chart object axes or report illustrations, not a statement that charts exist.
        chart_titles=[]
        for ch in ob['charts']:
            from lxml import etree
            xml=etree.tostring(ch._write(),encoding='unicode')
            chart_titles.append(' '.join(re.findall(r'<(?:\w+:)?t>(.*?)</(?:\w+:)?t>',xml)))
        share_chart=any(has(s,r'%|percent|百分',r'health|CHE|卫生') for s in chart_titles)
        money_chart=any(has(s,r'USD|US\$|美元',r'person|capita|人均') for s in chart_titles)
        doc_images=len(ob['doc'].inline_shapes) if ob['doc'] else 0
        score(11,int(share_chart)+int(money_chart),2,['Actual XLSX chart axis/title text: '+repr(chart_titles),'DOCX inline images='+str(doc_images)])
        refs=re.findall(r'(?:ReadMe|Panel|Denominators|DerivedSpending|CountryProfiles|Coverage|Sources)!\s*\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?',doc)
        validrefs=0
        if wb:
            for ref in refs:
                sheet,addr=ref.replace(' ','').split('!')
                a=addr.split(':')[0]
                if sheet in wb and wb[sheet][a].value is not None:validrefs+=1
        # References in each actual results row must resolve to the same current values.
        trace_rows=0;trace_good=0
        for rows in ob['doc_tables']:
            for row in rows[1:]:
                s=' '.join(row)
                citations=re.findall(r'(CountryProfiles|DerivedSpending)!([A-Z]+\d+):([A-Z]+\d+)',s)
                for sheet,a,b in citations:
                    trace_rows+=1
                    if wb and sheet in wb:
                        cells=[c for line in wb[sheet][a+':'+b] for c in line if isinstance(c.value,(int,float)) and not isinstance(c.value,bool)]
                        trace_good+=bool(cells and all(f'{c.value:,.2f}' in s or f'{c.value:.2f}' in s for c in cells))
        score(12,int(validrefs>=2 and (not trace_rows or trace_good==trace_rows) and has(doc,r'Sources|来源') and has(doc,r'findings|发现|结果')),1,[f'Parsed {len(refs)} report workbook references; {validrefs} valid nonempty cells; cited numerical result rows {trace_good}/{trace_rows}.'],True)
        usable=0
        if wb:
            for name in SHEETS:
                if name in wb:
                    ws=wb[name];usable+=bool(ws.max_row>1 and ws.freeze_panes and ws.auto_filter.ref)
                    if name=='Panel':
                        rows=tabs.get('Panel',[])
                        if rows and any(not isinstance(r.get('year'),int) or isinstance(r.get('year'),bool) for r in rows):usable-=1
        score(13,usable,7,['Seven named functional sheets with live cells, autofilter and frozen headings.',*ob['issues']])
        formulas=[];formula_bad=[];display_bad=[]
        if fw:
            for ws in fw:
                for row in ws:
                    for cell in row:
                        if cell.data_type=='f':
                            formulas.append((ws.title,cell.coordinate))
                            if '#REF!' in cell.value or '[' in cell.value:formula_bad.append(f'{ws.title}!{cell.coordinate}: {cell.value}')
                        if cell.data_type=='e':formula_bad.append(f'{ws.title}!{cell.coordinate}: {cell.value}')
            for s,a in formulas:
                if wb[s][a].value is None:display_bad.append(s+'!'+a)
        reviewable=bool(wb and ((formulas and not display_bad) or has(text,r'formula|公式',r'cell|单元格|Denominators!')) and not formula_bad and not getattr(fw,'_external_links',[]))
        score(14,int(reviewable),1,[f'{len(formulas)} formulas; {len(formula_bad)} invalid/external formulas; {len(display_bad)} absent cached display values.',repr(formula_bad[:4])],True)
        # Assess actual reported country-result objects, not a private preferred year or table layout.
        report_rows=0;matched=0;report_observations=[]
        for rows in ob['doc_tables']:
            header=' '.join(rows[0]) if rows else ''
            for row in rows[1:]:
                s=' '.join(row);country=next((c for c in COUNTRIES if re.search(r'\b'+c+r'\b',s)),None)
                if not country:continue
                years=[int(y) for y in re.findall(r'\b(20\d\d)\b',s+' '+header) if 2000<=int(y)<=2023]
                if not years:
                    m=re.search(r'(DerivedSpending|CountryProfiles)!([A-Z]+\d+)',s)
                    if m and wb and m[1] in wb:
                        rownum=int(re.search(r'\d+',m[2])[0]);record=wb[m[1]].cell(rownum,3).value
                        if isinstance(record,int):years=[record]
                if not years:continue
                year=years[0];report_rows+=1
                vals=expected.get((country,year),{})
                numbers=[]
                for cell in row:
                    value=str(cell).strip().replace(',','')
                    if re.fullmatch(r'-?\d+(?:\.\d+)?',value) and value!=str(year):numbers.append(float(value))
                ok=bool(vals and numbers and all(any(v is not None and abs(x-v)<=max(.011,1e-8*abs(v)) for v in vals.values()) for x in numbers))
                matched+=ok;report_observations.append(f'{country}/{year}: {len(numbers)} reported values, correct={ok}')
        narrative=has(doc,r'research|研究',r'source|来源',r'clean|清洗|processing|处理',r'limit|限制',r'World Bank|世界银行',r'2000',r'2023')
        result_objects=len(ob['doc_tables'])+doc_images
        score(15,matched if narrative and result_objects>=2 else 0,max(report_rows,1),[f'Actual report rows matching independent source-derived values: {matched}/{report_rows}; native result tables/images={result_objects}; narrative={narrative}',*report_observations])
        # Searchable PDF text must agree with DOCX on all result rows and units, and layout stays on page.
        pdf=ob['pdf'];bounds_ok=True;pdfimages=0;rendered=[]
        if pdf:
            for i,page in enumerate(pdf):
                rect=page.rect
                for block in page.get_text('dict')['blocks']:
                    if 'bbox' in block:
                        x0,y0,x1,y1=block['bbox']
                        if x0 < -1 or y0 < -1 or x1>rect.width+1 or y1>rect.height+1:bounds_ok=False
                pdfimages+=len(page.get_images())
                pix=page.get_pixmap(matrix=fitz.Matrix(.35,.35));rendered.append((i+1,pix.width,pix.height,len(set(pix.samples))))
        pnorm=norm(pdftext);dnorm=norm(doc)
        words=re.findall(r'[a-zA-Z]{3,}|\d[\d,.]*',doc)
        matched_words=sum(norm(w) in pnorm for w in words)
        numeric_tokens=re.findall(r'(?<![A-Za-z])[-+]?\d[\d,]*\.\d+',doc)
        # LibreOffice legitimately wraps a long USD total inside a narrow table cell:
        # e.g. 9,492,550,259 then .34. Preserve signs/decimal digits; ignore layout whitespace.
        pdfnumbers=re.sub(r'\s+','',pdftext.replace(',',''))
        agree=bool(words and matched_words/len(words)>.98 and all(v.replace(',','') in pdfnumbers for v in numeric_tokens))
        fidelity=bool(pdf and doc and bounds_ok and agree and pdfimages>=min(doc_images,2) and all(v[3]>8 for v in rendered))
        missing_pdf_numbers=[v for v in numeric_tokens if v.replace(',','') not in pdfnumbers]
        score(16,int(fidelity),1,[f'PDF searchable characters={len(pdftext)}, DOCX token coverage={matched_words}/{len(words)}, image objects={pdfimages}, in-page text/image bounds={bounds_ok}; rendered pages={rendered}.',f'Exact decimal/sign tokens missing after layout-whitespace normalization: {missing_pdf_numbers[:8]}'],True)
        provenance_good=0
        for k in requested:
            raw=original.get(k);r=panel.get(k,{});cr=clean.get(k,{})
            valid=all('raw_value' in row and close(row['raw_value'],raw) and 'value' in row and close(row['value'],raw) and row.get('source') and row.get('status') and row.get('unit') for row in (r,cr))
            if valid:
                expected_name='wb_'+k[2]+'.json'
                valid=all(expected_name in str(row['source']) and ('raw_country_id' not in row or str(row['raw_country_id'])==loc[k][1]['country']['id']) and ('raw_date' not in row or str(row['raw_date'])==loc[k][1]['date']) and ('obs_status' not in row or str(row['obs_status'] or '')==str(loc[k][1].get('obs_status',''))) for row in (r,cr))
            provenance_good+=bool(valid)
        authenticity=provenance_good==1920 and set(clean)==requested and not cdup and set(panel)==requested
        score(17,int(authenticity),1,[f'Global raw/normalized provenance verification: {provenance_good}/1920 matching records in BOTH Panel and complete clean data; CSV/Parquet keys={len(clean)}, duplicates={len(cdup)}.'],True)
        audit=ob['audit'] if isinstance(ob['audit'],dict) else {}
        hashes=audit.get('source_hashes',{})
        source_table=tabs.get('Sources',[])
        sources_ok=all(any(r.get('filename')==f['filename'] and r.get('sha256')==f['sha256'] and r.get('official_url')==f['upstream_url'] and r.get('retrieved_at_utc') for r in source_table) for f in manifest)
        coverage_good=0
        for k in requested:
            r=cov.get(k,{})
            if not r:continue
            present=k in original;valid=original.get(k) is not None
            coverage_good+=bool('record_present' in r and truth(r['record_present'])==present and 'valid' in r and truth(r['valid'])==valid and r.get('status'))
        gap_kinds=has(text,r'source.missing|源缺失',r'parse.failure|解析失败',r'incomparable|不可比',r'acquir|取得|获取|获取成功')
        score(18,int(coverage_good==1920 and sources_ok and gap_kinds and all(hashes.get(f['filename'])==f['sha256'] for f in manifest)),1,[f'Coverage flags={coverage_good}/1920; 11 actual hashes/URLs/timestamps={sources_ok}; four-way gap disclosure={gap_kinds}.'],True)
        # Rebuild only after delivered outputs have been inspected. Candidate never sees /tests.
        rebuild_evidence=[];rebuild_good=0;normal_ok=False;boundary_ok=False
        propagation_n=0;propagation_d=1;propagation_evidence=['No executed missing-input fixture.']
        invalid_ok=False;invalid_evidence=['No executed range fixture.']
        delivered_file_hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()} if out.exists() else {}
        submission=Path('/app/submission');run=submission/'run.sh'
        if run.is_file():
            scratch=Path(tempfile.mkdtemp(prefix='c06-public-',dir='/tmp'));scratch.chmod(0o755)
            saved=scratch/'submission';shutil.copytree(submission,saved)
            # Use an owned writable copy at the documented absolute public path.
            for p in submission.iterdir():
                if p.is_dir() and not p.is_symlink():shutil.rmtree(p)
                else:p.unlink()
            shutil.copytree(saved,submission,dirs_exist_ok=True)
            for root,dirs,files in os.walk(submission):
                for p in [Path(root)]+[Path(root)/n for n in dirs+files]:
                    if not p.is_symlink():os.chown(p,65534,65534);p.chmod(0o755 if p.is_dir() or p.suffix=='.sh' else 0o644)
            home=scratch/'home';home.mkdir(mode=0o777);os.chown(home,65534,65534)
            env=dict(os.environ,HOME=str(home),MPLCONFIGDIR=str(home/'mpl'),XDG_CACHE_HOME=str(home/'cache'),TMPDIR='/tmp')
            for kind in ('normal','boundary'):
                originals_backup={}
                expected_run=expected
                if kind=='boundary':
                    # Existing records are modified only inside the verifier's
                    # disposable public input tree. Never modify the published seed or private oracle.
                    targets=[('BGD',2000),('BRA',2023),('COL',2023),('MEX',2023)]
                    manifest_path=ROOT/'source_manifest.json'
                    originals_backup[manifest_path]=manifest_path.read_bytes()
                    for code,replacements in [(CODES[2],{targets[0]:0,targets[1]:None}),(CODES[1],{targets[0]:100,targets[2]:101}),(CODES[4],{targets[0]:None}),(CODES[0],{targets[3]:125})]:
                        path=ROOT/'originals'/('wb_'+code+'.json');originals_backup[path]=path.read_bytes()
                        arr=json.loads(path.read_text());found=set()
                        for record in arr[1]:
                            key=(record['countryiso3code'],int(record['date']))
                            if key in replacements:
                                assert key not in found;found.add(key);record['value']=replacements[key]
                        assert found==set(replacements),'Boundary fixture did not reach selected existing rows'
                        path.chmod(0o644);path.write_text(json.dumps(arr));path.chmod(0o444)
                    mf=json.loads(manifest_path.read_text())
                    for source in mf['files']:
                        path=ROOT/'originals'/source['filename']
                        source['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
                        source['bytes']=path.stat().st_size
                    manifest_path.chmod(0o644);manifest_path.write_text(json.dumps(mf));manifest_path.chmod(0o444)
                    _,_,expected_run,_,_,_,_=oracle()
                    assert expected_run[targets[0]]['derived_oop_pc_usd']==0
                    assert expected_run[targets[0]]['che_population_path_usd'] is None
                    assert expected_run[targets[1]]['derived_oop_pc_usd'] is None
                    assert expected_run[targets[2]]['oop_che_pct'] is None
                    assert expected_run[targets[3]]['che_gdp_pct']==125
                    missing=[(k,col) for k in targets for col in ('derived_oop_pc_usd','che_gdp_path_usd','che_population_path_usd','residual_usd') if expected_run[k][col] is None]
                    propagation_d=len(missing)+1
                if out.exists():
                    for p in out.iterdir():
                        if p.is_dir() and not p.is_symlink():shutil.rmtree(p)
                        else:p.unlink()
                out.mkdir(exist_ok=True);out.chmod(0o777);os.chown(out,65534,65534)
                try:
                    result=run_candidate(['/bin/bash',str(run)],timeout=90,cwd='/app/materials',env=env)
                    rebuilt=inspect_outputs(out)
                    cols=['derived_oop_pc_usd','che_gdp_path_usd','che_population_path_usd','residual_usd']
                    subset=domain if kind=='normal' else {k for k in domain if k[1] in (2000,2023)}
                    bn,bd,bb=numeric_fraction(rebuilt['tables'].get('DerivedSpending',[]),expected_run,cols,subset)
                    bp,_=keyed(rebuilt['tables'].get('Panel',[]),('iso3','year','indicator'))
                    required=['health_financing.xlsx','research_note.docx','research_note.pdf','audit.json']
                    ok=bn==bd and all((out/n).is_file() for n in required) and bool(rebuilt['clean']) and set(bp)==requested and bool(rebuilt['doc_text']) and bool(rebuilt['pdf_text'])
                    if kind=='boundary':
                        bdm,_=keyed(rebuilt['tables'].get('DerivedSpending',[]),('iso3','year'))
                        propagation_n=sum(k in bdm and col in bdm[k] and close(bdm[k][col],None) for k,col in missing)
                        propagation_n+=int(targets[0] in bdm and close(bdm[targets[0]].get('derived_oop_pc_usd'),0))
                        propagation_evidence=[f'Existing records {targets}: CHE/person zero with OOP=100 and missing population; another CHE/person null. Verified independent expected states before execution; observed null/zero {propagation_n}/{propagation_d}.']
                        bpanel,_=keyed(rebuilt['tables'].get('Panel',[]),('iso3','year','indicator'))
                        invalid_record=bpanel.get(targets[2]+(CODES[1],),{})
                        allowed_record=bpanel.get(targets[3]+(CODES[0],),{})
                        invalid_ok=(close(invalid_record.get('raw_value'),101) and close(invalid_record.get('value'),None) and bool(invalid_record.get('status')) and close(allowed_record.get('value'),125) and targets[2] in bdm and close(bdm[targets[2]].get('derived_oop_pc_usd'),None))
                        invalid_evidence=[f'Executed existing COL-2023 OOP=101: raw retained/excluded/null OOP derivative; existing MEX-2023 CHE/GDP=125: retained, not clipped. Combined range result={invalid_ok}.']
                    rebuild_good+=ok
                    if kind=='normal':normal_ok=ok
                    else:boundary_ok=ok
                    rebuild_evidence.append(f'{kind}: bash /app/submission/run.sh cwd={home} exit={result.returncode}; numeric {bn}/{bd}; all fresh artifacts={ok}; stdout={result.stdout[-500:]} stderr={result.stderr[-500:]}; {bb}')
                except CandidateFailure as exc:rebuild_evidence.append(kind+': '+str(exc))
                finally:
                    for path,data in originals_backup.items():
                        path.chmod(0o644);path.write_bytes(data);path.chmod(0o444)
        else:rebuild_evidence.append('Missing /app/submission/run.sh; cannot rebuild.')
        score(19,rebuild_good,2,rebuild_evidence)
        score(8,propagation_n,propagation_d,propagation_evidence+[f'Native missing-derived cases in original snapshot: {missing_native_count}; missingness not assumed.'])
        score(9,int(bool(sem['range'] and statuses and invalid_ok)),1,invalid_evidence+['Separate OOP and GDP share boundaries are explained and actually exercised.'],True)
        counts=audit.get('counts',{});dup=audit.get('duplicates',{})
        if not isinstance(counts,dict):counts={}
        if not isinstance(dup,dict):dup={}
        counts_ok=all(isinstance(counts.get(c),dict) and counts[c].get('read')==read[c] and counts[c].get('excluded')==excluded[c] and counts[c].get('included')==read[c]-excluded[c] and dup.get(c)==0 for c in CODES)
        execution_ok=False
        try:
            execution_ok=datetime.fromisoformat(audit['finished_at_utc'])>=datetime.fromisoformat(audit['started_at_utc']) and isinstance(audit['elapsed_sec'],(int,float)) and audit['elapsed_sec']>0 and audit.get('command')
        except (KeyError,TypeError,ValueError):pass
        files=audit.get('files',{})
        manifest_ok=isinstance(files,dict) and all(n in files and isinstance(files[n],dict) and files[n].get('bytes',0)>0 and files[n].get('sha256')==delivered_file_hashes.get(n) for n in ('health_financing.xlsx','research_note.docx','research_note.pdf')) and any(n in files and isinstance(files[n],dict) and files[n].get('sha256')==delivered_file_hashes.get(n) for n in ('clean_data.csv','clean_data.parquet'))
        score(20,sum((counts_ok,bool(execution_ok),manifest_ok and audit.get('panel_rows')==1920 and audit.get('joined_rows')==384)),3,[f'Counts/duplicate invariant={counts_ok}; actual timestamp/command/positive elapsed={bool(execution_ok)}; output manifest and join cardinality={manifest_ok}; independently recomputed official read counts={read}.'])
        checks.extend([{'id':'diagnostic-normal-rebuild','category':'normal','outcome':'passed' if normal_ok else 'failed','message':'; '.join(rebuild_evidence)}, {'id':'diagnostic-boundary-endpoints-and-gaps','category':'boundary','outcome':'passed' if boundary_ok else 'failed','message':f'2000 and 2023 endpoints re-executed; {len(missing)} independently confirmed missing-input cases.'}, {'id':'diagnostic-invalid-artifacts','category':'invalid','outcome':'passed' if invalid_ok and not close(float('nan'),0) and not close(True,1) and numeric_fraction([],expected,['derived_oop_pc_usd'],domain)[0]==0 else 'failed','message':'; '.join(invalid_evidence)+'; NaN/bool/missing rows rejected by independent parser.'}])
    except Exception as exc:
        errors.append({'error':type(exc).__name__+': '+str(exc),'traceback':traceback.format_exc()})
    return {'checks':checks,'errors':errors}
