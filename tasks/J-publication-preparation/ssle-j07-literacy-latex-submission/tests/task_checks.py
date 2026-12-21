"""Independent public-input oracle; no reference implementation imports."""
from pathlib import Path
import collections, hashlib, json, math, os, re, shutil, subprocess, tempfile, traceback, unicodedata, zipfile
from lxml import etree as ET
import pymupdf as fitz

WEIGHTS=[8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]
INPUTS=Path('/tests/inputs')
W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
M='http://schemas.openxmlformats.org/officeDocument/2006/math'
NS={'w':W,'m':M}

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(s):
    s=unicodedata.normalize('NFKC',s).replace('\u00ad','').replace('−','-').replace('–','-').replace('—','-')
    return re.sub(r'[^\w]', '', s).lower()

def cellnorm(s):
    s=unicodedata.normalize('NFKC',s).replace('\u00ad','').replace('−','-').replace('–','-').replace('—','-')
    # Ignore typography/whitespace, never signs, decimals, parentheses, stars or precision.
    return re.sub(r'[\s\x22\x27“”‘’]','',s).lower().replace('``','')

def tex_tables(project):
    def group(s,pos):
        while pos<len(s) and s[pos].isspace():pos+=1
        if pos>=len(s) or s[pos]!='{':raise ValueError('expected TeX group: '+s[pos:pos+60])
        start=pos+1;depth=1;pos+=1
        while pos<len(s):
            if s[pos]=='\\':pos+=2;continue
            if s[pos]=='{':depth+=1
            if s[pos]=='}':
                depth-=1
                if not depth:return s[start:pos],pos+1
            pos+=1
        raise ValueError('unbalanced table group')
    def split(s,separator):
        ans=[];start=0;depth=0;i=0
        while i<len(s):
            if depth==0 and s.startswith(separator,i):
                ans.append(s[start:i]);i+=len(separator);start=i;continue
            if s[i]=='\\':i+=2;continue
            if s[i]=='{':depth+=1
            elif s[i]=='}':depth-=1
            i+=1
        ans.append(s[start:]);return ans
    def text(s):
        s=re.sub(r'\\begin\{minipage\}(?:\[[^\]]*\])?\{[^}]*\}','',s)
        s=re.sub(r'\\end\{minipage\}|\\raggedright|\\arraybackslash','',s)
        s=s.replace('\\-','').replace('~',' ')
        s=s.replace('---','—').replace('--','–')
        s=re.sub(r'\\([%&#_$])',r'\1',s)
        s=re.sub(r'\\(?:textbf|textit|emph|textsuperscript|textsubscript|mathrm|mathit)\s*','',s)
        s=s.replace('\\(', '').replace('\\)','').replace('\\beta','β').replace('\\varepsilon','ε')
        s=s.replace('\\textless','<').replace('\\textgreater','>').replace('\\&','&')
        s=re.sub(r'\\(?:newline|linebreak)\b|\\\\',' ',s)
        if re.search(r'\\[A-Za-z]+',s):raise ValueError('unsupported table text macro '+s[:160])
        return cellnorm(s.replace('{','').replace('}',''))
    def cell(s):
        rs=cs=1;s=s.strip()
        while s.startswith('\\multicolumn') or s.startswith('\\multirow'):
            command=re.match(r'\\(multicolumn|multirow)',s)[1];pos=len(command)+1
            a,pos=group(s,pos);b,pos=group(s,pos);c,pos=group(s,pos)
            if command=='multicolumn':cs=int(a)
            else:rs=int(a)
            s=c+s[pos:]
        return rs,cs,text(s)
    def expand(path,seen):
        if path in seen:raise ValueError('recursive TeX input')
        s=path.read_text()
        def include(m):
            p=path.parent/m[1]
            if not p.suffix:p=p.with_suffix('.tex')
            if not p.resolve().is_relative_to(project.resolve()):raise ValueError('input outside project')
            return expand(p,seen|{path})
        return re.sub(r'\\(?:input|include)\{([^}]+)\}',include,s)
    source=expand(project/'main.tex',set());ans=[]
    source=re.sub(r'(?<!\\)%[^\n]*','',source)
    for match in re.finditer(r'\\begin\{(longtable|tabular)\}(.*?)\\end\{\1\}',source,re.S):
        s=match[2].lstrip()
        if s.startswith('['):s=s[s.index(']')+1:].lstrip()
        spec,pos=group(s,0);s=s[pos:]
        # Count columns by top-level alignment spec, ignoring nested paragraph widths.
        depth=0;ncols=0
        for ch in spec:
            if ch=='{':depth+=1
            elif ch=='}':depth-=1
            elif depth==0 and ch in 'lcrpmb':ncols+=1
        s=re.sub(r'\\caption(?:\[[^\]]*\])?',lambda m:'\\caption',s)
        if '\\caption' in s:
            pos=s.index('\\caption');_,end=group(s,pos+8);s=s[:pos]+s[end:]
            s=re.sub(r'\\label\{[^}]*\}','',s);s=s.replace('\\tabularnewline','',1)
        if '\\endfirsthead' in s and '\\endhead' in s:
            start=s.index('\\endfirsthead');end=s.index('\\endhead')+len('\\endhead');s=s[:start]+s[end:]
        s=re.sub(r'\\(?:toprule|midrule|bottomrule)(?:\[[^\]]*\])?|\\noalign\{[^}]*\}|\\end(?:lastfoot|foot|head)','',s)
        occupied={};cells=[]
        for row,line in enumerate(split(s,'\\\\')[:-1]):
            parts=split(line,'&');col=0
            for part in parts:
                while occupied.get(col,0)>row:
                    # Covered columns have an explicit empty placeholder unless the entire row is empty.
                    col+=1
                    if not part.strip():break
                else:
                    rs,cs,value=cell(part);cells.append((rs,cs,value))
                    for c in range(col,col+cs):occupied[c]=row+rs
                    col+=cs
                    continue
                continue
            # Pandoc emits omitted trailing empty uncovered cells in blank continuation rows.
            while col<ncols:
                if occupied.get(col,0)<=row:cells.append((1,1,''))
                col+=1
        ans.append(cells)
    return ans
