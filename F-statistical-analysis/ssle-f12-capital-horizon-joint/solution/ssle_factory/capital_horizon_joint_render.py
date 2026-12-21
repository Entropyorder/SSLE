"""Seven actual data figures and a Word research report from computed evidence.

The pure document entrypoint has no scientific-package dependency, allowing the
host's bundled document Python to author Word while scientific Python plots.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys

FIGURES = ['sample_exposures', 'joint_dependence', 'price_map', 'common_prices',
           'radius_budget', 'bandwidth_sensitivity', 'validation']
COLORS = ['#23566F', '#AE653D', '#688259', '#775F86']


def _rows(value):
    return list(value.values()) if isinstance(value, dict) else value


def _set_text(rows):
    if not rows:
        return 'Empty'
    parts = []
    for lo, hi in rows:
        if lo == hi:
            parts.append('{'+f'{100*lo:.4f}'+'}')
        else:
            a = '-infinity' if lo == 'neg_inf' else f'{100*lo:.4f}'
            b = '+infinity' if hi == 'pos_inf' else f'{100*hi:.4f}'
            parts.append(f'[{a}, {b}]')
    return ' union '.join(parts)


def _figures(r, d, directory):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap, BoundaryNorm
    import numpy as np
    plt.rcParams.update({'font.family': 'serif', 'font.serif': ['Times New Roman', 'DejaVu Serif'],
        'font.size': 10, 'axes.titlesize': 12, 'axes.labelsize': 10,
        'svg.fonttype': 'none', 'axes.spines.top': False, 'axes.spines.right': False,
        'savefig.facecolor': 'white', 'figure.facecolor': 'white'})
    rr = _rows(r['cases']); dd = {x['group']: x for x in _rows(d['cases'])}
    figures = {}
    def setup(title, labels, nrows=2, ncols=2, size=(10.8, 7.1)):
        fig, axes = plt.subplots(nrows, ncols, figsize=size, squeeze=False, layout='constrained')
        fig.suptitle(title, fontsize=15)
        for ax, label in zip(axes.flat, labels):
            ax.set_title(label, loc='left', pad=9)
            ax.grid(alpha=.16, zorder=0)
        return fig, axes
    labels = [f'{chr(97+i)}  {row["group"]}  H={h}' for i, (row, h) in enumerate((x, h) for x in rr for h in (4, 8))]
    fig, axes = setup('Original mean returns and capital share exposures', labels)
    for ax, (case, h) in zip(axes.flat, ((x, h) for x in rr for h in (4, 8))):
        fit = next(x for x in _rows(case['baseline']) if x['horizon'] == h)
        x, y = np.asarray(fit['beta']), 100*np.asarray(fit['mean_one_quarter_returns'])
        ax.scatter(x, y, color=COLORS[0], s=26, alpha=.85)
        line = np.array([x.min(), x.max()])
        ax.plot(line, 100*(fit['intercept']+fit['risk_price']*line), color=COLORS[1], lw=1.6)
        for j in (int(np.argmin(x)), int(np.argmax(x))):
            ax.annotate(fit['asset_names'][j], (x[j], y[j]), xytext=(3, 5), textcoords='offset points', fontsize=8)
        ax.set(xlabel=f'{h}-quarter exposure  beta (decimal return / decimal growth)',
               ylabel='Mean one-quarter excess return (pp)')
        ax.text(.03, .95, f'T=202  n={len(fit["factor"])}\nOLS price={100*fit["risk_price"]:.3f} pp / beta',
                transform=ax.transAxes, va='top', fontsize=9)
    figures['sample_exposures'] = fig

    labels = [f'{chr(97+i)}  {row["group"]}  L={lag}' for i, (row, lag) in enumerate((x, lag) for x in rr for lag in (8, 16))]
    fig, axes = setup('One calendar retains joint dependence across horizons', labels)
    for ax, (case, mode) in zip(axes.flat, ((x, mode) for x in rr for mode in ('primary', 'sensitivity'))):
        w = np.asarray(dd[case['group']][mode]['omega']); sd = np.sqrt(w.diagonal())
        corr = w / sd[:, None] / sd[None, :]; n = len(w)//3
        edges=np.arange(len(w)+1)-.5
        image = ax.pcolormesh(edges, edges, corr, vmin=-1, vmax=1, cmap='RdBu_r', shading='flat')
        ax.invert_yaxis()
        ax.grid(False)
        for x in (n-.5, 2*n-.5):
            ax.axvline(x, color='black', lw=.65); ax.axhline(x, color='black', lw=.65)
        ax.set_xticks([n/2-.5, 1.5*n-.5, 2.5*n-.5], ['m', 'b4', 'b8'])
        ax.set_yticks([n/2-.5, 1.5*n-.5, 2.5*n-.5], ['m', 'b4', 'b8'])
        ax.set_xlabel(f'Contrasted estimate coordinates  rank={case[mode]["rank"]}')
        bar=fig.colorbar(image, ax=ax, fraction=.04, label='HAC correlation')
        if bar.solids is not None:
            bar.solids.set_rasterized(False)
    figures['joint_dependence'] = fig

    fig, axes = setup('Finite two-price compatibility and marginal stitching', labels)
    cmap = ListedColormap(['#F2EFE9', '#D8A487', '#98B5C2', '#356C62'])
    for ax, (case, mode) in zip(axes.flat, ((x, mode) for x in rr for mode in ('primary', 'sensitivity'))):
        row = case[mode]; g = row['grid']
        a, b = 100*np.asarray(g['lambda4']), 100*np.asarray(g['lambda8'])
        joint, stitched = np.asarray(g['accepted']), np.asarray(g['stitched'])
        # code 0 neither; 1 stitched only; 2 joint only; 3 both.
        state = joint.astype(int)*2+stitched.astype(int)
        image = ax.pcolormesh(a, b, state.T, cmap=cmap, norm=BoundaryNorm([-.5,.5,1.5,2.5,3.5], 4), shading='nearest', rasterized=False)
        ax.plot([-2, 2], [-2, 2], lw=.8, color='#333333', ls='--')
        if bool(joint[np.argmin(abs(a)), np.argmin(abs(b))]):
            ax.scatter([0], [0], s=23, color='#356C62', edgecolor='white', linewidth=.5, zorder=4)
        ax.set(xlabel='Price lambda4 (pp / beta)', ylabel='Price lambda8 (pp / beta)',
               xlim=(-2.05, 2.05), ylim=(-2.05, 2.05))
        ax.text(.02, .98, f'Joint {joint.sum()} / {joint.size}\nStitched {stitched.sum()} / {joint.size}',
                transform=ax.transAxes, va='top', fontsize=9, bbox=dict(facecolor='white', alpha=.9, edgecolor='none'))
    bar = fig.colorbar(image, ax=list(axes.flat), shrink=.65, pad=.03, ticks=[0,1,2,3])
    bar.ax.set_yticklabels(['Neither', 'Stitched only', 'Joint only', 'Both'])
    figures['price_map'] = fig

    fig, axes = setup('Complete common real-price sets and direct diagonal distances',
                      ['a  25sizebm complete sets', 'b  longreversal complete sets',
                       'c  25sizebm direct diagonal', 'd  longreversal direct diagonal'])
    for j, case in enumerate(rr):
        top, bottom = axes[0,j], axes[1,j]
        for i, mode in enumerate(('primary', 'sensitivity')):
            row = case[mode]; common = row['common']; color = COLORS[i]
            for lo, hi in common['components']:
                if lo == hi:
                    top.scatter([100*lo], [1-i], color=color, s=48, zorder=4)
                else:
                    left = -4 if lo == 'neg_inf' else 100*lo
                    right = 4 if hi == 'pos_inf' else 100*hi
                    top.plot([left, right], [1-i, 1-i], color=color, lw=5, solid_capstyle='butt')
            text = _set_text(common['components'])
            top.text(-3.85, 1-i+.16, f'L={8 if i == 0 else 16}: {text}', fontsize=9)
            g = row['grid']; prices = 100*np.asarray(g['lambda4'])
            q = np.diag(np.asarray(g['Q']))/row['cutoff']
            nonzero = prices != 0
            for side in (prices < 0, prices > 0):
                bottom.plot(prices[side], q[side], color=color, lw=1.5,
                            label=f'L={8 if i == 0 else 16}' if np.any(prices[side] < 0) else None)
            bottom.scatter([0], [common['zero']['Q']/row['cutoff']], color=color, s=33, zorder=5)
        top.set(xlim=(-4,4), ylim=(-.35,1.7), yticks=[0,1], yticklabels=['L=16','L=8'],
                xlabel='Common price (pp / beta)  display window only')
        top.text(.02, .03, 'No unbounded tails in either complete set', transform=top.transAxes, fontsize=9)
        bottom.axhline(1, color='#333333', ls='--', lw=1)
        bottom.set(xlabel='Common price (pp / beta)  finite diagonal view', ylabel='Direct distance Q / original cutoff')
        bottom.legend(frameon=False)
    figures['common_prices'] = fig

    fig, axes = setup('Evidence against the nonzero common restriction', labels)
    for ax, (case, mode) in zip(axes.flat, ((x, mode) for x in rr for mode in ('primary','sensitivity'))):
        row = case[mode]; c = row['common']; k = row['cutoff']
        values = [c['consumed_radius'], k, c['zero']['Q']]
        ax.barh([2,1,0], values, color=[COLORS[1],COLORS[0],COLORS[2]], height=.55)
        ax.set_yticks([2,1,0], ['b4=b8 distance', 'Original joint cutoff', 'm=0 distance'])
        for y, v in zip([2,1,0], values):
            ax.text(v+.012*max(values), y, f'{v:.3f}', va='center', fontsize=9)
        ax.set_xlim(0, max(values)*1.27)
        ax.set_xlabel('Squared support distance or original joint radius')
        ax.text(.03,.94, f'Remaining nonzero budget: {c["remaining_radius"]:.3f}', transform=ax.transAxes, va='top', fontsize=9)
    figures['radius_budget'] = fig

    fig, axes = setup('Bandwidth sensitivity changes the supported conclusions',
                      ['a  25sizebm finite-grid counts', 'b  longreversal finite-grid counts',
                       'c  25sizebm complete common set', 'd  longreversal complete common set'])
    for j, case in enumerate(rr):
        top, bottom = axes[0,j], axes[1,j]
        x = np.arange(2)
        for shift, field, label, color in [(-.18,'joint_accepted_count','Joint',COLORS[0]),
                                           (.18,'stitched_accepted_count','Stitched',COLORS[1])]:
            vals = [case[m]['comparison'][field] for m in ('primary','sensitivity')]
            bars = top.bar(x+shift, vals, width=.34, label=label, color=color)
            top.bar_label(bars, padding=3, fontsize=9)
        top.set(xticks=x, xticklabels=['L=8','L=16'], ylabel='Accepted grid pairs out of 1681')
        top.set_ylim(0, max(1, max(case[m]['comparison']['stitched_accepted_count'] for m in ('primary','sensitivity')))*1.3)
        top.legend(frameon=False)
        bottom.axis('off')
        for y, mode, lag in [(.85,'primary',8),(.4,'sensitivity',16)]:
            row = case[mode]
            bottom.text(0,y,f'L={lag} joint: {_set_text(row["common"]["components"])}', fontsize=11)
            bottom.text(0,y-.16,f'Stitched: {_set_text(row["comparison"]["stitched_common"])}', fontsize=10, color=COLORS[1])
        bottom.text(0,.01,'Prices in pp / beta; full real-line endpoints',fontsize=9)
    figures['bandwidth_sensitivity'] = fig

    fig, axes = setup('Independent numerical and normal-reference validation',
                      ['a  Direct and conditioned distance agreement', 'b  Contrast and unit invariance',
                       'c  Known-normal compatibility probabilities', 'd  Algebraic support examples'])
    for j, case in enumerate(rr):
        for mode, marker in [('primary','o'),('sensitivity','s')]:
            checks = case[mode]['conditioning_check']
            gap = [abs(x['direct_Q']-x['conditioned_Q']) for x in checks]
            axes[0,0].scatter(np.arange(len(gap))+j*.12, np.maximum(gap,1e-14), s=28, marker=marker, color=COLORS[j], label=case['group']+' '+mode)
        inv = dd[case['group']]['invariance']['checks']
        gap = [abs(x['original_Q']-x['transformed_Q']) for x in inv]
        axes[0,1].plot(np.arange(len(gap)),np.maximum(gap,1e-14),marker='o',lw=1,color=COLORS[j], label=case['group'])
        normal = case['primary']['normal_reference']
        values = [.95]+[x['compatibility_probability'] for x in normal['restrictions']]
        axes[1,0].plot(range(3), values, marker='o',color=COLORS[j], label=case['group'])
    axes[0,0].set(xlabel='Matched nonzero price index',ylabel='Absolute difference in Q',yscale='log')
    axes[0,1].set(xlabel='Anchor pair index',ylabel='Absolute difference in Q',yscale='log')
    axes[0,0].legend(frameon=False,fontsize=7,loc='best'); axes[0,1].legend(frameon=False,fontsize=8)
    axes[1,0].set(xticks=range(3),xticklabels=['Joint region','True zero','True nonzero'],ylim=(.94,1.005),ylabel='Known-covariance normal probability')
    axes[1,0].legend(frameon=False,fontsize=8)
    axes[1,1].axis('off')
    for i, row in enumerate(_rows(d['algebraic_examples'])):
        axes[1,1].text(.02,.85-i*.2,f'{row["name"].replace("_"," ")}:  {_set_text(row["common"]["components"])}',fontsize=11)
    figures['validation'] = fig
    for name, fig in figures.items():
        fig.savefig(directory/(name+'.svg'), bbox_inches='tight')
        fig.savefig(directory/(name+'.png'), dpi=180, bbox_inches='tight')
        plt.close(fig)


CAPTIONS = [
 'All 202 mean-return quarters are shared across horizons; first-pass windows number 199 and 195. The lines are OLS projections and allow pricing errors. Prices are one-quarter quantities even though exposures use long returns.',
 'Full joint HAC correlations use actual quarterly endpoint distances. The off-diagonal b4 versus b8 blocks retain overlapping-horizon dependence. The matrix describes estimate uncertainty, with no extra T multiplier.',
 'Each panel covers exactly 41 by 41 prices from -2 to 2 pp per beta. Stitched membership uses two separate marginal regions; the dark cells satisfy both comparisons. The finite map does not characterize the full two-dimensional price domain.',
 'The top row displays complete real common-price sets in a finite window; neither universe has unbounded compatible tails. The direct diagonal curves are illustrative grid values. Dots at zero use the zero restriction itself and are not connected through the nonzero limit.',
 'The nonzero common-price restriction requires equal exposure contrasts. Its distance can consume or exceed the original rank-based radius. The zero restriction concerns mean contrasts alone. Restricting the original region does not reset its confidence level.',
 'Counts refer to 1681 tested pairs. Complete-line results change with bandwidth: longreversal loses its positive interval while zero remains compatible. The stitched object remains wider at both bandwidths; 25sizebm is empty in both comparisons.',
 'Numerical agreement is checked independently by direct restrictions and conditioned distances, then by coordinate and unit changes. Normal probabilities are analytic for known covariance; they do not validate empirical overlapping HAC. The algebraic examples are constructed validation inputs, not economic observations.'
]


def _report(r, d, out):
    from docx import Document
    from docx.shared import Inches, Pt
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.27), Inches(11.69)
    section.top_margin = section.bottom_margin = Inches(.65)
    section.left_margin = section.right_margin = Inches(.7)
    for style in ('Normal','Title','Subtitle','Heading 1','Heading 2','Caption'):
        doc.styles[style].font.name = 'Times New Roman'
        doc.styles[style].font.color.rgb = __import__('docx').shared.RGBColor(0,0,0)
        fonts=doc.styles[style].element.get_or_add_rPr().find(qn('w:rFonts'))
        if fonts is not None:
            for key in list(fonts.attrib):
                if 'Theme' in key or 'theme' in key:
                    del fonts.attrib[key]
            for key in ('ascii','hAnsi','eastAsia','cs'):
                fonts.set(qn('w:'+key),'Times New Roman')
        for borders in list(doc.styles[style].element.iter(qn('w:pBdr'))):
            borders.getparent().remove(borders)
    doc.styles['Caption'].font.bold=False
    doc.styles['Caption'].font.italic=False
    doc.styles['Normal'].font.size = Pt(11)
    doc.styles['Normal'].paragraph_format.space_after = Pt(7)
    doc.styles['Title'].font.size = Pt(23)
    doc.styles['Heading 1'].font.size = Pt(17)
    header = section.header.paragraphs[0]
    header.text = 'Capital share research   |   Joint horizon evidence'
    header.style = 'Caption'
    footer = section.footer.paragraphs[0]
    footer.alignment = 2
    footer.add_run('Research reference   ')
    field = OxmlElement('w:fldSimple'); field.set(qn('w:instr'), 'PAGE'); footer._p.append(field)
    doc.add_paragraph('Joint capital prices across two horizons', 'Title')
    doc.add_paragraph('Original workbook analysis with shared quarterly uncertainty', 'Subtitle')
    doc.add_paragraph('The common-price evidence differs sharply by asset universe and covariance bandwidth. Longreversal supports zero and a positive interval at lag 8, but only zero at lag 16. The 25 size and book-to-market portfolios have an empty common-price set at both bandwidths. These results concern an additional exact pricing restriction and a plug-in joint region; they are not a rejection of the original unrestricted OLS projection.')
    table = doc.add_table(rows=1, cols=3); table.style = 'Table Grid'
    for cell, text in zip(table.rows[0].cells, ['Claim','Actual evidence','Scientific conclusion']):
        cell.text = text
    entries = [
      ('Joint versus stitched', 'Longreversal L=8: 113 joint versus 1353 stitched grid pairs; L=16: 1 versus 608.', 'Separate 95 percent regions permit many price pairs that fail the one-region simultaneous restriction. See Figure 3 and results.cases comparison.'),
      ('Complete common set', 'Longreversal: {0} union [0.2475,1.2207] pp at L=8; {0} at L=16. 25sizebm: empty.', 'A positive interval at one bandwidth is not a robust strictly positive premium: zero remains compatible. See Figures 4 and 6 and common.components.'),
      ('Joint uncertainty and scope', 'Joint ranks 72/27; cutoffs 92.8083/40.1133. T=202, n4=199, n8=195.', 'Original rank controls the region. Analytic known-normal implications do not establish weak-identification coverage for estimated overlapping HAC. See Figures 2, 5 and 7.')]
    for row in entries:
        cells = table.add_row().cells
        for cell, text in zip(cells, row):
            cell.text = text
    doc.add_paragraph('Evidence paths refer to results.json and diagnostics.json grouped by group and primary or sensitivity. All displayed prices below are percentage points per beta. Source workbook SHA256: '+r['provenance']['workbook_sha256'], 'Caption')
    rr = _rows(r['cases'])
    for i, (name, caption) in enumerate(zip(FIGURES, CAPTIONS), 1):
        doc.add_page_break()
        doc.add_heading(f'{i}  '+name.replace('_',' ').capitalize(), level=1)
        p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(4)
        p.add_run().add_picture(str(out/'figures'/(name+'.png')), width=Inches(6.75))
        doc.add_paragraph(f'Figure {i}. '+caption, 'Caption')
        if name == 'sample_exposures':
            doc.add_paragraph('The original working paper, physical PDF page 16 equation 7 and page 19 equation 10, separates long-horizon exposure regressions from one-quarter mean-return pricing. A free intercept removes constant mean and exposure components in contrast coordinates. Exact zero residual pricing and horizon-invariant compensation are stronger restrictions introduced in this research question. A high original cross-sectional fit therefore cannot establish the new restriction.')
            doc.add_paragraph('Portfolio monthly percentages and labor share percentages are divided by 100; RF follows the explicit workbook gross-return formula without another division. The nominal return calendar begins in 1963Q3, with the first exposure origin in the preceding quarter. Neither endpoint trimming nor summing monthly excess returns is used.')
        elif name == 'joint_dependence':
            doc.add_paragraph('The two slope influence sequences have different first usable endpoints. Padding them on the common calendar with T/n preserves their joint sampling target while retaining all mean-exposure and cross-horizon products. Aligning 199 rows directly with 195 rows would invent lag distances. The reappraisal, physical PDF pages 5 to 7 and Appendix A pages 12 to 14, motivates attention to common-loading rank, covariance and overlap; it does not prove this new cross-horizon region valid in finite samples.')
        elif name == 'price_map':
            doc.add_paragraph('For longreversal at lag 8, stitching adds 1240 accepted pairs outside the joint map; at lag 16 it adds 607. There are no joint-only pairs on this tested grid. In 25sizebm both maps are empty on the grid; that agreement does not by itself prove a complete two-dimensional empty set. Marginal regions can use different latent mean witnesses. Their product is consequently a different scientific object even before its simultaneous probability is considered.')
        elif name == 'common_prices':
            doc.add_paragraph('For a nonzero common price, the equations force b4=b8. At zero they force only m=0. This explains the isolated zero: two exposure vectors may disagree while zero pricing remains compatible. In longreversal the positive interval is separated from zero; the remaining real-line cells and both tails are excluded by the complete inversion rather than a plotting range. At lag 16, equal-exposure and nonzero-pricing restrictions jointly exhaust the remaining region, while the weaker zero restriction is still feasible.')
            doc.add_paragraph('An empty set in 25sizebm rejects compatibility of the exact common-price model with this particular joint region. It does not establish a negative premium, a zero economic value of capital share, or failure of the paper\'s unrestricted projection estimand. An isolated zero in longreversal likewise does not prove that the population premium equals zero.')
        elif name == 'radius_budget':
            t = doc.add_table(rows=1,cols=5); t.style='Table Grid'
            for cell,text in zip(t.rows[0].cells,['Universe and lag','Joint cutoff','Exposure difference Q','Remaining','Zero Q']): cell.text=text
            for case in rr:
                for mode, lag in [('primary',8),('sensitivity',16)]:
                    row=case[mode]; c=row['common']
                    for cell,text in zip(t.add_row().cells,[f'{case["group"]} L={lag}',f'{row["cutoff"]:.4f}',f'{c["consumed_radius"]:.4f}',f'{c["remaining_radius"]:.4f}',f'{c["zero"]["Q"]:.4f}']): cell.text=text
            doc.add_paragraph('The displayed accounting uses the original joint radius after the corrected center and Schur covariance are formed. At lag 8 in 25sizebm, the exposure-difference distance alone exceeds the radius. A lower-dimensional fresh 95 percent ellipsoid would change the stated experiment. Independent direct two-restriction distances verify the nonzero accounting in Figure 7.')
        elif name == 'bandwidth_sensitivity':
            doc.add_paragraph('The mean and exposure estimates are unchanged when the lag changes; their estimated dependence and confidence geometry change. In longreversal the zero Q rises from 7.5081 to 10.6182, still below 40.1133, while the exposure-difference cost rises from 27.4731 to 33.6600. The nonzero common interval disappears. The comparison supports reporting bandwidth-sensitive compatibility rather than a stable positive compensated price.')
            doc.add_paragraph('The separately stitched common intervals are [-1.2662,2.9165] pp at lag 8 and [-0.6788,1.2955] pp at lag 16. They permit negative prices excluded by the actual common joint set. Nonempty stitched evidence is not a certificate that one shared latent moment vector prices both horizons.')
        else:
            doc.add_paragraph('In a known-covariance Gaussian experiment, inclusion in the original rank-r joint ellipsoid has probability .95. For a true pricing restriction, the distance has a chi-square law at the restriction rank, so using the larger original cutoff can give compatibility probability above .95. Separate marginal ellipsoid events have a simultaneous lower bound .90 by the union bound, without assuming independence; this bound is not an equality for compatible price events.')
            doc.add_paragraph('These analytic probabilities do not transfer as exact finite-sample statements to overlapping returns with estimated HAC. The reappraisal identifies common-loading rank as a separate concern; a nonrejection of common loadings is neither proof of zero compensation nor a risk-price coverage guarantee. Stronger citation claims require an applicable dependence and weak-identification argument or appropriately designed calibration evidence, beyond the calculations here.')
    doc.save(out/'report.docx')
    return {'document_python': sys.version.split()[0], 'python-docx': importlib.metadata.version('python-docx')}


def render(r, d, out):
    from .capital_horizon_joint_analysis import write_results
    out = Path(out).resolve(); directory=out/'figures'; directory.mkdir(parents=True,exist_ok=True)
    write_results(r,d,out)
    _figures(r,d,directory)
    document_python=os.environ.get('SSLE_CAPITAL_DOCUMENT_PYTHON',sys.executable)
    result=subprocess.run([document_python,str(Path(__file__).resolve()),str(out),'--document'],
                          capture_output=True,text=True,encoding='utf8')
    if result.returncode:
        raise RuntimeError('Document authoring failed:\n'+result.stderr)
    versions={'python':sys.version.split()[0], **{name:importlib.metadata.version(name) for name in ('numpy','scipy','matplotlib','openpyxl')}}
    versions.update(json.loads(result.stdout))
    hashes={str(p.relative_to(out)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(out.rglob('*')) if p.is_file() and p.name != 'run.json'}
    run=dict(command=['python','analysis.py','MATERIAL_DIRECTORY','OUTPUT_DIRECTORY'], versions=versions,
             source_sha256=r['provenance'].get('source_sha256',{'Replication_Data.xlsx':r['provenance']['workbook_sha256']}),
             artifact_sha256=hashes, scope='Actual original workbook; conditional HAC joint geometry; no model or platform execution')
    (out/'run.json').write_text(json.dumps(run,indent=2),encoding='utf8')
    return run


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[2]=='--document':
        out=Path(sys.argv[1]); r=json.loads((out/'results.json').read_text(encoding='utf8')); d=json.loads((out/'diagnostics.json').read_text(encoding='utf8'))
        print(json.dumps(_report(r,d,out)))
    else:
        raise SystemExit('Use OUTPUT_DIRECTORY --document for the isolated document stage')
