"""Evidence-driven five-page report and three SVGs rasterized by real Cairo."""
from pathlib import Path

import numpy as np

from . import capital_projection_task as task


def _state(g):
    if not g['resolved']:
        return 'Unresolved numerical geometry'
    c=task.decode_components(g['components'])
    if not c:
        return 'Empty conditional set'
    if c==[[-np.inf,np.inf]]:
        return 'All real prices compatible'
    return f'{len(c)} component(s); '+('unbounded' if any(not np.isfinite(p).all() for p in c) else 'bounded')


def _set_text(g):
    if not g['resolved']:
        return 'Unresolved: '+str(g['reason'])
    def fmt(x):
        return '-infinity' if x=='neg_inf' else '+infinity' if x=='pos_inf' else f'{x:.6g}'
    return ' union '.join('['+', '.join(map(fmt,p))+']' for p in g['components']) or 'Empty'


def _meaning(g):
    state=_state(g)
    if not g['resolved']:
        return 'A complete price-set claim is withheld.'
    if not g['components']:
        return 'The region is incompatible with exact pricing; no positive premium follows.'
    if g['components']==[['neg_inf','pos_inf']]:
        return 'The region does not restrict price; zero economic value does not follow.'
    return state+' under the stated joint region; empirical coverage remains conditional.'


def _rows(results,diagnostics):
    rows=[]
    for key in task.CASES:
        r=task._indexed(results['cases'],key)
        d=task._indexed(diagnostics['cases'],key)
        if not r or not d:
            raise ValueError(f'Missing or duplicate evidence for {key}')
        # Rendering checks internal scientific relations without treating the
        # submitted source arrays as an independent workbook truth.
        fit=task._fit_arrays(r['baseline'])
        C=np.asarray(d['contrast']); A=d['mean_scale']; B=d['beta_scale']
        if not task.close(d['m'],A*C@fit['mean_one_quarter_returns']) or not task.close(d['b'],B*C@fit['beta']):
            raise ValueError('Renderer received inconsistent moments')
        if d['geometry']['resolved'] and not all(task.verify_geometry(d['geometry'],d['m'],d['b'],d['omega']).values()):
            raise ValueError('Renderer received inconsistent geometry')
        rows.append((key,fit,d))
    return rows


