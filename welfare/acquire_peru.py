"""Acquire real Peruvian public datasets used as external benchmarks/context.

Two sources, both reproducible from this script alone (no interactive steps,
no credentials):

  inei_poverty  -- INEI's official departmental monetary-poverty-incidence series
                   (2015-2024), from the statistical annex of "Peru: Evolucion de
                   la Pobreza Monetaria, 2015-2024" (cdn.www.gob.pe). General
                   population, not military-family-specific; used only as a
                   regional-disparity benchmark (see PERUVIAN_INSTITUTIONAL_CONTEXT.md).

  mef_siaf      -- A bounded prefix scan of MEF's national budget-execution open
                   dataset (api.datosabiertos.mef.gob.pe), aggregated to
                   department x month x function totals. The API supports no
                   server-side filtering (verified empirically: q=, filters= and
                   exact-field query params are silently ignored) and the file
                   has ~11.2M rows/year, so this is a documented PARTIAL,
                   contiguous-prefix sample (regional-government rows only in the
                   scanned prefix; no confirmed Defense-sector rows were found in
                   it), never the full national total. See DATASET_CARD.md.

Raw downloads go to data/raw/ (gitignored, regenerate on demand). Small derived
CSV/JSON used by the rest of the pipeline go to data/processed/ (committed).
Provenance (source URL, checksum, retrieval time, coverage) goes to
data/metadata/ (committed).
"""
import argparse
import csv
import hashlib
import io
import json
import time
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

UA = "WelfareResearchPlatform/1.0 (+academic research)"

INEI_ANNEX_PAGE_URL = "https://www.gob.pe/institucion/inei/informes-publicaciones/6763186-peru-evolucion-de-la-pobreza-mone"
INEI_ANNEX_ZIP_URL = "https://cdn.www.gob.pe/uploads/document/file/8058555/6763186-anexo-estadistico-excel.zip"
INEI_ANNEX_SHEET_FILE = "03_FGT de Pobreza 2015-2024_informe.xlsx"
INEI_ANNEX_SHEET = "3.1"

MEF_RESOURCE_ID_BY_YEAR = {2024: "a50cf1dc-1655-446d-95a3-de6d5351dc8c"}
MEF_API = "https://api.datosabiertos.mef.gob.pe/DatosAbiertos/v1/datastore_search"


def _request(url, timeout=120, max_bytes=100_000_000):
    req = Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urlopen(req, timeout=timeout) as r:
        data = r.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError("response exceeded size limit")
    return data


