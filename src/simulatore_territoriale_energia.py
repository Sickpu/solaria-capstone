from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

# ==============================================================================
# 1. PARAMETRI DI SCENARIO (modificabili)
# ==============================================================================
ELETTRIFICAZIONE_DOMESTICA = 0.08  # +8% consumi domestici
EFFICIENZA_NON_DOMESTICA = -0.05  # -5% consumi non domestici (imprese)
TARGET_COPERTURA_FV = 0.35  # 35% dei consumi simulati

PRODUCIBILITA_FALLBACK = {
    "Nord-ovest": 1260.0,
    "Nord-est": 1290.0,
    "Centro": 1420.0,
    "Sud": 1540.0,
    "Isole": 1620.0,
}

# ==============================================================================
# 2. PERCORSI
# ==============================================================================
BASE_DIR = Path(__file__).resolve().parent
INPUT_XLSX = BASE_DIR / "Imprese_Popolazione_Consumi_Province.xlsx"
PV_PARQUET = BASE_DIR / "data" / "interim" / "serie" / "pv_orario.parquet"
OUT_DIR = BASE_DIR / "data" / "processed"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def carica_producibilita_annua(df_prov: pd.DataFrame) -> pd.Series:
  """Usa pv_orario.parquet se disponibile, altrimenti fallback per ripartizione."""
  if PV_PARQUET.exists():
    pv = pd.read_parquet(PV_PARQUET)
    col_pv = (
        "pv_kwh_per_kwp"
        if "pv_kwh_per_kwp" in pv.columns
        else "pv_kwh-per-kwp"
    )
    annua = (
        pv.groupby("cod_prov", as_index=False)[col_pv]
        .sum()
        .rename(columns={col_pv: "producibilita_kwh_kwp"})
    )
    merged = df_prov[["Cod. Storico"]].merge(
        annua, left_on="Cod. Storico", right_on="cod_prov", how="left"
    )
    return merged["producibilita_kwh_kwp"]

  return df_prov["Ripartizione"].map(PRODUCIBILITA_FALLBACK).fillna(1380.0)


def main() -> None:
  df_raw = pd.read_excel(
      INPUT_XLSX, sheet_name="Dati_Integrati", header=2
  )
  df = df_raw[df_raw["Cod. Storico"].notna()].copy()
  df["Cod. Storico"] = df["Cod. Storico"].astype(int)

  prod_annua = carica_producibilita_annua(df)
  fallback_map = df["Ripartizione"].map(PRODUCIBILITA_FALLBACK).fillna(1380.0)
  df["Producibilita_kWh_kWp"] = prod_annua.fillna(fallback_map)
  df["Fonte_PV"] = np.where(
      PV_PARQUET.exists() & prod_annua.notna(),
      "PVGIS_Parquet",
      "Fallback_Ripartizione",
  )

  df["Dom_Sim_GWh"] = df["Consumi Domestico (GWh)"] * (
      1.0 + ELETTRIFICAZIONE_DOMESTICA
  )
  df["NonDom_Sim_GWh"] = df["Consumi Non Domestici (GWh)"] * (
      1.0 + EFFICIENZA_NON_DOMESTICA
  )
  df["Tot_Sim_GWh"] = df["Dom_Sim_GWh"] + df["NonDom_Sim_GWh"]
  df["FV_Target_MWp"] = (
      df["Tot_Sim_GWh"] * TARGET_COPERTURA_FV * 1000.0
  ) / df["Producibilita_kWh_kWp"]

  out_csv = OUT_DIR / "simulazione_territoriale.csv"
  out_xlsx = OUT_DIR / "simulazione_territoriale.xlsx"

  df.to_csv(out_csv, index=False)
  with pd.ExcelWriter(out_xlsx, engine="openpyxl") as writer:
    df.to_excel(writer, sheet_name="Simulazione_Province", index=False)
    riep = (
        df.groupby("Ripartizione", as_index=False)
        .agg(
            Province=("Provincia / UTS", "count"),
            Consumi_Base_GWh=("Consumi Totali (GWh)", "sum"),
            Consumi_Sim_GWh=("Tot_Sim_GWh", "sum"),
            FV_Target_MWp=("FV_Target_MWp", "sum"),
        )
        .sort_values("Consumi_Sim_GWh", ascending=False)
    )
    riep.to_excel(writer, sheet_name="Riepilogo_Ripartizione", index=False)

  print(f"Salvati:\n- {out_csv}\n- {out_xlsx}")
  print(f"Totale consumi simulati: {df['Tot_Sim_GWh'].sum():,.2f} GWh")
  print(
      f"Totale FV target: {df['FV_Target_MWp'].sum()/1000:,.2f} GWp"
      f" ({df['FV_Target_MWp'].sum():,.0f} MWp)"
  )


if __name__ == "__main__":
  main()