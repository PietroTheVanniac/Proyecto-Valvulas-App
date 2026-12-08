from __future__ import annotations

import base64
from pathlib import Path

import streamlit as st

from core.agents import run_agent_lookup
from core.indexer import render_pdf_page_png, search_excel_text, search_pdf_text, search_z_index
from core.inventory import EXCEL_PATH, load_inventory

APP_DIR = Path(__file__).resolve().parent.parent
LOGO_PATH = APP_DIR / "assets" / "logo_metor.png"


def mask_repo_path(full_path: str) -> str:
    if len(full_path) >= 3 and full_path[1:3] == ":\\":
        return "Repositorio\\" + full_path[3:]
    return full_path


def section_bar(title: str) -> None:
    st.html(
        f"""
        <div style="display:flex;align-items:stretch;background:#0A1533;color:#FAFAFA;border-radius:4px;overflow:hidden;margin:8px 0 12px 0;">
          <div style="flex:1;padding:8px 16px;font-size:13px;font-weight:700;letter-spacing:0.06em;text-transform:uppercase;">{title}</div>
          <div style="display:flex;align-items:center;padding:0 14px;color:#25AEE3;font-weight:700;font-size:14px;letter-spacing:0.15em;">//</div>
          <div style="width:28px;background:#25AEE3;"></div>
        </div>
        """
    )


@st.cache_data(ttl=60)
def get_inventory_cached():
    return load_inventory(EXCEL_PATH)


@st.cache_data(ttl=300, max_entries=64)
def cached_agent_lookup(planta: str, tokens: tuple[str, ...]):
    return run_agent_lookup(planta, list(tokens))


@st.cache_data(ttl=300, max_entries=40)
def cached_render_pdf(pdf_path: str, page_num: int, dpi: int):
    return render_pdf_page_png(pdf_path, page_num, dpi=dpi)


@st.cache_data(ttl=300, max_entries=64)
def cached_search_z(query: str, planta: str, limit: int = 80):
    return search_z_index(query, planta=planta, limit=limit)


@st.cache_data(ttl=300, max_entries=64)
def cached_search_pdf(pdf_path: str, query: str):
    return search_pdf_text(pdf_path, query)


@st.cache_data(ttl=300, max_entries=64)
def cached_search_excel(xls_path: str, query: str):
    return search_excel_text(xls_path, query)


@st.cache_data
def get_logo_base64() -> str:
    if LOGO_PATH.exists():
        return base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
    return ""
