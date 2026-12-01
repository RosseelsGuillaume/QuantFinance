"""Plotly figures for the notebook and the docs. Each function takes already computed data."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from common.plotting import AQUA, AXIS, BLUE, INK, MUTED, ORANGE, SEQUENTIAL, SERIES

from .tree import HullWhiteTree


def curves(zero_rates: pd.DataFrame, par_quotes: pd.Series) -> go.Figure:
    """Zero curves (columns of `zero_rates`, in decimal, indexed by maturity) and the ECB par quotes."""
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.68, 0.32], vertical_spacing=0.06)
    for color, name in zip(SERIES, zero_rates.columns):
        fig.add_scatter(x=zero_rates.index, y=100 * zero_rates[name], name=name, line_color=color, row=1, col=1,
                        hovertemplate="%{y:.3f} %")
    fig.add_scatter(x=par_quotes.index, y=100 * par_quotes, name="ECB AAA par yields (quotes)", mode="markers",
                    marker=dict(color="white", line=dict(color=INK, width=1.5)), row=1, col=1,
                    hovertemplate="%{y:.3f} %")
    first, second = zero_rates.columns[:2]
    fig.add_scatter(x=zero_rates.index, y=1e4 * (zero_rates[first] - zero_rates[second]), showlegend=False,
                    line_color=MUTED, row=2, col=1, hovertemplate="%{y:.1f} bp")
    fig.update_yaxes(title_text="Zero rate (%)", row=1, col=1)
    fig.update_yaxes(title_text="Spread (bp)", row=2, col=1)
    fig.update_xaxes(title_text="Maturity (years)", row=2, col=1)
    # legend above the plot area, right-aligned, so it clears both the x title and the stacked y titles
    fig.update_layout(height=600, legend=dict(orientation="h", x=1, xanchor="right", y=1.02, yanchor="bottom"),
                      annotations=[dict(text=f"{first.split()[0]} − {second.split()[0]}", x=0.01, y=0.30,
                                        xref="paper", yref="paper", showarrow=False, xanchor="left",
                                        font_color=MUTED)])
    return fig


def bootstrap_errors(gaps_bp: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for color, name in zip(SERIES, gaps_bp.columns):
        fig.add_scatter(x=gaps_bp.index, y=gaps_bp[name], name=name, line_color=color, hovertemplate="%{y:.3f} bp")
    fig.update_layout(xaxis_title="Maturity (years)", yaxis_title="Bootstrapped - input zero rate (bp)")
    return fig


def tree_diagram(tree: HullWhiteTree) -> go.Figure:
    """Node rates and branches of a small tree; edge branching highlighted."""
    fig = go.Figure()
    for normal, color, width, name in ((True, AXIS, 1, "Standard branching"),
                                       (False, ORANGE, 2, "Edge branching (j = ±j_max)")):
        xs, ys = [], []
        for i in range(tree.n_steps - 1):
            rates, nxt = 100 * tree.short_rates(i), 100 * tree.short_rates(i + 1)
            for pos in np.flatnonzero(tree.reached(i)):
                if (abs(tree.j[pos]) < tree.j_max) != normal:
                    continue
                for child in (tree._up[pos], tree._mid[pos], tree._down[pos]):
                    xs += [tree.times[i], tree.times[i + 1], None]
                    ys += [rates[pos], nxt[child], None]
        fig.add_scatter(x=xs, y=ys, mode="lines", line=dict(color=color, width=width), name=name, hoverinfo="skip")
    nodes = [(tree.times[i], 100 * r) for i in range(tree.n_steps) for r in tree.short_rates(i)[tree.reached(i)]]
    x, y = zip(*nodes)
    fig.add_scatter(x=x, y=y, mode="markers+text", text=[f"{v:.2f}" for v in y], textposition="top center",
                    textfont=dict(size=10, color=INK), marker=dict(size=9, color="white", line=dict(color=INK, width=1.2)),
                    name="Node rate (%)", hovertemplate="t = %{x}<br>R = %{y:.3f} %<extra></extra>")
    fig.add_scatter(x=tree.times[:-1], y=100 * tree.alphas, mode="lines", line=dict(color=BLUE, dash="dash"),
                    name="alpha_i (centre of the slice)", hoverinfo="skip")
    fig.update_layout(xaxis_title="Time (years)", yaxis_title="Node rate R_ij (%)", hovermode="closest",
                      legend=dict(orientation="h", y=-0.2))
    return fig


def rate_distribution(tree: HullWhiteTree) -> go.Figure:
    """Quantiles of the short rate under each slice's forward measure, and nodes per slice."""
    steps = np.arange(1, tree.n_steps)
    levels = (0.05, 0.25, 0.5, 0.75, 0.95)
    quantiles = np.empty((steps.size, len(levels)))
    for k, i in enumerate(steps):
        # exact distribution on the nodes, interpolated between nodes to avoid a staircase
        mass = tree.arrow_debreu[i] / tree.arrow_debreu[i].sum()
        live = mass > 0
        cdf = np.cumsum(mass[live]) - mass[live] / 2
        quantiles[k] = 100 * np.interp(levels, cdf, tree.short_rates(i)[live])
    t = tree.times[steps]
    fig = make_subplots(rows=1, cols=2, column_widths=[0.64, 0.36], horizontal_spacing=0.1,
                        subplot_titles=("Short rate quantiles", "Nodes per time slice"))
    for lo, hi, color, name in ((0, 4, SEQUENTIAL[1], "5 %-95 %"), (1, 3, SEQUENTIAL[2], "25 %-75 %")):
        fig.add_scatter(x=np.r_[t, t[::-1]], y=np.r_[quantiles[:, lo], quantiles[::-1, hi]], fill="toself",
                        fillcolor=color, line_width=0, name=name, hoverinfo="skip", row=1, col=1)
    fig.add_scatter(x=t, y=quantiles[:, 2], line_color=BLUE, name="Median", row=1, col=1, hovertemplate="%{y:.2f} %")
    counts = 2 * np.minimum(np.arange(tree.n_steps + 1), tree.j_max) + 1
    fig.add_scatter(x=tree.times, y=counts, line_color=BLUE, showlegend=False, row=1, col=2)
    for col in (1, 2):
        fig.add_vline(x=tree.j_max * tree.dt, line=dict(color=MUTED, dash="dot", width=1), row=1, col=col)
    fig.update_xaxes(title_text="Time (years)")
    fig.update_yaxes(title_text="Short rate (%)", row=1, col=1)
    fig.update_yaxes(title_text="Nodes", rangemode="tozero", row=1, col=2)
    fig.update_layout(legend=dict(orientation="h", y=-0.2))
    return fig


