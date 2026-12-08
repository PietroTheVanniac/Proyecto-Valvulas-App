from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Any

import pymupdf as fitz  # PyMuPDF
import openpyxl
import xlrd

APP_DIR = Path(__file__).resolve().parent.parent
INDEX_DB = APP_DIR / "z_index.db"
Z_ROOT = Path(r"Z:\\")

# Documentos clave verificados y pre-catalogados
CURATED_DOCS: list[dict[str, str]] = [
    {
        "planta": "Planta II",
        "tipo": "Critical Line List (Texto nativo)",
        "path": r"Z:\DOC. PROYECTO EXPANSION\02. PLANOS Y DOCS TEC. INELECTRA-METOR II\P   Piping\Dws & Docs Last Rev\01-900-T31-TEC-004-REV.2.... CRITICAL LINE LIST.pdf",
        "nota": "108 págs. con texto nativo buscable. Fuente #1 de P/T de diseño y operación.",
    },
    {
        "planta": "Planta II",
        "tipo": "Índice Isométricos Tuberías (Excel nativo)",
        "path": r"Z:\DOC. PROYECTO EXPANSION\04. ISOMETRICOS INLECTRA-METOR II\Isometric PIPING PDF\Indice NATIVOS Isométricos Tuberías.xls",
        "nota": "4,562 filas. Ubica tags de líneas (incluye 167 isos -N-).",
    },
    {
        "planta": "Planta I",
        "tipo": "Line Index MHI (PDF escaneado)",
        "path": r"Z:\DOC-CIT-PLANTA I\MANUALES MHI\PIPING\PIPING 1-3\P-2. Line Index and Data Sheet\3480 P208-00100 Line Index.pdf",
        "nota": "Rev. 6 As Built, 124 págs. Escaneado sin OCR; también cubre tie-ins <10000 de PII.",
    },
    {
        "planta": "Planta II",
        "tipo": "Line Index MHI (PDF escaneado)",
        "path": r"Z:\DOC. PROYECTO EXPANSION\01 PLANOS Y DOCS TEC. MHI-METOR II\P    Piping Engineering\Dwgs & Docs Last Rev\P208-00100_Rev10.... LINE INDEX .pdf",
        "nota": "148 págs. Escaneado sin OCR; cubre líneas no críticas MHI.",
    },
    {
        "planta": "Planta I",
        "tipo": "Lista de Líneas Flare M-721 (Excel nativo)",
        "path": r"Z:\OTHER PROJECTS\SAT-23-006-06-IN Reemplazo del Sistema de Ignición Flare M-721\Ingeniería\3. Mecánica\Documentos\Nativos\SER-IN-M-PL-003 LISTA DE LÍNEAS (Cuerpo) - Rev. 1.xlsx",
        "nota": "Cierra 3480-B260-70050 (FNG-5604-LC3, IA-5214-LC2).",
    },
    {
        "planta": "Planta I",
        "tipo": "Lista de Líneas Muelle PQV (Excel nativo)",
        "path": r"Z:\OTHER PROJECTS\01 NVA LINEAS METANOL MUELLE PQV- Marine Terminal\06 INGENIERIA\02 DVD Tecnoconsult\Procesos\Doc\00tna867_03.xls",
        "nota": "Hoja Proceso: líneas PMA-LC3 desde Tie-in METOR.",
    },
    {
        "planta": "Planta II",
        "tipo": "Lista de Líneas 4to Compresor K-640D",
        "path": r"Z:\OTHER PROJECTS\07 Ingenieria 4to Compresor K-640D\6. Procesos\Documentos\1331-01-060-P45-TEC-002-REV-1.pdf",
        "nota": "Líneas de descarga aire PA-15202A y CWE-14557/4557.",
    },
    {
        "planta": "Ambas",
        "tipo": "Lista Materiales Clorinación (Check PVC LX5S)",
        "path": r"Z:\OTHER PROJECTS\SAT-11-014-14-IP... Mejoras en el sistema de Clorinación METOR\DISEÑO MECÁNICO\1309-01-20-T01-TEC-001 Lista de Materiales.pdf",
        "nota": "p. 8 Item 20: Val. Check Vertical HIVP (PVC) ANSI 150 FF.",
    },
    {
        "planta": "Planta I",
        "tipo": "Data Sheet Steam Generation (B-620A/B, P-621AT)",
        "path": r"Z:\DOC-CIT-PLANTA I\MANUALES MHI\BASIC\B-1-4\B-4  Equipment Data Sheet\3480 B264-10010 4.11 Data Sheet Steam Generation System.pdf",
        "nota": "Rev. 3: p. 8 calderas B-620A/B, p. 27 condensador P-621-AT-E1.",
    },
    {
        "planta": "Planta II",
        "tipo": "Piping Spec K-1101 / K-1301",
        "path": r"Z:\DOC. PROYECTO EXPANSION\01 PLANOS Y DOCS TEC. MHI-METOR II\M    Mechanical\Dwgs & Docs Last Rev\M321-00500_Rev06....K-1101-1101T & K-1301-1301T PIPING MATERIAL SPEC.pdf",
        "nota": "Clases M1S-F, M1S-G, M2S, M3S, M5S y líneas NH-15446..15448.",
    },
]

