"""Reusable UI cards, priority badges, and Plotly dark theme utilities."""

import plotly.graph_objects as go
import streamlit as st

from utils.helpers import safe_escape


def priority_badge_html(label: str) -> str:
    """Return an accessible icon+text HTML badge for a priority tier."""
    mapping = {
        "Critical": ("sg-badge-critical", "&#9888;", "Critical"),
        "High": ("sg-badge-high", "&#9650;", "High"),
        "Medium": ("sg-badge-medium", "&#9679;", "Medium"),
        "Low": ("sg-badge-low", "&#10003;", "Low"),
    }
    cls, icon, text = mapping.get(label, ("sg-badge-medium", "&#9679;", safe_escape(label)))
    return f'<span class="sg-badge {cls}"><span>{icon}</span><span>{text}</span></span>'


def render_metric_card(label: str, value: str, subtitle: str = "") -> None:
    """Render a styled dark KPI card."""
    st.markdown(
        f"""
        <div class="sg-card">
            <div class="sg-metric-label">{safe_escape(label)}</div>
            <div class="sg-metric-value">{safe_escape(value)}</div>
            <div class="sg-metric-sub">{safe_escape(subtitle)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_empty_state(title: str, description: str) -> None:
    """Render a consistent empty-state card."""
    st.markdown(
        f"""
        <div class="sg-empty-state">
            <h4 style="margin-top:0;color:#F8FAFC;">{safe_escape(title)}</h4>
            <p style="margin-bottom:0;">{safe_escape(description)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def apply_dark_plotly_layout(fig: go.Figure, height: int = 340, title: str = "") -> go.Figure:
    """Apply consistent STUDYGENIUS AI dark palette styling to Plotly charts."""
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color="#F8FAFC")) if title else None,
        paper_bgcolor="rgba(17, 24, 39, 0)",
        plot_bgcolor="rgba(17, 24, 39, 0.45)",
        font=dict(color="#CBD5E1", family="Inter, sans-serif", size=12),
        height=height,
        margin=dict(l=24, r=20, t=44 if title else 24, b=32),
        legend=dict(
            bgcolor="rgba(15, 23, 42, 0.6)",
            bordercolor="#334155",
            borderwidth=1,
            font=dict(color="#E2E8F0"),
        ),
        xaxis=dict(gridcolor="rgba(51, 65, 85, 0.45)", zerolinecolor="#334155"),
        yaxis=dict(gridcolor="rgba(51, 65, 85, 0.45)", zerolinecolor="#334155"),
    )
    return fig

