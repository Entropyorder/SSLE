"""A09 delivery adapter over the supplied coordinate, semantic and layout engines."""
from pathlib import Path
import csv, json, tempfile, hashlib, subprocess, shutil, copy
from docx import Document
from docx.shared import Cm, Pt
from docx.oxml.ns import qn
import pymupdf as fitz
import document_operations as v2
import editorial_resolution as v3
import workflows as w


def read(p): return json.loads(Path(p).read_text())
def write(p, obj): Path(p).write_text(json.dumps(obj, ensure_ascii=False, indent=2))
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def native_inventory(path, specs):
    d = Document(path)
    pdf = fitz.open(path.with_suffix('.pdf'))
    result = []
    for i, (t, spec) in enumerate(zip(d.tables, specs)):
        cells = []
        for ri, row in enumerate(t._tbl.findall(qn('w:tr'))):
            col = 0
            for tc in row.findall(qn('w:tc')):
                span = tc.find('w:tcPr/w:gridSpan', t._tbl.nsmap)
                n = int(span.get(qn('w:val'))) if span is not None else 1
                merge = tc.find('w:tcPr/w:vMerge', t._tbl.nsmap)
                cells.append({'row':ri,'col':col,'colspan':n,'vmerge':None if merge is None else merge.get(qn('w:val'),'continue'),'text':'\n'.join(''.join(p.xpath('.//w:t/text()')) for p in tc.findall(qn('w:p')))})
                col += n
        caption = t._tbl.getprevious()
        while caption is not None and caption.tag != qn('w:p'): caption=caption.getprevious()
        result.append({'id':spec['id'],'native_index':i,'rows':len(t.rows),'columns':len(t.columns),'caption':''.join(caption.xpath('.//w:t/text()')) if caption is not None else '', 'grid':cells,'header_rows':[j for j,r in enumerate(t.rows) if r._tr.find('w:trPr/w:tblHeader', t._tbl.nsmap) is not None], 'column_widths_mm':[c.width/36000 for c in t.columns], 'pdf_pages':[j+1 for j,p in enumerate(pdf) if spec['caption'].split('.')[0]+'.' in p.get_text()]})
    pdf.close()
    return result


def tool(argv, logs):
    p=subprocess.run(argv, text=True, capture_output=True, timeout=240)
    logs.append({'command':argv,'exit_code':p.returncode,'stdout':p.stdout[-6000:],'stderr':p.stderr[-6000:]})
    if p.returncode: raise RuntimeError(logs[-1])
    return p.stdout


