from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any

import pandas as pd

from core.agents import extract_search_tokens, load_agent_prompt, route_plant, run_agent_lookup
from core.cache_helpers import mask_repo_path
from core.indexer import search_z_index


def _read_secret_or_env(name: str) -> str | None:
    env_val = os.environ.get(name, "").strip()
    if env_val:
        return env_val
    try:
        import streamlit as st
        sec_val = str(st.secrets.get(name, "")).strip()
        return sec_val or None
    except Exception:
        return None


def _get_gemini_api_key(session_key: str | None = None) -> str | None:
    if session_key and session_key.strip():
        return session_key.strip()
    return _read_secret_or_env("GEMINI_API_KEY")


def resolve_llm_status(
    provider: str = "Auto (detectar)",
    session_api_key: str | None = None,
) -> tuple[str | None, str | None]:
    """Devuelve (proveedor_activo, api_key_o_modelo) si hay un motor disponible."""
    key = (session_api_key or "").strip()
    prov = (provider or "Auto (detectar)").strip()

    if prov == "Solo Motor Local":
        return None, None

    if prov == "IA Gratuita (Sin clave)":
        return "IA Gratuita (Sin clave)", "openai"

    if prov == "Ollama (Local)":
        return "Ollama (Local)", os.environ.get("OLLAMA_MODEL", "llama3.2")

    if prov == "Groq (Gratis)":
        k = key or _read_secret_or_env("GROQ_API_KEY")
        return ("Groq (Gratis)", k) if k else (None, None)

    if prov == "Google Gemini (Gratis)":
        k = key or _read_secret_or_env("GEMINI_API_KEY")
        return ("Google Gemini (Gratis)", k) if k else (None, None)

    # Auto-detección: clave de sesión/entorno -> si no, IA Gratuita (Sin clave)
    if key:
        if key.startswith("gsk_"):
            return "Groq (Gratis)", key
        return "Google Gemini (Gratis)", key
    gem_k = _read_secret_or_env("GEMINI_API_KEY")
    if gem_k:
        return "Google Gemini (Gratis)", gem_k
    groq_k = _read_secret_or_env("GROQ_API_KEY")
    if groq_k:
        return "Groq (Gratis)", groq_k
    return "IA Gratuita (Sin clave)", "openai"


