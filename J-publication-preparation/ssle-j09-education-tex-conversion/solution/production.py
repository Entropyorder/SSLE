"""Offline A05 production entry, using the supplied V4 lexical expander."""
from pathlib import Path
import hashlib, json, re, shutil, subprocess, tempfile
from docx import Document
from docx.shared import Pt, Cm
from docx.oxml.ns import qn
from base_layout import el
from reference_pipeline import macro_expand
from workflows import profile

MATERIAL=Path('/app/materials')
from tex_tables import normalize_tables
from copy import deepcopy
from docx.oxml import OxmlElement
OUTPUT=Path('/app/out')

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,obj): p.write_text(json.dumps(obj,ensure_ascii=False,indent=2))
def execute(argv,cwd=None):
    cp=subprocess.run(argv,cwd=cwd,text=True,capture_output=True,timeout=150)
    record={'argv':argv,'returncode':cp.returncode,'stdout':cp.stdout[-4000:],'stderr':cp.stderr[-4000:]}
    if cp.returncode: raise RuntimeError(json.dumps(record))
    return record

def make_edition(destination, note=None):
    destination.mkdir(parents=True,exist_ok=True)
    logs=[]
    plan=json.loads((MATERIAL/'work_order.json').read_text())
    raw=(MATERIAL/'latex/sections/body.tex').read_text()
    definitions=(MATERIAL/'latex/macros.tex').read_text()
    expanded=macro_expand(definitions+'\n'+raw)
    expanded,merges=normalize_tables(expanded)
    with tempfile.TemporaryDirectory(prefix='article-production-') as temp:
        stage=Path(temp)/'latex'
        shutil.copytree(MATERIAL/'latex',stage)
        (stage/'sections/body.tex').write_text(expanded)
        (stage/'macros.tex').write_text('% Expanded in source order by finite lexical interpreter.\n')
        target=destination/'editable.docx'
        logs.append(execute(['pandoc','main.tex','--from=latex','--to=docx','--reference-doc='+str(MATERIAL/'target_template.docx'),'--resource-path=.','-o',str(target)],cwd=stage))
        doc=Document(target)
        profile(doc,plan['target_profile'])
        for table,spans in zip(doc.tables,merges):
            for row,col,lastrow,lastcol in spans:
                table.cell(row,col).merge(table.cell(lastrow,lastcol))
        for p in doc.paragraphs:
            if p.style.name in ('Body Text','First Paragraph','Compact'): p.style='Normal'
        for ti,table in enumerate(doc.tables):
            table.style='Table Grid'
            n=len(table.columns);width=24.7 if n>=8 else 16.0
            widths=[width/n]*n
            if n==5 and 'Teacher-student' in table.cell(1,2).text:widths=[2.2,2.4,7.0,1.8,2.6]
            if n>=8:
                preceding=OxmlElement('w:p');following=OxmlElement('w:p')
                table._tbl.addprevious(preceding);table._tbl.addnext(following)
                for node,landscape in ((preceding,False),(following,True)):
                    pp=OxmlElement('w:pPr');node.append(pp)
                    section=deepcopy(doc.sections[-1]._sectPr)
                    typ=section.find(qn('w:type'))
                    if typ is None:typ=el('type');section.append(typ)
                    typ.set(qn('w:val'),'nextPage')
                    pg=section.find(qn('w:pgSz'))
                    pg.set(qn('w:w'),'16838' if landscape else '11906');pg.set(qn('w:h'),'11906' if landscape else '16838')
                    pg.set(qn('w:orient'),'landscape' if landscape else 'portrait');pp.append(section)
            for col,w in zip(table.columns,widths):col.width=Cm(w)
            for row in table.rows:
                col=0
                for tc in row._tr.tc_lst:
                    span=tc.grid_span;tc.get_or_add_tcPr().get_or_add_tcW().set(qn('w:w'),str(round(sum(widths[col:col+span])*567)));col+=span
            for x in table._tbl.xpath('./w:tblPr/w:tblW'):x.set(qn('w:w'),str(round(width*567)));x.set(qn('w:type'),'dxa')
            margins=el('tblCellMar')
            for side in ('left','right'):margins.append(el(side,w=35,type='dxa'))
            table._tbl.tblPr.append(margins)
            for row in table.rows:
                for cell in row.cells:
                    for p in cell.paragraphs:
                        p.paragraph_format.space_before=Pt(0);p.paragraph_format.space_after=Pt(2)
                        p.style='Table Text'
                        for run in p.runs:
                            run.font.name='DejaVu Serif'; run.font.size=Pt(9)
            # Explicit whole-table width, cell margins and row sizing prevent clipping.
            for tr in table._tbl.xpath('./w:tr'):
                for h in tr.xpath('./w:trPr/w:trHeight'):h.getparent().remove(h)
            for tc in table._tbl.xpath('.//w:tc'):
                for x in tc.xpath('./w:tcPr/w:tcFitText|./w:tcPr/w:noWrap'):x.getparent().remove(x)
                paragraphs=tc.xpath('./w:p')
                for p in paragraphs[1:]:
                    if not p.xpath('.//w:t|.//w:drawing|.//m:oMath'):tc.remove(p)
            for row in table.rows[:[1,1,2,1,2,2,3][ti]]:
                tr=row._tr.get_or_add_trPr()
                if tr.find(qn('w:tblHeader')) is None: tr.append(el('tblHeader'))
        for shape in doc.inline_shapes:
            factor=min(1,float(Cm(15.5))/shape.width)
            shape.width=int(shape.width*factor); shape.height=int(shape.height*factor)
        if note:
            p=doc.paragraphs[0].insert_paragraph_before(note,'Normal')
            p.paragraph_format.space_after=Pt(12)
        doc.save(target)
        with tempfile.TemporaryDirectory(prefix='writer-profile-') as prof:
            logs.append(execute(['libreoffice','-env:UserInstallation='+Path(prof).as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export:{"UseTaggedPDF":{"type":"boolean","value":"true"},"ExportBookmarks":{"type":"boolean","value":"true"}}','--outdir',str(destination),str(target)]))
        if not (destination/'editable.pdf').is_file(): raise RuntimeError('Writer produced no PDF')
    # Source locations and actual native destination identities, rather than claimed success flags.
    tables=[]
    for ti,table in enumerate(doc.tables,1):
        tables.append({'table':ti,'rows':[[{'column':ci+1,'text':c.text} for ci,c in enumerate(row.cells)] for row in table.rows]})
    write(destination/'decisions.json',{'sources':['latex/macros.tex','latex/sections/body.tex'],'policy':'Lexical definitions copied at brace group entry; local renewcommand does not escape. Optional arguments bind before mandatory groups; default empty optional text is retained. Nested calls expand using the definition at their invocation.','expanded_source_sha256':hashlib.sha256(expanded.encode()).hexdigest(),'local_cell_bindings':[{'source':'latex/sections/body.tex','line':i,'source_text':line,'expansion':macro_expand(definitions+'\n'+raw[:raw.find(line)]+line).splitlines()[-1]} for i,line in enumerate(raw.splitlines(),1) if '\\CellPair' in line and not line.startswith('\\newcommand')]})
    write(destination/'resolution_audit.json',{'source':'latex/sections/body.tex','source_sha256':sha(MATERIAL/'latex/sections/body.tex'),'tables':tables,'math_objects':len(doc._element.xpath('.//m:oMath')),'headings':[{'text':p.text,'style':p.style.name} for p in doc.paragraphs if p.style.name.startswith('Heading')],'source_math_note':'RatioWrapper expands to Ratio, then frac with original numerator and denominator.'})
    write(destination/'editorial_engineering.json',{'applied_profile':plan['target_profile'],'table_font_pt':9,'header_repeat':True,'front_matter':note,'insert_editorial_table':False,'boundary':'Editorial note precedes the original article title as a separate paragraph; all article content is regenerated from original input.','render':logs[-1]})
    versions={tool:execute([tool,'--version'])['stdout'].splitlines()[0] for tool in ['libreoffice','pandoc','xelatex']}
    write(destination/'execution_report.json',{'commands':logs,'tool_versions':versions,'inputs':{str(p.relative_to(MATERIAL)):sha(p) for p in sorted(MATERIAL.rglob('*')) if p.is_file()},'outputs':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in destination.iterdir() if p.is_file() and p.name!='execution_report.json'},'rebuilt_from_original':True})

def main():
    if OUTPUT.exists(): shutil.rmtree(OUTPUT)
    make_edition(OUTPUT)
    note=json.loads((MATERIAL/'late_amendment.json').read_text())
    if note.get('insert_editorial_table') is not False: raise ValueError('Unsupported amendment')
    make_edition(OUTPUT/'incremental',note['front_matter'])

if __name__=='__main__': main()
