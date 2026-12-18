from __future__ import annotations

import json
from pathlib import Path
import time
import pandas as pd
import requests

# ==============================================================================
# 1. PERCORSI E PARAMETRI PVGIS (1 kWp)
# ==============================================================================
BASE_DIR = Path(__file__).resolve().parent
ELENCO_PATH = BASE_DIR / "Elenco_Province_Uts.xlsx"
OUT_DIR = BASE_DIR / "data" / "interim" / "serie"
OUT_PARQUET = OUT_DIR / "pv_orario.parquet"
CACHE_COORD_PATH = OUT_DIR / "coordinate_province.json"
CACHE_PARTIAL_DIR = OUT_DIR / "cache_province"

PVGIS_URL = "https://re.jrc.ec.europa.eu/api/v5_3/seriescalc"

PARAMS_PVGIS = {
    "peakpower": 1.0,        # 1 kWp -> produzione normalizzata per kWp
    "loss": 14.0,            # Perdite di sistema (%)
    "angle": 30,             # Inclinazione moduli (gradi)
    "aspect": 0,             # Orientamento: 0 = Sud
    "mountingplace": "free",
    "pvcalculation": 1,
    "outputformat": "json",
    "browser": 0,
    # Opzionale: decommenta se vuoi forzare un intervallo specifico supportato dall'endpoint
    # "startyear": 2023,
    # "endyear": 2023,
}

HEADERS_PVGIS = {"User-Agent": "VSCode-PVGIS-Province-Parquet/1.0"}
HEADERS_GEO = {"User-Agent": "VSCode-PVGIS-Geocoder/1.0 (contact@example.com)"}


def carica_coordinate_cache() -> dict[str, dict[str, float]]:
    if CACHE_COORD_PATH.exists():
        return json.loads(CACHE_COORD_PATH.read_text(encoding="utf-8"))
    return {}


def salva_coordinate_cache(cache: dict[str, dict[str, float]]) -> None:
    CACHE_COORD_PATH.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")


def ottieni_coordinate(nome_provincia: str, regione: str, cache: dict) -> tuple[float, float] | None:
    chiave = nome_provincia.strip()
    if chiave in cache:
        return cache[chiave]["lat"], cache[chiave]["lon"]

    query = f"{chiave}, {regione}, Italia"
    resp = requests.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": query, "format": "json", "limit": 1},
        headers=HEADERS_GEO,
        timeout=30,
    )
    resp.raise_for_status()
    risultati = resp.json()
    if not risultati:
        return None

    lat = float(risultati[0]["lat"])
    lon = float(risultati[0]["lon"])
    cache[chiave] = {"lat": lat, "lon": lon}
    salva_coordinate_cache(cache)
    time.sleep(1.1)  # Rispetta il rate limit di Nominatim
    return lat, lon


def scarica_pv_orario(cod_prov: int, lat: float, lon: float) -> pd.DataFrame:
    cache_file = CACHE_PARTIAL_DIR / f"prov_{cod_prov}.parquet"
    if cache_file.exists():
        return pd.read_parquet(cache_file)

    params = {"lat": lat, "lon": lon, **PARAMS_PVGIS}
    resp = requests.get(PVGIS_URL, params=params, headers=HEADERS_PVGIS, timeout=60)
    resp.raise_for_status()
    payload = resp.json()

    hourly = payload.get("outputs", {}).get("hourly", [])
    if not hourly:
        raise ValueError(f"Nessun dato orario restituito per cod_prov={cod_prov}")

    df = pd.DataFrame(hourly)
    # Normalizza timestamp a ora piena UTC
    dt_utc = pd.to_datetime(df["time"], format="%Y%m%d:%H%M", utc=True).dt.floor("h")

    # In PVGIS seriescalc, "P" è in Watt -> kWh su passo orario per 1 kWp
    pv_kwh_per_kwp = pd.to_numeric(df["P"], errors="coerce").fillna(0.0) / 1000.0

    out = pd.DataFrame({
        "data_ora_utc": dt_utc,
        "cod_prov": int(cod_prov),
        "pv_kwh_per_kwp": pv_kwh_per_kwp.astype("float64"),
    })
    # Deduplica eventuali collisioni sull'ora piena tenendo la media
    out = out.groupby(["data_ora_utc", "cod_prov"], as_index=False)["pv_kwh_per_kwp"].mean()

    out.to_parquet(cache_file, index=False)
    time.sleep(1.0)
    return out


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_PARTIAL_DIR.mkdir(parents=True, exist_ok=True)

    elenco = pd.read_excel(ELENCO_PATH, sheet_name="Province_Uts", keep_default_na=False)
    coord_cache = carica_coordinate_cache()

    frames: list[pd.DataFrame] = []
    errori: list[str] = []

    for _, row in elenco.iterrows():
        cod_prov = int(row["Codice Provincia (storico)"])
        nome = str(row["Provincia/Uts"]).strip()
        regione = str(row["Regione"]).strip()

        try:
            coords = ottieni_coordinate(nome, regione, coord_cache)
            if coords is None:
                raise RuntimeError("Coordinate non trovate")
            lat, lon = coords
            df_prov = scarica_pv_orario(cod_prov, lat, lon)
            frames.append(df_prov)
            print(f"[OK] {cod_prov:3d} - {nome}: {len(df_prov)} righe")
        except Exception as exc:
            errori.append(f"{cod_prov} ({nome}): {exc}")
            print(f"[ERR] {cod_prov:3d} - {nome}: {exc}")

    if not frames:
        raise RuntimeError("Nessuna serie scaricata; impossibile creare pv_orario.parquet.")

    df_finale = pd.concat(frames, ignore_index=True)
    df_finale["cod_prov"] = df_finale["cod_prov"].astype("int32")
    df_finale["data_ora_utc"] = pd.to_datetime(df_finale["data_ora_utc"], utc=True).dt.floor("h")
    df_finale = df_finale.sort_values(["cod_prov", "data_ora_utc"]).reset_index(drop=True)

    df_finale.to_parquet(OUT_PARQUET, index=False, engine="pyarrow", compression="snappy")
    print(f"\nSalvato: {OUT_PARQUET} ({len(df_finale):,} righe)")

    if errori:
        print(f"\nProvince con errori ({len(errori)}):")
        for err in errori:
            print(" -", err)


if __name__ == "__main__":
    main()
