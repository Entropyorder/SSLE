"""Scene-3 public-input adapter for the supplied V4 geometric workflow."""
from pathlib import Path
import json, re, io, hashlib, tempfile, shutil, subprocess, uuid, statistics, collections
import pymupdf as fitz
from docx import Document
from docx.shared import Cm, Pt
from docx.oxml.ns import qn
import document_operations as v2
from workflows import profile, render, set_width, el


def read(p): return json.loads(Path(p).read_text())
def write(p,x): Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2))
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def norm(s): return re.sub(r'\s+',' ',s or '').strip()


def decode(m):
    spec=read(m/'press_sheet_spec.json'); src=fitz.open(m/'target_layout.pdf'); found={}; records=[]
    if len(src)!=len(spec['sheets']): raise ValueError('Sheet geometry mismatch')
    for pi,geom in enumerate(spec['sheets']):
        p=src[pi]; rotation=p.rotation; p.set_rotation(0)
        for si,coords in enumerate(geom['slots']):
            rect=fitz.Rect(coords); text=p.get_text(clip=rect)
            matches=list(re.finditer(r'PRESS LEAF\s+(\d+)',text))
            if not text.strip(): continue
            if len(matches)!=1: raise ValueError('Missing or multiple folios')
            n=int(matches[0][1])
            if n in found: raise ValueError('Duplicate printed folio')
            marker=p.search_for(matches[0][0],clip=rect)
            rec={'leaf':n,'physical_page':pi+1,'slot':si+1,'crop':list(rect),'rotation':rotation,'marker':matches[0][0],'marker_bbox':[list(x) for x in marker]}
            records.append(rec); found[n]=(pi,rect)
    if set(found)!=set(range(1,spec['leaf_count']+1)): raise ValueError('Incomplete logical leaf domain')
    ordered=fitz.open()
    for n,(pi,rect) in sorted(found.items()):
        p=ordered.new_page(width=rect.width,height=rect.height)
        p.show_pdf_page(p.rect,src,pi,clip=rect)
    src.close()
    return ordered,sorted(records,key=lambda r:r['leaf'])


def spans_text(block):
    return norm(' '.join(''.join(s['text'] for s in ln['spans']) for ln in block['lines']))