def convergence(prices: pd.DataFrame, exact: pd.Series) -> go.Figure:
    """Tree price per steps-per-year (index) for each product (column), against the closed form."""
    fig = make_subplots(rows=1, cols=len(prices.columns), subplot_titles=list(prices.columns), horizontal_spacing=0.07)
    for k, (color, name) in enumerate(zip(SERIES, prices.columns), start=1):
        fig.add_scatter(x=prices.index, y=prices[name], line_color=color, mode="lines+markers", name=name,
                        showlegend=False, row=1, col=k, hovertemplate="%{y:.5f}")
        fig.add_hline(y=exact[name], line=dict(color=MUTED, dash="dash", width=1.2), row=1, col=k)
    fig.update_xaxes(type="log", title_text="Steps per year (1/Δt)", tickvals=prices.index)
    fig.update_yaxes(title_text="Price (notional 100)", col=1)
    return fig


def error_and_cost(errors_bp: pd.DataFrame, build_ms: pd.Series) -> go.Figure:
    fig = make_subplots(rows=1, cols=2, subplot_titles=("|Tree - closed form| (bp of price)", "Tree build time (ms)"))
    for color, name in zip(SERIES, errors_bp.columns):
        fig.add_scatter(x=errors_bp.index, y=errors_bp[name], name=name, line_color=color, mode="lines+markers",
                        row=1, col=1)
    n = errors_bp.index.to_numpy(dtype=float)
    fig.add_scatter(x=n, y=errors_bp.iloc[0].max() * n[0] / n, name="slope -1 (error ∝ dt)",
                    line=dict(color=MUTED, dash="dash", width=1.2), row=1, col=1)
    fig.add_scatter(x=build_ms.index, y=build_ms, line_color=BLUE, mode="lines+markers", showlegend=False, row=1, col=2)
    fig.add_scatter(x=n, y=build_ms.iloc[-1] * (n / n[-1]) ** 2, name="slope 2 (cost ∝ 1/dt²)",
                    line=dict(color=AXIS, dash="dash", width=1.2), row=1, col=2)
    fig.update_xaxes(type="log", title_text="Steps per year (1/Δt)", tickvals=errors_bp.index)
    fig.update_yaxes(type="log", tickvals=[0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500])
    fig.update_layout(legend=dict(orientation="h", y=-0.25))
    return fig


