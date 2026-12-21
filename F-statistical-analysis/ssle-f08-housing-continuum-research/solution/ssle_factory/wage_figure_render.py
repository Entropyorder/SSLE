"""Matplotlib vectors, actual Cairo PNGs and an embedded Word briefing."""
from pathlib import Path
import csv
import json
import sys
import platform
import numpy as np

def render(r,d,out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import cairosvg
    from docx import Document
    from docx.shared import Inches,Pt
    out=Path(out); figs=out/'figures'; figs.mkdir(parents=True,exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,
        'axes.spines.right':False,'axes.titleweight':'bold','svg.fonttype':'none',
        'axes.labelcolor':'#263746','text.color':'#263746','axes.edgecolor':'#9fa9ad'})
    colors=['#176778','#b75e39','#77874c','#594d86']; q=np.arange(10,100,10)
    audit=[]
    def record(fig,panel,series,x,y,unit,source):
        for a,b in zip(x,y): audit.append([fig,panel,series,float(a),float(b),unit,source])
    def base(title):
        fig,ax=plt.subplots(1,2,figsize=(12,4.8),layout='constrained')
        fig.suptitle(title,fontsize=17,fontweight='bold',x=.03,ha='left')
        for a in ax: a.grid(axis='y',color='#e1e5e8',linewidth=.7); a.set_axisbelow(True)
        return fig,ax
    def save(fig,name,note):
        fig.supxlabel(note,fontsize=8,color='#53616c')
        svg=figs/(name+'.svg'); fig.savefig(svg,format='svg',facecolor='white')
        cairosvg.svg2png(url=str(svg),write_to=str(figs/(name+'.png')),output_width=1800,output_height=720)
        plt.close(fig)
    f,ax=base('01  |  Work intensity changes the comparison')
    for i,n in enumerate(('annual','ftfy')):
        ax[0].plot(q,r[n]['gap'],marker='o',color=colors[i],label=n.upper())
        record('distribution','A',n,q,r[n]['gap'],'log male/female','results.'+n+'.gap')
    ax[0].set(xlabel='Percentile',ylabel='Log annual income gap',title='A  Annual salary income');ax[0].legend(frameon=False)
    for i,sex in enumerate(('male','female')):
        ax[1].plot(q,r['proxy'][sex],marker='o',color=colors[i],label=sex.title())
        record('distribution','B',sex,q,r['proxy'][sex],'2024 USD per usual hour proxy','results.proxy.'+sex)
    ax[1].set(xlabel='Percentile',ylabel='2024 USD / usual hour proxy',title='B  FTFY hourly proxy');ax[1].legend(frameon=False)
    save(f,'distribution','ACS 2024 one-year DC • age 25–64, positive WAGP • FTFY: 50+ weeks, 35–98 usual hours • no causal interpretation')
    f,ax=base('02  |  Composition and the upper-tail gap')
    series=[('Raw FTFY',r['proxy']),('Age only',d['sensitivity']['age']),('Education only',d['sensitivity']['edu']),('Joint',r['standardized'])]
    for i,(name,values) in enumerate(series):
        ax[0].plot(q,values['gap'],color=colors[i],marker='o',label=name)
        record('composition','A',name,q,values['gap'],'log male/female','results.proxy / diagnostics.sensitivity / results.standardized')
    ax[0].set(xlabel='Percentile',ylabel='Log hourly proxy gap',title='A  Common pooled composition');ax[0].legend(frameon=False,fontsize=8)
    names=list(r['tails']);y=[r['tails'][n]['q90_minus_q50'] for n in names];err=[1.96*r['tails'][n]['se'] for n in names]
    ax[1].errorbar(range(4),y,yerr=err,fmt='o',capsize=5,color=colors[0]);ax[1].axhline(0,color='#9fa9ad',lw=1)
    ax[1].set(xticks=range(4),xticklabels=names,ylabel='q90 gap − q50 gap (log points)',title='B  Tail contrast, pointwise 95% intervals')
    record('composition','B','tail contrast',range(4),y,'log points','results.tails');record('composition','B','95% halfwidth',range(4),err,'log points','1.96*results.tails.se')
    save(f,'composition','Poststratified sex-specific CDFs • fixed pooled target • 3 age × 3 education cells • tail intervals are pointwise')
    f,ax=base('03  |  Joint survey uncertainty across quantiles')
    for j,(name,index) in enumerate((('proxy',2),('standardized',3))):
        a=ax[j]; start=index*9;lo=d['lower'][start:start+9];hi=d['upper'][start:start+9]
        a.fill_between(q,lo,hi,color=colors[j],alpha=.17,label='95% Bonferroni band')
        a.plot(q,r[name]['gap'],color=colors[j],marker='o');a.axhline(0,color='#9fa9ad',lw=1)
        a.set(xlabel='Percentile',ylabel='Log hourly proxy gap',title=('A  Raw FTFY' if j==0 else 'B  Joint standardized'));a.legend(frameon=False,fontsize=8)
        record('uncertainty',str(j),'gap',q,r[name]['gap'],'log male/female','results.'+name+'.gap')
        record('uncertainty',str(j),'lower',q,lo,'log points','diagnostics.lower');record('uncertainty',str(j),'upper',q,hi,'log points','diagnostics.upper')
    save(f,'uncertainty','80 SDR replicates • 4/80 full-centered covariance • 36-coordinate family • approximate normal coverage; fixed estimated reference')
    f,ax=base('04  |  Support makes adjustment inspectable')
    counts=np.array(d['support']['counts']);xx=np.arange(len(counts))
    for j,sex in enumerate(('Male','Female')):
        ax[0].bar(xx+(j-.5)*.36,counts[:,j],.36,color=colors[j],label=sex)
        record('support','A',sex,xx,counts[:,j],'unweighted persons','diagnostics.support.counts')
    ax[0].axhline(60,color=colors[3],ls='--',label='Sensitivity threshold 60')
    ax[0].set(xticks=xx,xticklabels=[f'{x//3+1}/{x%3+1}' for x in d['support']['cell_order']],xlabel='Age group / education group',ylabel='FTFY persons',title='A  Both sexes in every baseline cell');ax[0].legend(frameon=False,fontsize=8)
    for j,(name,v) in enumerate((('Threshold20',r['standardized']['gap']),('Threshold60',d['sensitivity']['strict']['gap']))):
        ax[1].plot(q,v,color=colors[j],marker='o',label=name);record('support','B',name,q,v,'log male/female','results.standardized / diagnostics.sensitivity.strict')
    ax[1].set(xlabel='Percentile',ylabel='Standardized hourly proxy log gap',title='B  Sparse-cell exclusion sensitivity');ax[1].legend(frameon=False,fontsize=8)
    save(f,'support',f"Retained pooled mass: baseline {d['support']['retained_mass']:.1%}; strict {d['support']['strict_retained_mass']:.1%} • thresholds are design choices")
    with (out/'figure-audit.csv').open('w',newline='',encoding='utf-8') as h:
        w=csv.writer(h);w.writerow(['figure','panel','series','x','value','units','provenance']);w.writerows(audit)
    doc=Document();sec=doc.sections[0];sec.page_width=Inches(8.5);sec.page_height=Inches(11)
    sec.top_margin=sec.bottom_margin=Inches(.65);sec.left_margin=sec.right_margin=Inches(.65)
    doc.styles['Normal'].font.name='Calibri';doc.styles['Normal'].font.size=Pt(10)
    doc.add_heading('DC wage and salary distributions',0)
    doc.add_paragraph('2024 ACS one-year PUMS | Descriptive research briefing')
    doc.add_paragraph(f"The complete source contains {r['population']['raw_rows']:,} person records; {r['population']['positive_rows']:,} age25–64 residents have positive wage/salary income. The FTFY proxy analysis retains {r['population']['ftfy_rows']:,} observations. Annual income is not an hourly wage.")
    med=r['proxy']['gap'][4];adj=r['standardized']['gap'][4]
    doc.add_paragraph(f'The raw FTFY median log hourly proxy gap is {med:.4f}, compared with {adj:.4f} after joint composition standardization. These contrasts describe resident income distributions and work intensity, rather than a causal discrimination effect. The source SEX variable is binary; it does not cover all gender identities.')
    descriptions=[('distribution','Annual WAGP is adjusted using ADJINC. The hourly proxy divides by reported weeks and usual hours; it need not equal an observed hourly pay rate. FTFY changes selection as well as work exposure.'),('composition','Common target age and education shares compare standardized CDFs. Age-only and education-only curves show how each observed composition dimension changes the gap. Tail contrasts use cross-quantile survey covariance.'),('uncertainty',d['method']['validity']),('support','Nine joint cells are supported by both sexes. Dropping cells with fewer than 60 observations per sex changes the target population. Retained population mass and the displayed comparison disclose that estimand change.')]
    for name,text in descriptions:
        doc.add_heading(name.title(),1);doc.add_picture(str(figs/(name+'.png')),width=Inches(7.1));doc.add_paragraph(text)
    doc.add_heading('Numerical figure audit',1)
    doc.add_paragraph('All plotted numbers, including band endpoints and tail interval halfwidths, appear below and in figure-audit.csv. Units and field provenance are explicit. Census source SHA256 values are in run.json and source_manifest.json.')
    for figure in ('distribution','composition','uncertainty','support'):
        doc.add_heading(figure.title()+' values',2)
        table=doc.add_table(rows=1,cols=5);table.style='Light Shading Accent 1'
        for cell,text in zip(table.rows[0].cells,['Panel / series','x','Value','Units','Provenance']):cell.text=text
        for fig,panel,series,x,y,unit,source in audit:
            if fig!=figure:continue
            for cell,text in zip(table.add_row().cells,[panel+' / '+series,f'{x:g}',f'{y:.6g}',unit,source]):cell.text=text
    doc.add_heading('Methods and limitations',1)
    for value in d['method'].values():doc.add_paragraph(value)
    doc.add_paragraph('Education: SCHL<=20 below BA,21 BA,22–24 graduate. Ages25–34,35–49,50–64. Positive wage income excludes zero earners and self-employment-only residents. DC is a resident sample, not a sample of jobs located in DC. The sample is not Sweden. Rounded/top-coded earnings, hour topcodes, imputation, occupation and labor-force selection limit substantive explanations.')
    fixed=np.sqrt(np.diag(np.array(d['joint_covariance'])))[27:]
    updated=np.sqrt(np.diag(d['sensitivity']['updated_target_covariance']))
    doc.add_paragraph(f'Fixed-target standardized median SE {fixed[4]:.5f}; re-estimated pooled-reference median SE {updated[4]:.5f}. Fixed support is retained in both. Neither choice includes uncertainty about the data-selected support rule. Strict-support maximum gap change {d["sensitivity"]["strict_max_change"]:.5f} log points.')
    doc.add_heading('Sources and visual anchor',1)
    doc.add_paragraph('Census Bureau ACS 2024 one-year DC PUMS complete person raw file, data dictionary, and Accuracy of the PUMS. Census government data are public. Albrecht, Bjorklund and Vroman, Is There a Glass Ceiling in Sweden?, IZA DP282, author manuscript PDF page36, printed32, Figure1 (Sweden98), visually inspected. Journal DOI10.1086/344126. The percentile-axis/line visual is the anchor; all numbers and analysis here are new DC estimates. The paper remains copyright its owners; full PDF is excluded from agent materials.')
    doc.save(out/'report.docx')
    for name,value in [('results.json',r),('diagnostics.json',d)]:
        (out/name).write_text(json.dumps(value,indent=2,allow_nan=False),encoding='utf-8')
    (out/'run.json').write_text(json.dumps(dict(command=[sys.executable,*sys.argv],versions=dict(python=platform.python_version(),numpy=np.__version__,matplotlib=matplotlib.__version__,cairosvg=cairosvg.__version__),source_sha256=r['sources']),indent=2),encoding='utf-8')
    # Copy the actual runnable package modules without importing candidate code.
    import shutil
    for name in ('wage_figure_analysis.py','wage_figure_render.py'):
        shutil.copyfile(Path(__file__).with_name(name),out/name)
    (out/'analysis.py').write_text('from wage_figure_analysis import compute\nfrom wage_figure_render import render\nimport sys\nr,d=compute(sys.argv[1])\nrender(r,d,sys.argv[2])\n',encoding='utf-8')
    return out

if __name__=='__main__':
    from .wage_figure_analysis import compute
    r,d=compute(sys.argv[1]);render(r,d,sys.argv[2])
