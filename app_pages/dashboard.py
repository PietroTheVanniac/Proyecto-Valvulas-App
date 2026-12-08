from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from core.cache_helpers import get_inventory_cached, get_logo_base64
from core.inventory import LOG_CSV, compute_summary

df = get_inventory_cached()
summary = compute_summary(df)
tot = summary["Total"]
p1 = summary["Planta I"]
p2 = summary["Planta II"]

pct_global = (tot["op_dis"] / tot["total"] * 100) if tot["total"] else 0.0
pct_p1 = (p1["op_dis"] / p1["total"] * 100) if p1["total"] else 0.0
pct_p2 = (p2["op_dis"] / p2["total"] * 100) if p2["total"] else 0.0

logo_b64 = get_logo_base64()
logo_html = (
    f'<img src="data:image/png;base64,{logo_b64}" alt="METOR S.A." style="height:54px;width:auto;display:block;" />'
    if logo_b64
    else ""
)


def section_bar(title: str) -> None:
    st.html(
        f"""
        <div style="display:flex;align-items:stretch;background:#0A1533;color:#FAFAFA;border-radius:4px;overflow:hidden;margin:12px 0 12px 0;">
          <div style="flex:1;padding:9px 16px;font-size:13px;font-weight:700;letter-spacing:0.06em;text-transform:uppercase;">{title}</div>
          <div style="display:flex;align-items:center;padding:0 14px;color:#25AEE3;font-weight:700;font-size:14px;letter-spacing:0.15em;">//</div>
          <div style="width:28px;background:#25AEE3;"></div>
        </div>
        """
    )


def kpi_card(label: str, value: str, subtext: str) -> str:
    return f"""
    <div style="background:#FFFFFF;border:1px solid #D7E1EE;border-radius:6px;padding:14px 16px;height:100%;">
      <div style="display:flex;align-items:center;gap:7px;font-size:11.5px;font-weight:700;letter-spacing:0.06em;text-transform:uppercase;color:#181818;">
        <span style="display:inline-block;width:7px;height:13px;background:#0A1533;border-radius:1px;"></span>
        <span>{label}</span>
      </div>
      <div style="font-size:30px;font-weight:800;color:#0A1533;margin:6px 0 4px 0;line-height:1.1;">{value}</div>
      <div style="font-size:12.5px;color:#555555;line-height:1.35;">{subtext}</div>
    </div>
    """


def grouped_bar_chart(data_df: pd.DataFrame, cat_col: str, height: int = 400):
    base = alt.Chart(data_df).encode(
        y=alt.Y(
            f"{cat_col}:N",
            sort="-x",
            title=None,
            axis=alt.Axis(labelLimit=380, labelFontSize=13, labelPadding=8),
        ),
        x=alt.X(
            "Cantidad:Q",
            title="Cantidad de válvulas",
            axis=alt.Axis(labelFontSize=12, titleFontSize=13),
        ),
        yOffset=alt.YOffset("Planta:N"),
    )

    bars = base.mark_bar(cornerRadiusEnd=3, height=16).encode(
        color=alt.Color(
            "Planta:N",
            scale=alt.Scale(domain=["Planta I", "Planta II"], range=["#0A1533", "#25AEE3"]),
            legend=alt.Legend(orient="top", title=None, labelFontSize=13, symbolSize=140),
        ),
        tooltip=[cat_col, "Planta", "Cantidad"],
    )

    labels = base.mark_text(align="left", dx=5, fontSize=12, fontWeight="bold", color="#181818").encode(
        text=alt.Text("Cantidad:Q")
    )

    return (bars + labels).properties(height=height).configure_view(strokeWidth=0)


