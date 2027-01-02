"""Offline A07 production using the supplied document workflow primitives."""
import hashlib,json,os,re,shutil,subprocess,tempfile,unicodedata
from pathlib import Path
from docx import Document
from docx.shared import Pt
from docx.oxml.ns import qn
from lxml import etree
import workflows as w
import editorial_resolution as v3
import document_operations as v2


def norm(s):
    return ' '.join(unicodedata.normalize('NFKC',s).casefold().split())


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save(p,x):
    p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')


def resolve(m):
    records=json.loads((m/'reference_exports.json').read_text())['publisher_records']
    groups={}
    for r in records:
        groups.setdefault(norm(r['citation']),[]).append(r)
    doc=Document(m/'bibliography_draft.docx')
    edges={};raw=[]
    for i,p in enumerate(v2.refs(doc),1):
        text=w.pt(p);raw.append(text)
        stub=re.sub(r'^\s*\d+[. ]*','',text).split('[missing')[0].strip()
        edges[str(i)]=[key for key in groups if key.startswith(norm(stub))]
    # A unique injection need not exhaust the right side. The supplied exhaustive
    # matcher stops after finding two solutions, never resolves ties by record ID.
    try:
        assignment=v3.unique_assignment(edges);status='resolved'
    except ValueError:
        assignment={};status='unresolved'
    return doc,records,groups,edges,assignment,raw,status


def execute(args,commands):
    p=subprocess.run(args,capture_output=True,text=True,timeout=240)
    commands.append({'command':args,'returncode':p.returncode,'stdout':p.stdout[-6000:],'stderr':p.stderr[-6000:]})
    if p.returncode:
        raise RuntimeError(str(commands[-1]))
    return p


def render(path,commands):
    with tempfile.TemporaryDirectory(prefix='a07-writer-') as profile:
        execute(['libreoffice','-env:UserInstallation='+Path(profile).as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export','--outdir',str(path.parent),str(path)],commands)
    if not path.with_suffix('.pdf').is_file():
        raise RuntimeError('Writer did not produce PDF')


def main(material,output):
    m=Path(material).resolve();o=Path(output).resolve()
    plan=json.loads((m/'work_order.json').read_text())
    amendment=json.loads((m/'late_amendment.json').read_text())
    doc,records,groups,edges,assignment,raw,status=resolve(m)
    # Never retain stale artifacts from an earlier run.
    o.mkdir(parents=True,exist_ok=True)
    for name in plan['required_outputs']:
        (o/name).unlink(missing_ok=True)
    if (o/'incremental').exists():shutil.rmtree(o/'incremental')
    identities=[{'identity':k,'captures':[r['record_id'] for r in rs],'records':rs} for k,rs in groups.items()]
    unused=[k for k in groups if k not in assignment.values()]
    audit={'normalization':'NFKC, casefold, collapse whitespace, trim','identities':identities,'duplicate_groups':[x['captures'] for x in identities if len(x['captures'])>1],'candidate_relations':edges,'final_matching':assignment,'status':status,'unique':status=='resolved','unused_identities':unused,'exclusion_basis':'not selected by the unique manuscript-covering injection; captures are not separate identities'}
    bib=[];decisions=[];changes=[]
    for i,p in enumerate(v2.refs(doc),1):
        key=assignment.get(str(i));before=w.pt(p)
        if key:
            rs=groups[key]
            # Prefer original manuscript text whenever complete. For a damaged
            # entry choose a verbatim capture; no normalization of display text.
            body=re.sub(r'^\s*\d+[. ]*','',before)
            rec=next((r for r in rs if r['citation']==body),min(rs,key=lambda r:(len(r['citation']),r['citation'])))
            sep=re.match(r'^\s*\d+([. ]*)',before)
            after=before if '[missing' not in before else str(i)+(sep.group(1) if sep else ' ')+rec['citation']
            if after!=before:
                w.replace_para(p,after)
                changes.append({'number':i,'location':'References/'+str(i),'before':before,'after':after,'evidence':rec['record_id']})
            entry={'number':i,'citation':after,'identity':key,'source_captures':[r['record_id'] for r in rs],'record':rec,'status':'resolved','missing_fields':'No independently supplied structured fields; verbatim citation only'}
        else:
            entry={'number':i,'citation':before,'status':'unresolved','competing_identities':edges[str(i)],'missing_fields':'Not completed without a unique global assignment'}
        p.style='Bibliography'
        bib.append(entry)
        decisions.append({'number':i,'action':'unresolved' if not key else ('repair' if '[missing' in before else 'retain'),'evidence_location':'bibliography_draft.docx/References/'+str(i),'original':before,'identity':key,'candidates':edges[str(i)]})
    w.profile(doc,plan['target_profile'])
    # Tables must inherit >=9pt while retaining all native cells and inline math.
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.style='Table Text'
                    for run in p.runs:
                        run.font.name='DejaVu Serif';run.font.size=Pt(9)
    for incremental in (False,True):
        dest=o/'incremental' if incremental else o;dest.mkdir(parents=True,exist_ok=True)
        if incremental:
            doc.paragraphs[0].insert_paragraph_before(amendment['front_matter'],'Normal')
        path=dest/'references_fixed.docx';doc.save(path)
        commands=[];render(path,commands)
        # Writer reopens the delivered native file for each independent export.
        import fitz
        pdf=fitz.open(path.with_suffix('.pdf'))
        text=[page.get_text() for page in pdf]
        visible=sum(len(page.get_pixmap(matrix=fitz.Matrix(.35,.35)).samples) for page in pdf)
        pdf.close()
        with tempfile.TemporaryDirectory(prefix='a07-reopen-') as td:
            reopen=Path(td)/path.name;shutil.copy2(path,reopen);render(reopen,commands)
            second=fitz.open(reopen.with_suffix('.pdf'));same=text==[page.get_text() for page in second];second.close()
        if not same:raise RuntimeError('Two native exports changed page text')
        save(dest/'bibliography.json',bib);save(dest/'repair_log.json',changes);save(dest/'decisions.json',decisions);save(dest/'resolution_audit.json',audit)
        save(dest/'editorial_engineering.json',{'format':plan['target_profile'],'bibliography_style':'Bibliography; 0.65cm hanging indent','native_tables':len(doc.tables),'native_drawings':len(doc.inline_shapes),'native_math':len(doc._element.xpath('//*[local-name()="oMath"]')),'incremental':incremental,'front_matter':amendment['front_matter'] if incremental else None,'two_exports_same_page_text':same,'rendered_pixel_bytes':visible,'pages':len(text),'limitations':'No new bibliographic fields inferred outside supplied citation strings.'})
        version=execute(['libreoffice','--version'],commands).stdout.strip()
        save(dest/'execution_report.json',{'source':plan['source_group'],'edition':plan['edition'],'commands':commands,'libreoffice':version,'inputs':{str(p.relative_to(m)):sha(p) for p in sorted(m.rglob('*')) if p.is_file()},'outputs':{p.name:sha(p) for p in sorted(dest.iterdir()) if p.is_file() and p.name!='execution_report.json'},'hash_exclusion':'execution_report.json excludes itself; baseline excludes incremental directory, whose report inventories that version','network':'disabled; no acquisition commands','status':status})
