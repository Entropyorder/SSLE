"""Native scene-eight implementation using the supplied editorial helpers."""
from pathlib import Path
import copy, json, re, shutil, hashlib, subprocess, tempfile, sys
from lxml import etree as E
from docx import Document
from docx.shared import Pt
from docx.oxml.ns import qn
from docx.opc.part import Part
from docx.opc.packuri import PackURI
import workflows as w
from base_layout import el


def text(x):
    return ''.join(x.itertext()) if False else ''.join(x.xpath('.//w:t/text()'))


def field(code, value, rpr=None):
    f=el('fldSimple', instr=' '+code+' ')
    r=el('r')
    if rpr is not None:r.append(copy.deepcopy(rpr))
    t=el('t');t.text=str(value);r.append(t);f.append(r)
    return f


def patch(p, pattern, build):
    # Operate only on text-bearing runs, preserving paragraph/math/other run nodes.
    for t in list(p.xpath('.//w:t')):
        s=t.text or '';matches=list(re.finditer(pattern,s))
        if not matches:continue
        run=t.getparent()
        if run.tag!=qn('w:r'):raise ValueError('Unexpected text container')
        rp=run.find(qn('w:rPr'));cursor=0;items=[]
        for match in matches:
            if match.start()>cursor:
                rr=el('r');
                if rp is not None:rr.append(copy.deepcopy(rp))
                tt=el('t');tt.text=s[cursor:match.start()];tt.set('{http://www.w3.org/XML/1998/namespace}space','preserve');rr.append(tt);items.append(rr)
            items.extend(build(match,rp));cursor=match.end()
        if cursor<len(s):
            rr=el('r')
            if rp is not None:rr.append(copy.deepcopy(rp))
            tt=el('t');tt.text=s[cursor:];tt.set('{http://www.w3.org/XML/1998/namespace}space','preserve');rr.append(tt);items.append(rr)
        # Runs in the supplied input have a single text child. Preserve other children.
        pos=run.index(t);run.remove(t)
        for node in items:run.addprevious(node)
        if len(run)==0 or (len(run)==1 and run[0].tag==qn('w:rPr')):run.getparent().remove(run)


def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(p,obj):Path(p).write_text(json.dumps(obj,ensure_ascii=False,indent=2))


