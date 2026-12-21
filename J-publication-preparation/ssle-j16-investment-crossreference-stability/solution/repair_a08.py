"""Focused scene-8 adapter for the supplied document workflows."""
from pathlib import Path
import copy, json, re, hashlib, shutil, subprocess
from docx import Document
from docx.shared import Pt
from docx.oxml.ns import qn
from lxml import etree as E
import workflows as w
from docx.oxml import OxmlElement
from advanced_repair import add_footnotes
from native_writer import process

def text(x): return ''.join(x.iter(qn('w:t'))[0].itertext()) if False else ''.join(t.text or '' for t in x.iter(qn('w:t')))
def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(p,x): Path(p).write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n')
def field(kind,name,value):
    f=w.el('fldSimple',instr=' '+kind+' '+name+' \\h ' if kind!='SEQ' else ' SEQ Table \\* ARABIC ')
    r=w.el('r');t=w.el('t');t.text=str(value);r.append(t);f.append(r);return f

def split_replace(node,start,end,replacement):
    """Replace a local text span without flattening its containing run/paragraph."""
    run=node.getparent();parent=run.getparent();idx=parent.index(run)
    tail=copy.deepcopy(run)
    # source inputs use text runs; preserve rPr and any surrounding non-text children.
    for x in list(tail):
        if x.tag!=qn('w:rPr'):tail.remove(x)
    t=w.el('t');t.text=(node.text or '')[end:];t.set('{http://www.w3.org/XML/1998/namespace}space','preserve');tail.append(t)
    node.text=(node.text or '')[:start];node.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
    parent.insert(idx+1,replacement);parent.insert(idx+2,tail)
    rp=run.find(qn('w:rPr'))
    if rp is not None:
        for rr in replacement.iter(qn('w:r')):rr.insert(0,copy.deepcopy(rp))
    return t

