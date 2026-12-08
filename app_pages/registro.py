from __future__ import annotations

import streamlit as st

from core.agents import extract_search_tokens
from core.cache_helpers import cached_agent_lookup, get_inventory_cached, mask_repo_path, section_bar
from core.indexer import index_stats
from core.inventory import save_valve_update

df = get_inventory_cached()
section_bar("MESA DE REGISTRO ASISTIDO · CIERRE DE VÁLVULAS CHECK")

# Si viene una válvula preseleccionada desde el Tablero
target = st.session_state.pop("reg_target", None)
if target:
    st.session_state["reg_planta"] = target[0]
    st.session_state["reg_filtro"] = "Todas"
    st.session_state["reg_target_num"] = target[1]

with st.container(border=True):
    c_f1, c_f2, c_f3, c_prev, c_next = st.columns([1.15, 1.35, 2.3, 0.55, 0.55], vertical_alignment="bottom")
    planta_f = c_f1.segmented_control("Planta", ["Planta I", "Planta II"], default="Planta II", key="reg_planta")
    filtro_f = c_f2.selectbox(
        "Cola de trabajo",
        ["Con pendientes", "Críticas y Altas pendientes", "Sin P/T", "DN / Clase faltante", "Todas"],
        key="reg_filtro",
    )

    sub = df[df["planta"] == planta_f].copy()
    if filtro_f == "Con pendientes":
        sub = sub[(sub["estado_pt"] != "Completa") | sub["dn_faltante"] | sub["clase_vacia"]]
    elif filtro_f == "Críticas y Altas pendientes":
        sub = sub[((sub["estado_pt"] != "Completa") | sub["dn_faltante"] | sub["clase_vacia"]) & sub["criticidad"].str.lower().isin(["crítica", "alta"])]
    elif filtro_f == "Sin P/T":
        sub = sub[sub["estado_pt"] != "Completa"]
    elif filtro_f == "DN / Clase faltante":
        sub = sub[sub["dn_faltante"] | sub["clase_vacia"]]

    if sub.empty:
        st.success("No hay válvulas bajo este filtro en esta planta.", icon=":material/check_circle:")
        st.stop()

    options = [
        f"N° {int(r.n_inv)} | {r.pid} | {r.criticidad or 'N/D'} | DN={r.dn or 'n/l'} | {r.estado_pt}"
        for r in sub.itertuples()
    ]

    idx_key = f"reg_idx_{planta_f}_{filtro_f}"
    if idx_key not in st.session_state:
        st.session_state[idx_key] = 0

    pre_num = st.session_state.pop("reg_target_num", None)
    if pre_num is not None:
        matches = [i for i, r in enumerate(sub.itertuples()) if int(r.n_inv) == int(pre_num)]
        if matches:
            st.session_state[idx_key] = matches[0]

    if st.session_state[idx_key] >= len(options):
        st.session_state[idx_key] = 0

    if c_prev.button("◀", help="Válvula anterior", width="stretch"):
        st.session_state[idx_key] = max(0, int(st.session_state[idx_key]) - 1)
    if c_next.button("▶", help="Siguiente válvula", width="stretch"):
        st.session_state[idx_key] = min(len(options) - 1, int(st.session_state[idx_key]) + 1)

    sel_idx = c_f3.selectbox(
        f"Válvula ({len(options)} en cola)",
        range(len(options)),
        format_func=lambda i: options[i],
        key=idx_key,
    )

row = sub.iloc[sel_idx].to_dict()

# Barra rápida de estado de la válvula y accesos directos al Visor/Buscador
with st.container(border=True):
    b1, b2, b3, b4, b5 = st.columns([1.4, 0.8, 0.8, 1.0, 1.0], vertical_alignment="center")
    b1.markdown(f"**{planta_f} · N° {int(row['n_inv'])}** — P&ID `{row['pid']}`")
    b2.caption(f"Criticidad: **{row['criticidad'] or 'N/D'}**")
    b3.caption(f"Estado P/T: **{row['estado_pt']}**")
    if b4.button("Abrir P&ID en Visor", icon=":material/preview:", width="stretch"):
        st.session_state["visor_query"] = row["pid"]
        st.switch_page("app_pages/visor_pdf.py")
    if b5.button("Buscar en Catálogo", icon=":material/manage_search:", width="stretch"):
        st.session_state["buscador_query"] = row["pid"]
        st.switch_page("app_pages/buscador_z.py")

col_left, col_right = st.columns([1.2, 1.0], gap="large")

