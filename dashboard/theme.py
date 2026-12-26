"""Premium dark-navy SaaS styling and Plotly theme helpers."""

import streamlit as st
import plotly.graph_objects as go
from config.settings import COLORS

CUSTOM_CSS = """
<style>
    /* Global layout & dark navy canvas */
    .stApp {
        background:
            radial-gradient(900px 500px at 88% -8%, rgba(139, 92, 246, 0.14), transparent 60%),
            radial-gradient(750px 450px at 10% -5%, rgba(56, 189, 248, 0.10), transparent 55%),
            #0B1120;
        color: #E2E8F0;
    }
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0D1526 0%, #09101E 100%);
        border-right: 1px solid #1E2D4A;
    }
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2.5rem;
        max-width: 1400px;
    }
    /* Typography */
    h1, h2, h3 {
        letter-spacing: -0.02em;
        color: #F8FAFC !important;
    }
    /* Hero header card */
    .hero-card {
        background: linear-gradient(135deg, rgba(17, 26, 46, 0.92) 0%, rgba(30, 27, 75, 0.72) 100%);
        border: 1px solid rgba(139, 92, 246, 0.30);
        border-radius: 16px;
        padding: 1.4rem 1.75rem;
        margin-bottom: 1.25rem;
        box-shadow: 0 8px 32px rgba(2, 6, 23, 0.45);
    }
    .hero-eyebrow {
        font-size: 0.72rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.12em;
        color: #A78BFA;
        margin-bottom: 0.3rem;
    }
    .hero-title {
        font-size: 1.75rem;
        font-weight: 800;
        color: #F8FAFC;
        margin: 0 0 0.25rem 0;
        line-height: 1.2;
    }
    .hero-sub {
        font-size: 0.95rem;
        color: #94A3B8;
        margin: 0;
    }
    /* KPI Glass Cards */
    .kpi-card {
        background: rgba(17, 26, 46, 0.82);
        border: 1px solid #243352;
        border-radius: 14px;
        padding: 1rem 1.15rem;
        height: 100%;
        backdrop-filter: blur(8px);
        transition: border-color 0.2s ease, transform 0.15s ease;
    }
    .kpi-card:hover {
        border-color: rgba(139, 92, 246, 0.55);
        transform: translateY(-1px);
    }
    .kpi-label {
        font-size: 0.72rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #94A3B8;
        margin-bottom: 0.35rem;
    }
    .kpi-value {
        font-size: 1.5rem;
        font-weight: 800;
        color: #F8FAFC;
        line-height: 1.15;
    }
    .kpi-delta {
        font-size: 0.78rem;
        margin-top: 0.3rem;
        font-weight: 600;
    }
    .kpi-pos { color: #34D399; }
    .kpi-neg { color: #F87171; }
    .kpi-neu { color: #38BDF8; }
    .kpi-warn { color: #FBBF24; }
    /* Insight / Verdict Callout */
    .callout {
        background: rgba(17, 26, 46, 0.75);
        border-left: 4px solid #8B5CF6;
        border-top: 1px solid #1F2D47;
        border-right: 1px solid #1F2D47;
        border-bottom: 1px solid #1F2D47;
        border-radius: 10px;
        padding: 0.9rem 1.15rem;
        margin: 0.65rem 0;
        font-size: 0.92rem;
        color: #CBD5E1;
    }
    .callout-green { border-left-color: #10B981; }
    .callout-red { border-left-color: #EF4444; }
    .callout-amber { border-left-color: #F59E0B; }
    .badge {
        display: inline-block;
        padding: 0.16rem 0.55rem;
        border-radius: 999px;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.03em;
    }
    .badge-pass { background: rgba(16, 185, 129, 0.18); color: #34D399; border: 1px solid rgba(16,185,129,0.4); }
    .badge-fail { background: rgba(239, 68, 68, 0.18); color: #F87171; border: 1px solid rgba(239,68,68,0.4); }
    .badge-warn { background: rgba(245, 158, 11, 0.18); color: #FBBF24; border: 1px solid rgba(245,158,11,0.4); }
    .badge-info { background: rgba(56, 189, 248, 0.18); color: #38BDF8; border: 1px solid rgba(56,189,248,0.4); }
    /* Sidebar brand pill */
    .brand-box {
        padding: 0.75rem 0.9rem;
        border-radius: 12px;
        background: linear-gradient(135deg, rgba(139,92,246,0.22), rgba(56,189,248,0.12));
        border: 1px solid rgba(139,92,246,0.35);
        margin-bottom: 1rem;
    }
    .brand-name { font-size: 1.08rem; font-weight: 800; color: #F8FAFC; margin: 0; }
    .brand-tag { font-size: 0.75rem; color: #A5B4FC; margin: 0.15rem 0 0 0; }
    /* Subtle dividers */
    hr { border-color: #1E2D4A !important; }
    /* Metrics & tables */
    div[data-testid="stDataFrame"] {
        border: 1px solid #243352;
        border-radius: 10px;
        overflow: hidden;
    }
</style>
"""


def inject_css() -> None:
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def render_hero(eyebrow: str, title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="hero-card">
            <div class="hero-eyebrow">{eyebrow}</div>
            <div class="hero-title">{title}</div>
            <p class="hero-sub">{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, delta: str = "", delta_class: str = "kpi-neu") -> None:
    delta_html = f'<div class="kpi-delta {delta_class}">{delta}</div>' if delta else ""
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            {delta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def style_plotly(fig: go.Figure, height: int = 380, title: str = None) -> go.Figure:
    """Apply consistent Zippto Night Owl dark theme to any Plotly figure."""
    layout_kwargs = dict(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(17,26,46,0.45)",
        font=dict(color=COLORS["text"], family="Inter, Segoe UI, sans-serif", size=12),
        margin=dict(l=44, r=24, t=48 if title else 28, b=42),
        legend=dict(
            bgcolor="rgba(0,0,0,0)",
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            font=dict(size=11, color=COLORS["muted"]),
        ),
        hoverlabel=dict(
            bgcolor="#0F172A",
            bordercolor="#334155",
            font=dict(color="#F8FAFC", size=12),
        ),
    )
    if title:
        layout_kwargs["title"] = dict(
            text=title, font=dict(size=14, color="#F1F5F9"), x=0.01, xanchor="left"
        )
    fig.update_layout(**layout_kwargs)
    fig.update_xaxes(
        gridcolor="rgba(148,163,184,0.10)",
        zerolinecolor="rgba(148,163,184,0.22)",
        linecolor="#243352",
        tickfont=dict(color="#94A3B8"),
    )
    fig.update_yaxes(
        gridcolor="rgba(148,163,184,0.10)",
        zerolinecolor="rgba(148,163,184,0.25)",
        linecolor="#243352",
        tickfont=dict(color="#94A3B8"),
    )
    return fig

