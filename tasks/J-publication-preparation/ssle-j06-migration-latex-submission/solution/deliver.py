"""Offline A04-1 orchestration using the supplied document conversion implementation."""
from pathlib import Path
import hashlib, json, os, re, shutil, subprocess, sys, tempfile
import fitz
import workflows as w


def dump(p,x):
    Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2))
def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def inventory(root):
    return {str(p.relative_to(root)):{'bytes':p.stat().st_size,'sha256':digest(p)} for p in sorted(root.rglob('*')) if p.is_file()}
def labels(root):
    s=(root/'main.aux').read_text()
    result={}
    for line in s.splitlines():
        match=re.match(r'\\newlabel\{([^}]+)\}\{\{(.*?)\}\{(\d+)\}\{.*\}\{([^{}]*)\}\{[^{}]*\}\}',line)
        if match:
            result[match[1]]={'value':match[2].strip('{}'),'page':int(match[3]),'target':match[4]}
    return result
def signature(pdf):
    with fitz.open(pdf) as d:
        return {'text':[p.get_text() for p in d], 'pixels':[hashlib.sha256(p.get_pixmap().samples).hexdigest() for p in d], 'pages':len(d)}
BUILD='''#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
rm -f main.aux main.log main.out main.toc main.pdf main.fls main.fdb_latexmk
for round in 1 2; do
  xelatex -no-shell-escape -interaction=nonstopmode -halt-on-error main.tex > "round-${round}.log" 2>&1 || { cat "round-${round}.log"; exit 1; }
done
'''

def tune(text):
    text=text.replace('\\usepackage[margin=25mm]{geometry}','\\usepackage[a4paper,margin=25mm]{geometry}')
    text=text.replace('\\begin{document}', '\\usepackage{setspace,adjustbox,longtable,booktabs,array,multirow,calc}\n\\setstretch{1.5}\n\\setsansfont{DejaVu Sans}\n\\begin{document}',1)
    # Preserve every mathematical token while placing numbered native equations in width-bounded displays.
    def eq(m):
        math,num=m.groups()
        return '\\begin{equation}\\tag{'+num+'}\\label{eq:source-'+num+'}\n\\begin{adjustbox}{max width=0.94\\linewidth}$\\displaystyle '+math+'$\\end{adjustbox}\n\\end{equation}'
    # Match only a paragraph-sized math block (matrix may span lines), never consume intervening prose.
    text=re.sub(r'^\\\(((?:(?!\\\)).)*?)\\\)\s*\((\d+)\)\s*$',eq,text,flags=re.M|re.S)
    text=re.sub(r'(\\includegraphics)\[[^\]]*\]',r'\1[width=\\linewidth,height=0.63\\textheight,keepaspectratio]',text)
    if '\\section{References}' in text:
        start,refs=text.split('\\section{References}',1)
        refs=re.sub(r'(doi:\s*)(10\.\d{4,9}/[^\s{}]+)',lambda m:m[1]+r'\nolinkurl{'+m[2].replace(r'\_','_')+'}',refs)
        # Semicolon and colon boundaries in bibliography prose carry no mathematical semantics.
        refs=refs.replace(';',';\\allowbreak{}')
        text=start+'\\section{References}\\raggedright\\sloppy\n'+refs
    return text

