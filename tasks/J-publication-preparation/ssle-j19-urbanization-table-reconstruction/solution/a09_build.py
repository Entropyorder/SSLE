"""Scene 9: exact fragments to native, optimized statistical appendix."""
from pathlib import Path
import json,csv,tempfile,copy,hashlib,subprocess,zipfile,math
from docx import Document
from docx.shared import Pt,Cm
from docx.oxml.ns import qn
from lxml import etree as E
import document_operations as v2
import editorial_resolution as v3
import workflows as w
from base_layout import el

def read(p): return json.loads(Path(p).read_text())
def write(p,v): Path(p).write_text(json.dumps(v,ensure_ascii=False,indent=2))
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def reconstruct(m,stage):
    grids=[];coverage=[]
    specs={s['id']:s for s in read(m/'table_semantics.json')};ordered=[]
    for t in read(m/'table_fragments.json')['tables']:
        nr,nc=t['rows'],t['columns'];seen={}
        if type(nr)!=int or type(nc)!=int or nr<1 or nc<1: raise ValueError('invalid shape')
        for file in t['parts']:
            b=read(m/file)
            for row in b['rows']:
                if len(row['cells'])!=len(b['column_indices']): raise ValueError('fragment length')
                for c,val in zip(b['column_indices'],row['cells']):
                    r=row['source_row']
                    if type(r)!=int or type(c)!=int or not 0<=r<nr or not 0<=c<nc: raise ValueError('out of bounds coordinate')
                    if (r,c) in seen: raise ValueError('duplicate coordinate')
                    if not isinstance(val,str): raise ValueError('display value must be string')
                    seen[r,c]=val
        if len(seen)!=nr*nc: raise ValueError('missing coordinate')
        grid=[[seen[r,c] for c in range(nc)] for r in range(nr)];grids.append(grid)
        s=copy.deepcopy(specs[t['table_id']]);s['file']=t['target_file'];ordered.append(s)
        dst=stage/t['target_file'];dst.parent.mkdir(parents=True,exist_ok=True)
        with dst.open('w',newline='') as f: csv.writer(f).writerows(grid)
        coverage.append({'table_id':t['table_id'],'rows':nr,'columns':nc,'covered':len(seen),'expected':nr*nc,'duplicates':0,'missing':0})
    write(stage/'table_semantics.json',ordered)
    return grids,coverage,ordered

def inventory(path,specs):
    d=Document(path);out=[]
    for s,t in zip(specs,d.tables):
        cells=[]
        for r,tr in enumerate(t._tbl.findall(qn('w:tr'))):
            c=0
            for tc in tr.findall(qn('w:tc')):
                gs=tc.find('w:tcPr/w:gridSpan',t._tbl.nsmap);vm=tc.find('w:tcPr/w:vMerge',t._tbl.nsmap)
                span=int(gs.get(qn('w:val'))) if gs is not None else 1
                cells.append({'row':r,'col':c,'colspan':span,'vmerge':None if vm is None else vm.get(qn('w:val'),'continue'),'text':''.join(tc.xpath('.//w:t/text()'))});c+=span
        out.append({'id':s['id'],'rows':len(t.rows),'columns':len(t.columns),'grid_widths_mm':[col.width/36000 for col in t.columns],'cells':cells})
    return {'source':'reopened generated DOCX','tables':out}

def physical(pdf):
    import fitz
    d=fitz.open(pdf);viol=[];sizes=[]
    for pi,p in enumerate(d):
        sizes.append([p.rect.width,p.rect.height])
        for b in p.get_text('dict')['blocks']:
            for line in b.get('lines',[]):
                for sp in line['spans']:
                    x0,y0,x1,y1=sp['bbox']
                    if x0<0 or y0<0 or x1>p.rect.width+1 or y1>p.rect.height+1:viol.append({'page':pi+1,'text':sp['text'],'bbox':sp['bbox']})
    return {'pages':len(d),'page_sizes_pt':sizes,'off_page_spans':viol,'searchable_text':all(p.get_text().strip() for p in d)}