def build(m,dest,variant,plan,amendment):
    d=Document(m/'manual_notes.docx');w.profile(d,plan['target_profile'])
    # Literal OMML text is not StarMath input. Mark it normal text so Writer
    # retains identifiers containing underscores and literal relation tokens.
    for mathrun in d._element.xpath('//m:r'):
        pr=mathrun.find(qn('m:rPr'))
        if pr is None:pr=OxmlElement('m:rPr');mathrun.insert(0,pr)
        normal=pr.find(qn('m:nor'))
        if normal is None:normal=OxmlElement('m:nor');pr.append(normal)
        normal.set(qn('m:val'),'1')
    remove={n['endnote_text'] for n in plan['notes']}|{'Editorial endnotes'}
    for p in list(d.paragraphs):
        if w.pt(p) in remove:p._p.getparent().remove(p._p)
    for n in plan['notes']:
        matches=[p for p in d.paragraphs if w.pt(p).startswith(n['anchor_prefix'])]
        assert len(matches)==1,('ambiguous note host',n['id'])
        for node in matches[0]._p.iter(qn('w:t')):
            if node.text:node.text=node.text.replace(n['manual_marker'],'')
    add_footnotes(d,plan['notes'])
    captions=[];objects=[]
    for p in d.paragraphs:
        match=re.match(r'^Table\s+(\d+)\.',w.pt(p))
        if match and p.style.name=='Caption':
            ident=int(match[1]);table=p._p.getnext();assert table.tag==qn('w:tbl')
            block=[p._p,table];after=table.getnext()
            while after is not None and after.tag==qn('w:p'):
                style=after.find('w:pPr/w:pStyle',w.NS)
                if style is None or style.get(qn('w:val'))!='TableNote':break
                block.append(after);after=after.getnext()
            captions.append((ident,p));objects.append((ident,block))
    assert [i for i,_ in captions]==list(range(1,9))
    if variant=='reordered':
        first=objects[0][1][0]
        for node in objects[-1][1]:node.getparent().remove(node);first.addprevious(node)
    if variant!='baseline':
        first=d.paragraphs[0]
        first.insert_paragraph_before(amendment['front_matter'],'Normal')
        cap=first.insert_paragraph_before('Table 0. Editorial distribution checklist.','Caption')
        tab=d.add_table(rows=2,cols=2);tab.style='Table Grid'
        for cell,value in zip([c for r in tab.rows for c in r.cells],['Editorial check','State','Published study content retained','Confirmed']):cell.text=value
        cap._p.addnext(tab._tbl);captions.append((0,cap))
    body=d._element.body
    order=sorted(captions,key=lambda item:list(body).index(item[1]._p));mapping={old:num for num,(old,_) in enumerate(order,1)}
    for old,p in captions:
        for node in p._p.iter(qn('w:t')):
            match=re.search(r'Table\s+(\d+)',node.text or '')
            if match:
                seq=field('SEQ','Table',mapping[old]);split_replace(node,match.start(1),match.end(1),seq)
                # Bookmark contains the dynamic number, enabling stable numeric REF.
                seq.addprevious(w.el('bookmarkStart',id=1000+old,name='table_source_'+str(old)));seq.addnext(w.el('bookmarkEnd',id=1000+old));break
    caption_nodes={p._p for _,p in captions}
    # Convert both authored pointer markers and scientific textual table references.
    for p in d.paragraphs:
        if p._p in caption_nodes:continue
        for node in list(p._p.iter(qn('w:t'))):
            if node.text:
                for ref in plan['crossrefs']:node.text=node.text.replace(ref['marker'],ref['label'])
            current=node
            while True:
                match=re.search(r'\bTable\s+([1-8])\b',current.text or '')
                if not match:break
                old=int(match[1]);replacement=field('REF','table_source_'+str(old),mapping[old])
                # Keep Table prefix outside REF so bookmark can target number only.
                split_replace(current,match.start(1),match.end(1),replacement)
                current=replacement.getnext().find(qn('w:t'))
    notes=[]
    for idx,ref in enumerate(d._element.iter(qn('w:footnoteReference')),1):
        run=ref.getparent();host=run
        while host.tag!=qn('w:p'):host=host.getparent()
        name='editorial_note_'+str(idx);run.addprevious(w.el('bookmarkStart',id=50000+idx,name=name));run.addnext(w.el('bookmarkEnd',id=50000+idx))
        p=w.el('p');r=w.el('r');t=w.el('t');t.text='Editorial navigation: see note ';t.set('{http://www.w3.org/XML/1998/namespace}space','preserve');r.append(t);p.append(r);p.append(field('NOTEREF',name,idx));host.addnext(p)
        notes.append({'source_note':plan['notes'][idx-1]['id'],'bookmark':name,'number':idx})
    for tab in d.tables:
        w.set_width(tab,16)
        for ri,row in enumerate(tab.rows):
            pr=row._tr.get_or_add_trPr();pr.append(w.el('cantSplit'))
            if ri==0:pr.append(w.el('tblHeader'))
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.style='Table Text'
                    for r in p.runs:r.font.name='DejaVu Serif';r.font.size=Pt(9)
    # Keep captions with tables, notes with their next note, not the subsequent prose.
    for _,p in captions:p.paragraph_format.keep_with_next=True
    dest.mkdir(parents=True,exist_ok=True);raw=dest/'before-writer.docx';d.save(raw)
    info=process(raw,dest/'linked.docx',dest/'linked.pdf');raw.unlink()
    dump(dest/'writer_log.json',info)
    return {'variant':variant,'tables':{str(old):{'number':num,'bookmark':'table_source_'+str(old)} for old,num in mapping.items()},'notes':notes,'native':info}

def main(material,output):
    m=Path(material).resolve();o=Path(output).resolve();o.mkdir(parents=True,exist_ok=True)
    plan=json.loads((m/'work_order.json').read_text());amend=json.loads((m/'late_amendment.json').read_text())
    variants={}
    for name,sub in [('baseline',''),('incremental','incremental'),('reordered','reordered')]:variants[name]=build(m,o/sub,name,plan,amend)
    dump(o/'link_map.json',variants)
    dump(o/'resolution_audit.json',{'source':'manual_notes.docx','versions':variants,'policy':'stable original table identity; bookmark references contain dynamic fields'})
    dump(o/'decisions.json',{'boundaries':'Only approved note conversion, navigation, insertion, table block movement and layout. No scientific text or cell value changes.','rebuild':'Every variant independently starts from original manual_notes.docx.'})
    dump(o/'editorial_engineering.json',{'native_writer':{k:v['native'] for k,v in variants.items()},'software':subprocess.check_output(['libreoffice','--version'],text=True).strip(),'source':'public manuscript and contracts'})
    dump(o/'execution_report.json',{'inputs':{str(p.relative_to(m)):digest(p) for p in m.rglob('*') if p.is_file()},'versions':{k:{'input':'manual_notes.docx','docx':('' if k=='baseline' else k+'/')+'linked.docx','pdf':('' if k=='baseline' else k+'/')+'linked.pdf','log':('' if k=='baseline' else k+'/')+'writer_log.json'} for k in variants},'outputs':{str(p.relative_to(o)):{'sha256':digest(p),'bytes':p.stat().st_size} for p in o.rglob('*') if p.is_file() and p.name!='execution_report.json'}})