def inei_poverty(raw_dir, out_dir, meta_dir):
    raw = _request(INEI_ANNEX_ZIP_URL)
    raw_dir.mkdir(parents=True, exist_ok=True)
    zip_path = raw_dir / "inei_poverty_annex.zip"
    zip_path.write_bytes(raw)

    import openpyxl  # local import: only needed for this source
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        names = [n for n in zf.namelist() if n.endswith(INEI_ANNEX_SHEET_FILE)]
        if not names:
            raise ValueError("INEI annex structure changed; expected sheet file not found")
        with zf.open(names[0]) as fh:
            wb = openpyxl.load_workbook(io.BytesIO(fh.read()), data_only=True, read_only=True)

    ws = wb[INEI_ANNEX_SHEET]
    rows = list(ws.iter_rows(values_only=True))
    years = list(range(2015, 2025))
    header_row = next(i for i, row in enumerate(rows) if row[0] == "Departamentos")
    out_rows, i = [], header_row + 1
    while True:
        row = rows[i]
        name = row[0]
        if name is None or (isinstance(name, str) and not name.strip()) or \
           (isinstance(name, str) and (name.startswith("*") or name[0].isdigit() is False and name[:1] in ("N", "F", "1", "2") and ("Nota" in name or "Fuente" in name))):
            break
        values = row[1:11]
        if len(values) < 10 or any(v is None for v in values):
            break
        clean_name = name.replace(" 1/", "").replace(" 2/", "").strip()
        for y, v in zip(years, values):
            out_rows.append({"department": clean_name, "year": y, "monetary_poverty_incidence_pct": round(float(v), 4)})
        i += 1

    if len(out_rows) < 200:
        raise ValueError("INEI poverty table quality gate failed: too few rows parsed")

    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "inei_poverty_incidence_by_department_2015_2024.csv"
    with out_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["department", "year", "monetary_poverty_incidence_pct"])
        w.writeheader()
        w.writerows(out_rows)

    meta_dir.mkdir(parents=True, exist_ok=True)
    meta = {
        "dataset": "INEI monetary poverty incidence by department, 2015-2024",
        "source_institution": "Instituto Nacional de Estadistica e Informatica (INEI), Peru",
        "source_page": INEI_ANNEX_PAGE_URL,
        "source_annex_zip_url": INEI_ANNEX_ZIP_URL,
        "source_sheet": f"{INEI_ANNEX_SHEET_FILE} / sheet {INEI_ANNEX_SHEET} (Cuadro III.1)",
        "underlying_survey": "Encuesta Nacional de Hogares (ENAHO), continua, 2015-2024",
        "variable_definition": "FGT(0) headcount monetary poverty incidence, percent of departmental population "
                                "below the national monetary poverty line; official INEI annual estimate "
                                "(expansion-factor-weighted by INEI prior to publication)",
        "rows": len(out_rows),
        "departments": sorted({r["department"] for r in out_rows}),
        "years": years,
        "retrieved_utc": datetime.now(timezone.utc).isoformat(),
        "license": "INEI open publication; public statistical result, free reuse with source citation",
        "raw_zip_sha256": hashlib.sha256(raw).hexdigest(),
        "derived_csv_sha256": hashlib.sha256(out_path.read_bytes()).hexdigest(),
        "is_synthetic": False,
        "notes": "General population poverty, NOT military-family-specific; used only as an external "
                 "regional-disparity benchmark, per PERUVIAN_INSTITUTIONAL_CONTEXT.md.",
    }
    (meta_dir / "inei_poverty_incidence_by_department_provenance.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"rows": len(out_rows), "out_path": str(out_path)}


def mef_siaf_sample(raw_dir, out_dir, meta_dir, year=2024, max_pages=40, limit=32000):
    """Bounded prefix scan; see module docstring for why it cannot be a full/filtered extract."""
    resource_id = MEF_RESOURCE_ID_BY_YEAR[year]
    agg = defaultdict(lambda: {"MONTO_PIM": 0.0, "MONTO_DEVENGADO": 0.0, "MONTO_GIRADO": 0.0, "rows": 0})
    sector_tally = defaultdict(int)
    total_in_dataset = None
    t0 = time.time()
    page = 0
    for page in range(max_pages):
        offset = page * limit
        url = f"{MEF_API}?resource_id={resource_id}&limit={limit}&offset={offset}"
        data = json.loads(_request(url, timeout=60))
        if total_in_dataset is None:
            total_in_dataset = int(data["result"]["include_total"])
        records = data["records"]
        if not records:
            break
        for rec in records:
            sector_tally[rec.get("SECTOR_NOMBRE", "")] += 1
            key = (rec.get("DEPARTAMENTO_EJECUTORA_NOMBRE", ""), rec.get("MES_EJE", ""), rec.get("FUNCION_NOMBRE", ""))
            a = agg[key]
            a["rows"] += 1
            for field in ("MONTO_PIM", "MONTO_DEVENGADO", "MONTO_GIRADO"):
                try:
                    a[field] += float(rec.get(field, 0) or 0)
                except (TypeError, ValueError):
                    pass

    rows_scanned = sum(v["rows"] for v in agg.values())
    if rows_scanned < limit:
        raise ValueError("MEF scan quality gate failed: fewer rows scanned than one page")

    out_rows = [
        {"departamento_ejecutora": dept or "SIN_DEPARTAMENTO", "mes_eje": month, "funcion": funcion or "SIN_FUNCION",
         "pim_soles": round(v["MONTO_PIM"], 2), "devengado_soles": round(v["MONTO_DEVENGADO"], 2),
         "girado_soles": round(v["MONTO_GIRADO"], 2), "source_rows": v["rows"]}
        for (dept, month, funcion), v in agg.items()
    ]
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"mef_siaf_{year}_regional_sample.json"
    out_path.write_text(json.dumps(out_rows, ensure_ascii=False), encoding="utf-8")

    meta_dir.mkdir(parents=True, exist_ok=True)
    meta = {
        "dataset": f"MEF SIAF budget execution, {year}, bounded prefix sample",
        "resource_id": resource_id,
        "api_endpoint": MEF_API,
        "total_rows_in_dataset": total_in_dataset,
        "rows_scanned": rows_scanned,
        "pages_fetched": page + 1,
        "scanned_fraction": rows_scanned / total_in_dataset if total_in_dataset else None,
        "sector_tally_in_scan": dict(sector_tally),
        "aggregation_groups": len(out_rows),
        "elapsed_seconds": time.time() - t0,
        "retrieved_utc": datetime.now(timezone.utc).isoformat(),
        "method": "Sequential offset/limit pagination from offset=0. The API ignores q=, filters= and "
                  "exact-field-name query parameters (verified empirically: identical first rows returned "
                  "regardless); no server-side filter is available, so this is a CONTIGUOUS PREFIX sample, "
                  "not random/stratified, and not the full table. The dump/export endpoint returns 401 "
                  "without an API key not available in this session.",
        "license": "MEF open data (datosabiertos.mef.gob.pe); public budget-execution record",
        "is_synthetic": False,
        "notes": "Every row scanned so far belongs to SECTOR_NOMBRE='GOBIERNOS REGIONALES' (or "
                 "'MANCOMUNIDADES REGIONALES'); no confirmed central-government Defense-sector row was "
                 "found in this scan. Do NOT treat this as Defense or military-welfare budget data; it is "
                 "a general regional-government execution benchmark only, named 'budget_allocations' in "
                 "the data model purely as a structural example.",
    }
    (meta_dir / f"mef_siaf_{year}_regional_sample_provenance.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"rows_scanned": rows_scanned, "groups": len(out_rows), "out_path": str(out_path)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", choices=["inei_poverty", "mef_siaf", "all"], default="all")
    p.add_argument("--raw", type=Path, default=Path("data/raw"))
    p.add_argument("--out", type=Path, default=Path("data/processed"))
    p.add_argument("--meta", type=Path, default=Path("data/metadata"))
    p.add_argument("--mef-max-pages", type=int, default=40)
    args = p.parse_args()

    result = {}
    if args.source in ("inei_poverty", "all"):
        try:
            result["inei_poverty"] = {"status": "ok", **inei_poverty(args.raw, args.out, args.meta)}
        except Exception as exc:
            result["inei_poverty"] = {"status": "failed", "error": str(exc)}
        print("inei_poverty", result["inei_poverty"]["status"], flush=True)
    if args.source in ("mef_siaf", "all"):
        try:
            result["mef_siaf"] = {"status": "ok", **mef_siaf_sample(args.raw, args.out, args.meta, max_pages=args.mef_max_pages)}
        except Exception as exc:
            result["mef_siaf"] = {"status": "failed", "error": str(exc)}
        print("mef_siaf", result["mef_siaf"]["status"], flush=True)

    args.meta.mkdir(parents=True, exist_ok=True)
    (args.meta / "acquisition_status_peru.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0 if any(v["status"] == "ok" for v in result.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
