"""Four-page research memo with editable vector figures and exact SVG rasters."""
from pathlib import Path
import numpy as np


def render(r, d, out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import cairosvg
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from .monetary_regime_analysis import verify_witness, SELECTED

    out = Path(out); figures = out/'figures'; figures.mkdir(parents=True, exist_ok=True)
    f = r['financial']; p = r['profile']; ws = d['labeled_witnesses']
    colors = ['#215e7a', '#ad532c', '#5f7062']
    def save(fig, name):
        fig.savefig(figures/(name+'.svg'))
        cairosvg.svg2png(url=str(figures/(name+'.svg')), write_to=str(figures/(name+'.png')),
                        output_width=1500)
        plt.close(fig)
    with plt.rc_context({'font.family':'DejaVu Sans', 'font.size':10, 'svg.fonttype':'none',
                         'axes.spines.top':False, 'axes.spines.right':False}):
        fig, axes = plt.subplots(1, 2, figsize=(10, 4.3), layout='constrained')
        ts = np.linspace(0, np.pi/2, 601)
        axes[0].plot(ts, p['a']+p['cos4']*np.cos(4*ts)+p['sin4']*np.sin(4*ts), color=colors[0])
        axes[0].axhline(p['minimum'], color=colors[1], ls='--', label=f"Global minimum {p['minimum']:.4g}")
        axes[0].set(xlabel='Orientation in R1 Cholesky frame (radians)', ylabel='Squared offdiagonal objective',
                    title='Exact all-angle sample profile'); axes[0].legend(fontsize=8)
        cs = np.asarray(f['covariances']); scale = np.asarray(f['scale'])
        axes[1].plot([1,2,3], cs[:,0,0]/scale[0]**2, 'o-', color=colors[0], label='Rate variance')
        axes[1].plot([1,2,3], cs[:,1,1]/scale[1]**2, 's-', color=colors[1], label='Stock variance')
        axes[1].plot([1,2,3], cs[:,0,1]/np.prod(scale), '^-', color=colors[2], label='Covariance')
        axes[1].set(xticks=[1,2,3], xticklabels=['R1','R2','R3'], ylabel='Common R1 marginal SD units',
                    title='Centered paired event moments'); axes[1].legend(fontsize=8)
        fig.suptitle('Financial evidence separates point fit from region feasibility', fontsize=13)
        save(fig, 'financial')
        fig, axes = plt.subplots(1,2,figsize=(10,4.3),layout='constrained')
        for o, ax in enumerate(axes):
            ax.axhline(0, color='#777777', lw=.7)
            for i, w in enumerate(ws):
                color = colors[i % len(colors)]
                ax.plot(range(25), np.asarray(w['responses'])[:,o,0], color=color, label=f'Witness {i+1}')
                ax.fill_between(range(25), np.asarray(w['conditional_lower'])[:,o,0],
                                np.asarray(w['conditional_upper'])[:,o,0], color=color, alpha=.09)
            ax.set(title=['Real GDP','GDP deflator'][o], xlabel='Months after announcement',
                   ylabel='Policy response in 100 log points', xticks=SELECTED)
            ax.legend(fontsize=8)
        fig.suptitle('Different feasible financial directions imply different conditional paths', fontsize=13)
        save(fig, 'interpretation')

    doc = Document(); sec = doc.sections[0]
    sec.page_width=Inches(8.5); sec.page_height=Inches(11)
    sec.top_margin=sec.bottom_margin=Inches(.65)
    sec.left_margin=sec.right_margin=Inches(.75)
    normal=doc.styles['Normal']; normal.font.name='Calibri'; normal.font.size=Pt(10)
    normal.paragraph_format.space_after=Pt(7)
    for name in ('Title','Heading 1','Heading 2'):
        doc.styles[name].font.color.rgb=RGBColor(0,0,0)
    for style in doc.styles:
        for border in list(style.element.xpath('.//w:pBdr')): border.getparent().remove(border)
    def para(text): doc.add_paragraph(text)
    def heading(text): doc.add_paragraph(text, 'Heading 1')
    def table(headers, rows):
        t=doc.add_table(rows=1,cols=len(headers)); t.style='Light Shading Accent 1'
        for cell, text in zip(t.rows[0].cells,headers): cell.text=str(text)
        for row in rows:
            for cell,text in zip(t.add_row().cells,row): cell.text=str(text)
    checks=[verify_witness(w,d['region'],f['scale'],True) for w in ws]
    doc.add_paragraph('Reusing monetary shock interpretations across regimes','Title')
    para('Research decision memo based on the original announcement and monthly materials')
    para(f"The three sample covariance matrices do not admit an exact common diagonalization: the exhaustive objective minimum is {p['minimum']:.6g}. "
         f"Nevertheless, the nominal 95 percent joint financial moment region contains common, financially labeled decompositions. The displayed alternatives differ in selected policy responses by up to {d['response_set']['policy_spread']:.4f} in 100 log points. "
         'Retain multiple interpretations when reusing these inputs. A sample eigenbasis alone understates the uncertainty relevant to that choice.')
    heading('Source and estimand audit')
    table(['Regime','Events','Paired','Rate mean','Stock mean'],
          [[f'R{i+1}',f['counts'][i],f['paired_counts'][i],f"{f['means'][i][0]:.5g}",f"{f['means'][i][1]:.5g}"] for i in range(3)])
    para('Events are partitioned at 2001 January 3 and 2008 December 16 by announcement day. These are study choices, not estimated changes in a structural loading. '
         'The 2001 September 17 stock surprise is missing; it is excluded from paired covariances and its monthly stock sum remains missing. Empty announcement months retain zeros. '
         'Separate regime means are removed before estimating covariance; all regimes use the same R1 marginal standard deviations for numerical scaling.')
    para(f"Monthly aggregation matches the supplied series at the declared tolerance: {f['sources']['monthly_aggregation_all_match_1e_6']}. "
         'The GDP and deflator levels are already 100 times logarithms and were interpolated by the original authors. The high-frequency rate unit is unspecified; there is no basis-point conversion.')
    heading('Attribution and evidence scope')
    para('Data: Marek Jarocinski and Peter Karadi, Deconstructing Monetary Policy Surprises The Role of Information Shocks, 2020; replication object 10.3886/e231538v1. '
         'Copyright 2020 American Economic Association. Data attribution follows CC BY 4.0; source code has the Modified BSD license. Local changes are filename and column selection as documented in SOURCE_NOTES.md. '
         'This memo derives its own model diagnostics and does not claim that an unread paper establishes their sampling coverage. The supplied files do not provide non-announcement windows or an independent news classification.')

    doc.add_page_break(); heading('Financial compatibility and direction information')
    doc.add_picture(str(figures/'financial.png'),width=Inches(7))
    para('Figure 1. The curve evaluates the exact harmonic profile; the analytic minimum covers every angle, not only plotted points. '
         'The right panel uses centered event covariances in common units. Failure of exact sample compatibility differs from exclusion of the population common model.')
    para('The model imposes one nonsingular A with positive diagonal regime variances and D1 equal to identity. Two SPD covariance matrices always permit simultaneous diagonalization; '
         'the third supplies a generic extra restriction. A nonzero sample commutator diagnoses incompatibility of those sample points. '
         'A confidence region can still intersect the model because the covariances are uncertain.')
    table(['Quantity','Value'],[
        ('Scaled commutator',f"{d['commutator']['value']:.6g}"),
        ('Regular delta standard error',f"{d['commutator']['standard_error']:.6g}"),
        ('Financial region rank',d['region']['rank']),
        ('Joint financial cutoff',f"{d['region']['cutoff']:.6f}"),
        *[(f'Witness {i+1} distance',f"{c['distance']:.6f}") for i,c in enumerate(checks)]])
    para('All nine moments enter one month-cluster HC0 matrix, including centered event products and cross blocks. Its nominal chi-square calibration requires independent month clusters, '
         'finite fourth moments, sufficient effective clusters, a fixed partition and a suitable CLT. It ignores serial dependence across months. These historical data alone do not establish those assumptions. '
         'The threshold is for the reduced-moment region, not a claimed chi-square law of an optimized structural distance.')

    doc.add_page_break(); heading('Economic labels and conditional macro interpretation')
    doc.add_picture(str(figures/'interpretation.png'),width=Inches(7))
    para('Figure 2. Each policy path uses one displayed financial A for every horizon and both outcomes. Shading projects the full 100-coefficient macro ellipsoid at that fixed A. '
         'It is not joint coverage after financial direction selection. The two paths are examples within the financial region; they are not bounds on the full identified set.')
    table(['Horizon','GDP witness 1','GDP witness 2','Price witness 1','Price witness 2'],[
        [h,*[f"{np.asarray(ws[i]['responses'])[h,o,0]:.4f}" for o in range(2) for i in range(2)]] for h in SELECTED])
    para(f"The projections use {r['macro']['sample']['n']} common complete monthly observations and all horizons 0 through 24. "
         'Current rate and stock surprises enter with an intercept and twelve lags of five macro variables. Responses are future levels minus the prior month level. '
         'Calendar Bartlett HAC uses bandwidth 25 and retains cross-horizon and cross-outcome covariance. The financial loading uses event regimes, not a monthly covariance.')
    para('Policy labels require nonnegative rate and nonpositive stock impact; information labels require both nonnegative. Macro response signs never select a loading. '
         'Zero loading boundaries can admit ambiguous labels. A financial sign convention does not establish information content, external validity, only two economic shocks, or causal exogeneity. '
         'The reported extrema are an inner set over exhibited alternatives. Coordinate endpoints are not necessarily one common feasible response path.')

    doc.add_page_break(); heading('Weak identification and the next research decision')
    counter=d['proportional_case']; delta=np.max(np.abs(np.asarray(counter['responses'][0])-np.asarray(counter['responses'][1])))
    para(f"The separate synthetic algebraic example has C2=2 C1 and C3=4 C1. Two distinct A matrices reproduce exactly the same three covariance matrices yet change a response under the same B by {delta:.4f}. "
         'It is a nonidentification proof, not fabricated event evidence. If both shock variance profiles move proportionally, volatility changes add no direction information. '
         'Near that boundary, nonzero sample eigenvalue gaps do not establish strong identification and a regular commutator Wald approximation can fail.')
    s=d['sensitivity']; alt=s['alternative_profile']
    table(['Sensitivity','Computed evidence'],[
        ('HC0 financial covariance trace',f"{s['hc0_trace']:.6g}"),
        ('Calendar HAC25 financial trace',f"{s['hac25_trace']:.6g}"),
        ('Alternative first boundary paired counts',str(s['alternative_paired_counts'])),
        ('Alternative boundary sample profile minimum',f"{alt['minimum']:.6g}"),
        ('Most influential leave one event date',s['largest_leave_one_profile_change'][1]),
        ('Absolute change in sample global minimum',f"{s['largest_leave_one_profile_change'][0]:.6g}")])
    para('The boundary sensitivity moves the first break to 2007 August 10. Its shorter middle regime changes the information available for distinguishing directions. '
         'The leave-one calculation diagnoses influence on the sample profile only; it is not a deletion rule or a confidence-region exclusion certificate. '
         'The HAC comparison tests dependence sensitivity at the covariance-estimator level and does not claim revised set coverage.')
    heading('What conditional analysis leaves open')
    para('The macro baseline omits event-count controls. Regime means can therefore contribute differently to monthly aggregates, and a stable A need not imply stable macro transmission. '
         'The next empirical sensitivity should add monthly regime event counts and reestimate all common-sample projections before interpreting changes in B A. '
         'A further inference stage should stack the nine financial moments with the selected-horizon macro coefficients, aggregate both influence representations by real calendar month, '
         'retain their cross blocks and project one joint region. This could widen or alter the displayed conclusions. No full joint financial-and-macro sampling claim is made here.')
    para('Local searches supply valid existence witnesses when their implied covariances pass direct verification. A failed search supplies no rejection or global exclusion. '
         'The evidence supports retaining several financially plausible interpretations for research reuse, followed by serial-dependence and crisis-partition checks. '
         'It does not show that a preferred label is true, that monetary shocks are exogenous, or that macro signs reveal their causal content.')
    doc.save(out/'report.docx')
