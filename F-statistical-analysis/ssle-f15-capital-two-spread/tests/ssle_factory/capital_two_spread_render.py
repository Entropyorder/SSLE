"""Seven data-driven vector plates and a nine-page two-spread briefing.

The numerical results and diagnostics are inputs owned by the analysis module.
Rendering never modifies them. Display samples are not completeness or area
certificates; complete slices, root partitions and frontier extrema come from
the supplied scientific results.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from xml.sax.saxutils import escape

FIGURES = ["source_spreads", "joint_uncertainty", "price_surface", "quartic_slices",
           "confidence_frontier", "area_decomposition", "geometry_certificate"]
COLORS = ["#285D72", "#AE653D", "#648875", "#806A92"]
TITLES = ["Two fixed economic spreads", "Six moments and their joint uncertainty",
          "Common prices over the finite plane", "Complete slices and full line partitions",
          "Confidence thresholds and the exceptional origin", "Continuous area and finite grid counts",
          "Geometry and calibration certificate"]


def _records(value):
    return list(value.values()) if isinstance(value, dict) else list(value)


def _by_lag(value):
    return {int(row["lag"]): row for row in _records(value["cases"])}


def _number(value):
    return -math.inf if value == "neg_inf" else math.inf if value == "pos_inf" else float(value)


def _format(value, scale=100., digits=5):
    x = _number(value)
    return "-inf" if x == -math.inf else "+inf" if x == math.inf else f"{scale*x:.{digits}g}"


def _set_text(components, scale=100., digits=5):
    if not components:
        return "Empty"
    parts = []
    for lower, upper in components:
        lo, hi = _number(lower), _number(upper)
        if lo == hi:
            parts.append("{" + _format(lo, scale, digits) + "}")
        else:
            parts.append(("(" if math.isinf(lo) else "[") + _format(lo, scale, digits)
                         + ", " + _format(hi, scale, digits) + (")" if math.isinf(hi) else "]"))
    return " union ".join(parts)


def _validate(r, d):
    if r.get("schema") != "capital-two-spread-v1" or d.get("schema") != "capital-two-spread-diagnostics-v1":
        raise ValueError("Expected the actual two-spread results and diagnostics schemas")
    cases, diags = _by_lag(r), _by_lag(d)
    if set(cases) != {8, 16} or set(diags) != {8, 16}:
        raise ValueError("Both predeclared HAC bandwidths are required")
    for lag in (8, 16):
        if len(diags[lag]["center"]) != 6 or any(len(row) != 6 for row in diags[lag]["omega"]):
            raise ValueError("The renderer requires the full six-moment covariance")
        if int(diags[lag]["full_joint"]["rank"]) != 72:
            raise ValueError("The projected source region must retain its original rank")
        if not cases[lag]["recalibrated"]["partition_certificate"].get("root_intervals"):
            raise ValueError("Full-line root evidence is required before rendering")
    return cases, diags


def _plots(r, d, directory):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Ellipse, Patch
    import numpy as np

    cases, diags = _validate(r, d)
    fits = {int(x["horizon"]): x for x in _records(r["baseline"])}
    weights = np.asarray(diags[8]["spread_weights"])
    plt.rcParams.update({"font.family": "serif", "font.serif": ["DejaVu Serif"],
                         "font.size": 12, "axes.titlesize": 13, "axes.labelsize": 12,
                         "legend.fontsize": 10, "svg.fonttype": "none",
                         "axes.spines.top": False, "axes.spines.right": False,
                         "figure.facecolor": "white", "savefig.facecolor": "white"})

    def setup(title, labels, size=(10., 7.1)):
        fig, axes = plt.subplots(2, 2, figsize=size, layout="constrained")
        fig.suptitle(title, fontsize=16)
        for panel, label in zip(axes.flat, labels):
            panel.set_title(label, loc="left", pad=9)
            panel.grid(alpha=.14)
        return fig, axes

    def save(fig, name):
        fig.savefig(directory / (name + ".svg"), bbox_inches="tight")
        fig.savefig(directory / (name + ".png"), dpi=180, bbox_inches="tight")
        plt.close(fig)

    fig, ax = setup("Two canonical directions in the original 25 portfolios",
                    ["a  Small minus big quarterly returns", "b  High minus low quarterly returns",
                     "c  Four quarter exposure regressions", "d  Eight quarter exposure regressions"])
    short = np.asarray(fits[4]["one_quarter_returns"]) @ weights
    quarters = np.asarray(fits[4]["time_calendar"]["quarters"])
    for j, name in enumerate(("SMB", "HML")):
        panel = ax[0, j]
        panel.plot(quarters / 4, 100 * short[:, j], lw=.9, color=COLORS[j])
        panel.axhline(100 * short[:, j].mean(), lw=1.5, color="black", ls="--")
        panel.set(xlabel="Calendar year", ylabel=f"Quarterly {name} excess return (pp)")
        panel.text(.02, .96, f"T={len(quarters)}; mean={100*short[:, j].mean():.5f} pp",
                   transform=panel.transAxes, va="top", fontsize=11,
                   bbox=dict(facecolor="white", edgecolor="none", alpha=.88))
    for j, horizon in enumerate((4, 8)):
        panel = ax[1, j]; fit = fits[horizon]
        x = np.asarray(fit["factor"]); y = np.asarray(fit["horizon_returns"]) @ weights
        beta = np.asarray(fit["beta"]) @ weights
        intercept = np.asarray(fit["first_pass_intercept"]) @ weights
        for k, name in enumerate(("SMB", "HML")):
            panel.scatter(100*x, 100*y[:, k], s=12, alpha=.45, color=COLORS[k])
            xx = np.array([x.min(), x.max()])
            panel.plot(100*xx, 100*(intercept[k]+beta[k]*xx), lw=1.7,
                       color=COLORS[k], label=f"{name} beta={beta[k]:.4f}")
        panel.set(xlabel=f"{horizon} quarter capital share growth (pp)",
                  ylabel=f"{horizon} quarter spread excess return (pp)")
        panel.legend(frameon=False, loc="upper left", title=f"n={len(x)}")
    save(fig, "source_spreads")

    fig, ax = setup("Full joint HAC covariance and two coordinate projections",
                    ["a  Six moment correlation at L=8", "b  Six moment correlation at L=16",
                     "c  SMB beta coordinates (not prices)", "d  HML beta coordinates (not prices)"])
    labels = ["m S", "m V", "b4 S", "b4 V", "b8 S", "b8 V"]
    for j, lag in enumerate((8, 16)):
        cov = np.asarray(diags[lag]["omega"]); sd = np.sqrt(np.diag(cov))
        corr = cov / sd[:, None] / sd[None, :]
        panel = ax[0, j]
        panel.pcolormesh(np.arange(7)-.5, np.arange(7)-.5, corr, cmap="RdBu_r", vmin=-1, vmax=1)
        for i in range(6):
            for k in range(6):
                panel.text(k, i, f"{corr[i, k]:.2f}", ha="center", va="center", fontsize=10,
                           color="white" if abs(corr[i, k]) > .58 else "black")
        panel.set(xticks=range(6), xticklabels=labels, yticks=range(6), yticklabels=labels,
                  ylim=(5.5, -.5), xlabel="Full signed correlation from -1 to +1")
        panel.tick_params(labelsize=10); panel.grid(False)
    for k in range(2):
        panel = ax[1, k]; ix = [2+k, 4+k]; limits = []
        for j, lag in enumerate((8, 16)):
            z = np.asarray(diags[lag]["center"])[ix]
            cov = np.asarray(diags[lag]["omega"])[np.ix_(ix, ix)]
            ev, U = np.linalg.eigh(cov); angle = np.degrees(np.arctan2(U[1, -1], U[0, -1]))
            for mode, style in (("recalibrated", "-"), ("projected", "--")):
                cutoff = cases[lag][mode]["cutoff"]; diameter = 2*np.sqrt(cutoff*ev)
                panel.add_patch(Ellipse(z, diameter[-1], diameter[0], angle=angle,
                    fill=False, edgecolor=COLORS[j], lw=1.4, ls=style,
                    label=f"L={lag}  {'c6' if mode=='recalibrated' else 'c72'} moment ellipse"))
                rad = np.sqrt(cutoff*np.diag(cov)); limits.append((z-rad, z+rad))
            panel.scatter(*z, color=COLORS[j], s=23, zorder=4)
        lo = np.min([x[0] for x in limits], axis=0); hi = np.max([x[1] for x in limits], axis=0)
        padding=.055*(hi-lo)
        panel.set(xlim=(lo[0]-padding[0], hi[0]+padding[0]), ylim=(lo[1]-padding[1], hi[1]+padding[1]),
                  xlabel="Four quarter spread beta", ylabel="Eight quarter spread beta")
    handles, labels = ax[1, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncol=2, frameon=False,
               fontsize=9, title="Lower panels c-d: 6D moment coordinate images; not price compatibility sets",
               title_fontsize=9)
    save(fig, "joint_uncertainty")

    def plane(panel, lag, xb, yb):
        row = cases[lag]["recalibrated"]; poly = row["complete"]["polynomial"]
        x = np.linspace(*xb, 601); y = np.linspace(*yb, 601); xx, yy = np.meshgrid(x, y)
        p = np.asarray(poly["coefficients"]); sx, sy = poly["coordinate_scales"]
        v = np.polynomial.polynomial.polyval2d(xx/sx, yy/sy, p)
        panel.contourf(100*x, 100*y, (v >= 0).astype(int), levels=[-.5, .5, 1.5],
                       colors=["#F3EFE7", "#8BB29D"])
        if v.min() < 0 < v.max():
            panel.contour(100*x, 100*y, v, levels=[0], colors=COLORS[0], linewidths=.8)
        panel.axhline(0, color="#777777", ls=":", lw=.7)
        panel.axvline(0, color="#777777", ls=":", lw=.7)
        accepted = row["complete"]["origin"]["accepted"]
        panel.scatter([0], [0], s=40, facecolor=COLORS[0] if accepted else "white",
                      edgecolor=COLORS[0], linewidth=1, zorder=6)
        panel.set(xlabel="Price lambda4 (pp per beta4)", ylabel="Price lambda8 (pp per beta8)",
                  xlim=(100*xb[0], 100*xb[1]), ylim=(100*yb[0], 100*yb[1]))
        return row

    fig, ax = setup("Fresh c6 region: four panels of the same confidence object",
                    ["a  L=8 c6 declared square", "b  L=16 c6 declared square",
                     "c  L=8 c6 wider branch view", "d  L=16 c6 wider branch view"])
    for j, lag in enumerate((8, 16)):
        row = plane(ax[0, j], lag, (-.02, .02), (-.02, .02))
        ax[0, j].text(.03, .97, f"Area fraction {row['areas']['window']['fraction']:.6f}\n"
                     f"Grid {row['grid']['accepted_count']} / {len(row['grid']['lambda4'])*len(row['grid']['lambda8'])}",
                     transform=ax[0, j].transAxes, va="top", fontsize=11,
                     bbox=dict(facecolor="white", alpha=.92, edgecolor="none"))
        plane(ax[1, j], lag, (-.04, .14), (-.25, .28))
    fig.legend(handles=[Patch(facecolor="#8BB29D", label="Compatible under c6"),
                        Patch(facecolor="#F3EFE7", label="Incompatible under c6")],
               loc="outside lower center", ncol=2, frameon=False)
    save(fig, "price_surface")

    fig, ax = setup("Quartic slices and the complete real lambda4 partition",
                    ["a  L=8 complete slice components", "b  L=16 complete slice components",
                     "c  L=8 full line candidate partition", "d  L=16 full line candidate partition"], (10., 7.5))
    chosen = (-.03, 0., .001, .005, .01, .02, .1, .2, 2.)
    for j, lag in enumerate((8, 16)):
        row = cases[lag]["recalibrated"]; panel = ax[0, j]; window = (-25., 25.)
        slices = {float(x["lambda4"]): x["components"] for x in _records(row["slices"])}
        for k, x in enumerate(chosen):
            components = slices[x]
            if not components:
                panel.text(0, k, "Empty", ha="center", va="center", color=COLORS[1], fontsize=10)
            for lo, hi in components:
                a, b = 100*_number(lo), 100*_number(hi)
                left, right = max(a, window[0]), min(b, window[1])
                if left > right:
                    panel.text(0, k, "Component outside view", ha="center", va="center", fontsize=9)
                    continue
                panel.plot([left, right], [k, k], lw=3, color=COLORS[j], solid_capstyle="round")
                if math.isfinite(a) and window[0] <= a <= window[1]:
                    panel.scatter([a], [k], s=16, color=COLORS[j], zorder=3)
                if math.isfinite(b) and window[0] <= b <= window[1]:
                    panel.scatter([b], [k], s=16, color=COLORS[j], zorder=3)
                for end, beyond, offset in ((left, a < window[0], 1.7), (right, b > window[1], -1.7)):
                    if beyond:
                        panel.annotate("", xy=(end, k), xytext=(end+offset, k),
                                       arrowprops=dict(arrowstyle="->", color=COLORS[j], lw=1.6))
        panel.set(yticks=range(len(chosen)), yticklabels=[f"{100*x:g}" for x in chosen],
                  xlim=window, ylim=(-.7, len(chosen)-.3), xlabel="Price lambda8 (pp per beta8)",
                  ylabel="Fixed lambda4 (pp per beta4)")
        panel.invert_yaxis(); panel.tick_params(labelsize=10)
        bottom = ax[1, j]; roots = row["critical_lambda4"]
        bottom.set_xscale("symlog", linthresh=.03, linscale=.8)
        lower, upper = min(-.01, min(roots)*1.7), max(roots)*1.5
        bottom.set_xlim(100*lower, 100*upper); bottom.set_ylim(-1, 1.15)
        ticks = [x for x in (-1., -.1, 0., .1, 1., 10., 100.) if 100*lower <= x <= 100*upper]
        bottom.set_xticks(ticks, [f"{x:g}" for x in ticks]); bottom.minorticks_off()
        bottom.axhline(0, color="#555555", lw=1)
        # Three levels keep nearby log-axis roots apart on Windows and Linux.
        for k, root in enumerate(roots):
            yy = (.50, -.64, .83)[k % 3]
            bottom.plot([100*root, 100*root], [0, yy*.72], color=COLORS[j], lw=1)
            bottom.scatter([100*root], [0], s=25, color=COLORS[j], zorder=3)
            bottom.annotate(f"{root:.7g}", xy=(100*root, yy), ha="center", va="center", fontsize=10,
                            bbox=dict(facecolor="white", edgecolor="none", pad=1.5))
        cert = row["partition_certificate"]
        bottom.text(.02, .98, f"Discriminant degree {cert['discriminant_degree']}; partition degree {cert['square_free_degree']}",
                    transform=bottom.transAxes, va="top", fontsize=10)
        bottom.set_yticks([])
        bottom.set_xlabel("lambda4 in pp per beta4 (symlog); root labels in decimal units", fontsize=10)
    save(fig, "quartic_slices")

    fig, ax = setup("The origin and all real projective limiting directions",
                    ["a  L=8 limiting direction profile", "b  L=16 limiting direction profile",
                     "c  L=8 strict isolation regime", "d  L=16 strict isolation regime"])
    for j, lag in enumerate((8, 16)):
        f = diags[lag]["frontier"]; panel = ax[0, j]
        theta = np.linspace(-np.pi/2, np.pi/2, 1201)
        ratio = np.tan(theta[1:-1]); p = np.polynomial.polynomial
        profile = f["origin_Q"] + p.polyval(ratio, f["profile_numerator"]) / p.polyval(ratio, f["profile_denominator"])
        infinity = next(x["Q"] for x in f["candidates"] if x["ratio"] == "infinity")
        panel.plot(np.degrees(theta), np.r_[infinity, profile, infinity], color=COLORS[j], lw=1.7)
        for c in f["candidates"]:
            angles = [-90, 90] if c["ratio"] == "infinity" else [math.degrees(math.atan(c["ratio"]))]
            panel.scatter(angles, [c["Q"]]*len(angles), color="black", s=24, zorder=4)
        panel.axhline(f["origin_Q"], color="#777777", ls=":", label="Price-origin Q (dotted)")
        panel.axhline(cases[lag]["recalibrated"]["cutoff"], color=COLORS[2], ls="--", label="95% c6 cutoff")
        panel.set(xlim=(-90, 90), xlabel="Projective angle theta (degrees), r = tan(theta)",
                  ylabel="Limiting squared distance Q")
        panel.text(.02, .06, f"Minimum Q={f['limiting_minimum_Q']:.7f}\n"
                   f"Price-origin Q={f['origin_Q']:.7f}\nBest ratio r={f['best_ratio']:.7f}",
                   transform=panel.transAxes, ha="left", va="bottom", fontsize=10,
                   bbox=dict(facecolor="white", alpha=.92, edgecolor="none"))
        bottom = ax[1, j]; thresholds = f["confidence_thresholds"]
        first, second = thresholds["origin"], thresholds["nonisolated"]
        gap = second-first; x = np.linspace(first-.45*gap, second+.45*gap, 301)
        from scipy.stats import chi2
        bottom.plot(100*x, chi2.ppf(x, 6), color=COLORS[j], lw=1.7)
        bottom.axvspan(100*first, 100*second, color=COLORS[2], alpha=.18)
        for q, level, style, color in ((f["origin_Q"], first, ":", "#777777"),
                                      (f["limiting_minimum_Q"], second, "-.", COLORS[1])):
            bottom.axhline(q, color=color, ls=style, lw=1)
            bottom.axvline(100*level, color=color, ls=style, lw=1)
        cert = diags[lag]["isolation_certificate"]
        bottom.scatter([100*cert["confidence"]], [cert["cutoff"]], s=28, color="black", zorder=4)
        bottom.text(.03, .97, f"Origin: {100*first:.7f}%\nClosure threshold: {100*second:.7f}%\n"
                    f"Strict interval width: {100*gap:.7f} pp", transform=bottom.transAxes, va="top", fontsize=10)
        bottom.text(.03, .04, "Shading: strict interior only; equality treated separately", transform=bottom.transAxes, fontsize=9)
        bottom.set(xlabel="Six dimensional nominal confidence (%)", ylabel="Six dimensional chi squared cutoff")
        bottom.ticklabel_format(axis="x", useOffset=False); bottom.tick_params(axis="x", labelsize=10)
    handles, labels = ax[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncol=2, frameon=False,
               title="Reference lines in upper panels a-b only")
    save(fig, "confidence_frontier")

    fig, ax = setup("Window geometry is distinct from a finite point count",
                    ["a  Square area fractions", "b  Fractions of each own quadrant",
                     "c  Compatible quadrant areas in pp squared", "d  Continuous area and finite grid shares"])
    for j, mode in enumerate(("recalibrated", "projected")):
        vals = [cases[lag][mode]["areas"]["window"]["fraction"] for lag in (8, 16)]
        bars = ax[0, 0].bar(np.arange(2)+(j-.5)*.32, vals, .31, color=COLORS[j],
                            label="Fresh c6" if j == 0 else "Inherited c72")
        ax[0, 0].bar_label(bars, fmt="%.6f", padding=3, fontsize=10)
    ax[0, 0].set(xticks=[0, 1], xticklabels=["L=8", "L=16"], ylim=(0, 1.17), ylabel="Compatible area / square area")
    ax[0, 0].legend(frameon=False, loc="center left")
    areas = []
    for j, lag in enumerate((8, 16)):
        quadrants = _records(cases[lag]["recalibrated"]["areas"]["quadrants"])
        areas.append([1e4*x["area"] for x in quadrants])
        bars = ax[0, 1].bar(np.arange(4)+(j-.5)*.34, [q["fraction"] for q in quadrants],
                            .33, color=COLORS[j], label=f"L={lag}")
        for bar, q in zip(bars, quadrants):
            ax[0, 1].text(bar.get_x()+bar.get_width()/2, bar.get_height()+.025,
                          ("0" if q["fraction"] == 0 else f"{q['fraction']:.2e}" if q["fraction"] < .0001 else f"{q['fraction']:.4f}"),
                          ha="center", va="bottom", fontsize=9, rotation=90 if 0 < q["fraction"] < .0001 else 0)
    ax[0, 1].set(xticks=range(4), xticklabels=["--", "-+", "+-", "++"], ylim=(0, .87),
                  ylabel="Compatible area / own quadrant area")
    ax[0, 1].legend(frameon=False, loc="upper left")
    panel = ax[1, 0]; panel.axis("off")
    cells = [[f"L={lag}", *[f"{v:.7g}" for v in areas[j]]] for j, lag in enumerate((8, 16))]
    tab = panel.table(cellText=cells, colLabels=["Lag", "--", "-+", "+-", "++"],
                      bbox=[0, .38, 1, .45], cellLoc="center", colWidths=[.13, .26, .15, .15, .31])
    tab.auto_set_font_size(False); tab.set_fontsize(10)
    panel.text(.02, .18, "Each quadrant: 4 pp squared\nFull square: 16 pp squared\nL=8 has a small negative negative component", transform=panel.transAxes, fontsize=11)
    for j, kind in enumerate(("area", "grid")):
        vals = [cases[lag]["recalibrated"]["areas"]["window"]["fraction"] if kind == "area" else
                cases[lag]["recalibrated"]["grid"]["accepted_count"] /
                (len(cases[lag]["recalibrated"]["grid"]["lambda4"])*len(cases[lag]["recalibrated"]["grid"]["lambda8"]))
                for lag in (8, 16)]
        bars = ax[1, 1].bar(np.arange(2)+(j-.5)*.34, vals, .33, color=COLORS[j],
                            label="Continuous area" if kind == "area" else "Finite grid share")
        ax[1, 1].bar_label(bars, fmt="%.6f", padding=3, fontsize=9)
    ax[1, 1].set(xticks=[0, 1], xticklabels=["L=8", "L=16"], ylim=(0, .25), ylabel="Fraction of the declared domain")
    ax[1, 1].legend(frameon=False, loc="upper left", fontsize=9)
    save(fig, "area_decomposition")


def _geometry_svg(r, d):
    """Native selectable-text geometry; numerical marks use actual radii/distances."""
    cases, diags = _validate(r, d)
    c6, c72 = (cases[8][mode]["cutoff"] for mode in ("recalibrated", "projected"))
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1120" viewBox="0 0 1600 1120">',
             '<rect width="1600" height="1120" fill="white"/>',
             '<style>text{font-family:Times New Roman,serif;fill:#182A32;font-size:27px}.title{font-size:37px}.head{font-size:30px;font-weight:bold}.small{font-size:24px}.num{font-variant-numeric:tabular-nums}</style>',
             '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto"><path d="M0 0 L10 5 L0 10 Z" fill="#285D72"/></marker></defs>']

    def text(x, y, value, cls="", anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" class="{cls}" text-anchor="{anchor}">{escape(str(value))}</text>')

    def line(x1, y1, x2, y2, color="#A4AFB3", width=2, extra=""):
        parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}" {extra}/>')

    text(48, 52, "Geometry and calibration of the two common prices", "title")
    text(48, 98, "a  Fixed scientific maps and the exceptional restriction rank", "head")
    nodes = [(48, 136, 438, "72 original contrast moments", ["24 return contrasts at three blocks", "One calendar and joint HAC covariance", f"Original 95% cutoff c72 = {c72:.6f}"]),
             (584, 136, 420, "6 fixed spread moments", ["SMB and HML in m, beta4, beta8", "Linear projection keeps c72", f"Fresh 95% cutoff c6 = {c6:.6f}"]),
             (1102, 136, 450, "2 common finite prices", ["Both spreads share lambda4, lambda8", "m = lambda4 beta4 = lambda8 beta8", "Same latent six moment vector"])]
    for x, y, width, title, rows in nodes:
        parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="194" rx="8" fill="#F1F5F5" stroke="#8BA5AD" stroke-width="2"/>')
        text(x+18, y+38, title, "head")
        for k, value in enumerate(rows): text(x+18, y+83+39*k, value, "small")
    line(490, 233, 575, 233, COLORS[0], 3, 'marker-end="url(#arrow)"')
    line(1009, 233, 1093, 233, COLORS[0], 3, 'marker-end="url(#arrow)"')
    text(48, 380, "b  Whitened radial distances to the zero vector", "head")
    text(48, 415, "Each row: distance sqrt(Q0) versus radii sqrt(c)", "small")
    x0, scale = 96., 57.
    for j, lag in enumerate((8, 16)):
        q0 = cases[lag]["recalibrated"]["complete"]["zero_vector_Q"]
        yy = 535+172*j
        text(48, yy-62, f"L={lag}: Q0={q0:.6f}; sqrt(Q0)={math.sqrt(q0):.5f}", "small")
        line(x0, yy, x0+10.1*scale, yy, "#77878D", 2)
        for cutoff, color, offset, label in ((c72, COLORS[1], 10, "sqrt(c72)"),
                                             (c6, COLORS[0], -10, "sqrt(c6)")):
            px = x0+math.sqrt(cutoff)*scale
            line(x0, yy+offset, px, yy+offset, color, 7)
            line(px, yy-23, px, yy+23, color, 3)
            text(px, yy+58, f"{label}={math.sqrt(cutoff):.4f}", "small", "middle")
        px = x0+math.sqrt(q0)*scale
        parts.append(f'<path d="M{px:.6f} {yy-10} l10 10 -10 10 -10 -10 Z" fill="{COLORS[j]}" stroke="white" stroke-width="2"/>')
        text(px, yy-24, "Q0 distance", "small", "middle")
        line(x0, yy-17, x0, yy+17, "#182A32", 2)
        text(x0, yy+58, "0", "small", "middle")
    text(48, 810, "Both Q0 distances exceed sqrt(c6), below sqrt(c72)", "small")
    text(48, 842, "The c72 price compatibility set is the whole plane", "small")
    text(800, 380, "c  Different rank at the origin", "head")
    for yy, title, rows, color in [(423, "Nonzero price pair", ["Four independent restrictions in six moments", "Two shared prices constrain both spreads"], COLORS[0]),
                                   (557, "Exactly the origin", ["Only the two mean restrictions m = 0", "Four exposure coordinates remain free"], COLORS[1])]:
        line(800, yy+4, 1530, yy+4, color, 3)
        text(800, yy+40, title, "head")
        for k, row in enumerate(rows): text(800, yy+78+34*k, row, "small")
    text(800, 727, "95% fresh c6 origin decisions", "head")
    for j, lag in enumerate((8, 16)):
        origin = cases[lag]["recalibrated"]["complete"]["origin"]
        text(800, 770+42*j, f"L={lag}: Qm={origin['Q']:.7f}   {'Accepted' if origin['accepted'] else 'Rejected'}", "num")
    line(48, 866, 1552, 866)
    text(48, 908, "d  Confidence thresholds from the full projective direction problem", "head")
    columns = [48, 210, 590, 1040]
    for x, label in zip(columns, ["Lag", "Origin enters", "Nonzero closure threshold", "Whole plane threshold"]):
        text(x, 951, label, "small")
    for j, lag in enumerate((8, 16)):
        t = diags[lag]["frontier"]["confidence_thresholds"]
        for x, value in zip(columns, [f"L={lag}", f"{t['origin']:.10f}", f"{t['nonisolated']:.10f}", f"{t['full_plane']:.10f}"]):
            text(x, 994+42*j, value, "num")
    text(48, 1090, "Thresholds use chi squared 6 CDF. Strict isolation is between the first two; boundary contact is separate.", "small")
    parts.append("</svg>")
    return "\n".join(parts)


CAPTIONS = [
    "The two directions are fixed before evaluating the model: equally weighted small minus big across all five value bins, and high minus low across all five size bins. Quarterly means use all 202 observations; exposure fits use the 199 and 195 complete four and eight quarter windows. Prices refer to one quarter expected excess returns.",
    "All six generated moment influences enter one calendar aligned HAC covariance. S and V denote the size and value directions. In Figure 2, bottom panels c-d are bounded beta coordinate images of six dimensional moment ellipsoids, with inherited radii c6 or c72. Their axes are beta4 and beta8, not the common prices lambda4 and lambda8. The nonlinear map from a moment region to compatible prices is a different operation and can produce the whole price plane even when these coordinate ellipses are bounded. These are not newly calibrated two dimensional ellipses.",
    "In Figure 3 only, every panel shows the fresh six dimensional 95 percent price region c6; green marks its compatible prices. The two rows are finite display windows of this same complete object. Filled and hollow origin marks show its separate decision. The inherited c72 price compatibility set is a different object: it contains every finite price pair and would fill every price window in Figure 3 entirely. Figure 3 has no c72 overlay. The c72 beta ellipses in Figure 2 instead depict moment coordinate images. These displays neither certify the complete plane nor resolve every small component.",
    "Upper panels clip complete real line slice unions to a display interval; arrows continue beyond that view. Lower panels retain every candidate critical abscissa, including the far tail. Root labels use decimal source units while axes use percentage point display units. The exact partition is a sufficient degree and discriminant certificate, not a claim that every candidate changes topology.",
    "The direction coordinate covers the complete real projective line; the two endpoints are the same infinite direction. Black marks include every real stationary candidate and infinity. In upper panels a-b the green dashed line is the fixed 95 percent c6 cutoff. Lower panels c-d magnify the strict isolated origin regime: their orange dash-dot guides mark the nonzero closure threshold, and grey dotted guides mark the origin threshold. The black point is an actual certified interior cutoff. The displayed curves use supplied rational coefficients; their samples alone do not certify the minimum or a punctured ball.",
    "The full square is [-0.02,0.02] squared in decimal source price units. Its area is 16 squared percentage point price units; each quadrant has area 4. Quadrant fractions use their own denominators. The continuous result integrates complete slices with a numerical quadrature error estimate. The 41 by 41 grid counts a separate finite domain. Geometric fractions assign no probability mass to the prices.",
    "This native SVG combines the actual dimensional maps, calibrated radii, zero vector distances, rank change and confidence thresholds. Each whitened radial ruler compares the actual distance sqrt(Q0) with the radii sqrt(c6) and sqrt(c72), using one common linear scale and separate rows for the two bandwidths. Both zero vectors lie outside the fresh c6 moment ellipsoid and inside the inherited c72 moment ellipsoid. These zero vector tests differ from the price-origin mean test Qm in panel c. Original region coverage, projected spread coverage and true price compatibility have different probability statements. Fixed spread compatibility does not establish exact pricing of all 25 assets."
]


def _source_hashes():
    root = Path(__file__).resolve().parent
    names = ["capital_two_spread.py", "capital_two_spread_analysis.py", "capital_two_spread_render.py"]
    return {name: hashlib.sha256((root/name).read_bytes()).hexdigest() for name in names if (root/name).is_file()}


def _probability_text(row, field, restriction_rank):
    value = row["normal_reference"][field]
    if value < 1-5e-11:
        return f"{value:.10f}"
    # Stable finite-series survival for the even ranks used by this report.
    # Avoid displaying a rounded CDF of 1 as an exact probability of 1.
    half = row["cutoff"]/2
    tail = math.exp(-half)*sum(half**k/math.factorial(k) for k in range(restriction_rank//2))
    return f"1 - {tail:.4g}"


def _document(r, d, out, hashes):
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    doc = Document(); section = doc.sections[0]
    section.page_width = Inches(8.5); section.page_height = Inches(11)
    section.top_margin = section.bottom_margin = Inches(.65)
    section.left_margin = section.right_margin = Inches(.65)
    for name in ("Normal", "Title", "Heading 1", "Heading 2", "Caption"):
        style = doc.styles[name]; style.font.name = "Times New Roman"; style.font.color.rgb = RGBColor(0, 0, 0)
        style.font.underline = False
        properties = style.element.find(qn("w:pPr"))
        if properties is not None:
            for border in list(properties.findall(qn("w:pBdr"))): properties.remove(border)
        fonts = style.element.get_or_add_rPr().find(qn("w:rFonts"))
        if fonts is not None:
            for key in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
                fonts.attrib.pop(qn("w:"+key), None)
            fonts.set(qn("w:ascii"), "Times New Roman"); fonts.set(qn("w:hAnsi"), "Times New Roman")
        style.paragraph_format.space_after = Pt(7)
    doc.styles["Normal"].font.size = Pt(11)
    doc.styles["Normal"].paragraph_format.line_spacing = 1.04
    doc.styles["Title"].font.size = Pt(23)
    doc.styles["Heading 1"].font.size = Pt(17)
    doc.styles["Heading 2"].font.size = Pt(13)
    doc.styles["Caption"].font.size = Pt(10.5)
    doc.styles["Caption"].font.italic = False
    doc.styles["Caption"].font.bold = False
    cases, diags = _validate(r, d)

    def table(head, rows, size=10.):
        t = doc.add_table(rows=1, cols=len(head)); t.style = "Table Grid"
        for cell, value in zip(t.rows[0].cells, head):
            cell.text = str(value)
            for run in cell.paragraphs[0].runs: run.bold = True
        for row in rows:
            for cell, value in zip(t.add_row().cells, row): cell.text = str(value)
        for row in t.rows:
            props = row._tr.get_or_add_trPr(); props.append(OxmlElement("w:cantSplit"))
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.paragraph_format.space_after = Pt(4)
                    for run in p.runs: run.font.size = Pt(size)
        return t

    doc.add_paragraph("Two spread common price inference", "Title")
    doc.add_paragraph("Canonical size and value directions with four and eight quarter capital share exposures")
    doc.add_paragraph("The fresh six dimensional 95 percent price set changes with the HAC bandwidth: its origin is accepted at lag 8 and rejected at lag 16. Both sets have branches beyond the declared square. Projecting the original 72 dimensional region while retaining its radius accepts every finite common price pair. The confidence frontier also reveals a strict interval where an accepted origin is isolated from nonzero compatible prices.")
    table(["Scientific claim", "Evidence", "Conclusion"], [
        ["Two fixed spreads share two prices", "202 original quarters and six joint moments", "One joint feasibility problem"],
        ["95 percent origin membership differs",
         f"Qm {cases[8]['recalibrated']['complete']['origin']['Q']:.7f} versus {cases[16]['recalibrated']['complete']['origin']['Q']:.7f}; c6 {cases[8]['recalibrated']['cutoff']:.7f}",
         "L8 accepted; L16 rejected"],
        ["Finite square does not delimit the set", "Complete quartic slices and full line root partitions", "Tail components require a global description"],
        ["Origin topology depends on confidence", "All projective stationary candidates and infinity", "Strict isolated intervals at both bandwidths"],
        ["Radius inheritance changes the object", "c72 exceeds both zero vector distances", "Projected sets are the whole plane"]])
    doc.add_paragraph("The center order is m SMB, m HML, beta4 SMB, beta4 HML, beta8 SMB, beta8 HML. The estimated center is shared across bandwidths; the full covariance changes.")
    z = diags[8]["center"]
    table(["Direction", "Mean return decimal", "Four quarter beta", "Eight quarter beta"],
          [["SMB", f"{z[0]:.10f}", f"{z[2]:.8f}", f"{z[4]:.8f}"],
           ["HML", f"{z[1]:.10f}", f"{z[3]:.8f}", f"{z[5]:.8f}"]])
    doc.add_paragraph("Source prices are decimal one quarter expected excess return per unit beta. Every pp price display multiplies these prices by 100. Scientific conclusions use the complete object, not the resolution of a figure or the fraction of a finite grid.")

    for name, title, caption in zip(FIGURES, TITLES, CAPTIONS):
        doc.add_page_break(); doc.add_paragraph(title, "Heading 1")
        image = doc.add_picture(str(out/"figures"/(name+".png")), width=Inches(7.12))
        image._inline.docPr.set("descr", caption)
        doc.add_paragraph(caption, "Caption")
        if name == "source_spreads":
            doc.add_paragraph("SMB assigns +1/5 to each small size portfolio and -1/5 to each big size portfolio. HML assigns +1/5 to each high value portfolio and -1/5 to each low value portfolio. The original size by value ordering fixes both maps; neither direction is selected from this candidate performance.")
        elif name == "joint_uncertainty":
            table(["Region", "Moment rank", "Cutoff degrees of freedom", "Squared radius"],
                  [["Fresh spread region", 6, 6, f"{cases[8]['recalibrated']['cutoff']:.9f}"],
                   ["Projected original region", 6, 72, f"{cases[8]['projected']['cutoff']:.9f}"]])
        elif name == "price_surface":
            table(["HAC lag", "Origin", "lambda4 zero axis", "lambda8 zero axis", "Square area fraction"],
                  [[lag, str(cases[lag]["recalibrated"]["complete"]["origin"]["accepted"]),
                    _set_text(cases[lag]["recalibrated"]["axes"]["lambda4_zero"]["components"]),
                    _set_text(cases[lag]["recalibrated"]["axes"]["lambda8_zero"]["components"]),
                    f"{cases[lag]['recalibrated']['areas']['window']['fraction']:.10f}"] for lag in (8, 16)])
            doc.add_paragraph("At lag 8 both axis intersections are only the origin, yet nonzero feasible points approach it in the plane. At lag 16 neither axis is accepted at 95 percent. These are origin and axis facts, not conclusions inferred from a contour pixel.")
        elif name == "quartic_slices":
            table(["Fixed lambda4 decimal", "Complete lambda8 slice L8 decimal", "Complete lambda8 slice L16 decimal"],
                  [[f"{x:g}", *[_set_text(next(s["components"] for s in cases[lag]["recalibrated"]["slices"] if s["lambda4"] == x), 1., 6)
                                  for lag in (8, 16)]] for x in (0., .01, .02, .2)], 9.5)
            doc.add_paragraph("Every listed finite endpoint is included. The degree 17 square free partition retains five real candidates at each bandwidth, including zero. Exact decimal rational coefficients and isolating intervals are retained in the numerical evidence; huge integer coefficients are unnecessary for this report.")
        elif name == "confidence_frontier":
            table(["Lag", "Origin enters", "Nonzero closure", "Whole plane", "Certified excluded ball radius decimal"],
                  [[lag, *[f"{diags[lag]['frontier']['confidence_thresholds'][k]:.10f}" for k in ("origin", "nonisolated", "full_plane")],
                    f"{diags[lag]['isolation_certificate']['epsilon_decimal']:.5g}"] for lag in (8, 16)], 9.5)
            doc.add_paragraph("The ball certificates use interior cutoffs: " + "; ".join(
                f"L={lag}, confidence {diags[lag]['isolation_certificate']['confidence']:.10f}, cutoff {diags[lag]['isolation_certificate']['cutoff']:.9f}"
                for lag in (8, 16)) + ".")
            doc.add_paragraph("For confidence at least the origin threshold and strictly below the nonzero closure threshold, the origin is accepted and isolated. Strictly above the closure threshold, a positive margin allows nonzero approaching points. At the closure threshold itself, limiting contact requires a separate higher order check. The certified balls shown here are at interior cutoffs, not at that equality boundary.")
        elif name == "area_decomposition":
            table(["Lag", "Quadrant", "Area in pp squared", "Fraction of own quadrant"],
                  [[lag, q["quadrant"], f"{1e4*q['area']:.9g}", f"{q['fraction']:.9g}"]
                   for lag in (8, 16) for q in cases[lag]["recalibrated"]["areas"]["quadrants"]], 9.5)
        else:
            table(["Known covariance normal reference", "Fresh c6", "Inherited c72"],
                  [[label, *[_probability_text(cases[8][mode], field, rank) for mode in ("recalibrated", "projected")]]
                   for label, field, rank in [("Spread region probability", "spread_region_probability", 6),
                                              ("True nonorigin compatibility rank 4", "true_nonorigin_compatibility_probability", 4),
                                              ("True origin compatibility rank 2", "true_origin_compatibility_probability", 2)]], 9.5)
            doc.add_paragraph("These probabilities belong to a known covariance normal experiment. Plug in HAC from overlapping windows does not supply an exact empirical finite sample coverage theorem. The original 72 dimensional region itself has nominal 95 percent calibration, distinct from the coverage of its six dimensional projection.")

    doc.add_page_break(); doc.add_paragraph("Scientific scope and reproducibility", "Heading 1")
    doc.add_paragraph("The original paper studies cross sectional prices of capital share exposure across asset universes and horizons (original-working-paper-2018.pdf, physical pages 16 and 19: first pass horizon exposures and second pass one-quarter expected returns). This analysis fixes two contrasts of the 25 size and value portfolios and asks whether both share the same two prices. Compatibility of those contrasts does not imply that all 25 assets satisfy exact common pricing. The reappraisal-2021.pdf, physical pages 5 to 7 and 12 to 14, supports the rank and overlapping-inference cautions; it does not prove the new two spread surface or an exact finite sample HAC calibration.")
    doc.add_paragraph("The reference uses all 202 source quarters, generated first pass exposure influences, full cross block HAC and the predeclared lag 8 and lag 16 calculations. Positive rescaling of a polynomial, an invertible change of spread coordinates or a consistent price unit change preserves the object. A nearest compatible latent vector can have multiple equivalent scientific representations.")
    table(["Numerical evidence", "Role"], [
        ["results.json", "Complete region, origin, axes, slices, cells, areas and finite grid"],
        ["diagnostics.json", "Six and 72 moment covariances, direction profile and isolation certificate"],
        ["Seven SVG and PNG pairs", "Editable scientific plates and actual Word embeddings"],
        ["run.json", "Runtime versions, input hashes, source hashes and artifact hashes"]])
    doc.add_paragraph("Numerical integration reports an adaptive quadrature error estimate rather than a rigorous interval. Root isolation uses the decimal rational version of the supplied floating point inputs. No model scores or external visual reviewer ratings are claimed by rendering these artifacts.")
    doc.add_paragraph("Source and implementation SHA256", "Heading 2")
    table(["Source", "SHA256"], [[name, value] for name, value in
          [*r["provenance"]["source_sha256"].items(), *hashes.items()]], 8.)
    doc.save(out/"report.docx")
    return {"document_python": sys.version.split()[0], "python-docx": importlib.metadata.version("python-docx")}


def _embedded_hashes(out):
    """Verify bytes of every visible embedded figure, not its filename alone."""
    import zipfile
    import xml.etree.ElementTree as ET
    with zipfile.ZipFile(out/"report.docx") as archive:
        rels = {node.get("Id"): node.get("Target") for node in ET.fromstring(archive.read("word/_rels/document.xml.rels"))
                if node.get("TargetMode") != "External"}
        root = ET.fromstring(archive.read("word/document.xml"))
        values = []
        for node in root.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}blip"):
            target = rels.get(node.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"), "")
            if target.startswith("media/") and ".." not in target:
                values.append(hashlib.sha256(archive.read("word/"+target)).hexdigest())
    wanted = {name: hashlib.sha256((out/"figures"/(name+".png")).read_bytes()).hexdigest() for name in FIGURES}
    if not all(value in values for value in wanted.values()):
        raise ValueError("A rendered figure is absent from the visible Word embeddings")
    return wanted


def _raster_certificate(directory):
    """Allow the scientific host and native SVG converter to use separate runtimes."""
    python = os.environ.get("SSLE_TWO_SPREAD_RASTER_PYTHON", sys.executable)
    code = ("import sys,json,cairosvg,importlib.metadata; "
            "cairosvg.svg2png(url=sys.argv[1],write_to=sys.argv[2],output_width=2240,output_height=1568); "
            "print(json.dumps({'raster_python':sys.version.split()[0],"
            "'cairosvg':importlib.metadata.version('cairosvg')}))")
    done = subprocess.run([python, "-c", code, str(directory/"geometry_certificate.svg"),
                           str(directory/"geometry_certificate.png")], capture_output=True, text=True, encoding="utf8")
    if done.returncode:
        raise RuntimeError("Native SVG rasterization failed. Supply a CairoSVG runtime with "
                           "SSLE_TWO_SPREAD_RASTER_PYTHON:\n"+done.stderr)
    return json.loads(done.stdout)


def render(r, d, out):
    """Render actual r/d without changing either numerical input JSON file."""
    _validate(r, d); out = Path(out).resolve(); directory = out/"figures"
    directory.mkdir(parents=True, exist_ok=True)
    before = {name: hashlib.sha256((out/name).read_bytes()).hexdigest()
              for name in ("results.json", "diagnostics.json") if (out/name).exists()}
    for name, value in (("results.json", r), ("diagnostics.json", d)):
        if (out/name).exists() and json.loads((out/name).read_text(encoding="utf8")) != value:
            raise ValueError("Render inputs differ from the saved numerical JSON: "+name)
    _plots(r, d, directory)
    svg = _geometry_svg(r, d)
    (directory/"geometry_certificate.svg").write_text(svg, encoding="utf8")
    raster_versions = _raster_certificate(directory)
    hashes = _source_hashes()
    python = os.environ.get("SSLE_TWO_SPREAD_DOCUMENT_PYTHON", sys.executable)
    completed = subprocess.run([python, str(Path(__file__).resolve()), str(out), "--document"],
        input=json.dumps({"results": r, "diagnostics": d, "source_hashes": hashes}, allow_nan=False),
        capture_output=True, text=True, encoding="utf8")
    if completed.returncode:
        raise RuntimeError("Word authoring failed:\n"+completed.stderr)
    versions = {"python": sys.version.split()[0], **{name: importlib.metadata.version(name)
                for name in ("numpy", "scipy", "matplotlib")}, **raster_versions, **json.loads(completed.stdout)}
    embedded = _embedded_hashes(out)
    after = {name: hashlib.sha256((out/name).read_bytes()).hexdigest() for name in before}
    if after != before:
        raise ArithmeticError("Rendering changed a numerical input JSON")
    artifacts = [out/"report.docx", *[directory/(name+ext) for name in FIGURES for ext in (".svg", ".png")]]
    run = dict(command=["python", "analysis.py", "MATERIAL_DIRECTORY", "OUTPUT_DIRECTORY"], versions=versions,
        source_sha256=r["provenance"]["source_sha256"], used_sources=r["provenance"]["used_sources"],
        implementation_sha256=hashes, numerical_input_sha256=before, embedded_figure_sha256=embedded,
        artifact_sha256={p.relative_to(out).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in artifacts},
        scope="Actual original workbook, fixed SMB/HML maps; local rendering, no model or visual reviewer score")
    (out/"run.json").write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf8")
    return run


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[2] == "--document":
        payload = json.load(sys.stdin)
        print(json.dumps(_document(payload["results"], payload["diagnostics"], Path(sys.argv[1]), payload["source_hashes"])))
    else:
        raise SystemExit("OUTPUT_DIRECTORY --document (JSON payload on stdin)")
