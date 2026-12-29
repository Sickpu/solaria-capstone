"""
pvgis.py

Cosa fa: scarica da PVGIS la produzione oraria di un impianto fotovoltaico da 1 kWp
per ognuna delle 107 province, nel punto centrale della provincia, e salva
una tabella con una riga per ora e per provincia.

Fonte: PVGIS 5.3 del JRC (Commissione Europea), servizio "seriescalc"
       https://re.jrc.ec.europa.eu/api/v5_3/seriescalc
Anno: 2023 (lo stesso dei consumi dei clienti tipo)
Impianto: 1 kWp, perdite 14%, inclinazione 30°, orientamento sud, montaggio libero

File di partenza: data/raw/istat/Confini_ISTAT_2025_centroidi.xlsx (foglio "Province",
                  coordinate del punto centrale di ogni provincia)
File prodotto:    data/interim/serie/pvgis.parquet
Colonne prodotte: data_ora_utc, cod_prov, pv_kwh_per_kwp
Cache:            data/interim/serie/cache_province/ (un file per provincia: se il
                  programma riparte, non riscarica quelle già fatte)

Note:
    - PVGIS dà la potenza in W per 1 kWp: dividendo per 1000 si ottengono i kWh
      prodotti in quell'ora da 1 kWp installato.
    - Gli orari di PVGIS sono in UTC e cadono a metà ora (es. 10:10): vengono
      portati all'inizio dell'ora (10:00).
    - Controlli: 107 province, 8.760 ore per provincia, nessun valore negativo.
    - La produzione annua per provincia si ottiene sommando le ore di ogni provincia.
Autori: Yvan, Michael
"""


from __future__ import annotations

import time
from pathlib import Path
import pandas as pd
import requests

CONFINI_PATH = Path("data/raw/istat/Confini_ISTAT_2025_centroidi.xlsx")
OUT_DIR = Path("data/interim/serie")
OUT_PARQUET = OUT_DIR / "pvgis.parquet"
CACHE_PARTIAL_DIR = OUT_DIR / "cache_province"

PVGIS_URL = "https://re.jrc.ec.europa.eu/api/v5_3/seriescalc"

PARAMS_PVGIS = {
    "peakpower": 1.0,
    "loss": 14.0,
    "angle": 30,
    "aspect": 0,
    "mountingplace": "free",
    "pvcalculation": 1,
    "outputformat": "json",
    "browser": 0,
    "startyear": 2023,
    "endyear": 2023,
}

HEADERS_PVGIS = {"User-Agent": "VSCode-PVGIS-Province-Parquet/2.6"}

EXPECTED_PROVINCES = 107
EXPECTED_HOURS = 8760


def carica_centroidi_istat() -> pd.DataFrame:
  confini = (CONFINI_PATH)
  if not confini.exists():
    raise FileNotFoundError(f"File confini ISTAT non trovato: {CONFINI_PATH}")

  prov = pd.read_excel(confini, sheet_name="Province")
  needed = ["COD_UTS", "DEN_UTS", "CENTROIDE_LAT", "CENTROIDE_LON"]
  missing = [c for c in needed if c not in prov.columns]
  if missing:
    raise ValueError(f"Colonne mancanti nel foglio Province: {missing}")

  df = prov[needed].copy()
  df["cod_prov"] = pd.to_numeric(df["COD_UTS"], errors="raise").astype(int)
  df["descrizione"] = df["DEN_UTS"].astype(str).str.strip()
  df["CENTROIDE_LAT"] = pd.to_numeric(
      df["CENTROIDE_LAT"], errors="raise"
  ).astype(float)
  df["CENTROIDE_LON"] = pd.to_numeric(
      df["CENTROIDE_LON"], errors="raise"
  ).astype(float)

  if df["descrizione"].eq("").any() or df["descrizione"].isna().any():
    raise ValueError("Trovate descrizioni (DEN_UTS) vuote o nulle")

  df = (
      df.drop_duplicates(subset=["cod_prov"])
      .sort_values("cod_prov")
      .reset_index(drop=True)
  )
  if len(df) != EXPECTED_PROVINCES:
    raise ValueError(
        f"Attese {EXPECTED_PROVINCES} province/UTS, trovate {len(df)}"
    )
  return df