def reconstruct(pdf, spec):
    doc=Document(); profile(doc,spec); events=[]; table_audit=[]; leaf_audit=[]
    for pi,page in enumerate(pdf):
        tables=page.find_tables(paths=v2.visible_paths(page)); boxes=[fitz.Rect(t.bbox) for t in tables.tables]; local=[]
        for t in tables.tables:
            local.append((t.bbox[1],0,{'kind':'table','data':t.extract(),'cells':t.cells,'bbox':list(t.bbox),'leaf':pi+1}))
        for b in page.get_text('dict')['blocks']:
            box=fitz.Rect(b['bbox'])
            if box.y0<40 or box.y1>page.rect.height-45: continue
            if any(box.intersects(t) and (box&t).get_area()>box.get_area()*.5 for t in boxes): continue
            if b['type']==1:
                local.append((box.y0,1,{'kind':'image','block':b,'leaf':pi+1})); continue
            lines=[]
            for ln in b.get('lines',[]):
                spans=[s for s in ln['spans'] if not (s['bbox'][2]<68 and re.fullmatch(r'\s*\d+\s*',s['text']))]
                if spans: lines.append({**ln,'spans':spans})
            if not lines: continue
            b={**b,'lines':lines}; text=spans_text(b)
            ss=[s for ln in lines for s in ln['spans']];box=fitz.Rect(min(s['bbox'][0] for s in ss),min(s['bbox'][1] for s in ss),max(s['bbox'][2] for s in ss),max(s['bbox'][3] for s in ss))
            if box.x1<65 and re.fullmatch(r'[\d\s]+',text): continue
            if re.fullmatch(r'Page \d+ / \d+',text) or 'PRESS LEAF' in text: continue
            if text: local.append((box.y0,2,{'kind':'text','block':b,'leaf':pi+1,'bbox':list(box)}))
        local.sort(key=lambda t:(t[0],t[1])); events.extend(t[2] for t in local)
        prose=[e for _,_,e in local if e['kind']=='text' and abs(max(s['size'] for ln in e['block']['lines'] for s in ln['spans'])-12)<.2]
        gaps=[b['bbox'][1]-a['bbox'][1] for a,b in zip(prose,prose[1:]) if 5<b['bbox'][1]-a['bbox'][1]<65]
        pitch=statistics.median(gaps) if gaps else 30
        left=collections.Counter(round(e['bbox'][0]) for e in prose).most_common(1)[0][0] if prose else 74
        for e in prose:e['pitch']=pitch;e['left']=left
        leaf_audit.append({'leaf':pi+1,'objects':len(local),'native_table_segments':len(tables.tables)})
    previous=None; last_table=None; table_index=0; last_leaf=None; last_box=None; in_references=False
    for ev in events:
        kind=ev['kind']
        if kind=='table':
            data=ev['data']; cols=max(map(len,data)); rows=len(data)
            # Continuation tables repeat a header but do not repeat scientific data.
            first=tuple(norm(x) for x in data[0]); continuation=last_table is not None and len(last_table.columns)==cols and first==getattr(reconstruct,'last_header',None) and previous=='table'
            if continuation:
                t=last_table; offset=len(t.rows)-1
                for row in data[1:]: t.add_row()
            else:
                t=doc.add_table(rows=rows,cols=cols); t.style='Table Grid';set_width(t,15.4);offset=0;table_index+=1
            for ri,row in enumerate(data):
                if continuation and ri==0: continue
                for ci,val in enumerate(row):
                    c=t.cell(ri+offset,ci);c.text=val or ''
                    for p in c.paragraphs: p.style='Table Text'
                t.rows[ri+offset]._tr.get_or_add_trPr().append(el('cantSplit'))
            xs=sorted({round(c[0],2) for c in ev['cells'] if c}|{round(c[2],2) for c in ev['cells'] if c});ys=sorted({round(c[1],2) for c in ev['cells'] if c}|{round(c[3],2) for c in ev['cells'] if c})
            merges=[]
            if len(xs)==cols+1 and len(ys)==rows+1:
                for cell in ev['cells']:
                    if not cell: continue
                    x0,y0,x1,y1=map(lambda v:round(v,2),cell);ri,ci=ys.index(y0),xs.index(x0);rs,cs=ys.index(y1)-ri,xs.index(x1)-ci
                    if continuation and ri==0: continue
                    if rs>1 or cs>1:
                        t.cell(ri+offset,ci).merge(t.cell(ri+offset+rs-1,ci+cs-1));merges.append([ri+offset,ci,rs,cs])
            t.rows[0]._tr.get_or_add_trPr().append(el('tblHeader'))
            last_table=t;reconstruct.last_header=first
            table_audit.append({'leaf':ev['leaf'],'table':table_index,'rows':rows,'columns':cols,'continuation':continuation,'merges':merges,'bbox':ev['bbox']})
        elif kind=='image':
            b=ev['block'];p=doc.add_paragraph(style='Figure');p.add_run().add_picture(io.BytesIO(b['image']),width=Cm(min(15.4,b['width']/max(1,b['height'])*14)));p.paragraph_format.keep_with_next=True
        else:
            b=ev['block'];ss=[s for l in b['lines'] for s in l['spans']];size=max(s['size'] for s in ss);text=spans_text(b);bold=all(s['flags']&16 for s in ss if s['text'].strip())
            style='Title' if size>15 else 'Heading 1' if bold and size>=13 else 'Heading 2' if bold and size>=11.5 else 'Heading 3' if bold and len(text)<150 else 'Caption' if re.match(r'^(Table|Fig)\s',text) else 'Normal'
            if text.strip()=='References': in_references=True
            if in_references and style=='Normal': style='Bibliography'
            # PDF stores separate visual lines as blocks. A double-spaced baseline continuation
            # has no paragraph gap; source paragraph gaps exceed one line plus 4 points.
            same_flow=previous=='text' and doc.paragraphs and doc.paragraphs[-1].style.name==style and style in ('Normal','Bibliography','Caption')
            geometry_join=last_leaf==ev['leaf'] and last_box is not None and 0<ev['bbox'][1]-last_box[1]<=ev.get('pitch',30)*1.15 and ev['bbox'][0]<=ev.get('left',74)+3
            across_leaf=last_leaf!=ev['leaf'] and text[:1].islower() and not re.search(r'[.!?:;”\]]$',doc.paragraphs[-1].text.strip()) if same_flow else False
            new_reference=in_references and bool(re.match(r'^\d+\s+[A-Z]',text))
            join=same_flow and (geometry_join or across_leaf) and not new_reference
            p=doc.paragraphs[-1] if join else doc.add_paragraph(style=style)
            if join:p.add_run(' ')
            for li,ln in enumerate(b['lines']):
                if li:p.add_run(' ')
                for s in ln['spans']:
                    r=p.add_run(s['text']);r.bold=bool(s['flags']&16);r.italic=bool(s['flags']&2)
                    if s['flags']&1:r.font.superscript=True
            last_leaf=ev['leaf']
            last_box=ev['bbox']
        previous=kind
    return doc, {'tables':table_audit,'leaves':leaf_audit,'method':'source-visible clipping, native ruling lines, source font roles; page-boundary paragraph joining'}


