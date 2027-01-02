"""Evidence-bound retirement RD figures and a ten-page research report.

``render(results, diagnostics, output_directory)`` consumes the public compute
objects without changing them. SVG is the canonical figure; Cairo rasterizes
that exact SVG for Word. The caller owns analysis.py, inputs and replay assets.
No estimation, downloads or dependency installation take place in this module.
"""
from collections import Counter
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform

import numpy as np


FIGURES = ['support', 'weights', 'ar_profiles', 'confidence_sets',
           'bandwidth_bias', 'joint_contrast', 'calibration_audit']
TARGETS = ('ln_cn', 'ln_c', 'ln_c_minus_ln_cn')
LABELS = {'ln_cn': 'Log non-durable consumption', 'ln_c': 'Log total consumption',
          'ln_c_minus_ln_cn': 'Within-record log difference'}
BLUE, ORANGE, INK, GREY = '#235b77', '#ad593a', '#23313b', '#68747b'
COLORS = (BLUE, '#579087', '#9b7348', ORANGE)
PNG_WIDTH = 2400
STYLE = {'font.family': 'Times New Roman', 'font.size': 9.5,
         'axes.titlesize': 10.5, 'axes.titleweight': 'bold',
         'axes.labelsize': 9.5, 'xtick.labelsize': 9, 'ytick.labelsize': 9,
         'text.color': INK, 'axes.labelcolor': INK, 'axes.edgecolor': '#a7afb3',
         'axes.spines.top': False, 'axes.spines.right': False,
         'axes.linewidth': .6, 'lines.linewidth': 1.2,
         'svg.fonttype': 'none', 'svg.hashsalt': 'fuzzy-rd-render-v1',
         'savefig.facecolor': 'white'}


def _designs(r):
    return sorted(r['designs'], key=lambda name: r['designs'][name]['excluded_radius'])


def _fit(r, d, name):
    return next(f for f in d['designs'][name]['fits']
                if f['h'] == r['config']['fixed_h'])


def _case(r, name, target, profile):
    return next(p for p in r['designs'][name]['targets'][target]
                if p['profile'] == profile)


def _all_cases(r):
    return [(name, target, p) for name in _designs(r) for target in TARGETS
            for p in r['designs'][name]['targets'][target]]


def _contains_zero(intervals):
    return any((lo is None or lo <= 0) and (hi is None or hi >= 0)
               for lo, hi in intervals)


def _set_text(intervals, digits=4):
    if not intervals:
        return 'Empty set'
    if intervals == [[None, None]]:
        return 'All R'
    pieces = []
    for lo, hi in intervals:
        left = '(-∞' if lo is None else f'[{lo:.{digits}f}'
        right = '+∞)' if hi is None else f'{hi:.{digits}f}]'
        pieces.append(f'{left}, {right}')
    return ' ∪ '.join(pieces)


def _validate(r, d):
    """Check the cross-file evidence used by the renderer before writing files."""
    json.dumps([r, d], allow_nan=False)
    names = _designs(r)
    if [r['designs'][n]['excluded_radius'] for n in names] != [0, 1, 2, 4]:
        raise ValueError('Expected four declared support designs')
    profiles = r['config']['smoothness_profiles']
    if len(profiles) != 3 or r['config']['fixed_h'] != 8.25:
        raise ValueError('Expected three smoothness profiles and fixed h=8.25')
    grid = np.asarray(r['config']['adaptive_effect_grid'], float)
    if grid.ndim != 1 or not np.any(grid == 0) or np.any(np.diff(grid) <= 0):
        raise ValueError('Ordered candidate grid containing zero required')
    for name in names:
        a, b = r['designs'][name], d['designs'][name]
        x = np.asarray([s['x'] for s in a['support']])
        counts = np.asarray([s['count'] for s in a['support']])
        if (not np.array_equal(x, b['support_x'])
                or not np.array_equal(counts, b['support_counts'])
                or counts.sum() != a['rows'] or np.any(counts <= 0)
                or np.any(np.diff(x) <= 0)
                or np.any(abs(x) <= a['excluded_radius'])):
            raise ValueError('Support/count evidence disagrees')
        fit = _fit(r, d, name)
        w = np.asarray(fit['weights_per_observation'], float)
        v = np.asarray(fit['covariance'], float)
        nn = np.asarray(b['nn_covariance'], float)
        if w.shape != x.shape or v.shape != (3, 3) or nn.shape != (len(x), 3, 3):
            raise ValueError('Support-indexed weights and joint covariance required')
        means = np.array([[s['mean_ln_cn'], s['mean_ln_c'], s['retired_rate']]
                          for s in a['support']])
        if (not np.allclose((counts*w) @ means, fit['jump'], atol=1e-7, rtol=1e-5)
                or not np.allclose(np.einsum('i,ijk->jk', counts*w*w, nn), v,
                                   atol=1e-7, rtol=1e-5)
                or not np.allclose(v, v.T, atol=1e-10)
                or np.linalg.eigvalsh(v).min() < -1e-10):
            raise ValueError('Fixed fit disagrees with joint support evidence')
        j = a['joint_contrast']
        expected = [v[0, 0]+v[1, 1]-2*v[0, 1], v[0, 0]+v[1, 1]]
        if (not np.allclose(expected, [j['variance'], j['wrong_independence_variance']],
                            atol=1e-10, rtol=1e-5)
                or not np.allclose(j['outcome_jump_covariance'], v[:2, :2], atol=1e-10)
                or not np.allclose([j['jump'], j['first_stage']],
                                   [fit['jump'][1]-fit['jump'][0], fit['jump'][2]], atol=1e-8)):
            raise ValueError('Contrast covariance disagrees with the joint fit')
        if not np.isclose(j['effect_difference'], j['jump']/j['first_stage']):
            raise ValueError('Contrast must use the common first stage')
        for target in TARGETS:
            cases = a['targets'][target]
            if sorted(p['profile'] for p in cases) != list(range(len(profiles))):
                raise ValueError('Each target requires all three profiles')
            for p in cases:
                ap, cs = p['adaptive'], p['fixed_ar']
                arrays = [np.asarray(ap[k]) for k in
                          ('theta', 'h', 'estimate', 'se', 'bias', 'critical',
                           'half_length', 'accepted')]
                if any(z.shape != grid.shape for z in arrays) or not np.array_equal(arrays[0], grid):
                    raise ValueError('Adaptive arrays must share the declared candidate grid')
                if (not all(np.isfinite(z).all() for z in arrays)
                        or np.any(arrays[3] <= 0) or np.any(arrays[4] < 0)
                        or not np.isin(arrays[1], a['eligible_bandwidths']).all()
                        or not np.allclose(arrays[3]*arrays[5], arrays[6], atol=1e-8)
                        or not np.array_equal(abs(arrays[2]) <= arrays[6], arrays[7])):
                    raise ValueError('Inconsistent adaptive acceptance/half-length evidence')
                previous = -np.inf
                for lo, hi in cs['intervals']:
                    low, high = -np.inf if lo is None else lo, np.inf if hi is None else hi
                    if low > high or low < previous:
                        raise ValueError('Closed confidence-set components must be ordered')
                    previous = high
                if _contains_zero(cs['intervals']) != cs['zero_accepted']:
                    raise ValueError('Zero inclusion disagrees with the fixed set')
    _validate_audit(r)


