"""Reference-only continuum figures, Word appendix and portable replay bundle."""
from pathlib import Path
import json
import shutil
import tempfile

import numpy as np


def _relation(lo, hi, a, b):
    if lo > 0:
        return f'{a} > {b} throughout the domain'
    if hi < 0:
        return f'{a} < {b} throughout the domain'
    return f'{a} / {b}: compatible multiple orderings (range includes zero)'


def _data(r, d):
    c = r['continuum']; e = d['continuum']
    pairs = c['pairs']; views = c['views']
    if pairs != [[0, 1], [0, 2], [1, 2]] or views != ['household', 'resident']:
        raise ValueError('continuum requires three a-b pairs and two ordered views')
    arrays = [np.asarray(c[k], float) for k in ('minimum', 'maximum', 'ratio_contrasts')]
    lo, hi, ratio = arrays
    if any(x.shape != (3, 2) or not np.isfinite(x).all() for x in arrays) or (lo > hi).any():
        raise ValueError('finite ordered pair x view bounds required')
    for key, value in [('minimum', lo), ('maximum', hi)]:
        if not np.allclose(np.asarray(e[key], float), value, atol=1e-12, rtol=0):
            raise ValueError('results and diagnostics envelope disagree')
    for key in ('alpha_bounds', 'budget_bounds'):
        bounds = np.asarray(c[key], float)
        if bounds.shape != (2,) or not np.isfinite(bounds).all() or bounds[0] >= bounds[1]:
            raise ValueError('ordered finite domain bounds required')
        if not np.array_equal(bounds, e['coverage_certificate'][key]):
            raise ValueError('domain differs from coverage certificate')
    for key, values in [('argmin', lo), ('argmax', hi)]:
        for p in range(3):
            for v in range(2):
                w = e[key][p][v]
                if (not c['alpha_bounds'][0] <= w['alpha'] <= c['alpha_bounds'][1]
                        or not c['budget_bounds'][0] <= w['budget'] <= c['budget_bounds'][1]
                        or not np.isclose(w['pointvalue'], values[p, v], atol=1e-10, rtol=0)):
                    raise ValueError('invalid extremum witness')
    return c, e, lo, hi, ratio


def _figure(r, c, lo, hi, ratio, path):
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    import cairosvg

    colors = ['#14647b', '#bd592e']
    fig, axes = plt.subplots(1, 2, figsize=(12.8, 6.2), sharex=True)
    fig.patch.set_facecolor('#ffffff')
    fig.suptitle('05  How stable are group differences?', x=.035, y=.97,
                 ha='left', fontsize=21, fontweight='bold', color='#143c4d')
    a = c['alpha_bounds']; b = c['budget_bounds']
    fig.text(.035, .885, f'Residual shortfall: (income − annual rent) / NP^alpha < B  |  '
             f'alpha in [{a[0]:g}, {a[1]:g}], B in [USD {b[0]:,.0f}, {b[1]:,.0f}] / year',
             fontsize=11, color='#46545c')
    pairlabels = [f'{r["groups"][i]} −\n{r["groups"][j]}' for i, j in c['pairs']]
    extent = np.r_[lo.ravel(), hi.ravel(), ratio.ravel(), 0] * 100
    pad = max(4., np.ptp(extent) * .12)
    for v, ax in enumerate(axes):
        color = colors[v]
        ax.set_facecolor('#f6f8f9')
        ax.axvline(0, color='#8d969d', lw=1, zorder=1)
        for p in range(3):
            y = 2-p
            ax.hlines(y+.09, lo[p,v]*100, hi[p,v]*100, color=color, lw=7, alpha=.8)
            ax.plot([lo[p,v]*100, hi[p,v]*100], [y+.09]*2, '|', color=color, ms=14, mew=2)
            ax.plot(ratio[p,v]*100, y-.17, 'D', ms=8, color='#263440', markeredgecolor='white')
            ax.annotate(f'[{lo[p,v]*100:+.2f}, {hi[p,v]*100:+.2f}]',
                        ((lo[p,v]+hi[p,v])*50, y+.09), xytext=(0, 13),
                        textcoords='offset points', ha='center', fontsize=9, color=color)
        ax.set(yticks=range(3), yticklabels=pairlabels[::-1], ylim=(-.55, 2.65),
               xlim=(extent.min()-pad, extent.max()+pad),
               xlabel='Difference a − b (percentage points)',
               title=f'{chr(65+v)}  {c["views"][v].title()} weights')
        ax.grid(axis='y', visible=False)
        ax.tick_params(axis='y', length=0, labelsize=10)
        ax.title.set_color(color)
        ax.spines[['top', 'right', 'left']].set_visible(False)
    fig.legend(handles=[Line2D([0],[0],color=colors[0],lw=6,label='Household envelope'),
                        Line2D([0],[0],color=colors[1],lw=6,label='Resident envelope'),
                        Line2D([0],[0],color='#263440',marker='D',ls='',label='Ratio >30% point contrast')],
               loc='lower center', bbox_to_anchor=(.5,.115), ncol=3, frameon=False, fontsize=10)
    fig.text(.035,.075,'Ranges are descriptive parameter envelopes, NOT confidence intervals; intermediate values need not be attained.',fontsize=10,color='#46545c')
    fig.text(.035,.038,'Ratio uses positive-income renters; residual uses all cash renters. Different denominators / estimands: sensitivity comparison only.',fontsize=9.5,color='#46545c')
    fig.subplots_adjust(left=.15, right=.975, top=.79, bottom=.27, wspace=.65)
    try:
        fig.savefig(path, format='svg', facecolor='white')
        cairosvg.svg2png(url=str(path), write_to=str(path.with_suffix('.png')), output_width=2560)
    finally:
        plt.close(fig)


