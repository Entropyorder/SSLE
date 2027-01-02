"""Independent token-stream interpreter for the finite public TeX macro subset."""
import re, subprocess, tempfile, shutil
from pathlib import Path
from docx import Document

TOKEN = re.compile(r'\\[A-Za-z]+|\\[^A-Za-z]|[^\\]', re.S)

def expand(source):
    tokens = TOKEN.findall(source)
    env = [{}]
    result = []
    def balanced(seq, at, left='{', right='}'):
        while at < len(seq) and seq[at].isspace(): at += 1
        if at >= len(seq) or seq[at] != left: raise ValueError('Expected '+left)
        depth, stop = 1, at+1
        while stop < len(seq):
            if seq[stop] == left: depth += 1
            if seq[stop] == right: depth -= 1
            if not depth: return seq[at+1:stop], stop+1
            stop += 1
        raise ValueError('Unclosed source group')
    def walk(seq, emit):
        i = 0
        while i < len(seq):
            tok = seq[i]; i += 1
            if tok in ('\\newcommand','\\renewcommand','\\providecommand'):
                name, i = balanced(seq, i)
                while i<len(seq) and seq[i].isspace(): i+=1
                count, default = 0, None
                if i<len(seq) and seq[i]=='[':
                    n,i=balanced(seq,i,'[',']');count=int(''.join(n))
                    if i<len(seq) and seq[i]=='[':default,i=balanced(seq,i,'[',']')
                body,i=balanced(seq,i)
                env[-1][''.join(name)]=(count,default,body)
            elif tok in ('{','\\begingroup'):
                env.append(dict(env[-1]))
                if tok=='{':
                    # Group boundaries are preserved unless they contain a definition.
                    body,i=balanced(seq,i-1)
                    out=[]; walk(body,out)
                    if any(t in body for t in ('\\renewcommand','\\newcommand')):emit.extend(out)
                    else:emit.extend(['{']+out+['}'])
                    env.pop()
            elif tok=='\\endgroup':
                if len(env)>1:env.pop()
                else:raise ValueError('Unmatched endgroup')
            elif tok in env[-1]:
                count,default,body=env[-1][tok];args=[]
                while i<len(seq) and seq[i].isspace():i+=1
                if default is not None:
                    if i<len(seq) and seq[i]=='[':arg,i=balanced(seq,i,'[',']')
                    else:arg=default
                    args.append(arg)
                while len(args)<count:
                    arg,i=balanced(seq,i);args.append(arg)
                replaced=[];j=0
                while j<len(body):
                    if body[j]=='#' and j+1<len(body) and body[j+1].isdigit():
                        replaced.extend(args[int(body[j+1])-1]);j+=2
                    else:replaced.append(body[j]);j+=1
                walk(replaced,emit)
            else:emit.append(tok)
    walk(tokens,result)
    return ''.join(result)

def plain_tables(source):
    def convert(m):
        block=m.group(0)
        columns=len(re.findall(r'>\{\\raggedright',block.split('\\caption')[0]))
        # Caption is outside tabular, preserving source paragraph order.
        caption=re.search(r'\\caption\{([^}]*)\}',block).group(1)
        header=block.split('\\toprule\\noalign{}',1)[1].split('\\midrule',1)[0]
        data=block.split('\\endlastfoot',1)[1].split('\\end{longtable}')[0]
        rows=header+data
        rows=re.sub(r'\\begin\{minipage\}.*?\\raggedright', '',rows,flags=re.S)
        rows=rows.replace('\\end{minipage}','')
        return caption+'\n\n\\begin{tabular}{'+'l'*columns+'}\n'+rows+'\n\\end{tabular}\n'
    return re.sub(r'\\begin\{longtable\}.*?\\end\{longtable\}',convert,source,flags=re.S)


def oracle(material, scratch):
    material, scratch = Path(material),Path(scratch)
    project=scratch/'oracle-latex';shutil.copytree(material/'latex',project)
    source=(project/'macros.tex').read_text()+'\n'+(project/'sections/body.tex').read_text()
    expanded=expand(source)
    (project/'macros.tex').write_text('')
    (project/'sections/body.tex').write_text(plain_tables(expanded))
    p=subprocess.run(['pandoc','main.tex','--resource-path=.','-o',str(scratch/'oracle.docx')],cwd=project,capture_output=True,text=True,timeout=45)
    if p.returncode:raise RuntimeError('Oracle pandoc: '+str(p.args)+' exit '+str(p.returncode)+' '+p.stderr[-2000:])
    doc=Document(scratch/'oracle.docx')
    # Ensure fixture actually reaches local-scope and restoration cases, not an empty domain.
    assert len(doc.tables)==3
    rows=[[c.text for c in row.cells] for row in doc.tables[0].rows]
    assert rows[1][1]=='Male' and rows[4][2]=='169' and rows[5][2]=='60' and rows[6][2]=='25', rows
    return doc, expanded