def _validate_audit(r):
    """Check supplied calibration identities; never refit or invert a test here."""
    audit = r['curvature_audit']
    if audit['variable_order'] != ['ln_cn', 'ln_c', 'retired']:
        raise ValueError('Calibration audit variable order disagrees')
    left = np.asarray(audit['left_quadratic_coefficients'])
    right = np.asarray(audit['right_quadratic_coefficients'])
    interaction = np.asarray(audit['interaction_quadratic_coefficient'])
    if (left.shape != (3, 3) or right.shape != (3, 3) or interaction.shape != (3,)
            or not np.allclose(right[:, 2], left[:, 2]+interaction, atol=1e-12)
            or not np.allclose(audit['script_rot2'], 4*np.maximum(abs(left[:, 2]), abs(interaction)), atol=1e-12)
            or not np.allclose(audit['derivative_rot2'], 4*np.maximum(abs(left[:, 2]), abs(right[:, 2])), atol=1e-12)):
        raise ValueError('Calibration audit coefficient identities disagree')
    for name in _designs(r):
        for target in TARGETS:
            pair = audit['impact'][name][target]
            for kind, bounds in (('script', audit['script_rot2']),
                                  ('derivative', audit['derivative_rot2'])):
                item = pair[kind]
                by = bounds[0] if target == 'ln_cn' else bounds[1] if target == 'ln_c' else sum(bounds[:2])
                if not np.allclose([item['by'], item['bd']], [by, bounds[2]], atol=1e-12):
                    raise ValueError('Calibration audit bound mapping disagrees')
                if item['zero_accepted'] != _contains_zero(item['intervals']):
                    raise ValueError('Calibration audit zero inclusion disagrees')
                unbounded = any(lo is None or hi is None for lo, hi in item['intervals'])
                if unbounded:
                    if item['total_length'] is not None:
                        raise ValueError('Unbounded audit sets require null total length')
                elif not np.isclose(item['total_length'], sum(hi-lo for lo, hi in item['intervals']), atol=1e-10):
                    raise ValueError('Calibration audit width disagrees with endpoints')
            widths = [pair[kind]['total_length'] for kind in ('script', 'derivative')]
            change = pair['length_change_derivative_minus_script']
            if ((None in widths and change is not None)
                    or (None not in widths and not np.isclose(change, widths[1]-widths[0], atol=1e-10))):
                raise ValueError('Calibration audit width change disagrees')


def _new_figure(rows=1, cols=2, height=3.3, **kwargs):
    from matplotlib.figure import Figure
    fig = Figure(figsize=(6.4, height), facecolor='white')
    axes = fig.subplots(rows, cols, squeeze=False, **kwargs)
    for ax in axes.flat:
        ax.set_axisbelow(True)
        ax.grid(axis='y', color='#e6e9eb', linewidth=.5)
        ax.tick_params(length=2.5, width=.6, color='#a7afb3')
    return fig, axes


def _panel(ax, label, title):
    ax.set_title(f'{label}  {title}', loc='left', pad=8)


def _footer(fig, text):
    fig.text(.12, .025, text, fontsize=8.5, color=GREY, va='bottom')


def _support(r, d):
    fig, axes = _new_figure(2, 2, 4.9, sharex=True)
    full = r['designs'][_designs(r)[0]]
    x = np.array([s['x'] for s in full['support']])
    n = np.array([s['count'] for s in full['support']])
    fields = ('count', 'mean_ln_cn', 'mean_ln_c', 'retired_rate')
    # Log units are explicit on the y axes; concise panel titles retain clear
    # margins in both original PNGs and embedded report figures.
    titles = ('Support and counts', 'Non-durable consumption', 'Total consumption', 'Retirement probability')
    for i, (ax, field, title) in enumerate(zip(axes.flat, fields, titles)):
        y = np.array([s[field] for s in full['support']])
        ax.axvspan(-4, 4, color='#f1efeb', zorder=0)
        ax.axvline(r['config']['cutoff'], color=GREY, linestyle='--', linewidth=.8)
        if i == 0:
            bars = ax.bar(x, y, width=.72, color=BLUE, edgecolor='none')
            for k, bar in enumerate(bars):
                bar.set_gid(f'count-{k}')
            ax.set_ylabel('Observations')
        else:
            points = ax.scatter(x, y, s=6+36*n/n.max(), color=BLUE,
                                edgecolors='white', linewidths=.25, zorder=3)
            points.set_gid(field)
            ax.set_ylabel('Fraction retired' if i == 3 else 'Mean natural log')
        _panel(ax, chr(65+i), title)
        ax.set_xlim(x.min()-1, x.max()+1)
    for ax in axes[1]:
        ax.set_xlabel('Years from eligibility cutoff')
    _footer(fig, 'Original records; point area reflects counts. Shading: |x| ≤ 4 years.')
    fig.subplots_adjust(left=.12, right=.96, top=.92, bottom=.14, hspace=.55, wspace=.34)
    return fig


def _weights(r, d):
    fig, axes = _new_figure(height=3.5)
    left, right = axes[0]
    names = _designs(r)
    for i, name in enumerate(names):
        a, b, fit = r['designs'][name], d['designs'][name], _fit(r, d, name)
        x, w = np.array(b['support_x']), np.array(fit['weights_per_observation'])
        keep = abs(x) < fit['h']
        # Break the line at the support gap; all tied units have this same weight.
        for side in (x < 0, x > 0):
            mask = keep & side
            line, = left.plot(x[mask], w[mask]*1000, marker='o', ms=3,
                              color=COLORS[i], label=f'r={a["excluded_radius"]}' if side[0] else None)
            line.set_gid(f'weights-{name}-{"left" if np.any(x[mask] < 0) else "right"}')
        right.plot(fit['wratio']*1000, i, 'o', color=COLORS[i], ms=6)
        right.annotate(f'{fit["wratio"]*1000:.2f}‰', (fit['wratio']*1000, i),
                       xytext=(6, 0), textcoords='offset points', va='center', fontsize=9)
    left.axhline(0, color=GREY, lw=.8)
    left.axvline(0, color=GREY, lw=.7, ls='--')
    left.set(xlabel='Years from eligibility cutoff', ylabel='Weight per observation × 1,000')
    left.legend(frameon=False, ncol=2, fontsize=9, loc='lower right')
    labels = [f'r={r["designs"][n]["excluded_radius"]}\nn={r["designs"][n]["rows"]:,}' for n in names]
    right.set(yticks=range(len(names)), yticklabels=labels, ylim=(3.55, -.55),
              xlabel='Max w² / Σ w² (per mille)')
    right.set_xlim(0, max(_fit(r, d, n)['wratio']*1000 for n in names)*1.55)
    right.grid(axis='x', color='#e6e9eb', lw=.5)
    right.grid(axis='y', visible=False)
    _panel(left, 'A', 'Signed local linear weights')
    _panel(right, 'B', 'Single-unit concentration')
    _footer(fig, f'Fixed h={r["config"]["fixed_h"]:g} years. n denotes all retained rows, not just local rows.')
    fig.subplots_adjust(left=.12, right=.98, top=.87, bottom=.23, wspace=.48)
    return fig


