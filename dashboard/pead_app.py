"""Team Magic app: the presentation first, the full project dashboard second.

Run from the repository root:

    streamlit run dashboard/pead_app.py

Presentation only: both pages read committed files in ``outputs/``.
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

import presentation  # noqa: E402

st.set_page_config(page_title="Team Magic · Earnings calls and stock reactions", page_icon="📈", layout="wide")

st.navigation(
    [
        st.Page(presentation.render, title="Presentation", icon=":material/slideshow:", default=True),
        st.Page("project_dashboard.py", title="Full project dashboard", icon=":material/dashboard:"),
    ],
    position="top",
).run()