def walk(x,kind):
    found=[]
    if isinstance(x,dict):
        if x.get('t')==kind:found.append(x)
        for v in x.values():found+=walk(v,kind)
    elif isinstance(x,list):
        for v in x:found+=walk(v,kind)
    return found

def plain(x):
    if isinstance(x,dict):
        if x.get('t')=='Str':return x['c']
        if x.get('t') in ['Space','SoftBreak','LineBreak']:return ' '
        if x.get('t')=='Math':return x['c'][1]
        return ''.join(plain(v) for v in x.values() if isinstance(v,(dict,list)))
    if isinstance(x,list):return ''.join(map(plain,x))
    return ''

def demote():
    os.setgroups([]);os.setgid(65534);os.setuid(65534)

def execute(args,cwd,timeout=110,untrusted=True):
    try:
        p=subprocess.run([str(x) for x in args],cwd=cwd,capture_output=True,text=True,timeout=timeout,
            env={'PATH':'/usr/bin:/bin','HOME':str(cwd),'TMPDIR':str(cwd),'LANG':'C.UTF-8','PYTHONPATH':'/opt/pdf-engine'},
            preexec_fn=demote if untrusted and os.geteuid()==0 else None)
        return {'command':list(map(str,args)),'cwd':str(cwd),'code':p.returncode,'stdout':p.stdout[-24000:],'stderr':p.stderr[-6000:]}
    except subprocess.TimeoutExpired as e:
        return {'command':list(map(str,args)),'cwd':str(cwd),'code':-999,'stdout':str(e.stdout)[-4000:],'stderr':'timeout '+str(e.stderr)[-2000:]}

def grant(root):
    for p in [root]+list(root.rglob('*')):
        if p.is_symlink():raise ValueError('symlink not permitted in scratch')
        os.chmod(p,0o755 if p.is_dir() else 0o644)
        if os.geteuid()==0:os.chown(p,65534,65534)

def parse_docx(path):
    with zipfile.ZipFile(path) as z:
        root=ET.fromstring(z.read('word/document.xml'))
        paragraphs=[''.join(p.xpath('.//w:t/text()',namespaces=NS)) for p in root.xpath('./w:body/w:p',namespaces=NS)]
        tables=[]
        for t in root.xpath('//w:tbl',namespaces=NS):
            cells=[''.join(c.xpath('.//w:t/text()',namespaces=NS)) for c in t.xpath('./w:tr/w:tc',namespaces=NS)]
            tables.append({'cells':cells,'spans':t.xpath('.//w:gridSpan/@w:val',namespaces=NS),'merges':t.xpath('.//w:vMerge/@w:val',namespaces=NS)})
        maths=[''.join(x.xpath('.//m:t/text()',namespaces=NS)) for x in root.xpath('//m:oMath',namespaces=NS)]
        images={n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist() if n.startswith('word/media/')}
        return {'paragraphs':paragraphs,'tables':tables,'maths':maths,'images':images}