def _ar_profiles(r, d):
    from matplotlib.lines import Line2D
    fig, axes = _new_figure(2, 2, 4.9, sharex=True)
    names = _designs(r)
    for row, name in enumerate((names[0], names[2])):
        for col, target in enumerate((TARGETS[0], TARGETS[2])):
            ax = axes[row, col]
            ap = _case(r, name, target, 1)['adaptive']
            x = np.asarray(ap['theta'])
            margin = abs(np.array(ap['estimate']))-np.array(ap['half_length'])
            accepted = np.asarray(ap['accepted'], bool)
            line, = ax.plot(x, margin, color=GREY, lw=.8, zorder=2)
            line.set_gid(f'margin-{name}-{target}')
            for mask, color, face, tag in ((accepted, BLUE, BLUE, 'accepted'),
                                            (~accepted, ORANGE, 'white', 'rejected')):
                points = ax.scatter(x[mask], margin[mask], s=10, c=face,
                                    edgecolors=color, lw=.6, zorder=3)
                points.set_gid(f'{tag}-{name}-{target}')
            ax.axhline(0, color=INK, lw=.8)
            ax.axvline(0, color=GREY, ls=':', lw=.7)
            radius = r['designs'][name]['excluded_radius']
            _panel(ax, chr(65+2*row+col), f'{"ln cn" if col == 0 else "ln c − ln cn"}, r={radius}')
            ax.text(.50, .95, f'{int(accepted.sum())}/{len(x)} nodes accepted',
                    transform=ax.transAxes, ha='center', va='top', fontsize=8.5)
            ax.set_ylabel('|Auxiliary jump| − H')
    for ax in axes[1]:
        ax.set_xlabel('Candidate effect c\n(log units per retirement)')
    fig.legend(handles=[Line2D([], [], marker='o', color=BLUE, ls='', ms=4,
                               label='Accepted node: margin ≤ 0'),
                        Line2D([], [], marker='o', color=ORANGE, mfc='white', ls='', ms=4,
                               label='Rejected node: margin > 0')],
               loc='lower center', bbox_to_anchor=(.53, .047), ncol=2, frameon=False, fontsize=9)
    _footer(fig, 'Profile P1; H is the auxiliary bias-aware half-length. Lines guide the eye between tested nodes.')
    fig.subplots_adjust(left=.12, right=.96, top=.92, bottom=.24, hspace=.65, wspace=.38)
    return fig


def _draw_set(ax, intervals, y, color, xlim, gid):
    """Draw every component, explicitly labelling any infinite or off-window tail."""
    if not intervals:
        ax.text(np.mean(xlim), y, 'Empty set', color=color, ha='center', fontsize=8.5)
        return
    for k, (lo, hi) in enumerate(intervals):
        left = xlim[0]+.08 if lo is None else max(lo, xlim[0]+.08)
        right = xlim[1]-.08 if hi is None else min(hi, xlim[1]-.08)
        if left > right:
            # A component entirely outside the window remains identified in text.
            ax.text(np.mean(xlim), y, _set_text([[lo, hi]]), color=color, ha='center', fontsize=8.5)
            continue
        line, = ax.plot([left, right], [y, y], color=color, lw=2, solid_capstyle='butt')
        line.set_gid(f'{gid}-component-{k}')
        for bound, edge, direction in ((lo, left, -1), (hi, right, 1)):
            if bound is None or not xlim[0] <= bound <= xlim[1]:
                ax.plot(edge, y, '<' if direction < 0 else '>', color=color, ms=5)
                label = ('−∞' if direction < 0 else '+∞') if bound is None else f'{bound:.4f}'
                ax.annotate(label, (edge, y), xytext=(4*direction, 3),
                            textcoords='offset points', ha='left' if direction < 0 else 'right',
                            va='bottom', color=color, fontsize=8)
            else:
                ax.plot(bound, y, '|', color=color, ms=6, mew=1.1)
        if lo is None and hi is None:
            ax.text(np.mean(xlim), y, 'All R', ha='center', va='center', color=color,
                    fontsize=8.5, bbox={'facecolor': 'white', 'edgecolor': 'none', 'pad': .8})


def _confidence_sets(r, d):
    from matplotlib.lines import Line2D
    fig, axes = _new_figure(3, 1, 5.8, sharex=True)
    names = _designs(r)
    finite = [v for n in names for t in TARGETS for p in (0, 1)
              for component in _case(r, n, t, p)['fixed_ar']['intervals']
              for v in component if v is not None]
    low, high = min([0]+finite), max([0]+finite)
    pad = max((high-low)*.08, .1)
    xlim = low-pad, high+pad
    for i, target in enumerate(TARGETS):
        ax = axes[i, 0]
        ax.axvline(0, color=GREY, lw=.7, ls='--')
        for j, name in enumerate(names):
            for p, offset, color in ((0, -.16, BLUE), (1, .16, ORANGE)):
                intervals = _case(r, name, target, p)['fixed_ar']['intervals']
                _draw_set(ax, intervals, j+offset, color, xlim, f'cs-{name}-{target}-P{p}')
        ax.set(xlim=xlim, ylim=(3.55, -.65), yticks=range(len(names)),
               yticklabels=[f'r={r["designs"][n]["excluded_radius"]}' for n in names])
        ax.grid(axis='y', visible=False)
        _panel(ax, chr(65+i), LABELS[target])
    axes[-1, 0].set_xlabel('Effect c (log outcome units / retirement)')
    fig.legend(handles=[Line2D([], [], color=BLUE, lw=2, label='P0 (upper row)'),
                        Line2D([], [], color=ORANGE, lw=2, label='P1 (lower row)')],
               loc='lower center', bbox_to_anchor=(.55, .057), ncol=2, frameon=False, fontsize=9)
    cases2 = [p['fixed_ar']['intervals'] for _, _, p in _all_cases(r) if p['profile'] == 2]
    whole = sum(z == [[None, None]] for z in cases2)
    _footer(fig, f'Fixed h={r["config"]["fixed_h"]:g} years. P2: {whole}/{len(cases2)} sets are all R; full values in report table.')
    fig.subplots_adjust(left=.13, right=.96, top=.94, bottom=.19, hspace=.53)
    return fig


