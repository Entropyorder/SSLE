"""Independent source-based scoring for the public C03 research work order."""
import csv, hashlib, json, math, os, re, shutil, subprocess, tempfile, traceback, zipfile
from pathlib import Path
from collections import Counter
import openpyxl
from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from lxml.etree import XMLSyntaxError
import fitz
from verifier_runtime import run_candidate, CandidateFailure

COUNTRIES='BGD BRA COL EGY ETH IND IDN KEN MEX NPL NGA PAK PER PHL ZAF VNM'.split()
CODES=['EG.ELC.ACCS.ZS','EG.ELC.ACCS.UR.ZS','EG.ELC.ACCS.RU.ZS','SP.URB.TOTL.IN.ZS','SP.POP.TOTL']
ROLES=['total','urban','rural','urban_share','population']
WEIGHTS=[8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3]
SHEETS=['ReadMe','CountryYear','UrbanRuralGap','TotalReconciliation','UnservedEstimate','Coverage','Sources']
INPUT=Path('/app/materials/material')

def norm(x):return re.sub(r'[^a-z0-9\u4e00-\u9fff]','',str(x).lower())
def finite(x):return type(x) in (int,float) and math.isfinite(x)
def same(x,y):
    if y is None:return x is None or x==''
    return finite(x) and abs(x-y)<=max(1e-7,abs(y)*1e-10)
def blank(x):return x is None or x==''
def truth(x):return x is True or str(x).lower() in ('true','1','yes','是')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def has(text,*groups):return all(any(s.lower() in text.lower() for s in group) for group in groups)

def oracle():
    manifest=json.loads((INPUT/'source_manifest.json').read_text())['files']; originals=INPUT/'originals'
    hashes={f['filename']:sha(originals/f['filename']) for f in manifest}
    assert all(hashes[f['filename']]==f['sha256'] for f in manifest),'Baked public source mismatch'
    countries=json.loads((originals/'wb_countries.json').read_text())[1]; identities={r['id']:r['name'] for r in countries}
    indexes={}; loc={}; raw={}; counts={}; meta={}
    for role,code in zip(ROLES,CODES):
        meta[role]=json.loads((originals/('meta_'+code+'.json')).read_text())[1][0]
        assert meta[role]['id']==code
        file='wb_'+code+'.json'; records=json.loads((originals/file).read_text())[1]; index={}
        for i,r in enumerate(records):
            assert r['indicator']['id']==code
            key=(r['countryiso3code'],int(r['date']))
            if key[0] not in COUNTRIES or not 2000<=key[1]<=2023:continue
            assert key not in index,'Public duplicate key'
            index[key]=r['value'];loc[(key,role)]=file+'#/1/'+str(i);raw[(key,role)]=r
        indexes[role]=index; counts[file]={'read':len(records),'selected':len(index),'non_null':sum(r['value'] is not None for r in records)}
    expected={}
    for c in COUNTRIES:
        for year in range(2000,2024):
            key=(c,year);d={r:indexes[r].get(key) for r in ROLES}
            for r in ROLES:
                x=d[r]
                if x is not None:assert finite(x) and x>=0 and (r=='population' or x<=100)
            a,u,r,w,p=[d[s] for s in ROLES]
            d['gap']=None if u is None or r is None else u-r
            d['weighted']=None if any(x is None for x in (u,r,w)) else r+(u-r)*w/100
            d['residual']=None if a is None or d['weighted'] is None else a-d['weighted']
            d['unserved']=None if a is None or p is None else p*(100-a)/100
            for role in ROLES[:3]:
                old=indexes[role].get((c,year-1)) if year>2000 else None
                d[role+'_decline']=d[role] is not None and old is not None and d[role]<old
            expected[key]=d
    assert len(expected)==384
    return expected,raw,loc,counts,hashes,manifest,identities

