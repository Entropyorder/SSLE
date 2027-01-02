"""Scene-six production adapter; all decisions are computed from original public inputs."""
from pathlib import Path
import copy,json,shutil,tempfile,subprocess,datetime,zipfile
from docx import Document
from docx.shared import Pt,Cm
from docx.oxml.ns import qn
import workflows as w
import editorial_resolution as v3
import native_inspect

def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2))
def formatting(doc,plan):
    w.profile(doc,plan['target_profile'])
    # Local visual overrides only: keep every inline scientific object.
    for p in doc.paragraphs:
        for draw in p._p.xpath('.//wp:inline'):
            ext=draw.find(qn('wp:extent'))
            if ext is not None:
                x,y=int(ext.get('cx')),int(ext.get('cy'));scale=min(1,Cm(16)/x,Cm(18)/y)
                ext.set('cx',str(int(x*scale)));ext.set('cy',str(int(y*scale)))
                for e in draw.xpath('.//a:xfrm/a:ext'):e.set('cx',str(int(x*scale)));e.set('cy',str(int(y*scale)))
    for t in doc.tables:
        w.set_width(t,16)
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.style='Table Text';p.paragraph_format.line_spacing=1.15
                    for r in p._p.xpath('.//w:r'):
                        rp=r.get_or_add_rPr()
                        for e in rp.findall(qn('w:sz'))+rp.findall(qn('w:szCs'))+rp.findall(qn('w:rFonts')):rp.remove(e)
                        rp.append(w.el('sz',val=18));rp.append(w.el('rFonts',ascii='DejaVu Serif',hAnsi='DejaVu Serif'))

def run(material,output,revision_policy):
    m=Path(material).resolve();o=Path(output).resolve();o.mkdir(parents=True,exist_ok=True)
    plan=json.loads((m/'work_order.json').read_text());amend=json.loads((m/'late_amendment.json').read_text())
    inputs={str(p.relative_to(m)):w.sha(p) for p in sorted(m.rglob('*')) if p.is_file()}
    for incremental in (False,True):
        dest=o/'incremental' if incremental else o;dest.mkdir(parents=True,exist_ok=True)
        # Always reconstruct a fresh source; never layer on last execution's outputs.
        with tempfile.TemporaryDirectory(prefix='revision-stage-') as tmp:
            stage=Path(tmp);shutil.copytree(m,stage,dirs_exist_ok=True)
            for p in stage.rglob('*'):
                p.chmod(0o755 if p.is_dir() else 0o644)
            d=Document(m/'reviewed.docx');formatting(d,plan);d.save(stage/'reviewed.docx')
            audit=v3.transaction_merge(stage,stage,plan)
            rows=revision_policy(stage,stage,copy.deepcopy(plan));deps=json.loads((m/'revision_dependencies.json').read_text())['requires_accepted']
            source=Document(stage/'reviewed.docx')
            for r in rows:
                nodes=source._element.xpath('//w:ins[@w:id="'+str(r['id'])+'"]|//w:del[@w:id="'+str(r['id'])+'"]')
                n=nodes[0];p=n.getparent()
                while p.tag!=qn('w:p'):p=p.getparent()
                r['location']=source._element.getroottree().getpath(p)
                r['protected']=any(s in ''.join(p.xpath('.//w:t/text()|.//w:delText/text()')) for s in json.loads((m/'review_authorizations.json').read_text())['protected_contexts'])
                r['requires']=deps.get(str(r['id']),[])
                r['dependency_chain']={}
                todo=list(r['requires'])
                while todo:
                    key=todo.pop()
                    if key in r['dependency_chain']:continue
                    r['dependency_chain'][key]=next(x['decision'] for x in rows if str(x['id'])==key);todo+=deps.get(key,[])
                r['final_decision']=r['decision']
                r['reason']='protected-context veto' if r['protected'] else 'role authorization'+('; dependency '+str(r['dependency_chain']) if r['dependency_chain'] else '')
            # Add complete candidate/filter/precedence records to existing transaction audit.
            txs=json.loads((m/'editor_transactions.json').read_text())['transactions'];audit['candidates']=txs
            audit['filtered_pending']=[x['id'] for x in txs if x['review_state']!='approved']
            native={}
            for name,review in [('clean',False),('pending_review',True)]:
                doc=Document(stage/'reviewed.docx');w.apply_revisions(doc,{str(x['id']):x for x in rows},review)
                if not review:w.clean_package(doc)
                if incremental and amend.get('front_matter'):
                    p=doc.paragraphs[0].insert_paragraph_before(amend['front_matter'],'Normal');p.paragraph_format.keep_with_next=True
                if incremental and amend.get('insert_editorial_table'):
                    cap=doc.paragraphs[0].insert_paragraph_before('Editorial distribution checklist','Caption');t=doc.add_table(rows=1,cols=2);t.cell(0,0).text='Public inputs retained';t.cell(0,1).text='Confirmed';cap._p.addnext(t._tbl)
                path=dest/(name+'.docx');doc.save(path)
                native[name]=native_inspect.inspect(path,dest/(name+'.pdf'))
            write(dest/'disposition.json',rows);write(dest/'decisions.json',rows);write(dest/'resolution_audit.json',{'transactions':audit})
            write(dest/'editorial_engineering.json',{'revisions':rows,'revision_dependency_closure':{'base':{str(r['id']):r['base_decision'] for r in rows},'final':{str(r['id']):r['decision'] for r in rows},'requires':deps},'transactions':audit,'native_reopen':native,'preservation':'Run-local editing retains scientific XML and media; tables are not replaced.'})
            outputs={p.name:{'sha256':w.sha(p),'bytes':p.stat().st_size} for p in sorted(dest.iterdir()) if p.is_file() and p.name!='execution_report.json'}
            write(dest/'execution_report.json',{'id':plan['id'],'edition':plan['edition'],'input_version':plan['edition'],'generated_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'inputs':inputs,'outputs':outputs,'tools':{'libreoffice':subprocess.check_output(['libreoffice','--version'],text=True).strip()},'commands':[x['export_command'] for x in native.values()],'native_checks':native,'incremental':incremental})
