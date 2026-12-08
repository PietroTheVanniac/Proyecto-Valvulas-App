from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from core.indexer import CURATED_DOCS, search_excel_text, search_pdf_text, search_z_index

AGENT_P1_PATH = Path(
    r"C:\Users\ptecnico\.gemini\config\plugins\agentes-plantas-metor\portable\PROMPT_PORTABLE_EXPERTO_PLANTA_1_METOR.md"
)
AGENT_P2_PATH = Path(
    r"C:\Users\ptecnico\.gemini\config\plugins\agentes-plantas-metor\portable\PROMPT_PORTABLE_EXPERTO_PLANTA_2_METOR.md"
)


def load_agent_prompt(planta: str) -> str:
    path = AGENT_P1_PATH if planta == "Planta I" else AGENT_P2_PATH
    if path.exists():
        return path.read_text(encoding="utf-8")
    return f"Agente {planta} no encontrado en {path}"


def route_plant(query_text: str, default_plant: str = "Planta II") -> str:
    low = query_text.lower()
    if "3480" in low or "planta i" in low or "vpm" in low or "imosa" in low:
        return "Planta I"
    if "3827" in low or "planta ii" in low or "pr06" in low:
        return "Planta II"
    return default_plant


def extract_search_tokens(row: dict[str, Any]) -> list[str]:
    tokens: list[str] = []
    tag = str(row.get("tag_linea") or "").strip()
    adj = str(row.get("linea_adj") or "").strip()
    eq = str(row.get("equipo") or "").strip()
    pid = str(row.get("pid") or "").strip()

    for raw in (tag, adj):
        for m in re.findall(r"[A-Z]{1,4}-\d{3,5}[A-Z]?", raw.upper()):
            if m not in tokens:
                tokens.append(m)
    for m in re.findall(r"[A-Z]-\d{3,4}[A-Z]?", eq.upper()):
        if m not in tokens:
            tokens.append(m)
    if pid and pid not in tokens:
        # Take drawing code suffix like B270-62011 or B260-70050
        m_pid = re.search(r"[BM]\d{3}-\d{5}", pid.upper())
        if m_pid:
            tokens.append(m_pid.group(0))
    return tokens[:5]


def run_agent_lookup(planta: str, query_tokens: list[str]) -> dict[str, Any]:
    """Ejecuta una búsqueda determinística guiada por las fuentes verificadas de cada agente."""
    results: dict[str, Any] = {
        "planta": planta,
        "tokens": query_tokens,
        "native_hits": [],
        "file_hits": [],
    }

    # 1. Buscar en documentos nativos clave de la planta (y tie-ins)
    native_sources = [
        d for d in CURATED_DOCS
        if d["path"].lower().endswith((".xls", ".xlsx"))
        or "critical line list" in d["tipo"].lower()
        or "4to compresor" in d["tipo"].lower()
        or "clorinación" in d["tipo"].lower()
    ]
    for tok in query_tokens:
        for src in native_sources:
            p = src["path"]
            if p.lower().endswith(".pdf"):
                hits = search_pdf_text(p, tok, max_hits=5)
                for h in hits:
                    if h["page"] > 0:
                        results["native_hits"].append(
                            {"fuente": Path(p).name, "path": p, "ubicacion": f"Pág. {h['page']}", "texto": h["snippet"]}
                        )
            else:
                hits = search_excel_text(p, tok, max_hits=5)
                for h in hits:
                    results["native_hits"].append(
                        {
                            "fuente": Path(p).name,
                            "path": p,
                            "ubicacion": f"{h['sheet']} fila {h['row']}",
                            "texto": h["snippet"],
                        }
                    )

    # 2. Buscar archivos en el índice SQLite de Z:\
    for tok in query_tokens[:3]:
        files = search_z_index(tok, planta="Todas", limit=8)
        for f in files:
            results["file_hits"].append(f)

    return results