def _http_post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str] | None = None,
    timeout: int = 25,
) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req_headers = {"Content-Type": "application/json", "User-Agent": "metor-check-app/1.0"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=body, headers=req_headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _call_gemini_rest(api_key: str, sys_prompt: str, prompt: str) -> str | None:
    for model_name in ("gemini-2.5-flash", "gemini-2.0-flash"):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        payload = {
            "system_instruction": {"parts": [{"text": sys_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.15, "maxOutputTokens": 1800},
        }
        try:
            data = _http_post_json(url, payload, timeout=25)
            candidates = data.get("candidates") or []
            if candidates:
                parts = candidates[0].get("content", {}).get("parts") or []
                txt = "".join(str(p.get("text", "")) for p in parts).strip()
                if txt:
                    return txt
        except Exception:
            continue
    return None


def _call_groq_rest(api_key: str, sys_prompt: str, prompt: str) -> str | None:
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}"}
    for model_name in ("llama-3.3-70b-versatile", "llama-3.1-8b-instant"):
        payload = {
            "model": model_name,
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.15,
            "max_tokens": 1800,
        }
        try:
            data = _http_post_json(url, payload, headers=headers, timeout=25)
            choices = data.get("choices") or []
            if choices:
                txt = str(choices[0].get("message", {}).get("content", "")).strip()
                if txt:
                    return txt
        except Exception:
            continue
    return None


def _call_ollama_rest(model_name: str, sys_prompt: str, prompt: str) -> str | None:
    url = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/") + "/api/chat"
    payload = {
        "model": model_name or "llama3.2",
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": prompt},
        ],
        "stream": False,
        "options": {"temperature": 0.15},
    }
    try:
        data = _http_post_json(url, payload, timeout=20)
        txt = str(data.get("message", {}).get("content", "")).strip()
        return txt or None
    except Exception:
        return None


def _call_pollinations_rest(sys_prompt: str, prompt: str) -> str | None:
    url = "https://text.pollinations.ai/openai"
    # Limita el system prompt para mantener latencia baja y evitar rechazo por tamaño
    short_sys = (
        "Eres un ingeniero de procesos senior especialista en válvulas check (METOR S.A., Planta I y II). "
        "Responde en español, de forma clara, estructurada y accionable, basándote estrictamente en la evidencia entregada (cero invención). "
        + sys_prompt[:1200]
    )
    payload = {
        "model": "openai",
        "messages": [
            {"role": "system", "content": short_sys},
            {"role": "user", "content": prompt[:3500]},
        ],
        "temperature": 0.15,
    }
    try:
        data = _http_post_json(url, payload, timeout=35)
        choices = data.get("choices") or []
        if choices:
            txt = str(choices[0].get("message", {}).get("content", "")).strip()
            return txt or None
    except Exception:
        return None
    return None


def _try_llm_synthesis(
    planta: str,
    user_order: str,
    grounded_context: str,
    history: list[dict[str, Any]] | None = None,
    session_api_key: str | None = None,
    llm_provider: str = "Auto (detectar)",
) -> tuple[str | None, str | None]:
    active_prov, cred = resolve_llm_status(llm_provider, session_api_key)
    if not active_prov or not cred:
        return None, None

    sys_prompt = load_agent_prompt("Planta I" if planta == "Planta I" else "Planta II")
    hist_txt = ""
    if history:
        recent = history[-4:]
        hist_txt = "\n".join(
            f"{'Ingeniero' if m['role']=='user' else 'Asistente'}: {str(m.get('text',''))[:400]}"
            for m in recent
        )

    prompt = (
        f"Historial reciente:\n{hist_txt}\n\n"
        f"Orden actual del ingeniero:\n{user_order}\n\n"
        f"Evidencia verificada extraída del inventario v5_final y del repositorio documental:\n{grounded_context}\n\n"
        "Razona paso a paso como ingeniero de procesos senior (METOR S.A.): interpreta causas, cruza fuentes, "
        "prioriza por criticidad y responde de forma estructurada y accionable basándote estrictamente en la evidencia (cero invención)."
    )
    if active_prov == "IA Gratuita (Sin clave)":
        txt = _call_pollinations_rest(sys_prompt, prompt)
        return (txt, "IA Gratuita (Sin clave) + Evidencia Local") if txt else (None, None)
    if active_prov == "Google Gemini (Gratis)":
        txt = _call_gemini_rest(cred, sys_prompt, prompt)
        return (txt, "Gemini 2.5 Flash (API Gratis) + Evidencia Local") if txt else (None, None)
    if active_prov == "Groq (Gratis)":
        txt = _call_groq_rest(cred, sys_prompt, prompt)
        return (txt, "Groq Llama 3.3 70B (API Gratis) + Evidencia Local") if txt else (None, None)
    if active_prov == "Ollama (Local)":
        txt = _call_ollama_rest(cred, sys_prompt, prompt)
        return (txt, f"Ollama ({cred}) + Evidencia Local") if txt else (None, None)
    return None, None


def _diagnose_valve_row(r: pd.Series) -> str:
    """Genera un diagnóstico técnico razonado de por qué faltan datos y cómo cerrarlos."""
    reasons: list[str] = []
    ag_low = str(r.get("cond_ag") or "").lower()
    fluido_low = str(r.get("fluido") or "").lower()
    clase = str(r.get("clase") or "").strip()
    dn = str(r.get("dn") or "").strip()

    if r["estado_pt"] != "Completa":
        if "vendor scope" in ag_low or "vendor" in ag_low:
            reasons.append("Pertenece a paquete de proveedor (`VENDOR SCOPE`); verificar placa en campo o dossier del fabricante.")
        elif "nitr" in fluido_low or "n₂" in ag_low:
            reasons.append(
                f"Ramal de `N₂` sin tag propio en P&ID (clase `{clase or 'N/L'}`). Requiere ubicar el tag en isométrico o inspección en campo antes de asignar P/T del cabezal."
            )
        elif str(r.get("linea_adj") or "").strip() not in ("", "—"):
            reasons.append(f"Sin tag propio en P&ID, pero tiene línea adyacente `{r['linea_adj']}` para cruzar P/T en listas oficiales.")
        else:
            reasons.append("Derivación/línea auxiliar sin tag ni equipo directo en P&ID; requiere verificación visual en campo.")

    if r["dn_faltante"]:
        reasons.append(f"`DN = {dn or 'n/l'}` no rotulado en P&ID; confirmar diámetro nominal en placa o campo.")
    if r["clase_vacia"]:
        reasons.append("`Clase G` no rotulada en P&ID; confirmar especificación de tubería o paquete.")

    return " ".join(reasons) if reasons else "Registro completo en todos sus campos principales."


def _build_pt_proposal(native_hits: list[dict[str, str]]) -> str | None:
    for h in native_hits:
        txt = h.get("texto", "")
        src = h.get("fuente", "")
        loc = h.get("ubicacion", "")
        m_nums = re.findall(r"(\d+(?:\.\d+)?)\s*(?:kgf?/cm2G|kg/cm²G|Kg/cm²G|PSIG|bar)?", txt)
        if ("CRITICAL LINE LIST" in src.upper() or "LISTA DE LÍNEAS" in src.upper()) and len(m_nums) >= 4:
            return (
                f"Fuente: {src} ({loc})\n"
                f"• Referencia detectada: {txt[:200]}\n"
                "• Verifica valores exactos de Op. P / Op. T / Dis. P / Dis. T antes de guardar."
            )
    return None


def _build_app_help_response(low: str, df: pd.DataFrame) -> tuple[str, list[dict[str, Any]]] | None:
    app_triggers = (
        "cómo funciona",
        "como funciona",
        "cómo usar",
        "como usar",
        "qué hace",
        "que hace",
        "módulo",
        "modulo",
        "módulos",
        "modulos",
        "ayuda",
        "solo lectura",
        "bitácora",
        "bitacora",
        "significa",
        "columnas",
    )
    if not any(k in low for k in app_triggers):
        return None

    tot = len(df)
    p1 = int((df["planta"] == "Planta I").sum())
    p2 = int((df["planta"] == "Planta II").sum())
    comp = int((df["estado_pt"] == "Completa").sum())
    pend = tot - comp

    text = (
        "### Guía rápida · Tablero de Integridad METOR\n"
        f"- **Base activa:** `Inventario_Valvulas_Check_METOR_v5_final.xlsx` (**{tot}** válvulas: **{p1}** PI `3480` + **{p2}** PII `3827`; **{comp}** completas `Op.+Dis.` y **{pend}** por levantar).\n"
        "- **Módulos:** `Tablero e inventario` (6 vistas analíticas), `Consola de órdenes` (diagnóstico y cruce), `Mesa de registro asistido` (edición con respaldo automático en `backups/`), `Visor de planos y listas` y `Buscador documental`.\n"
        "- **Seguridad:** El repositorio técnico opera en **Solo lectura**; cada guardado queda trazado en `registro_cambios.csv`."
    )
    actions = [
        {"type": "tablero", "label": "Ir al Tablero"},
        {"type": "registro", "label": "Ir a Mesa de Registro", "planta": "Planta II", "n_inv": int(df[df["planta"] == "Planta II"].iloc[0]["n_inv"])},
        {"type": "visor", "label": "Abrir Visor", "query": ""},
    ]
    return text, actions


def process_engineering_order(
    order_text: str,
    plant_pref: str,
    df: pd.DataFrame,
    context: dict[str, Any] | None = None,
    history: list[dict[str, Any]] | None = None,
    session_api_key: str | None = None,
    llm_provider: str = "Auto (detectar)",
) -> dict[str, Any]:
    """Motor de razonamiento técnico multi-paso con memoria de sesión."""
    order = order_text.strip()
    low = order.lower()
    ctx = dict(context or {})

    if plant_pref in ("Planta I", "Planta II"):
        planta = plant_pref
    else:
        planta = route_plant(order, default_plant=ctx.get("last_planta", "Ambas"))

    sub_df = df if planta == "Ambas" else df[df["planta"] == planta]

    m_num = re.search(r"(?:n[°º]?|#|v[aá]lvula)\s*(\d{1,3})\b", low)
    m_pid = re.search(r"(?:3480-|3827\s*)?[BM]\d{3}-\d{5}(?:-\d)?", order.upper())

    # Resolución de referencias anafóricas ("esa válvula", "ese plano", "su p&id")
    if not m_num and any(w in low for w in ("esa válvula", "esa valvula", "ese registro", "esa check", "diagnostic")):
        if ctx.get("last_valve_num"):
            m_num = re.match(r"(\d+)", str(ctx["last_valve_num"]))
    if not m_pid and any(w in low for w in ("ese plano", "ese p&id", "ese pid", "mismo plano")):
        if ctx.get("last_pid"):
            m_pid = re.match(r"(.+)", str(ctx["last_pid"]))

    sections: list[str] = []
    tables: list[pd.DataFrame] = []
    actions: list[dict[str, Any]] = []
    lookup_tokens: list[str] = []
    target_valve: tuple[str, int] | None = None

    # 0. Ayuda sobre la app
    if not m_num and not m_pid:
        app_help = _build_app_help_response(low, df)
        if app_help:
            help_text, help_actions = app_help
            sections.append(help_text)
            actions.extend(help_actions)

    # 1. Razonamiento comparativo / diagnóstico global / priorización Aon
    is_analysis = any(
        k in low
        for k in ("compara", "comparar", "priorizar", "prioridad", "por qué", "por que", "causa", "aon", "resumen", "avance", "ranking", "por p&id")
    )
    if is_analysis and not m_num and not m_pid:
        p1_df = df[df["planta"] == "Planta I"]
        p2_df = df[df["planta"] == "Planta II"]
        p1_comp = int((p1_df["estado_pt"] == "Completa").sum())
        p2_comp = int((p2_df["estado_pt"] == "Completa").sum())
        pend_df = sub_df[sub_df["estado_pt"] != "Completa"]
        altas_df = pend_df[pend_df["criticidad"].str.lower() == "alta"]
        crit_n = int((pend_df["criticidad"].str.lower() == "crítica").sum())
        n2_n = int(pend_df["fluido"].str.lower().str.contains("nitr", na=False).sum())

        sections.append(
            "### Diagnóstico de Ingeniería y Priorización\n"
            f"- **Comparativa:** Planta II tiene **{p2_comp}/{len(p2_df)} ({p2_comp/len(p2_df)*100:.1f} %)** cerradas frente a **{p1_comp}/{len(p1_df)} ({p1_comp/len(p1_df)*100:.1f} %)** en Planta I (debido a la disponibilidad de listas nativas `T31` e isométricos en Planta II vs. PDFs escaneados sin OCR y ausencia de isométricos `<2\"` en Planta I).\n"
            f"- **Riesgo / Aon (`{planta}`):** **{crit_n}** válvulas `Críticas` pendientes y **{len(altas_df)}** `Altas` pendientes (prioridad #1 para levantamiento en campo).\n"
            f"- **Causa principal en `{planta}` ({len(pend_df)} sin P/T):** **{n2_n}** son ramales de `N₂` sin tag en P&ID; el resto corresponde a líneas auxiliares/purgas sin rótulo o paquetes `VENDOR SCOPE`."
        )
        if not altas_df.empty and any(k in low for k in ("prior", "aon", "alta")):
            tables.append(altas_df[["planta", "n_inv", "pid", "dn", "clase", "equipo", "fluido", "desc"]].head(15))
        else:
            pid_rank = (
                pend_df.groupby(["planta", "pid", "titulo_pid"])
                .size()
                .reset_index(name="Pendientes_PT")
                .sort_values("Pendientes_PT", ascending=False)
                .head(12)
            )
            if not pid_rank.empty:
                tables.append(pid_rank)

    # 2. Válvula específica con diagnóstico técnico
    if m_num:
        target_num = int(m_num.group(1))
        match_rows = sub_df[sub_df["n_inv"] == target_num]
        if match_rows.empty and planta == "Ambas":
            match_rows = df[df["n_inv"] == target_num]
        if not match_rows.empty:
            for _, r in match_rows.iterrows():
                target_valve = (str(r["planta"]), int(r["n_inv"]))
                ctx["last_planta"] = str(r["planta"])
                ctx["last_valve_num"] = int(r["n_inv"])
                ctx["last_pid"] = str(r["pid"])
                diag = _diagnose_valve_row(r)
                sections.append(
                    f"### {r['planta']} · N° {int(r['n_inv'])} (`{r['pid']}`)\n"
                    f"- **Estado P/T:** {r['estado_pt']} | **Criticidad:** {r['criticidad'] or 'N/D'}\n"
                    f"- **DN:** `{r['dn'] or 'n/l'}` | **Clase:** `{r['clase'] or 'N/L'}` | **Tag:** `{r['tag_linea'] or '—'}` | **Equipo:** `{r['equipo'] or '—'}`\n"
                    f"- **Diagnóstico:** {diag}\n"
                    f"- **Condiciones actuales (`AG`):** {r['cond_ag'] or '—'}"
                )
                lookup_tokens.extend(extract_search_tokens(r.to_dict()))
                actions.append(
                    {"type": "registro", "label": f"Editar {r['planta']} N° {int(r['n_inv'])}", "planta": r["planta"], "n_inv": int(r["n_inv"])}
                )
                actions.append({"type": "visor", "label": f"Ver P&ID {r['pid']}", "query": r["pid"]})
        else:
            sections.append(f"No se encontró la válvula `N° {target_num}` en `{planta}`.")

    # 3. Plano P&ID específico
    if m_pid:
        pid_code = m_pid.group(0)
        pid_rows = sub_df[sub_df["pid"].str.upper().str.contains(pid_code, na=False)]
        if not pid_rows.empty:
            ctx["last_pid"] = pid_code
            ctx["last_planta"] = str(pid_rows.iloc[0]["planta"])
            comp = int((pid_rows["estado_pt"] == "Completa").sum())
            pend = int((pid_rows["estado_pt"] != "Completa").sum())
            sections.append(
                f"### Auditoría del plano `{pid_code}` ({len(pid_rows)} válvulas)\n"
                f"- **Completas Op.+Dis.:** {comp} | **Pendientes P/T:** {pend}"
            )
            tables.append(
                pid_rows[["planta", "n_inv", "dn", "clase", "tag_linea", "equipo", "criticidad", "estado_pt"]].head(25)
            )
            if pid_code not in lookup_tokens:
                lookup_tokens.append(pid_code)
            actions.append({"type": "visor", "label": f"Abrir {pid_code} en Visor", "query": pid_code})

    # 4. Filtros por criticidad / estado / fluido
    is_filter_query = any(k in low for k in ("pendiente", "falta", "faltante", "alta", "crítica", "critica", "sin p/t", "n/l"))
    if is_filter_query and not m_num and not m_pid and not is_analysis:
        cand = sub_df.copy()
        if "crítica" in low or "critica" in low:
            cand = cand[cand["criticidad"].str.lower() == "crítica"]
        elif "alta" in low:
            cand = cand[cand["criticidad"].str.lower() == "alta"]
        if "sin p/t" in low or "pendiente" in low or "falta" in low:
            cand = cand[(cand["estado_pt"] != "Completa") | cand["dn_faltante"] | cand["clase_vacia"]]
        if "n2" in low or "nitr" in low:
            cand = cand[cand["fluido"].str.lower().str.contains("nitr", na=False)]

        sections.append(f"### Resultado del filtro en inventario (`{planta}`): **{len(cand)}** válvulas")
        if not cand.empty:
            tables.append(
                cand[["planta", "n_inv", "pid", "criticidad", "dn", "clase", "tag_linea", "equipo", "estado_pt"]].head(30)
            )
            first = cand.iloc[0]
            actions.append(
                {
                    "type": "registro",
                    "label": f"Abrir primera ({first['planta']} N° {int(first['n_inv'])})",
                    "planta": str(first["planta"]),
                    "n_inv": int(first["n_inv"]),
                }
            )

    # 5. Búsqueda libre en inventario
    for tok in re.findall(r"[A-Z]{1,4}-\d{3,5}[A-Z]?", order.upper()):
        if tok not in lookup_tokens:
            lookup_tokens.append(tok)

    if not m_num and not m_pid and not is_filter_query and not is_analysis and not sections:
        stop = {"busca", "buscar", "revisa", "revisar", "dime", "sobre", "datos", "linea", "línea", "equipo", "valvula", "válvula", "planta", "para", "como", "esta", "que", "hay", "del", "las", "los", "con"}
        terms = [w for w in re.findall(r"[A-Za-z0-9\-/°²]+", order) if len(w) >= 3 and w.lower() not in stop]
        if terms:
            mask = pd.Series(False, index=sub_df.index)
            for t in terms[:4]:
                tl = t.lower()
                mask = mask | (
                    sub_df["tag_linea"].str.lower().str.contains(tl, na=False, regex=False)
                    | sub_df["linea_adj"].str.lower().str.contains(tl, na=False, regex=False)
                    | sub_df["equipo"].str.lower().str.contains(tl, na=False, regex=False)
                    | sub_df["desc"].str.lower().str.contains(tl, na=False, regex=False)
                    | sub_df["fluido"].str.lower().str.contains(tl, na=False, regex=False)
                    | sub_df["cond_ag"].str.lower().str.contains(tl, na=False, regex=False)
                )
            inv_hits = sub_df[mask]
            if not inv_hits.empty:
                sections.append(f"### Coincidencias en el inventario (`{len(inv_hits)}` válvulas)")
                tables.append(
                    inv_hits[["planta", "n_inv", "pid", "dn", "clase", "tag_linea", "equipo", "fluido", "estado_pt"]].head(25)
                )
                first = inv_hits.iloc[0]
                ctx["last_planta"] = str(first["planta"])
                ctx["last_valve_num"] = int(first["n_inv"])
                ctx["last_pid"] = str(first["pid"])
                actions.append(
                    {
                        "type": "registro",
                        "label": f"Abrir {first['planta']} N° {int(first['n_inv'])}",
                        "planta": str(first["planta"]),
                        "n_inv": int(first["n_inv"]),
                    }
                )
            for t in terms[:3]:
                if t.upper() not in lookup_tokens:
                    lookup_tokens.append(t.upper())

    # 6. Búsqueda en fuentes documentales oficiales
    native_hits_list: list[dict[str, str]] = []
    file_hits_list: list[dict[str, Any]] = []
    if lookup_tokens:
        lkp = run_agent_lookup("Planta I" if planta == "Planta I" else "Planta II", lookup_tokens[:4])
        native_hits_list = lkp.get("native_hits", [])
        file_hits_list = lkp.get("file_hits", [])
        if not file_hits_list:
            for tok in lookup_tokens[:2]:
                file_hits_list.extend(search_z_index(tok, planta="Todas", limit=6))

    if native_hits_list:
        hits_md = "\n".join(
            f"- **{h['fuente']}** ({h['ubicacion']}): `{h['texto']}`" for h in native_hits_list[:8]
        )
        sections.append(f"### Coincidencias en listas y tablas oficiales\n{hits_md}")
        if target_valve:
            draft = _build_pt_proposal(native_hits_list)
            if draft:
                actions.append(
                    {
                        "type": "prefill",
                        "label": f"Pre-cargar referencia en N° {target_valve[1]}",
                        "planta": target_valve[0],
                        "n_inv": target_valve[1],
                        "obs_ah": draft,
                    }
                )

    if file_hits_list:
        seen_paths: set[str] = set()
        unique_files = []
        for fh in file_hits_list:
            if fh["full_path"] not in seen_paths:
                seen_paths.add(fh["full_path"])
                unique_files.append(fh)
        files_md = "\n".join(
            f"- `{fh['name']}` ({fh['planta']}) — `{mask_repo_path(fh['full_path'])}`"
            for fh in unique_files[:8]
        )
        sections.append(f"### Documentos relacionados en el repositorio\n{files_md}")

    grounded_text = (
        "\n\n".join(sections)
        if sections
        else "Sin coincidencias directas para esa orden. Prueba indicando un `N°`, un `P&ID`, un equipo (ej. `K-640D`), o pregunta `¿Qué priorizar para Aon?`."
    )

    llm_reply, llm_mode = _try_llm_synthesis(
        planta,
        order,
        grounded_text,
        history=history,
        session_api_key=session_api_key,
        llm_provider=llm_provider,
    )
    mode_used = llm_mode if llm_reply and llm_mode else "Motor Razonador Local"
    final_text = llm_reply if llm_reply else grounded_text

    return {
        "planta": planta,
        "mode": mode_used,
        "text": final_text,
        "tables": tables,
        "actions": actions[:4],
        "context": ctx,
    }
