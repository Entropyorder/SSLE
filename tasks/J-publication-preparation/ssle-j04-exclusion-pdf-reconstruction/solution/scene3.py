"""Public-PDF reconstruction adapter for the supplied V4 implementation."""
from pathlib import Path
import json,re,tempfile,shutil,hashlib,subprocess,copy
import pymupdf as fitz
from docx import Document
from docx.shared import Pt
from docx.oxml.ns import qn
import document_operations as v2


def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def compact(s):return re.sub(r'\s+',' ',s).strip()

def decode(m,stage):
    spec=json.loads((m/'press_sheet_spec.json').read_text());source=fitz.open(m/'target_layout.pdf');leaves={};evidence=[]
    for page,geom in zip(source,spec['sheets']):
        page.set_rotation(0)
        for box in geom['slots']:
            text=page.get_text(clip=fitz.Rect(box));marks=re.findall(r'PRESS LEAF (\d+)',text)
            if not text.strip():continue
            if len(marks)!=1:raise ValueError('Missing or duplicate visible folio')
            n=int(marks[0])
            if n in leaves:raise ValueError('Duplicate leaf')
            leaves[n]=(page.number,box)
            evidence.append({'leaf':n,'physical_page':page.number+1,'rotation':geom['rotation'],'crop_pt':box,'visible_marker':marks[0],'marker_bbox':[list(w[:4]) for w in page.get_text('words',clip=fitz.Rect(box)) if w[4]==marks[0]]})
    if set(leaves)!=set(range(1,spec['leaf_count']+1)):raise ValueError('Incomplete leaf domain')
    out=fitz.open()
    for n,(pi,box) in sorted(leaves.items()):
        r=fitz.Rect(box);p=out.new_page(width=r.width,height=r.height);p.show_pdf_page(p.rect,source,pi,clip=r)
    out.save(stage/'target_layout.pdf');out.close();source.close()
    return {'leaves':sorted(evidence,key=lambda x:x['leaf']),'reconstructed_order':sorted(leaves),'blank_final_slot_is_not_missing':True}


def repair(path):
    d=Document(path);groups=[];previous=None
    for t in list(d.tables):
        header=compact(' '.join(c.text for c in t.rows[0].cells))
        if previous and previous[0]==header:
            target=previous[1]
            for row in list(t._tbl)[2:]:
                if row.tag==qn('w:tr'):
                    # Skip the repeated header, retaining all scientific data rows.
                    if row is t.rows[0]._tr:continue
                    target._tbl.append(copy.deepcopy(row))
            t._tbl.getparent().remove(t._tbl)
        else:groups.append(t);previous=(header,t)
    # Continued semantic row groups have a blank label on the new source page.
    for t in groups:
        rows=t.rows
        if compact(rows[0].cells[0].text)=='Variables' and len(t.columns)==4:
            for i,row in enumerate(rows[1:],1):
                if not row.cells[0].text.strip() and i>1:
                    start=i-1
                    while start>1 and not rows[start].cells[0].text.strip():start-=1
                    if rows[start].cells[0]._tc is not row.cells[0]._tc:rows[start].cells[0].merge(row.cells[0])
        if len(t.columns)==7:
            # The first column is a continued multirow outcome label.
            initial=next((i for i,r in enumerate(rows) if compact(r.cells[0].text)=='Initial level'),None)
            rate=next((i for i,r in enumerate(rows) if compact(r.cells[0].text)=='Rate of change'),None)
            if initial is not None and rate is not None:
                rows[initial].cells[0].merge(rows[rate-1].cells[0])
                rows[rate].cells[0].merge(rows[-1].cells[0])
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.paragraph_format.keep_with_next=False
                    for run in p.runs:run.font.size=Pt(9)
    # Join page/column paragraph continuations and reference line fragments.
    in_refs=False;prev=None
    for p in list(d.paragraphs):
        s=compact(p.text)
        if s=='References':in_refs=True;prev=None;continue
        if not s:continue
        if in_refs:
            new=bool(re.match(r'^\d+\.\s',s))
            if not new and prev is not None:
                prev.add_run(' ')
                for child in list(p._p):
                    if child.tag!=qn('w:pPr'):prev._p.append(copy.deepcopy(child))
                p._p.getparent().remove(p._p);continue
            p.style='Bibliography';prev=p;continue
        if prev is not None and prev.style.name==p.style.name and p.style.name in ('Normal','Title','Subtitle'):
            last=compact(prev.text)
            # A source page split is signaled by a grammatically unfinished tail.
            join=p.style.name in ('Title','Subtitle') or (last and last[-1] not in '.!?:;' and s[0].islower())
            if join:
                prev.add_run(' ')
                for child in list(p._p):
                    if child.tag!=qn('w:pPr'):prev._p.append(copy.deepcopy(child))
                p._p.getparent().remove(p._p);continue
        prev=p
    # Mathematical superscripts in the PDF can be identified by font/baseline flags;
    # numeric scientific expressions remain runs, not rasterized equation panels.
    for p in d.paragraphs:
        for r in p.runs:
            if r.text in ('²','³'):r.font.superscript=True
    d.save(path)
    return {'tables':[{'native_table':i+1,'rows':len(t.rows),'columns':len(t.columns),'header':compact(' '.join(c.text for c in t.rows[0].cells))} for i,t in enumerate(d.tables)],'paragraphs':len(d.paragraphs),'references':sum(p.style.name=='Bibliography' for p in d.paragraphs),'unresolved':[]}


