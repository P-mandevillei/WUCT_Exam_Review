"""Local WUCT branding shared by the review and demo pages."""

import base64
from functools import lru_cache
from html import escape
from pathlib import Path

import streamlit as st


ASSETS = Path(__file__).with_name("assets")
HOME = "https://wuctwustl.org/"


@lru_cache
def asset_url(filename):
    mime = "image/svg+xml" if filename.endswith(".svg") else "font/woff2"
    data = base64.b64encode((ASSETS / filename).read_bytes()).decode("ascii")
    return f"data:{mime};base64,{data}"


def stylesheet():
    css = (ASSETS / "app.css").read_text(encoding="utf-8")
    for filename in ("lora.woff2", "open-sans.woff2", "chart.svg", "molecules.svg"):
        css = css.replace(filename, asset_url(filename))
    return css


def configure():
    logo = str(ASSETS / "wuct.png")
    st.set_page_config(page_title="WUCT Exam Review", page_icon=logo, layout="wide")
    st.logo(logo, size="large", link=HOME)
    st.html(f"<style>{stylesheet()}</style>")


def masthead(title, description):
    st.html(f"""
        <div class="wuct-mast">
            <small>Washington University Chemistry Tournament</small>
            <h1>{escape(title)}</h1>
            <p>{escape(description)}</p>
        </div>
    """)


def demo_card(page):
    with st.container(key="demo-card"):
        st.subheader("Try the demo", anchor=False)
        st.write("Compare two divisions and explore question statistics using fictional scores.")
        st.page_link(
            page, label="View demo analysis", icon=":material/arrow_forward:",
            icon_position="right",
        )
