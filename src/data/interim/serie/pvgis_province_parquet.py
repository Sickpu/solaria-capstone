from __future__ import annotations

import time
from pathlib import Path
import pandas as pd
import requests

# ==============================================================================
# 1. PERCORSI (src/pvgis_province_parquet.py)
# ==============================================================================
BASE_DIR = Path(__file__).resolve().parent.parent
CONFINI_PATH = BASE_DIR / "data" / "raw" / "Confini_ISTAT_2025_centroidi.xlsx"
OUT_DIR = BASE_DIR / "data" / "interim" / "serie"
OUT_PARQUET = OUT_DIR / "pv.parquet"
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
    "startyear": 2023,
    "endyear": 2023,
}

HEADERS_PVGIS = {"User-Agent": "VSCode-PVGIS-Province-Parquet/2.4"}


def carica_centroidi_istat() -> pd.DataFrame:
    confini = (
        CONFINI_PATH
        if CONFINI_PATH.exists()
        else BASE_DIR / "Confini_ISTAT_2025_centroidi.xlsx"
    )
    if not confini.exists():
        raise FileNotFoundError(f"File confini ISTAT non trovato: {CONFINI_PATH}")

    prov = pd.read_excel(confini, sheet_name="Province")
    needed = ["COD_UTS", "DEN_UTS", "CENTROIDE_LAT", "CENTROIDE_LON"]
    missing = [c for c in needed if c not in prov.columns]
    if missing:
        raise ValueError(f"Colonne mancanti nel foglio Province: {missing}")

    df = prov[needed].copy()
    df["cod_prov"] = pd.to_numeric(df["COD_UTS"], errors="raise").astype(int)
    df["CENTROIDE_LAT"] = pd.to_numeric(df["CENTROIDE_LAT"], errors="raise").astype(float)
    df["CENTROIDE_LON"] = pd.to_numeric(df["CENTROIDE_LON"], errors="raise").astype(float)

    return df.drop_duplicates(subset=["cod_prov"]).sort_values("cod_prov").reset_index(drop=True)


def scarica_pv_orario(cod_uts: int, lat: float, lon: float) -> pd.DataFrame:
    cache_file = CACHE_PARTIAL_DIR / f"uts_{cod_uts}.parquet"
    if cache_file.exists():
        cached = pd.read_parquet(cache_file)
        if "data_ora_utc" in cached.columns and "data_ora_uts" not in cached.columns:
            cached = cached.rename(columns={"data_ora_utc": "data_ora_uts"})
        return cached[["data_ora_uts", "cod_prov", "pv_kwh_per_kwp"]]

    params = {"lat": lat, "lon": lon, **PARAMS_PVGIS}
    resp = requests.get(PVGIS_URL, params=params, headers=HEADERS_PVGIS, timeout=60)
    resp.raise_for_status()
    payload = resp.json()

    hourly = payload.get("outputs", {}).get("hourly", [])
    if not hourly:
        raise ValueError(f"Nessun dato orario restituito per cod_prov(UTS)={cod_uts}")

    df = pd.DataFrame(hourly)
    dt_uts = pd.to_datetime(df["time"], format="%Y%m%d:%H%M", utc=True).dt.floor("h")
    pv_kwh_per_kwp = pd.to_numeric(df["P"], errors="coerce") / 1000.0
    if pv_kwh_per_kwp.isna().any():
        raise ValueError(f"Valori PVGIS non validi per cod_prov(UTS)={cod_uts}")

    out = pd.DataFrame({
        "data_ora_uts": dt_uts,
        "cod_prov": int(cod_uts),
        "pv_kwh_per_kwp": pv_kwh_per_kwp.astype("float64"),
    })
    out = out.groupby(["data_ora_uts", "cod_prov"], as_index=False)["pv_kwh_per_kwp"].mean()

    out.to_parquet(cache_file, index=False)
    time.sleep(1.0)
    return out


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_PARTIAL_DIR.mkdir(parents=True, exist_ok=True)

    territori = carica_centroidi_istat()
    frames: list[pd.DataFrame] = []
    errori: list[str] = []

    for _, row in territori.iterrows():
        cod_uts = int(row["cod_prov"])
        nome = str(row["DEN_UTS"]).strip()
        lat = float(row["CENTROIDE_LAT"])
        lon = float(row["CENTROIDE_LON"])

        try:
            df_prov = scarica_pv_orario(cod_uts, lat, lon)
            frames.append(df_prov)
            print(f"[OK] UTS {cod_uts:3d} - {nome}: {len(df_prov)} righe")
        except Exception as exc:
            errori.append(f"UTS {cod_uts} ({nome}): {exc}")
            print(f"[ERR] UTS {cod_uts:3d} - {nome}: {exc}")

    if errori:
        raise RuntimeError(f"Download incompleto ({len(errori)} errori): {errori}")

    df_finale = pd.concat(frames, ignore_index=True)
    df_finale["data_ora_uts"] = pd.to_datetime(df_finale["data_ora_uts"], utc=True).dt.floor("h")
    df_finale["cod_prov"] = df_finale["cod_prov"].astype("int32")
    df_finale["pv_kwh_per_kwp"] = df_finale["pv_kwh_per_kwp"].astype("float64")
    df_finale = (
        df_finale[["data_ora_uts", "cod_prov", "pv_kwh_per_kwp"]]
        .sort_values(["cod_prov", "data_ora_uts"])
        .reset_index(drop=True)
    )

    df_finale.to_parquet(OUT_PARQUET, index=False, engine="pyarrow", compression="snappy")
    print(f"\nSalvato: {OUT_PARQUET} ({len(df_finale):,} righe, {df_finale['cod_prov'].nunique()} UTS)")


if __name__ == "__main__":
    main() 