def labels(project):
    s=(project/'main.aux').read_text(errors='replace') if (project/'main.aux').exists() else ''
    return {m[1]:{'value':m[2],'page':int(m[3]),'target':m[4]} for m in re.finditer(r'\\newlabel\{([^}]+)\}\{\{([^}]*)\}\{(\d+)\}\{[^}]*\}\{([^}]*)\}',s)}

def observation(pdf):
    try:
        with fitz.open(pdf) as d:
            return {'text':[p.get_text() for p in d],'render':[hashlib.sha256(p.get_pixmap(alpha=False).samples).hexdigest() for p in d],
                'links':[{'page':p.number+1,'to_page':x.get('page',-2)+1,'target':x.get('nameddest'),'to':list(x['to']) if 'to' in x else None} for p in d for x in p.get_links() if x.get('kind') in [fitz.LINK_GOTO,fitz.LINK_NAMED]],
                'geometry':[[p.rect.width,p.rect.height] for p in d],
                'spans':[[s for b in p.get_text('dict')['blocks'] if 'lines' in b for l in b['lines'] for s in l['spans']] for p in d]}
    except (RuntimeError,ValueError,fitz.FileDataError,fitz.EmptyFileError):return None

def table_cells(ast):
    tables=walk(ast,'Table');ans=[]
    for table in tables:
        # Pandoc table cells are [attr,alignment,rowspan,colspan,blocks].
        cells=[]
        def rec(v):
            if isinstance(v,list):
                if len(v)==5 and isinstance(v[2],int) and isinstance(v[3],int) and isinstance(v[4],list):
                    cells.append((v[2],v[3],cellnorm(plain(v[4]))));return
                for q in v:rec(q)
            elif isinstance(v,dict):
                for q in v.values():rec(q)
        rec(table['c']);ans.append(cells)
    return ans

def readjson(p):
    try:return json.loads(p.read_text())
    except (OSError,ValueError):return None