# --- HERO BANNER: ANCHO COMPLETO Y ALTURA COMPACTA ---
st.html(
    f"""
    <div style="position:relative;overflow:hidden;background:#0A1533;color:#FAFAFA;padding:16px 30px;border-radius:8px;width:100%;margin-bottom:12px;border:1px solid #1E3A5F;">
      <div style="position:absolute;top:0;right:0;bottom:0;width:38%;background:#123A6E;clip-path:polygon(24% 0,100% 0,100% 100%,0 100%);"></div>
      <div style="position:absolute;top:0;right:0;bottom:0;width:calc(38% + 4px);background:#25AEE3;clip-path:polygon(24% 0,calc(24% + 4px) 0,4px 100%,0 100%);"></div>
      <div style="position:relative;z-index:1;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:20px;">
        <div style="display:flex;align-items:center;gap:18px;">
          {logo_html}
          <div>
            <div style="font-size:12px;font-weight:700;letter-spacing:0.09em;text-transform:uppercase;color:#B8CBE0;margin-bottom:3px;">
              INTEGRIDAD MECÁNICA <span style="color:#25AEE3;margin:0 6px;">•</span> P&amp;ID 2023 <span style="color:#25AEE3;margin:0 6px;">•</span> SURVEY AON
            </div>
            <div style="font-size:30px;font-weight:800;line-height:1.05;text-transform:uppercase;letter-spacing:-0.01em;">
              INVENTARIO DE <span style="color:#D9261E;">VÁLVULAS CHECK</span> · METOR S.A.
            </div>
            <div style="margin-top:4px;font-size:13px;color:#D7E1EE;">
              Base: <strong style="color:#FFFFFF;">v5_final</strong> &nbsp;·&nbsp; Planta I (<strong style="color:#FFFFFF;">3480</strong>): {p1['total']} &nbsp;·&nbsp; Planta II (<strong style="color:#FFFFFF;">3827</strong>): {p2['total']}
            </div>
          </div>
        </div>
        <div style="text-align:right;padding-right:6px;">
          <div style="font-size:11px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;color:#B8CBE0;">COBERTURA OP. + DISEÑO</div>
          <div style="font-size:40px;font-weight:800;color:#FFFFFF;line-height:1;">{pct_global:.1f} %</div>
          <div style="font-size:13.5px;color:#D7E1EE;">{tot['op_dis']} de {tot['total']} válvulas completas</div>
        </div>
      </div>
    </div>
    """
)

# --- TABS DE TODOS LOS DASHBOARDS DEL INVENTARIO ---
t_res, t_crit, t_func, t_fluid, t_esc, t_tab = st.tabs(
    [
        "RESUMEN",
        "CRITICIDAD Y ÁREA",
        "POR FUNCIÓN",
        "POR FLUIDO",
        "ESCENARIOS Y P&ID",
        "TABLA MAESTRA",
    ]
)

with t_res:
    section_bar("RESUMEN DEL INVENTARIO")
    k1, k2, k3, k4 = st.columns(4)
    k1.html(kpi_card("TOTAL INVENTARIADAS", f"{tot['total']}", f"Planta I: {p1['total']} · Planta II: {p2['total']}"))
    k2.html(kpi_card("COMPLETAS OP. + DIS.", f"{pct_global:.1f} %", f"{tot['op_dis']} cerradas · {tot['sin_pt']} por levantar en campo"))
    k3.html(kpi_card("PLANTA I (3480)", f"{pct_p1:.1f} %", f"{p1['op_dis']}/{p1['total']} Op.+Dis. · {p1['dn_nl']} DN n/l · {p1['clase_vacia']} G n/l"))
    k4.html(kpi_card("PLANTA II (3827)", f"{pct_p2:.1f} %", f"{p2['op_dis']}/{p2['total']} Op.+Dis. · {p2['dn_nl']} DN n/l · {p2['clase_vacia']} G n/l"))

    with st.container(border=True):
        st.markdown("#### Estado de cierre documental por planta")
        estado_rows = pd.DataFrame(
            [
                {"Indicador": "Completas Op.+Dis.", "Planta": "Planta I", "Cantidad": p1["op_dis"]},
                {"Indicador": "Completas Op.+Dis.", "Planta": "Planta II", "Cantidad": p2["op_dis"]},
                {"Indicador": "Sin P/T (campo/iso)", "Planta": "Planta I", "Cantidad": p1["sin_pt"]},
                {"Indicador": "Sin P/T (campo/iso)", "Planta": "Planta II", "Cantidad": p2["sin_pt"]},
                {"Indicador": "Clase G por confirmar", "Planta": "Planta I", "Cantidad": p1["clase_vacia"]},
                {"Indicador": "Clase G por confirmar", "Planta": "Planta II", "Cantidad": p2["clase_vacia"]},
                {"Indicador": "DN n/l en P&ID", "Planta": "Planta I", "Cantidad": p1["dn_nl"]},
                {"Indicador": "DN n/l en P&ID", "Planta": "Planta II", "Cantidad": p2["dn_nl"]},
            ]
        )
        st.altair_chart(grouped_bar_chart(estado_rows, "Indicador", height=320), width="stretch")

    with st.container(border=True):
        st.markdown("#### Cobertura de tag de línea en P&ID")
        tag_tbl = df.groupby(["fuente_tag", "planta"]).size().unstack(fill_value=0)
        tag_tbl["Total"] = tag_tbl.sum(axis=1)
        tag_tbl = tag_tbl.sort_values("Total", ascending=False).reset_index().rename(columns={"fuente_tag": "Fuente del tag"})
        st.dataframe(tag_tbl, width="stretch", hide_index=True)