def _bandwidth_bias(r, d):
    from matplotlib.lines import Line2D
    fig, axes = _new_figure(2, 2, 4.9, sharex=True, sharey='row')
    names = _designs(r)
    for col, name in enumerate((names[0], names[-1])):
        ap = _case(r, name, 'ln_cn', 1)['adaptive']
        x, h, half = [np.asarray(ap[k]) for k in ('theta', 'h', 'half_length')]
        margin = (abs(np.asarray(ap['estimate']))-half)/half
        fraction = np.asarray(ap['bias'])/half
        line, = axes[0, col].plot(x, h, '.-', color=BLUE, ms=3, lw=.9)
        line.set_gid(f'bandwidth-{name}')
        a, = axes[1, col].plot(x, margin, color=BLUE, marker='.', ms=2.5)
        a.set_gid(f'normalized-margin-{name}')
        b, = axes[1, col].plot(x, fraction, color=ORANGE, ls='--', marker='.', ms=2.5)
        b.set_gid(f'bias-fraction-{name}')
        axes[1, col].axhline(0, color=GREY, lw=.7)
        for row in range(2):
            axes[row, col].axvline(0, color=GREY, ls=':', lw=.7)
            radius = r['designs'][name]['excluded_radius']
            _panel(axes[row, col], chr(65+2*row+col),
                   f'{"Bandwidth choice" if row == 0 else "Uncertainty balance"}, r={radius}')
        axes[1, col].set_xlabel('Candidate effect c\n(log units per retirement)')
    axes[0, 0].set_ylabel('Selected h (years)')
    axes[1, 0].set_ylabel('Ratio to half-length H')
    fig.legend(handles=[Line2D([], [], color=BLUE, label='Margin / H'),
                        Line2D([], [], color=ORANGE, ls='--', label='Worst-case bias / H')],
               loc='lower center', bbox_to_anchor=(.53, .05), ncol=2, frameon=False, fontsize=9)
    _footer(fig, 'ln cn, P1. Selected from the declared finite bandwidth grid at each tested candidate.')
    fig.subplots_adjust(left=.12, right=.96, top=.92, bottom=.24, hspace=.6, wspace=.28)
    return fig


def _joint_contrast(r, d):
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.lines import Line2D
    fig, axes = _new_figure(height=3.55)
    left, right = axes[0]
    names = _designs(r)
    correlations = []
    for name in names:
        v = np.asarray(_fit(r, d, name)['covariance'])
        correlations.append([v[i, j]/np.sqrt(v[i, i]*v[j, j])
                             for i, j in ((0, 1), (0, 2), (1, 2))])
    values = np.asarray(correlations)
    cmap = LinearSegmentedColormap.from_list('rd_dependence', [ORANGE, '#fafafa', BLUE])
    # QuadMesh cells and the color key must remain editable vector marks.
    # imshow (and Matplotlib's default colorbar) would embed raster images.
    im = left.pcolormesh(np.arange(4)-.5, np.arange(len(names)+1)-.5, values,
                         cmap=cmap, vmin=-1, vmax=1, shading='flat', rasterized=False)
    im.set_gid('jump-correlations')
    for i in range(len(names)):
        for j in range(3):
            left.text(j, i, f'{values[i,j]:+.3f}', ha='center', va='center',
                      color='white' if abs(values[i,j]) > .65 else INK, fontsize=9)
    labels = [f'r={r["designs"][n]["excluded_radius"]}' for n in names]
    left.set(ylim=(len(names)-.5, -.5), xticks=range(3), xticklabels=['cn, c', 'cn, T', 'c, T'],
             yticks=range(len(names)), yticklabels=labels, xlabel='Pair of estimated jumps')
    left.grid(visible=False)
    colorbar = fig.colorbar(im, ax=left, orientation='horizontal', fraction=.055, pad=.29,
                           ticks=[-1, 0, 1])
    colorbar.solids.set_rasterized(False)
    colorbar.set_label('Correlation', fontsize=9, labelpad=1)
    for i, name in enumerate(names):
        j = r['designs'][name]['joint_contrast']
        line, = right.plot([j['variance'], j['wrong_independence_variance']], [i, i],
                           color='#aeb6bb', lw=1)
        line.set_gid(f'contrast-variances-{name}')
        right.plot(j['variance'], i, 'o', color=BLUE, ms=5)
        right.plot(j['wrong_independence_variance'], i, 'x', color=ORANGE, ms=6)
    right.set(xscale='log', yticks=range(len(names)), yticklabels=labels,
              ylim=(3.5, -.5), xlabel='Var(jump of ln c − ln cn), log scale')
    right.grid(axis='x', color='#e6e9eb', lw=.5)
    right.grid(axis='y', visible=False)
    fig.legend(handles=[Line2D([], [], color=BLUE, marker='o', ls='', label='Joint covariance'),
                        Line2D([], [], color=ORANGE, marker='x', ls='', label='Invalid independence')],
               loc='lower center', bbox_to_anchor=(.55, .055), ncol=2, fontsize=8.5, frameon=False)
    _panel(left, 'A', 'Joint jump dependence')
    _panel(right, 'B', 'Contrast sampling variance')
    _footer(fig, f'Fixed h={r["config"]["fixed_h"]:g} years. Sampling approximation; smoothness bias excluded.')
    fig.subplots_adjust(left=.09, right=.98, top=.87, bottom=.26, wspace=.43)
    return fig


def _calibration_audit(r, d):
    from matplotlib.lines import Line2D
    fig, axes = _new_figure(height=3.65)
    left, right = axes[0]
    audit = r['curvature_audit']
    labels = ['ln cn', 'ln c', 'Retired']
    for i, variable in enumerate(audit['variable_order']):
        values = [audit['script_rot2'][i]*1000, audit['derivative_rot2'][i]*1000]
        line, = left.plot(values, [i, i], color='#aeb6bb', lw=1)
        line.set_gid(f'audit-bounds-{variable}')
        for value, color, offset in zip(values, (ORANGE, BLUE), (6, -12)):
            left.plot(value, i, 's' if color == ORANGE else 'o', color=color, ms=4)
            left.annotate(f'{value:.3f}', (value, i), xytext=(0, offset),
                          textcoords='offset points', ha='center', color=color, fontsize=8.5)
    left.set(yticks=range(3), yticklabels=labels, ylim=(2.5, -.5),
             xlabel='ROT2 bound × 1,000\n(outcome units / year²)')
    left.margins(x=.16)
    full = audit['impact'][_designs(r)[0]]
    for i, target in enumerate(TARGETS):
        pair = full[target]
        values = [pair[kind]['total_length'] for kind in ('script', 'derivative')]
        if None in values:
            right.text(.98, i, 'Unbounded set', transform=right.get_yaxis_transform(),
                       ha='right', fontsize=9)
            continue
        line, = right.plot(values, [i, i], color='#aeb6bb', lw=1)
        line.set_gid(f'audit-width-{target}')
        right.plot(values[0], i, 's', color=ORANGE, ms=4)
        right.plot(values[1], i, 'o', color=BLUE, ms=4)
        delta = pair['length_change_derivative_minus_script']
        right.annotate(f'Δ={delta:+.5f}', (np.mean(values), i), xytext=(0, 7),
                       textcoords='offset points', ha='center', fontsize=8.5, color=INK)
    right.set(yticks=range(3), yticklabels=['ln cn', 'ln c', 'ln c − ln cn'],
              ylim=(2.5, -.5), xlabel='AR set length\n(log units / retirement)')
    right.margins(x=.20)
    for ax in (left, right):
        ax.grid(axis='x', color='#e6e9eb', lw=.5)
        ax.grid(axis='y', visible=False)
    _panel(left, 'A', 'ROT2 calibration')
    _panel(right, 'B', 'Matched AR set lengths')
    fig.legend(handles=[Line2D([], [], marker='s', ls='', color=ORANGE, label='Original script ROT2'),
                        Line2D([], [], marker='o', ls='', color=BLUE, label='Derivative-defined ROT2')],
               loc='lower center', bbox_to_anchor=(.55, .065), ncol=2, frameon=False, fontsize=9)
    _footer(fig, f'Full-sample calibration; r=0 AR comparison at h={r["config"]["fixed_h"]:g}. Δ = derivative − script.')
    fig.subplots_adjust(left=.10, right=.98, top=.87, bottom=.34, wspace=.62)
    return fig


