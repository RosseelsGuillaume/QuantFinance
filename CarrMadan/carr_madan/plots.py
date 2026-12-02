"""Plotly figures of the notebook. Headlines are set by the caller with common.plotting.titled."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from common.plotting import AXIS, BLUE, INK, MUTED, ORANGE, SEQUENTIAL, SERIES


def lines(table: pd.DataFrame, x_title: str, y_title: str, log_x=False, log_y=False, markers=True) -> go.Figure:
    """One line per column of `table` against its index."""
    fig = go.Figure()
    for color, name in zip(SERIES, table.columns):
        fig.add_scatter(x=table.index, y=table[name], name=str(name), line_color=color,
                        mode="lines+markers" if markers else "lines")
    fig.update_xaxes(title_text=x_title, type="log" if log_x else None)
    fig.update_yaxes(title_text=y_title, type="log" if log_y else None)
    return fig


def smiles(quotes: pd.DataFrame, expiries, models: dict[str, pd.DataFrame] | None = None, cols=3) -> go.Figure:
    """Market implied vols (dots) per expiry, and model smiles (lines, columns expiry, k, iv) if given."""
    rows = -(-len(expiries) // cols)
    titles = [f"{pd.Timestamp(e):%d %b %Y}" for e in expiries]
    fig = make_subplots(rows=rows, cols=cols, subplot_titles=titles, shared_yaxes=True,
                        horizontal_spacing=0.04, vertical_spacing=0.12)
    for n, expiry in enumerate(expiries):
        r, c = n // cols + 1, n % cols + 1
        mkt = quotes[quotes["expiry"] == expiry]
        fig.add_scatter(x=mkt["k"], y=100 * mkt["iv"], mode="markers", name="Market (mid)", legendgroup="mkt",
                        showlegend=n == 0, marker=dict(color="white", size=6, line=dict(color=INK, width=1)),
                        row=r, col=c)
        for color, (name, curve) in zip(SERIES, (models or {}).items()):
            sl = curve[curve["expiry"] == expiry]
            fig.add_scatter(x=sl["k"], y=100 * sl["iv"], mode="lines", name=name, legendgroup=name,
                            showlegend=n == 0, line_color=color, row=r, col=c)
    fig.update_xaxes(title_text="ln(K/F)", row=rows)
    fig.update_yaxes(title_text="Implied vol (%)", col=1)
    fig.update_layout(height=320 * rows, legend=dict(orientation="h", y=1.02, x=1, xanchor="right", yanchor="bottom"),
                      hovermode="closest")
    return fig


def parity_rates(table: pd.DataFrame) -> go.Figure:
    """Implied r and q per expiry; hollow markers where the DF was interpolated."""
    fig = go.Figure()
    for column, color, name in (("r", BLUE, "r (from DF)"), ("q", ORANGE, "q (from F and DF)")):
        for status, symbol in (("parity", "circle"), ("DF interpolated", "circle-open")):
            sel = table[table["status"] == status]
            fig.add_scatter(x=sel["T"], y=100 * sel[column], mode="markers", name=f"{name}, {status}",
                            marker=dict(color=color, symbol=symbol, size=8, line_width=1.5))
    fig.update_xaxes(title_text="Maturity (years)", type="log")
    fig.update_yaxes(title_text="Continuously compounded rate (%)")
    fig.update_layout(hovermode="closest", legend=dict(orientation="h", y=-0.2))
    return fig


def parity_regression(pairs: pd.DataFrame, DF: float, F: float) -> go.Figure:
    fig = go.Figure()
    fig.add_scatter(x=pairs["strike"], y=pairs["call"] - pairs["put"], mode="markers", name="C − P (mids)",
                    marker=dict(color=BLUE))
    K = np.array([pairs["strike"].min(), pairs["strike"].max()])
    fig.add_scatter(x=K, y=DF * (F - K), mode="lines", name=f"DF·(F − K), DF = {DF:.5f}, F = {F:,.2f}",
                    line=dict(color=INK, dash="dash", width=1.5))
    fig.update_layout(xaxis_title="Strike", yaxis_title="Call − put", hovermode="closest",
                      legend=dict(orientation="h", y=-0.2))
    return fig


def residual_heatmap(quotes: pd.DataFrame, fits: dict[str, pd.DataFrame], bins=np.linspace(-2, 2, 9)) -> go.Figure:
    """Mean IV error (model − market, vol points) by expiry and standardised-moneyness bucket, one panel per model."""
    fig = make_subplots(rows=1, cols=len(fits), subplot_titles=list(fits), shared_yaxes=True, horizontal_spacing=0.03)
    centres = (bins[:-1] + bins[1:]) / 2
    for n, (name, q) in enumerate(fits.items(), start=1):
        err = 100 * (q["model_iv"] - q["iv"])
        grid = err.groupby([q["expiry"].dt.strftime("%Y-%m-%d"), pd.cut(q["std_moneyness"], bins)],
                           observed=False).mean().unstack()
        fig.add_heatmap(x=centres, y=grid.index, z=grid.to_numpy(), zmid=0, zmin=-2, zmax=2, colorscale="RdBu_r",
                        showscale=n == 1, colorbar_title="vol pts", row=1, col=n,
                        hovertemplate="%{y}<br>moneyness %{x:.1f}<br>%{z:.2f} vol pts<extra></extra>")
    fig.update_xaxes(title_text="ln(K/F) / (σ_ATM √T)")
    fig.update_layout(height=700, hovermode="closest")
    return fig


def density(slices: dict[str, pd.DataFrame]) -> go.Figure:
    """Risk-neutral densities q(K) = ∂²C/∂K² / DF, one line per label."""
    fig = go.Figure()
    for color, (name, s) in zip(SERIES, slices.items()):
        fig.add_scatter(x=s["strike"], y=s["density"], name=name, line_color=color, mode="lines")
    fig.add_hline(y=0, line=dict(color=AXIS, width=1))
    fig.update_layout(xaxis_title="Strike", yaxis_title="Density", legend=dict(orientation="h", y=-0.2))
    return fig


def mc_vs_fft(table: pd.DataFrame) -> go.Figure:
    """Monte Carlo estimates with 95 % intervals against the Carr-Madan price (columns strike, mc, se, fft, label)."""
    fig = go.Figure()
    for color, (label, g) in zip(SERIES, table.groupby("label", sort=False)):
        fig.add_scatter(x=g["strike"], y=g["mc"] - g["fft"], mode="markers", name=label, marker_color=color,
                        error_y=dict(type="data", array=1.96 * g["se"], color=color, thickness=1.5))
    fig.add_hline(y=0, line=dict(color=MUTED, width=1, dash="dash"))
    fig.update_layout(xaxis_title="Strike", yaxis_title="Monte Carlo − Carr-Madan (index points)",
                      hovermode="closest", legend=dict(orientation="h", y=-0.2))
    return fig


def heat(table: pd.DataFrame, x_title: str, y_title: str, z_title: str, log=True) -> go.Figure:
    """Generic heatmap of a 2D table (e.g. FFT error over N and η)."""
    z = np.log10(table.to_numpy()) if log else table.to_numpy()
    fig = go.Figure(go.Heatmap(x=[str(c) for c in table.columns], y=[str(i) for i in table.index], z=z,
                               colorscale=SEQUENTIAL[::-1], colorbar_title=z_title,
                               text=table.map(lambda v: f"{v:.0e}").to_numpy(), texttemplate="%{text}"))
    fig.update_layout(xaxis_title=x_title, yaxis_title=y_title, hovermode="closest")
    return fig


def parameter_effects(effects: dict[str, pd.DataFrame]) -> go.Figure:
    """Smile response to each parameter: one panel per parameter, columns of each table are bumped smiles."""
    fig = make_subplots(rows=1, cols=len(effects), subplot_titles=list(effects), shared_yaxes=True,
                        horizontal_spacing=0.02)
    for n, table in enumerate(effects.values(), start=1):
        for color, column in zip((MUTED, INK, ORANGE), table.columns):
            fig.add_scatter(x=table.index, y=100 * table[column], name=str(column), line_color=color,
                            showlegend=n == 1, mode="lines", row=1, col=n)
    fig.update_xaxes(title_text="ln(K/F)")
    fig.update_yaxes(title_text="Implied vol (%)", col=1)
    fig.update_layout(legend=dict(orientation="h", y=-0.25), hovermode="closest")
    return fig