def _evaluate_original(output_dir):
    checks=[];errors=[];out=Path('/app/out');project=out/'latex';submission=Path('/app/submission');logdir=Path(output_dir);logdir.mkdir(parents=True,exist_ok=True)
    results={};evidence={};runs=[]
    def score(n,ok,total=1,details=''):
        results[n]=(ok,total);evidence[n]=[{'observations':details,'numerator':ok,'denominator':total,'aggregation':'All required objects proportional; global namespace and closure all-or-nothing.'}]
    def ast(path,where,untrusted):
        r=execute(['pandoc',path,'-t','json','--wrap=none','-o',where/'parsed.json'],where,80,untrusted);runs.append(r)
        return readjson(where/'parsed.json') if r['code']==0 else None
    try:
        public={n:parse_docx(INPUTS/n) for n in ['manuscript.docx','supplement_B.docx','supplement.docx']}
        assert len(public['manuscript.docx']['tables'])==9,'public fixture does not contain nine tables'
        assert len(public['supplement_B.docx']['tables'])==len(public['supplement.docx']['tables'])==1,'supplement fixture table count'
        assert public['manuscript.docx']['maths'] and public['supplement_B.docx']['maths'],'native main/B math fixture absent'
        assert not public['supplement.docx']['maths'],'original supplement is a table-only extract'
        # Validate deliberate duplicate local headings and table numbers from actual input.
        assert any('Supplementary production copy' in p for p in public['supplement.docx']['paragraphs'])
        assert any('Supplementary production copy' in p for p in public['supplement_B.docx']['paragraphs'])
        with tempfile.TemporaryDirectory(prefix='independent-native-') as tmp:
            scratch=Path(tmp);os.chmod(scratch,0o755)
            trusted={}
            for i,n in enumerate(public):
                td=scratch/f'trusted-{i}';td.mkdir();trusted[n]=ast(INPUTS/n,td,False)
                if trusted[n] is None:raise RuntimeError('Public fixture pandoc parser failed: '+str(runs[-1]))
            delivered=observation(out/'article.pdf') if (out/'article.pdf').is_file() else None
            pdftext='\n'.join(re.sub(r'\n\d+\s*$', '',t) for t in delivered['text']) if delivered else '';npdf=norm(pdftext)
            # Content is checked per original paragraph, tables separately; variable table numbers are not text loss.
            paras=[p for p in public['manuscript.docx']['paragraphs'] if p.strip() and not re.match(r'^Table\s*\d',p)]
            references=False;body=[];refs=[]
            for p in paras:
                if p.strip()=='References':references=True
                (refs if references else body).append(p)
            def content_present(p):
                # Dynamic ranges/lists must be evaluated by stable identities; strip only displayed table refs.
                def normalized_refs(t):
                    return norm(re.sub(r'\bTables?\s+\d+(?:\s*(?:[–-]+|and)\s*\d+)?','Table',t))
                return normalized_refs(p) in normalized_refs(pdftext)
            score(1,sum(content_present(p) for p in body),len(body),{'missing_paragraphs':[p[:150] for p in body if not content_present(p)],'file':'article.pdf'})
            score(15,sum(norm(p) in npdf for p in refs),len(refs),{'missing_references':[p[:160] for p in refs if norm(p) not in npdf]})
            # Keep checking delivered files even when build fails.
            reports={name:readjson(out/(name+'.json')) for name in ['execution_report','decisions','resolution_audit','editorial_engineering','relocation_report']}
            texfiles=list(project.rglob('*.tex')) if project.exists() else []
            texts={p.name:p.read_text(errors='replace') for p in texfiles};full='\n'.join(texts.values());main=texts.get('main.tex','')
            active_names=['main.tex','supplement_1.tex','supplement_2.tex'];active='\n'.join(texts.get(n,'') for n in active_names)
            labelnames=re.findall(r'\\label\{([^}]+)\}',active);refnames=re.findall(r'\\(?:ref|pageref)\{([^}]+)\}',active)
            scope_ok=len(labelnames)==len(set(labelnames)) and all(x in labelnames for x in refnames) and all(n in texts for n in active_names)
            # Normal and boundary builds execute the actual public candidate entry point under UID 65534.
            built=[]
            for slot in ['normal-short','boundary-long-path','boundary-page','boundary-table']:
                dest=scratch/slot/'project';dest.parent.mkdir()
                if project.is_dir() and (project/'build.sh').is_file() and not any(p.is_symlink() for p in project.rglob('*')):
                    shutil.copytree(project,dest)
                    for f in dest.rglob('*'):
                        if f.is_file() and (f.suffix in ['.pdf','.aux','.log','.out','.toc','.fls','.fdb_latexmk'] or f.name=='build.log'):f.unlink()
                    mf=dest/'main.tex'
                    if mf.is_file():
                        s=mf.read_text()
                        if slot=='boundary-page':s=s.replace('\\appendix','\\clearpage\\null\\newpage\n\\appendix',1)
                        if slot=='boundary-table':s=s.replace('\\begin{document}','\\begin{document}\n\\begin{table}[h]\\centering Editorial probe, not scientific.\\caption{Editorial test}\\label{editorial:independent}\\end{table}\n',1)
                        mf.write_text(s)
                    grant(dest.parent)
                    r=execute(['sh','build.sh'],dest);runs.append(r)
                    obs=observation(dest/'main.pdf') if r['code']==0 and (dest/'main.pdf').is_file() else None
                    built.append({'run':r,'obs':obs,'labels':labels(dest),'dir':dest})
                else:built.append({'run':{'code':-1,'stderr':'missing project/build.sh or unsafe links'},'obs':None,'labels':{},'dir':dest})
            base,second,page,table=built;good=bool(base['obs']);lab=base['labels']
            candidate_ast=None
            if good:
                candidate_ast=ast(base['dir']/'main.tex',base['dir'],True)
            main_tables=tex_tables(base['dir']) if candidate_ast else []
            expected_tables=table_cells(trusted['manuscript.docx'])
            (logdir/'table-parser-observations.json').write_text(json.dumps({'expected':expected_tables,'actual':main_tables,'expected_supplements':{n:table_cells(trusted[n]) for n in ['supplement_B.docx','supplement.docx']}},indent=2))
            # Exact normalized native cell contents plus row/column spans, no numeric tolerance for stated precision.
            matching=[]
            for expected in expected_tables:
                matching.append(any(expected==t for t in main_tables))
            score(9,sum(matching),9,{'native_tables':9,'matched':matching,'method':'independent public OOXML/Pandoc AST expected cells versus balanced delivered TeX cell/grid parsing; exact signs/precision/spans'})
            math_expected=[re.sub(r'[\s{}]','',x['c'][1]) for x in walk(trusted['manuscript.docx'],'Math')]
            math_actual=[re.sub(r'[\s{}]','',x['c'][1]) for x in walk(candidate_ast,'Math')] if candidate_ast else []
            score(2,sum(x in math_actual for x in math_expected),len(math_expected),{'math_objects_expected':len(math_expected),'missing':[x for x in math_expected if x not in math_actual]})
            appendix_matches=[]
            for i,name in enumerate(['supplement_B.docx','supplement.docx'],1):
                expected=table_cells(trusted[name]);actual=main_tables[9+i-1:9+i]
                appendix_matches.append(bool(expected and actual==expected))
            order_ok='supplement_1.tex' in main and 'supplement_2.tex' in main and main.index('supplement_1.tex')<main.index('supplement_2.tex')
            appendix_labels=[(k,v) for k,v in lab.items() if k not in ['editorial:independent'] and v['value'] in ['A1','B1']]
            score(3,int(scope_ok and order_ok and all(appendix_matches) and {v['value'] for k,v in appendix_labels}=={'A1','B1'}),details={'labels':lab,'unique_labels':scope_ok,'assembly_table_match':appendix_matches})
            score(5,int(appendix_matches[1])+int('editorial' in texts.get('supplement_2.tex','').lower()),2,{'supplement.docx_table':appendix_matches[1],'editorial_credit': 'editorial' in texts.get('supplement_2.tex','').lower()})
            scientific={k:v for k,v in lab.items() if v['value'] in [str(i) for i in range(1,10)] and k in re.findall(r'\\caption\{[^\n]*?\\label\{([^}]+)\}',main)}
            live=[k for k in scientific if re.search(r'\\ref\{'+re.escape(k)+r'\}',main)]
            # A source can refer to a range through two live endpoints, not necessarily every table individually.
            raw_refs=re.findall(r'(?<!caption\{)\bTables?\s+(?:~)?\d+',main)
            score(4,int(len(scientific)==9 and bool(live) and not raw_refs and set(refnames)<=set(labelnames)),details={'scientific_table_labels':scientific,'live_targets':live,'hardcoded_refs':raw_refs})
            page_refs=re.findall(r'\\pageref\{([^}]+)\}',main)
            def lands(obs,key,labels_):
                return bool(obs and key in labels_ and any(x['to_page']==labels_[key]['page'] and (x['target'] is None or x['target']==labels_[key]['target']) for x in obs['links']))
            page_ok=[]
            for key in page_refs:
                page_ok.append(key in lab and key in page['labels'] and page['labels'][key]['page']==lab[key]['page']+1 and lands(base['obs'],key,lab) and lands(page['obs'],key,page['labels']))
            stable=all(page['labels'].get(k,{}).get('value')==v['value'] for k,v in scientific.items())
            score(6,int(len(set(page_refs))==2 and all(page_ok) and stable),details={'pageref_keys':page_refs,'before':lab,'after':page['labels'],'click_landing_page_checks':page_ok,'main_values_stable':stable})
            shifted=[k for k,v in scientific.items() if table['labels'].get(k,{}).get('value')==str(int(v['value'])+1)]
            score(7,len(shifted),9,{'independent_editorial_table_run':table['run'],'shifted_identities':shifted,'scientific_source_unchanged':good and all((base['dir']/n).read_bytes()==(table['dir']/n).read_bytes() for n in ['supplement_1.tex','supplement_2.tex'])})
            two=bool(base['obs'] and second['obs'])
            score(8,int(two and all(appendix_matches)),details={'fresh_builds':[x['run'] for x in built[:2]],'both_supplements':appendix_matches})
            score(11,int(good and all(n in texts for n in active_names) and (submission/'run.sh').is_file()),details={'build_result':base['run'],'native_source_entrypoint':str(submission/'run.sh'),'files':list(texts)})
            logs=[]
            for b in built[:2]:
                log=b['dir']/'main.log';logs.append(log.read_text(errors='replace') if log.exists() else '')
            bad=[re.findall(r'(?:undefined references|multiply defined|Missing character:)[^\n]*',s) for s in logs]
            score(12,int(two and not any(bad)),details={'final_warning_matches':bad,'logs':[str(b['dir']/'main.log') for b in built[:2]]})
            equal=two and base['obs']['text']==second['obs']['text'] and base['obs']['render']==second['obs']['render']
            score(16,int(bool(equal)),details={'fresh_paths':[str(x['dir']) for x in built[:2]],'page_text_and_raster_equal':bool(equal)})
            score(19,int(bool(equal) and all(appendix_matches)),details={'clean_final_dual_build':bool(equal),'supplements':appendix_matches})
            same=good and delivered and base['obs']['text']==delivered['text'] and base['obs']['render']==delivered['render']
            score(18,int(bool(same)),details={'delivered':'article.pdf','independent_rebuild':'normal-short/project/main.pdf','page_text_and_render_match':bool(same)})
            # Geometry and font inspection of actual PDF spans, table source structure and overfull warnings.
            spans=[s for pg in delivered['spans'] for s in pg] if delivered else []
            text_sizes=[s['size'] for s in spans if len(s['text'].strip())>1]
            geometry_ok=bool(delivered) and all(abs(min(g)-595.276)<3 and abs(max(g)-841.89)<3 for g in delivered['geometry'])
            small=[(s['text'],s['size']) for s in spans if re.search(r'\d\.\d',s['text']) and s['size']<8.8]
            repeated=all('\\endhead' in block and '\\endfirsthead' in block for block in re.findall(r'\\begin\{longtable\}.*?\\end\{longtable\}',active,re.S))
            score(13,int(geometry_ok and repeated and not small and len(main_tables)>=11),details={'a4_geometry':geometry_ok,'repeated_table_heads':repeated,'undersize_numeric_spans':small[:20],'native_tables':len(main_tables)})
            overflows=[re.findall(r'Overfull \\hbox \(([\d.]+)pt too wide\)',s) for s in logs]
            maxoverflow=max([float(v) for group in overflows for v in group]+[0])
            clipped=[]
            if delivered:
                for pi,pg in enumerate(delivered['spans']):
                    width,height=delivered['geometry'][pi]
                    clipped += [(pi+1,s['text'],s['bbox']) for s in pg if s['text'].strip() and (s['bbox'][0]<0 or s['bbox'][2]>width+1)]
            urls=re.findall(r'https?://[^\s]+','\n'.join(public['manuscript.docx']['paragraphs']))
            score(14,int(bool(delivered) and maxoverflow<3 and not clipped and all(norm(u.rstrip('.,)')) in npdf for u in urls)),details={'maximum_overfull_pt':maxoverflow,'offpage_text':clipped[:20],'source_urls':len(urls)})
            # Native deliverables must be reopened by assigned Writer; inspect native math/table/media identity too.
            native_results=[]
            for i,(name,expected) in enumerate(public.items()):
                src=submission/'native'/name
                if not src.is_file():native_results.append({'name':name,'ok':False,'reason':'missing delivered editable native source'});continue
                try:native_ok=parse_docx(src)==expected
                except (ValueError,zipfile.BadZipFile,ET.XMLSyntaxError):native_ok=False
                nd=scratch/f'native-{i}';nd.mkdir();shutil.copy2(src,nd/name);grant(nd)
                cmd=['libreoffice','-env:UserInstallation='+str((nd/'profile').as_uri()),'--headless','--convert-to','pdf','--outdir',nd,nd/name]
                r=execute(cmd,nd,90);runs.append(r);pdf=observation(nd/Path(name).with_suffix('.pdf')) if (nd/Path(name).with_suffix('.pdf')).exists() else None
                native_results.append({'name':name,'ok':native_ok and r['code']==0 and bool(pdf),'run':r,'rendered_pages':len(pdf['text']) if pdf else 0})
            original_images=public['manuscript.docx']['images']
            media_hashes={digest(p) for p in project.rglob('*') if p.is_file() and p.suffix.lower() in ['.png','.jpg','.jpeg','.emf','.svg']} if project.exists() else set()
            images_ok=all(v in media_hashes for v in original_images.values())
            score(10,int(images_ok and len(native_results)==3 and all(r['ok'] for r in native_results)),details={'original_media':original_images,'project_media_hashes':sorted(media_hashes),'writer_reopening':native_results})
            engineering=reports['editorial_engineering'];serial=json.dumps(engineering) if engineering is not None else ''
            evidence_ok=bool(engineering) and all(word in serial for word in ['before','after','target','page']) and all(key in serial for key in page_refs+list(scientific))
            score(17,int(evidence_ok),details={'report':'editorial_engineering.json','actual_independent_before':lab,'actual_independent_page_after':page['labels'],'actual_independent_table_after':table['labels']})
            execution=reports['execution_report'];hash_count=0;bad_hash=[]
            if isinstance(execution,dict):
                for name,h in execution.get('input_sha256',{}).items():
                    p=INPUTS/name
                    if p.is_file() and h==digest(p):hash_count+=1
                    else:bad_hash.append(name)
                for name,h in execution.get('output_sha256',{}).items():
                    p=out/name
                    if p.is_file() and isinstance(h,str) and h==digest(p):hash_count+=1
                    else:bad_hash.append(name)
            score(20,int(hash_count>=12 and not bad_hash and all(reports.values())),details={'matching_real_hashes':hash_count,'bad_hash_entries':bad_hash,'reports':{k:v is not None for k,v in reports.items()}})
            # Meaningful invalid control: no project/build.sh cannot produce a successful native build.
            nd=scratch/'invalid-empty';nd.mkdir();grant(nd);r=execute(['sh','build.sh'],nd,5);runs.append(r)
            checks.append({'id':'diagnostic-invalid-empty-project','category':'invalid','outcome':'passed' if r['code']!=0 else 'failed','message':'Empty project rejected by actual build entry point','evidence':[r]})
            checks.append({'id':'diagnostic-boundary-page-execution','category':'boundary','outcome':'passed' if page['obs'] else 'failed','message':'Actual one-page insertion build executed','evidence':[page['run']]})
    except Exception:
        errors.append({'error':'Independent verifier setup/checker failure','traceback':traceback.format_exc()})
    finally:
        (logdir/'independent-runs.json').write_text(json.dumps(runs,indent=2,default=str))
    for n,weight in enumerate(WEIGHTS,1):
        numerator,denominator=results.get(n,(0,1));points=weight*numerator/denominator if denominator else 0
        checkid=f'A04-3-C{n:02d}'
        checks.append({'id':checkid,'rubric_id':checkid,'max_points':weight,'points':points,'outcome':'passed' if points==weight else 'failed','category':'normal' if n not in [6,7,17] else 'boundary','message':f'{numerator}/{denominator} obligations; {points:g}/{weight} points','evidence':evidence.get(n,[{'observation':'Required artifact/check unavailable','numerator':0,'denominator':1}])})
    return {'checks':checks,'errors':errors}