ALIASES={
'iso3':['iso3','countryiso3code','countrycode','国家代码','国家iso3'], 'year':['year','date','年份','年'],
'country':['country','countryname','国家','国名'],
 'total':['total_pct','total','official_total','total_access','national_access_pct','总通电率','官方总率','总率'],
 'urban':['urban_pct','urban','urban_access','urban_access_pct','城市通电率','城市覆盖率'],
 'rural':['rural_pct','rural','rural_access','rural_access_pct','农村通电率','农村覆盖率'],
 'urban_share':['urban_share_pct','urban_share','urban_population_share','城镇人口占比','城镇人口份额'],
 'population':['population_people','population','total_population','总人口'],
 'gap':['gap_pp','urban_rural_gap','gap','城乡差距','城乡差距pp'],
 'weighted':['weighted_pct','weighted_total','weighted','加权核对值','加权总率'],
 'residual':['residual_pp','residual','reconciliation_residual','残差','核对残差'],
 'unserved':['unserved_people','unserved','unserved_estimate','estimated_unserved','未通电人数','未通电人数估计']}

def table(book,name):
    if book is None or name not in book.sheetnames:return {},{},None
    ws=book[name]; vals=list(ws.values)
    if not vals:return {},{},ws
    # A short title block is acceptable; identify a genuine country-year header.
    hi=next((i for i,row in enumerate(vals[:15]) if any(norm(x) in [norm(v) for v in ALIASES['year']] for x in row)),0)
    headers={norm(x):j for j,x in enumerate(vals[hi]) if x is not None}; mapping={}
    for role,aliases in ALIASES.items():
        for alias in aliases:
            if norm(alias) in headers:mapping[role]=headers[norm(alias)];break
    rows={}
    if 'iso3' in mapping and 'year' in mapping:
        for i,row in enumerate(vals[hi+1:],hi+2):
            try:key=(str(row[mapping['iso3']]).strip(),int(row[mapping['year']]))
            except (TypeError,ValueError,IndexError):continue
            if key in rows: rows[key]['duplicate']=True;continue
            rows[key]={'values':row,'row':i,'duplicate':False}
    return rows,{'semantic':mapping,'literal':headers},ws

def value(tab,key,col):
    rows,mapping,_=tab
    r=rows.get(key);j=mapping.get('semantic',{}).get(col)
    return r['values'][j] if r is not None and j is not None and j<len(r['values']) else None

def literal(tab,key,col):
    rows,mapping,_=tab;r=rows.get(key);j=mapping.get('literal',{}).get(norm(col))
    return r['values'][j] if r is not None and j is not None and j<len(r['values']) else None

def rowtext(tab,key):return ' '.join(str(x) for x in tab[0].get(key,{}).get('values',()) if x is not None)
def textbook(book):return '\n'.join(' '.join(str(v) for v in row if v is not None) for ws in book for row in ws.values) if book else ''
def loadbook(path):
    try:return openpyxl.load_workbook(path,data_only=True),None
    except (OSError,ValueError,KeyError,zipfile.BadZipFile,XMLSyntaxError) as exc:return None,str(exc)

def rebuild_process(command,env):
    def demote():
        os.setgroups([]);os.setgid(65534);os.setuid(65534)
    child=subprocess.Popen(command,cwd='/app/materials',env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,preexec_fn=demote,start_new_session=True)
    try:
        stdout,stderr=child.communicate(timeout=120)
    except subprocess.TimeoutExpired:
        import signal
        os.killpg(child.pid,signal.SIGKILL);stdout,stderr=child.communicate()
        stderr+='\nVerifier rebuild deadline exceeded (120 seconds)'
    return subprocess.CompletedProcess(command,child.returncode,stdout[-12000:],stderr[-12000:])

