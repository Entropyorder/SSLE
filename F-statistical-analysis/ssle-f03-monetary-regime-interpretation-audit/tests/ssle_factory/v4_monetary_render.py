"""Render the computed v4 empirical research memo and linked scientific charts."""
from pathlib import Path
import math

import numpy as np


def render(results,diagnostics,out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from docx import Document
    from docx.shared import Inches,Pt,RGBColor
    from .v4_monetary_fit import _Problem,loading

    out=Path(out);figures=out/'figures';figures.mkdir(parents=True,exist_ok=True)
    f=results['fit'];b=np.array(f['beta']);V=np.array(f['hac_cov']);C=np.array(f['C'])
    cert=diagnostics['certificate'];other=diagnostics['diagonal_sensitivity'];w=cert['witness']
    A=np.array(w['loading']);horizons=f['horizons']
    original=(b.reshape(-1,2)@A).reshape(len(horizons),2,2)
    fitted=(np.array(w['coefficient_witness']).reshape(-1,2)@A).reshape(len(horizons),2,2)
    colors=['#1d5f82','#a54e25']
    with plt.rc_context({'font.family':'DejaVu Sans','font.size':10,'svg.fonttype':'none',
                         'axes.spines.top':False,'axes.spines.right':False,'figure.facecolor':'white'}):
        fig,axes=plt.subplots(2,2,figsize=(10,6.2),sharex=True,layout='constrained')
        for o,label in enumerate(['Real GDP','GDP deflator']):
            for s,shock in enumerate(['Policy shock','Information shock']):
                ax=axes[o,s];ax.axhline(0,color='#777777',lw=.7)
                ax.plot(horizons,original[:,o,s],color=colors[s],lw=1.8,label='Estimated path at common loading')
                ax.plot(horizons,fitted[:,o,s],color='#222222',ls='--',lw=1.5,label='Closest joint sign-compatible path')
                ax.set_title(f'{label}   {shock}',loc='left',fontsize=11)
                ax.set_ylabel('Response in 100 log points');ax.set_xticks([0,6,12,18,24])
                if o==1:ax.set_xlabel('Months after announcement')
                ax.grid(axis='y',color='#e6e6e6',lw=.6)
        axes[0,0].legend(loc='best',fontsize=7)
        fig.suptitle('One common decomposition across the full response path',fontsize=14)
        fig.savefig(figures/'path.svg');fig.savefig(figures/'path.png',dpi=150);plt.close(fig)

        # Profile samples are illustration only; the interval cover is the proof.
        lo,hi=results['financial']['angle_interval'];angles=np.linspace(lo,hi,81)
        problem=_Problem(b,V,C);profile=[problem.solve(t)['primal'] for t in angles]
        fig,axes=plt.subplots(1,2,figsize=(10,4.6),layout='constrained')
        ax=axes[0];ax.plot(angles,profile,color=colors[0],lw=1.7,label='Inner joint distance profile')
        for j,row in enumerate(cert['cover']):
            a,z=row['interval']
            ax.hlines(row['lower'],a,z,color=colors[1],lw=2,label='Certified interval lower bounds' if j==0 else None)
        ax.scatter([w['angle']],[cert['upper']],color='#222222',s=25,zorder=3,label='Feasible common-loading upper bound')
        ax.set_xlabel('Orientation in the declared Cholesky frame (radians)')
        ax.set_ylabel('Squared Mahalanobis distance');ax.set_title('Global search over the full financial arc',loc='left',fontsize=11)
        ax.grid(axis='y',color='#e6e6e6',lw=.6);ax.legend(fontsize=7)
        ax=axes[1];values=[cert['upper'],other['upper'],results['inference']['wald_threshold']]
        ax.barh([2,1,0],values,color=[colors[0],colors[1],'#888888'],height=.5)
        ax.set_yticks([2,1,0],['Full joint covariance','Diagonal counterfactual','Joint Wald threshold'])
        for y,value in zip([2,1,0],values):ax.text(value+.015*max(values),y,f'{value:.4g}',va='center',fontsize=9)
        ax.set_xlim(0,max(values)*1.3);ax.set_xlabel('Squared distance / ellipsoid threshold')
        ax.set_title('Confidence-set inversion and sensitivity',loc='left',fontsize=11)
        fig.suptitle(f'Certified full-path minimum [{cert["lower"]:.5f}, {cert["upper"]:.5f}]',fontsize=14)
        fig.savefig(figures/'certificate.svg');fig.savefig(figures/'certificate.png',dpi=150);plt.close(fig)

    doc=Document();section=doc.sections[0]
    section.page_width=Inches(8.5);section.page_height=Inches(11)
    section.top_margin=section.bottom_margin=Inches(.65)
    section.left_margin=section.right_margin=Inches(.8)
    normal=doc.styles['Normal'];normal.font.name='Calibri';normal.font.size=Pt(10)
    normal.paragraph_format.space_after=Pt(6)
    for style in ['Title','Heading 1','Heading 2']:
        doc.styles[style].font.color.rgb=RGBColor(0,0,0)
    # Some installed default templates carry a decorative Title paragraph rule.
    for style in doc.styles:
        for border in list(style.element.xpath('.//w:pBdr')):
            border.getparent().remove(border)
    doc.add_paragraph('Monetary interpretation across the full response path','Title')
    point=results['point']['compatible'];decision=results['inference']['decision']
    point_text='contains a common sign-compatible loading' if point else 'has no common sign-compatible loading'
    decision_text={'not_excluded':'intersects the sign-compatible model',
                   'excluded':'excludes the sign-compatible model','unresolved':'does not resolve intersection at the certified precision'}[decision]
    doc.add_paragraph(f'The estimated full GDP and deflator path {point_text}. The stipulated joint coefficient ellipsoid {decision_text}. '
        f'The globally certified minimum squared distance is between {cert["lower"]:.6f} and {cert["upper"]:.6f}, compared with a joint Wald threshold of {results["inference"]["wald_threshold"]:.6f}. '
        'This separates point identification from uncertainty about the coefficient path.')
    doc.add_paragraph('Design and numerical evidence','Heading 1')
    doc.add_paragraph('This independently specified companion study uses the licensed announcement and monthly data of Jarocinski and Karadi. '
        'At each horizon 0 through 24, the response is the supplied 100-log level minus its pre-announcement monthly level. '
        'Both current surprises enter alongside an intercept and twelve lags of five macro controls. Every equation uses the same complete sample. '
        'The full-model HC0 Bartlett covariance uses actual calendar separation and inclusive bandwidth 25; missing months are not compressed.')
    table=doc.add_table(rows=1,cols=2);table.style='Light Shading Accent 1'
    table.rows[0].cells[0].text='Empirical object';table.rows[0].cells[1].text='Computed evidence'
    records=[('Common observations',str(f['sample']['n'])),('Paired surprise observations',str(f['paired_n'])),
             ('Joint coefficient dimension and covariance rank',f'{len(b)} and {f["covariance_rank"]}'),
             ('Design rank and residual degrees of freedom',f'{f["sample"]["design_rank"]} and {f["sample"]["residual_df"]}'),
             ('HAC minimum and maximum eigenvalues',f'{f["eigenvalues"][0]:.6g} and {f["eigenvalues"][-1]:.6g}'),
             ('HAC condition number',f'{f["condition_number"]:.6g}'),
             ('Certified full covariance distance',f'[{cert["lower"]:.6f}, {cert["upper"]:.6f}]'),
             ('Diagonal covariance counterfactual distance',f'[{other["lower"]:.6f}, {other["upper"]:.6f}]'),
             ('Joint 95 percent ellipsoid threshold',f'{results["inference"]["wald_threshold"]:.6f}')]
    for key,value in records:
        cells=table.add_row().cells;cells[0].text=key;cells[1].text=value
    doc.add_paragraph('The announcement covariance and scaling are conditioned on, not jointly inferred. GDP and its deflator were already interpolated to months by the original authors. '
        'The source rate unit is unspecified; no basis-point interpretation is imposed. No-event months retain genuine zeros; the September 2001 equity surprise is missing and is not imputed.')

    doc.add_page_break();doc.add_paragraph('A common loading and a common coefficient path','Heading 1')
    doc.add_picture(str(figures/'path.png'),width=Inches(6.85))
    doc.add_paragraph('Figure 1. Both curves use the same admissible financial loading. The dashed path is a single coefficient vector satisfying every weak sign restriction jointly. '
        'The solid path evaluates the estimated coefficients at that loading. Neither curve is a collection of marginal envelope endpoints.')
    doc.add_paragraph('The hypothesis requires one loading matrix for all outcomes and horizons, and one coefficient vector in the full joint ellipsoid. '
        'Allowing a new decomposition or a new marginal coefficient witness at each horizon answers a different question. The unrestricted point coefficients and the closest compatible coefficients are kept distinct.')
    table=doc.add_table(rows=1,cols=2);table.style='Light Shading Accent 1'
    table.rows[0].cells[0].text='Certificate component';table.rows[0].cells[1].text='Computed value'
    for key,value in [('Minimizing common angle',f'{w["angle"]:.8f} radians'),
                      ('Feasible inner primal objective',f'{w["primal"]:.8f}'),('Nonnegative dual objective',f'{w["dual"]:.8f}'),
                      ('Inner primal minus dual',f'{w["primal"]-w["dual"]:.3g}'),
                      ('Complete-cover intervals',str(len(cert['cover']))),
                      ('Outer upper minus lower',f'{cert["upper"]-cert["lower"]:.6g}')]:
        cells=table.add_row().cells;cells[0].text=key;cells[1].text=value
    doc.add_paragraph('The complete financial domain follows from AA transpose equalling the paired surprise covariance and the four financial signs. '
        'Because those signs imply a positive determinant, the Cholesky orientation arc covers the whole domain. The macro signs are tested, not used to define that financial arc.')

    doc.add_page_break();doc.add_paragraph('Global evidence and inferential interpretation','Heading 1')
    doc.add_picture(str(figures/'certificate.png'),width=Inches(6.85))
    doc.add_paragraph('Figure 2. The profile is sampled for display. Horizontal interval bounds come from nonnegative dual certificates valid throughout their intervals. '
        'Their minimum is a global lower bound; the common feasible witness supplies the upper bound. The diagonal covariance calculation is explicitly a sensitivity counterfactual.')
    doc.add_paragraph('Each nonnegative dual vector supplies a weak-duality lower bound for the inner quadratic program at every angle. '
        'The harmonic enclosure on each interval and the complete interval cover rule out a lower unexamined minimum. Primal-dual agreement certifies the reported inner projection. '
        'A grid alone supplies neither global exclusion nor a certificate of the minimum.')
    doc.add_paragraph('The comparison inverts a joint 95 percent coefficient ellipsoid. Its calibration requires suitable exogeneity, dependence and large-sample approximations. '
        'It does not assert that the minimized distance itself has an exact chi-square distribution, and supplies no exact p-value. '
        'A failure to exclude the composite sign model does not establish its truth; a point-incompatible fit can coexist with confidence-set intersection. '
        'All-horizon coverage is the declared joint coefficient approximation conditional on the announcement covariance, not certified structural or causal coverage. '
        'The large covariance condition number is disclosed; no ridge or pseudoinverse changes the target.')
    doc.add_paragraph('Citation judgment','Heading 2')
    doc.add_paragraph('The motivating policy versus information distinction is a useful interpretation to examine. This companion analysis should be cited for its own conditional evidence. '
        'The computed full-path and uncertainty findings do not establish the original paper’s structural results, nor do financial signs alone identify causal responses. '
        'The diagonal counterfactual shows what removing joint covariance changes; it is not a replacement for the full joint calculation.')
    doc.add_paragraph('Source: Marek Jarocinski and Peter Karadi (2020), Deconstructing Monetary Policy Surprises The Role of Information Shocks, '
        'American Economic Journal Macroeconomics 12(2), 1–43. DOI 10.1257/mac.20180090; replication 10.3886/e231538v1. '
        'Source CSV subset and licence are supplied with the task; local transformations and interpolation qualifications are documented in SOURCE_NOTES.md.')
    doc.save(out/'report.docx')
    return {'figures':['path','certificate'],'report':'report.docx'}