DEFAULT_INDEX_ROOTS = [
    r"Z:\P&ID ACTUALIZADOS\P&ID ACTUALIZADOS 2023",
    r"Z:\DOC-CIT-PLANTA I\MANUALES MHI\PIPING",
    r"Z:\DOC-CIT-PLANTA I\MANUALES MHI\BASIC",
    r"Z:\DOC-CIT-PLANTA I\PFD PLANTA I",
    r"Z:\DOC. PROYECTO EXPANSION\01 PLANOS Y DOCS TEC. MHI-METOR II",
    r"Z:\DOC. PROYECTO EXPANSION\02. PLANOS Y DOCS TEC. INELECTRA-METOR II",
    r"Z:\MANUALES DEL OTS",
    r"Z:\OTHER PROJECTS",
]


def _init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS files (
            id INTEGER PRIMARY KEY,
            planta TEXT,
            name TEXT,
            ext TEXT,
            folder TEXT,
            full_path TEXT UNIQUE,
            size_kb REAL
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_files_name ON files(name)")
    conn.commit()


def _infer_plant(path_str: str) -> str:
    low = path_str.lower()
    if "3480" in low or "planta i\\" in low or "planta i/" in low or "doc-cit-planta i" in low:
        return "Planta I"
    if "3827" in low or "planta ii" in low or "expansion" in low:
        return "Planta II"
    return "General / Ambas"


def build_z_index(roots: list[str] | None = None, db_path: Path = INDEX_DB) -> int:
    roots = roots or DEFAULT_INDEX_ROOTS
    conn = sqlite3.connect(db_path, timeout=30.0)
    _init_db(conn)
    conn.execute("DELETE FROM files")
    batch: list[tuple[str, str, str, str, str, float]] = []
    allowed_exts = {".pdf", ".xls", ".xlsx", ".csv", ".doc", ".docx"}

    for root_str in roots:
        root = Path(root_str)
        if not root.exists():
            continue
        for dirpath, _, filenames in os.walk(root):
            for fn in filenames:
                ext = Path(fn).suffix.lower()
                if ext not in allowed_exts:
                    continue
                full = str(Path(dirpath) / fn)
                try:
                    size_kb = round(os.path.getsize(full) / 1024.0, 1)
                except OSError:
                    size_kb = 0.0
                batch.append((_infer_plant(full), fn, ext, dirpath, full, size_kb))
                if len(batch) >= 500:
                    conn.executemany(
                        "INSERT OR IGNORE INTO files (planta, name, ext, folder, full_path, size_kb) VALUES (?,?,?,?,?,?)",
                        batch,
                    )
                    batch.clear()

    if batch:
        conn.executemany(
            "INSERT OR IGNORE INTO files (planta, name, ext, folder, full_path, size_kb) VALUES (?,?,?,?,?,?)",
            batch,
        )
    conn.commit()
    count = conn.execute("SELECT COUNT(*) FROM files").fetchone()[0]
    conn.close()
    return int(count)


def index_stats(db_path: Path = INDEX_DB) -> int:
    if not db_path.exists():
        return 0
    conn = sqlite3.connect(db_path, timeout=30.0)
    _init_db(conn)
    count = conn.execute("SELECT COUNT(*) FROM files").fetchone()[0]
    conn.close()
    return int(count)


def search_z_index(query: str, planta: str = "Todas", limit: int = 80, db_path: Path = INDEX_DB) -> list[dict[str, Any]]:
    if not db_path.exists():
        return []
    conn = sqlite3.connect(db_path, timeout=30.0)
    conn.row_factory = sqlite3.Row
    _init_db(conn)
    tokens = [t.strip() for t in query.split() if t.strip()]
    sql = "SELECT planta, name, ext, folder, full_path, size_kb FROM files WHERE 1=1"
    params: list[Any] = []
    if planta != "Todas":
        sql += " AND planta = ?"
        params.append(planta)
    for tok in tokens:
        sql += " AND (name LIKE ? OR folder LIKE ?)"
        like = f"%{tok}%"
        params.extend([like, like])
    sql += " ORDER BY name LIMIT ?"
    params.append(limit)
    rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    conn.close()
    return rows


def search_pdf_text(pdf_path: str, query: str, max_hits: int = 15) -> list[dict[str, Any]]:
    p = Path(pdf_path)
    if not p.exists():
        return [{"page": 0, "snippet": f"Archivo no encontrado: {pdf_path}"}]
    q_low = query.strip().lower()
    if not q_low:
        return []

    doc = fitz.open(p)
    hits: list[dict[str, Any]] = []
    try:
        native_pages = 0
        for i, page in enumerate(doc):
            txt = page.get_text("text") or ""
            if txt.strip():
                native_pages += 1
            if q_low in txt.lower():
                lines = [ln.strip() for ln in txt.splitlines() if q_low in ln.lower()]
                snippet = " | ".join(lines[:4])
                hits.append({"page": i + 1, "snippet": snippet[:450]})
                if len(hits) >= max_hits:
                    break
        if not hits and native_pages == 0:
            hits.append(
                {
                    "page": 0,
                    "snippet": "PDF escaneado sin capa de texto OCR. Usa el visor de páginas abajo para inspeccionar visualmente.",
                }
            )
    finally:
        doc.close()
    return hits


def search_excel_text(xls_path: str, query: str, max_hits: int = 20) -> list[dict[str, Any]]:
    p = Path(xls_path)
    if not p.exists():
        return []
    q_low = query.strip().lower()
    if not q_low:
        return []
    hits: list[dict[str, Any]] = []
    if p.suffix.lower() == ".xls":
        book = xlrd.open_workbook(p)
        for sh in book.sheets():
            for r in range(sh.nrows):
                vals = [str(sh.cell_value(r, c)).strip() for c in range(sh.ncols)]
                joined = " | ".join(v for v in vals if v)
                if q_low in joined.lower():
                    hits.append({"sheet": sh.name, "row": r + 1, "snippet": joined[:350]})
                    if len(hits) >= max_hits:
                        return hits
    else:
        wb = openpyxl.load_workbook(p, data_only=True, read_only=True)
        try:
            for sh_name in wb.sheetnames:
                ws = wb[sh_name]
                for r_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
                    joined = " | ".join(str(v).strip() for v in row if v is not None and str(v).strip())
                    if q_low in joined.lower():
                        hits.append({"sheet": sh_name, "row": r_idx, "snippet": joined[:350]})
                        if len(hits) >= max_hits:
                            return hits
        finally:
            wb.close()
    return hits


def render_pdf_page_png(pdf_path: str, page_num: int, dpi: int = 150) -> tuple[bytes | None, int]:
    p = Path(pdf_path)
    if not p.exists():
        return None, 0
    doc = fitz.open(p)
    try:
        total = len(doc)
        idx = max(0, min(page_num - 1, total - 1))
        pix = doc[idx].get_pixmap(dpi=dpi)
        return pix.tobytes("png"), total
    finally:
        doc.close()