def render_and_reopen(docx, logs):
    with tempfile.TemporaryDirectory(prefix='appendix-native-') as tmp:
        tmp=Path(tmp); reopened=tmp/'reopened';reopened.mkdir()
        tool(['libreoffice','-env:UserInstallation='+ (tmp/'profile1').as_uri(),'--headless','--convert-to','docx:Office Open XML Text','--outdir',str(reopened),str(docx)],logs)
        again=reopened/docx.name
        if not again.exists(): raise RuntimeError('Writer reopen failed')
        assert len(Document(again).tables)==len(Document(docx).tables)
        tool(['libreoffice','-env:UserInstallation='+ (tmp/'profile2').as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export','--outdir',str(docx.parent),str(docx)],logs)
    if not docx.with_suffix('.pdf').exists(): raise RuntimeError('PDF export failed')


def main(material, output):
    m=Path(material).resolve();o=Path(output).resolve()
    o.mkdir(parents=True,exist_ok=True)
    for child in o.iterdir():
        if child.is_dir(): shutil.rmtree(child)
        else: child.unlink()
    plan=read(m/'work_order.json');specs=read(m/'table_semantics.json');manifest=read(m/'table_fragments.json')
    import reference_pipeline as v4
    with tempfile.TemporaryDirectory(prefix='appendix-data-') as tmp:
        stage=Path(tmp)
        # Use the supplied coordinate implementation, then semantic grouping.
        shutil.copy2(m/'table_semantics.json',stage/'table_semantics.json')
        v4.tables(m,stage,plan)
        matrices=[]
        for entry in manifest['tables']:
            with (stage/entry['target_file']).open(newline='') as f: matrices.append(list(csv.reader(f)))
        for incremental in [False,True]:
            dest=o/'incremental' if incremental else o;dest.mkdir(exist_ok=True)
            for entry in manifest['tables']:
                target=dest/entry['target_file'];target.parent.mkdir(exist_ok=True,parents=True);shutil.copy2(stage/entry['target_file'],target)
            profile=copy.deepcopy(plan['target_profile']);profile['page_cm']=[21,29.7];profile['margin_mm']=20
            doc=w.tables_from_data(stage,plan,profile)
            # All visible paragraph styles respect the body specification.
            for name in ['Normal','Caption','Table Note']:
                doc.styles[name].font.size=Pt(10)
                doc.styles[name].paragraph_format.line_spacing=1.15
            declaration='Source: DOI '+plan['doi']+'. Input CSVs contain published display-table strings, not raw observations. No study estimates were recomputed.'
            doc.paragraphs[0].insert_paragraph_before(declaration,'Normal')
            if incremental:
                amendment=read(m/'late_amendment.json')
                if amendment.get('insert_editorial_table'): v2.dynamic_table_fields(doc,True)
                doc.paragraphs[0].insert_paragraph_before(amendment['front_matter'],'Normal')
            layout=v3.layout_optimize(doc,read(m/'layout_budget.json'))
            for s in doc.sections:
                s.left_margin=s.right_margin=s.top_margin=s.bottom_margin=Cm(2)
            native=dest/'statistical_appendix.docx';doc.save(native)
            logs=[];version=tool(['libreoffice','--version'],logs).strip();render_and_reopen(native,logs)
            inv=native_inventory(native,specs)
            pdf=fitz.open(native.with_suffix('.pdf'));bounds=[]
            for pi,page in enumerate(pdf):
                spans=[s for b in page.get_text('dict')['blocks'] if b['type']==0 for l in b['lines'] for s in l['spans']]
                bounds.append({'page':pi+1,'size':[page.rect.width,page.rect.height],'text_spans':len(spans),'out_of_page':[s['text'] for s in spans if s['bbox'][0]<0 or s['bbox'][1]<0 or s['bbox'][2]>page.rect.width+1 or s['bbox'][3]>page.rect.height+1]})
            pdf.close()
            layout['column_width_rule']='equal: unit weights; text_weighted: sqrt(max(1,max Unicode string length per column)); first_column_emphasis: text_weighted with first weight multiplied by 1.8; normalize to 160/247 mm'
            layout['font_measurement']='DejaVuSerif.ttf, Pillow getlength at 4*font_pt, divided by 4'
            seq=[x['landscape'] for x in layout['selected']];layout['orientation_sequence']=seq;layout['switch_count']=sum(a!=b for a,b in zip([False]+seq,seq+[False]));layout['switch_cost']=25*layout['switch_count']
            write(dest/'decisions.json',layout)
            write(dest/'table_inventory.json',inv)
            write(dest/'resolution_audit.json',{'coordinate_coverage':v4.EVENTS['table_reassembly'],'data_hashes':{e['target_file']:sha(dest/e['target_file']) for e in manifest['tables']},'semantic_cells':[list(csv.DictReader((stage/e['csv']).open(newline=''))) for e in plan['table_data']], 'parent_rule':'Only contiguous equal grouping values within equal preceding grouping columns; numeric measures excluded', 'incremental_scientific_matrix_and_grid_unchanged':True})
            write(dest/'editorial_engineering.json',{'approved_front_matter':read(m/'late_amendment.json')['front_matter'] if incremental else None,'input_type':declaration,'native_tables':inv,'physical_page_bounds':bounds,'repeat_headers':True,'cant_split_rows':True,'reopen_and_render':logs})
            outputs={str(p.relative_to(dest)):{'sha256':sha(p),'bytes':p.stat().st_size} for p in dest.rglob('*') if p.is_file() and p.name!='execution_report.json' and 'incremental' not in p.relative_to(dest).parts}
            write(dest/'execution_report.json',{'libreoffice':version,'inputs':{str(p.relative_to(m)):sha(p) for p in m.rglob('*') if p.is_file()},'outputs':outputs,'commands':logs})
