"""Evidence-bound affine RD figures and Word report.

The renderer consumes the public result interface. It never fits an operator,
calls a solver, changes scientific inputs, or downloads assets. Total cell
coefficients, original-coordinate curvature classes and the finite tested grid
remain explicit. SVG is canonical; Cairo rasterizes that same file for Word.
"""
from itertools import product
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import platform

import numpy as np


FIGURES = ['support', 'affine_weights', 'peano_kernels', 'bias_variance',
           'joint_regions', 'effect_map', 'coordinate_audit']
RADII = (0, 1, 2, 4)
TARGETS = ('ln_cn', 'ln_c', 'ln_c_minus_ln_cn')
SHORT = {'ln_cn': 'ln cn', 'ln_c': 'ln c', 'ln_c_minus_ln_cn': 'ln c − ln cn'}
THETA = np.round(np.arange(-.4, .401, .1), 8)
PROFILES = np.array([[.001, .002, .002], [.004, .004, .008], [.010, .010, .040]])
ANCHORS = ((0, 0, -.2, 0.), (4, 0, -.2, 0.),
           (0, 1, .2, -.1), (4, 1, .2, -.1))
AINV = np.array([[1., 0., 0.], [1., 1., 0.], [0., 0., 1.]])
BLUE, ORANGE, GREEN = '#235b77', '#ad593a', '#538579'
INK, GREY, PALE, REJECT = '#23313b', '#748087', '#dce9ed', '#c56c4e'
COMPONENT_COLORS = (BLUE, ORANGE, GREEN)
METHOD_COLORS = {'triangular': GREY, 'common': ORANGE, 'full': BLUE}
PNG_WIDTH = 2400
STYLE = {'font.family': 'Times New Roman', 'font.size': 9.5,
         'axes.titlesize': 10, 'axes.titleweight': 'bold', 'axes.labelsize': 9.5,
         'xtick.labelsize': 9, 'ytick.labelsize': 9, 'text.color': INK,
         'axes.labelcolor': INK, 'axes.edgecolor': '#a7afb3',
         'axes.spines.top': False, 'axes.spines.right': False,
         'axes.linewidth': .6, 'lines.linewidth': 1.25,
         'svg.fonttype': 'none', 'svg.hashsalt': 'fuzzy-affine-render-v1',
         'savefig.facecolor': 'white'}


def _records(container):
    return list(container.values()) if isinstance(container, dict) else list(container)


def _identity(row, fields):
    return tuple(round(float(row[k]), 8) if k.startswith('theta') else row[k]
                 for k in fields)


def _index(container, fields):
    result = {}
    for row in _records(container):
        key = _identity(row, fields)
        if key in result:
            raise ValueError(f'Duplicate evidence identity: {key}')
        result[key] = row
    return result


def _coefficient(target, theta):
    return np.array({'ln_cn': [1., 0., -theta], 'ln_c': [0., 1., -theta],
                     'ln_c_minus_ln_cn': [-1., 1., -theta]}[target])


def _segments(x):
    """Linear Peano segments, parameterized by distance from the cutoff."""
    x = np.asarray(x, float)
    for sign in (-1, 1):
        keep = sign*x > 0
        z = abs(x[keep])
        edges = np.r_[0., np.sort(z)]
        for lo, hi in zip(edges[:-1], edges[1:]):
            u, v = np.zeros(len(x)), np.zeros(len(x))
            u[keep], v[keep] = np.maximum(z-lo, 0), np.maximum(z-hi, 0)
            yield hi-lo, u, v


def _peano_area(x, q):
    q = np.asarray(q, float)
    if q.ndim == 1:
        q = q[:, None]
    area = np.zeros(q.shape[1])
    for length, left, right in _segments(x):
        u, v = left@q, right@q
        val = (abs(u)+abs(v))/2
        cross = u*v < 0
        val[cross] = (u[cross]**2+v[cross]**2)/(2*(abs(u[cross])+abs(v[cross])))
        area += length*val
    return area


def _kernel(x, q, t):
    """Signed-location kernels: left and right curvatures remain separate."""
    x, q, t = np.asarray(x), np.asarray(q), np.asarray(t)
    matrix = np.where(t[:, None] < 0,
                      (x[None, :] < 0)*np.maximum(t[:, None]-x[None, :], 0),
                      (x[None, :] > 0)*np.maximum(x[None, :]-t[:, None], 0))
    return matrix@q


def _bias_points(x, q1, q2, bounds, directions):
    """Exact directional support points, not radial h(u)*u approximations.

    Integrate sign(u.K(t))*K(t) on each linear segment. No optimisation or
    quadrature is involved, including when a directional kernel crosses zero.
    """
    directions = np.atleast_2d(directions).astype(float)
    points = np.zeros((len(directions), 2))
    for length, left, right in _segments(x):
        for j, bound in enumerate(bounds):
            u = np.array([left@q1[:, j], left@q2[:, j]])
            v = np.array([right@q1[:, j], right@q2[:, j]])
            a, b = directions@u, directions@v
            integral = np.sign(np.where(a != 0, a, b))[:, None]*(u+v)/2
            cross = a*b < 0
            fraction = a[cross]/(a[cross]-b[cross])
            before = fraction[:, None]*u+fraction[:, None]**2*(v-u)/2
            integral[cross] = np.sign(a[cross])[:, None]*(2*before-(u+v)/2)
            points += float(bound)*length*integral
    return points


class _Evidence:
    """Identity lookup and aligned support arrays; never mutates supplied JSON."""
    def __init__(self, r, d):
        json.dumps([r, d], allow_nan=False)
        self.r, self.d = r, d
        sf = ('radius', 'profile', 'target', 'theta')
        jf = ('radius', 'profile', 'theta_cn', 'theta_c')
        self.scalar = _index(r['scalar'], sf)
        self.operators = _index(d['operators'], sf)
        self.joint = _index(r['joint'], jf)
        self.geometry = _index(r['geometry'], jf)
        self.coordinate = _index(r['coordinate_audit'], sf)
        self.designs = {}
        rd, dd = _index(r['designs'], ('radius',)), _index(d['designs'], ('radius',))
        if set(rd) != {(r,) for r in RADII} or set(rd) != set(dd):
            raise ValueError('Expected matching four support designs')
        for radius in RADII:
            source = dd[radius,]
            x = np.asarray(source['support_x'], float)
            n = np.asarray(source['support_counts'], float)
            cov = np.asarray(source['nn_covariance'], float)
            support = {float(s['x']): s for s in _records(rd[radius,]['support'])}
            if (x.ndim != 1 or len(set(x)) != len(x) or set(x) != set(support)
                    or n.shape != x.shape or cov.shape != (len(x), 3, 3)
                    or np.any(n <= 0) or np.any(abs(x) <= radius)
                    or not np.array_equal(n, [support[xx]['count'] for xx in x])):
                raise ValueError('Support axes/counts disagree')
            means = np.array([[support[xx][k] for k in
                               ('mean_ln_cn', 'mean_ln_c', 'retired_rate')] for xx in x])
            if not np.allclose(cov, cov.swapaxes(1, 2), atol=1e-10) or np.linalg.eigvalsh(cov).min() < -1e-10:
                raise ValueError('Original conditional covariance must be symmetric PSD')
            self.designs[radius] = (x, n, means, cov)
        expected = set(product(RADII, range(3), TARGETS, map(float, THETA)))
        joint_expected = set(product(RADII, range(3), map(float, THETA), map(float, THETA)))
        if set(self.scalar) != expected or set(self.operators) != expected or set(self.joint) != joint_expected:
            raise ValueError('Incomplete scalar/operator or joint candidate grid')
        if set(self.geometry) != set(ANCHORS) or set(self.coordinate) != set(product((0, 4), (1,), TARGETS, (0.,))):
            raise ValueError('Missing or extra declared geometry/coordinate anchors')

    def s(self, radius, profile, target, theta):
        return self.scalar[radius, profile, target, round(float(theta), 8)]

    def q(self, radius, profile, target, theta, mode='full'):
        row = self.operators[radius, profile, target, round(float(theta), 8)]
        if mode == 'common':
            return np.asarray(row['common_weights'], float)[:, None]*_coefficient(target, theta)
        return np.asarray(row['full_weights'], float)