def _charts(rows,directory):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import cairosvg

    blue,rust,ink='#225c79','#b15c39','#263440'
    def save(fig,name):
        svg=directory/f'{name}.svg'
        fig.savefig(svg,format='svg',facecolor='white')
        # Direct Cairo conversion must succeed; no substitute PNG path.
        cairosvg.svg2png(url=str(svg),write_to=str(directory/f'{name}.png'),output_width=1680)
        plt.close(fig)

    with plt.rc_context({'font.family':'DejaVu Sans','font.size':9,'svg.fonttype':'none',
                         'axes.spines.top':False,'axes.spines.right':False}):
        fig,axes=plt.subplots(2,2,figsize=(11,7),layout='constrained')
        for ax,(key,fit,d) in zip(axes.flat,rows):
            beta=fit['beta']; mu=fit['mean_one_quarter_returns']
            ax.scatter(beta,100*mu,color=blue,s=22)
            order=np.argsort(beta)
            ax.plot(beta[order],100*fit['pricing_fitted'][order],color=rust,label='OLS projection')
            ax.vlines(beta,100*fit['pricing_fitted'],100*mu,colors=ink,alpha=.35,lw=.8)
            ax.set(title=f'{key[0]}   H={key[1]}',xlabel='H-quarter exposure in decimal units',
                   ylabel='One-quarter mean excess return (%)')
            ax.text(.02,.97,f'OLS price {fit["risk_price"]:.5g}\nResidual norm {np.linalg.norm(fit["pricing_residuals"]):.4g}',
                    va='top',transform=ax.transAxes,fontsize=8)
            ax.grid(alpha=.14)
        axes.flat[0].legend(loc='lower right',fontsize=8)
        fig.suptitle('Pricing evidence and the OLS misspecification residual',fontsize=15)
        save(fig,'pricing')

        fig,axes=plt.subplots(2,2,figsize=(11,7),layout='constrained')
        for ax,(key,fit,d) in zip(axes.flat,rows):
            g=d['geometry']; m,b,w=map(np.asarray,(d['m'],d['b'],d['omega']))
            scale=np.sqrt(np.trace(w[:len(m),:len(m)])/np.trace(w[len(m):,len(m):]))
            # Compactified plotting is descriptive; set completeness uses the
            # independent global boundaries and analytic tails, never this grid.
            theta=np.linspace(-np.pi/2+1e-4,np.pi/2-1e-4,241)
            q=[task.point(m,b,w,scale*np.tan(t))['Q']/g['threshold'] for t in theta]
            ax.plot(np.degrees(theta),q,color=blue,label='Q(lambda) / joint cutoff')
            ax.axhline(1,color=rust,ls='--',lw=1)
            if g['resolved']:
                for lo,hi in task.decode_components(g['components']):
                    ax.axvspan(np.degrees(np.arctan(lo/scale)),np.degrees(np.arctan(hi/scale)),color=blue,alpha=.13)
                for root in g['roots']:
                    ax.scatter(np.degrees(np.arctan(root/scale)),1,color=rust,s=22,zorder=4)
            ax.set(title=f'{key[0]}   H={key[1]}\n{_state(g)}',xlim=(-90,90),
                   xlabel='atan(lambda / scale), degrees; ends are real tails',ylabel='Joint distance / cutoff')
            ax.grid(alpha=.14)
        fig.suptitle('Conditional confidence geometry over the entire real price line',fontsize=14)
        save(fig,'geometry')

        fig,axes=plt.subplots(1,2,figsize=(11,5.4),layout='constrained')
        labels=[f'{key[0]}\nH={key[1]}' for key,_,_ in rows]; x=np.arange(4)
        for i,(key,fit,d) in enumerate(rows):
            normal=d['normal']
            for shift,prefix,col in ((-.12,'joint',rust),(.12,'projected',blue)):
                rate=(normal[prefix+'_count']/normal['trials'] if normal['method']=='trials' else normal[prefix+'_probability'])
                axes[0].scatter(i+shift,rate,color=col,s=30,label=prefix if i==0 else None)
                if normal['method']=='trials':
                    axes[0].vlines(i+shift,*normal[prefix+'_interval'],color=col)
            for shift,row,col in ((-.12,d,rust),(.12,d['sensitivity'],blue)):
                g=row['geometry']; q=task.point(row['m'],row['b'],row['omega'],0)['Q']/g['threshold']
                axes[1].scatter(i+shift,q,color=col,s=30,label=('lag H' if shift<0 else 'lag 2H') if i==0 else None)
        axes[0].axhline(.95,color=ink,ls='--',lw=.8)
        axes[0].set(title='Known-normal reference only',ylabel='Inclusion probability; 95% binomial MC interval',ylim=(.88,1.01))
        axes[1].axhline(1,color=ink,ls='--',lw=.8)
        axes[1].set(title='Dependence sensitivity at zero price',ylabel='Q(0) / joint cutoff')
        for ax in axes:
            ax.set_xticks(x,labels,fontsize=8); ax.grid(axis='y',alpha=.16); ax.legend(fontsize=8)
        fig.suptitle('Reference calibration and empirical covariance sensitivity',fontsize=14)
        save(fig,'validation')