def _build_figures(r, d):
    """Return real Matplotlib figures for rendering and mark-level inspection."""
    import matplotlib as mpl
    with mpl.rc_context(STYLE):
        return {name: globals()['_'+name](r, d) for name in FIGURES}


def _table(doc, headers, rows, widths=None, size=10):
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    table = doc.add_table(rows=1, cols=len(headers))
    table.autofit = False
    table.style = 'Light Shading Accent 1'
    if widths:
        for column, width in zip(table.columns, widths):
            column.width = Inches(width)
    for cell, text in zip(table.rows[0].cells, headers):
        cell.text = text
    for values in rows:
        for cell, value in zip(table.add_row().cells, values):
            cell.text = str(value)
    repeat = OxmlElement('w:tblHeader')
    table.rows[0]._tr.get_or_add_trPr().append(repeat)
    for row_i, row in enumerate(table.rows):
        row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        for col, cell in enumerate(row.cells):
            if widths:
                cell.width = Inches(widths[col])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if row_i == 0:
                shade = OxmlElement('w:shd')
                shade.set(qn('w:fill'), 'E8EEF1')
                cell._tc.get_or_add_tcPr().append(shade)
            for p in cell.paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT if col == 0 else WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(3)
                p.paragraph_format.space_after = Pt(3)
                for run in p.runs:
                    run.font.size = Pt(size)
                    run.font.color.rgb = RGBColor.from_string('23313B')
                    run.bold = row_i == 0
    doc.add_paragraph().paragraph_format.space_after = Pt(1)
    return table


def _page(doc, title):
    p = doc.add_heading(title, 1)
    p.paragraph_format.page_break_before = True


def _figure_in_doc(doc, out, name, number, caption):
    from docx.shared import Inches
    doc.add_picture(str(out/'figures'/f'{name}.png'), width=Inches(6.2))
    doc.add_paragraph(f'Figure {number}. {caption}', style='Caption')