def _close(actual, expected, label, *, rtol=2e-5, atol=1e-7):
    if not np.allclose(actual, expected, rtol=rtol, atol=atol):
        raise ValueError(f'Inconsistent {label}')


def _check_stats(stat):
    if min(stat['se'], stat['critical'], stat['half_length']) <= 0 or stat['bias_bound'] < 0:
        raise ValueError('Invalid scalar uncertainty')
    _close(stat['half_length'], stat['se']*stat['critical'], 'scalar half-length')
    if 'accepted' in stat and abs(abs(stat['estimate'])-stat['half_length']) > 2e-6:
        if bool(stat['accepted']) != (abs(stat['estimate']) <= stat['half_length']):
            raise ValueError('Scalar zero-inclusion flag disagrees')


def _validate(e):
    """Check marks against inputs without refitting any operator or joint test."""
    largest_moment = 0.
    for (radius, profile, target, theta), row in e.scalar.items():
        x, n, means, cov = e.designs[radius]
        a = _coefficient(target, theta)
        for mode in ('triangular', 'common', 'full'):
            _check_stats(row[mode])
            if mode == 'triangular':
                if not np.any(np.isclose(row[mode]['bandwidth'], np.arange(2.25, 20.251, .5))):
                    raise ValueError('Triangular bandwidth outside the declared grid')
                continue
            q = e.q(radius, profile, target, theta, mode)
            if q.shape != (len(x), 3):
                raise ValueError('Operator does not match support axis')
            for sign in (-1, 1):
                keep = sign*x > 0
                error = max(np.max(abs(q[keep].sum(axis=0)-sign*a)),
                            np.max(abs(x[keep]@q[keep])))
                largest_moment = max(largest_moment, float(error))
                if error > 1e-7:
                    raise ValueError('Affine jump/slope moments disagree')
            variance = np.einsum('ni,nij,nj,n->', q, cov, q, 1/n)
            _close([row[mode]['estimate'], row[mode]['se'], row[mode]['bias_bound']],
                   [np.sum(q*means), math.sqrt(variance), PROFILES[profile]@_peano_area(x, q)],
                   f'{mode} scalar evidence')
    for (radius, profile, first, second), row in e.joint.items():
        x, n, means, cov = e.designs[radius]
        for mode in ('common', 'full'):
            stat = row[mode]
            pair = [e.q(radius, profile, 'ln_cn', first, mode),
                    e.q(radius, profile, 'ln_c', second, mode)]
            expected = [[np.einsum('ni,nij,nj,n->', q, cov, w, 1/n) for w in pair] for q in pair]
            _close(stat['covariance'], expected, 'joint covariance')
            _close(stat['moment'], [np.sum(q*means) for q in pair], 'joint moment')
            _close(stat['marginal_bias_bounds'],
                   [e.s(radius, profile, t, v)[mode]['bias_bound']
                    for t, v in (('ln_cn', first), ('ln_c', second))], 'joint marginal bounds')
            for prefix in ('', 'rectangle_'):
                distance, value = stat[prefix+'distance'], stat[prefix+'statistic']
                if distance < 0:
                    raise ValueError('Negative joint distance')
                _close(value, distance**2, 'joint squared distance', rtol=1e-4, atol=2e-4)
                _close(stat[prefix+'p_value_upper'], math.exp(-value/2), 'chi-square(2) reference')
                if abs(value-(-2*math.log(.05))) > 2e-4:
                    if bool(stat[prefix+'reject']) != (value > -2*math.log(.05)):
                        raise ValueError('Joint rejection flag disagrees')
            if stat['rectangle_distance'] > stat['distance']+2e-4:
                raise ValueError('Marginal rectangle cannot yield larger distance for the same pair')
    for key, row in e.coordinate.items():
        radius, profile, target, theta = key
        x, _, _, _ = e.designs[radius]
        qstar = e.q(*key)@AINV
        _close(row['weights_in_contrast_basis'], qstar, 'mapped operator')
        _close(row['coefficient_in_contrast_basis'], _coefficient(target, theta)@AINV, 'mapped coefficient')
        bounds = PROFILES[profile]
        box = np.array([bounds[0], bounds[0]+bounds[1], bounds[2]])
        _close(row['marginal_box_bounds'], box, 'induced marginal box')
        for mode in ('preserved_class', 'marginal_box'):
            _check_stats(row[mode])
        for name in ('estimate', 'se', 'bias_bound', 'critical', 'half_length'):
            _close(row['preserved_class'][name], e.s(*key)['full'][name], 'preserved coordinate class')
        _close([row['marginal_box']['estimate'], row['marginal_box']['se']],
               [row['preserved_class']['estimate'], row['preserved_class']['se']], 'same-operator estimate/SE')
        _close(row['marginal_box']['bias_bound'], box@_peano_area(x, qstar), 'marginal-box bias')
    for key, row in e.geometry.items():
        radius, profile, first, second = key
        angles = np.asarray(row['angles'])
        _close(angles, np.arange(12)*np.pi/6, 'anchor directions')
        q1, q2 = e.q(radius, profile, 'ln_cn', first), e.q(radius, profile, 'ln_c', second)
        support = [PROFILES[profile]@_peano_area(e.designs[radius][0], np.cos(t)*q1+np.sin(t)*q2) for t in angles]
        _close(row['bias_support'], support, 'shared-function support values')
        for field in ('bias_boundary', 'acceptance_boundary', 'rectangle_acceptance_boundary'):
            if field in row and np.asarray(row[field]).shape != (361, 2):
                raise ValueError('Anchor boundary must contain 361 actual two-dimensional points')
    return {'maximum_absolute_moment_error': largest_moment,
            'scalar_cases': len(e.scalar), 'joint_cases': len(e.joint)}


def _figure(rows, cols, size):
    from matplotlib.figure import Figure
    fig = Figure(figsize=size, layout='constrained')
    fig.get_layout_engine().set(w_pad=.045, h_pad=.055, wspace=.08, hspace=.09)
    return fig, np.asarray(fig.subplots(rows, cols, squeeze=False))


def _panel(ax, title, xlabel=None, ylabel=None):
    ax.set_title(title, loc='left', pad=7)
    if xlabel:
        ax.set_xlabel(xlabel)
    if ylabel:
        ax.set_ylabel(ylabel)
    ax.tick_params(length=3, width=.6)
    ax.grid(axis='y', color='#e8ecee', linewidth=.5, zorder=0)
    ax.set_axisbelow(True)


def _split_line(ax, x, y, *, gid, **kwargs):
    for sign, side in ((-1, 'left'), (1, 'right')):
        take = np.flatnonzero(sign*x > 0)
        take = take[np.argsort(x[take])]
        line, = ax.plot(x[take], y[take], **kwargs)
        line.set_gid(gid+'.'+side)


