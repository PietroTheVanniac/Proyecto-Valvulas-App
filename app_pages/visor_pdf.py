from __future__ import annotations

from pathlib import Path

import streamlit as st

from core.cache_helpers import cached_render_pdf, cached_search_z, mask_repo_path, section_bar
from core.indexer import CURATED_DOCS, index_stats

section_bar("VISOR DE PLANOS P&ID Y LISTAS OFICIALES")

top1, top2 = st.columns([3.0, 1.1], vertical_alignment="center")
top1.caption("Inspección visual de planos P&ID, Line Index y hojas de datos con navegación rápida por página.")
if top2.button("Volver a Mesa de Registro", icon=":material/arrow_back:", width="stretch"):
    st.switch_page("app_pages/registro.py")

pre_q = st.session_state.pop("visor_query", None)
pre_pdf = st.session_state.pop("visor_pdf_path", None)
if pre_q is not None:
    st.session_state["visor_q_input"] = pre_q


@st.fragment
def _visor_fragment(initial_pdf: str | None = None):
    with st.container(border=True):
        c1, c2 = st.columns([1.8, 1.2], vertical_alignment="bottom")
        pdf_choices = [d["path"] for d in CURATED_DOCS if d["path"].lower().endswith(".pdf")]
        if initial_pdf and initial_pdf not in pdf_choices:
            pdf_choices = [initial_pdf] + pdf_choices
        sel_curated = c1.selectbox(
            "Documento oficial curado",
            pdf_choices,
            format_func=lambda p: f"{Path(p).name}",
        )
        q_filter = c2.text_input(
            "O busca cualquier PDF del catálogo",
            placeholder="Ej. 3827 B270-62011, M321, K-640D...",
            key="visor_q_input",
        )

        target_pdf = sel_curated
        if q_filter.strip() and index_stats() > 0:
            hits = [r for r in cached_search_z(q_filter.strip(), planta="Todas", limit=30) if r["ext"] == ".pdf"]
            if hits:
                hit_paths = [h["full_path"] for h in hits]
                target_pdf = st.selectbox(
                    "PDF encontrado en catálogo",
                    hit_paths,
                    format_func=lambda p: f"{Path(p).name}  ({mask_repo_path(p)})",
                )
            else:
                st.caption("Sin PDFs coincidentes para ese filtro; mostrando documento curado.")

    with st.container(border=True):
        p_key = f"visor_page_{Path(target_pdf).name}"
        if p_key not in st.session_state:
            st.session_state[p_key] = 1

        col_nav1, col_nav2, col_nav3, col_nav4 = st.columns([0.8, 0.8, 1.2, 1.2], vertical_alignment="bottom")
        if col_nav1.button("Anterior", icon=":material/chevron_left:", width="stretch"):
            st.session_state[p_key] = max(1, int(st.session_state[p_key]) - 1)
        if col_nav2.button("Siguiente", icon=":material/chevron_right:", width="stretch"):
            st.session_state[p_key] = int(st.session_state[p_key]) + 1
        page_num = col_nav3.number_input("Página", min_value=1, step=1, key=p_key)
        dpi = col_nav4.segmented_control("Resolución (DPI)", [110, 150, 220], default=150)

        png_bytes, total_p = cached_render_pdf(target_pdf, int(page_num), int(dpi or 150))
        if png_bytes:
            st.caption(f"**{Path(target_pdf).name}** — Página **{min(int(page_num), total_p)}** de **{total_p}**")
            st.image(png_bytes, width="stretch", alt=f"Página {page_num} de {Path(target_pdf).name}")
        else:
            st.warning("No se pudo renderizar el documento PDF seleccionado.")


_visor_fragment(pre_pdf)
