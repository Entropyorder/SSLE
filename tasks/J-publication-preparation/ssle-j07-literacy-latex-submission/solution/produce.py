"""Offline production driver, using supplied native conversion implementation."""
from pathlib import Path
import hashlib, json, re, shutil, subprocess, sys, tempfile, zipfile
import pymupdf as fitz
from docx import Document
import workflows as w
import document_operations as v2

COMMANDS = []

def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def command(args, cwd=None, timeout=360):
    p = subprocess.run([str(x) for x in args], cwd=cwd, capture_output=True, text=True, timeout=timeout)
    text = p.stdout + p.stderr
    COMMANDS.append({'command': [str(x) for x in args], 'cwd': str(cwd), 'exit_code': p.returncode, 'stdout_stderr': text})
    if p.returncode:
        raise RuntimeError(str(args) + '\n' + text[-6000:])
    return text
w.command = command

def inventory(project):
    return {str(p.relative_to(project)): sha(p) for p in sorted(project.rglob('*')) if p.is_file() and p.suffix not in ('.pdf','.aux','.log','.out','.toc') and p.name != 'build.log'}

def clean(project):
    for p in project.rglob('*'):
        if p.is_file() and (p.suffix in ('.aux','.pdf','.log','.out','.toc','.fls','.fdb_latexmk') or p.name == 'build.log'):
            p.unlink()

def aux(project):
    s=(project/'main.aux').read_text()
    return {m[1]: {'value':m[2], 'page':int(m[3]), 'target':m[4]} for m in re.finditer(r'\\newlabel\{([^}]+)\}\{\{([^}]*)\}\{(\d+)\}\{[^}]*\}\{([^}]*)\}',s)}

def pdf_observations(path):
    with fitz.open(path) as d:
        return {'pages':len(d), 'page_text':[p.get_text() for p in d], 'render_sha256':[hashlib.sha256(p.get_pixmap(matrix=fitz.Matrix(1,1),alpha=False).samples).hexdigest() for p in d], 'links':[{'page':p.number+1, 'links':[{k:(list(v) if isinstance(v,(fitz.Point,fitz.Rect)) else v) for k,v in link.items()} for link in p.get_links()]} for p in d if p.get_links()]}

def compile_project(project):
    w.compile_tex(project)
    return {'path':str(project.resolve()),'command':['sh','build.sh'], 'exit_code':0, 'source_sha256':inventory(project), 'labels':aux(project), **pdf_observations(project/'main.pdf')}

def profile_tex(project):
    main=project/'main.tex'
    s=main.read_text().replace('\\documentclass[\n','\\documentclass[\n  a4paper,\n',1)
    s=s.replace('\\begin{document}', '\\usepackage{setspace}\n\\onehalfspacing\n\\captionsetup[table]{labelformat=default}\n\\begin{document}',1)
    main.write_text(s)

def native_inventory(path):
    from lxml import etree as E
    with zipfile.ZipFile(path) as z:
        root=E.fromstring(z.read('word/document.xml'))
        ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main','m':'http://schemas.openxmlformats.org/officeDocument/2006/math'}
        return {'tables':len(root.findall('.//w:tbl',ns)), 'grid_spans':root.xpath('//w:gridSpan/@w:val',namespaces=ns), 'vertical_merges':len(root.findall('.//w:vMerge',ns)), 'math_objects':len(root.findall('.//m:oMath',ns)), 'math_tokens':root.xpath('//m:t/text()',namespaces=ns), 'media':{n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist() if n.startswith('word/media/')}}