def _support_figure(e):
    fig, axes = _figure(2, 2, (6.5, 4.9))
    x, n, means, _ = e.designs[0]
    order = np.argsort(x)
    x, n, means = x[order], n[order], means[order]
    bars = axes[0, 0].bar(x, n, width=.75, color=BLUE)
    for i, bar in enumerate(bars):
        bar.set_gid(f'support.count.{i}')
    _panel(axes[0, 0], 'A  Observations per support cell', ylabel='Count')
    for ax, j, title in ((axes[0, 1], 0, 'B  Non-durable consumption'),
                         (axes[1, 0], 1, 'C  Total consumption'),
                         (axes[1, 1], 2, 'D  Retirement')):
        _split_line(ax, x, means[:, j], gid=f'support.mean.{j}', color=COMPONENT_COLORS[j], lw=1)
        dots = ax.scatter(x, means[:, j], s=9+34*n/n.max(), color=COMPONENT_COLORS[j], zorder=3)
        dots.set_gid(f'support.cells.{j}')
        _panel(ax, title, ylabel='Mean log consumption' if j < 2 else 'Retired share')
    for ax in axes.flat:
        ax.axvspan(-4, 4, color='#e9edef', zorder=-1)
        ax.axvline(0, color=GREY, ls=':', lw=.8)
        ax.set_xlabel('Years from eligibility threshold, x')
    fig.text(.5, -.015, 'Shading: cells removed at r = 4. Point area increases with cell count.',
             ha='center', fontsize=9)
    return fig


def _weights_figure(e):
    from matplotlib.lines import Line2D
    fig, axes = _figure(3, 2, (6.5, 6.9))
    for row, target in enumerate(TARGETS):
        for col, radius in enumerate((0, 4)):
            ax, x = axes[row, col], e.designs[radius][0]
            for mode, style in (('full', '-'), ('common', '--')):
                q = e.q(radius, 1, target, 0, mode)
                for j, color in enumerate(COMPONENT_COLORS):
                    _split_line(ax, x, q[:, j], gid=f'weights.r{radius}.{target}.{mode}.{j}',
                                color=color, ls=style, lw=1.25 if mode == 'full' else 1.)
            ax.axhline(0, color=GREY, lw=.6, zorder=0)
            ax.axvline(0, color=GREY, ls=':', lw=.7)
            _panel(ax, f'{chr(65+row*2+col)}  {SHORT[target]}; r = {radius}',
                   xlabel='Years from threshold, x' if row == 2 else None,
                   ylabel='Total cell coefficient q' if col == 0 else None)
    handles = [Line2D([], [], color=c, label=t) for c, t in zip(COMPONENT_COLORS, ('ln cn', 'ln c', 'D'))]
    handles += [Line2D([], [], color=INK, ls=ls, label=t) for ls, t in (('-', 'Full affine'), ('--', 'Restricted a·w'))]
    fig.legend(handles=handles, loc='outside lower center', ncol=5, frameon=False, fontsize=9)
    return fig


def _peano_figure(e):
    from matplotlib.lines import Line2D
    fig, axes = _figure(2, 3, (6.5, 5.3))
    for row, radius in enumerate((0, 4)):
        x = e.designs[radius][0]
        for col in range(3):
            ax = axes[row, col]
            for target, color, style in (('ln_cn', BLUE, '-'), ('ln_c', ORANGE, '--')):
                q = e.q(radius, 1, target, -.3)
                for sign in (-1, 1):
                    t = np.sort(np.r_[x[sign*x > 0], 0.])
                    values = PROFILES[1, col]*_kernel(x, q, t)[:, col]
                    line, = ax.plot(t, values, color=color, ls=style)
                    line.set_gid(f'peano.r{radius}.{target}.{col}.{sign}')
                ax.axhline(0, color=GREY, lw=.5)
                ax.axvline(0, color=GREY, ls=':', lw=.6)
            _panel(ax, f'{chr(65+row*3+col)}  {("ln cn", "ln c", "D")[col]}; r = {radius}',
                   xlabel='Curvature location t (years)' if row == 1 else None,
                   ylabel='Bⱼ Kⱼ(t)\n(log units / year)' if col == 0 else None)
            ax.ticklabel_format(axis='y', style='sci', scilimits=(-2, 2), useMathText=False)
    fig.legend(handles=[Line2D([], [], color=BLUE, label='ln cn − θD'),
                        Line2D([], [], color=ORANGE, ls='--', label='ln c − θD')],
               loc='outside lower center', ncol=2, frameon=False)
    return fig


def _bias_variance_figure(e):
    from matplotlib.lines import Line2D
    from matplotlib.colors import Normalize
    fig, axes = _figure(3, 2, (6.5, 7.3))
    gains = np.array([100*(1-e.s(r, p, t, v)['full']['half_length']/e.s(r, p, t, v)['common']['half_length'])
                      for r, p, t, v in product((0, 4), range(3), TARGETS, THETA)])
    norm = Normalize(vmin=min(0., float(gains.min())), vmax=max(1., float(gains.max())))
    for col, radius in enumerate((0, 4)):
        ax = axes[0, col]
        for target, marker in zip(TARGETS, ('o', 's', '^')):
            for mode in ('triangular', 'common', 'full'):
                stat = e.s(radius, 1, target, 0)[mode]
                mark = ax.scatter([stat['se']], [stat['bias_bound']], marker=marker,
                                  s=35, facecolors=METHOD_COLORS[mode], edgecolors='white', linewidths=.5)
                mark.set_gid(f'tradeoff.r{radius}.{target}.{mode}')
        _panel(ax, f'{chr(65+col)}  Precision at θ = 0; r = {radius}',
               'Sampling SE (log units)', 'Worst-case |bias|\n(log units)' if col == 0 else None)
        ax = axes[1, col]
        for mode in ('triangular', 'common', 'full'):
            values = [e.s(radius, 1, 'ln_cn', theta)[mode]['half_length'] for theta in THETA]
            line, = ax.plot(THETA, values, color=METHOD_COLORS[mode], marker='o', ms=2.8)
            line.set_gid(f'half_length.r{radius}.{mode}')
        _panel(ax, f'{chr(67+col)}  ln cn auxiliary; P1, r = {radius}',
               'Candidate θ (log units)', '95% half-length H\n(log units)' if col == 0 else None)
        ax = axes[2, col]
        values = np.array([[100*(1-e.s(radius, p, t, v)['full']['half_length']/
                                e.s(radius, p, t, v)['common']['half_length']) for v in THETA]
                           for p, t in product(range(3), TARGETS)])
        mesh = ax.pcolormesh(np.arange(10)-.5, np.arange(10)-.5, values,
                             cmap='YlGnBu', norm=norm, edgecolors='face', rasterized=False)
        mesh.set_gid(f'gain.r{radius}')
        ax.set_ylim(8.5, -.5)
        ax.set_yticks(range(9), [f'P{p} {SHORT[t]}' for p, t in product(range(3), TARGETS)], fontsize=8.5)
        ax.set_xticks((0, 4, 8), ('−0.4', '0', '0.4'))
        _panel(ax, f'{chr(69+col)}  H gain over a·w; r = {radius}', 'Candidate θ (log units)')
        ax.grid(False)
    colorbar = fig.colorbar(mesh, ax=list(axes[2]), fraction=.035, pad=.035)
    colorbar.set_label('H reduction (%)')
    colorbar.solids.set_rasterized(False)
    handles = [Line2D([], [], marker='o', color=c, label={'triangular': 'Triangular', 'common': 'Restricted', 'full': 'Full'}[m])
               for m, c in METHOD_COLORS.items()]
    handles += [Line2D([], [], marker=k, color=INK, ls='', label=SHORT[t]) for t, k in zip(TARGETS, ('o', 's', '^'))]
    fig.legend(handles=handles, loc='outside lower center', ncol=3, frameon=False, fontsize=9)
    return fig


def _boundaries(e, key):
    row, stat = e.geometry[key], e.joint[key]['full']
    fields = ('bias_boundary', 'acceptance_boundary', 'rectangle_acceptance_boundary')
    if all(f in row for f in fields):
        return tuple(np.asarray(row[f], float) for f in fields)
    radius, profile, first, second = key
    angles = np.linspace(0, 2*np.pi, 361)
    directions = np.column_stack([np.cos(angles), np.sin(angles)])
    body = _bias_points(e.designs[radius][0], e.q(radius, profile, 'ln_cn', first),
                        e.q(radius, profile, 'ln_c', second), PROFILES[profile], directions)
    cov = np.asarray(stat['covariance'])
    ellipse = math.sqrt(-2*math.log(.05))*(directions@cov)/np.sqrt(np.einsum('ni,ij,nj->n', directions, cov, directions))[:, None]
    return body, body+ellipse, np.sign(directions)*stat['marginal_bias_bounds']+ellipse


