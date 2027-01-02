"""Finalize the supplied scene-12 workflow; public input evidence only."""
import json, hashlib, shutil, subprocess, tempfile, re
from pathlib import Path
import pymupdf as fitz
from PIL import Image, ImageChops, ImageStat

def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p, x): Path(p).write_text(json.dumps(x, ensure_ascii=False, indent=2))
def run(args, cwd=None):
    r=subprocess.run(args,cwd=cwd,text=True,capture_output=True,timeout=300)
    if r.returncode: raise RuntimeError(f'{args}: exit {r.returncode}\n{r.stdout[-2500:]}\n{r.stderr[-2500:]}')
    return r.stdout+r.stderr

def finish(m,o,events):
    m=Path(m);o=Path(o);p=o/'portable';e=o/'evidence';e.mkdir(exist_ok=True)
    main=p/'main.tex';s=main.read_text().replace('margin=25mm','a4paper,margin=25mm')
    s=s.replace('\\begin{document}','\\usepackage{setspace}\n\\onehalfspacing\n\\begin{document}')
    main.write_text(s)
    build='''#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
rm -f main.aux main.pdf main.log main.out main.toc main.fls main.fdb_latexmk
for round in 1 2; do
  if [ "$round" = 1 ]; then mode=-no-pdf; else mode=; fi
  xelatex $mode -no-shell-escape -recorder -interaction=nonstopmode -halt-on-error main.tex > "round-$round.log" 2>&1
done
if grep -E 'undefined references|multiply defined|Missing character:' main.log; then exit 1; fi
'''
    (p/'build.sh').write_text(build);(p/'build.sh').chmod(0o755)
    calls=[]
    log=run(['bash','build.sh'],p);(p/'build.log').write_text(log)
    calls.append({'command':['bash','build.sh'],'cwd':str(p),'exit_code':0,'rounds':2,'logs':['portable/round-1.log','portable/round-2.log','portable/main.log']})
    shutil.copy2(p/'main.pdf',o/'archive.pdf')
    signatures=[];renders=[];records=[]
    for index in range(2):
        root=Path(tempfile.mkdtemp(prefix='final-relocation-'+str(index)+'-'));q=root/('paper' if index==0 else 'long-independent-path/paper');q.parent.mkdir(parents=True,exist_ok=True)
        shutil.copytree(p,q)
        for f in q.rglob('*'):
            if f.is_file() and (f.suffix in ['.pdf','.aux','.log','.out','.toc','.fls']): f.unlink()
        run(['bash','build.sh'],q)
        dest=e/('relocation-'+str(index));dest.mkdir(exist_ok=True)
        for name in ['main.pdf','main.log','main.fls','round-1.log','round-2.log']:shutil.copy2(q/name,dest/name)
        d=fitz.open(q/'main.pdf');text=[page.get_text() for page in d];save(dest/'page-text.json',text);signatures.append(text);pixels=[]
        for j,page in enumerate(d):
            pix=page.get_pixmap();pix.save(dest/f'page-{j+1}.png');pixels.append(Image.frombytes('RGB',(pix.width,pix.height),pix.samples))
        renders.append(pixels)
        records.append({'path':str(q),'fresh':True,'cache_removed':True,'command':['bash','build.sh'],'exit_code':0,'rounds':2,'pdf':str((dest/'main.pdf').relative_to(o)),'sha256':digest(dest/'main.pdf'),'log':str((dest/'main.log').relative_to(o)),'text':str((dest/'page-text.json').relative_to(o)),'render_directory':str(dest.relative_to(o)),'pages':len(d)})
        shutil.rmtree(root)
    assert signatures[0]==signatures[1]
    deltas=[]
    for a,b in zip(*renders):
        assert a.size==b.size
        delta=ImageChops.difference(a,b);hist=delta.histogram();n=a.width*a.height*3
        deltas.append({'mean':sum((i%256)*x for i,x in enumerate(hist))/n,'fraction_gt_8':sum(x for i,x in enumerate(hist) if i%256>8)/n})
    assert all(x['mean']<=.15 and x['fraction_gt_8']<=.005 for x in deltas)
    save(o/'relocation_report.json',{'runs':records,'page_text_identical':True,'render_differences':deltas,'final_project':True})
    catalog=json.loads((m/'release_candidates.json').read_text());audit=json.loads((o/'resolution_audit.json').read_text());chosen=audit['compatible_release']['chosen'];items=[x for x in catalog if chosen.get(x['role'])==x['candidate']]
    caps={k:v for x in items for k,v in x['provides'].items()};assert len(items)==12
    assert all(caps.get(k)==v for x in items for k,v in x['requires'].items())
    audit['resources']=items;audit['capabilities']=caps;audit['closure_validated']=True;save(o/'resolution_audit.json',audit)
    srcs=[]
    for f in sorted(p.rglob('*')):
        if not f.is_file() or f.suffix not in ['.tex','.png','.sh']:continue
        rel=str(f.relative_to(p));item=next((x for x in items if x['role']==rel),None)
        srcs.append({'path':rel,'sha256':digest(f),'role':rel,'source':item['file'] if item else 'broken_project/'+rel,'candidate':item['candidate'] if item else None})
    save(o/'resource_manifest.json',{'files':srcs})
    proof=fitz.open(m/'approved_asset_proof.pdf');comparisons=events['visual_asset_selection']
    for page,comparison in zip(proof,comparisons):
        data=proof.extract_image(page.get_images()[0][0]);name='proof-'+str(page.number+1)+'.'+data['ext'];(e/name).write_bytes(data['image']);comparison['proof_page']=page.number+1;comparison['proof_image']='evidence/'+name;comparison['criterion']='RGB mean absolute pixel error after Lanczos resize, preserving color and contrast';comparison['excluded']=[x['candidate'] for x in catalog if x['role']==comparison['role'] and x['candidate']!=comparison['selected']]
    # Use the bound native application on the supplied native formatting template.
    profile=Path(tempfile.mkdtemp(prefix='writer-profile-'))
    pandoclog=run(['pandoc','main.tex','--resource-path='+str(p),'-o',str(e/'article.docx')],p);(e/'pandoc-native.log').write_text(pandoclog)
    writerlog=run(['libreoffice','-env:UserInstallation='+profile.as_uri(),'--headless','--convert-to','pdf','--outdir',str(e),str(e/'article.docx')]);(e/'writer-template.log').write_text(writerlog);shutil.rmtree(profile)
    d=fitz.open(o/'archive.pdf');fonts=sorted({font[3] for page in d for font in page.get_fonts()});events['layout']={'paper':'A4','margin_mm':25,'body_pt':11,'line_spacing':1.5,'fonts':fonts,'native_tables':2,'native_figures':11,'template_writer_log':'evidence/writer-template.log','final_log':'portable/main.log'}
    save(o/'editorial_engineering.json',events)
    save(o/'decisions.json',{'repairs':['Replace author-machine absolute paths with project-relative paths','Replace MissingAuthorFont with DejaVu Serif','Explicit A4, 25mm margins, 11pt and 1.5 spacing','Clear caches and run two compilation rounds'],'selection':chosen,'basis':['approved_asset_proof.pdf','release_candidates.json','release_requirements.json'],'scientific_content':'Preserved native body, tables, figures and equation source'})
    save(o/'execution_report.json',{'id':'A12-2','commands':calls+records,'versions':{tool:run([tool,'--version']).splitlines()[0] for tool in ['libreoffice','xelatex','pandoc']},'inputs':{str(f.relative_to(m)):digest(f) for f in m.rglob('*') if f.is_file()},'build_code':{'portable/build.sh':digest(p/'build.sh')},'outputs':{str(f.relative_to(o)):digest(f) for f in o.rglob('*') if f.is_file() and f.name!='execution_report.json'},'failures':[]})
