"""Independent public-contract checks; never imports candidate modules."""
from pathlib import Path
import os, re, json, math, itertools, hashlib, shutil, subprocess, tempfile, traceback, zipfile
from lxml import etree as E
from docx import Document
from docx.oxml.ns import qn
from PIL import ImageFont, Image, ImageChops
import fitz

M = Path('/app/materials')
O = Path('/app/out')
NS = {'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main', 'm':'http://schemas.openxmlformats.org/officeDocument/2006/math'}
WEIGHTS = [8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]
def load(p): return json.loads(Path(p).read_text())
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def text(x): return ''.join(x.xpath('.//w:t/text()'))
def pars(d): return [text(p._p) for p in d.paragraphs if text(p._p).strip()]
def norm(s): return re.sub(r'\s+', '', s).replace('\u00ad','')
def table_content(t):
    return [[(text(c), c.xpath('./w:tcPr/w:gridSpan/@w:val'), c.xpath('./w:tcPr/w:vMerge/@w:val'), bool(c.xpath('./w:tcPr/w:vMerge'))) for c in r.xpath('./w:tc')] for r in t._tbl.xpath('./w:tr')]
def outline(p):
    x=p._p.xpath('./w:pPr/w:outlineLvl/@w:val')
    if x: return int(x[0])
    s=p.style; seen=set()
    while s is not None and s.style_id not in seen:
        seen.add(s.style_id);x=s.element.xpath('./w:pPr/w:outlineLvl/@w:val')
        if x:return int(x[0])
        s=s.base_style
    return None

def semantics(d):
    result=[]
    for p in d.paragraphs:
        rr=[]
        for r in p._p.xpath('.//w:r'):
            t=text(r)
            if not t:continue
            a=[]
            for name in ('i','b','vertAlign'):
                z=r.xpath('./w:rPr/w:'+name)
                if z and z[0].get(qn('w:val'),'true') not in ('false','0','off'):a.append((name,z[0].get(qn('w:val'),'true')))
            if a:rr.append((t,a))
        if rr:result.append((text(p._p),rr))
    mathtext=[''.join(x.xpath('.//m:t/text()',namespaces=NS)) for x in d._element.xpath('//m:oMath')]
    return result, mathtext

def images(d):
    ans=[]
    for i,p in enumerate(d.paragraphs):
        for blip in p._p.xpath('.//a:blip'):
            rid=blip.get(qn('r:embed'))
            blob=d.part.related_parts[rid].blob
            caption=next((text(q._p) for q in d.paragraphs[i+1:] if text(q._p).strip()),'')
            ans.append((hashlib.sha256(blob).hexdigest(),caption))
    return ans

def section_for(d,node):
    # OOXML section properties terminate, rather than begin, their section.
    for x in d._element.body:
        if x is node:break
    following=False
    for x in d._element.body:
        if x is node:following=True
        if following:
            z=x.xpath('./w:pPr/w:sectPr') if x.tag==qn('w:p') else ([x] if x.tag==qn('w:sectPr') else [])
            if z:return z[0]
    raise RuntimeError('DOCX without final section properties')
def orientation(d,t):
    s=section_for(d,t._tbl);z=s.find(qn('w:pgSz'))
    return int(z.get(qn('w:w')))>int(z.get(qn('w:h')))
def font_size(t):
    vals=[float(x)/2 for x in t._tbl.xpath('.//w:r[w:t]/w:rPr/w:sz/@w:val')]
    return vals[0] if vals and max(vals)-min(vals)<.2 else None

def candidates(source,policy):
    allopts=[]
    for table in source.tables:
        grid=[[c.text for c in row.cells] for row in table.rows];n=len(table.columns)
        options=[]
        for land in (False,True):
            total=policy['landscape_table_width_mm' if land else 'portrait_table_width_mm']
            for strategy in policy['width_strategies']:
                longest=[max(len(r[j]) for r in grid) for j in range(n)]
                weights=[1.0]*n if strategy=='equal' else [max(1,math.sqrt(x)) for x in longest]
                if strategy=='first_column_emphasis':weights[0]*=1.8
                widths=[total*x/sum(weights) for x in weights]
                for size in policy['allowed_table_fonts_pt']:
                    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf',size*4)
                    overflow=0;lines=0;height=0
                    for row in grid:
                        heights=[]
                        for j,cell in enumerate(row):
                            available=max(1,widths[j]*72/25.4-6)
                            count=max(1,math.ceil(font.getlength(cell)/4/available));lines+=count
                            heights.append(count*size*1.15+3)
                            overflow+=sum(max(0,font.getlength(word)/4-available) for word in cell.split())
                        height+=max(heights)
                    cost=round(20*overflow+lines+.02*height+(policy['nine_point_penalty'] if size==9 else 0),4)
                    options.append(dict(landscape=land,font_pt=size,strategy=strategy,column_widths_mm=widths,estimated_cost=cost))
        allopts.append(options)
    return allopts