def _joint_regions_figure(e):
    from matplotlib.lines import Line2D
    fig, axes = _figure(2, 2, (6.5, 6.1))
    for ax, key, letter in zip(axes.flat, ANCHORS, 'ABCD'):
        radius, profile, first, second = key
        stat = e.joint[key]['full']
        bias, acceptance, rectangle_acceptance = _boundaries(e, key)
        bounds = np.asarray(stat['marginal_bias_bounds'])
        rectangle = bounds*np.array([[-1, -1], [1, -1], [1, 1], [-1, 1], [-1, -1]])
        patch = ax.fill(bias[:, 0], bias[:, 1], color=BLUE, alpha=.22, zorder=2)[0]
        patch.set_gid(f'joint.bias.r{radius}.p{profile}')
        for values, color, style, name in ((rectangle, ORANGE, ':', 'box'),
                                          (acceptance, BLUE, '-', 'acceptance'),
                                          (rectangle_acceptance, ORANGE, '--', 'rectangle_acceptance')):
            line, = ax.plot(values[:, 0], values[:, 1], color=color, ls=style, lw=1.2)
            line.set_gid(f'joint.{name}.r{radius}.p{profile}')
        dot = ax.scatter(*stat['moment'], marker='D', s=25, color=INK, zorder=5)
        dot.set_gid(f'joint.moment.r{radius}.p{profile}')
        ax.axhline(0, color=GREY, lw=.5)
        ax.axvline(0, color=GREY, lw=.5)
        ax.set_aspect('equal', adjustable='datalim')
        _panel(ax, f'{letter}  r = {radius}, P{profile}; θ = ({first:g}, {second:g})\n'
                   f'p shared = {stat["p_value_upper"]:.4f}; box = {stat["rectangle_p_value_upper"]:.4f}',
               'Auxiliary moment m₁ (ln cn units)', 'Auxiliary moment m₂\n(ln c units)')
        ax.margins(.12)
    handles = [Line2D([], [], color=BLUE, lw=5, alpha=.35, label='Shared bias body'),
               Line2D([], [], color=ORANGE, ls=':', label='Marginal bias box'),
               Line2D([], [], color=BLUE, label='Shared acceptance'),
               Line2D([], [], color=ORANGE, ls='--', label='Box acceptance'),
               Line2D([], [], color=INK, marker='D', ls='', label='Observed m')]
    fig.legend(handles=handles, loc='outside lower center', ncol=3, frameon=False, fontsize=9)
    return fig


def _effect_map_figure(e):
    from matplotlib.collections import PolyCollection
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    fig, axes = _figure(2, 3, (6.5, 5.45))
    for row, radius in enumerate((0, 4)):
        for col, profile in enumerate(range(3)):
            ax = axes[row, col]
            for mode, upper in (('full', False), ('common', True)):
                polygons, decisions, changed = [], [], []
                for first, second in product(THETA, THETA):
                    stat = e.joint[radius, profile, float(first), float(second)][mode]
                    cx, cy, h = second, first, .041
                    polygons.append([(cx-h, cy+h), (cx+h, cy+h), (cx+h, cy-h)] if upper else
                                    [(cx-h, cy+h), (cx+h, cy-h), (cx-h, cy-h)])
                    decisions.append(bool(stat['reject']))
                    if bool(stat['reject']) != bool(stat['rectangle_reject']):
                        changed.append((cx+(.014 if upper else -.014), cy+(.014 if upper else -.014)))
                marks = PolyCollection(polygons, facecolors=[REJECT if t else PALE for t in decisions],
                                       edgecolors='white', linewidths=.3, rasterized=False)
                marks.set_gid(f'decisions.r{radius}.p{profile}.{mode}')
                ax.add_collection(marks)
                if changed:
                    dots = ax.scatter(*np.asarray(changed).T, s=5, c=INK, zorder=4)
                    dots.set_gid(f'box_change.r{radius}.p{profile}.{mode}')
            ax.set_xlim(-.46, .46)
            ax.set_ylim(-.46, .46)
            ax.set_aspect('equal')
            ax.set_xticks((-.4, 0, .4))
            ax.set_yticks((-.4, 0, .4))
            _panel(ax, f'{chr(65+row*3+col)}  P{profile}; r = {radius}',
                   'θc (log units)' if row == 1 else None,
                   'θcn (log units)' if col == 0 else None)
            ax.grid(False)
    handles = [Patch(color=PALE, label='Not rejected'), Patch(color=REJECT, label='Rejected at 5%'),
               Line2D([], [], color=INK, marker='.', ls='', label='Box decision differs')]
    fig.legend(handles=handles, loc='outside lower center', ncol=3, frameon=False, fontsize=9,
               title='Node halves: lower-left full; upper-right restricted\nOnly 9 × 9 tested pairs', title_fontsize=9)
    return fig


def _coordinate_figure(e):
    from matplotlib.patches import Polygon, Rectangle
    from matplotlib.lines import Line2D
    fig, axes = _figure(2, 2, (6.5, 5.25))
    ax = axes[0, 0]
    b0, b1 = PROFILES[1, :2]*1000
    preserved = np.array([[-b0, -b1+b0], [b0, -b1-b0], [b0, b1-b0], [-b0, b1+b0]])
    coupled = Polygon(preserved, facecolor=BLUE, alpha=.23, edgecolor=BLUE)
    coupled.set_gid('coordinate.coupled_class')
    ax.add_patch(coupled)
    box = Rectangle((-b0, -b0-b1), 2*b0, 2*(b0+b1), facecolor='none', edgecolor=ORANGE, ls='--')
    box.set_gid('coordinate.marginal_box')
    ax.add_patch(box)
    ax.set_xlim(-1.35*b0, 1.35*b0)
    ax.set_ylim(-1.2*(b0+b1), 1.2*(b0+b1))
    _panel(ax, 'A  Original class in contrast coordinates', 'g₁ = (ln cn)″', 'g₂ = (ln c − ln cn)″')
    ax.text(.02, .02, 'Curvatures × 10³ (log units / year²)', transform=ax.transAxes, fontsize=8.5)
    ax = axes[0, 1]
    values = np.array([e.coordinate[0, 1, target, 0.]['coefficient_in_contrast_basis'] for target in TARGETS])
    mesh = ax.pcolormesh(np.arange(4)-.5, np.arange(4)-.5, values, cmap='RdBu', vmin=-1, vmax=1,
                         edgecolors='white', linewidth=.8, rasterized=False)
    mesh.set_gid('coordinate.coefficients')
    for row, col in product(range(3), repeat=2):
        ax.text(col, row, f'{values[row, col]:g}', ha='center', va='center',
                color='white' if abs(values[row, col]) > .5 else INK, fontsize=11)
    ax.set_xticks(range(3), ('ln cn', 'ln c −\nln cn', 'D'))
    ax.set_yticks(range(3), [SHORT[t] for t in TARGETS], fontsize=9)
    ax.set_ylim(2.5, -.5)
    _panel(ax, 'B  Mapped target coefficients, θ = 0')
    ax.grid(False)
    for col, radius in enumerate((0, 4)):
        ax = axes[1, col]
        for i, target in enumerate(TARGETS):
            record = e.coordinate[radius, 1, target, 0.]
            left, right = (record[m]['half_length'] for m in ('preserved_class', 'marginal_box'))
            line, = ax.plot([left, right], [i, i], color='#bac2c6')
            line.set_gid(f'coordinate.link.r{radius}.{target}')
            for mode, value, color, marker in (('preserved_class', left, BLUE, 'o'), ('marginal_box', right, ORANGE, 's')):
                dots = ax.scatter([value], [i], color=color, marker=marker, s=30, zorder=3)
                dots.set_gid(f'coordinate.H.r{radius}.{target}.{mode}')
            ax.annotate(f'+{100*(right/left-1):.1f}%', (right, i), xytext=(5, 0),
                        textcoords='offset points', va='center', fontsize=8.8)
        ax.set_yticks(range(3), [SHORT[t] for t in TARGETS], fontsize=9)
        ax.set_ylim(2.5, -.5)
        ax.margins(x=.24)
        _panel(ax, f'{chr(67+col)}  Same operator; P1, r = {radius}', '95% half-length H (log units)')
    fig.legend(handles=[Line2D([], [], color=BLUE, marker='o', ls='', label='Preserved coupled class'),
                        Line2D([], [], color=ORANGE, marker='s', ls='', label='Marginal box only')],
               loc='outside lower center', ncol=2, frameon=False, fontsize=9)
    return fig


