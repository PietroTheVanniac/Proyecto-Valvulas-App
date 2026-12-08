from __future__ import annotations

import csv
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd

EXCEL_PATH = Path(
    r"C:\Users\ptecnico\Desktop\PROYECTO\PROYECTO P&ID\Inventario_Valvulas_Check_METOR_v5_final.xlsx"
)
APP_DIR = Path(__file__).resolve().parent.parent
BACKUP_DIR = APP_DIR / "backups"
LOG_CSV = APP_DIR / "registro_cambios.csv"

COL_MAP = {
    "n_inv": 1,       # A
    "pid": 2,         # B
    "titulo_pid": 3,  # C
    "dn": 5,          # E
    "clase": 7,       # G
    "tag_linea": 8,   # H
    "fuente_tag": 9,  # I
    "linea_adj": 10,  # J
    "equipo": 11,     # K
    "instr": 12,      # L
    "desc": 13,       # M
    "fluido": 15,     # O
    "fluido_inf": 16, # P
    "ubicacion": 17,  # Q
    "funcion": 18,    # R
    "categoria": 23,  # W
    "tipo_ae": 31,    # AE
    "material_af": 32,# AF
    "cond_ag": 33,    # AG
    "obs_ah": 34,     # AH
    "criticidad": 28, # AB
    "area": 36,       # AJ
    "escenario_tipo": 42, # AP
    "validacion_esc": 45, # AS
}

EDITABLE_EXCEL_COLS = {
    "dn": "E",
    "clase": "G",
    "tag_linea": "H",
    "equipo": "K",
    "tipo_ae": "AE",
    "material_af": "AF",
    "cond_ag": "AG",
    "obs_ah": "AH",
}


def _clean(val: Any) -> str:
    if val is None:
        return ""
    return str(val).strip()


def _classify_pt(ag: str) -> str:
    low = ag.lower()
    if "dis" in low and "op" in low:
        return "Completa"
    if "op." in low or "op:" in low or "operación" in low:
        return "Solo Op."
    return "Sin P/T"


def load_inventory(excel_path: Path = EXCEL_PATH) -> pd.DataFrame:
    wb = openpyxl.load_workbook(excel_path, data_only=True, read_only=True)
    records: list[dict[str, Any]] = []
    try:
        for plant in ("Planta I", "Planta II"):
            ws = wb[plant]
            for r_idx, row in enumerate(ws.iter_rows(min_row=4, values_only=True), start=4):
                num = row[0] if len(row) > 0 else None
                if not isinstance(num, (int, float)):
                    continue

                def get_c(col_key: str) -> str:
                    idx = COL_MAP[col_key] - 1
                    return _clean(row[idx]) if idx < len(row) else ""

                dn = get_c("dn")
                clase = get_c("clase")
                ag = get_c("cond_ag")
                ae = get_c("tipo_ae")
                af = get_c("material_af")
                fluido = get_c("fluido") or get_c("fluido_inf")
                estado_pt = _classify_pt(ag)
                dn_faltante = (not dn) or dn.lower() in ("n/l", "nl", "-")
                clase_vacia = (
                    (not clase)
                    or clase.lower() in ("n/l", "-")
                    or "n/l en p&id" in clase.lower()
                    or "vendor scope" in clase.lower()
                )

                records.append(
                    {
                        "planta": plant,
                        "fila_excel": r_idx,
                        "n_inv": int(num),
                        "pid": get_c("pid"),
                        "titulo_pid": get_c("titulo_pid"),
                        "dn": dn,
                        "clase": clase,
                        "tag_linea": get_c("tag_linea"),
                        "linea_adj": get_c("linea_adj"),
                        "equipo": get_c("equipo"),
                        "instr": get_c("instr"),
                        "desc": get_c("desc"),
                        "fluido": fluido,
                        "funcion": get_c("funcion"),
                        "categoria": get_c("categoria") or "Otros / sin clasificar",
                        "fuente_tag": get_c("fuente_tag"),
                        "criticidad": get_c("criticidad"),
                        "area": get_c("area"),
                        "escenario_tipo": get_c("escenario_tipo"),
                        "validacion_esc": get_c("validacion_esc"),
                        "tipo_ae": ae,
                        "material_af": af,
                        "cond_ag": ag,
                        "obs_ah": get_c("obs_ah"),
                        "estado_pt": estado_pt,
                        "dn_faltante": dn_faltante,
                        "clase_vacia": clase_vacia,
                    }
                )
    finally:
        wb.close()

    return pd.DataFrame(records)


def compute_summary(df: pd.DataFrame) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for scope, sub in [
        ("Planta I", df[df["planta"] == "Planta I"]),
        ("Planta II", df[df["planta"] == "Planta II"]),
        ("Total", df),
    ]:
        out[scope] = {
            "total": int(len(sub)),
            "op_dis": int((sub["estado_pt"] == "Completa").sum()),
            "solo_op": int((sub["estado_pt"] == "Solo Op.").sum()),
            "sin_pt": int((sub["estado_pt"] == "Sin P/T").sum()),
            "dn_nl": int(sub["dn_faltante"].sum()),
            "clase_vacia": int(sub["clase_vacia"].sum()),
        }
    return out


def save_valve_update(
    plant: str,
    fila_excel: int,
    n_inv: int,
    updates: dict[str, str],
    source_ref: str,
    excel_path: Path = EXCEL_PATH,
) -> Path:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_file = BACKUP_DIR / f"respaldo_{ts}_{excel_path.name}"
    shutil.copy2(excel_path, backup_file)

    wb = openpyxl.load_workbook(excel_path)
    try:
        ws = wb[plant]
        changed_fields: list[str] = []
        for field_key, new_val in updates.items():
            col_letter = EDITABLE_EXCEL_COLS.get(field_key)
            if not col_letter:
                continue
            cell = ws[f"{col_letter}{fila_excel}"]
            if field_key == "dn":
                cell.number_format = "@"
            cell.value = new_val
            changed_fields.append(field_key)
        wb.save(excel_path)
    finally:
        wb.close()

    log_exists = LOG_CSV.exists()
    with LOG_CSV.open("a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        if not log_exists:
            writer.writerow(["timestamp", "planta", "n_inv", "fila_excel", "campos", "fuente"])
        writer.writerow([ts, plant, n_inv, fila_excel, ", ".join(changed_fields), source_ref])

    return backup_file