def build(material, output):
    m=Path(material).resolve();o=Path(output).resolve()
    plan=json.loads((m/'work_order.json').read_text());amend=json.loads((m/'late_amendment.json').read_text())
    # Fail before deleting previous output on invalid/missing input.
    source=Document(m/'manual_notes.docx');notes=plan['notes'];refs=plan['crossrefs']
    captions=[];blocks=[]
    for ref in refs:
        matches=[p for p in source.paragraphs if text(p._p).startswith(ref['label']+'.')]
        if len(matches)!=1:raise ValueError('Ambiguous caption '+ref['label'])
        cap=matches[0];tbl=cap._p.getnext()
        if tbl.tag!=qn('w:tbl'):raise ValueError('Missing table '+ref['label'])
        captions.append(text(cap._p));block=[cap._p,tbl];n=tbl.getnext()
        while n is not None and n.tag==qn('w:p'):
            style=n.find('w:pPr/w:pStyle',{'w':qn('w:p')[1:].split('}')[0]})
            if style is None or style.get(qn('w:val'))!='TableNote':break
            block.append(n);n=n.getnext()
        blocks.append(block)
    for n in notes:
        if sum(n['manual_marker'] in text(p._p) for p in source.paragraphs)!=1:raise ValueError('Missing/duplicate note marker')
    o.mkdir(parents=True,exist_ok=True)
    for name in ['incremental','reordered']:
        if (o/name).exists():shutil.rmtree(o/name)
    maps={};runs=[]
    for variant in ['baseline','incremental','reordered']:
        dest=o if variant=='baseline' else o/variant;dest.mkdir(parents=True,exist_ok=True)
        d=Document(m/'manual_notes.docx');w.profile(d,plan['target_profile'])
        # Global profile changes appearance only; all original content objects retained.
        remove={'Editorial endnotes'}|{n['endnote_text'] for n in notes}
        for p in list(d.paragraphs):
            if text(p._p) in remove:p._p.getparent().remove(p._p)
        targets={};tableinfo=[]
        for idx,(ref,original) in enumerate(zip(refs,captions)):
            p=next(p for p in d.paragraphs if text(p._p)==original);targets[ref['label']]=p
        if variant=='reordered':
            first=targets[refs[0]['label']]._p;last=targets[refs[-1]['label']]._p
            moving=[last,last.getnext()];n=moving[-1].getnext()
            while n is not None and n.tag==qn('w:p'):
                st=n.find(qn('w:pPr'))
                st=None if st is None else st.find(qn('w:pStyle'))
                if st is None or st.get(qn('w:val'))!='TableNote':break
                moving.append(n);n=n.getnext()
            for node in moving:node.getparent().remove(node);first.addprevious(node)
        if variant!='baseline':
            anchor=d.paragraphs[0];anchor.insert_paragraph_before(amend['front_matter'],'Normal')
            cap=anchor.insert_paragraph_before('Table 1. Editorial distribution checklist (non-research workflow).','Caption')
            # Editorial table precedes all scientific tables, after approved front matter.
            tab=d.add_table(rows=2,cols=2);tab.style='Table Grid'
            for cell,s in zip([tab.cell(0,0),tab.cell(0,1),tab.cell(1,0),tab.cell(1,1)],['Editorial workflow','Status (not research data)','Public source content','Retained']):cell.text=s
            tab._tbl.getparent().remove(tab._tbl);cap._p.addnext(tab._tbl)
            patch(cap._p,r'(?<=Table )1',lambda match,rp:[field('SEQ Table \\* ARABIC',1,rp)])
        order=sorted(refs,key=lambda r:list(d._element.body).index(targets[r['label']]._p))
        numbers={r['label']:i+1+(variant!='baseline') for i,r in enumerate(order)}
        for idx,ref in enumerate(refs,1):
            p=targets[ref['label']];label=ref['label'];number=numbers[label];name='table_object_'+str(idx)
            # Bookmark wraps the label plus actual SEQ, but excludes caption description.
            def caption_replace(match,rp,number=number,idx=idx,name=name):
                a=el('bookmarkStart',id=1000+idx,name=name);b=el('bookmarkEnd',id=1000+idx)
                r=el('r');t=el('t');t.text='Table ';t.set('{http://www.w3.org/XML/1998/namespace}space','preserve');r.append(t)
                return [a,r,field('SEQ Table \\* ARABIC',number,rp),b]
            patch(p._p,re.escape(label),caption_replace);p.paragraph_format.keep_with_next=True
            tableinfo.append({'original':label,'number':number,'bookmark':name,'caption':text(p._p)})
        # Convert both fixture pointers and the original article's inline table references.
        bylabel={x['original']:x for x in tableinfo};bymarker={r['marker']:r['label'] for r in refs}
        pattern='|'.join(re.escape(x) for x in sorted(list(bylabel)+list(bymarker),key=len,reverse=True))
        for p in d.paragraphs:
            if any(p._p is x._p for x in targets.values()):continue
            def convert(match,rp):
                label=bymarker.get(match.group(),match.group());v=bylabel[label]
                return [field('REF '+v['bookmark']+' \\h','Table '+str(v['number']),rp)]
            patch(p._p,pattern,convert)
        root=E.Element(qn('w:footnotes'),nsmap={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'})
        for ident,kind in [(-1,'separator'),(0,'continuationSeparator')]:
            fn=el('footnote',id=ident,type=kind);p=el('p');r=el('r');r.append(el(kind));p.append(r);fn.append(p);root.append(fn)
        noteinfo=[]
        for idx,n in enumerate(notes,1):
            p=next(p for p in d.paragraphs if n['manual_marker'] in text(p._p));name='note_marker_'+str(idx)
            def insert_note(match,rp,idx=idx,name=name):
                r=el('r')
                if rp is not None:r.append(copy.deepcopy(rp))
                rpr=r.find(qn('w:rPr'))
                if rpr is None:rpr=el('rPr');r.insert(0,rpr)
                rpr.append(el('vertAlign',val='superscript'));r.append(el('footnoteReference',id=idx))
                return [el('bookmarkStart',id=2000+idx,name=name),r,el('bookmarkEnd',id=2000+idx)]
            patch(p._p,re.escape(n['manual_marker']),insert_note)
            nav=el('p');r=el('r');t=el('t');t.text='Editorial navigation: see note ';t.set('{http://www.w3.org/XML/1998/namespace}space','preserve');r.append(t);nav.append(r);nav.append(field('NOTEREF '+name+' \\h',idx));p._p.addnext(nav)
            fn=el('footnote',id=idx);fp=el('p');pp=el('pPr');pp.append(el('spacing',line='240',lineRule='auto'));fp.append(pp)
            rr=el('r');rr.append(el('footnoteRef'));fp.append(rr);rr=el('r');rr.append(el('rPr'));rr[0].append(el('sz',val=18));rr[0].append(el('rFonts',ascii='DejaVu Serif',hAnsi='DejaVu Serif'));t=el('t');t.text=' '+n['text'];t.set('{http://www.w3.org/XML/1998/namespace}space','preserve');rr.append(t);fp.append(rr);fn.append(fp);root.append(fn)
            noteinfo.append({'original':n['id'],'number':idx,'bookmark':name,'anchor':n['anchor_prefix'],'text':n['text']})
        part=Part(PackURI('/word/footnotes.xml'),'application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml',E.tostring(root,xml_declaration=True,encoding='UTF-8'),d.part.package);d.part.relate_to(part,'http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes')
        for tab in d.tables:
            # Legacy floating anchors/exact heights can silently hide continuation
            # rows after front-matter repagination. Keep all cells, let Writer flow.
            for node in tab._tbl.xpath('./w:tblPr/w:tblpPr|./w:tr/w:trPr/w:trHeight|./w:tr/w:trPr/w:cantSplit|.//w:tcPr/w:noWrap'):
                node.getparent().remove(node)
            for i,row in enumerate(tab.rows):
                if i==0:
                    trpr=row._tr.get_or_add_trPr();trpr.append(el('tblHeader',val='true'))
                for cell in row.cells:
                    for p in cell.paragraphs:
                        p.style='Table Text'
                        pp=p._p.get_or_add_pPr()
                        for node in list(pp):
                            if node.tag in {qn('w:spacing'),qn('w:ind'),qn('w:framePr'),qn('w:keepNext'),qn('w:keepLines'),qn('w:pageBreakBefore')}:
                                pp.remove(node)
                        p.paragraph_format.keep_with_next=False
                        p.paragraph_format.keep_together=False
                        p.paragraph_format.page_break_before=False
                        for run in p.runs:run.font.name='DejaVu Serif';run.font.size=Pt(9)
        docpath=dest/'linked.docx';d.save(docpath)
        with tempfile.TemporaryDirectory(prefix='writer-scene8-') as profile:
            cmd=['libreoffice','-env:UserInstallation='+Path(profile).as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export','--outdir',str(dest),str(docpath)]
            docpath.with_suffix('.pdf').unlink(missing_ok=True)
            proc=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
            log=dest/'writer.log';log.write_text('COMMAND '+json.dumps(cmd)+'\nEXIT '+str(proc.returncode)+'\nSTDOUT\n'+proc.stdout+'\nSTDERR\n'+proc.stderr)
            if proc.returncode or not docpath.with_suffix('.pdf').exists():raise RuntimeError(log.read_text())
        maps[variant]={'tables':tableinfo,'notes':noteinfo}
        runs.append({'variant':variant,'inputs':{p.name:digest(p) for p in m.iterdir() if p.is_file()},'command':cmd,'exit_code':proc.returncode,'log':str(log.relative_to(o)),'outputs':{str(p.relative_to(o)):digest(p) for p in [docpath,docpath.with_suffix('.pdf'),log]}})
    dump(o/'link_map.json',maps)
    dump(o/'resolution_audit.json',{'variants':maps,'verification':'Stable original captions identify tables; native bookmarks enclose label fields or footnote reference marks. Physical order determines current sequence.'})
    dump(o/'decisions.json',{'approved':amend,'editorial_table':'Non-research workflow checklist, no scientific data invented.','variants':list(maps),'source':'Always manual_notes.docx, never previous outputs.'})
    dump(o/'editorial_engineering.json',{'variants':maps,'method':'Surgical text-node replacement retaining OMML and adjacent runs; SEQ/REF/NOTEREF are native fields; footnotes have an OPC relationship.','update':'Current caches independently derived from physical order; Writer renders each current DOCX using isolated profiles.'})
    dump(o/'execution_report.json',{'variants':runs,'runtime':subprocess.check_output(['libreoffice','--version'],text=True).strip(),'source_sha256':digest(m/'manual_notes.docx')})

if __name__=='__main__':
    build(sys.argv[1] if len(sys.argv)>1 else '/app/materials',sys.argv[2] if len(sys.argv)>2 else '/app/out')