def _build_figures(e):
    return dict(zip(FIGURES, [f(e) for f in (_support_figure, _weights_figure, _peano_figure,
                                            _bias_variance_figure, _joint_regions_figure,
                                            _effect_map_figure, _coordinate_figure)]))


def _number(value, digits=5):
    if isinstance(value, (bool, np.bool_)):
        return 'Yes' if value else 'No'
    if isinstance(value, (int, np.integer)):
        return f'{value:,}'
    return f'{value:.{digits}f}'


def _case_label(key):
    radius, profile, target, theta = key
    return f'r={radius}, P{profile}, {SHORT[target]}, θ={theta:g}'


def _summaries(e):
    keys = sorted(e.scalar)
    gains = np.array([100*(1-e.scalar[k]['full']['half_length']/e.scalar[k]['common']['half_length']) for k in keys])
    triangular = np.array([100*(1-e.scalar[k]['full']['half_length']/e.scalar[k]['triangular']['half_length']) for k in keys])
    changes = {mode: sum(bool(row[mode]['reject']) != bool(row[mode]['rectangle_reject'])
                         for row in e.joint.values()) for mode in ('common', 'full')}
    zero = {(radius, profile, mode): not bool(e.joint[radius, profile, 0., 0.][mode]['reject'])
            for radius, profile, mode in product(RADII, range(3), ('common', 'full'))}
    return {'keys': keys, 'gains': gains, 'triangular_gains': triangular,
            'best': keys[int(np.argmax(gains))], 'changes': changes,
            'zero_pair_accepted': sum(zero.values()), 'zero_pair_total': len(zero)}


def _setup_document():
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.top_margin, section.bottom_margin = Inches(.65), Inches(.65)
    section.left_margin, section.right_margin = Inches(1.05), Inches(1.05)
    section.header_distance, section.footer_distance = Inches(.25), Inches(.28)
    for name in ('Normal', 'Title', 'Subtitle', 'Heading 1', 'Heading 2', 'Caption'):
        style = doc.styles[name]
        style.font.name = 'Times New Roman'
        style.font.color.rgb = RGBColor.from_string('000000' if name != 'Normal' else '23313B')
        style.font.size = Pt({'Title': 23, 'Subtitle': 12, 'Heading 1': 15,
                              'Heading 2': 11.5, 'Caption': 10}.get(name, 10.5))
        style.font.bold = name.startswith('Heading') or name == 'Title'
        style.font.italic = False
        rpr = style.element.get_or_add_rPr()
        fonts = rpr.find(qn('w:rFonts'))
        if fonts is None:
            fonts = OxmlElement('w:rFonts')
            rpr.insert(0, fonts)
        for attr in list(fonts.attrib):
            if 'theme' in attr.lower():
                del fonts.attrib[attr]
        for field in ('ascii', 'hAnsi', 'eastAsia', 'cs'):
            fonts.set(qn('w:'+field), 'Times New Roman')
        ppr = style.element.find(qn('w:pPr'))
        if ppr is not None:
            for border in list(ppr.findall(qn('w:pBdr'))):
                ppr.remove(border)
        pf = style.paragraph_format
        pf.space_before, pf.space_after = Pt(0), Pt(7)
        pf.line_spacing = 1.08
        if name.startswith('Heading'):
            pf.keep_with_next = True
    header = section.header.paragraphs[0]
    header.text = 'Affine fuzzy RD  /  Research evidence'
    header.style = doc.styles['Normal']
    for run in header.runs:
        run.font.size = Pt(8)
        run.font.color.rgb = RGBColor.from_string('748087')
    footer = section.footer.paragraphs[0]
    footer.alignment = 2
    run = footer.add_run('Affine-operator study  ·  ')
    run.font.size = Pt(8)
    field = OxmlElement('w:fldSimple')
    field.set(qn('w:instr'), 'PAGE')
    footer._p.append(field)
    return doc


def _table(doc, headers, rows, widths=None, font=9.5):
    from docx.shared import Inches, Pt, RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    if widths is None:
        widths = [6.35/len(headers)]*len(headers)
    table = doc.add_table(rows=1, cols=len(headers))
    table.autofit = False
    borders = OxmlElement('w:tblBorders')
    for name in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        edge = OxmlElement('w:'+name)
        for key, value in (('val', 'single'), ('sz', '4'), ('color', 'D9D9D9')):
            edge.set(qn('w:'+key), value)
        borders.append(edge)
    table._tbl.tblPr.append(borders)
    for col, width in zip(table.columns, widths):
        col.width = Inches(width)
    for cell, text in zip(table.rows[0].cells, headers):
        cell.text = str(text)
    for values in rows:
        for cell, text in zip(table.add_row().cells, values):
            cell.text = str(text)
    for i, row in enumerate(table.rows):
        trpr = row._tr.get_or_add_trPr()
        trpr.append(OxmlElement('w:cantSplit'))
        if i == 0:
            trpr.append(OxmlElement('w:tblHeader'))
        for cell, width in zip(row.cells, widths):
            cell.width = Inches(width)
            if i == 0 or i % 2 == 0:
                shade = OxmlElement('w:shd')
                shade.set(qn('w:fill'), 'E7EEF1' if i == 0 else 'F5F7F8')
                cell._tc.get_or_add_tcPr().append(shade)
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(3)
                paragraph.paragraph_format.space_before = Pt(3)
                paragraph.paragraph_format.line_spacing = 1.
                for run in paragraph.runs:
                    run.font.size = Pt(font)
                    run.font.name = 'Times New Roman'
                    run.font.bold = i == 0
                    run.font.color.rgb = RGBColor.from_string('23313B')
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return table


def _image(doc, out, name, caption, width=6.2):
    from docx.shared import Inches, Pt
    p = doc.add_paragraph()
    p.alignment = 1
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(out/'figures'/f'{name}.png'), width=Inches(width))
    doc.add_paragraph(caption, style='Caption')


def _page(doc, title):
    doc.add_page_break()
    doc.add_heading(title, level=1)