def valida_serie_provincia(
    df: pd.DataFrame, cod_uts: int, descrizione: str
) -> pd.DataFrame:
  required = ["data_ora_utc", "cod_prov", "descrizione", "pv_kwh_per_kwp"]
  missing = [c for c in required if c not in df.columns]
  if missing:
    raise ValueError(f"Colonne mancanti per UTS {cod_uts}: {missing}")

  out = df[required].copy()
  out["data_ora_utc"] = pd.to_datetime(
      out["data_ora_utc"], utc=True
  ).dt.floor("h")
  out["cod_prov"] = pd.to_numeric(out["cod_prov"], errors="raise").astype("int32")
  out["descrizione"] = descrizione
  out["pv_kwh_per_kwp"] = pd.to_numeric(
      out["pv_kwh_per_kwp"], errors="coerce"
  )

  if out["pv_kwh_per_kwp"].isna().any():
    raise ValueError(f"Valori PVGIS non validi (NaN) per UTS {cod_uts}")

  out["pv_kwh_per_kwp"] = out["pv_kwh_per_kwp"].astype("float64")
  out = out.groupby(
      ["data_ora_utc", "cod_prov", "descrizione"], as_index=False
  )["pv_kwh_per_kwp"].mean()
  out = out.sort_values(["cod_prov", "data_ora_utc"]).reset_index(drop=True)

  if len(out) != EXPECTED_HOURS:
    raise ValueError(
        f"UTS {cod_uts}: attese {EXPECTED_HOURS} ore, trovate {len(out)}"
    )

  return out


def scarica_pv_orario(
    cod_uts: int, descrizione: str, lat: float, lon: float
) -> pd.DataFrame:
  cache_file = CACHE_PARTIAL_DIR / f"uts_{cod_uts}.parquet"
  if cache_file.exists():
    cached = pd.read_parquet(cache_file)
    if "descrizione" not in cached.columns:
      cached["descrizione"] = descrizione
    return valida_serie_provincia(cached, cod_uts, descrizione)

  params = {"lat": lat, "lon": lon, **PARAMS_PVGIS}
  resp = requests.get(
      PVGIS_URL, params=params, headers=HEADERS_PVGIS, timeout=60
  )
  resp.raise_for_status()
  payload = resp.json()

  hourly = payload.get("outputs", {}).get("hourly", [])
  if not hourly:
    raise ValueError(f"Nessun dato orario restituito per UTS {cod_uts}")

  df = pd.DataFrame(hourly)
  dt_utc = pd.to_datetime(df["time"], format="%Y%m%d:%H%M", utc=True).dt.floor(
      "h"
  )
  pv_kwh_per_kwp = pd.to_numeric(df["P"], errors="coerce") / 1000.0

  out = pd.DataFrame({
      "data_ora_utc": dt_utc,
      "cod_prov": int(cod_uts),
      "descrizione": descrizione,
      "pv_kwh_per_kwp": pv_kwh_per_kwp,
  })
  out = valida_serie_provincia(out, cod_uts, descrizione)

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
    descrizione = str(row["descrizione"]).strip()
    lat = float(row["CENTROIDE_LAT"])
    lon = float(row["CENTROIDE_LON"])

    try:
      df_prov = scarica_pv_orario(cod_uts, descrizione, lat, lon)
      frames.append(df_prov)
      print(f"[OK] UTS {cod_uts:3d} - {descrizione}: {len(df_prov)} ore")
    except Exception as exc:
      errori.append(f"UTS {cod_uts} ({descrizione}): {exc}")
      print(f"[ERR] UTS {cod_uts:3d} - {descrizione}: {exc}")

  if errori:
    raise RuntimeError(f"Download incompleto ({len(errori)} errori): {errori}")

  df_finale = pd.concat(frames, ignore_index=True)
  df_finale = (
      df_finale[["data_ora_utc", "cod_prov", "pv_kwh_per_kwp"]]
      .sort_values(["cod_prov", "data_ora_utc"])
      .reset_index(drop=True)
  )

  n_prov = df_finale["cod_prov"].nunique()
  if n_prov != EXPECTED_PROVINCES:
    raise ValueError(
        f"Attese {EXPECTED_PROVINCES} province nel parquet, trovate {n_prov}"
    )

  conteggi = df_finale.groupby("cod_prov")["data_ora_utc"].count()
  non_8760 = conteggi[conteggi != EXPECTED_HOURS]
  if not non_8760.empty:
    raise ValueError(
        f"Province con numero di ore != {EXPECTED_HOURS}: {non_8760.to_dict()}"
    )

  if (df_finale["pv_kwh_per_kwp"] < 0).any():
    raise ValueError("Trovati valori negativi in pv_kwh_per_kwp")

  df_finale.to_parquet(
      OUT_PARQUET, index=False, engine="pyarrow", compression="snappy"
  )
  print(f"\nSalvato: {OUT_PARQUET} ({len(df_finale):,} righe, {n_prov} UTS)")


if __name__ == "__main__":
  main()