with t_crit:
    section_bar("DISTRIBUCIÓN POR CRITICIDAD Y ÁREA")
    with st.container(border=True):
        st.markdown("#### Válvulas por nivel de criticidad")
        crit_df = df.groupby(["criticidad", "planta"]).size().reset_index(name="Cantidad").rename(columns={"planta": "Planta"})
        st.altair_chart(grouped_bar_chart(crit_df, "criticidad", height=320), width="stretch")

    with st.container(border=True):
        st.markdown("#### Por área (Proceso vs. Servicios)")
        area_tbl = df.groupby(["area", "planta"]).size().unstack(fill_value=0)
        area_tbl["Total"] = area_tbl.sum(axis=1)
        area_tbl["Críticas"] = df[df["criticidad"].str.lower() == "crítica"].groupby("area").size()
        area_tbl["Críticas"] = area_tbl["Críticas"].fillna(0).astype(int)
        st.dataframe(area_tbl.reset_index().rename(columns={"area": "Área"}), width="stretch", hide_index=True)

    with st.container(border=True):
        st.markdown("#### Listado prioritario: Críticas y Altas")
        ca_df = df[df["criticidad"].str.lower().isin(["crítica", "alta"])][
            ["planta", "n_inv", "pid", "criticidad", "dn", "clase", "tag_linea", "equipo", "estado_pt", "cond_ag"]
        ]
        st.dataframe(ca_df, width="stretch", hide_index=True)

        if not ca_df.empty:
            ca_opts = [f"{r.planta} · N° {int(r.n_inv)} ({r.pid}) — {r.criticidad} [{r.estado_pt}]" for r in ca_df.itertuples()]
            j1, j2 = st.columns([3.0, 1.2], vertical_alignment="bottom")
            sel_ca = j1.selectbox("Ir a editar una válvula Crítica/Alta", range(len(ca_opts)), format_func=lambda i: ca_opts[i], key="sel_ca_jump")
            if j2.button("Abrir en Mesa de Registro", icon=":material/edit_document:", width="stretch", key="btn_ca_jump"):
                target = ca_df.iloc[sel_ca]
                st.session_state["reg_target"] = (str(target["planta"]), int(target["n_inv"]))
                st.switch_page("app_pages/registro.py")

with t_func:
    section_bar("DISTRIBUCIÓN POR FUNCIÓN (QUÉ PROTEGE)")
    func_df = df.groupby(["categoria", "planta"]).size().reset_index(name="Cantidad").rename(columns={"planta": "Planta"})
    with st.container(border=True):
        st.markdown("#### Categorías funcionales por planta")
        st.altair_chart(grouped_bar_chart(func_df, "categoria", height=440), width="stretch")
    with st.container(border=True):
        st.markdown("#### Resumen numérico por categoría")
        func_tbl = df.groupby(["categoria", "planta"]).size().unstack(fill_value=0)
        func_tbl["Total"] = func_tbl.sum(axis=1)
        func_tbl = func_tbl.sort_values("Total", ascending=False).reset_index().rename(columns={"categoria": "Categoría funcional"})
        st.dataframe(func_tbl, width="stretch", hide_index=True)

with t_fluid:
    section_bar("DISTRIBUCIÓN POR FLUIDO DE PROCESO Y SERVICIOS")
    top_fluids = df["fluido"].value_counts().head(12).index.tolist()
    fl_df = df[df["fluido"].isin(top_fluids)].groupby(["fluido", "planta"]).size().reset_index(name="Cantidad").rename(columns={"planta": "Planta"})
    with st.container(border=True):
        st.markdown("#### Top 12 fluidos por planta")
        st.altair_chart(grouped_bar_chart(fl_df, "fluido", height=520), width="stretch")
    with st.container(border=True):
        st.markdown("#### Tabla completa por fluido")
        fl_tbl = df.groupby(["fluido", "planta"]).size().unstack(fill_value=0)
        fl_tbl["Total"] = fl_tbl.sum(axis=1)
        fl_tbl = fl_tbl.sort_values("Total", ascending=False).reset_index().rename(columns={"fluido": "Fluido"})
        st.dataframe(fl_tbl, width="stretch", hide_index=True)