def _report(r, d, out):
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    sec.top_margin = sec.bottom_margin = Inches(.7)
    sec.left_margin = sec.right_margin = Inches(1.05)
    sec.header_distance = sec.footer_distance = Inches(.3)
    normal = doc.styles['Normal']
    normal.font.name, normal.font.size = 'Times New Roman', Pt(11)
    normal.paragraph_format.space_after = Pt(7)
    normal.paragraph_format.line_spacing = 1.08
    for name in ('Title', 'Heading 1', 'Heading 2'):
        st = doc.styles[name]
        st.font.name, st.font.color.rgb = 'Times New Roman', RGBColor(0, 0, 0)
        st.font.size = Pt(21 if name == 'Title' else 15 if name == 'Heading 1' else 12)
    cap = doc.styles['Caption']
    cap.font.name, cap.font.size, cap.font.italic = 'Times New Roman', Pt(10), False
    cap.font.bold, cap.font.color.rgb = False, RGBColor.from_string('23313B')
    cap.paragraph_format.space_after = Pt(8)
    # python-docx's bundled template can carry theme fonts and a blue Title
    # border. Explicitly remove these inherited decorations for this report.
    for name in ('Normal', 'Title', 'Heading 1', 'Heading 2', 'Caption'):
        element = doc.styles[name]._element
        fonts = element.find('w:rPr/w:rFonts', element.nsmap)
        if fonts is not None:
            for attr in list(fonts.attrib):
                if attr.split('}')[-1].lower().endswith('theme'):
                    del fonts.attrib[attr]
            fonts.set(qn('w:eastAsia'), 'Times New Roman')
            fonts.set(qn('w:cs'), 'Times New Roman')
        border = element.find('w:pPr/w:pBdr', element.nsmap)
        if border is not None:
            border.getparent().remove(border)
    sec.header.paragraphs[0].text = 'Retirement and consumption | Support and smoothness sensitivity'
    sec.header.paragraphs[0].style = doc.styles['Caption']
    footer = sec.footer.paragraphs[0]
    footer.alignment = 2
    footer.add_run('Research assessment  •  ')
    field = OxmlElement('w:fldSimple')
    field.set(qn('w:instr'), 'PAGE')
    footer._p.append(field)
    names, audit = _designs(r), r['audit']
    all_cases = _all_cases(r)
    sets = [p['fixed_ar'] for _, _, p in all_cases]
    included = sum(_contains_zero(s['intervals']) for s in sets)
    whole = sum(s['intervals'] == [[None, None]] for s in sets)
    bounded = sum(s['topology'] == 'bounded_interval' for s in sets)
    h = r['config']['fixed_h']
    ptext = doc.add_paragraph

    doc.add_paragraph('Retirement and consumption inference', style='Title')
    ptext('Research assessment of support removal and smoothness assumptions')
    ptext(f'The supplied original records yield {included} of {len(sets)} fixed bandwidth '
          f'bias-aware Anderson–Rubin confidence sets containing zero at h={h:g} years. '
          f'{bounded} sets are bounded intervals and {whole} are the entire real line. '
          'These are sensitivity results for one eligibility threshold. Compatibility '
          'with zero does not establish that retirement has no effect on spending.')
    doc.add_heading('Sample and inferential objects', 2)
    ptext(f'There are {audit["original_rows"]:,} raw records and {audit["analysis_rows"]:,} '
          f'eligible records. Required-field missingness or nonpositive consumption removes '
          f'{audit["excluded_required_missing_or_nonpositive"]:,}; there are '
          f'{audit["cutoff_observations"]:,} observations exactly at the cutoff. '
          f'The survey waves are {", ".join(map(str, audit["survey_years"]))}. '
          'All outcomes use the same eligible c/cn records and observed retirement treatment.')
    _table(doc, ['Retained support', 'Rows', 'Removed from eligible', 'Eligible h values'],
           [(f'|x| > {r["designs"][n]["excluded_radius"]}', f'{r["designs"][n]["rows"]:,}',
             f'{audit["analysis_rows"]-r["designs"][n]["rows"]:,}',
             len(r['designs'][n]['eligible_bandwidths'])) for n in names], [1.7, 1.1, 1.9, 1.5])
    ptext('The outcomes are natural log non-durable consumption, natural log total '
          'consumption and their within-record difference. The last effect is the difference '
          'of outcome effects under their common retirement first stage. It is not the ratio '
          'of those effects. Donut designs remove observations around the same cutoff; '
          'they change the extrapolation problem, not the target threshold.')
    doc.add_heading('How to read the evidence', 2)
    ptext('Figures 1–2 establish the support and leverage of the local estimates. '
          'Figure 3 reports candidate-specific AR decisions at the observed grid nodes. '
          'Figure 4 and the following numerical table give complete fixed bandwidth sets '
          'on the real line. Figures 5–6 explain bandwidth choices, bias and covariance. '
          'Figure 7 audits curvature calibration in the original replication script. '
          'The article’s Figure 1 on pages 12–13 is the application anchor; its empirical '
          'table is not substituted for any value reported here.')
    ptext('The statistical interpretation is conditional on the article’s i.i.d. setup '
          'and the chosen smoothness bounds. No survey weights or individual or cluster '
          'identifiers were supplied. Survey year is not used as a cluster identifier. '
          'The reported nominal 95% constructions use sampling approximations, rather '
          'than a claim of finite sample exact coverage.')

    _page(doc, 'Observed support and sample composition')
    _figure_in_doc(doc, out, 'support', 1,
                  'Original eligible records by years from retirement eligibility. Panel A '
                  'shows counts; B and C show cell means of natural log non-durable and '
                  'total consumption; D shows the fraction retired. Point areas reflect '
                  'cell counts. The dashed line marks zero and shading marks the largest '
                  'excluded window, |x| ≤ 4 years. No running-variable jitter is applied.')
    rows = []
    for name in names:
        a = r['designs'][name]
        support = a['support']
        left = sum(s['count'] for s in support if s['x'] < 0)
        local = sum(s['count'] for s in support if abs(s['x']) < h)
        rows.append([a['excluded_radius'], f'{left:,}', f'{a["rows"]-left:,}',
                     len(support), f'{local:,}'])
    _table(doc, ['Radius r', 'Left rows', 'Right rows', 'Support values', f'Rows in |x| < {h:g}'], rows,
           [.8, 1.25, 1.25, 1.3, 1.6])
    ptext('Removing central support leaves the outer observations visible in the source '
          'distribution but unavailable to that design’s local regression. More distant '
          'observations can inform slopes while requiring more extrapolation to zero. '
          'The consumption means and retirement proportions are descriptive cell summaries; '
          'their visible differences do not by themselves identify a retirement effect.')
    ptext(f'The unused food field has {audit["unused_food_missing"]:,} missing values and '
          f'{audit["unused_food_nonpositive"]:,} nonpositive values. These diagnostics are '
          'recorded separately and do not remove otherwise eligible c/cn observations.')

    _page(doc, 'Local weights and concentration')
    _figure_in_doc(doc, out, 'weights', 2,
                  f'Signed weights per observation at fixed h={h:g} years, triangular kernel '
                  'and local linear regression, right minus left. Each plotted support value '
                  'represents all tied units at that value, each receiving the plotted weight. '
                  'Panel B shows the largest single-unit squared-weight share; its denominator '
                  'sums squared weights over individuals. Labels n count all retained rows.')
    _table(doc, ['Radius r', 'Max w² / Σw²', '1 / Σw²', 'Bias coefficient', 'First stage'],
           [[r['designs'][n]['excluded_radius'], f'{_fit(r,d,n)["wratio"]:.6f}',
             f'{_fit(r,d,n)["effective_n"]:.2f}', f'{_fit(r,d,n)["bias_coefficient"]:.5f}',
             f'{_fit(r,d,n)["jump"][2]:.6f}'] for n in names], [.8, 1.5, 1.1, 1.4, 1.4])
    ptext('Negative weights are part of a local linear intercept contrast. Aggregating '
          'their signed values by support cell would multiply by the cell count and '
          'answer a different question from the per-observation weight plot. The quantity '
          '1 / Σw² is reported as a weight-based diagnostic, not an independent sample count.')
    ptext('The bandwidth eligibility policy requires full rank on each side and a '
          'single-observation squared-weight ratio below 0.075. Candidate bandwidths run '
          f'from {min(r["config"]["bandwidth_candidates"]):g} to '
          f'{max(r["config"]["bandwidth_candidates"]):g} years in '
          f'{np.diff(r["config"]["bandwidth_candidates"])[0]:g}-year increments. '
          'Excluding more central support changes both admissible regressions and their '
          'bias coefficient; the displayed first stages are local jump estimates.')
    ptext('Conditional covariance is estimated separately within each support design. '
          f'The tie-aware nearest-neighbor calculation uses R={r["config"]["neighbors"]}, '
          'keeps neighbors on the same side, excludes the unit itself and includes all '
          'ties at the selected distance. A local constant predictor is used when all '
          'selected neighbors share one running-variable value. Cross-outcome and '
          'outcome–retirement covariance are retained throughout.')

    _page(doc, 'Candidate specific AR inference profiles')
    _figure_in_doc(doc, out, 'ar_profiles', 3,
                  'Profile P1, comparing full support r=0 with donut r=2. Columns are '
                  'ln cn and ln c − ln cn. At candidate c, the auxiliary outcome is Y − cT; '
                  'the plotted margin is |estimated auxiliary jump| minus its bias-aware '
                  'half-length H. Filled points are accepted candidates. Each point uses '
                  'its own bandwidth selected from the eligible finite grid. Connecting '
                  'lines do not turn the tested nodes into a continuous confidence set.')
    rows = []
    for name in (names[0], names[2]):
        for target in (TARGETS[0], TARGETS[2]):
            ap = _case(r, name, target, 1)['adaptive']
            k = ap['theta'].index(0)
            rows.append([f'{target}, r={r["designs"][name]["excluded_radius"]}',
                         f'{ap["h"][k]:g}', f'{ap["estimate"][k]:+.6f}',
                         f'{ap["half_length"][k]:.6f}',
                         f'{sum(ap["accepted"])}/{len(ap["theta"])}'])
    _table(doc, ['Outcome and design', 'h at c=0', 'Auxiliary jump', 'H at c=0', 'Accepted nodes'],
           rows, [2.25, .8, 1.15, 1.0, 1.0], size=9.5)
    ptext(f'The declared effect grid contains {len(r["config"]["adaptive_effect_grid"])} '
          f'nodes from {min(r["config"]["adaptive_effect_grid"]):g} to '
          f'{max(r["config"]["adaptive_effect_grid"]):g} log units per retirement. '
          'Acceptance at c=0 is exactly the corresponding grid entry. Untested values '
          'between accepted nodes are not given a coverage claim. Bandwidths minimize '
          'the auxiliary half-length among eligible candidates; the observed grid '
          'selection is an implementation variant of the source method, not replication '
          'of the authors’ continuous optimization.')

    _page(doc, 'Complete fixed bandwidth confidence sets')
    _figure_in_doc(doc, out, 'confidence_sets', 4,
                  f'Complete fixed h={h:g} AR confidence sets in log outcome units per '
                  'retirement. Each outcome panel shows four support designs and profiles '
                  'P0 and P1. Upper and lower rows distinguish the two profiles. Closed '
                  'finite endpoints are preserved, and arrows labelled with infinities '
                  'represent accepted unbounded tails. P2 results and all numerical '
                  'endpoints are in the next page’s table. All R denotes the entire real '
                  'line, not a confidence interval truncated to the displayed axis.')
    ptext('Section 4.2 of the supplied paper characterizes the shape of a fixed bandwidth '
          'AR set. That shape result is used for these complete sets only. It is not '
          'imposed on the candidate-specific bandwidth profile in Figure 3. The supplied '
          'finite endpoint residuals and limiting tail margins support the reported '
          'fixed bandwidth components on the full real line.')

    _page(doc, 'Numerical confidence sets and DM comparison')
    ptext('All entries below use the same fixed bandwidth. P0, P1 and P2 denote the '
          'three predeclared curvature profiles. AR entries are closed confidence-set '
          'components; All R retains both infinite tails. DM entries are symmetric '
          'linearized bias-aware intervals computed at the same bandwidth.')
    for target in TARGETS:
        doc.add_heading(LABELS[target], 2)
        rows = []
        for name in names:
            cases = [_case(r, name, target, p) for p in range(3)]
            rows.append([r['designs'][name]['excluded_radius'],
                         *[_set_text(c['fixed_ar']['intervals']) for c in cases],
                         _set_text([cases[1]['fixed_dm']['interval']])])
        _table(doc, ['r', 'P0 AR', 'P1 AR', 'P2 AR', 'P1 DM'], rows,
               [.35, 1.5, 1.5, .65, 2.2], size=10)
    ptext(f'Across the {len(sets)} fixed cases, {included} include zero and {whole} '
          'are All R. Increasing the permitted curvature or removing local support can '
          'expand uncertainty enough to eliminate finite bounds. This is a statement '
          'about information under the chosen assumptions, rather than evidence that '
          'all effect values are equally plausible.')
    residuals = [abs(v) for s in sets for v in s['endpoint_residuals']]
    ptext(f'The largest absolute finite-endpoint test residual is {max(residuals, default=0):.3g}. '
          'The DM standard error uses the joint delta gradient, including retirement '
          'covariance, and its worst-case bias is linearized. Its symmetry and local '
          'ratio approximation differ from AR inversion, especially when the first '
          'stage or support becomes less informative.')

    _page(doc, 'Bandwidth selection and the role of bias')
    _figure_in_doc(doc, out, 'bandwidth_bias', 5,
                  'ln cn under profile P1, comparing full support r=0 and donut r=4. '
                  'The upper panels report the actual bandwidth chosen at each candidate. '
                  'The lower panels show the rejection margin divided by H and the '
                  'worst-case absolute bias divided by H. The margin is nonpositive '
                  'exactly at accepted tested nodes. Both lower-panel quantities are '
                  'dimensionless; the bias fraction is not a decomposition of variance.')
    rows = []
    for name in names:
        ap = _case(r, name, 'ln_cn', 1)['adaptive']
        k = ap['theta'].index(0)
        rows.append([r['designs'][name]['excluded_radius'],
                     *[f'{ap[key][k]:.6g}' for key in ('h', 'se', 'bias', 'critical', 'half_length')]])
    _table(doc, ['r at c=0', 'Selected h', 'SE', 'Bias bound', 'Folded critical', 'H'],
           rows, [.7, 1.0, 1.05, 1.15, 1.15, 1.15], size=10)
    ptext('For each candidate, the auxiliary standard error depends on the covariance '
          'of Y and retirement; its bias bound combines the outcome bound with |c| '
          'times the retirement bound. The folded-normal critical value responds to '
          'the bias-to-standard-error ratio. A larger bandwidth can reduce sampling '
          'uncertainty while increasing worst-case extrapolation bias. The plotted '
          'choices describe the observed finite grid, without a continuous optimum '
          'or a global adaptive confidence-set claim.')

    _page(doc, 'Joint outcomes and the within record contrast')
    _figure_in_doc(doc, out, 'joint_contrast', 6,
                  f'Joint jump estimates at fixed h={h:g} years. Panel A gives correlations '
                  'for log non-durable consumption (cn), log total consumption (c), and '
                  'retirement (T). Panel B compares the direct sampling variance of '
                  'the within-record difference with an invalid calculation that drops '
                  'the cross-outcome covariance. The horizontal axis is logarithmic. '
                  'These are sampling covariance approximations with smoothness bias '
                  'excluded; no joint bias-aware confidence ellipse is being asserted.')
    _table(doc, ['r', 'Retirement jump', 'Contrast jump', 'Contrast effect', 'Invalid / joint variance'],
           [[r['designs'][n]['excluded_radius'],
             f'{r["designs"][n]["joint_contrast"]["first_stage"]:.6f}',
             f'{r["designs"][n]["joint_contrast"]["jump"]:+.6f}',
             f'{r["designs"][n]["joint_contrast"]["effect_difference"]:+.6f}',
             f'{r["designs"][n]["joint_contrast"]["wrong_independence_variance"]/r["designs"][n]["joint_contrast"]["variance"]:.3f}']
            for n in names], [.35, 1.4, 1.3, 1.3, 1.85])
    joint = r['designs'][names[0]]['joint_contrast']
    ptext(f'For full support, the outcome jump covariance is '
          f'{joint["outcome_jump_covariance"][0][1]:.9f}. The direct difference variance '
          f'is {joint["variance"]:.9f}, while dropping the covariance gives '
          f'{joint["wrong_independence_variance"]:.9f}. The formula retains both outcome '
          'variances and subtracts twice their covariance. Treating the two outcomes as '
          'independent discards their strong within-record dependence.')
    ptext('The contrast effect divides the difference of outcome jumps by the common '
          'retirement jump. Its conservative curvature bound is the sum of the two '
          'outcome bounds. AR and DM for this contrast use its own transformed outcome '
          'and its covariance with treatment, rather than subtracting unrelated '
          'confidence endpoints or dividing one outcome effect by the other.')

    _page(doc, 'Assumptions numerical scope and provenance')
    ptext('The smoothness profiles are sensitivity assumptions in outcome units per '
          'squared year. They are not fitted true curvature estimates or selected to '
          'obtain significance. Within each side of the threshold, the local linear '
          'bias bound combines the specified curvature with the supplied signed-weight '
          'bias coefficient. Larger support gaps make these restrictions more consequential.')
    _table(doc, ['Profile', 'B ln cn', 'B ln c', 'B retirement', 'B log difference'],
           [[f'P{i}', *[f'{v:.3f}' for v in p], f'{sum(p[:2]):.3f}']
            for i, p in enumerate(r['config']['smoothness_profiles'])],
           [.7, 1.2, 1.2, 1.5, 1.6])
    topology = ', '.join(f'{count} {label.replace("_", " ")}'
                         for label, count in sorted(Counter(s['topology'] for s in sets).items()))
    ptext(f'The computed fixed bandwidth topology inventory is {topology}. '
          'Every finite boundary retains its test residual in results.json, together '
          'with limiting-tail evidence. The report rounds numerical tables for reading; '
          'the original results.json and diagnostics.json retain their numerical precision '
          'and are not rewritten by the renderer.')
    ptext('Noack and Rothe (2024), Bias-Aware Inference in Fuzzy Regression '
          'Discontinuity Designs, supplies the inferential construction. Pages 12–13 '
          'provide the retirement application anchor, Section 4.2 the fixed bandwidth '
          'shape result, Section 6.1 the covariance procedure and Section 6.2 the '
          'concentration condition. Conditional i.i.d. and smoothness assumptions '
          'govern interpretation; the survey design itself is not certified here.')
    doc.add_heading('Source identity', 2)
    _table(doc, ['Input file', 'SHA256'], sorted(d['source_sha256'].items()), [1.35, 4.85], size=8.5)
    ptext('The seven figures use one live-text SVG per scientific object. Matching PNGs '
          'are rasterized from those SVGs with Cairo and embedded in this document. '
          'The renderer does not create analysis.py or alter the scientific JSON. '
          'The caller supplies the portable entry and source bundle; run.json records '
          'software versions, renderer identity, input hashes and output hashes.')
    _calibration_page(doc, r, out)
    doc.save(out/'report.docx')