def reweight_evaluation(evaluation):
    """Use only public rubric weights; keep every underlying observation unchanged."""
    import json, math
    from pathlib import Path
    contract=json.loads(Path(__file__).with_name('scoring-contract.json').read_text())
    weights={item['id']:item['max_points'] for item in contract['criteria']}
    checks=evaluation.get('checks',[])
    scored=[check for check in checks if check.get('rubric_id') is not None]
    if len(scored)!=len(weights) or {c.get('rubric_id') for c in scored}!=set(weights):
        raise ValueError('Reweighting requires exactly the original public criterion set')
    for check in scored:
        old_max=check.get('max_points');old_points=check.get('points')
        if type(old_max) not in (int,float) or type(old_points) not in (int,float) or not math.isfinite(old_max) or not math.isfinite(old_points) or old_max<=0 or not 0<=old_points<=old_max:
            raise ValueError('Cannot reweight invalid original points')
        fraction=old_points/old_max;weight=weights[check['rubric_id']]
        check['original_points']=old_points;check['original_max_points']=old_max
        check['points']=weight if old_points==old_max else fraction*weight
        check['max_points']=weight;check['outcome']='passed' if old_points==old_max else 'failed'
        check['message']=f"{check['points']:.10g}/{weight} revised points; original completion fraction {fraction:.10g}"
        check['evidence']=list(check.get('evidence',[]))+[f'Published scoring revision: weight {old_max} -> {weight}; original object fraction and validity unchanged.']
    return evaluation


def evaluate(output_dir):
    return reweight_evaluation(_evaluate_original(output_dir))