def export(path):
    with tempfile.TemporaryDirectory(prefix='a09-writer-') as profile:
        cmd=['libreoffice','-env:UserInstallation='+Path(profile).as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export','--outdir',str(path.parent),str(path)]
        p=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
        rec={'command':cmd,'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr}
        if p.returncode or not path.with_suffix('.pdf').exists():raise RuntimeError(rec)
        return rec

def main(material,output):
    m=Path(material).resolve();o=Path(output).resolve();o.mkdir(parents=True,exist_ok=True)
    plan=read(m/'work_order.json');policy=read(m/'layout_budget.json');amend=read(m/'late_amendment.json')
    with tempfile.TemporaryDirectory(prefix='a09-rebuild-') as tmp:
        stage=Path(tmp);grids,coverage,specs=reconstruct(m,stage)
        v2.semantic_rebuild_data_tables(stage,stage,plan)
        # Destination template supplies styles and section scaffolding; scientific content is the supplied display matrices.
        base=Document(m/'target_template.docx')
        for node in list(base._element.body):
            if node.tag!=qn('w:sectPr'):base._element.body.remove(node)
        profile=plan['target_profile'].copy();profile['page_cm']=[21,29.7]
        w.profile(base,profile)
        generated=w.tables_from_data(stage,plan,profile)
        for node in generated._element.body:
            if node.tag!=qn('w:sectPr'):base._element.body.insert(len(base._element.body)-1,copy.deepcopy(node))
        # A real closing portrait paragraph is retained for the endpoint layout contract.
        base.add_paragraph('Statistical appendix — end of published display tables.','Normal')
        layout=v3.layout_optimize(base,policy,grids)
        layout['width_strategy_definition']={'equal':'all weights 1','text_weighted':'weight[j]=max(1,sqrt(max character length of raw column j)))','first_column_emphasis':'text_weighted with first weight multiplied by 1.8','normalization':'total width times weight divided by sum(weights)'}
        for i,c in enumerate(layout['selected']):c['table_id']=specs[i]['id']
        for cand,s in zip(layout['all_candidates'],specs):
            for c in cand:c['table_id']=s['id']
        for s in base.sections:
            s.left_margin=s.right_margin=s.top_margin=s.bottom_margin=Cm(2)
        # Explicit cell font and padding, fixed layout, no hidden scaling; keep each data row intact.
        for t,choice in zip(base.tables,layout['selected']):
            for tc in t._tbl.xpath('.//w:tc'):
                pr=tc.get_or_add_tcPr()
                mar=el('tcMar')
                for edge in ('top','bottom','left','right'):mar.append(el(edge,w='60',type='dxa'))
                pr.append(mar)
                for p in tc.xpath('./w:p'):
                    pp=p.find(qn('w:pPr'))
                    if pp is None:pp=el('pPr');p.insert(0,pp)
                    for x in pp.findall(qn('w:spacing')):pp.remove(x)
                    pp.append(el('spacing',before='0',after='0',line='276',lineRule='auto'))
                for run in tc.xpath('.//w:r'):
                    rp=run.get_or_add_rPr();rp.append(el('rFonts',ascii='DejaVu Serif',hAnsi='DejaVu Serif',eastAsia='DejaVu Serif'));rp.append(el('sz',val=str(2*choice['font_pt'])))
        merge_evidence=[]
        for entry in plan['table_data']:
            with (stage/entry['csv']).open(newline='') as f:cells=list(csv.DictReader(f))
            merge_evidence.append({'id':entry['id'],'header_rows':entry['header_rows'],'cells':cells})
        base_path=stage/'optimized.docx';base.save(base_path)
        versions=[]
        for incremental in (False,True):
            dest=o/'incremental' if incremental else o;dest.mkdir(parents=True,exist_ok=True)
            doc=Document(base_path)
            if incremental and amend.get('front_matter'):doc.paragraphs[0].insert_paragraph_before(amend['front_matter'],'Normal')
            file=dest/'statistical_appendix.docx';doc.save(file)
            log=export(file)
            write(dest/'table_inventory.json',inventory(file,specs))
            write(dest/'decisions.json',layout)
            write(dest/'resolution_audit.json',{'coordinate_coverage':coverage,'semantic_spans':merge_evidence,'layout':layout})
            write(dest/'editorial_engineering.json',{'input_type':'Published display table strings, not raw observations; no research statistics recalculated.','actions':['coordinate validation and exact reconstruction','hierarchical semantic merging','global layout optimization','fixed editable native tables','reopened DOCX with isolated Writer and exported searchable PDF'],'physical_validation':physical(file.with_suffix('.pdf')),'incremental_front_matter':amend.get('front_matter','') if incremental else ''})
            versions.append((dest,log))
        version=subprocess.run(['libreoffice','--version'],capture_output=True,text=True,check=True).stdout.strip()
        for dest,log in versions:
            write(dest/'execution_report.json',{'id':plan['id'],'edition':'v4','inputs':{str(p.relative_to(m)):sha(p) for p in sorted(m.rglob('*')) if p.is_file()},'outputs':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in sorted(dest.iterdir()) if p.is_file() and p.name!='execution_report.json'},'hash_exclusion':'execution_report.json excluded to avoid self-reference; nested edition has independent receipt','tools':{'libreoffice':version},'commands':[log],'source_docx':'statistical_appendix.docx','exported_pdf':'statistical_appendix.pdf','built_from_original_fragments':True})