def feasible(selected,p):
    lands=[x['landscape'] for x in selected]
    return (sum(lands)<=p['max_landscape_tables'] and all(selected[a]['landscape']==selected[b]['landscape'] and selected[a]['font_pt']==selected[b]['font_pt'] for a,b in p['linked_table_pairs']) and all(len(list(g))<=p['max_consecutive_landscape'] for k,g in itertools.groupby(lands) if k))
def total_cost(sel,p):
    seq=[False]+[x['landscape'] for x in sel]+[False]
    return sum(x['estimated_cost'] for x in sel)+p['turn_cost']*sum(a!=b for a,b in zip(seq,seq[1:]))
def choose(d,opts):
    selected=[]
    if len(d.tables)!=len(opts):return None
    for t,oo in zip(d.tables,opts):
        widths=[c.width/36000 for c in t.columns];size=font_size(t);land=orientation(d,t)
        match=[x for x in oo if x['landscape']==land and size is not None and abs(x['font_pt']-size)<=.2 and len(widths)==len(x['column_widths_mm']) and all(abs(a-b)<.15 for a,b in zip(widths,x['column_widths_mm']))]
        if not match:return None
        selected.append(match[0])
    return selected

def run(args,cwd,timeout=420):
    env=dict(os.environ,HOME=str(cwd),TMPDIR=str(cwd),XDG_CACHE_HOME=str(cwd/'cache'))
    def demote(): os.setgroups([]);os.setgid(65534);os.setuid(65534)
    try:
        r=subprocess.run(args,cwd=cwd,env=env,preexec_fn=demote,capture_output=True,text=True,timeout=timeout)
        return {'command':args,'returncode':r.returncode,'stdout':r.stdout[-4000:],'stderr':r.stderr[-4000:]}
    except subprocess.TimeoutExpired as e:
        return {'command':args,'returncode':None,'timeout':timeout,'stdout':str(e.stdout)[-4000:],'stderr':str(e.stderr)[-4000:]}

def owned(path):
    for p in [path]+list(path.rglob('*')):
        if p.is_symlink():raise ValueError('symlinks not runnable in verifier scratch')
        os.chown(p,65534,65534);os.chmod(p,0o755 if p.is_dir() or p.suffix=='.sh' else 0o644)

def pdf_info(path):
    d=fitz.open(path)
    pages=[];outside=[]
    for i,page in enumerate(d):
        words=page.get_text('words')
        bad=[w[4] for w in words if w[0]<-1 or w[1]<-1 or w[2]>page.rect.width+1 or w[3]>page.rect.height+1]
        outside+=bad
        pages.append(dict(page=i+1,width=page.rect.width,height=page.rect.height,text=page.get_text(),words=len(words)))
    d.close();return dict(pages=pages,outside=outside)