def _calibration_page(doc, r, out):
    from docx.shared import Pt
    paragraph_start=len(doc.paragraphs)
    audit = r['curvature_audit']
    _page(doc, 'Replication curvature calibration audit')
    _figure_in_doc(doc, out, 'calibration_audit', 7,
                  'Original-script versus derivative-defined ROT2, calibrated once on '
                  'the full sample and held fixed across support designs. A shows bounds '
                  'for ln cn, ln c and retirement, scaled by 1,000 per squared year. '
                  f'B compares AR set lengths at r=0, fixed h={r["config"]["fixed_h"]:g}, '
                  'in log units per retirement. Delta is derivative minus script. These '
                  'heuristic calibrations are separate from P0–P2, not estimates of '
                  'unknown true curvature.')
    doc.add_paragraph('The unchanged application_rcp.R uses a quadratic with threshold '
                      'interactions. Its left quadratic coefficient is a₂ and its '
                      'interaction is b₂, so the right coefficient is a₂ + b₂. '
                      'The archived selection coef(...)[c(3,6)] selects a₂ and b₂ '
                      'and yields 4 max(|a₂|, |b₂|). Section 6.3’s twice-maximum absolute '
                      'second derivative instead yields 4 max(|a₂|, |a₂ + b₂|).')
    i = audit['variable_order'].index('ln_c')
    left = audit['left_quadratic_coefficients'][i][2]
    interaction = audit['interaction_quadratic_coefficient'][i]
    right = audit['right_quadratic_coefficients'][i][2]
    doc.add_paragraph(f'For ln c, a₂={left:+.10f}, b₂={interaction:+.10f}, and '
                      f'a₂+b₂={right:+.10f}. The original-script bound is '
                      f'{audit["script_rot2"][i]:.9f}; the derivative-defined bound is '
                      f'{audit["derivative_rot2"][i]:.9f}. The log difference uses '
                      'the sum of its component bounds.')
    if 'basis_equivalence' in audit:
        doc.add_paragraph('As an equivalent-basis check, independently fitted '
                          'separate-side quadratics reproduce the interacted fitted '
                          'functions on the original observed support. The maximum '
                          f'absolute fitted-function difference is {audit["basis_equivalence"]["maximum_function_difference"]:.3g}; '
                          'their derivative-defined ROT2 values agree numerically. '
                          'This verifies the functional relation, not the unknown true curvature.')
    full = audit['impact'][_designs(r)[0]]
    _table(doc, ['Outcome at r=0', 'Original-script AR set', 'Derivative-defined AR set', 'Δ total length'],
           [[label, _set_text(full[t]['script']['intervals']),
             _set_text(full[t]['derivative']['intervals']),
             ('Unbounded' if full[t]['length_change_derivative_minus_script'] is None
              else f'{full[t]["length_change_derivative_minus_script"]:+.6f}')]
            for t, label in zip(TARGETS, ('ln cn', 'ln c', 'ln c − ln cn'))],
           [1.1, 1.75, 1.85, 1.5], size=9.5)
    cases = [pair[kind] for targets in audit['impact'].values()
             for pair in targets.values() for kind in ('script', 'derivative')]
    zero = sum(_contains_zero(c['intervals']) for c in cases)
    changes = [pair['length_change_derivative_minus_script']
               for targets in audit['impact'].values() for pair in targets.values()
               if pair['length_change_derivative_minus_script'] is not None]
    doc.add_paragraph(f'Across all support designs and outcomes, {zero}/{len(cases)} '
                      'audit sets include zero. The finite derivative-minus-script '
                      f'length changes range from {min(changes):+.6f} to {max(changes):+.6f}. '
                      'The matched comparisons isolate the calibration change while '
                      'keeping the local fit and covariance fixed. Zero inclusion does '
                      'not establish an empirical zero effect.')
    doc.add_paragraph('Source: Noack and Rothe (2024), original replication archive v1, '
                      'doi:10.5281/zenodo.10724847, CC-BY-4.0; unchanged application_rcp.R. '
                      'The archived application uses ln c and retirement; this '
                      'benchmark extends it to ln cn and the within-record log difference.')
    # Keep the complete diagnosis, table and source attribution together at
    # normal reading size instead of spilling a three-line source-only page.
    for paragraph in doc.paragraphs[paragraph_start:]:
        if paragraph.style.name=='Normal' and paragraph.text:
            paragraph.paragraph_format.space_after=Pt(4)
            paragraph.paragraph_format.line_spacing=1.0
            for run in paragraph.runs:run.font.size=Pt(10)


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def render(r, d, out):
    """Write seven SVG/Cairo PNG pairs, report.docx and provenance; return Path(out)."""
    import matplotlib as mpl
    import cairosvg
    _validate(r, d)
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    figures_path = out/'figures'
    figures_path.mkdir(exist_ok=True)
    with mpl.rc_context(STYLE):
        figures = _build_figures(r, d)
        try:
            for name, fig in figures.items():
                svg = figures_path/f'{name}.svg'
                fig.savefig(svg, format='svg', metadata={'Date': None,
                            'Description': 'Original-data retirement RD; see report caption for scientific scope.'})
                cairosvg.svg2png(url=str(svg), write_to=str(svg.with_suffix('.png')),
                                output_width=PNG_WIDTH)
        finally:
            for fig in figures.values():
                fig.clear()
    _report(r, d, out)
    manifest_path = out/'run.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.exists() else {}
    manifest.update({'versions': {'python': platform.python_version(),
                     **{p: importlib.metadata.version(p) for p in
                        ('numpy', 'matplotlib', 'CairoSVG', 'python-docx', 'Pillow')}},
                     'source_sha256': d['source_sha256'],
                     'renderer_source_sha256': _sha(__file__),
                     'render_scope': 'fixed-h complete AR sets; candidate-adaptive grid profiles',
                     'output_sha256': {p.relative_to(out).as_posix(): _sha(p)
                                       for p in [out/'report.docx',
                                                 *[figures_path/f'{n}.{ext}' for n in FIGURES
                                                   for ext in ('svg', 'png')]]}})
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False),
                             encoding='utf-8')
    return out