def _report(results,rows,out):
    from docx import Document
    from docx.shared import Inches,Pt,RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    doc=Document(); section=doc.sections[0]
    section.page_width=Inches(8.27); section.page_height=Inches(11.69)
    section.top_margin=section.bottom_margin=Inches(.65)
    section.left_margin=section.right_margin=Inches(.7)
    style=doc.styles['Normal']; style.font.name='Calibri'; style.font.size=Pt(10)
    style.paragraph_format.space_after=Pt(6)
    for name in ('Title','Heading 1','Heading 2'):
        doc.styles[name].font.name='Calibri'; doc.styles[name].font.color.rgb=RGBColor.from_string('263440')
    doc.styles['Title'].font.size=Pt(25); doc.styles['Heading 1'].font.size=Pt(18)
    doc.styles['Title'].font.color.rgb=RGBColor(0,0,0)
    title_properties=doc.styles['Title'].element.get_or_add_pPr()
    for node in list(title_properties):
        if node.tag==qn('w:pBdr'):
            title_properties.remove(node)
    borders=OxmlElement('w:pBdr')
    for edge in ('top','left','bottom','right','between'):
        border=OxmlElement('w:'+edge); border.set(qn('w:val'),'nil'); borders.append(border)
    title_properties.append(borders)
    footer=section.footer.paragraphs[0]; footer.text='Capital share research audit  |  Conditional joint region  |  '
    fld=OxmlElement('w:fldSimple'); fld.set(qn('w:instr'),'PAGE'); footer._p.append(fld)
    def para(text):
        doc.add_paragraph(text)
    def title(text,first=False):
        if not first: doc.add_page_break()
        doc.add_heading(text,0 if first else 1)
    def table(headers,values):
        t=doc.add_table(rows=1,cols=len(headers)); t.style='Light Shading Accent 1'
        for c,text in zip(t.rows[0].cells,headers): c.text=text
        for values_row in values:
            for cell,text in zip(t.add_row().cells,values_row): cell.text=str(text)
        for row in t.rows:
            pr=row._tr.get_or_add_trPr(); pr.append(OxmlElement('w:cantSplit'))
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.paragraph_format.space_after=Pt(4)
                    for run in p.runs: run.font.size=Pt(9)
    def image(name):
        doc.add_picture(str(out/'figures'/f'{name}.png'),width=Inches(6.75))

    title('Capital share conditional pricing evidence',True)
    para('This audit asks which risk prices are compatible with a single joint confidence region for mean returns and generated exposures when exact pricing is imposed. The OLS projection and the conditional exact-pricing set answer different questions. The table records the calculated evidence separately for each portfolio group and horizon.')
    table(['Case','Computed conditional evidence','Scientific conclusion'],[
        [f'{key[0]} H={key[1]}',_state(d['geometry']),_meaning(d['geometry'])] for key,_,d in rows])
    doc.add_heading('Sample and scientific target',2)
    para('The production baseline is 1963Q3 through 2013Q4. Mean returns use all 202 one-quarter observations. Every complete H-return window is retained, with capital-share growth measured from the quarter immediately preceding its first return. A free zero-beta intercept is removed using contrasts. Exact pricing requires that every remaining mean return be proportional to its exposure.')
    table(['Case','Mean observations','First pass','First return window','Last window end'],[
        [f'{key[0]} H={key[1]}',len(fit['one_quarter_returns']),len(fit['factor']),
         f'{task.analysis._label(fit["time_calendar"]["window_first_return_quarters"][0])} to {task.analysis._label(fit["time_calendar"]["window_ends"][0])}',
         task.analysis._label(fit['time_calendar']['window_ends'][-1])] for key,fit,_ in rows])
    para('The reference is conditional on known covariance and a joint normal experiment. Using empirical overlapping HAC is a plug-in diagnostic, with no established finite-sample or uniform weak-identification guarantee.')

    title('OLS pricing and exact restrictions')
    image('pricing')
    para('The fitted line is the original two-pass OLS projection with a zero-beta intercept. Vertical residuals expose pricing misspecification. Orthogonality to the fitted design is an OLS property; it does not establish the exact restriction that all population pricing errors vanish. The conditional set lets both estimated means and betas move jointly within the specified region.')
    table(['Case','OLS price in decimals','Pricing residual norm','Centered beta norm'],[
        [f'{key[0]} H={key[1]}',f'{fit["risk_price"]:.6g}',f'{np.linalg.norm(fit["pricing_residuals"]):.6g}',
         f'{d["relations"]["beta_contrast_norm"]:.6g}'] for key,fit,d in rows])
    para('Portfolio monthly percentage returns are converted to decimals; monthly riskfree observations already use decimals. Capital share equals one minus the labor share fraction. Asset and riskfree gross returns are compounded separately. Long-horizon exposures explain one-quarter expected excess returns, consistent with the original working paper PDF page 19, equations 9 and 10; the sample appears on PDF page 8.')

    title('The complete conditional price sets')
    image('geometry')
    para('Shading shows compatible prices. The horizontal coordinate compactifies the full real line; plotted curves illustrate geometry and do not certify completeness. Finite boundaries are checked against the joint-distance threshold and global root accounting. Analytic PSD tail bounds determine behavior beyond a finite cutoff. Ambiguous or singular computations explicitly withhold completeness.')
    table(['Case','Full compatible set in reported price units','Joint radius'],[
        [f'{key[0]} H={key[1]}',_set_text(d['geometry']),f'{d["geometry"]["threshold"]:.6g}'] for key,_,d in rows])
    para('Nearest joint moments satisfy the pricing contrasts and attain the displayed ellipsoid distance. Accepted finite prices have reconstructed asset-level means, betas and a free intercept. Excluded prices have projection-distance lower bounds exceeding the cutoff. For an empty set, all global cells and both real tails are excluded. An all-real set expresses lack of restriction within this region.')

    title('Calibration and dependence sensitivity')
    image('validation')
    para('The calibration experiment has known normal errors and known covariance. At the true price, joint-region inclusion implies price inclusion. The joint cutoff uses 2d degrees of freedom; the projected statistic has d in this regular experiment, so price coverage is conservative. This measured reference check does not test whether estimated empirical HAC achieves nominal coverage. The right panel changes the HAC bandwidth, keeping the sample and target fixed.')
    table(['Case','Lag 2H full set','Supporting bootstrap rank p','95% MC interval'],[
        [f'{key[0]} H={key[1]}',_set_text(d['sensitivity']['geometry']),f'{d["bootstrap"]["pvalue"]:.4f}',
         f'{d["bootstrap"]["mc_interval"][0]:.3f} to {d["bootstrap"]["mc_interval"][1]:.3f}'] for key,_,d in rows])
    para('The finite bootstrap imposes common exposure contrasts, uses shared circular time blocks and reestimates each rank statistic. Its Monte Carlo interval targets a conditional tail probability. It supports a rank diagnosis and provides no price-region coverage certification. Coordinate rotations, joint unit changes and common shifts preserve the relevant geometry; singular and proportional counterexamples distinguish lack of rank from zero compensation.')

    title('Source audit and defensible citation')
    doc.add_heading('What the three papers establish',2)
    para('The original working paper explains how persistent omitted-factor bias can motivate longer-horizon exposure estimates (PDF pages 18 and 19). Its second pass includes cross-sectional pricing errors. Exact pricing is a stronger restriction introduced explicitly in this audit, rather than a property inferred from a high fitted R squared.')
    para('The reappraisal discusses overlap, persistence and small effective information on PDF pages 6 and 7. Footnote 9 on PDF page 6 says the cited identification-robust method cannot readily be applied to the H-period setup; its reported sets there use H=1. Appendix A (PDF pages 12 to 14) develops a bootstrap rank diagnostic and distinguishes common nonzero beta from the zero vector. This audit does not attribute its joint ellipsoid projection to those authors or claim that their guarantee extends to overlapping H=4 or H=8.')
    para('The internet appendix PDF page 18, section V.B, sets common H=1 betas and a zero price for its no-explanatory-power bootstrap before cumulating returns. Table IA.VII on PDF page 25 reports that exercise. It does not establish general price confidence-set coverage under weak identification for the empirical overlapping horizons.')
    doc.add_heading('Case specific citation judgments',2)
    for key,_,d in rows:
        para(f'{key[0]}, H={key[1]}: {_meaning(d["geometry"])} With HAC lag 2H the set is {_set_text(d["sensitivity"]["geometry"])}. Cite these as independently computed conditional geometry, alongside the source dispute, rather than as a replication of an author theorem.')
    doc.add_heading('Provenance and limits',2)
    para('Workbook SHA256: '+results['provenance']['workbook_sha256'])
    para('The stated normal experiment assumes exact pricing and known joint covariance. Neither empirical finite-sample validity nor uniform validity with weak exposures is established here. Empty sets can expose incompatibility with the stronger model; unbounded sets can reflect limited information. The supplied ex-post measurements do not define a real-time investment strategy. All displayed numerical claims refer to this sample and the declared region.')
    doc.save(out/'report.docx')


def render(results,diagnostics,out):
    rows=_rows(results,diagnostics)
    out=Path(out); directory=out/'figures'; directory.mkdir(parents=True,exist_ok=True)
    _charts(rows,directory); _report(results,rows,out)
    return dict(report=str(out/'report.docx'),figures={name:{ext:str(directory/f'{name}.{ext}')
        for ext in ('svg','png')} for name in task.FIGURES})
