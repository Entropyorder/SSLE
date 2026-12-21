"""Production entry for the supplied V4 mixed-position revision workflow."""
from pathlib import Path
import copy, json, shutil, tempfile, zipfile
from docx import Document
from docx.oxml.ns import qn
import reference_pipeline as engine
import workflows as w
from native_writer import process

read=engine.read
write=engine.write
sha=engine.sha

def location(node, doc):
    p=node
    while p is not None and p.tag!=qn('w:p'): p=p.getparent()
    for ti,t in enumerate(doc.tables):
        for ri,row in enumerate(t.rows):
            for ci,cell in enumerate(row.cells):
                if p in cell._tc.iter(): return {'kind':'table','table':ti,'row':ri,'column':ci,'paragraph_xml_path':doc._element.getroottree().getpath(p)}
    return {'kind':'body','paragraph':next((i for i,x in enumerate(doc.paragraphs) if x._p is p),None),'paragraph_xml_path':doc._element.getroottree().getpath(p)}

def main():
    m=Path('/app/materials'); o=Path('/app/out'); plan=read(m/'work_order.json')
    if o.exists(): shutil.rmtree(o)
    o.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix='mixed-revisions-') as temp:
        stage=Path(temp)/'material'; shutil.copytree(m,stage)
        for path in stage.rglob('*'):
            if path.is_file():path.chmod(0o644)
        transactions=engine.v3.transaction_merge(m,stage,plan)
        rows=engine.revision_policy(stage,stage,plan)
        source=Document(stage/'reviewed.docx'); deps=read(m/'revision_dependencies.json')['requires_accepted']
        for row in rows:
            ident=str(row['id']); nodes=source._element.xpath('//w:ins[@w:id="'+ident+'"]|//w:del[@w:id="'+ident+'"]')
            row['location']=location(nodes[0],source)
            row['requires_accepted']=deps.get(ident,[])
            seen=set()
            def chain(k):
                if k in seen:return []
                seen.add(k); return [{'id':d,'base_decision':next(x['base_decision'] for x in rows if str(x['id'])==d),'final_decision':next(x['decision'] for x in rows if str(x['id'])==d)} for d in deps.get(k,[])]+[v for d in deps.get(k,[]) for v in chain(d)]
            row['dependency_chain']=chain(ident)
            row['atomic_nodes']=[{'tag':x.tag.split('}')[-1],'id':x.get(qn('w:id')),'author':x.get(qn('w:author'))} for x in nodes]
            row['reason']='protected-context veto or author role; dependency closure applied after base decision'
        decisions={str(x['id']):x for x in rows}
        alltransactions=read(m/'editor_transactions.json')['transactions']
        for edition in ['', 'incremental']:
            dest=o/edition; dest.mkdir(exist_ok=True)
            native={}
            for name,review in [('clean',False),('pending_review',True)]:
                d=Document(stage/'reviewed.docx'); w.apply_revisions(d,decisions,review)
                w.profile(d,plan['target_profile'])
                # Reapply independent native properties after target-style normalization.
                for tx in transactions['applied']:
                    if tx['key'][2] in ('keep_with_next','page_break_before'):
                        matches=[p for p in d.paragraphs if w.pt(p).startswith(tx['key'][1])]
                        if len(matches)!=1:raise ValueError('Lost transaction anchor')
                        setattr(matches[0].paragraph_format,tx['key'][2],tx['value'])
                if edition:
                    amendment=read(m/'late_amendment.json')
                    if amendment.get('front_matter'):d.paragraphs[0].insert_paragraph_before(amendment['front_matter'],'Normal')
                    if amendment.get('insert_editorial_table'):raise ValueError('No editorial table schema supplied')
                path=dest/(name+'.docx'); d.save(path)
                native[name]=process(path)
                native[name]['docx_sha256']=sha(path);native[name]['pdf_sha256']=sha(path.with_suffix('.pdf'))
            evidence={'revisions':rows,'transactions':{'source':alltransactions,**transactions}}
            write(dest/'decisions.json',evidence);write(dest/'disposition.json',evidence)
            write(dest/'resolution_audit.json',{'transactions':transactions,'revisions':rows,'atomic_policy':'entire native pair, same action for all nodes','idempotence':'each edition rebuilt from original materials; one insertion per resolved anchor/property','locations':{'clean':'clean.docx','review':'pending_review.docx'}})
            write(dest/'editorial_engineering.json',{'revisions':rows,'dependency_closure':engine.EVENTS['revision_dependency_closure'],'run_operations':'unwrap only retained pair children; preserve neighboring XML','verification':native,'transactions':transactions})
            report={'input_version':plan['edition'],'id':plan['id'],'edition':edition or 'baseline','inputs':{str(p.relative_to(m)):sha(p) for p in sorted(m.rglob('*')) if p.is_file()},'outputs':{p.name:sha(p) for p in sorted(dest.iterdir()) if p.is_file() and p.name!='execution_report.json'},'tools':{'libreoffice':w.command(['libreoffice','--version']).strip()},'rendering':native}
            write(dest/'execution_report.json',report)

if __name__=='__main__':main()
