"""Reproducible fictional scores and a worked example for the demo page."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analysis import build_report_model
from constants import GOLD, GREEN
from helper import normalize_total_sc


def demo_model():
    rng = np.random.default_rng(2718)
    names = ["Lower Division", "Higher Division"]
    frames = []
    # Each fictional student has a shared ability across ten five-point questions.
    difficulties = np.array([-1.7, -.3, .45, -.75, 1.0, 0, -.5, .1, .65, 2.6])
    slopes = np.array([.6, 1.5, 1.8, .8, 1.6, 1.4, .9, -.35, 1.5, .45])
    for division, shift in enumerate((-.35, .55)):
        ability = rng.normal(shift, 1, (100, 1))
        logits = ability * slopes - difficulties
        # Deliberate anomaly for readers to investigate in the comparison.
        logits[:, 7] += 1.3 if division == 0 else -1.3
        points = rng.binomial(5, 1 / (1 + np.exp(-logits)))
        frame = pd.DataFrame(
            points,
            columns=[f"Question {i + 1} (5.0 pts)" for i in range(points.shape[1])],
        )
        frame["Name"] = [f"Demo-{division}-{i:03}" for i in range(len(frame))]
        frame["Total Score"] = points.sum(axis=1)
        frames.append(normalize_total_sc(frame))
    return build_report_model(frames, names)


def show_example(model):
    st.header("Average score by question", anchor=False)
    lower, higher = model.exams
    averages = [exam.summary["avg"] for exam in model.exams]
    gap = (averages[0] - averages[1]).argmax()
    st.write(
        f"Question {gap + 1} stands out. The lower division earned "
        f"**{averages[0].iloc[gap]:.0%}** of the available points, compared with "
        f"**{averages[1].iloc[gap]:.0%}** in the higher division. "
        "Check the wording and scoring rubric for this unexpected gap."
    )
    fig = go.Figure()
    for exam, color in ((lower, GREEN), (higher, GOLD)):
        fig.add_bar(
            name=exam.display_name,
            x=[f"Q{i + 1}" for i in range(len(exam.summary))],
            y=exam.summary["avg"],
            marker_color=color,
            hovertemplate="%{x} · %{y:.1%}<extra>%{fullData.name}</extra>",
        )
    fig.update_layout(
        template="plotly_white", height=340, bargap=.28, bargroupgap=.09,
        font=dict(family="Open Sans, Arial, sans-serif", size=14, color="#212529"),
        margin=dict(l=5, r=10, t=10, b=5),
        legend=dict(orientation="h", y=1.03, yanchor="bottom"),
        yaxis=dict(range=[0, 1], tickformat=".0%", gridcolor="#dce7df"),
        xaxis=dict(type="category"),
    )
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False})
