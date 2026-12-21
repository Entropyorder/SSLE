"""Seven actual multipanel vector figures and an evidence-linked Word report.

Only computed candidate-format inputs are used. Plot grids are derived for
display; they are never the complete-set or continuous-area computation.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys

FIGURES=['source_and_spread','joint_uncertainty','price_plane','reciprocal_geometry',
         'complete_slices','area_decomposition','calibration_scope']
COLORS=['#24586F','#B36940','#64866D','#826894']


def _records(value):return list(value.values()) if isinstance(value,dict) else value


def _fmt(value):
    return '-inf' if value=='neg_inf' else '+inf' if value=='pos_inf' else f'{100*value:.4g}'


def _set_text(rows):
    if not rows:return 'Empty'
    return ' union '.join('{'+_fmt(lo)+'}' if lo==hi else '['+_fmt(lo)+', '+_fmt(hi)+']' for lo,hi in rows)


def _control_set(rows):
    def value(x):return '-inf' if x=='neg_inf' else '+inf' if x=='pos_inf' else f'{x:.5g}'
    return 'Empty' if not rows else ' union '.join('{'+value(lo)+'}' if lo==hi else '['+value(lo)+', '+value(hi)+']' for lo,hi in rows)


def _plots(r,d,directory):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Ellipse,Patch,FancyBboxPatch
    import numpy as np
    from .capital_ratio_plane import RatioPlane
    plt.rcParams.update({'font.family':'serif','font.serif':['DejaVu Serif'],
        'font.size':10,'axes.titlesize':12,'axes.labelsize':10,'svg.fonttype':'none',
        'axes.spines.top':False,'axes.spines.right':False,'figure.facecolor':'white','savefig.facecolor':'white'})
    cases={int(x['lag']):x for x in _records(r['cases'])};diags={int(x['lag']):x for x in _records(d['cases'])}
    fits={int(x['horizon']):x for x in _records(r['baseline'])};figures={}
    def setup(title,labels,size=(11.2,7.4)):
        fig,axes=plt.subplots(2,2,figsize=size,layout='constrained');fig.suptitle(title,fontsize=15)
        for ax,label in zip(axes.flat,labels):ax.set_title(label,loc='left',pad=8);ax.grid(alpha=.15)
        return fig,axes
    fig,ax=setup('One predeclared economic spread and two exposure horizons',
        ['a  Full quarterly spread history','b  Four-quarter exposure regression',
         'c  Eight-quarter exposure regression','d  Original asset means and fixed endpoints'])
    names=fits[4]['asset_names'];w=np.array([1 if n=='REV10' else -1 if n=='REV1' else 0 for n in names])
    short=np.asarray(fits[4]['one_quarter_returns'])@w;q=np.asarray(fits[4]['time_calendar']['quarters'])
    ax[0,0].plot(q/4,100*short,color=COLORS[0],lw=.8);ax[0,0].axhline(100*short.mean(),color=COLORS[1],lw=1.5)
    ax[0,0].set(xlabel='Calendar year  1963Q3 to 2013Q4',ylabel='One-quarter REV10 minus REV1 return (pp)')
    ax[0,0].text(.02,.95,f'T={len(q)}; mean={100*short.mean():.4f} pp',transform=ax[0,0].transAxes,va='top',fontsize=9)
    for panel,h in [(ax[0,1],4),(ax[1,0],8)]:
        fit=fits[h];x=np.asarray(fit['factor']);y=np.asarray(fit['horizon_returns'])@w
        beta=float(np.asarray(fit['beta'])@w);intercept=float(np.asarray(fit['first_pass_intercept'])@w)
        panel.scatter(100*x,100*y,s=12,color=COLORS[0],alpha=.55)
        xx=np.array([x.min(),x.max()]);panel.plot(100*xx,100*(intercept+beta*xx),color=COLORS[1],lw=1.7)
        panel.set(xlabel=f'{h}-quarter capital-share growth (pp)',ylabel=f'{h}-quarter spread excess return (pp)')
        panel.text(.02,.96,f'n={len(x)}; beta spread={beta:.5f}',transform=panel.transAxes,va='top',fontsize=9)
    means=100*np.asarray(fits[4]['mean_one_quarter_returns']);c=[COLORS[1] if n in ('REV1','REV10') else '#B7C5CA' for n in names]
    ax[1,1].bar(range(10),means,color=c);ax[1,1].set_xticks(range(10),names,rotation=40)
    ax[1,1].set(ylabel='Mean one-quarter excess return (pp)',xlabel='Original longreversal source order')
    ax[1,1].text(.98,.95,f'Fixed difference: {means[-1]-means[0]:.4f} pp',transform=ax[1,1].transAxes,ha='right',va='top',fontsize=9)
    figures['source_and_spread']=fig

    fig,ax=setup('The same spread covariance with two different inherited radii',
        ['a  L=8 exposure projection','b  L=8 mean and exposure projection',
         'c  L=16 exposure projection','d  L=16 mean and exposure projection'])
    for i,lag in enumerate((8,16)):
        z=np.asarray(diags[lag]['center']);omega=np.asarray(diags[lag]['omega'])
        for j,ix in enumerate(([1,2],[1,0])):
            panel=ax[i,j];scale=np.array([1.,100.]) if j else np.ones(2)
            center=z[ix]*scale;cov=omega[np.ix_(ix,ix)]*scale[:,None]*scale[None,:]
            ev,U=np.linalg.eigh(cov);angle=np.degrees(np.arctan2(U[1,-1],U[0,-1]))
            for mode,color in [('projected',COLORS[1]),('recalibrated',COLORS[0])]:
                cutoff=cases[lag][mode]['cutoff'];diameter=2*np.sqrt(cutoff*ev)
                panel.add_patch(Ellipse(center,diameter[-1],diameter[0],angle=angle,
                    facecolor=color,edgecolor=color,alpha=.15,lw=1.4,label=f'{mode} c={cutoff:.3f}'))
            panel.scatter(*center,s=27,color='black',zorder=5);panel.scatter([0],[0],marker='+',s=45,color='#444444')
            radius=1.08*np.sqrt(cases[lag]['projected']['cutoff']*np.diag(cov))
            panel.set(xlim=(center[0]-radius[0],center[0]+radius[0]),ylim=(center[1]-radius[1],center[1]+radius[1]),
                      xlabel='Four-quarter spread beta',ylabel='Quarterly mean ×100\n(percentage points)' if j else 'Eight-quarter spread beta')
            panel.legend(frameon=False,fontsize=8,loc='upper left')
    figures['joint_uncertainty']=fig

    def contour_plane(panel,lag,mode,limit=.02):
        row=cases[lag][mode];x=np.linspace(-limit,limit,601);xx,yy=np.meshgrid(x,x,indexing='xy')
        p=np.asarray(row['complete']['polynomial']['coefficients']);s=row['complete']['polynomial']['coordinate_scales']
        value=np.polynomial.polynomial.polyval2d(xx/s[0],yy/s[1],p)
        panel.contourf(100*x,100*x,value>=0,levels=[-.5,.5,1.5],colors=['#F2EFE8','#628B7D'],alpha=.88)
        if value.min()<0<value.max():panel.contour(100*x,100*x,value,levels=[0],colors=COLORS[0],linewidths=.8)
        panel.axhline(0,color='white' if row['axes']['lambda8_zero']['components']==[[0.,0.]] else COLORS[0],lw=.8)
        panel.axvline(0,color='white' if row['axes']['lambda4_zero']['components']==[[0.,0.]] else COLORS[0],lw=.8)
        if row['complete']['origin']['accepted']:panel.scatter([0],[0],s=25,color=COLORS[0],edgecolor='white',lw=.5,zorder=5)
        panel.set(xlabel='Price lambda4 (pp / beta4)',ylabel='Price lambda8 (pp / beta8)',xlim=(-100*limit,100*limit),ylim=(-100*limit,100*limit))
    fig,ax=setup('A view of the complete finite price plane',
        ['a  L=8 recalibrated three-moment region','b  L=8 projected original region',
         'c  L=16 recalibrated three-moment region','d  L=16 projected original region'])
    for i,lag in enumerate((8,16)):
        for j,mode in enumerate(('recalibrated','projected')):
            contour_plane(ax[i,j],lag,mode);row=cases[lag][mode]
            text=f'Window fraction {row["areas"]["window"]["fraction"]:.6f}\n41 by 41 map: {row["grid"]["accepted_count"]} / 1681'
            ax[i,j].text(.03,.97,text,transform=ax[i,j].transAxes,va='top',fontsize=9,
                         bbox=dict(facecolor='white',edgecolor='none',alpha=.9))
            if mode=='projected':ax[i,j].text(.03,.04,'Complete result: all finite real price pairs',transform=ax[i,j].transAxes,fontsize=9)
            else:ax[i,j].text(.03,.04,'lambda4=0: {0}; lambda8=0: '+('all R' if lag==8 else '{0}'),transform=ax[i,j].transAxes,fontsize=9)
    figures['price_plane']=fig

    fig,ax=setup('Reciprocal coordinates omit exceptional price coordinates',
        ['a  L=8 reciprocal conic view','b  L=16 reciprocal conic view',
         'c  Compatible prices approach the origin','d  Origin and nonzero-axis restrictions'])
    for j,lag in enumerate((8,16)):
        row=cases[lag]['recalibrated'];M=np.asarray(row['reciprocal']['conic_matrix'])
        x=np.linspace(-8,8,501);xx,yy=np.meshgrid(x,x)
        v=M[0,0]+2*M[0,1]*xx+2*M[0,2]*yy+M[1,1]*xx**2+2*M[1,2]*xx*yy+M[2,2]*yy**2
        ax[0,j].contourf(x,x,v>=0,levels=[-.5,.5,1.5],colors=['#F2EFE8','#628B7D'])
        ax[0,j].contour(x,x,v,levels=[0],colors=COLORS[0],linewidths=1)
        ax[0,j].axhline(0,color='white',lw=1);ax[0,j].axvline(0,color='white',lw=1)
        ax[0,j].set(xlabel='u = 0.01 / lambda4  (dimensionless)',ylabel='v = 0.01 / lambda8  (dimensionless)')
        ax[0,j].text(.02,.96,'Nonzero finite prices only; display window',transform=ax[0,j].transAxes,va='top',fontsize=8,
                     bbox=dict(facecolor='white',edgecolor='none',alpha=.88))
        points=row['origin_approach']['points'];px=[100*p['lambda4'] for p in points];py=[100*p['lambda8'] for p in points]
        ax[1,0].scatter(px,py,s=28,marker='o' if j==0 else 's',color=COLORS[j],label=f'L={lag} approach witnesses')
        vals=[row['complete']['origin']['Q'],row['axes']['lambda4_zero']['Q_nonorigin'],row['axes']['lambda8_zero']['Q_nonorigin']]
        ax[1,1].bar(np.arange(3)+(j-.5)*.3,np.asarray(vals)/row['cutoff'],width=.29,color=COLORS[j],label=f'L={lag}')
    ax[1,0].scatter([0],[0],color='black',s=22);ax[1,0].set(xlabel='Price lambda4 (pp / beta4)',ylabel='Price lambda8 (pp / beta8)')
    ax[1,0].legend(frameon=False,fontsize=8)
    ax[1,1].axhline(1,color='black',ls='--',lw=1);ax[1,1].set_xticks(range(3),['Origin','lambda4=0, lambda8 != 0','lambda8=0, lambda4 != 0'],rotation=14)
    ax[1,1].set_ylabel('Squared distance / three-moment cutoff');ax[1,1].legend(frameon=False,fontsize=8)
    figures['reciprocal_geometry']=fig

    fig,ax=setup('Complete vertical slices extend beyond the plotted square',
        ['a  L=8 selected complete slices','b  L=16 selected complete slices',
         'c  L=8 full-line topology transitions','d  L=16 full-line topology transitions'])
    chosen=(-.1,-.05,-.01,0.,.005,.02,.1)
    def number(x):return -np.inf if x=='neg_inf' else np.inf if x=='pos_inf' else x
    for j,lag in enumerate((8,16)):
        row=cases[lag]['recalibrated'];slices=_records(row['slices'])
        for k,x in enumerate(chosen):
            cs=min(slices,key=lambda s:abs(s['lambda4']-x))['components']
            if not cs:ax[0,j].text(0,k,'Empty',ha='center',va='center',fontsize=9,color=COLORS[1])
            for lo,hi in cs:
                a,b=number(lo),number(hi)
                if a==b:ax[0,j].scatter([100*a],[k],s=32,color=COLORS[0]);continue
                low,high=max(-100,100*a),min(100,100*b)
                if low>high:continue
                ax[0,j].plot([low,high],[k,k],color=COLORS[0],lw=3)
                if a==-np.inf:ax[0,j].scatter([-99],[k],marker='<',s=30,color=COLORS[0])
                if b==np.inf:ax[0,j].scatter([99],[k],marker='>',s=30,color=COLORS[0])
        ax[0,j].set(yticks=range(len(chosen)),yticklabels=[f'{100*x:g}' for x in chosen],
                    xlim=(-103,103),xlabel='lambda8 (pp / beta8)  finite view with tail arrows',ylabel='Fixed lambda4 (pp / beta4)')
        plane=RatioPlane(diags[lag]['center'],diags[lag]['omega']);critical=row['critical_lambda4']
        low,high=-.115,.055;edges=[low,*[x for x in critical if low<x<high],high]
        legend={}
        for left,right in zip(edges[:-1],edges[1:]):
            cs=plane.vertical_slice((left+right)/2)
            kind='Empty' if not cs else 'Two tails' if len(cs)==2 else 'Bounded interval' if all(np.isfinite(cs[0])) else 'Unbounded'
            color={'Empty':'#EAE5DD','Two tails':'#B87B5A','Bounded interval':'#5C8491','Unbounded':'#7E9985'}[kind]
            ax[1,j].axvspan(100*left,100*right,ymin=.35,ymax=.65,color=color)
            legend[kind]=Patch(facecolor=color,label=kind)
        for x in critical:ax[1,j].axvline(100*x,color='#444444',ls='--',lw=.8)
        ax[1,j].set(xlim=(100*low,100*high),ylim=(0,1),yticks=[],xlabel='Critical lambda4 (pp / beta4)  entire real-line calculation')
        ax[1,j].set_xticks(100*np.asarray(critical),[f'{100*x:.4g}' for x in critical],rotation=65,ha='right',fontsize=9)
        ax[1,j].legend(handles=list(legend.values()),frameon=False,fontsize=8,loc='upper center')
        ax[1,j].text(.02,.07,'Zero is checked by the original equations',transform=ax[1,j].transAxes,fontsize=9)
    figures['complete_slices']=fig

    fig,ax=setup('Geometric area and discrete point counts answer different questions',
        ['a  Fraction of the declared square','b  Fractions within each quadrant',
         'c  Actual quadrant areas','d  Continuous fractions versus finite-grid shares'])
    for j,mode in enumerate(('recalibrated','projected')):
        vals=[cases[lag][mode]['areas']['window']['fraction'] for lag in (8,16)]
        bars=ax[0,0].bar(np.arange(2)+(j-.5)*.32,vals,width=.31,color=COLORS[j],label=mode)
        ax[0,0].bar_label(bars,fmt='%.6f',fontsize=8,padding=2)
    ax[0,0].set(xticks=[0,1],xticklabels=['L=8','L=16'],ylim=(0,1.28),ylabel='Compatible area / square area');ax[0,0].legend(frameon=False,fontsize=8,loc='upper center',ncol=2)
    qmatrix=[]
    for j,lag in enumerate((8,16)):
        quadrants=_records(cases[lag]['recalibrated']['areas']['quadrants']);vals=[q['fraction'] for q in quadrants];qmatrix.append([1e4*q['area'] for q in quadrants])
        bars=ax[0,1].bar(np.arange(4)+(j-.5)*.34,vals,width=.33,color=COLORS[j],label=f'L={lag}')
        ax[0,1].bar_label(bars,fmt='%.4f',fontsize=8,padding=2)
    ax[0,1].set(xticks=range(4),xticklabels=['(-,-)','(-,+)','(+,-)','(+,+)'],ylim=(0,1.02),ylabel='Compatible area / OWN quadrant area')
    ax[0,1].legend(frameon=False,fontsize=8)
    image=ax[1,0].pcolormesh(np.arange(5)-.5,np.arange(3)-.5,qmatrix,cmap='YlGnBu',vmin=0,vmax=4,shading='flat')
    for i in range(2):
        for j in range(4):ax[1,0].text(j,i,f'{qmatrix[i][j]:.5f}',ha='center',va='center',color='white' if qmatrix[i][j]>2 else 'black',fontsize=10)
    ax[1,0].set(xticks=range(4),xticklabels=['(-,-)','(-,+)','(+,-)','(+,+)'],yticks=[0,1],yticklabels=['L=8','L=16'],xlabel='Each quadrant has area 4 pp squared',ylabel='Compatible area (pp squared)');ax[1,0].grid(False)
    for j,field in enumerate(('area','grid')):
        vals=[cases[lag]['recalibrated']['areas']['window']['fraction'] if field=='area' else cases[lag]['recalibrated']['grid']['accepted_count']/1681 for lag in (8,16)]
        bars=ax[1,1].bar(np.arange(2)+(j-.5)*.34,vals,width=.33,color=COLORS[j],label='Continuous area' if field=='area' else 'Finite grid share')
        ax[1,1].bar_label(bars,fmt='%.6f',fontsize=8,padding=2)
    ax[1,1].set(xticks=[0,1],xticklabels=['L=8','L=16'],ylabel='Geometric or finite-domain fraction',ylim=(0,.38));ax[1,1].legend(frameon=False,fontsize=8)
    figures['area_decomposition']=fig

    fig,ax=setup('Calibration, coordinate checks and scientific scope',
        ['a  Radius and zero-vector distances','b  Known-covariance Gaussian probabilities',
         'c  Same-target unit changes','d  Three different scientific questions'])
    vals=[cases[8]['recalibrated']['cutoff'],cases[8]['projected']['cutoff'],cases[8]['recalibrated']['complete']['zero_vector_Q'],cases[16]['recalibrated']['complete']['zero_vector_Q']]
    bars=ax[0,0].bar(range(4),vals,color=[COLORS[0],COLORS[1],COLORS[2],COLORS[3]]);ax[0,0].bar_label(bars,fmt='%.4f',padding=3,fontsize=9)
    ax[0,0].set(xticks=range(4),xticklabels=['3D cutoff','Original 27D','Zero vector L=8','Zero vector L=16'],ylabel='Squared Mahalanobis radius or distance',ylim=(0,48));ax[0,0].tick_params(axis='x',labelsize=8)
    fields=('spread_region_probability','true_nonorigin_compatibility_probability','true_origin_compatibility_probability')
    for j,mode in enumerate(('recalibrated','projected')):
        vals=[cases[8][mode]['normal_reference'][f] for f in fields]
        ax[0,1].plot(range(3),vals,marker='o',color=COLORS[j],label=mode)
    ax[0,1].set(xticks=range(3),xticklabels=['Spread region','True nonorigin','True origin'],ylim=(.94,1.005),ylabel='Analytic normal-reference probability');ax[0,1].legend(frameon=False,fontsize=8)
    for j,lag in enumerate((8,16)):
        checks=diags[lag]['invariance']['checks'];error=[max(1e-15,abs(x['original_Q']-x['transformed_Q'])) for x in checks]
        ax[1,0].plot(range(len(error)),error,marker='o',color=COLORS[j],label=f'L={lag}')
    ax[1,0].set(xlabel='Declared point index',ylabel='Absolute distance gap (floor 1e-15)',yscale='log',ylim=(5e-16,1e-12));ax[1,0].legend(frameon=False,fontsize=8)
    ax[1,1].axis('off')
    ax[1,1].set_title('d  Known Gaussian mathematical controls',loc='left')
    control_rows=[]
    for control in _records(d['gaussian_controls']):
        slices={float(s['lambda4']):s['components'] for s in _records(control['slices'])}
        cs=slices[2.]
        control_rows.append([control['id'],str(control['complete']['origin']['accepted']),
            _control_set(slices[0.]),'2 tails' if len(cs)==2 else _control_set(cs),f'{control["area"]["fraction"]:.6f}'])
    tab=ax[1,1].table(cellText=control_rows,colLabels=['Case','Origin','x=0 slice','x=2 slice','Box fraction'],
        cellLoc='center',bbox=[.01,.35,.98,.38],colWidths=[.12,.16,.22,.22,.28])
    tab.auto_set_font_size(False);tab.set_fontsize(9)
    ax[1,1].text(.04,.20,'All controls: covariance I3, cutoff 1, price scale 1\nBox [-4,4] squared; not observations or empirical returns',
                 transform=ax[1,1].transAxes,fontsize=9)
    figures['calibration_scope']=fig
    for name,fig in figures.items():
        fig.savefig(directory/(name+'.svg'),bbox_inches='tight')
        fig.savefig(directory/(name+'.png'),dpi=180,bbox_inches='tight');plt.close(fig)


CAPTIONS=[
 'The fixed economic direction is REV10 minus REV1. All 202 quarterly returns define the mean; the complete first-pass windows number 199 and 195. Exposure regressions use matched H-quarter returns and capital-share growth, while prices concern the one-quarter expected spread.',
 'These are two-coordinate VIEWS of the three-moment ellipsoid, not fresh two-dimensional 95 percent ellipses. The mean axis is the decimal quarterly mean multiplied by 100, in percentage points. Both regions have identical covariance. The projected original region retains the 27-dimensional cutoff; recalibration uses three degrees of freedom.',
 'The colored window is a display derived from the complete description. Point counts use the separate declared 41 by 41 grid. The projected-region conclusion is all finite real pairs. For recalibration lambda4=0 contains only zero at both lags; lambda8=0 is all real at lag 8 and only zero at lag 16.',
 'Reciprocal coordinates describe nonzero prices and omit the original axes and origin; a reciprocal coordinate equal to zero corresponds to an infinite original price, outside the finite plane. Actual nonzero compatible witnesses approach the accepted origin, so axis isolation is not isolation in the plane.',
 'Tail arrows refer to complete real-line components. The top panels show a finite view of selected complete slices; the bottom panels mark full-line critical abscissae, including transitions outside the square. Complete slices and root cells support the area calculation independently of plotting resolution.',
 'Window fractions use the full square denominator; quadrant fractions use their own quadrant denominators. Absolute areas are shown in squared percentage-point price units. The finite grid share differs from the continuous area fraction. None of these fractions is a probability distribution for prices.',
 'Analytic probabilities refer to a known-covariance normal experiment. Unit checks preserve the same target. G1 to G3 are separate public mathematical controls with covariance I3 and cutoff 1, not observations, synthetic empirical returns or additional 95 percent samples. Fixed-spread compatibility cannot establish all-asset exact pricing or finite-sample HAC validity.'
]


def _document(r,d,out):
    from docx import Document
    from docx.shared import Inches,Pt,RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    doc=Document();section=doc.sections[0]
    section.page_width,section.page_height=Inches(8.27),Inches(11.69)
    section.top_margin=section.bottom_margin=Inches(.62);section.left_margin=section.right_margin=Inches(.68)
    for name in ('Normal','Title','Subtitle','Heading 1','Caption'):
        style=doc.styles[name];style.font.name='Times New Roman';style.font.color.rgb=RGBColor(0,0,0)
        fonts=style.element.get_or_add_rPr().find(qn('w:rFonts'))
        if fonts is not None:
            for key in list(fonts.attrib):
                if 'theme' in key.lower():del fonts.attrib[key]
            for key in ('ascii','hAnsi','eastAsia','cs'):fonts.set(qn('w:'+key),'Times New Roman')
        for borders in list(style.element.iter(qn('w:pBdr'))):borders.getparent().remove(borders)
    doc.styles['Normal'].font.size=Pt(11);doc.styles['Normal'].paragraph_format.space_after=Pt(7)
    doc.styles['Title'].font.size=Pt(23);doc.styles['Heading 1'].font.size=Pt(17)
    doc.styles['Caption'].font.size=Pt(9.5);doc.styles['Caption'].font.bold=False;doc.styles['Caption'].font.italic=False
    section.header.paragraphs[0].text='Capital share research   |   Complete fixed spread plane'
    footer=section.footer.paragraphs[0];footer.alignment=2;footer.add_run('Research reference   ')
    field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
    cases={int(x['lag']):x for x in _records(r['cases'])};diags={int(x['lag']):x for x in _records(d['cases'])}
    def table(headers,rows):
        t=doc.add_table(rows=1,cols=len(headers));t.style='Table Grid'
        for cell,text in zip(t.rows[0].cells,headers):cell.text=str(text)
        for row in rows:
            for cell,text in zip(t.add_row().cells,row):cell.text=str(text)
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for run in p.runs:run.font.size=Pt(9.5)
        return t
    doc.add_paragraph('Complete capital spread price plane','Title')
    doc.add_paragraph('The predeclared REV10 minus REV1 spread across horizons four and eight','Subtitle')
    first=cases[8]['recalibrated'];second=cases[16]['recalibrated']
    doc.add_paragraph(f'The recalibrated spread region supports {first["areas"]["window"]["fraction"]:.6%} of the declared price square at lag 8 and {second["areas"]["window"]["fraction"]:.6%} at lag 16. Both accept the origin of the price plane (lambda4,lambda8)=(0,0): this restricts only the mean, with distances {first["complete"]["origin"]["Q"]:.4f} and {second["complete"]["origin"]["Q"]:.4f}. It is distinct from the all-zero latent triple. The lambda4=0 axis contains only zero. The lambda8=0 axis is all real at lag 8 but only zero at lag 16. Compatible off-axis points approach zero in both cases. Projection of the original 27-dimensional region permits every finite price pair, without establishing all-asset exact pricing.')
    table(['Claim','Actual evidence','Scientific conclusion'],[
        ['Full plane and singular coordinates',f'Critical lambda4 counts: {len(first["critical_lambda4"])}, {len(second["critical_lambda4"])}. Origin Q: {first["complete"]["origin"]["Q"]:.4f}, {second["complete"]["origin"]["Q"]:.4f}.','Complete slices have unbounded tails. Origin isolation on lambda4=0 is not isolation in the plane. The other axis changes with lag. Figures 3 to 5; axes, slices and origin_approach.'],
        ['Geometric area and bandwidth',f'Window fractions {first["areas"]["window"]["fraction"]:.6f}, {second["areas"]["window"]["fraction"]:.6f}; grid counts {first["grid"]["accepted_count"]}, {second["grid"]["accepted_count"]} of 1681.','The mixed-sign quadrants lose their interior area at lag 16. Continuous area differs from a discrete grid share and is not price probability. Figure 6 and areas.'],
        ['Projection and source scope',f'Cutoffs {first["cutoff"]:.6f} versus {cases[8]["projected"]["cutoff"]:.6f}; zero-vector Q {first["complete"]["zero_vector_Q"]:.6f}, {second["complete"]["zero_vector_Q"]:.6f}.','The original radius must be inherited. One spread and the original OLS estimand cannot certify all-asset exact pricing or finite-sample HAC validity. Figures 2 and 7.']])
    doc.add_paragraph('Displayed empirical prices use percentage points per beta unless called decimal. Mathematical controls use their own stated units. Numeric paths refer to results.cases by lag and recalibrated/projected; source arrays and covariance are in diagnostics.cases and baseline. Original workbook SHA256: '+r['provenance']['workbook_sha256'],'Caption')
    for number,(name,caption) in enumerate(zip(FIGURES,CAPTIONS),1):
        doc.add_page_break();doc.add_heading(str(number)+'  '+name.replace('_',' ').capitalize(),level=1)
        doc.add_paragraph().add_run().add_picture(str(out/'figures'/(name+'.png')),width=Inches(6.85))
        doc.add_paragraph(f'Figure {number}. '+caption,'Caption')
        if name=='source_and_spread':
            z=diags[8]['center']
            doc.add_paragraph(f'The observed triple in decimal source units is ({z[0]:.12f}, {z[1]:.12f}, {z[2]:.12f}). The factor is capital-share growth over exactly the same return window. Portfolio monthly percentages and labor share are divided by 100; RF follows the explicit workbook gross-return formula in decimal units. No most-significant spread was selected after estimation.')
            doc.add_paragraph('The original working paper, physical PDF page 16 equation 7 and page 19 equation 10, uses long-horizon exposures to explain one-quarter mean returns with a free zero-beta intercept. Its unrestricted OLS projection permits pricing errors. Exact pricing of this fixed spread at two prices is an additional model restriction, and cross-portfolio exact pricing is stronger still.')
        elif name=='joint_uncertainty':
            doc.add_paragraph('Both generated-exposure scores are inserted at their actual window endpoints with T/n normalization before HAC is calculated. Stacking their shortened samples would change calendar lags. The direct three-moment HAC agrees with the projection from the full 27-coordinate contrast covariance, retaining all mean/exposure and cross-horizon products.')
            doc.add_paragraph('The projected ellipsoid inherits the original 27-dimensional squared radius. Resetting its cutoff to three degrees of freedom changes the confidence object rather than merely changing coordinates. Both zero-vector distances lie outside the fresh three-dimensional region but inside the projected region. Since the zero triple satisfies every finite pricing pair, this establishes the all-plane projected conclusion.')
        elif name=='price_plane':
            doc.add_paragraph('The complete mathematical description applies over the entire finite real plane; the colored square is a view. Existence under both pricing equations is checked against one common latent triple. At a nonorigin price pair the compatible latent triples form a one-dimensional line defined by two independent moment restrictions. At the price-pair origin only the mean must be zero; both exposures remain free. This rank-one event differs from setting all three latent moments to zero. The zero value of an algebraic display expression cannot decide origin membership.')
            doc.add_paragraph('Positive polynomial rescaling and consistent coordinate-unit changes do not change this set. The projected all-plane result concerns only this spread. Other original portfolio moments may fail their own simultaneous exact-pricing restrictions, so it does not overturn the stronger all-asset question.')
        elif name=='reciprocal_geometry':
            table(['Lag','Origin Q','Nonzero lambda4=0 Q','Nonzero lambda8=0 Q'],[[lag,
                f'{cases[lag]["recalibrated"]["complete"]["origin"]["Q"]:.6f}',
                f'{cases[lag]["recalibrated"]["axes"]["lambda4_zero"]["Q_nonorigin"]:.6f}',
                f'{cases[lag]["recalibrated"]["axes"]["lambda8_zero"]["Q_nonorigin"]:.6f}'] for lag in (8,16)])
            doc.add_paragraph('At lambda4=0 both bandwidths give {0}. At lambda8=0 the whole axis is compatible at lag 8, since its distance 7.64715 is below 7.81473; at lag 16 its distance 8.70805 exceeds the cutoff and leaves only zero. These are statements within one-dimensional slices. A strictly interior mean-zero witness with nonzero exposures supports a continuous off-axis approach, verified by the submitted points. The origin is not isolated in the plane. Reciprocal plots alone omit these original-coordinate questions.')
        elif name=='complete_slices':
            table(['Lag','All critical lambda4 in pp per beta4'],[[lag,', '.join(f'{100*x:.7g}' for x in cases[lag]['recalibrated']['critical_lambda4'])] for lag in (8,16)])
            doc.add_paragraph('For example, the lambda4=-10 pp slice has two unbounded lambda8 tails at both bandwidths; the lambda4=-1 pp slice is bounded at lag 8 and empty at lag 16. The additional lag-16 critical values create a genuine empty slice range. These transitions occur across the full real line, including values outside the square. Component endpoints and cells are supplied in slices, not inferred from raster pixels.')
        elif name=='area_decomposition':
            rows=[]
            for lag in (8,16):
                for q in _records(cases[lag]['recalibrated']['areas']['quadrants']):rows.append([lag,q['quadrant'],f'{1e4*q["area"]:.6f}',f'{q["fraction"]:.8f}'])
            table(['Lag','Quadrant','Area in pp squared','Fraction of own quadrant'],rows)
            doc.add_paragraph('Every quadrant denominator is 4 squared percentage-point price units; the full square denominator is 16. Mixed-sign interior area is positive at lag 8 and zero at lag 16, while positive-positive compatibility remains substantial. Complete-slice integration yields the area and a numerical quadrature error estimate; neither the finite display resolution nor the 41 by 41 point count certifies it. These geometric fractions assign no probability mass to the unknown prices.')
        else:
            table(['Known control','Origin accepted','Complete slice at x=2','Box fraction'],[[c['id'],
                str(c['complete']['origin']['accepted']),_control_set(next(s['components'] for s in _records(c['slices']) if s['lambda4']==2)),
                f'{c["area"]["fraction"]:.8f}'] for c in _records(d['gaussian_controls'])])
            doc.add_paragraph('G1 to G3 are known mathematical Gaussian cases supplied independently of the workbook. Their covariance is I3, cutoff is 1 and mathematical price scale is 1. Their prices are not empirical percentage-point displays. They are not observations or a synthetic empirical calibration sample. The polynomial, origin, fixed-slice and box-area outputs validate the general rule, including excluded origins where an algebraic expression vanishes.')
            doc.add_paragraph('For a known-covariance Gaussian center, a fresh three-moment ellipsoid has probability .95. The true-price compatibility distance has the appropriate restriction rank, which differs at the origin. Inheriting the larger 27-dimensional cutoff increases projected spread coverage and compatibility probabilities. This is distinct from the .95 inclusion probability of the original joint 27-dimensional region.')
            doc.add_paragraph('The reappraisal, physical PDF pages 5 to 7 and Appendix A pages 12 to 14, distinguishes common-loading rank and dependence from conventional risk-price inference. Its discussion does not establish a new finite-sample theorem for this price plane with estimated overlapping HAC. The observed bandwidth changes are sensitivity of a plug-in calculation; the original OLS fit, one spread and the all-asset exact restriction must remain separate when citing the evidence.')
    doc.save(out/'report.docx')
    return dict(document_python=sys.version.split()[0],**{'python-docx':importlib.metadata.version('python-docx')})


def render(r,d,out):
    from .capital_ratio_plane_analysis import write
    out=Path(out).resolve();directory=out/'figures';directory.mkdir(parents=True,exist_ok=True)
    write(r,d,out);_plots(r,d,directory)
    python=os.environ.get('SSLE_RATIO_DOCUMENT_PYTHON',sys.executable)
    result=subprocess.run([python,str(Path(__file__).resolve()),str(out),'--document'],capture_output=True,text=True,encoding='utf8')
    if result.returncode:raise RuntimeError('Word authoring failed:\n'+result.stderr)
    versions=dict(python=sys.version.split()[0],**{name:importlib.metadata.version(name) for name in ('numpy','scipy','matplotlib','openpyxl')})
    versions.update(json.loads(result.stdout))
    run=dict(command=['python','analysis.py','MATERIAL_DIRECTORY','OUTPUT_DIRECTORY'],versions=versions,
        source_sha256=r['provenance']['source_sha256'],used_sources=r['provenance']['used_sources'],
        artifact_sha256={p.relative_to(out).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.rglob('*')) if p.is_file() and p.name!='run.json'},
        scope='Actual fixed-spread original data; local computation, no model evaluation or finite-sample HAC guarantee')
    (out/'run.json').write_text(json.dumps(run,ensure_ascii=False,indent=2),encoding='utf8');return run


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[2]=='--document':
        out=Path(sys.argv[1]);r=json.loads((out/'results.json').read_text(encoding='utf8'));d=json.loads((out/'diagnostics.json').read_text(encoding='utf8'))
        print(json.dumps(_document(r,d,out)))
    else:raise SystemExit('OUTPUT_DIRECTORY --document')