def evaluate(output_dir):
    checks=[];errors=[];out=Path('/app/out'); evidence_dir=Path(output_dir)
    try:
        expected,raw,loc,counts,hashes,manifest,identities=oracle()
        domain=set(expected)
        wb,wb_problem=loadbook(out/'electricity_access.xlsx');tabs={s:table(wb,s) for s in SHEETS}
        alltext=textbook(wb);readme='\n'.join(' '.join(str(v) for v in row if v is not None) for row in wb['ReadMe'].values) if wb and 'ReadMe' in wb.sheetnames else ''
        doc=None;docproblem='';pdf=None;pdfproblem=''
        try:doc=Document(out/'research_note.docx')
        except (OSError,ValueError,KeyError,zipfile.BadZipFile,PackageNotFoundError,XMLSyntaxError) as exc:docproblem=str(exc)
        doctext='' if doc is None else '\n'.join([p.text for p in doc.paragraphs]+[' '.join(c.text for c in r.cells) for t in doc.tables for r in t.rows])
        try:pdf=fitz.open(out/'research_note.pdf');pdftext='\n'.join(p.get_text() for p in pdf)
        except (OSError,ValueError,RuntimeError) as exc:pdfproblem=str(exc);pdftext=''
        combined=readme+'\n'+doctext
        observations=[]
        def score(n,good,total=1,details=None,global_gate=True):
            weight=WEIGHTS[n-1];fraction=good/total if total else 0;fraction=max(0,min(1,fraction)) if global_gate else 0
            pts=weight*fraction;rid=f'C03-R{n:02d}'
            checks.append({'id':rid,'rubric_id':rid,'max_points':weight,'points':pts,'category':'boundary' if n in (6,7,9,10,18) else 'normal','outcome':'passed' if pts==weight else 'failed','message':f'{good}/{total} public eligible objects correct; '+('global gate satisfied' if global_gate else 'global identity/closure gate failed'),'evidence':[{'artifact':'/app/out','aggregation':'Global gates are all-or-none; otherwise points = max_points * correct / eligible. Missing eligible objects count as incorrect.','numerator':good,'denominator':total,'global_gate':bool(global_gate),'observations':details or observations[-5:] or ['Required artifact absent']} ]})
        def ratio(sheet,fields,keys=None):
            tab=tabs[sheet];keys=list(domain if keys is None else keys); correct=0;bad=[]
            for key in keys:
                ok=key in tab[0] and not tab[0][key]['duplicate'] and all(same(value(tab,key,f),expected[key][f]) for f in fields)
                correct+=bool(ok)
                if not ok and len(bad)<5:bad.append({'key':key,'actual':{f:value(tab,key,f) for f in fields},'expected':{f:expected[key][f] for f in fields}})
            return correct,len(keys),{'sheet':sheet,'fields':fields,'mismatches':bad}
        def rr(n,sheet,fields,gate=True,keys=None,extra=None):
            good,total,info=ratio(sheet,fields,keys);score(n,good,total,[info]+(extra or []),gate)
        concept=has(combined,['reliability','可靠'],['affordability','可负担'],['not','不等于','不代表','不能'],['access','通电'])
        score(1,int(concept),details=[{'artifact':'ReadMe/research_note.docx','construct_excerpt':combined[:1400]}])
        # All official access values are independently joined; metadata definitions gate role identity.
        role_gate=all(code in alltext for code in CODES[:3]) and has(combined,['urban population','城市人口','城镇人口'],['rural population','农村人口'],['metadata','元数据'])
        rr(2,'CountryYear',['total','urban','rural'],role_gate)
        denominator_gate='SP.URB.TOTL.IN.ZS' in combined and has(combined,['same-year','same year','同年'],['total population','总人口'])
        rr(3,'TotalReconciliation',['urban_share','weighted'],denominator_gate)
        rr(4,'TotalReconciliation',['total','residual'])
        rr(5,'UnservedEstimate',['population','total','unserved'],has(combined,['derived estimate','推算','派生估计'],['same country/year','same-year','同年']))
        cy=tabs['CountryYear'];good=0;boundary=[]
        for key,d in expected.items():
            ok=key in cy[0]
            for role in ROLES[:3]:
                x=value(cy,key,role);ok=ok and same(x,d[role])
                flag=literal(cy,key,role+'_exact_100')
                if flag is not None:ok=ok and (blank(flag) if d[role] is None else (type(flag) is bool and flag==(d[role]==100)))
            good+=bool(ok)
        exact=[(k,r) for k,d in expected.items() for r in ROLES[:3] if d[r]==100]
        near=[(k,r) for k,d in expected.items() for r in ROLES[:3] if d[r] is not None and 99<d[r]<100]
        missing=[(k,r) for k,d in expected.items() for r in ROLES if d[r] is None]
        assert exact and near,'Snapshot boundary fixtures do not reach exact/near 100'
        score(6,good,384,[{'exact_100_count':len(exact),'near_100_count':len(near),'null_count':len(missing),'exact_sample':exact[:3],'near_sample':near[:3]}],has(combined,['exact','真实100'],['round','舍入','近100'],['missing','缺失']))
        cov=tabs['Coverage'];actual=set(cov[0]);n=len(domain & actual)
        score(7,n,384,[{'sheet':'Coverage','expected_domain':384,'observed_unique':len(actual),'missing':list(domain-actual)[:6],'extra':list(actual-domain)[:6]}],actual<=domain and all(not r['duplicate'] for r in cov[0].values()))
        negative=[k for k,d in expected.items() if d['gap'] is not None and d['gap']<0]
        negative_review=all(has(rowtext(tabs['UrbanRuralGap'],k),['negative','负','review','核查']) for k in negative)
        rr(8,'UrbanRuralGap',['urban','rural','gap'],has(alltext,['percentage points','百分点']) and negative_review,extra=[{'negative_keys':negative,'reviewed':negative_review}])
        declines=[(k,r) for k,d in expected.items() for r in ROLES[:3] if d[r+'_decline']]
        assert declines,'Decline fixture not reached'
        good=0
        for k,r in declines:
            flag=literal(cy,k,r+'_decline'); annotated=truth(flag) or has(rowtext(cy,k),['decline','回落','下降'])
            good+=bool(same(value(cy,k,r),expected[k][r]) and annotated)
        score(9,good,len(declines),[{'sheet':'CountryYear','declines':len(declines),'samples':declines[:5]}],has(combined,['not delet','not automatic','不自动','不删除','without altering','not deleted']))
        rr(10,'CountryYear',ROLES,keys=domain,extra=[{'endpoints':[2000,2023],'join':'Every country/year independently compared, not only terminal year'}])
        chart_ok=0;chart_obs=[]
        if (out/'electricity_access.xlsx').exists():
            try:
                with zipfile.ZipFile(out/'electricity_access.xlsx') as z:
                    charts=[z.read(n).decode() for n in z.namelist() if re.match(r'xl/charts/chart\d+\.xml$',n)]
                    for c in COUNTRIES:
                        urban=any(c in s and has(s,['urban','城市'],['rural','农村']) for s in charts)
                        residual=any(c in s and has(s,['residual','残差','reconciliation']) for s in charts)
                        chart_ok+=bool(urban and residual)
                        chart_obs.append({'country':c,'urban_rural_chart':urban,'residual_chart':residual})
            except zipfile.BadZipFile:pass
        score(11,chart_ok,16,[{'artifact':'electricity_access.xlsx','chart_observations':chart_obs}])
        # Check each current result row's citations by resolving actual Excel ranges.
        citations=re.findall(r"(CountryYear|UrbanRuralGap|TotalReconciliation|UnservedEstimate)!\$?([A-Z]+)\$?(\d+)(?::\$?([A-Z]+)\$?(\d+))?",doctext)
        citations_ok=0
        for s,a,r,b,end in citations:
            if wb and s in wb.sheetnames:
                r=int(r);end=int(end or r)
                if 2<=r<=end<=wb[s].max_row and openpyxl.utils.column_index_from_string(a)<=wb[s].max_column:citations_ok+=1
        code_year=all(c in doctext for c in CODES) and '2023' in doctext and '2000' in doctext
        score(12,int(citations_ok>0 and citations_ok==len(citations) and code_year),details=[{'artifact':'research_note.docx','resolved_cell_citations':citations_ok,'all_citations':len(citations),'indicator_year_presence':code_year}])
        layout=[]
        for name in SHEETS:
            ws=wb[name] if wb and name in wb.sheetnames else None
            layout.append(bool(ws is not None and ws.max_row>1 and ws.freeze_panes and ws.auto_filter.ref))
        score(13,sum(layout),len(SHEETS),[{'sheet_checks':dict(zip(SHEETS,layout)),'workbook_error':wb_problem}],has(readme,['percent','百分'],['missing','缺失']))
        formula_count=0;badformula=[];externals=[]
        if wb:
            try:
                fw=openpyxl.load_workbook(out/'electricity_access.xlsx',data_only=False)
                for ws in fw:
                    for row in ws:
                        for cell in row:
                            if cell.data_type=='f':
                                formula_count+=1
                                if '[' in str(cell.value) or cell.value.startswith('=WEBSERVICE'):externals.append(f'{ws.title}!{cell.coordinate}')
                            if cell.data_type=='e':badformula.append(f'{ws.title}!{cell.coordinate}')
                for ws in wb:
                    for row in ws:
                        for cell in row:
                            if cell.data_type=='e':badformula.append(f'{ws.title}!{cell.coordinate}')
            except (ValueError,KeyError,zipfile.BadZipFile):badformula.append('malformed OOXML')
        formula_numeric=all(ratio(s,f)[0]==384 for s,f in [('UrbanRuralGap',['gap']),('TotalReconciliation',['weighted','residual']),('UnservedEstimate',['unserved'])])
        trace=(formula_count>0 or has(readme,['CountryYear!'],['formula','公式']))
        score(14,int(trace and formula_numeric and not badformula and not externals),details=[{'cached_numeric_closure':formula_numeric,'formula_count':formula_count,'errors':badformula[:10],'private_external_formulas':externals[:10],'script_cell_mapping':readme[-1400:]}])
        result_tables=0;result_match=0;result_eligible=0
        if doc:
            for t in doc.tables:
                for row in t.rows[1:]:
                    cells=[c.text for c in row.cells]
                    if not cells or cells[0].strip() not in COUNTRIES:continue
                    c=cells[0].strip();d=expected[c,2023]
                    h=' '.join(c.text for c in t.rows[0].cells).lower()
                    fields=['total','urban','rural'] if 'total' in h or '总率' in h else ['gap','residual','unserved']
                    hit=0
                    for text,f in zip(cells[1:4],fields):
                        if d[f] is None:ok=has(text,['missing','缺失','—'])
                        else:
                            try:ok=abs(float(text.replace(',','').replace('%',''))-d[f])<=max(.000001,abs(d[f])*1e-8)
                            except ValueError:ok=False
                        hit+=bool(ok);result_eligible+=1
                    result_match+=hit
                if len(t.rows)>2 and any(c.text.strip() in COUNTRIES for row in t.rows[1:] for c in row.cells[:1]):result_tables+=1
        report_gate=has(doctext,['research question','研究问题'],['World Bank','世界银行','WDI'],['limitation','限制'],['missing','缺失'],['derived','推算'],['no','not','不']) and all(c in doctext for c in COUNTRIES)
        score(15,result_match,max(96,result_eligible),[{'artifact':'research_note.docx','tables_with_current_country_results':result_tables,'matching_table_cells':result_match,'eligible_cells':max(96,result_eligible),'parse_error':docproblem}],report_gate and result_tables>=2)
        # PDF fidelity: compare independently exported current DOCX, searchable numbers and object bounds.
        pdf_ok=False;fidelity={};geometry=True
        if doc and pdf:
            export=Path(tempfile.mkdtemp(prefix='c03-print-'));export.chmod(0o755)
            source=export/'research_note.docx';shutil.copyfile(out/'research_note.docx',source);source.chmod(0o644)
            cmd=['libreoffice','-env:UserInstallation=file://'+str(export/'profile'),'--headless','--convert-to','pdf','--outdir',str(export),str(source)]
            # Root export must not create shared LibreOffice/font caches under the
            # verifier's private 077 umask; later public rebuilds run as nobody.
            pr=subprocess.run(cmd,capture_output=True,text=True,timeout=80,umask=0o022)
            if pr.returncode or not (export/'research_note.pdf').exists():raise RuntimeError('Verifier DOCX conversion failed: '+repr((cmd,pr.returncode,pr.stdout[-1000:],pr.stderr[-1000:])))
            printed=fitz.open(export/'research_note.pdf');printtext='\n'.join(p.get_text() for p in printed)
            tokens=lambda t:Counter(re.findall(r'[\w.%-]+',t.lower()))
            a=tokens(pdftext);b=tokens(printtext);overlap=sum((a&b).values());den=max(sum(a.values()),sum(b.values()),1)
            for page in pdf:
                for word in page.get_text('words'):
                    if word[0]<-1 or word[1]<-1 or word[2]>page.rect.width+1 or word[3]>page.rect.height+1:geometry=False
                for image in page.get_images():
                    for rect in page.get_image_rects(image[0]):
                        if not page.rect.contains(rect):geometry=False
            pdf_ok=overlap/den>.995 and len(pdftext)>1000 and geometry
            fidelity={'pages':len(pdf),'reexport_pages':len(printed),'matching_tokens':overlap,'token_denominator':den,'text_object_bounds':geometry,'searchable_characters':len(pdftext),'conversion_exit':pr.returncode}
        score(16,int(pdf_ok),details=[{'artifact':'research_note.pdf','fidelity':fidelity,'parse_error':pdfproblem}])
        # Clean-data provenance independently verifies every requested component and original key.
        clean=[];cleanerr=''
        if (out/'clean_data.csv').exists():
            try:
                with (out/'clean_data.csv').open(encoding='utf-8-sig',newline='') as f:clean=list(csv.DictReader(f))
            except (OSError,UnicodeError,csv.Error) as exc:cleanerr=str(exc)
        elif (out/'clean_data.parquet').exists():
            try:
                import pandas as pd
                clean=pd.read_parquet(out/'clean_data.parquet').to_dict('records')
            except (OSError,ValueError) as exc:cleanerr=str(exc)
        cleanmap={};clean_duplicates=False
        for row in clean:
            try:k=(str(row.get('iso3',row.get('countryiso3code',''))),int(row.get('year',row.get('date',0))));code=row.get('indicator',row.get('indicator_id',''));role=ROLES[CODES.index(code)]
            except (ValueError,TypeError):continue
            if (k,role) in cleanmap:clean_duplicates=True
            cleanmap[k,role]=row
        good=0;statusgood=0;cleanbad=[]
        for k,d in expected.items():
            for role in ROLES:
                row=cleanmap.get((k,role),{});r=raw.get((k,role));v=None if r is None else r['value'];numeric=row.get('value');rawval=row.get('raw_value')
                def parsed(x):
                    if blank(x):return None
                    try:return float(x)
                    except (TypeError,ValueError):return float('nan')
                numeric=parsed(numeric);rawval=parsed(rawval)
                origin=row.get('source_file','')==('wb_'+CODES[ROLES.index(role)]+'.json') and bool(row.get('source_locator'))==bool(r)
                keyok=all(x in str(row.get('raw_key','')) for x in [k[0],str(k[1]),CODES[ROLES.index(role)]])
                ok=same(numeric,v) and same(rawval,v) and origin and keyok
                if r and row.get('raw_record'):
                    try:ok=ok and json.loads(row['raw_record'])==r
                    except (ValueError,TypeError):ok=False
                good+=bool(ok)
                expected_status='source_missing' if v is None else 'obtained'
                statusgood+=bool(row.get('status')==expected_status and truth(row.get('record_present'))==(r is not None))
                if not ok and len(cleanbad)<5:cleanbad.append({'key':k,'role':role,'row':row})
        provenance_gate=not clean_duplicates and len(cleanmap)==1920 and len(clean)==1920
        score(17,good,1920,[{'artifact':'clean_data.csv/parquet','matched_originals':good,'rows':len(clean),'duplicate':clean_duplicates,'samples':cleanbad,'parse_error':cleanerr}],provenance_gate)
        audit={};audit_error=''
        try:audit=json.loads((out/'audit.json').read_text())
        except (OSError,ValueError,UnicodeError) as exc:audit_error=str(exc)
        if not isinstance(audit,dict):audit_error='audit.json must be a JSON object';audit={}
        for key in ('source_sha256','reads','invariants','pdf_conversion'):
            if not isinstance(audit.get(key,{}),dict):audit_error+='; malformed '+key;audit[key]={}
        if not isinstance(audit.get('files',[]),list):audit_error+='; malformed inventory';audit['files']=[]
        source_rows=[]
        if wb and 'Sources' in wb.sheetnames:source_rows=[' '.join(str(x) for x in row if x is not None) for row in wb['Sources'].values]
        sources_good=sum(any(f['filename'] in row and hashes[f['filename']] in row and f['upstream_url'] in row and f['retrieved_at_utc'] in row for row in source_rows) for f in manifest)
        sourcehash=audit.get('source_sha256',{})
        hashes_ok=all(sourcehash.get(f)==h for f,h in hashes.items())
        # All four status classes must be explained, even if no parse failures occur in this snapshot.
        status_gate=has(combined,['source_missing','源缺失'],['parse_failure','parse failure','解析失败'],['incomparable','不可比'],['obtained','取得'])
        score(18,int(statusgood==1920 and sources_good==11 and hashes_ok and set(cov[0])==domain),details=[{'clean_status_matches':statusgood,'source_rows_with_url_timestamp_hash':sources_good,'hashes_match':hashes_ok,'audit_error':audit_error,'four_status_classes_documented':status_gate}],global_gate=status_gate)
        # Rebuild against originals in a fresh writable output, preserving delivered artifacts privately.
        rebuild_ok=False;rebuild_obs={};boundary_ok=False
        script=Path('/app/submission/run.sh')
        if script.is_file():
            scratch=Path(tempfile.mkdtemp(prefix='c03-rebuild-'));scratch.chmod(0o755)
            code=scratch/'submission';shutil.copytree('/app/submission',code,symlinks=False)
            for p in [code,*code.rglob('*')]:
                os.chown(p,65534,65534);p.chmod(0o755 if p.is_dir() or p.name.endswith('.sh') else 0o644)
            saved=scratch/'delivered';shutil.move(str(out),str(saved));out.mkdir();out.chmod(0o777)
            saved.chmod(0o700)
            cache=scratch/'home';cache.mkdir();os.chown(cache,65534,65534);cache.chmod(0o755)
            child_env={'PATH':'/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin','LANG':'C.UTF-8','LC_ALL':'C.UTF-8','PYTHONPATH':'/opt/research-python:/opt/pdf-engine','HOME':str(cache),'TMPDIR':'/tmp','MPLCONFIGDIR':str(cache/'mpl'),'XDG_CACHE_HOME':str(cache/'cache'),'XDG_CONFIG_HOME':str(cache/'config'),'USER':'nobody','LOGNAME':'nobody','SAL_USE_VCLPLUGIN':'svp','PYTHONDONTWRITEBYTECODE':'1'}
            try:
                command=['/bin/bash','-c','umask 022; exec /bin/bash "$1"','c03-rebuild',str(code/'run.sh')]
                result=rebuild_process(command,child_env)
                rw,rerr=loadbook(out/'electricity_access.xlsx');rt=table(rw,'CountryYear')
                required=['electricity_access.xlsx','research_note.docx','research_note.pdf','audit.json']
                rebuild_good=sum(k in rt[0] and all(same(value(rt,k,r),d[r]) for r in ROLES+['gap','weighted','residual','unserved']) for k,d in expected.items())
                endpoint=[k for k in expected if k[1] in (2000,2023)]
                boundary_ok=all(k in rt[0] and all(same(value(rt,k,r),expected[k][r]) for r in ROLES) for k in endpoint)
                boundary_ok=boundary_ok and all(same(value(rt,k,r),expected[k][r]) for k,r in exact[:3]+near[:3]+missing[:3])
                rebuild_ok=result.returncode==0 and rebuild_good==384 and all((out/f).stat().st_size>0 for f in required if (out/f).exists()) and all((out/f).is_file() for f in required) and ((out/'clean_data.csv').is_file() or (out/'clean_data.parquet').is_file())
                rebuild_obs={'command':result.args,'exit_code':result.returncode,'stdout':result.stdout[-12000:],'stderr':result.stderr[-12000:],'correct_country_years':rebuild_good,'required_files':{f:(out/f).exists() for f in required},'endpoint_count':len(endpoint),'boundary_check':boundary_ok,'workbook_parse_error':rerr}
            except CandidateFailure as exc:rebuild_obs={'command':['/bin/bash',str(code/'run.sh')],'candidate_failure':str(exc)}
            finally:
                if out.exists():shutil.rmtree(out)
                shutil.move(str(saved),str(out))
        else:rebuild_obs={'missing':'/app/submission/run.sh'}
        score(19,int(rebuild_ok),details=[rebuild_obs])
        # Audit truth is compared with actual bytes, read counts and independently checked joins.
        read_counts=audit.get('reads',{});read_good=0
        for f,expected_counts in counts.items():
            actual_counts=read_counts.get(f,{})
            if not isinstance(actual_counts,dict):actual_counts={}
            read_good+=all(actual_counts.get(key)==v for key,v in expected_counts.items()) and actual_counts.get('outside_domain')==expected_counts['read']-expected_counts['selected']
        inventory=audit.get('files',[]);inventory_good=bool(inventory)
        for entry in inventory:
            if not isinstance(entry,dict):inventory_good=False;continue
            p=out/str(entry.get('filename',''))
            inventory_good=inventory_good and p.is_file() and entry.get('bytes')==p.stat().st_size and entry.get('sha256')==sha(p)
        inv=audit.get('invariants',{});join_ok=audit.get('unique_keys')==1920 and audit.get('country_year_unique')==384 and inv.get('selected_plus_excluded_equals_read') is True
        exec_ok=bool(audit.get('started_utc')) and bool(audit.get('finished_utc')) and finite(audit.get('duration_sec')) and audit.get('duration_sec',0)>0 and audit.get('pdf_conversion',{}).get('exit_code')==0
        score(20,int(read_good==5 and inventory_good and join_ok and exec_ok and ratio('CountryYear',ROLES)[0]==384),details=[{'audit_file':'audit.json','correct_source_read_accounts':read_good,'required_read_accounts':5,'inventory_actual_hash_match':inventory_good,'join_cardinality':join_ok,'actual_execution_fields':exec_ok}])
        # Meaningful negatives are verified on actual independent comparison logic, not new rubric IDs.
        normal_ok=ratio('TotalReconciliation',['weighted','residual'])[0]==384
        negative_comparator=(not same(None,100) and not same(99.999,100) and not same(True,1) and not same(float('nan'),0))
        empty_tab=table(None,'CountryYear');negative_comparator=negative_comparator and value(empty_tab,('BGD',2000),'total') is None
        checks.extend([
            {'id':'diagnostic-normal-rebuild','category':'normal','outcome':'passed' if rebuild_ok and normal_ok else 'failed','message':'Re-executed public run.sh on full real domain; checked all derived values','evidence':[rebuild_obs]},
            {'id':'diagnostic-boundary-rebuild','category':'boundary','outcome':'passed' if boundary_ok else 'failed','message':'Actual run includes both year endpoints, exact-100 and near-100 records, and snapshot nulls where present','evidence':[{'exact':exact[:3],'near':near[:3],'missing':missing[:3],'reached_boundary':boundary_ok}]},
            {'id':'diagnostic-invalid-values','category':'invalid','outcome':'passed' if negative_comparator else 'failed','message':'Reject missing, bool-as-number, nonfinite and rounded-to-100 value mutations; empty submission earns explicit failed checks','evidence':[{'missing_vs_100':same(None,100),'near_vs_100':same(99.999,100),'boolean_vs_number':same(True,1),'nan_vs_zero':same(float('nan'),0)}]}
        ])
        (evidence_dir/'c03-observations.json').write_text(json.dumps({'scored':checks[:20],'rebuild':rebuild_obs},ensure_ascii=False,indent=2))
    except Exception as exc:
        errors.append({'error':type(exc).__name__+': '+str(exc),'traceback':traceback.format_exc(limit=12)})
    return {'checks':checks,'errors':errors}
