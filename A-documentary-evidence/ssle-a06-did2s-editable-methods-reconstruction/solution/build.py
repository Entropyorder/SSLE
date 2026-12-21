"""Compile an editorial extract from the archived original author TeX, offline."""
from pathlib import Path
import os, subprocess
R=Path('/app/submission')
os.chdir(R)
# The CTAN font tree is source-independent. TEXINPUTS/TFMFONTS/T1FONTS locate its files.
env=dict(os.environ)
font=R/'inconsolata'
if font.exists():
 for key in ('TEXINPUTS','TFMFONTS','T1FONTS','ENCFONTS','TEXFONTMAPS'):
  env[key]=str(font)+'//:'+env.get(key,'')
 cmd=['pdflatex','-interaction=nonstopmode','-halt-on-error','-no-shell-escape','reconstruction.tex']
else:cmd=['pdflatex','-interaction=nonstopmode','-halt-on-error','-no-shell-escape','reconstruction.tex']
for _ in range(2):
 p=subprocess.run(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=150)
 if p.returncode:raise RuntimeError(p.stdout[-6000:])
source=R/'reconstruction.pdf'
(R/'reconstruction.pdf').write_bytes(source.read_bytes())
print('Compiled original-source editorial reconstruction:',source.name)

import csv, json, re, hashlib
specs=json.loads((R/'unit_specs.json').read_text())
aux=(R/'reconstruction.aux').read_text()
pages={k:int(v) for k,v in re.findall(r'\\zref@newlabel\{([^}]+)\}\{[^\n]*?\\abspage\{(\d+)\}',aux)}
rows=[]
for item in specs:
 lines=(R/item['file']).read_text().splitlines()
 line=next(i for i,l in enumerate(lines,1) if ('\\zlabel{'+item['label']+'}') in l)
 rows.append(dict(unit_id=item['unit_id'],unit_type=item['unit_type'],source_page=item['source_page'],source_location=item['source_location'],latex_location=item['file']+':'+str(line),proof_page=str(pages[item['label']]),notes='Native authored-source unit; editorial marker invisible.'))
with (R/'correspondence.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
source=Path('/app/materials/source.pdf')
(R/'handoff.md').write_text('# Editorial reconstruction handoff\n\nSource PDF SHA256: '+hashlib.sha256(source.read_bytes()).hexdigest()+'\n\nBuild: bash /app/submission/run.sh; pdfLaTeX twice, no shell escape. The project preserves native equations, tables and algorithm/code structure from the attributed published source. Generic journal style/font dependencies are local. The original PDF governs content; reflow may move page boundaries. Actual PDF page references are obtained from zref absolute-page labels. No external network is used and no human review is claimed. Source anomalies remain literal. The solution is an editorial extraction of original author TeX; the provenance record stays on the trusted construction side.\n')

import sys
subprocess.run([sys.executable,str(R/'diagnostics.py')],cwd=R,env=env,check=True,timeout=60)
for _ in range(2):
 note=subprocess.run(['pdflatex','-interaction=nonstopmode','-halt-on-error','-no-shell-escape','technical_note.tex'],cwd=R,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=90)
 if note.returncode:raise RuntimeError(note.stdout[-6000:])