def _report(e, out, checks, versions):
    """Twelve purposeful pages; all empirical statements are computed here."""
    from docx.shared import Pt
    doc, summary = _setup_document(), _summaries(e)
    audit = e.r['audit']
    best = summary['best']
    win = e.scalar[best]
    doc.add_paragraph('Multivariate affine inference\nat a retirement threshold', style='Title')
    doc.add_paragraph('Precision and joint bias geometry under coordinate changes', style='Subtitle')
    doc.add_paragraph(
        f'The analysis compares {len(e.scalar):,} scalar cases and {len(e.joint):,} joint null pairs '
        f'on four observed-support designs. The full affine class reduces H relative to its '
        f'restricted a·w comparator by a median {np.median(summary["gains"]):.2f}% '
        f'(range {summary["gains"].min():.2f}% to {summary["gains"].max():.2f}%). '
        f'The largest computed gain occurs at {_case_label(best)}: '
        f'H changes from {win["common"]["half_length"]:.6f} to {win["full"]["half_length"]:.6f} log units.')
    doc.add_paragraph(
        f'For the same submitted operator pair, replacing the shared-function bias body by its '
        f'marginal rectangle changes {summary["changes"]["full"]} of {len(e.joint)} full-affine '
        f'5% reference decisions and {summary["changes"]["common"]} restricted decisions. '
        f'The zero pair (θcn, θc) = (0, 0) is not rejected in '
        f'{summary["zero_pair_accepted"]} of {summary["zero_pair_total"]} radius/profile/method comparisons. '
        'These are tested nulls with estimated Gaussian reference uncertainty; they do not establish a zero retirement effect.')
    doc.add_heading('Sample and inferential scope', level=2)
    _table(doc, ('Audit item', 'Observed value'), [
        ('Raw records', _number(audit['original_rows'])),
        ('Required-variable analysis records', _number(audit['analysis_rows'])),
        ('Required missing / nonpositive consumption excluded', _number(audit['excluded_required_missing_or_nonpositive'])),
        ('Observations exactly at the threshold', _number(audit['cutoff_observations'])),
        ('Survey years (context only)', ', '.join(map(str, audit['survey_years']))),
        ('Unused food: missing / nonpositive', f'{audit["unused_food_missing"]:,} / {audit["unused_food_nonpositive"]:,}')],
        widths=(4.65, 1.7), font=10)
    doc.add_paragraph(
        'Curvature profiles are sensitivity assumptions in the original response coordinates. '
        'The covariance estimate uses local linear nearest-neighbour residuals with at least five other observations '
        'and all distance ties on the discrete support. '
        'The scalar folded-normal reference and the joint conservative χ²₂ reference use estimated covariance. '
        'Neither is a finite-sample exact coverage claim. The 9 × 9 grid does not describe the full continuous parameter plane.')

    _page(doc, '1  Observed support and design changes')
    _image(doc, out, 'support',
           'Figure 1. Original analysis support. Counts and conditional means use the valid consumption/retirement sample; '
           'consumption is in natural logs and retirement is a share. Shading marks |x| ≤ 4, removed in the r = 4 design. '
           'Line segments join observed cells within each side only; point area increases with count.')
    rows = []
    for radius in RADII:
        x, n, _, _ = e.designs[radius]
        rows.append((radius, _number(int(n.sum())), len(x), _number(int(n[x < 0].sum())),
                     _number(int(n[x > 0].sum())), f'{x.min():g} to {x.max():g}'))
    _table(doc, ('r', 'Rows', 'Cells', 'Left rows', 'Right rows', 'Support (years)'), rows,
           widths=(.35, .85, .6, 1.05, 1.05, 2.45))
    doc.add_paragraph(
        'The radius removes all cells satisfying |x| ≤ r, before covariance and operator construction. '
        'The response order throughout is (ln cn, ln c, D). No individual identifiers, survey weights or artificial '
        'clusters are introduced. The conditional covariance is for original observations; cell-mean variance divides it by nₓ once.')

    _page(doc, '2  Affine response coefficients')
    _image(doc, out, 'affine_weights',
           'Figure 2. Total cell coefficients at θ = 0, P1, for all three targets and r = 0/4. '
           'Solid lines are full affine q; dashed lines are restricted q = a·w. Colors distinguish the three responses. '
           'Coefficients multiply cell means; per-observation coefficients are qₓ/nₓ. Components with aⱼ = 0 remain available '
           'as auxiliary responses under the same zero jump/slope moments.')
    doc.add_paragraph(
        'For every response component, the full operator reproduces its target jump and annihilates side-specific slopes. '
        'The restriction qₓ = a wₓ uses one scalar w within each statistic, not one universal w across targets or θ. '
        'A component with zero target jump can still reduce sampling uncertainty through the cross-response covariance. '
        'Its curvature contribution remains charged in the worst-case bias.')

    _page(doc, '3  Operator checks and numerical precision')
    doc.add_paragraph(
        'The table compares actual submitted operators at the weight-figure anchors. H = s·cv₉₅(B/s); '
        'the critical value is defined by Pr{|N(B/s,1)| ≤ cv₉₅} = 0.95. '
        f'The renderer independently evaluates means, variance and exact piecewise-linear Peano areas. '
        f'The largest absolute jump/slope moment residual is {checks["maximum_absolute_moment_error"]:.3e}.')
    rows = []
    for radius, target in product((0, 4), TARGETS):
        row = e.s(radius, 1, target, 0)
        rows.append((radius, SHORT[target], *[f'{row[m][k]:.5f}' for k in ('se', 'bias_bound', 'half_length') for m in ('common', 'full')]))
    _table(doc, ('r', 'Target', 's: a·w', 's: full', 'B: a·w', 'B: full', 'H: a·w', 'H: full'), rows,
           widths=(.3, 1.2, .8, .8, .8, .8, .8, .85), font=9)
    doc.add_heading('Auxiliary components at aⱼ = 0', level=2)
    rows = []
    for radius, target in product((0, 4), TARGETS):
        q = e.q(radius, 1, target, 0)
        a = _coefficient(target, 0)
        indices = np.flatnonzero(a == 0)
        rows.append((radius, SHORT[target], ', '.join(('ln cn', 'ln c', 'D')[j] for j in indices),
                     ' / '.join(f'{np.linalg.norm(q[:, j]):.6f}' for j in indices)))
    _table(doc, ('r', 'Target', 'Zero-jump response', 'Full cell-coefficient ℓ₂ norm'), rows,
           widths=(.35, 1.4, 1.8, 2.8))
    gaps = [row[m]['numerical_gap'] for row in e.scalar.values() for m in ('common', 'full') if 'numerical_gap' in row[m]]
    if gaps:
        doc.add_paragraph(f'The supplied common/full numerical optimality gaps range from {min(gaps):.3e} '
                          f'to {max(gaps):.3e}. These floating-point diagnostics are evidence about numerical optimisation, '
                          'not rigorous mathematical enclosures. No operator is re-optimised by the renderer.')
    _table(doc, ('Profile', 'Bcn', 'Bc', 'BD'),
           [(f'P{p}', *[f'{b:.3f}' for b in bounds]) for p, bounds in enumerate(PROFILES)],
           widths=(1.1, 1.75, 1.75, 1.75), font=10)
    doc.add_paragraph('Bounds have units of response units per year². They constrain the three original functions '
                      'separately on each side; intercepts and slopes are unrestricted. They do not estimate unknown true curvature.')

    _page(doc, '4  Peano kernels and shared functions')
    _image(doc, out, 'peano_kernels',
           'Figure 3. Full-operator component kernels at θ = −0.3, P1, r = 0/4. '
           'Rows select the support design; columns select the original curvature function. '
           'The two line styles correspond to the ln cn and ln c auxiliary statistics. '
           'The three component functions are distinct, but each is shared across the two statistics. '
           'The integral of the absolute displayed curve is that component’s worst-case bias contribution.')
    rows = []
    for radius, target in product((0, 4), ('ln_cn', 'ln_c')):
        contribution = PROFILES[1]*_peano_area(e.designs[radius][0], e.q(radius, 1, target, -.3))
        rows.append((radius, SHORT[target], *[f'{v:.6f}' for v in contribution], f'{sum(contribution):.6f}'))
    _table(doc, ('r', 'Statistic', 'ln cn part', 'ln c part', 'D part', 'Total B'), rows,
           widths=(.35, 1.3, 1.2, 1.2, 1.15, 1.15), font=9)
    doc.add_paragraph('On each support interval the Peano kernel is linear. Its absolute integral includes any zero crossing '
                      'inside that interval. Joint support in direction u is Σⱼ Bⱼ∫|u₁K₁ⱼ(t)+u₂K₂ⱼ(t)|dt. '
                      'It is generally smaller than summing separately maximised marginal biases in that direction.')

    _page(doc, '5  Bias, variance and interval half-length')
    _image(doc, out, 'bias_variance',
           'Figure 4. A/B: actual (sampling SE, bias bound) at θ = 0, P1, all three targets. '
           'C/D: ln cn auxiliary H over the nine θ candidates at P1. '
           'E/F: percentage reduction 100(1 − Hfull/Hrestricted) over every target/profile/θ at r = 0/4. '
           'The triangular comparator selects h from 2.25, 2.75, …, 20.25 under the stated rank/concentration filter. '
           'Line segments in C/D guide the eye between tested candidates.')
    doc.add_paragraph(
        f'Across all {len(e.scalar)} cases the median H reduction against the selected triangular comparator is '
        f'{np.median(summary["triangular_gains"]):.2f}%, with range '
        f'{summary["triangular_gains"].min():.2f}% to {summary["triangular_gains"].max():.2f}%. '
        'Precision must be evaluated through H, since a lower sampling SE can be offset by a larger curvature bias. '
        'The plotted full and restricted operators are the submitted near-optimal solutions, including any permissible numerical near-tie.')

    _page(doc, '6  Candidate-grid precision and acceptance')
    doc.add_paragraph('Each row aggregates the nine θ candidates for one radius/target at P1. '
                      'The gain range records observed candidate-grid selections. The bandwidth range does not assert '
                      'continuous-bandwidth optimisation or replicate a continuous selection method.')
    rows = []
    for radius, target in product(RADII, TARGETS):
        cases = [e.s(radius, 1, target, theta) for theta in THETA]
        gain = [100*(1-c['full']['half_length']/c['common']['half_length']) for c in cases]
        tri = [100*(1-c['full']['half_length']/c['triangular']['half_length']) for c in cases]
        hs = [c['triangular']['bandwidth'] for c in cases]
        accepted = [sum(bool(c[m]['accepted']) for c in cases) for m in ('triangular', 'common', 'full')]
        rows.append((radius, SHORT[target], f'{min(gain):.2f}–{max(gain):.2f}',
                     f'{min(tri):.2f}–{max(tri):.2f}', f'{min(hs):g}–{max(hs):g}', '/'.join(map(str, accepted))))
    _table(doc, ('r', 'Target', 'H gain vs\na·w (%)', 'H gain vs\ntri. (%)', 'Selected h\n(years)', 'Zero in interval\ntri./a·w/full'),
           rows, widths=(.3, 1.2, 1.15, 1.15, .9, 1.65), font=9)
    doc.add_heading('What acceptance means', level=2)
    doc.add_paragraph('At a specified θ, the scalar object is an auxiliary-jump interval [m − H, m + H]. '
                      'Zero inclusion tests that θ only. The nine acceptance flags are not an interpolated global confidence set. '
                      'All full/common comparisons use the same support, covariance estimate and original-coordinate curvature profile within a case.')
    doc.add_paragraph('The full class contains the restricted class, which contains each feasible triangular operator. '
                      'This nesting concerns the scalar objective H. It does not imply that optimising one statistic yields '
                      'uniformly more joint rejections than another pair of optimised statistics: moments and covariance change with the operator.')
    concentrations = [row['triangular']['maximum_individual_weight_share'] for row in e.scalar.values()
                      if 'maximum_individual_weight_share' in row['triangular']]
    if concentrations:
        doc.add_paragraph(f'The largest supplied selected-triangular individual squared-weight share is '
                          f'{max(concentrations):.6f}, against the declared strict limit 0.075. '
                          'This condition is a baseline eligibility diagnostic, not an exact-coverage guarantee.')

    _page(doc, '7  Joint geometry in auxiliary residual space')
    _image(doc, out, 'joint_regions',
           'Figure 5. Four declared full-affine anchors in auxiliary moment/residual space (m₁, m₂). '
           'The shared bias body is shaded; the marginal bias rectangle is dotted. '
           'Solid/dashed outer boundaries add the same sampling ellipse {e: e′V⁻¹e ≤ χ²₂,0.95} '
           'to the shared body/rectangle. The diamond is the observed auxiliary vector. '
           'These are residual-space acceptance regions, not confidence sets in the θ plane. Sampling covariance is estimated by NN.')
    rows = []
    for key in ANCHORS:
        r, p, first, second = key
        s = e.joint[key]['full']
        rows.append((f'r{r} P{p}', f'({first:g}, {second:g})', f'{s["statistic"]:.4f}',
                     f'{s["p_value_upper"]:.5f}', f'{s["rectangle_p_value_upper"]:.5f}', _number(s['reject'])))
    _table(doc, ('Design', '(θcn, θc)', 'T shared', 'p shared', 'p box', 'Reject shared'), rows,
           widths=(.7, 1.2, 1.05, 1.1, 1.1, 1.2), font=9)

    _page(doc, '8  Joint reference calculations')
    doc.add_paragraph('For each operator pair, m contains its two auxiliary estimates and V retains all cross-response '
                      'and cross-statistic sampling covariance. The shared bias body is generated by the same three '
                      'curvature functions for both statistics. Its directional support is not a radial boundary distance. '
                      'The displayed boundary uses actual support points; multiplying a support value by its direction would generally draw the wrong set.')
    doc.add_paragraph('The supplied joint distance is d = minᵦ∈B √((m − b)′V⁻¹(m − b)); T = d² and '
                      'p upper = exp(−T/2) under the specified χ²₂ reference. Adding the sampling ellipse to B gives '
                      'the acceptance region shown in Figure 5. Conditional on a valid bias class and Gaussian covariance '
                      'reference, this construction is conservative. Estimated NN covariance and asymptotic Gaussian approximation '
                      'prevent interpreting it as finite-sample exact coverage.')
    rows = []
    for key in ANCHORS:
        r, p, first, second = key
        for mode in ('common', 'full'):
            stat = e.joint[key][mode]
            rows.append((f'r{r} P{p}', mode, f'{stat["moment"][0]:.5f}', f'{stat["moment"][1]:.5f}',
                         f'{stat["distance"]:.5f}', f'{stat["rectangle_distance"]:.5f}',
                         f'{stat["p_value_upper"]:.5f}', f'{stat["rectangle_p_value_upper"]:.5f}'))
    _table(doc, ('Design', 'Operator', 'm₁', 'm₂', 'd shared', 'd box', 'p shared', 'p box'), rows,
           widths=(.65, .8, .82, .82, .82, .82, .82, .8), font=9)
    doc.add_paragraph('Within a fixed pair, the shared body is contained in the marginal rectangle. The rectangle '
                      'therefore cannot increase distance or create an additional rejection beyond the shared-body test. '
                      'This containment comparison holds with m and V fixed. Comparing full with restricted operators '
                      'changes those quantities and does not carry that ordering.')
    doc.add_heading('Covariance at the displayed anchors', level=2)
    rows = []
    for key in ANCHORS:
        cov = np.asarray(e.joint[key]['full']['covariance'])
        rows.append((f'r{key[0]} P{key[1]}', f'{cov[0, 0]:.7f}', f'{cov[0, 1]:.7f}',
                     f'{cov[1, 1]:.7f}', f'{cov[0, 1]/math.sqrt(cov[0, 0]*cov[1, 1]):.4f}'))
    _table(doc, ('Design', 'V₁₁', 'V₁₂', 'V₂₂', 'Correlation'), rows,
           widths=(.85, 1.35, 1.35, 1.35, 1.45), font=9.5)

    _page(doc, '9  Decisions on the finite tested grid')
    _image(doc, out, 'effect_map',
           'Figure 6. The 9 × 9 tested pairs at r = 0/4 under P0–P2. At each separated node, '
           'the lower-left triangle reports the full shared-body decision and the upper-right reports the restricted '
           'shared-body decision. A black dot in the relevant half means that its marginal-box decision differs. '
           'Orange denotes 5% rejection, pale blue non-rejection. Empty gaps are untested, not interpolation.')
    rows = []
    for radius, profile in product((0, 4), range(3)):
        cells = [e.joint[radius, profile, float(a), float(b)] for a, b in product(THETA, THETA)]
        values = [sum(bool(s[m][prefix+'reject']) for s in cells)
                  for m, prefix in product(('full', 'common'), ('', 'rectangle_'))]
        changes = [sum(bool(s[m]['reject']) != bool(s[m]['rectangle_reject']) for s in cells)
                   for m in ('full', 'common')]
        rows.append((radius, f'P{profile}', *values, '/'.join(map(str, changes))))
    _table(doc, ('r', 'Profile', 'Full shared', 'Full box', 'a·w shared', 'a·w box', 'Changed\nfull/a·w'), rows,
           widths=(.3, .6, 1.05, 1.05, 1.05, 1.05, 1.25), font=9)
    doc.add_paragraph('Counts are out of 81 tested pairs per row. Acceptance at a node does not prove a null effect; '
                      'rejection and non-rejection on this bounded grid do not determine the shape or tails of a continuous confidence set.')

    _page(doc, '10  Coordinate changes and the function class')
    _image(doc, out, 'coordinate_audit',
           'Figure 7. Same-operator audit at θ = 0, P1. A: the original curvature class expressed as '
           '|g₁| ≤ Bcn and |g₁ + g₂| ≤ Bc (shaded parallelogram); its marginal rectangle drops coupling. '
           'The separate D bound is unchanged. B: target coefficients in (ln cn, ln c − ln cn, D). '
           'C/D: H for the preserved class and for the looser marginal box; annotations are percentage increases, '
           'with the submitted full operator held fixed.')
    rows = []
    for radius, target in product((0, 4), TARGETS):
        row = e.coordinate[radius, 1, target, 0.]
        a, b = row['preserved_class'], row['marginal_box']
        rows.append((radius, SHORT[target], f'{a["bias_bound"]:.5f}', f'{b["bias_bound"]:.5f}',
                     f'{a["half_length"]:.5f}', f'{b["half_length"]:.5f}', f'{100*(b["half_length"]/a["half_length"]-1):.2f}'))
    _table(doc, ('r', 'Target', 'B coupled', 'B box', 'H coupled', 'H box', 'H rise (%)'), rows,
           widths=(.3, 1.25, .95, .95, 1., 1., .9), font=9)
    doc.add_paragraph('With Z* = A Z, each row coefficient maps as q* = q A⁻¹ = (q₁ + q₂, q₂, q₃). '
                      'The statistic and sampling SE are unchanged. Keeping only induced bounds '
                      '(Bcn, Bcn + Bc, BD) replaces the coupled original class by a larger class; '
                      'any resulting increase in bias or H is a changed smoothness assumption, not a failure of coordinate invariance.')

    _page(doc, '11  Interpretation, sources and reproduction')
    doc.add_heading('Research interpretation', level=2)
    doc.add_paragraph(
        f'The largest observed full-versus-restricted precision gain is {summary["gains"].max():.2f}% at '
        f'{_case_label(best)}. It is a comparison of two submitted feasible operator classes under the same '
        'curvature assumption and covariance estimate. Auxiliary responses enter through admissible zero jump/slope '
        'components and cross-response covariance. Their use is not an exclusion restriction asserting those outcomes are unaffected by retirement.')
    doc.add_paragraph(
        f'The shared-function calculation changes {summary["changes"]["full"]} full and '
        f'{summary["changes"]["common"]} restricted reference decisions relative to the respective marginal boxes over '
        f'{len(e.joint)} null pairs. This empirical difference concerns the actual joint bias geometry. '
        'It is separate from the precision gain of the full scalar class. Support removal and profile changes '
        'are sensitivity analyses with their own submitted operators, not randomised changes in the population.')
    doc.add_paragraph('A causal interpretation of the retirement threshold requires the source design’s identification '
                      'assumptions as well as appropriate independence, smoothness and local approximation conditions. '
                      'Discrete support, NN covariance estimation and the finite candidate grid remain material limits. '
                      'No global adaptive confidence-set or finite-sample exactness claim is made.')
    doc.add_heading('Source attribution and method relationship', level=2)
    doc.add_paragraph('Source data and application context: Noack and Rothe, bias-aware inference in fuzzy regression '
                      'discontinuity designs; original replication archive v1, doi:10.5281/zenodo.10724847, CC-BY-4.0. '
                      'The supplied paper and unchanged application code anchor the data and original retirement application. '
                      'The full multivariate affine search, shared-function joint bias geometry and coordinate-class audit '
                      'are the present research extension. The supplied Section 6.3 application does not itself claim these new results.')
    doc.add_heading('Exact inputs and actual software', level=2)
    _table(doc, ('Original material', 'SHA256'),
           [(name, digest) for name, digest in sorted(e.d['source_sha256'].items())],
           widths=(2., 4.35), font=8.5)
    doc.add_paragraph('Software: '+ '; '.join(f'{k} {v}' for k, v in versions.items())+'.')
    doc.add_paragraph('The caller supplies results.json, diagnostics.json and the portable analysis.py replay bundle. '
                      'This renderer reads the supplied objects, verifies plotted quantities and writes seven editable '
                      'SVGs, matching Cairo PNGs, this report and rendering provenance. It neither re-solves the scientific '
                      'problem nor modifies the input JSON or raw sources. The caller’s command and existing run metadata are preserved.')
    for paragraph in doc.paragraphs:
        if paragraph.style.name == 'Caption':
            paragraph.paragraph_format.line_spacing = 1.
            paragraph.paragraph_format.space_after = Pt(6)
    doc.save(out/'report.docx')


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def render(r, d, out):
    """Write seven actual SVG/PNG pairs and report.docx; return resolved Path(out)."""
    import matplotlib as mpl
    import cairosvg
    evidence = _Evidence(r, d)
    checks = _validate(evidence)
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    figure_path = out/'figures'
    figure_path.mkdir(exist_ok=True)
    with mpl.rc_context(STYLE):
        figures = _build_figures(evidence)
        try:
            for name, fig in figures.items():
                svg = figure_path/f'{name}.svg'
                fig.savefig(svg, format='svg', bbox_inches='tight', pad_inches=.05,
                            metadata={'Date': None, 'Description':
                                      'Affine fuzzy RD; submitted numerical operators; scope and units in the report caption.'})
                cairosvg.svg2png(url=str(svg), write_to=str(svg.with_suffix('.png')), output_width=PNG_WIDTH)
        finally:
            for fig in figures.values():
                fig.clear()
    versions = {'python': platform.python_version(),
                **{p: importlib.metadata.version(p) for p in ('numpy', 'matplotlib', 'CairoSVG', 'python-docx', 'Pillow')}}
    _report(evidence, out, checks, versions)
    manifest_path = out/'run.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.exists() else {}
    manifest.update({'versions': {**manifest.get('versions', {}), **versions},
                     'source_sha256': dict(d['source_sha256']),
                     'renderer_source_sha256': _sha(__file__),
                     'render_input_sha256': {name: hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                                allow_nan=False, separators=(',', ':')).encode('utf-8')).hexdigest()
                                             for name, value in (('results', r), ('diagnostics', d))},
                     'render_checks': checks,
                     'render_scope': 'affine scalar auxiliary intervals; shared-function Gaussian-reference joint tests on a finite grid',
                     'output_sha256': {p.relative_to(out).as_posix(): _sha(p)
                                       for p in [out/'report.docx', *[figure_path/f'{n}.{ext}'
                                                  for n in FIGURES for ext in ('svg', 'png')]]}})
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')
    return out