def _append_report(r, c, e, lo, hi, out):
    from docx import Document
    from docx.shared import Inches, Pt
    from docx.oxml import OxmlElement

    doc = Document(out/'report.docx')
    heading=doc.add_heading('Continuous policy domain', 1)
    heading.paragraph_format.page_break_before=True
    doc.add_picture(str(out/'figures'/'continuum.png'), width=Inches(7.15))
    doc.add_heading('Primary claim: computed pairwise relations', 2)
    for v, view in enumerate(c['views']):
        statements = [_relation(lo[p,v], hi[p,v], r['groups'][a], r['groups'][b])
                      for p, (a,b) in enumerate(c['pairs'])]
        doc.add_paragraph(f'{view.title()}: ' + '; '.join(statements) + '.')
    ratio = np.asarray(c['ratio_contrasts'])
    same = ((ratio > 0) & (lo > 0)) | ((ratio < 0) & (hi < 0)) | ((ratio == 0) & (lo == 0) & (hi == 0))
    opposite = ((ratio > 0) & (hi < 0)) | ((ratio < 0) & (lo > 0))
    doc.add_paragraph(f'Compared with the fixed ratio >30% point ordering, {int(same.sum())} of six pair/view relations have the same ordering throughout the domain, {int(opposite.sum())} have the opposite ordering throughout, and {int((~(same | opposite)).sum())} have neither relation throughout. This compares descriptive signs across different estimands.')
    doc.add_paragraph('Each interval gives the minimum and maximum observed residual-rate contrast over the declared continuous parameter domain. It is a parameter envelope, not a pointwise or simultaneous sampling confidence interval. The earlier figures retain their pointwise 95% SDR intervals. Ratio diamonds compare a different estimand and denominator; they are not estimates of the residual contrast at another confidence level.')
    heading=doc.add_heading('Extrema and reproducible witnesses', 1)
    heading.paragraph_format.page_break_before=True
    a = c['alpha_bounds']; b = c['budget_bounds']
    doc.add_paragraph(f'Domain: α ∈ [{a[0]:g}, {a[1]:g}], annual B ∈ [${b[0]:,.0f}, ${b[1]:,.0f}]. All differences below are a − b in percentage points; witnesses are (α, B in annual dollars).')
    table = doc.add_table(rows=1, cols=6)
    table.style = 'Light Shading Accent 1'
    for cell, label in zip(table.rows[0].cells, ['View / pair a − b','Min (pp)','Min witness (α, B)','Max (pp)','Max witness (α, B)','Ratio 30% (pp)']):
        cell.text = label
    for v, view in enumerate(c['views']):
        for p, (a,b) in enumerate(c['pairs']):
            low = e['argmin'][p][v]; high = e['argmax'][p][v]
            row = [f'{view}\n{r["groups"][a]} − {r["groups"][b]}',
                   f'{lo[p,v]*100:+.4f}', f'({low["alpha"]:.6f}, {low["budget"]:,.6f})',
                   f'{hi[p,v]*100:+.4f}', f'({high["alpha"]:.6f}, {high["budget"]:,.6f})',
                   f'{c["ratio_contrasts"][p][v]*100:+.4f}']
            cells = table.add_row().cells
            for cell, text in zip(cells, row):
                cell.text = text
            trpr = cells[0]._tc.getparent().get_or_add_trPr()
            trpr.append(OxmlElement('w:cantSplit'))
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(4)
                for run in paragraph.runs:
                    run.font.size = Pt(8)
    doc.add_paragraph('Displayed witnesses are rounded; diagnostics.json retains full precision for replay and boundary checks. No ordering is inferred merely from the numerical order of group identifiers.')
    certificate = e['coverage_certificate']
    doc.add_heading('Coverage and limitations', 2)
    counts = ', '.join(f'{name.replace("_", " ")}: {certificate[name]:,}' for name in
                       ('alpha_cells','alpha_slices','reachable_states_scanned'))
    doc.add_paragraph('Finite-event coverage certificate — ' + counts + '. Event counts document computation, not independent observations or tests. Critical points and open cells are coverage machinery, not a scientific grid plot.')
    doc.add_paragraph('Coverage is conditional on the supplied empirical cash-renter population, fixed nonnegative weights, positive group masses and the declared domain. Floating event geometry uses the core tie convention and declines ambiguous events; it is not formal interval arithmetic. No uniform sampling guarantee, population-wide ordering theorem, causal effect or poverty threshold follows. A range containing zero is compatible with multiple orderings; pairwise extrema need not occur at one common parameter point.')
    doc.add_paragraph('Source: Census ACS 2024 DC PUMS and the supplied coverage certificate. JCHS remains a visual anchor for presentation only; the new envelope calculation and its claims are not attributed to JCHS.')
    doc.save(out/'report.docx')