def main(material, output):
    m=Path(material).resolve(); o=Path(output).resolve(); o.mkdir(parents=True,exist_ok=True)
    plan=json.loads((m/'work_order.json').read_text()); assembly=json.loads((m/'supplement_assembly.json').read_text())
    project=o/'latex'; evidence=o/'evidence'; evidence.mkdir(exist_ok=True)
    native=Path(__file__).resolve().parent/'native'; native.mkdir(exist_ok=True)
    native_audit={}
    for name in ['manuscript.docx']+assembly['order']:
        shutil.copy2(m/name,native/name)
        info=native_inventory(native/name)
        w.render(native/name)
        native_audit[name]={'sha256':sha(native/name),'structure':info,'writer_render':str((native/name).with_suffix('.pdf')),'searchable_pdf_pages':pdf_observations((native/name).with_suffix('.pdf'))['pages']}
    w.docx_to_tex(m/'manuscript.docx',project,plan['target_profile'])
    profile_tex(project)
    v2.tex_live_references(project)
    mf=project/'main.tex'; live=mf.read_text()
    live=re.sub(r'\bTables\s+(\d+)(--|\s+and\s+)(\d+)',lambda x:'Tables~\\ref{tab:source-'+x[1]+'}'+(' and~' if 'and' in x[2] else '--')+'\\ref{tab:source-'+x[3]+'}',live)
    mf.write_text(live)
    bodies=[]
    for i,name in enumerate(assembly['order'],1):
        with tempfile.TemporaryDirectory(prefix='appendix-conversion-') as temp:
            support=Path(temp)/'source'; w.docx_to_tex(m/name,support,plan['target_profile'])
            raw=(support/'main.tex').read_text(); body=raw.split('\\begin{document}',1)[1].rsplit('\\end{document}',1)[0].replace('\\maketitle','')
            prefix=f'appendix_{i}'
            body=re.sub(r'\\(label|ref|pageref)\{([^}]+)\}',lambda x:'\\'+x[1]+'{'+prefix+':'+x[2]+'}',body)
            body=re.sub(r'\\caption\{Table\s+\d+\.',r'\\caption{',body)
            # Every longtable needs a distinct stable identity, even if Word had no REF field.
            counter=[0]
            def caption(match):
                counter[0]+=1
                return match[0]+f'\\label{{{prefix}:table-{counter[0]}}}'
            body=re.sub(r'\\caption\{[^}]*\}',caption,body)
            media=support/'media'
            if media.exists():
                shutil.copytree(media,project/f'appendix-{i}-media',dirs_exist_ok=True)
                body=body.replace('./media/',f'./appendix-{i}-media/')
            (project/f'supplement_{i}.tex').write_text(body)
            letter=chr(64+i)
            bodies.append(f'\\clearpage\n\\section{{Editorial supplement {letter}}}\\label{{{prefix}:entry}}\n\\setcounter{{table}}{{0}}\\renewcommand{{\\thetable}}{{{letter}\\arabic{{table}}}}\\renewcommand{{\\theHtable}}{{{prefix}.\\arabic{{table}}}}\n\\input{{supplement_{i}.tex}}\n')
    mainfile=project/'main.tex'; text=mainfile.read_text()
    navigation='\\par Editorial navigation: Supplement A, page~\\pageref{appendix_1:entry}; Supplement B, page~\\pageref{appendix_2:entry}.\\par\n'
    text=text.replace('\\end{document}',navigation+'\\appendix\n'+''.join(bodies)+'\\end{document}')
    mainfile.write_text(text)
    clean(project); baseline=compile_project(project); shutil.copy2(project/'main.pdf',o/'article.pdf')
    # Persistent experiments: paths, changed sources, AUX, logs and actual link destinations remain inspectable.
    experiments={}
    for kind in ['page','table']:
        dest=evidence/(kind+'-insertion')/'project'
        if dest.exists():shutil.rmtree(dest)
        shutil.copytree(project,dest); clean(dest)
        f=dest/'main.tex'; s=f.read_text()
        if kind=='page':
            s=s.replace('\\appendix','\\clearpage\\null\\newpage\n\\appendix',1)
            operation='One whole blank editorial page immediately before appendices'
        else:
            insertion='\\begin{table}[h]\\centering\\begin{tabular}{ll}Editorial & Probe\\\\Status & Non-scientific\\end{tabular}\\caption{Editorial numbering probe, not a scientific result.}\\label{editorial:probe}\\end{table}\n'
            s=s.replace('\\begin{document}','\\begin{document}\n'+insertion,1)
            operation='Insert one non-scientific editorial table before scientific content'
        f.write_text(s); result=compile_project(dest)
        experiments[kind]={'operation':operation,'source':str(f), 'before':baseline['labels'],'after':result['labels'],'before_links':baseline['links'],'after_links':result['links'],'run':result}
    for k in ['appendix_1:entry','appendix_2:entry']:
        assert experiments['page']['after'][k]['page']==baseline['labels'][k]['page']+1
    scientific=[k for k in baseline['labels'] if k.startswith('tab:source-')]
    assert len(scientific)==9
    assert all(int(experiments['table']['after'][k]['value'])==int(baseline['labels'][k]['value'])+1 for k in scientific)
    runs=[]
    for name in ['clean-short','clean-long-independent-path']:
        dest=evidence/name/'project'
        if dest.exists():shutil.rmtree(dest)
        shutil.copytree(project,dest); clean(dest); result=compile_project(dest); runs.append(result)
    assert runs[0]['page_text']==runs[1]['page_text']==baseline['page_text']
    assert runs[0]['render_sha256']==runs[1]['render_sha256']==baseline['render_sha256']
    warnings=[]
    for path in [project]+[Path(x['path']) for x in runs]:
        log=(path/'main.log').read_text()
        warnings+=re.findall(r'(?:LaTeX Warning: (?:There were undefined references|Label .* multiply defined)|Missing character:)[^\n]*',log)
    dump(o/'decisions.json',{'basis':['instruction.md','work_order.json','supplement_assembly.json'],'decisions':['Retain source scientific spelling, values and mathematical token semantics; no scientific corrections','Neutralize Title/Subtitle styles only in converter input to prevent metadata loss','Use native longtable spans and repeated heads; landscape for wide tables; table body 9pt','Stable scientific identities, independent ordered appendix labels and live clickable pageref','Experiments are copies, not scientific additions to the final article'],'unresolved':[]})
    dump(o/'resolution_audit.json',{'native':native_audit,'final_labels':baseline['labels'],'namespaces':{'main':'tab:source-','supplement_1.tex':assembly['order'][0],'supplement_2.tex':assembly['order'][1]},'warnings':warnings,'warning_logs':['latex/main.log']+[str(Path(x['path'])/'main.log') for x in runs]})
    dump(o/'editorial_engineering.json',experiments)
    dump(o/'relocation_report.json',{'source_sha256':inventory(project),'runs':runs,'clean_method':'Delete all aux/pdf/log/out/toc caches in each copied final project before two XeLaTeX passes','page_text_identical':True,'render_identical':True,'comparison':'Per-page searchable text and RGB raster SHA256 at 72dpi; actual content, not PDF metadata'})
    dump(evidence/'commands.json',COMMANDS)
    software={name:command(args).strip() for name,args in {'Writer':['libreoffice','--version'],'Pandoc':['pandoc','--version'],'XeLaTeX':['xelatex','--version'],'font':['fc-match','DejaVu Serif']}.items()}
    dump(evidence/'commands.json',COMMANDS)
    dump(o/'execution_report.json',{'software':software,'commands':'evidence/commands.json','input_sha256':{p.name:sha(p) for p in sorted(m.iterdir()) if p.is_file()},'output_sha256':{str(p.relative_to(o)):sha(p) for p in sorted(o.rglob('*')) if p.is_file() and p.name!='execution_report.json'},'final_source_sha256':inventory(project),'final_pdf_sha256':sha(o/'article.pdf'),'native_sources':str(native),'final_build':'latex/build.log'})

if __name__=='__main__':
    main(sys.argv[1] if len(sys.argv)>1 else '/app/materials',sys.argv[2] if len(sys.argv)>2 else '/app/out')