def run(material='/app/materials',output='/app/out'):
    m=Path(material);o=Path(output);o.mkdir(parents=True,exist_ok=True)
    project=o/'latex'
    if project.exists(): shutil.rmtree(project)
    evidence=o/'evidence';evidence.mkdir(exist_ok=True)
    events=[]
    def cmd(argv,cwd=None):
        p=subprocess.run(argv,cwd=cwd,text=True,capture_output=True,timeout=360)
        events.append({'command':argv,'cwd':str(cwd) if cwd else None,'exit_status':p.returncode,'stdout':p.stdout[-3000:],'stderr':p.stderr[-3000:]})
        if p.returncode: raise RuntimeError(events[-1])
        return p.stdout
    spec=json.loads((m/'work_order.json').read_text())['target_profile']
    native=evidence/'native';native.mkdir(exist_ok=True)
    for source in ['manuscript.docx','supplement_B.docx','supplement.docx','target_template.docx']:
        with tempfile.TemporaryDirectory(prefix='writer-input-') as profile:
            log=cmd(['libreoffice','-env:UserInstallation='+Path(profile).as_uri(),'--headless','--convert-to','pdf','--outdir',str(native),str(m/source)])
            (native/(source+'.log')).write_text(log)
        if not (native/Path(source).with_suffix('.pdf')).exists(): raise RuntimeError('Writer did not open '+source)
    w.docx_to_tex(m/'manuscript.docx',project,spec)
    # Reuse supplied reference conversion of all caption/prose figure relationships.
    import document_operations as v2
    v2.tex_live_references(project)
    text=tune((project/'main.tex').read_text())
    supplements=[]
    for index,source in enumerate(json.loads((m/'supplement_assembly.json').read_text())['order'],1):
        support=o/('support-'+str(index));w.docx_to_tex(m/source,support,spec)
        body=tune((support/'main.tex').read_text()).split('\\begin{document}',1)[1].rsplit('\\end{document}',1)[0].replace('\\maketitle','')
        ns='appendix_'+str(index)
        body=re.sub(r'\\(label|ref|pageref)\{([^}]+)\}',lambda x:'\\'+x[1]+'{'+ns+':'+x[2]+'}',body)
        body='\\par Editorial reproduction: excerpt from the published main manuscript; no new research.\\par\n'+body
        (project/('supplement_'+str(index)+'.tex')).write_text(body)
        letter=chr(64+index)
        supplements.append('\\clearpage\n\\section{Editorial supplement '+letter+'}\\label{'+ns+':entry}\n\\setcounter{table}{0}\\renewcommand{\\thetable}{'+letter+'\\arabic{table}}\n\\input{supplement_'+str(index)+'.tex}\n')
        for p in support.glob('native-input.*'): shutil.move(str(p),native/('supplement-'+str(index)+p.suffix))
    for p in project.glob('native-input.*'): shutil.move(str(p),native/('converted-manuscript'+p.suffix))
    nav='\\par Editorial navigation: Supplement A, page~\\pageref{appendix_1:entry}; Supplement B, page~\\pageref{appendix_2:entry}.\\par\n'
    text=text.replace('\\end{document}',nav+'\\appendix\n'+''.join(supplements)+'\\end{document}')
    (project/'main.tex').write_text(text)
    (project/'build.sh').write_text(BUILD);(project/'build.sh').chmod(0o755)
    cmd(['bash','build.sh'],project)
    shutil.copy2(project/'main.pdf',o/'article.pdf')
    baseline=labels(project);sig=signature(project/'main.pdf')
    def variant(name,change):
        dest=Path(tempfile.mkdtemp(prefix='a04-'+name+'-'))/'paper'
        shutil.copytree(project,dest)
        (dest/'main.tex').write_text(change((dest/'main.tex').read_text()))
        cmd(['bash','build.sh'],dest)
        keep=evidence/name;keep.mkdir(exist_ok=True)
        for f in ['main.tex','main.aux','main.log','main.pdf','round-1.log','round-2.log']:
            shutil.copy2(dest/f,keep/f)
        return dest, labels(dest), signature(dest/'main.pdf')
    shift,shiftlabels,_=variant('insert-page',lambda s:s.replace('\\appendix','\\clearpage\\null\\newpage\n\\appendix',1))
    assert all(shiftlabels[k]['page']==baseline[k]['page']+1 for k in ['appendix_1:entry','appendix_2:entry'])
    insertion='\\begin{figure}[htbp]\\centering\\fbox{Editorial test only}\\caption{Editorial insertion, not scientific content}\\label{fig:editorial-test}\\end{figure}\n'
    added,addedlabels,_=variant('insert-figure',lambda s:s.replace('\\begin{document}','\\begin{document}\n'+insertion,1))
    figs=[k for k in baseline if k.startswith('fig:source-')]
    assert len(figs)==9 and all(int(addedlabels[k]['value'])==int(baseline[k]['value'])+1 for k in figs)
    relocation=[]
    for name in ['relocation-a','relocation-b-long-path']:
        dest,lab,newsig=variant(name,lambda s:s)
        assert newsig==sig
        relocation.append({'absolute_path':str(dest),'command':['bash','build.sh'],'cache_removal':BUILD.splitlines()[3], 'log':'evidence/'+name+'/round-2.log','pages':newsig['pages'],'text_identical':True,'render_identical':True,'source_sha256':digest(project/'main.tex')})
    log=(project/'main.log').read_text()
    defects=re.findall(r'(?:undefined references|multiply defined|Missing character)[^\n]*',log,re.I)
    dump(o/'resolution_audit.json',{'namespaces':['appendix_1','appendix_2'],'before':baseline,'after_page':shiftlabels,'after_figure':addedlabels,'undefined_duplicate_missing_character':defects,'figure_test':'evidence/insert-figure/main.aux','page_test':'evidence/insert-page/main.aux'})
    dump(o/'editorial_engineering.json',{'assembly_order':json.loads((m/'supplement_assembly.json').read_text())['order'],'native_inspection':'evidence/native','navigation_labels':['appendix_1:entry','appendix_2:entry'],'page_probe':{'before':baseline,'after':shiftlabels},'figure_probe':{'before':baseline,'after':addedlabels},'layout':'A4, 25mm, DejaVu Serif 11pt, 1.5 spacing; native math width bounded without changing tokens','scientific_tables':0})
    dump(o/'relocation_report.json',{'final_two_supplement_runs':relocation,'comparison':'page text and pixel samples exactly equal; metadata ignored'})
    dump(o/'decisions.json',{'public_rules':['instruction.md:20-29','supplement_assembly.json'],'decisions':['Preserve all title/subtitle paragraphs as body text before conversion','Retain native mathematical tokens and bound display widths','Use real caption counters and stable scientific labels','Namespace supplements in declared order with live clickable page navigation','Keep editorial insertions only in evidence test copies']})
    versions={x:cmd([x,'--version']).splitlines()[0] for x in ['libreoffice','pandoc','xelatex']}
    dump(o/'execution_report.json',{'versions':versions,'stages':events,'inputs':inventory(m),'outputs':{k:v for k,v in inventory(o).items() if k!='execution_report.json'},'dependency_manifest':cmd(['dpkg-query','-W'])})

if __name__=='__main__':run(*sys.argv[1:])
