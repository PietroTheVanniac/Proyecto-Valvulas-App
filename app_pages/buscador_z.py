from __future__ import annotations

from pathlib import Path

import streamlit as st

from core.cache_helpers import (
    cached_search_excel,
    cached_search_pdf,
    cached_search_z,
    mask_repo_path,
    section_bar,
)
from core.indexer import CURATED_DOCS, index_stats

section_bar("BUSCADOR DOCUMENTAL DE INGENIERÍA")
st.caption("Consulta rápida sobre el catálogo técnico de Planta I (`3480`) y Planta II (`3827`), y búsqueda de texto dentro de listas y especificaciones.")

pre_q = st.session_state.pop("buscador_query", None)
if pre_q is not None:
    st.session_state["busc_cat_q"] = pre_q

tab_idx, tab_doc = st.tabs(["Catálogo documental", "Buscar dentro de documento"])

with tab_idx:
    n_idx = index_stats()
    if n_idx == 0:
        st.warning("El catálogo documental aún no está cargado. Usa **Actualizar catálogo** en la barra lateral.", icon=":material/warning:")
    c1, c2 = st.columns([2.5, 1.2], vertical_alignment="bottom")
    q = c1.text_input("Buscar plano, dossier o especificación", placeholder="Ej. B270-62011, K-640D, M321, N-154", key="busc_cat_q")
    pl_filter = c2.segmented_control("Filtrar planta", ["Todas", "Planta I", "Planta II"], default="Todas")
    if q.strip() and n_idx > 0:
        rows = cached_search_z(q.strip(), planta=pl_filter, limit=80)
        clean_rows = [
            {
                "Planta": r["planta"],
                "Documento": r["name"],
                "Tipo": r["ext"],
                "Ubicación": mask_repo_path(r["folder"]),
                "Tamaño (KB)": r["size_kb"],
            }
            for r in rows
        ]
        st.caption(f"Encontrados **{len(clean_rows)}** documentos.")
        st.dataframe(clean_rows, width="stretch", hide_index=True)

        pdf_rows = [r for r in rows if r["ext"] == ".pdf"]
        if pdf_rows:
            p1, p2 = st.columns([3.0, 1.2], vertical_alignment="bottom")
            sel_pdf = p1.selectbox(
                "Abrir PDF encontrado en Visor",
                [r["full_path"] for r in pdf_rows],
                format_func=lambda p: f"{Path(p).name}  ({mask_repo_path(p)})",
            )
            if p2.button("Abrir en Visor", icon=":material/preview:", width="stretch"):
                st.session_state["visor_pdf_path"] = sel_pdf
                st.switch_page("app_pages/visor_pdf.py")

    st.markdown("#### Documentos maestros curados")
    curated_view = [
        {"Planta": d["planta"], "Tipo": d["tipo"], "Documento": Path(d["path"]).name, "Nota": d["nota"]}
        for d in CURATED_DOCS
    ]
    st.dataframe(curated_view, width="stretch", hide_index=True)

with tab_doc:
    doc_paths = [d["path"] for d in CURATED_DOCS]
    c_d1, c_d2 = st.columns([2.2, 1.3], vertical_alignment="bottom")
    sel_doc = c_d1.selectbox("Documento curado", doc_paths, format_func=lambda p: f"{Path(p).name}")
    q_doc = c_d2.text_input("Texto / tag a buscar dentro", placeholder="Ej. N-15492, SCL-13426, K-640D")

    if st.button("Buscar dentro del archivo", icon=":material/find_in_page:", width="content"):
        if not q_doc.strip():
            st.warning("Ingresa un término de búsqueda.")
        elif sel_doc.lower().endswith(".pdf"):
            hits = cached_search_pdf(sel_doc, q_doc.strip())
            if hits:
                st.dataframe(hits, width="stretch", hide_index=True)
            else:
                st.info("Sin coincidencias en texto nativo.")
        elif sel_doc.lower().endswith((".xls", ".xlsx")):
            hits = cached_search_excel(sel_doc, q_doc.strip())
            if hits:
                st.dataframe(hits, width="stretch", hide_index=True)
            else:
                st.info("Sin coincidencias en el libro Excel.")
