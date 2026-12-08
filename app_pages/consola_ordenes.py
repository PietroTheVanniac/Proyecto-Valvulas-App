from __future__ import annotations

import streamlit as st

from core.cache_helpers import get_inventory_cached, section_bar
from core.command_engine import process_engineering_order, resolve_llm_status

df = get_inventory_cached()
section_bar("CONSOLA DE ÓRDENES · ASISTENTE DE INGENIERÍA")

c_top1, c_top2, c_top3 = st.columns([2.0, 1.1, 0.9], vertical_alignment="center")
c_top1.caption("Asistente técnico con memoria de sesión sobre `v5_final` y el repositorio documental (solo lectura).")
planta_scope = c_top2.segmented_control("Alcance", ["Auto", "Planta I", "Planta II"], default="Auto")
with c_top3.popover("Motor IA", icon=":material/psychology:", width="stretch"):
    st.caption(
        "Incluye **IA Gratuita sin clave** lista para usar (endpoint público). "
        "Si prefieres privacidad con tu propia clave gratuita: "
        "[Google AI Studio](https://aistudio.google.com/apikey) (`AIza...`) o "
        "[Groq](https://console.groq.com/keys) (`gsk_...`)."
    )
    llm_prov = st.selectbox(
        "Proveedor",
        [
            "Auto (detectar)",
            "IA Gratuita (Sin clave)",
            "Google Gemini (Gratis)",
            "Groq (Gratis)",
            "Ollama (Local)",
            "Solo Motor Local",
        ],
        key="session_llm_provider",
    )
    if llm_prov in ("Auto (detectar)", "Google Gemini (Gratis)", "Groq (Gratis)"):
        st.text_input("API Key opcional (solo sesión)", type="password", key="session_gemini_key")

active_prov, _ = resolve_llm_status(
    st.session_state.get("session_llm_provider", "Auto (detectar)"),
    st.session_state.get("session_gemini_key"),
)
if active_prov:
    st.caption(f"Motor activo: **{active_prov} + Evidencia Local** (respaldo local automático si no hay conexión).")
else:
    st.caption("Motor activo: **Motor Razonador Local** (100 % offline, diagnóstico técnico y cruce documental).")

if "order_history" not in st.session_state:
    st.session_state["order_history"] = []
if "order_context" not in st.session_state:
    st.session_state["order_context"] = {}

st.markdown("**Órdenes rápidas:**")
q1, q2, q3, q4, q5 = st.columns(5)
quick_order = None
if q1.button("¿Cómo usar la app?", width="stretch"):
    quick_order = "¿Cómo funciona la app y qué módulos tiene?"
if q2.button("Priorizar para Aon", width="stretch"):
    quick_order = "Compara Planta I vs Planta II y dime qué priorizar para Aon"
if q3.button("Auditar B270-63011", width="stretch"):
    quick_order = "Audita el P&ID 3827 B270-63011 y revisa N° 103"
if q4.button("Buscar K-640D", width="stretch"):
    quick_order = "Busca información de K-640D"
if q5.button("Limpiar chat", icon=":material/delete_sweep:", width="stretch"):
    st.session_state["order_history"] = []
    st.session_state["order_context"] = {}
    st.rerun()

for msg_idx, item in enumerate(st.session_state["order_history"]):
    with st.chat_message(item["role"]):
        if item["role"] == "assistant":
            st.caption(f"Especialista: **{item['planta']}** · {item['mode']}")
        st.markdown(item["text"])
        for tbl in item.get("tables", []):
            st.dataframe(tbl, width="stretch", hide_index=True)
        acts = item.get("actions", [])
        if acts:
            cols_act = st.columns(len(acts))
            for a_idx, act in enumerate(acts):
                if act["type"] == "tablero":
                    if cols_act[a_idx].button(act["label"], icon=":material/analytics:", key=f"act_tab_{msg_idx}_{a_idx}", width="stretch"):
                        st.switch_page("app_pages/dashboard.py")
                elif act["type"] == "registro":
                    if cols_act[a_idx].button(act["label"], icon=":material/edit_document:", key=f"act_reg_{msg_idx}_{a_idx}", width="stretch"):
                        st.session_state["reg_target"] = (act["planta"], act["n_inv"])
                        st.switch_page("app_pages/registro.py")
                elif act["type"] == "visor":
                    if cols_act[a_idx].button(act["label"], icon=":material/preview:", key=f"act_vis_{msg_idx}_{a_idx}", width="stretch"):
                        st.session_state["visor_query"] = act["query"]
                        st.switch_page("app_pages/visor_pdf.py")
                elif act["type"] == "prefill":
                    if cols_act[a_idx].button(act["label"], icon=":material/auto_fix_high:", key=f"act_pre_{msg_idx}_{a_idx}", width="stretch"):
                        st.session_state["reg_target"] = (act["planta"], act["n_inv"])
                        st.session_state["reg_prefill_obs"] = act["obs_ah"]
                        st.switch_page("app_pages/registro.py")

user_input = st.chat_input("Escribe una orden (ej. '¿Qué priorizar para Aon?', 'Revisa N° 139 de PI', 'y qué le falta a esa válvula?')...")
final_order = quick_order or user_input

if final_order:
    st.session_state["order_history"].append({"role": "user", "text": final_order})
    res = process_engineering_order(
        final_order,
        planta_scope or "Auto",
        df,
        context=st.session_state["order_context"],
        history=st.session_state["order_history"],
        session_api_key=st.session_state.get("session_gemini_key"),
        llm_provider=st.session_state.get("session_llm_provider", "Auto (detectar)"),
    )
    st.session_state["order_context"] = res.get("context", {})
    st.session_state["order_history"].append(
        {
            "role": "assistant",
            "planta": res["planta"],
            "mode": res["mode"],
            "text": res["text"],
            "tables": res["tables"],
            "actions": res["actions"],
        }
    )
    st.rerun()