with t_esc:
    section_bar("ESCENARIOS DE FALLA, VALIDACIÓN HAZOP E ÍNDICE POR P&ID")
    c_e1, c_e2 = st.columns(2, gap="large")
    with c_e1:
        with st.container(border=True):
            st.markdown("#### Por tipo de escenario de falla")
            esc_tbl = df.groupby(["escenario_tipo", "planta"]).size().unstack(fill_value=0)
            esc_tbl["Total"] = esc_tbl.sum(axis=1)
            esc_tbl = esc_tbl.sort_values("Total", ascending=False).reset_index().rename(columns={"escenario_tipo": "Escenario"})
            st.dataframe(esc_tbl, width="stretch", hide_index=True)
    with c_e2:
        with st.container(border=True):
            st.markdown("#### Estado de validación HAZOP / LOPA")
            val_tbl = df.groupby(["validacion_esc", "planta"]).size().unstack(fill_value=0)
            val_tbl["Total"] = val_tbl.sum(axis=1)
            val_tbl = val_tbl.sort_values("Total", ascending=False).reset_index().rename(columns={"validacion_esc": "Validación"})
            st.dataframe(val_tbl, width="stretch", hide_index=True)

    with st.container(border=True):
        st.markdown("#### Índice de cobertura por plano P&ID")
        pid_tbl = (
            df.groupby(["planta", "pid", "titulo_pid"])
            .agg(
                Total=("n_inv", "count"),
                Completas_PT=("estado_pt", lambda s: int((s == "Completa").sum())),
                Pendientes_PT=("estado_pt", lambda s: int((s != "Completa").sum())),
            )
            .reset_index()
            .sort_values(["planta", "Pendientes_PT", "Total"], ascending=[True, False, False])
        )
        st.dataframe(pid_tbl, width="stretch", hide_index=True)

with t_tab:
    section_bar("TABLA MAESTRA DEL INVENTARIO Y BITÁCORA")
    with st.container(border=True):
        f1, f2, f3, f4 = st.columns([1.2, 1.4, 1.4, 2.0], vertical_alignment="bottom")
        planta_sel = f1.segmented_control("Planta", ["Todas", "Planta I", "Planta II"], default="Todas")
        estado_sel = f2.selectbox(
            "Estado de cierre",
            ["Todas", "Con algún pendiente (P/T, DN o Clase)", "Sin P/T", "DN n/l", "Clase por confirmar", "Completa"],
        )
        pid_opts = ["Todos"] + sorted(df["pid"].dropna().unique().tolist())
        pid_sel = f3.selectbox("P&ID", pid_opts)
        q_txt = f4.text_input("Buscar tag, equipo o descripción", placeholder="Ej. K-640D, N-154, P-1513, LX5S...")

    sub = df.copy()
    if planta_sel and planta_sel != "Todas":
        sub = sub[sub["planta"] == planta_sel]
    if estado_sel == "Con algún pendiente (P/T, DN o Clase)":
        sub = sub[(sub["estado_pt"] != "Completa") | sub["dn_faltante"] | sub["clase_vacia"]]
    elif estado_sel == "Sin P/T":
        sub = sub[sub["estado_pt"] == "Sin P/T"]
    elif estado_sel == "DN n/l":
        sub = sub[sub["dn_faltante"]]
    elif estado_sel == "Clase por confirmar":
        sub = sub[sub["clase_vacia"]]
    elif estado_sel == "Completa":
        sub = sub[sub["estado_pt"] == "Completa"]

    if pid_sel != "Todos":
        sub = sub[sub["pid"] == pid_sel]
    if q_txt.strip():
        ql = q_txt.strip().lower()
        mask = (
            sub["tag_linea"].str.lower().str.contains(ql, na=False)
            | sub["linea_adj"].str.lower().str.contains(ql, na=False)
            | sub["equipo"].str.lower().str.contains(ql, na=False)
            | sub["desc"].str.lower().str.contains(ql, na=False)
            | sub["cond_ag"].str.lower().str.contains(ql, na=False)
        )
        sub = sub[mask]

    st.caption(f"Mostrando **{len(sub)}** registros.")
    cols_show = ["planta", "n_inv", "pid", "dn", "clase", "tag_linea", "equipo", "fluido", "criticidad", "estado_pt", "cond_ag", "tipo_ae"]
    st.dataframe(sub[cols_show], width="stretch", hide_index=True)

    if not sub.empty:
        tb_opts = [f"{r.planta} · N° {int(r.n_inv)} ({r.pid}) — {r.estado_pt}" for r in sub.itertuples()]
        jt1, jt2 = st.columns([3.0, 1.2], vertical_alignment="bottom")
        sel_tb = jt1.selectbox("Abrir registro seleccionado", range(len(tb_opts)), format_func=lambda i: tb_opts[i], key="sel_tb_jump")
        if jt2.button("Editar en Mesa de Registro", icon=":material/open_in_new:", width="stretch", key="btn_tb_jump"):
            target = sub.iloc[sel_tb]
            st.session_state["reg_target"] = (str(target["planta"]), int(target["n_inv"]))
            st.switch_page("app_pages/registro.py")

    if LOG_CSV.exists():
        exp_log = st.expander("Bitácora de registros guardados desde la app", on_change="rerun")
        if exp_log.open:
            with exp_log:
                st.dataframe(pd.read_csv(LOG_CSV), width="stretch", hide_index=True)
