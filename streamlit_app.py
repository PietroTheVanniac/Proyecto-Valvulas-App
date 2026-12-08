from __future__ import annotations

import streamlit as st

from core.cache_helpers import LOGO_PATH, get_inventory_cached
from core.indexer import build_z_index, index_stats
from core.inventory import EXCEL_PATH, compute_summary

st.set_page_config(
    page_title="Tablero de Integridad METOR · Válvulas Check",
    page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else ":material/engineering:",
    layout="wide",
)

with st.sidebar:
    if LOGO_PATH.exists():
        st.image(str(LOGO_PATH), width=150)
    st.caption("Integridad Mecánica y Procesos · Planta I (`3480`) y Planta II (`3827`)")
    st.divider()

    if EXCEL_PATH.exists():
        df_side = get_inventory_cached()
        stats = compute_summary(df_side)["Total"]
        pct = (stats["op_dis"] / stats["total"] * 100) if stats["total"] else 0.0
        st.markdown("#### :material/inventory_2: Inventario activo")
        st.progress(pct / 100.0, text=f"Cobertura Op.+Dis.: **{pct:.1f} %** ({stats['op_dis']}/{stats['total']})")
        st.caption(f"Base: `{EXCEL_PATH.name}` · Pendientes P/T: **{stats['sin_pt']}**")
    else:
        st.error(f"No se encontró el inventario en `{EXCEL_PATH}`", icon=":material/error:")

    st.divider()
    n_files = index_stats()
    st.markdown("#### :material/library_books: Base documental")
    st.caption(f"Modo **Solo lectura** · **{n_files:,}** documentos")
    if st.button("Actualizar catálogo", icon=":material/refresh:", width="stretch"):
        with st.spinner("Actualizando catálogo técnico..."):
            total_idx = build_z_index()
        st.cache_data.clear()
        st.success(f"Catálogo actualizado: {total_idx:,} documentos.", icon=":material/check_circle:")
        st.rerun()

pg = st.navigation(
    {
        "Análisis e Inventario": [
            st.Page("app_pages/dashboard.py", title="Tablero e inventario", icon=":material/analytics:", default=True),
        ],
        "Ingeniería y Cierre": [
            st.Page("app_pages/consola_ordenes.py", title="Consola de órdenes", icon=":material/terminal:"),
            st.Page("app_pages/registro.py", title="Mesa de registro asistido", icon=":material/edit_document:"),
            st.Page("app_pages/visor_pdf.py", title="Visor de planos y listas", icon=":material/preview:"),
            st.Page("app_pages/buscador_z.py", title="Buscador documental", icon=":material/manage_search:"),
        ],
    }
)
pg.run()
