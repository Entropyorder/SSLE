"""Independent source parser for the supplied finite TeX language, not candidate code."""
import re, subprocess, tempfile, shutil
from pathlib import Path
from docx import Document

TOKEN=re.compile(r'\\[A-Za-z]+|\\.|[^\\]',re.S)

def expand(source):
    tokens=TOKEN.findall(source)
    def sequence(items, environment):
        output=[]; k=0
        def whitespace():
            nonlocal k
            while k<len(items) and items[k].isspace(): k+=1
        def argument(opening='{',closing='}'):
            nonlocal k
            if k>=len(items) or items[k]!=opening: raise ValueError('Expected '+opening)
            k+=1; level=1; result=[]
            while k<len(items):
                token=items[k];k+=1
                if token==opening: level+=1
                elif token==closing: level-=1
                if not level: return result
                result.append(token)
            raise ValueError('Unclosed source group')
        while k<len(items):
            token=items[k]
            if token in ('\\newcommand','\\renewcommand'):
                k+=1;whitespace();name=''.join(argument());whitespace();arity=0;default=None
                if k<len(items) and items[k]=='[':
                    arity=int(''.join(argument('[',']')));whitespace()
                    if k<len(items) and items[k]=='[': default=argument('[',']');whitespace()
                body=argument();environment[name]=(arity,default,body)
            elif token=='{':
                body=argument();inner=sequence(body,dict(environment))
                # Groups only used to delimit scoped macro definitions can be elided once resolved.
                if '\\renewcommand' in body and not any(x in inner for x in ('{','}','\\')): output.extend(inner)
                else: output.extend(['{']+inner+['}'])
            elif token in environment:
                k+=1;arity,default,body=environment[token];whitespace();args=[]
                if default is not None:
                    args.append(argument('[',']') if k<len(items) and items[k]=='[' else default)
                while len(args)<arity: whitespace();args.append(argument())
                replacement=[];j=0
                while j<len(body):
                    if body[j]=='#' and j+1<len(body) and body[j+1] in '123456789':
                        replacement.extend(args[int(body[j+1])-1]);j+=2
                    else: replacement.append(body[j]);j+=1
                output.extend(sequence(replacement,dict(environment)))
            else: output.append(token);k+=1
        return output
    return ''.join(sequence(tokens,{}))

def portable_tables(source):
    """Independent brace-token table reader; preserve cell text and merge topology."""
    plans=[]
    def chunks(s,sep):
        result=[];depth=0;part=[];tokens=re.findall(r'\\[A-Za-z]+|\\.|[^\\{}&]+|[{}&]',s)
        for tok in tokens:
            if tok==sep and depth==0:
                result.append(''.join(part));part=[];continue
            part.append(tok)
            if tok=='{':depth+=1
            elif tok=='}':depth-=1
        result.append(''.join(part));return result
    def argument(s,pos):
        while s[pos].isspace():pos+=1
        assert s[pos]=='{'
        end=pos+1;depth=1
        while depth:
            if s[end]=='{' and s[end-1]!='\\':depth+=1
            if s[end]=='}' and s[end-1]!='\\':depth-=1
            end+=1
        return s[pos+1:end-1],end
    def convert(m):
        b=m[0];start=b.index('\\toprule\\noalign{}');caption=b[b.index('\\caption'):start].replace('\\tabularnewline','')
        count=b[:b.index('\\caption')].count('p{(')
        head=b[start+len('\\toprule\\noalign{}'):b.index('\\midrule\\noalign{}')]
        body=b.split('\\endlastfoot',1)[1].rsplit('\\end{longtable}',1)[0]
        grid=[];regions=[]
        for line in chunks(head+'\n'+body,'\\\\'):
            if not line.strip():continue
            row=[]
            for value in chunks(line,'&'):
                value=re.sub(r'\\begin\{minipage\}\[b\]\{\\linewidth\}\\raggedright\s*','',value).replace('\\end{minipage}','').strip()
                width=height=1
                for op in ('multirow','multicolumn'):
                    marker=re.search(r'\\'+op+r'(?=\{)',value)
                    if marker:
                        number,end=argument(value,marker.end());spec,end=argument(value,end);inner,end=argument(value,end)
                        value=value[:marker.start()]+inner+value[end:]
                        if op=='multirow':height=int(number)
                        else:width=int(number)
                if width>1 or height>1:regions.append((len(grid),len(row),len(grid)+height-1,len(row)+width-1))
                row.extend([value]+['']*(width-1))
            assert len(row)==count,(len(row),count,line[:80])
            grid.append(' & '.join(row)+' \\\\')
        plans.append(regions)
        return '\\begin{longtable}{'+'l'*count+'}\n'+caption+'\\\\\n'+'\n'.join(grid)+'\n\\end{longtable}'
    return re.sub(r'\\begin\{longtable\}.*?\\end\{longtable\}',convert,source,flags=re.S),plans

def expected_document(materials, scratch):
    raw=(materials/'latex/sections/body.tex').read_text()
    full=(materials/'latex/macros.tex').read_text()+'\n'+raw
    text=expand(full)
    # Assert actual selected input fixtures before trusting their scores.
    assert raw.count('\\renewcommand{\\CellPair}')==4
    assert text.count('Teacher-student ratio (-)')>=3
    assert 'Class size (Students)' in text
    assert '\\CellPair' not in text and '\\RatioWrapper' not in text
    stage=scratch/'oracle-source';shutil.copytree(materials/'latex',stage)
    text,merges=portable_tables(text)
    (stage/'sections/body.tex').write_text(text);(stage/'macros.tex').write_text('% expanded\n')
    output=scratch/'source.docx'
    cmd=['pandoc','main.tex','--from=latex','--to=docx','-o',str(output),'--resource-path=.']
    cp=subprocess.run(cmd,cwd=stage,capture_output=True,text=True,timeout=60)
    if cp.returncode: raise RuntimeError(f'Public source parser: {cmd} exit={cp.returncode} stdout={cp.stdout[-1000:]} stderr={cp.stderr[-2000:]}')
    doc=Document(output)
    for table,regions in zip(doc.tables,merges):
        for row,col,lastrow,lastcol in regions: table.cell(row,col).merge(table.cell(lastrow,lastcol))
    assert doc.tables[0].cell(1,4).text=='0.0368', 'Oracle lost table 1 first numeric weight'
    assert 'opportunity' in doc.tables[0].cell(1,0).text.replace('\u00ad',''), 'Oracle lost multirow dimension'
    return doc,text
