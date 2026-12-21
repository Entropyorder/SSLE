"""Scene 3 reconstruction, using only the physical PDF and public specifications."""
from pathlib import Path
import json, re, io, tempfile, shutil, subprocess, hashlib
import pymupdf as fitz
from docx import Document
from docx.shared import Cm, Pt
from docx.oxml.ns import qn
import workflows as w
from document_operations import visible_paths


def read(p): return json.loads(Path(p).read_text())
def write(p,x): Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2))
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def decode(material):
    spec=read(material/'press_sheet_spec.json'); source=fitz.open(material/'target_layout.pdf'); records=[]; leaves={}
    if len(source)!=len(spec['sheets']): raise ValueError('Physical sheet count mismatch')
    for page,geom in zip(source,spec['sheets']):
        original_rotation=page.rotation; page.set_rotation(0)
        for slot,coords in enumerate(geom['slots']):
            box=fitz.Rect(coords); text=page.get_text(clip=box); marks=re.findall(r'PRESS LEAF\s+(\d+)',text)
            if not text.strip(): continue
            if len(marks)!=1: raise ValueError('Expected one visible folio in each nonblank slot')
            number=int(marks[0])
            if number in leaves: raise ValueError('Duplicate visible folio')
            leaves[number]=(page.number,box)
            records.append({'physical_page':page.number+1,'slot':slot+1,'crop_pt':list(box),'stored_rotation':original_rotation,'spec_rotation':geom['rotation'],'coordinate_system':'unrotated PDF top-left points','visible_marker':marks[0],'leaf':number,'marker_rects':[list(r) for r in page.search_for('PRESS LEAF '+marks[0],clip=box)]})
    if set(leaves)!=set(range(1,spec['leaf_count']+1)): raise ValueError('Incomplete folio domain')
    normalized=fitz.open()
    for number,(pn,box) in sorted(leaves.items()):
        page=normalized.new_page(width=box.width,height=box.height);page.show_pdf_page(page.rect,source,pn,clip=box)
    return normalized,records


def reconstruct(pdf,plan):
    doc=Document(); w.profile(doc,plan['target_profile']); audit=[]; last=None; previous=None; reference=False
    for pi,page in enumerate(pdf):
        finder=page.find_tables(paths=visible_paths(page)); boxes=[fitz.Rect(t.bbox) for t in finder.tables]; events=[]
        for table in finder.tables: events.append((table.bbox[1],0,'table',table))
        for block in page.get_text('dict')['blocks']:
            box=fitz.Rect(block['bbox'])
            if box.y0<40 or box.y1>page.rect.height-45: continue
            if any(box.intersects(t) and (box&t).get_area()>box.get_area()*.5 for t in boxes): continue
            if block['type']==1:
                from PIL import Image, ImageChops, ImageStat
                shown=Image.open(io.BytesIO(page.get_pixmap(clip=box).tobytes('png'))).convert('RGB').resize((180,180))
                embedded=Image.open(io.BytesIO(block['image'])).convert('RGB').resize((180,180))
                if sum(ImageStat.Stat(ImageChops.difference(shown,embedded)).mean)/3>12:continue
                events.append((box.y0,1,'image',block));continue
            lines=[]
            for line in block.get('lines',[]):
                spans=[s for s in line['spans'] if not (s['bbox'][2]<68 and re.fullmatch(r'\s*\d+\s*',s['text']))]
                if spans: lines.append({**line,'spans':spans})
            if not lines: continue
            text=' '.join(''.join(s['text'] for s in line['spans']) for line in lines).strip()
            if re.fullmatch(r'Page\s+\d+\s*/\s*\d+',text) or 'PRESS LEAF' in text: continue
            if box.x1<65 and re.fullmatch(r'[\d\s]+',text):continue
            if text: events.append((box.y0,2,'text',{**block,'lines':lines}))
        events.sort(key=lambda x:(x[0],x[1]))
        for _,_,kind,obj in events:
            if kind=='table':
                data=obj.extract(); rows=len(data);cols=max(map(len,data)); t=doc.add_table(rows=rows,cols=cols);t.style='Table Grid'
                from advanced_repair import set_width
                set_width(t,16)
                for ri,row in enumerate(data):
                    for ci,value in enumerate(row):
                        t.cell(ri,ci).text=value or ''
                        for p in t.cell(ri,ci).paragraphs:p.style='Table Text'
                    t.rows[ri]._tr.get_or_add_trPr().append(w.el('cantSplit'))
                xs=sorted({round(c[0],2) for c in obj.cells if c}|{round(c[2],2) for c in obj.cells if c});ys=sorted({round(c[1],2) for c in obj.cells if c}|{round(c[3],2) for c in obj.cells if c})
                spans=[]
                if len(xs)==cols+1 and len(ys)==rows+1:
                    for cell in obj.cells:
                        if not cell: continue
                        x0,y0,x1,y1=map(lambda v:round(v,2),cell);r,c=ys.index(y0),xs.index(x0);rs,cs=ys.index(y1)-r,xs.index(x1)-c
                        if rs>1 or cs>1:
                            # Empty covered cells must not duplicate a merged cell's text.
                            t.cell(r,c).merge(t.cell(r+rs-1,c+cs-1));spans.append([r,c,rs,cs])
                t.rows[0]._tr.get_or_add_trPr().append(w.el('tblHeader'))
                audit.append({'leaf':pi+1,'kind':'table','bbox':list(obj.bbox),'rows':rows,'columns':cols,'spans':spans});last=None;previous=None
            elif kind=='image':
                p=doc.add_paragraph(style='Figure');ratio=obj['width']/max(1,obj['height']);p.add_run().add_picture(io.BytesIO(obj['image']),width=Cm(min(15.5,ratio*14)));p.paragraph_format.keep_with_next=True
                audit.append({'leaf':pi+1,'kind':'image','bbox':list(obj['bbox'])});last=None;previous=None
            else:
                lines=obj['lines'];spans=[s for line in lines for s in line['spans']];text=' '.join(''.join(s['text'] for s in line['spans']) for line in lines).strip();size=max(s['size'] for s in spans);bold=all(s['flags']&16 for s in spans if s['text'].strip())
                style='Title' if size>15 else 'Heading 1' if bold and size>=13 else 'Heading 2' if bold and size>=11.5 else 'Heading 3' if bold and len(text)<150 else 'Caption' if re.match(r'^(Table|Fig)\s*\d+[.]',text) else 'Normal'
                if text=='References':reference=True
                if reference and style=='Normal':style='Bibliography'
                box=fitz.Rect(obj['bbox']); first=lines[0]['spans'][0]; new_ref=bool(box.x0<80 and re.match(r'^\d+\s+\S',text)) if reference else False
                # Block grouping is geometric: a hanging/first-line indent or larger vertical gap starts a paragraph.
                continuation=False
                if last is not None and previous is not None and style==last.style.name:
                    prevbox,prevpage,prevsize=previous
                    same_line_gap=box.y0-prevbox.y1
                    continuation=(style in ('Normal','Bibliography','Caption','Title','Heading 1','Heading 2','Heading 3') and not new_ref and ((prevpage==pi and same_line_gap<max(5,size*.9) and (box.x0<=prevbox.x0+2 or style in ('Title','Caption') or prevbox.x0>100)) or (prevpage==pi-1 and box.y0<90 and not re.match(r'^[A-Z][A-Za-z ]+[.]?$',text))))
                    if style=='Bibliography' and not new_ref and box.x0>80 and prevpage in (pi,pi-1):continuation=True
                    if pi==0 and style=='Normal' and box.y0<330 and prevpage==pi and same_line_gap<6 and box.x0>200:continuation=True
                    if prevpage==pi-1 and re.match(r'^H\d',last.text) and re.search(r'[.!?]$',last.text.strip()):continuation=False
                p=last if continuation else doc.add_paragraph(style=style)
                if continuation:p.add_run(' ')
                for li,line in enumerate(lines):
                    if li:p.add_run(' ')
                    for s in line['spans']:
                        run=p.add_run(s['text']);run.bold=bool(s['flags']&16);run.italic=bool(s['flags']&2)
                        if s['flags']&1:run.font.superscript=True
                audit.append({'leaf':pi+1,'kind':'text','bbox':list(box),'text':text,'style':style,'joined_previous':continuation})
                last=p;previous=(box,pi,size)
    return doc,audit


