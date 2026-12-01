"""Shared plotly look for the three projects: white surface, recessive grid, fixed series order."""

from pathlib import Path

import plotly.graph_objects as go
import plotly.io as pio

BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = (
    "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647",
)
SERIES = [BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED]
INK, MUTED, GRID, AXIS = "#191919", "#666666", "#e6e6e6", "#b5b5b5"
SEQUENTIAL = ["#f0f6fe", "#cce3fd", "#84b9f3", "#257de0", "#0b4a94"]

_axis = dict(gridcolor=GRID, linecolor=AXIS, zeroline=False, ticks="outside", tickcolor=AXIS,
             title_font_color=MUTED, tickfont_color=MUTED)

pio.templates["quant"] = go.layout.Template(
    layout=dict(
        font=dict(family="Inter, Helvetica, Arial, sans-serif", size=13, color=INK),
        title=dict(x=0.0, xanchor="left", font_size=17),
        paper_bgcolor="white",
        plot_bgcolor="white",
        colorway=SERIES,
        xaxis=_axis,
        yaxis=_axis,
        legend=dict(bgcolor="rgba(0,0,0,0)", font_color=INK),
        hovermode="x unified",
        margin=dict(l=70, r=30, t=80, b=60),
    ),
    data=dict(scatter=[go.Scatter(line_width=2, marker_size=8)]),
)
pio.templates.default = "quant"


def titled(fig: go.Figure, title: str, subtitle: str = "") -> go.Figure:
    """Headline states the finding, subtitle the scope."""
    text = f"{title}<br><span style='font-size:13px;color:{MUTED}'>{subtitle}</span>" if subtitle else title
    return fig.update_layout(title_text=text, margin_t=110 if subtitle else 80)


def save(fig: go.Figure, path: str | Path, width=1000, height=500) -> None:
    """Static PNG for the markdown docs (GitHub does not render plotly)."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fig.write_image(path, width=width, height=height, scale=2)