with col_left:
    with st.container(border=True):
        st.caption(f"Fila Excel: `{int(row['fila_excel'])}` · Fluido: **{row['fluido'] or 'N/D'}** · Función: {row['categoria']}")
        st.write(f"**Descripción:** {row['desc'] or '—'}")
        st.write(f"**Línea adyacente (J):** `{row['linea_adj'] or '—'}` · **Instrumentos (L):** `{row['instr'] or '—'}`")

        with st.form(key=f"form_reg_{planta_f}_{int(row['n_inv'])}"):
            st.markdown("**1. Identificación en P&ID y tubería**")
            r1a, r1b, r1c = st.columns(3)
            new_dn = r1a.text_input("DN (E)", value=row["dn"])
            new_clase = r1b.text_input("Clase tubería (G)", value=row["clase"])
            new_tag = r1c.text_input("Tag de línea (H)", value=row["tag_linea"])
            new_eq = st.text_input("Equipo asociado (K)", value=row["equipo"])

            st.markdown("**2. Condiciones de Operación y Diseño**")
            new_ag = st.text_area("Condiciones P/T (AG)", value=row["cond_ag"], height=115)

            st.markdown("**3. Especificación de válvula y trazabilidad**")
            new_ae = st.text_input("Tipo de válvula (AE)", value=row["tipo_ae"])
            new_af = st.text_input("Material (AF)", value=row["material_af"])
            prefill_obs = st.session_state.pop("reg_prefill_obs", None)
            obs_default = f"{row['obs_ah']}\n{prefill_obs}".strip() if prefill_obs else row["obs_ah"]
            new_ah = st.text_area("Observaciones (AH)", value=obs_default, height=65)
            src_ref = st.text_input("Fuente verificada (para bitácora)", placeholder="Ej. 01-900-T31-TEC-004 Rev. 2 p. 45 / Levantamiento en campo")

            submitted = st.form_submit_button("Guardar en inventario maestro", icon=":material/save:", width="stretch")
            if submitted:
                updates = {
                    "dn": new_dn.strip(),
                    "clase": new_clase.strip(),
                    "tag_linea": new_tag.strip(),
                    "equipo": new_eq.strip(),
                    "tipo_ae": new_ae.strip(),
                    "material_af": new_af.strip(),
                    "cond_ag": new_ag.strip(),
                    "obs_ah": new_ah.strip(),
                }
                bak = save_valve_update(
                    plant=planta_f,
                    fila_excel=int(row["fila_excel"]),
                    n_inv=int(row["n_inv"]),
                    updates=updates,
                    source_ref=src_ref.strip() or "Registro manual asistido",
                )
                st.cache_data.clear()
                st.success(f"Registro guardado. Respaldo creado: `{bak.name}`", icon=":material/check_circle:")


@st.fragment
def _consulta_documental_fragment(planta: str, row_data: dict):
    with st.container(border=True):
        st.subheader("Consulta documental asistida")
        default_tokens = extract_search_tokens(row_data)
        tok_input = st.text_input(
            "Términos de búsqueda técnica (separados por coma)",
            value=", ".join(default_tokens),
            key=f"tok_{planta}_{int(row_data['n_inv'])}",
        )
        if index_stats() == 0:
            st.info("El catálogo documental aún no está cargado; pulsa **Actualizar catálogo** en la barra lateral.", icon=":material/info:")

        if st.button("Buscar en fuentes oficiales", icon=":material/search:", width="stretch", key=f"btn_lkp_{planta}_{int(row_data['n_inv'])}"):
            tokens = tuple(t.strip() for t in tok_input.split(",") if t.strip())
            st.session_state["last_lookup_key"] = (planta, int(row_data["n_inv"]), tokens)

        lkp_key = st.session_state.get("last_lookup_key")
        if lkp_key and lkp_key[0] == planta and lkp_key[1] == int(row_data["n_inv"]):
            res = cached_agent_lookup(planta, lkp_key[2])
            st.markdown("**Coincidencias en listas y tablas oficiales:**")
            if res["native_hits"]:
                for h in res["native_hits"][:10]:
                    st.markdown(f"- **{h['fuente']}** ({h['ubicacion']}): `{h['texto']}`")
            else:
                st.caption("Sin coincidencias en texto nativo para esos términos.")

            st.markdown("**Documentos relacionados en el repositorio:**")
            if res["file_hits"]:
                for fh in res["file_hits"][:10]:
                    st.markdown(f"- `{fh['name']}` ({fh['planta']}) — `{mask_repo_path(fh['full_path'])}`")
            else:
                st.caption("Sin documentos coincidentes en el catálogo.")


with col_right:
    _consulta_documental_fragment(planta_f, row)