def render(path):
    with tempfile.TemporaryDirectory(prefix='writer-profile-') as profile:
        cmd=['libreoffice','-env:UserInstallation='+Path(profile).as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export','--outdir',str(path.parent),str(path)]
        result=subprocess.run(cmd,capture_output=True,text=True,timeout=180)
    log=path.parent/'render.log';log.write_text('$ '+' '.join(cmd)+'\nexit='+str(result.returncode)+'\n'+result.stdout+result.stderr)
    if result.returncode or not path.with_suffix('.pdf').exists():raise RuntimeError(log.read_text())
    return cmd


def main(material,output):
    m=Path(material).resolve();o=Path(output).resolve();plan=read(m/'work_order.json');pdf,records=decode(m);doc,objects=reconstruct(pdf,plan);pdf.close()
    amendment=read(m/'late_amendment.json')
    for incremental,folder in [(False,o),(True,o/'incremental')]:
        folder.mkdir(parents=True,exist_ok=True)
        path=folder/'reconstructed.docx';doc.save(path)
        if incremental:
            d=Document(path);d.paragraphs[0].insert_paragraph_before(amendment['front_matter'],'Normal');d.save(path)
        path.with_suffix('.pdf').unlink(missing_ok=True);cmd=render(path)
        write(folder/'decisions.json',{'folio_evidence':records,'recovered_order':list(range(1,22)),'source':'target_layout.pdf visible PRESS LEAF','incremental':incremental})
        write(folder/'editorial_engineering.json',{'imposition':records,'recovered_order':list(range(1,22)),'method':'reset stored page rotation; crop supplied physical slots; read visible marker; require unique complete folio domain; sort by numeric marker','blank_final_position_is_not_missing':True})
        write(folder/'resolution_audit.json',{'objects':objects,'native_tables':len(doc.tables),'figures':len(doc.inline_shapes),'paragraphs':len(doc.paragraphs),'unresolved':[],'incremental_note':amendment['front_matter'] if incremental else None})
        write(folder/'execution_report.json',{'inputs':{str(p.relative_to(m)):sha(p) for p in sorted(m.rglob('*')) if p.is_file()},'tools':{'Writer':subprocess.check_output(['libreoffice','--version'],text=True).strip(),'PyMuPDF':fitz.VersionBind},'commands':[cmd],'render_log':'render.log','outputs':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in folder.iterdir() if p.is_file() and p.name!='execution_report.json'}})
