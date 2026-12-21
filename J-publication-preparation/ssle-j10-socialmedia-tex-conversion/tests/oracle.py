"""Independent finite TeX interpreter for expected public manuscript content."""
from pathlib import Path
import re,json,subprocess,tempfile
from docx import Document

ROOT=Path('/tests/inputs')

def expand(src):
    # Interpreter state lives in explicit lexical frames; expansion is not a global rewrite.
    frames=[{}]
    def lookup(key):
        for frame in reversed(frames):
            if key in frame:return frame[key]
        return None
    def balanced(s,pos,left='{',right='}'):
        if pos>=len(s) or s[pos]!=left:raise ValueError('Expected '+left+' at '+s[pos:pos+50])
        start=pos+1;depth=1;pos+=1
        while pos<len(s):
            if s[pos]=='\\':pos+=2;continue
            depth+=int(s[pos]==left)-int(s[pos]==right)
            if depth==0:return s[start:pos],pos+1
            pos+=1
        raise ValueError('Unclosed source group')
    def interpret(s,depth=0):
        if depth>80:raise ValueError('Recursive source macro')
        i=0;out=[]
        def skip(pos):
            while pos<len(s) and s[pos].isspace():pos+=1
            return pos
        while i<len(s):
            if s[i]=='%':
                j=s.find('\n',i);i=len(s) if j<0 else j;continue
            if s[i]=='{':
                val,i=balanced(s,i);frames.append({});rendered=interpret(val,depth+1);frames.pop()
                # Mandatory arguments (graphics, sections, emphasis) retain braces.
                pure_scope='\\renewcommand' in val and not any(c in rendered for c in '{}\\')
                out.append(rendered if pure_scope else '{'+rendered+'}')
                continue
            if s[i]!='\\':out.append(s[i]);i+=1;continue
            token=re.match(r'\\(?:[A-Za-z]+|.)',s[i:])[0];i+=len(token)
            if token in ('\\newcommand','\\renewcommand'):
                i=skip(i);name,i=balanced(s,i);i=skip(i);n=0;default=None
                if i<len(s) and s[i]=='[':
                    count,i=balanced(s,i,'[',']');n=int(count);i=skip(i)
                    if s[i:i+1]=='[':default,i=balanced(s,i,'[',']');i=skip(i)
                body,i=balanced(s,i);frames[-1][name]=(n,default,body);continue
            definition=lookup(token)
            if definition is None:out.append(token);continue
            n,default,body=definition;values=[];i=skip(i)
            if default is not None:
                if s[i:i+1]=='[':val,i=balanced(s,i,'[',']')
                else:val=default
                values.append(val)
            while len(values)<n:
                i=skip(i);val,i=balanced(s,i);values.append(val)
            replacement=re.sub(r'#([1-9])',lambda m:values[int(m[1])-1],body)
            out.append(interpret(replacement,depth+1))
        return ''.join(out)
    return interpret(src)

def normalize(s):
    # Ignore only layout whitespace, discretionary breaks and typographic quote variants.
    s=s.replace('\u00ad','').replace('\u200b','').replace('\ufeff','')
    s=s.translate(str.maketrans({'’':"'",'‘':"'",'“':'"','”':'"','–':'-','—':'---','\u00a0':' '}))
    return re.sub(r'\s+','',s)

def paragraph(p):return ''.join(p._p.xpath('.//w:t/text()'))

def expected():
    raw=(ROOT/'latex/macros.tex').read_text()+'\n'+(ROOT/'latex/sections/body.tex').read_text()
    text=expand(raw)
    # Prove the fixtures actually reach the three locally swapped rows and two restored rows.
    labels=['Support in the Community','LGBT Pride','TV, Film, Pop Culture','Lifestyle, Leisure, Fashion','Fandom']
    for label in labels:
        if label not in text:raise RuntimeError('Oracle lexical expansion failed '+label)
    if len(re.findall(r'\\renewcommand\{\\CellPair\}',raw))!=3:raise RuntimeError('Unexpected public fixture')
    with tempfile.TemporaryDirectory(prefix='oracle-') as folder:
        p=Path(folder);(p/'body.tex').write_text(text)
        cmd=['pandoc',str(p/'body.tex'),'-f','latex','-t','docx','--resource-path='+str(ROOT/'latex'),'-o',str(p/'oracle.docx')]
        r=subprocess.run(cmd,capture_output=True,text=True,timeout=90)
        if r.returncode:raise RuntimeError('Oracle Pandoc: '+r.stderr[-2000:])
        d=Document(p/'oracle.docx')
        paras=[paragraph(x) for x in d.paragraphs if paragraph(x)]
        # Parse the six actual data rows, excluding TeX's duplicated longtable header.
        # Decimal-leading percentage cells must not be interpreted as numbered lists.
        data=text.split('\\endlastfoot',1)[1].split('\\end{longtable}',1)[0]
        table=[['Topic','Share','Terms']]
        def plain(cell):
            cell=cell.strip().replace('\\-','').replace('\\%','%')
            cell=re.sub(r'\\(?:emph|textbf)\{([^{}]*)\}',r'\1',cell)
            return cell.replace('{','').replace('}','')
        for row in data.split('\\\\'):
            if '&' not in row:continue
            cells=row.split('&')
            if len(cells)!=3:raise RuntimeError('Source scientific table shape')
            table.append([plain(c) for c in cells])
        if len(d.tables)!=1 or len(table)!=7 or len(table[0])!=3:raise RuntimeError('Oracle table fixture dimensions '+str(table))
        if [normalize(row[0]) for row in table[2:]]!=[normalize(x) for x in labels]:raise RuntimeError('Oracle table labels')
        headings=[(paragraph(p),int(p.style.name.split()[-1])) for p in d.paragraphs if p.style.name.startswith('Heading')]
        emphasis=[paragraph(p) for p in d.paragraphs if any(r.italic for r in p.runs)]
        styled=[(paragraph(p),[(r.text,bool(r.italic),bool(r.bold)) for r in p.runs if r.text and (r.italic or r.bold)]) for p in d.paragraphs]
        return {'paragraphs':paras,'table':table,'headings':headings,'styled':styled,'math':len(d._element.xpath('//m:oMath')),'expanded':text}