def _evaluate_original(output_dir):
    out=Path(output_dir); checks=[];errors=[]; observations={}; samples={i:[] for i in range(1,21)}
    def add(i,ok,where,detail): samples[i].append((bool(ok),{'location':where,'observation':detail}))
    try:
        source=Document(M/'journal_A.docx');policy=load(M/'layout_budget.json');amend=load(M/'late_amendment.json')['front_matter']
        assert len(source.tables)==3, 'baked source must contain three scientific tables'
        assert len(images(source))>0 and any(outline(p) is not None and outline(p)<9 for p in source.paragraphs), 'nonempty fixture domains'
        opts=candidates(source,policy)
        optimum=min(total_cost(s,policy) for s in itertools.product(*opts) if feasible(s,policy))
        settings={}
        for n in sorted(load(M/'journal_notices.json'),key=lambda x:x['authority_rank']):
            if n['status']=='approved':settings.update(n['settings'])
        observations['fixture']={'tables':len(source.tables),'images':len(images(source)),'headings':sum(outline(p) is not None and outline(p)<9 for p in source.paragraphs),'optimum':optimum,'source_table_rows':[len(t.rows) for t in source.tables],'source_headers':[[bool(r._tr.xpath('./w:trPr/w:tblHeader')) for r in t.rows] for t in source.tables]}
        parsed={}; pdfs={}; selections={}
        for variant in ('','incremental/'):
            for stem in ('manuscript','proof'):
                name=variant+stem;path=O/(name+'.docx');d=None
                try:d=Document(path)
                except (OSError,ValueError,KeyError,zipfile.BadZipFile,E.XMLSyntaxError) as e: observations[name]={'parse_failure':str(e)}
                parsed[name]=d
                if d is None:
                    for i in (1,2,3,4,5,6,7,8,9,10,11,12,13,15,16):add(i,False,str(path),'missing or malformed native document')
                    continue
                inc=bool(variant);base=pars(source);actual=pars(d)
                if inc and amend in actual:actual.remove(amend)
                add(7,actual==base,str(path),{'nonempty_paragraphs':len(actual),'expected':len(base),'first_difference':next(((a,b) for a,b in itertools.zip_longest(base,actual) if a!=b),None)})
                add(6,semantics(d)==semantics(source),str(path),'inline semantic runs and ordered mathematical tokens compared to source')
                add(8,images(d)==images(source),str(path),{'ordered_image_caption_pairs':len(images(d)),'source_pairs':len(images(source))})
                heads=[(text(p._p),outline(p)) for p in source.paragraphs if outline(p) is not None and outline(p)<9]
                dest={text(p._p):outline(p) for p in d.paragraphs}
                add(5,all(dest.get(t)==level for t,level in heads),str(path),{'headings':heads})
                for j in range(3):
                    add(4,j<len(d.tables) and table_content(d.tables[j])==table_content(source.tables[j]),str(path)+' table '+str(j),'physical cells, strings, grid spans, vertical merges compared')
                sel=choose(d,opts);selections[name]=sel
                add(2,sel is not None and feasible(sel,policy),str(path),{'observed_selection':sel,'global_feasibility':True})
                add(3,sel is not None and abs(total_cost(sel,policy)-optimum)<.01,str(path),{'observed_cost':total_cost(sel,policy) if sel else None,'independent_enumeration_minimum':optimum})
                normal=d.styles['Normal'];font=normal.font
                add(1,font.name==settings['font'] and (stem=='proof' or (abs(font.size.pt-settings['body_pt'])<=.2 and abs(normal.paragraph_format.line_spacing-settings['spacing'])<.01)),str(path),{'approved_settings':settings,'Normal_font':font.name,'Normal_size':font.size.pt if font.size else None,'line_spacing':normal.paragraph_format.line_spacing})
                for j,sec in enumerate(d.sections):
                    dims=sorted([sec.page_width/36000,sec.page_height/36000])
                    margins=[getattr(sec,k)/36000 for k in ('left_margin','right_margin','top_margin','bottom_margin')]
                    add(9,abs(dims[0]-210)<1 and abs(dims[1]-297)<1 and all(abs(v-25)<1 for v in margins),str(path)+' section '+str(j),{'size_mm':dims,'margins_mm':margins})
                lines=[bool(s._sectPr.xpath('./w:lnNumType')) for s in d.sections]
                review_ok=(stem=='manuscript' and font.size is not None and abs(font.size.pt-settings['body_pt'])<=.2 and normal.paragraph_format.line_spacing==settings['spacing'] and all(lines))
                proof_ok=(stem=='proof' and font.size is not None and abs(font.size.pt-settings['body_pt'])>.2 and normal.paragraph_format.line_spacing!=settings['spacing'] and not any(lines))
                add(13,review_ok or proof_ok,str(path),{'font_pt':font.size.pt if font.size else None,'spacing':normal.paragraph_format.line_spacing,'line_numbers':lines,'rule':'approved review profile; proof differs in size/spacing and omits line numbering, with no unpublished numeric proof target'})
                add(15,(not inc) or (amend in pars(d) and pars(d).count(amend)==1 and sel is not None and feasible(sel,policy) and abs(total_cost(sel,policy)-optimum)<.01),str(path),{'amendment_count':pars(d).count(amend),'optimal':sel is not None})
                for j,t in enumerate(d.tables):
                    good=sel is not None and len(t.columns)==len(source.tables[j].columns)
                    if good:
                        widths=sel[j]['column_widths_mm'];rowgood=True
                        for row in t._tbl.xpath('./w:tr'):
                            start=0
                            for tc in row.xpath('./w:tc'):
                                span=int((tc.xpath('./w:tcPr/w:gridSpan/@w:val') or ['1'])[0]);cw=tc.xpath('./w:tcPr/w:tcW/@w:w')
                                rowgood &= bool(cw) and abs(float(cw[0])/56.7-sum(widths[start:start+span]))<.2;start+=span
                        good &= rowgood and all((r.font.name or 'DejaVu Serif')=='DejaVu Serif' for row in t.rows for c in row.cells for p in c.paragraphs for r in p.runs)
                    add(10,good,str(path)+' table '+str(j),{'font_pt':font_size(t),'grid_widths_mm':[c.width/36000 for c in t.columns]})
                    # Hierarchical header depth is intrinsic to initial merged cells.
                    src=source.tables[j];depth=1
                    first=src._tbl.xpath('./w:tr')[0]
                    if any(int(v)>1 for v in first.xpath('./w:tc/w:tcPr/w:gridSpan/@w:val')):
                        # A grouped label over subcolumns requires the next header row.
                        second=src._tbl.xpath('./w:tr')[1] if len(src.rows)>1 else None
                        if second is not None and all(not re.search(r'\d',text(c)) for c in second.xpath('./w:tc')):depth=2
                    flags=[bool(r._tr.xpath('./w:trPr/w:tblHeader[not(@w:val="0") and not(@w:val="false")]')) for r in t.rows]
                    add(11,flags[:depth]==[True]*depth and not any(flags[depth:]),str(path)+' table '+str(j),{'expected_header_depth':depth,'actual_header_rows':[k for k,v in enumerate(flags) if v]})
                fields=[]
                for sec in d.sections:
                    fields+=sec.footer._element.xpath('.//w:fldSimple/@w:instr|.//w:instrText/text()')
                restarts=d._element.xpath('//w:sectPr/w:pgNumType/@w:start')
                add(16,any(re.search(r'\bPAGE\b',v) for v in fields) and len(restarts)<=1,str(path),{'footer_fields':fields,'explicit_page_restarts':restarts})
                pdfpath=path.with_suffix('.pdf')
                try: info=pdf_info(pdfpath)
                except (OSError,ValueError,RuntimeError) as e:info=None;observations[name+'.pdf']={'parse_failure':str(e)}
                pdfs[name]=info
                if info:
                    pages=info['pages'];alltext=norm(''.join(p['text'] for p in pages))
                    # Check actual rendered strings, not surrogate width costs. Include
                    # full last-column values, long words from every column and table notes.
                    tokens=[c.text for t in source.tables for row in t.rows for c in [row.cells[-1]] if c.text.strip()]
                    longwords=sorted(set(w for t in source.tables for row in t.rows for c in row.cells for w in c.text.split() if len(w)>=11))
                    notes=[text(p._p) for p in source.paragraphs if p.style.name=='Table Note' and text(p._p).strip()]
                    found=[norm(t) in alltext for t in tokens+longwords+notes]
                    add(12,not info['outside'] and all(found),str(pdfpath),{'pages':len(pages),'readable_strings_found':sum(found),'readable_strings_total':len(found),'last_column_values':len(tokens),'long_words':len(longwords),'table_notes':len(notes),'out_of_page_words':info['outside'][:20]})
                    # The public rule requires dynamic continuous page numbers, not
                    # the reference's literal English 'Page n / N' decoration.
                    rendered=fitz.open(pdfpath);footers=[]
                    for i,page in enumerate(rendered):
                        bottom=page.get_text(clip=fitz.Rect(0,page.rect.height-90,page.rect.width,page.rect.height))
                        footers.append(bool(re.search(r'(?<!\d)'+str(i+1)+r'(?!\d)',bottom)))
                    rendered.close()
                    add(16,all(footers),str(pdfpath),{'continuous_dynamic_page_results':sum(footers),'pages':len(pages)})
                else:add(12,False,str(pdfpath),'missing/malformed PDF');add(16,False,str(pdfpath),'no rendered field results')
        for variant in ('','incremental/'):
            a=parsed.get(variant+'manuscript');b=parsed.get(variant+'proof')
            add(14,a is not None and b is not None and pars(a)==pars(b) and [table_content(t) for t in a.tables]==[table_content(t) for t in b.tables] and images(a)==images(b),variant or 'baseline','global dual-version scientific content equality')
        audit=None
        try:audit=load(O/'resolution_audit.json')
        except (OSError,ValueError):pass
        ok=isinstance(audit,dict)
        if ok:
            for key,name in [('layout','manuscript'),('incremental_layout','incremental/manuscript')]:
                item=audit.get(key,{})
                if not isinstance(item,dict):ok=False;continue
                sel=item.get('selected',[])
                valid=isinstance(sel,list) and len(sel)==3 and all(isinstance(x,dict) and type(x.get('landscape'))==bool and type(x.get('font_pt')) in (int,float) and type(x.get('estimated_cost')) in (int,float) and math.isfinite(x['estimated_cost']) for x in sel)
                ok &= valid and feasible(sel,policy) and type(item.get('estimated_total_cost')) in (int,float) and abs(item['estimated_total_cost']-total_cost(sel,policy))<.01 and abs(total_cost(sel,policy)-optimum)<.01
            try:dec=load(O/'decisions.json')
            except (OSError,ValueError):dec=[]
            ok &= isinstance(dec,list) and all(any(isinstance(x,dict) and x.get('key')==k and x.get('value')==v for x in dec) for k,v in settings.items())
        add(17,ok,str(O/'resolution_audit.json'),'recomputed costs, global policy and approved notice provenance; decisions.json checked')
        # Real native reopening/rerendering is isolated from private tests.
        with tempfile.TemporaryDirectory(prefix='document-check-') as temp:
            root=Path(temp);os.chown(root,65534,65534);os.chmod(root,0o755)
            for name,d in parsed.items():
                if d is None:add(18,False,name,'native file absent');continue
                slot=root/name.replace('/','-');slot.mkdir();shutil.copy2(O/(name+'.docx'),slot/'input.docx');owned(slot)
                cmd=['libreoffice','-env:UserInstallation=file://'+str(slot/'profile'),'--headless','--convert-to','pdf:writer_pdf_Export:{"UseTaggedPDF":{"type":"boolean","value":"true"},"ExportBookmarks":{"type":"boolean","value":"true"}}','--outdir',str(slot),str(slot/'input.docx')]
                receipt=run(cmd,slot,180);good=receipt['returncode']==0 and (slot/'input.pdf').exists() and pdfs.get(name) is not None
                detail={'execution':receipt}
                if good:
                    other=pdf_info(slot/'input.pdf');old=pdfs[name]
                    good=[p['text'] for p in old['pages']]==[p['text'] for p in other['pages']]
                    detail['rerender_pages']=len(other['pages']);detail['identical_page_text']=good
                    if good:
                        a=fitz.open(O/(name+'.pdf'));b=fitz.open(slot/'input.pdf');diffs=[]
                        for pa,pb in zip(a,b):
                            ia=pa.get_pixmap();ib=pb.get_pixmap()
                            if (ia.width,ia.height)!=(ib.width,ib.height):good=False;break
                            im1=Image.frombytes('RGB',(ia.width,ia.height),ia.samples);im2=Image.frombytes('RGB',(ib.width,ib.height),ib.samples)
                            hist=ImageChops.difference(im1,im2).histogram();num=ia.width*ia.height*3
                            mean=sum((i%256)*n for i,n in enumerate(hist))/num;large=sum(n for i,n in enumerate(hist) if i%256>8)/num
                            diffs.append([mean,large]);good &= mean<=.15 and large<=.005
                        a.close();b.close();detail['pixel_differences']=diffs
                add(18,good,str(O/(name+'.pdf')),detail)
            # Copy only candidate public source, never import it. Fresh and repeat builds.
            entry=Path('/app/submission/run.sh');rebuilt=[];receipts=[]
            if entry.is_file():
                src=root/'submission';shutil.copytree('/app/submission',src,symlinks=True);owned(src)
                public=root/'materials';shutil.copytree(M,public);owned(public)
                target=root/'rebuilt';target.mkdir();owned(target)
                for trial in range(2):
                    if trial==1:(target/'stale-sentinel').write_text('must not survive a clean rebuild')
                    receipt=run(['bash',str(src/'run.sh'),str(public),str(target)],root,600);receipts.append(receipt)
                    required=load(M/'work_order.json')['required_outputs']
                    required=required+['incremental/'+x for x in ('manuscript.docx','proof.docx','manuscript.pdf','proof.pdf')]
                    good=receipt['returncode']==0 and all((target/x).is_file() for x in required)
                    sig={}
                    if good:
                        try:
                            for n in ('manuscript','proof','incremental/manuscript','incremental/proof'):
                                dd=Document(target/(n+'.docx'));ss=choose(dd,opts)
                                good &= pars(dd)==pars(parsed[n]) and ss is not None and feasible(ss,policy) and abs(total_cost(ss,policy)-optimum)<.01
                                sig[n]=[p['text'] for p in pdf_info(target/(n+'.pdf'))['pages']]
                        except (ValueError,OSError,KeyError,zipfile.BadZipFile):good=False
                    if trial==1:good &= not (target/'stale-sentinel').exists() and bool(rebuilt) and sig==rebuilt[0]
                    rebuilt.append(sig);add(19,good,'/app/submission/run.sh run '+str(trial+1),receipt)
            else:add(19,False,str(entry),'missing public executable entry point')
        expected_inputs={str(p.relative_to(M)):sha(p) for p in M.rglob('*') if p.is_file()}
        for folder in (O,O/'incremental'):
            try:
                report=load(folder/'execution_report.json')
                if not isinstance(report,dict):raise ValueError('execution report must be a JSON object')
                outputs=report.get('outputs',{});files=[p for p in folder.rglob('*') if p.is_file() and p!=folder/'execution_report.json']
                good=isinstance(outputs,dict) and report.get('inputs',report.get('input_files'))==expected_inputs and bool(files)
                for p in files:
                    item=outputs.get(str(p.relative_to(folder))) if isinstance(outputs,dict) else None
                    digest=item.get('sha256') if isinstance(item,dict) else item
                    good &= digest==sha(p)
                required=load(M/'work_order.json')['required_outputs'] if folder==O else ['manuscript.docx','proof.docx','manuscript.pdf','proof.pdf']
                good &= all((folder/x).exists() for x in required)
                add(20,good,str(folder/'execution_report.json'),{'input_hashes':len(expected_inputs),'output_hashes_checked':len(files),'report_keys':list(report)})
            except (OSError,ValueError) as e:add(20,False,str(folder/'execution_report.json'),str(e))
        # Actual invalid-domain negative: broken DOCX cannot be mistaken for a native package.
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'broken.docx';p.write_bytes(b'not a native document')
            rejected=False
            try:Document(p)
            except (ValueError,KeyError,zipfile.BadZipFile):rejected=True
            assert rejected, 'invalid native-document fixture was not rejected'
        observations['invalid_control']='malformed native DOCX rejected by the actual native parser'
    except Exception as e:
        errors.append({'error':type(e).__name__+': '+str(e),'traceback':traceback.format_exc()})
    (out/'observations.json').write_text(json.dumps(observations,ensure_ascii=False,indent=2))
    for i,weight in enumerate(WEIGHTS,1):
        rows=samples[i];n=sum(v for v,_ in rows);den=len(rows)
        # Feasibility, optimum, matching, trace closure and rebuilding are global obligations.
        global_check=i in (2,3,8,14,15,17,19,20)
        fraction=(float(n==den and den>0) if global_check else (n/den if den else 0))
        rid='A01-1-C%02d'%i
        evidence=[{'aggregation':'global all-samples obligation' if global_check else 'independently completable object proportion','observed_numerator':n,'observed_denominator':den}]+[e for _,e in rows]
        checks.append(dict(id=rid,rubric_id=rid,max_points=weight,points=weight*fraction,category='boundary' if i in (2,3,15,19) else ('invalid' if i==20 else 'normal'),outcome='passed' if fraction==1 else 'failed',message=f'{n}/{den} public-contract evidence samples satisfied',evidence=evidence))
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
