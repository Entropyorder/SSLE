"""Deterministic vector figures and actual Cairo rasterization, plus Word report."""
from pathlib import Path
import json,platform,shutil
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
import cairosvg
from docx import Document
from docx.shared import Inches,Pt,RGBColor

COLORS=['#144f64','#bd592e','#66947e']
def render(r,d,out):
    out=Path(out);figdir=out/'figures';figdir.mkdir(parents=True,exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.titlesize':12,'axes.labelsize':10,
        'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False,'axes.grid':True,'grid.alpha':.18,'axes.axisbelow':True})
    labels=r['labels'];v=np.asarray(r['estimates']);se=np.asarray(r['se']);groups=r['groups']
    def at(l):return labels.index(l)
    def get(l):return v[at(l)]
    def save(fig,name,title,note):
        fig.suptitle(title,x=.055,ha='left',fontsize=18,fontweight='bold',color='#143c4d')
        fig.text(.055,.025,'Source: Census ACS 2024 1-year DC PUMS | '+note,fontsize=9,color='#4b5563')
        fig.subplots_adjust(left=.09,right=.96,bottom=.13,top=.84,wspace=.34,hspace=.5)
        svg=figdir/(name+'.svg');fig.savefig(svg,facecolor='white')
        cairosvg.svg2png(url=str(svg),write_to=str(figdir/(name+'.png')),output_width=1800,output_height=1050)
        plt.close(fig)
    fig,axs=plt.subplots(2,2,figsize=(12,7))
    for row,view in enumerate(['household','resident']):
        ax=axs[row,0]
        for off,metric,j,color in [(-.12,'ratio',2,COLORS[0]),(.12,'residual',4,COLORS[1])]:
            ix=[at(f'{view}|{g}|{metric}|{j}') for g in range(3)]
            ax.errorbar(v[ix]*100,np.arange(3)+off,xerr=1.96*se[ix]*100,fmt='o',capsize=3,color=color,label=metric)
        ax.set(yticks=range(3),yticklabels=groups,xlim=(0,100),xlabel='Burdened share (%)',title=f'{chr(65+row*2)}  {view.title()} perspective')
        ax.legend(frameon=False,ncol=2,loc='lower right',fontsize=8)
        ax=axs[row,1]
        for off,metric,color in [(-.1,'ratio',COLORS[0]),(.1,'residual',COLORS[1])]:
            ix=[at(f'{view}|contrast|{a}-{b}|{metric}') for a,b in [(0,1),(0,2),(1,2)]]
            ax.errorbar(v[ix]*100,np.arange(3)+off,xerr=1.96*se[ix]*100,fmt='o',capsize=3,color=color)
        ax.axvline(0,color='#555',lw=1);ax.set(yticks=range(3),yticklabels=['Single - multi','Single - children','Multi - children'],xlabel='Paired difference (percentage points)',title=f'{chr(66+row*2)}  Paired contrasts')
    save(fig,'estimands','01  Two definitions, two populations','Ratio >30%; residual <$18k/equivalent/year. 95% pointwise SDR intervals.')
    fig,axs=plt.subplots(2,2,figsize=(12,7))
    for row,view in enumerate(['household','resident']):
        for col,metric,x in [(0,'ratio',np.asarray(r['thresholds'])*100),(1,'residual',np.asarray(r['budgets'])/1000)]:
            ax=axs[row,col]
            for g in range(3):
                ix=[at(f'{view}|{g}|{metric}|{j}') for j in range(9)]
                ax.plot(x,v[ix]*100,color=COLORS[g],label=groups[g],lw=2)
                ax.fill_between(x,(v[ix]-1.96*se[ix])*100,(v[ix]+1.96*se[ix])*100,color=COLORS[g],alpha=.12)
            ax.set(ylim=(0,100),xlabel='Ratio threshold (%)' if col==0 else 'Annual policy budget ($000/equivalent)',ylabel=f'{view.title()} share (%)',title=f'{chr(65+row*2+col)}  {metric.title()} sensitivity')
    axs[0,0].legend(frameon=False,fontsize=8,ncol=3,bbox_to_anchor=(-.02,1.38),loc='upper left')
    save(fig,'thresholds','02  Sensitivity changes the question','Shading: pointwise 95% SDR; budgets are policy parameters, not poverty lines.')
    fig,axs=plt.subplots(2,3,figsize=(12,7))
    cmap=ListedColormap(['#c2633a','#e5e7eb','#42816c'])
    for row,view in enumerate(['household','resident']):
        for col,(a,b) in enumerate([(0,1),(0,2),(1,2)]):
            ax=axs[row,col];grid=np.asarray(r['agreement'][f'{view}|{a}-{b}'])
            ax.pcolormesh(np.linspace(11.25,24.75,10),np.linspace(17.5,62.5,10),grid,cmap=cmap,vmin=-1,vmax=1,rasterized=False)
            ax.set(xticks=[12,18,24],yticks=[20,30,40,50,60],xlabel='Annual budget ($000)',ylabel='Ratio threshold (%)' if col==0 else '',title=f'{view.title()}: {a+1} vs {b+1}')
            ax.grid(False)
    from matplotlib.patches import Patch
    fig.legend(handles=[Patch(color=cmap(0),label='Opposite ordering'),Patch(color='#e5e7eb',label='Tie'),Patch(color=cmap(2),label='Same ordering')],loc='upper center',bbox_to_anchor=(.5,.92),ncol=3,frameon=False)
    save(fig,'reversals','03  Where population priorities reverse','1=single adult; 2=multiple adults; 3=with children. Grid point estimates, not a significance map.')
    fig,axs=plt.subplots(2,2,figsize=(12,7));q=np.asarray(r['quintiles'])
    for row,view in enumerate(['household','resident']):
        ax=axs[row,0]
        for k,(name,color) in enumerate([('Ratio >30%',COLORS[0]),('Residual <$18k',COLORS[1])]):
            ax.plot(range(1,6),q[row*5:(row+1)*5,k]*100,'o-',color=color,label=name)
        ax.set(ylim=(0,100),xticks=range(1,6),xlabel='Household-income weighted quintile',ylabel='Burdened share (%)',title=f'{chr(65+row*2)}  {view.title()}: income composition')
        ax.legend(frameon=False,fontsize=8)
        ax=axs[row,1];left=np.zeros(3)
        for a,b,color,label in [(0,0,'#d7e4df','Neither'),(1,0,'#76a4b2','Ratio only'),(0,1,'#e5ab8c','Residual only'),(1,1,'#9b482c','Both')]:
            vals=np.array([get(f'{view}|{g}|overlap|{a}{b}')*100 for g in range(3)])
            ax.barh(range(3),vals,left=left,color=color,label=label,height=.65);left+=vals
        ax.set(yticks=range(3),yticklabels=groups,xlim=(0,100),xlabel='Positive-income cash renters (%)',title=f'{chr(66+row*2)}  Definitions classify different households')
    axs[0,1].legend(frameon=False,ncol=4,fontsize=8,bbox_to_anchor=(-.05,1.35),loc='upper left')
    save(fig,'composition','04  Composition and classification','Both panels use positive-income renters. Quintile ties remain together; cuts re-estimated in replicates.')
    doc=Document();sec=doc.sections[0];sec.page_width=Inches(8.5);sec.page_height=Inches(11)
    sec.left_margin=sec.right_margin=Inches(.65);sec.top_margin=sec.bottom_margin=Inches(.6)
    style=doc.styles['Normal'];style.font.name='Calibri';style.font.size=Pt(11)
    style.paragraph_format.space_after=Pt(8)
    doc.add_heading('Who is burdened by rent?',0)
    doc.add_paragraph('DC 2024 | Household and resident perspectives',style='Subtitle')
    doc.add_heading('Evidence and interpretation',1)
    contrast='household|contrast|0-2|residual';i=at(contrast);lo,hi=np.asarray(r['ci95'])[i]*100
    direction='higher' if v[i]>0 else 'lower'
    statement=(f'At the $18,000 annual budget per sqrt(NP), the residual shortfall rate for single-adult households is {abs(v[i])*100:.1f} percentage points {direction} than for households with children (paired pointwise 95% interval for single minus children: {lo:.1f} to {hi:.1f} points). ')
    statement+=('The interval excludes zero, supporting a directional difference at this parameter.' if lo>0 or hi<0 else 'The interval includes zero, so the point ranking is not a clear directional population difference at this parameter.')
    doc.add_paragraph(statement)
    reversal_count=sum(int((np.asarray(g)==-1).sum()) for g in r['agreement'].values())
    doc.add_paragraph(f'Across the six view/pair grids, {reversal_count} of 486 evaluated cells show opposite point orderings under the two definitions. This is evidence about parameter-dependent descriptive priorities; it is not a count of independent tests or a claim about every point between the grid nodes. Paired contrasts retain covariance, while the grid intentionally shows point rankings only.')
    doc.add_paragraph('A residual budget asks whether money remaining after rent meets a selected amount per equivalent resident. The ratio asks whether rent exceeds a selected fraction of positive income. Different denominators and household size make their rankings substantively different. The budget is a policy parameter and sqrt(NP) is a declared modeling choice. This study does not reproduce an EPI poverty or consumption-basket calculation, and it estimates no causal effect of housing assistance.')
    table=doc.add_table(rows=1,cols=4);table.style='Light Shading Accent 1'
    for c,t in zip(table.rows[0].cells,['Population','Sample n','Ratio >30% HH','Residual <$18k HH']):c.text=t
    for g in range(3):
        for c,t in zip(table.add_row().cells,[groups[g],str(r['audit']['group_n'][g]),f'{get(f"household|{g}|ratio|2")*100:.2f}%',f'{get(f"household|{g}|residual|4")*100:.2f}%']):c.text=t
    doc.add_heading('Sample, exclusions and design',1)
    doc.add_paragraph('The complete original DC housing and person files contain 3,914 housing records and 6,547 person records. Person records are aggregated by SERIALNO, then joined one-to-one to housing; all occupied housing member counts match NP. The cash-renter sample contains 1,545 households and 42 nonpositive-income households. Ratio rates exclude these 42; residual rates include them. Resident estimates weight these same households by NP×WGTP, not PWGTP. They describe residents of cash-renter households, not all DC persons.')
    doc.add_paragraph('Exclusions: '+', '.join(f'{k}={r["audit"][k]}' for k in ['vacant','gq','owners','no_cash_rent','missing_required'])+'. Missing/NIU is not recoded to zero. Gross rent is monthly, annualized once, and includes utilities. The official six-decimal ADJINC and ADJHSG factors put income and rent into 2024 dollars.')
    descriptions=[('estimands','Definitions and denominators','Ratios use positive income; residuals include nonpositive income. Paired group differences use the synchronized joint covariance, rather than independent standard errors.'),('thresholds','Parameter sensitivity','All 80 WGTP replicates update population denominators, curves, contrasts and quintile cutpoints. Bands are normal pointwise 95% intervals, not simultaneous bands. Small domains, especially the 183 households with children, limit precision.'),('reversals','Auditable ordering boundaries','The diagnostics contain observed event thresholds and grid-adjacent sign-change brackets. Empirical rates are step functions; a grid bracket is not an interpolated exact root. A point reversal does not establish a statistically significant reversal.'),('composition','Composition and overlap','Household-weighted quintiles use positive incomes and are recomputed in every replicate; all ties stay in the lower bin. Resident quintiles retain those household-defined cuts. The overlap uses the common positive-income universe so its four cells sum to one.')]
    for name,title,caption in descriptions:
        doc.add_page_break();doc.add_heading(title,1);doc.add_picture(str(figdir/(name+'.png')),width=Inches(7.15));doc.add_paragraph(caption)
        doc.add_paragraph('All panels in this report are generated from the same results.json and ordered covariance diagnostics. Household and resident estimates intentionally use different population weights; ratio and residual headline denominators intentionally differ as declared above.')
    doc.add_heading('Sources and interpretation limits',1)
    doc.add_paragraph('Census 2024 ACS PUMS dictionary and Accuracy of the PUMS, pages 12–14: estimates use main and 80 replicate weights with SDR covariance (4/80)Σ(θr−θ)(θr−θ)ᵀ. Census cautions that a zero SDR SE for uncontrolled discrete estimates does not establish zero sampling variation. Sparse or saturated cells are descriptive and should not be used for certainty claims. Nonresponse, imputation and ACS sampling scope remain.')
    doc.add_paragraph('Harvard JCHS, America’s Rental Housing 2026, Figure 24 (printed page 29) and Figure 25 (printed page 30), were read as visual anchors for shared axes, income-group comparisons, external legends and source notes. Their national/time-series values are not used here. Their exclusion conventions and plotted statistics differ from this public contract. Source URL: https://www.jchs.harvard.edu/sites/default/files/reports/files/Harvard_JCHS_Americas_Rental_Housing_2026.pdf')
    doc.add_paragraph('Specify the policy objective and denominator before ranking groups. The grid documents ordering differences at the evaluated threshold and budget nodes; paired intervals cover selected fixed contrasts. Neither locates every between-node boundary nor identifies intervention effects. Whole-domain stability requires separate coverage; fixed-estimand sampling uncertainty remains distinct.')
    doc.save(out/'report.docx')
    for name,obj in [('results',r),('diagnostics',d)]: (out/(name+'.json')).write_text(json.dumps(obj,indent=2,allow_nan=False),encoding='utf-8')
    # A self-contained replay entry plus the explicitly scoped source modules.
    package=out/'ssle_factory';package.mkdir(exist_ok=True)
    (package/'__init__.py').write_text('',encoding='utf-8')
    for name in ['housing_figure_analysis.py','housing_figure_task.py','housing_figure_render.py']:
        shutil.copyfile(Path(__file__).with_name(name),package/name)
    (out/'analysis.py').write_text('import runpy\nrunpy.run_module("ssle_factory.housing_figure_analysis", run_name="__main__")\n',encoding='utf-8')
    (out/'run.json').write_text(json.dumps({'source_sha256':d['source_sha256'],'command':'python -m ssle_factory.housing_figure_analysis MATERIALS OUTPUT','versions':{'python':platform.python_version(),'numpy':np.__version__,'matplotlib':matplotlib.__version__,'CairoSVG':cairosvg.__version__}},indent=2),encoding='utf-8')
    return out
