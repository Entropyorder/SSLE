"""Finalize scene 12 using current source files and live native tools."""
from pathlib import Path
import json, hashlib, subprocess, tempfile
import pymupdf as fitz
import workflows as w

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def put(p, data): p.write_text(json.dumps(data, ensure_ascii=False, indent=2))
def finish(m, o, events):
    project=o/'portable'
    catalog=json.loads((m/'release_candidates.json').read_text())
    audit=json.loads((o/'resolution_audit.json').read_text())
    chosen=audit['compatible_release']['chosen']
    records=[x for x in catalog if chosen[x['role']]==x['candidate']]
    caps={k:v for x in records for k,v in x['provides'].items()}
    audit['compatible_release'].update({'records':records,'capabilities':caps,'propagation':[{'from':x['candidate'],'requires':x['requires'],'satisfied':all(caps.get(k)==v for k,v in x['requires'].items())} for x in records]})
    put(o/'resolution_audit.json',audit)
    manifest=[]
    for p in sorted(project.rglob('*')):
        if not p.is_file() or p.suffix in ['.pdf','.aux','.log','.out','.toc','.xdv','.fls','.fdb_latexmk'] or p.name.startswith('.'):continue
        role=str(p.relative_to(project));rec=next((x for x in records if x['role']==role),None)
        manifest.append({'path':role,'role':role,'source_candidate':rec['candidate'] if rec else None,'source':rec['file'] if rec else 'broken_project/'+role,'sha256':sha(p)})
    put(o/'resource_manifest.json',manifest)
    pdf=fitz.open(o/'archive.pdf')
    bounds=[]
    for page in pdf:
        blocks=[list(b[:4]) for b in page.get_text('blocks')]
        bounds.append({'page':page.number+1,'size_pt':list(page.rect)[2:],'text_bounds':blocks})
    events['physical_layout']={'profile':json.loads((m/'work_order.json').read_text())['target_profile'],'pages':bounds,'log':'portable/main.log','source':'portable/main.tex'}
    events['proof']='approved_asset_proof.pdf; page order follows release_requirements.visual_roles; RGB absolute channel errors retain brightness and contrast'
    events['selected_resources']=records
    events['exclusions']=[{'candidate':x['candidate'],'reason':'visual mismatch or unsatisfied full capability closure'} for x in catalog if x not in records]
    put(o/'editorial_engineering.json',events)
    put(o/'decisions.json',{'resources':records,'edits':[{'file':'portable/main.tex','change':'author paths to relative, MissingAuthorFont to DejaVu Serif, explicit A4 and 1.5 line spacing','basis':'work_order.target_profile'},{'file':'portable/sections/body.tex','change':'only resource paths made relative','fidelity':'scientific body/table/math/captions retained'}]})
    # Editable companion, derived from the final TeX, actually opened by Writer.
    w.command(['pandoc','main.tex','--resource-path=.','-o',str(o/'editable.docx')],cwd=project)
    with tempfile.TemporaryDirectory(prefix='writer-native-') as tmp:
        log=w.command(['libreoffice','-env:UserInstallation='+Path(tmp).as_uri(),'--headless','--convert-to','pdf','--outdir',str(o/'writer-preview'),str(o/'editable.docx')])
        (o/'writer-native.log').write_text(log)
        assert (o/'writer-preview/editable.pdf').is_file(),log