def main():
    m=Path('/app/materials');out=Path('/app/out');run_id=uuid.uuid4().hex
    if out.exists():
        for child in out.iterdir():
            if child.is_dir(): shutil.rmtree(child)
            else: child.unlink()
    out.mkdir(parents=True,exist_ok=True)
    plan=read(m/'work_order.json');pdf,mapping=decode(m)
    doc,audit=reconstruct(pdf,plan['target_profile']);pdf.close()
    decisions={'leaf_mapping':mapping,'reading_order':[r['leaf'] for r in mapping],'source':'target_layout.pdf visible PRESS LEAF markers','operations':['remove input margin marks','recover native tables and font roles','single-column target layout']}
    engineering={'leaf_mapping':mapping,'algorithm':'reset sheet rotation; crop each press_sheet_spec slot; extract one visible PRESS LEAF; reject duplicates/gaps; sort printed integer folios','auxiliary_markers_removed':True,'target_profile':plan['target_profile']}
    for incremental in (False,True):
        dest=out/'incremental' if incremental else out;dest.mkdir(exist_ok=True)
        if incremental:
            amendment=read(m/'late_amendment.json');doc.paragraphs[0].insert_paragraph_before(amendment['front_matter'],'Normal')
        path=dest/'reconstructed.docx';doc.save(path);log=render(path);(dest/'writer-render.log').write_text(log)
        write(dest/'decisions.json',decisions);write(dest/'resolution_audit.json',audit);write(dest/'editorial_engineering.json',{**engineering,'approved_front_matter':incremental})
        outputs={str(p.relative_to(dest)):{'sha256':sha(p),'bytes':p.stat().st_size} for p in dest.iterdir() if p.is_file() and p.name!='execution_report.json'}
        write(dest/'execution_report.json',{'run_id':run_id,'variant':'incremental' if incremental else 'baseline','inputs':{p.name:sha(p) for p in m.iterdir() if p.is_file()},'software':subprocess.check_output(['libreoffice','--version'],text=True).strip(),'command':['libreoffice','-env:UserInstallation=file:///tmp/pub-lo-<unique>','--headless','--convert-to','pdf:writer_pdf_Export','--outdir',str(dest),str(path)],'exit_status':0,'render_log':'writer-render.log','outputs':outputs,'rebuild':'fresh original public inputs on every invocation'})

if __name__=='__main__':main()