def objective_heatmap(rmse: pd.DataFrame, fits: dict[str, tuple[float, float]]) -> go.Figure:
    """Calibration RMSE over (a, sigma), with the fitted points of each calibration."""
    fig = go.Figure(go.Heatmap(x=rmse.columns, y=100 * rmse.index.to_numpy(), z=rmse.to_numpy(),
                               colorscale=SEQUENTIAL[::-1], zmax=float(np.quantile(rmse.to_numpy(), 0.6)),
                               colorbar_title="RMSE (bp)",
                               hovertemplate="a = %{x:.3f}<br>σ = %{y:.3f} %<br>RMSE = %{z:.2f} bp<extra></extra>"))
    for (name, (a, sigma)), symbol in zip(fits.items(), ("circle", "diamond", "square")):
        fig.add_scatter(x=[a], y=[100 * sigma], mode="markers", name=name,
                        marker=dict(symbol=symbol, size=13, color="white", line=dict(color=INK, width=2)))
    fig.update_layout(xaxis_title="Mean reversion a", yaxis_title="Short-rate vol σ (%)", hovermode="closest",
                      legend=dict(orientation="h", y=-0.2))
    return fig


def residuals(res_bp: pd.DataFrame) -> go.Figure:
    """Calibration residuals per swaption (index), one bar per calibration (column), on a common scale."""
    fig = go.Figure()
    for color, name in zip(SERIES, res_bp.columns):
        fig.add_bar(x=res_bp.index, y=res_bp[name], name=name, marker_color=color,
                    hovertemplate="%{x}: %{y:.2f} bp<extra></extra>")
    fig.add_hline(y=0, line=dict(color=AXIS, width=1))
    fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.05, hovermode="closest",
                      xaxis_title="Swaption (expiry x tenor)", yaxis_title="Model - market normal vol (bp)")
    return fig


def bermudan_vs_a(table: pd.DataFrame) -> go.Figure:
    """Bermudan and best European price against a, sigma recalibrated each time."""
    fig = go.Figure()
    fig.add_scatter(x=table.index, y=table["bermudan"], name="Bermudan 5y into 5y (tree)", line_color=ORANGE,
                    mode="lines+markers")
    fig.add_scatter(x=table.index, y=table["best_european"], name="Most expensive co-terminal European",
                    line_color=AQUA, mode="lines+markers")
    fig.update_layout(xaxis_title="Mean reversion a (σ recalibrated to the co-terminals)",
                      yaxis_title="Price (notional 100)")
    return fig


def price_vs_shift(prices: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for color, name in zip(SERIES, prices.columns):
        fig.add_scatter(x=prices.index, y=prices[name], name=name, line_color=color, mode="lines+markers")
    fig.add_hline(y=100, line=dict(color=MUTED, dash="dot", width=1))
    fig.update_layout(xaxis_title="Parallel shift of the curve (bp)", yaxis_title="Price (notional 100)")
    return fig


def key_rates(krd: pd.DataFrame) -> go.Figure:
    """Key-rate durations, one group per key (index), one bar per product (column)."""
    fig = go.Figure()
    for color, name in zip(SERIES, krd.columns):
        fig.add_bar(x=[f"{k:g}y" for k in krd.index], y=krd[name], name=name, marker_color=color,
                    hovertemplate="%{x}: %{y:.3f}<extra></extra>")
    fig.update_layout(barmode="group", bargap=0.25, bargroupgap=0.05, xaxis_title="Key rate",
                      yaxis_title="Key-rate duration", hovermode="closest")
    return fig