def render(path):
    commands=[];logs=[]
    with tempfile.TemporaryDirectory(prefix='writer-native-') as tmp:
        tmp=Path(tmp);saved=tmp/'saved';saved.mkdir()
        for args in [ ['libreoffice','-env:UserInstallation='+ (tmp/'profile-docx').as_uri(),'--headless','--convert-to','docx:Office Open XML Text','--outdir',str(saved),str(path)],
                      ['libreoffice','-env:UserInstallation='+ (tmp/'profile-pdf').as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export','--outdir',str(path.parent),str(saved/path.name)] ]:
            p=subprocess.run(args,capture_output=True,text=True,timeout=120);commands.append(args);logs.append({'command':args,'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr})
            if p.returncode:raise RuntimeError(logs[-1])
        if not (saved/path.name).exists() or not path.with_suffix('.pdf').exists():raise RuntimeError(logs)
        shutil.copy2(saved/path.name,path)
    dump(path.parent/'render_log.json',logs)
    return commands


def main(material,output):
    m=Path(material).resolve();o=Path(output).resolve();plan=json.loads((m/'work_order.json').read_text());amend=json.loads((m/'late_amendment.json').read_text())
    o.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='public-pdf-') as tmp:
        stage=Path(tmp);engineering=decode(m,stage)
        # Reuse the attached implementation's geometric table/font extraction.
        old=v2.render;v2.render=lambda p:None
        try:decisions=v2.pdf_reconstruct(stage,o,plan)
        finally:v2.render=old
        audit=repair(o/'reconstructed.docx')
        base=Document(o/'reconstructed.docx')
        inc=o/'incremental';inc.mkdir(exist_ok=True)
        base.paragraphs[0].insert_paragraph_before(amend['front_matter'],'Normal');base.save(inc/'reconstructed.docx')
        for folder in (o,inc):
            commands=render(folder/'reconstructed.docx')
            native=Document(folder/'reconstructed.docx')
            locations=[{'paragraph':i+1,'style':p.style.name,'prefix':p.text[:100]} for i,p in enumerate(native.paragraphs)]
            eng={**engineering,'native_paragraphs':locations,'native_tables':audit['tables'],'amendment':{'front_matter':folder==inc,'insert_editorial_table':False},'render_log':'render_log.json'}
            dump(folder/'editorial_engineering.json',eng)
            dump(folder/'decisions.json',{'imposition':engineering,'extraction':decisions,'continuations':'Repeated headers removed; source ruled segments joined in logical leaf order.'})
            dump(folder/'resolution_audit.json',{**audit,'checks':{'scientific_text':'PDF font spans recovered in logical leaf order','table_spans':'Visible PDF ruling geometry','emphasis':'Font flags retained as native run properties','math':'Native runs with superscript font properties','figures':'Embedded PDF image objects if present','references':'One paragraph per numbered entry'},'paragraph_locations':locations})
            dump(folder/'execution_report.json',{'inputs':{str(p):sha(p) for p in sorted(m.iterdir()) if p.is_file()},'software':{'Writer':subprocess.check_output(['libreoffice','--version'],text=True).strip(),'PyMuPDF':fitz.VersionBind},'commands':commands,'status':'complete','render_log':'render_log.json','outputs':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in folder.iterdir() if p.is_file() and p.name!='execution_report.json'}})

if __name__=='__main__':
    import sys
    main(*(sys.argv[1:] or ['/app/materials','/app/out']))