def _restore_entry(out, prior):
    package = out/'ssle_factory'
    package.mkdir(exist_ok=True)
    source = Path(__file__).resolve().parent
    names = ['housing_continuum.py', 'housing_continuum_task.py', 'housing_continuum_render.py',
             'housing_figure_analysis.py', 'housing_figure_task.py', 'housing_figure_render.py']
    for name in names:
        src = source/name; dst = package/name
        # The task module may be supplied concurrently by the task pipeline.
        if src.is_file() and src.resolve() != dst.resolve():
            shutil.copyfile(src, dst)
    (package/'__init__.py').touch()
    (out/'analysis.py').write_text(
        'from ssle_factory.housing_continuum_render import main\n'
        'if __name__ == "__main__":\n    main()\n', encoding='utf-8')
    manifest = json.loads((out/'run.json').read_text(encoding='utf-8'))
    manifest.update(prior)
    manifest['command'] = 'python analysis.py INPUT_MATERIALS_DIRECTORY OUTPUT_DIRECTORY'
    (out/'run.json').write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding='utf-8')


def render(r, d, out):
    """Keep all four base figures and append a two-page continuum analysis."""
    from . import housing_figure_render

    c, e, lo, hi, ratio = _data(r, d)
    out = Path(out).resolve(); out.mkdir(parents=True, exist_ok=True)
    prior = json.loads((out/'run.json').read_text(encoding='utf-8')) if (out/'run.json').exists() else {}
    # Staging also makes replay safe when the helper sources already live in out.
    with tempfile.TemporaryDirectory(prefix='.continuum-base-', dir=out) as stage:
        housing_figure_render.render(r, d, stage)
        shutil.copytree(stage, out, dirs_exist_ok=True)
    _figure(r, c, lo, hi, ratio, out/'figures'/'continuum.svg')
    _append_report(r, c, e, lo, hi, out)
    _restore_entry(out, prior)
    return out


def main(argv=None):
    """Portable reference replay, importing the new task only at invocation."""
    import argparse
    from . import housing_continuum_task

    parser = argparse.ArgumentParser(description='Replay the housing continuum reference')
    parser.add_argument('INPUT_MATERIALS_DIRECTORY')
    parser.add_argument('OUTPUT_DIRECTORY')
    args = parser.parse_args(argv)
    r, d = housing_continuum_task.compute(Path(args.INPUT_MATERIALS_DIRECTORY))
    out = Path(args.OUTPUT_DIRECTORY)
    render(r, d, out)
    # Record the invocation used for this replay, retaining hashes and versions.
    import os
    import shlex
    import subprocess
    invocation = ['python', 'analysis.py', args.INPUT_MATERIALS_DIRECTORY, args.OUTPUT_DIRECTORY]
    manifest = json.loads((out/'run.json').read_text(encoding='utf-8'))
    manifest['command'] = subprocess.list2cmdline(invocation) if os.name == 'nt' else shlex.join(invocation)
    (out/'run.json').write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding='utf-8')


if __name__ == '__main__':
    main()
