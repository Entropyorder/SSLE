"""Lossless grid extraction for the finite longtable syntax in the supplied source."""
import re

def group(text,offset):
    while text[offset].isspace():offset+=1
    if text[offset]!='{':raise ValueError('Expected grouped table argument')
    start=offset+1;level=1;offset+=1
    while level:
        if text[offset]=='{' and text[offset-1]!='\\':level+=1
        if text[offset]=='}' and text[offset-1]!='\\':level-=1
        offset+=1
    return text[start:offset-1],offset

def split_top(text,separator):
    parts=[];start=0;level=0;i=0
    while i<len(text):
        if level==0 and text.startswith(separator,i):
            parts.append(text[start:i]);i+=len(separator);start=i;continue
        if text[i]=='\\':i+=2;continue
        if text[i]=='{':level+=1
        if text[i]=='}':level-=1
        i+=1
    parts.append(text[start:]);return parts

def normalize_tables(text):
    merges=[]
    def replace(match):
        block=match[0];n=len(re.findall(r'>\{\\raggedright',block.split('\\caption',1)[0]))
        header=block.split('\\toprule\\noalign{}',1)[1].split('\\midrule\\noalign{}',1)[0]
        data=block.split('\\endlastfoot',1)[1].rsplit('\\end{longtable}',1)[0]
        content=header+'\n'+data
        content=re.sub(r'\\begin\{minipage\}\[b\]\{\\linewidth\}\\raggedright\s*','',content)
        content=content.replace('\\end{minipage}','')
        lines=[];regions=[]
        for row in split_top(content,'\\\\'):
            if not row.strip():continue
            cells=[]
            for cell in split_top(row,'&'):
                col=len(cells);wide=1;tall=1;cell=cell.strip()
                for command in ('multicolumn','multirow'):
                    mark=re.search(r'\\'+command+r'(?=\{)',cell)
                    if mark:
                        first,end=group(cell,mark.end());_,end=group(cell,end);value,end=group(cell,end)
                        if command=='multicolumn':wide=int(first)
                        else:tall=int(first)
                        cell=cell[:mark.start()]+value+cell[end:]
                if wide>1 or tall>1:regions.append((len(lines),col,len(lines)+tall-1,col+wide-1))
                cells.append(cell);cells.extend(['']*(wide-1))
            if len(cells)!=n:raise ValueError(f'Table grid expected {n} columns, got {len(cells)}: {row[:100]}')
            lines.append(' & '.join(cells)+' \\\\')
        merges.append(regions)
        caption=block[block.index('\\caption'):block.index('\\toprule\\noalign{}')].replace('\\tabularnewline','')
        return '\\begin{longtable}{'+'l'*n+'}\n'+caption+'\\\\\n'+'\n'.join(lines)+'\n\\end{longtable}'
    return re.sub(r'\\begin\{longtable\}.*?\\end\{longtable\}',replace,text,flags=re.S),merges
