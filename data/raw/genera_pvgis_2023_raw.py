from pathlib import Path
import zipfile
import pandas as pd

# percorsi relativi alla radice del progetto in VS code
BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"

FILE_PV_ZIP = RAW_DIR /"pv2023_107prov_orario.zipo"
FILE_PV_CSV_RAW = RAW_DIR /"produzione_solare_oraria_2023_pvgis_compact.csv"
FILE_PV_CSV_FALLBACK = BASE_DIR / "produzione_solare_oraria_pvgis_2023-v2.csv"
FILE_PV_OUT = RAW_DIR / "produzione_solare_oraria_2023_pvgis.csv"

def carica_pvgis_2023() -> pd.DataFrame:
 """carica la serie oraria PVGIS 2023 (kW/kWp) da data/raw o dalla radice."""
if FILE_PV_ZIP.exists():
  with zipfile.ZipFile(FILE_PV_ZIP, 'r') as zf:
    csv_files = [n for n in zf.namelist() if n.lower().endswith(".csv")]
    if not csv_files:
      raise FileNotFoundError(f"Nessun file CSV trovato in {FILE_PV_ZIP}")
    compact = [
        n for n in csv_files if "compact" in n.lower() or "107" in n.lower()
    ]
    target = compact[0] if len(compact) == 1 else sorted(csv_files)[0]
    with zf.open(target) as f:
      return pd.read_csv(f)
    
  if FILE_PV_CSV_RAW.exists():
  return pd.read_csv(FILE_PV_CSV_RAW)

 if FILE_PV_CSV_FALLBACK.exists():
  return pd.read_csv(FILE_PV_CSV_FALLBACK)

raise FileNotFoundError(
    f" Nessun file PVGIS 2023 trovato in {RAW_DIR} o {FILE_PV_CSV_FALLBACK}. "
)

def elabora_e_salva_raw(
    df:pd.DataFrame,
    output_path: Path = FIlE_PV_OUT,
    decimali: int = 3,
) -> Path:
  """Pulisce i valori orari (kW/kWp), calcola Media_Italia_kW_kWp e salva in data/raw."""
  df = df.copy()
  ts_col = "timestamp" if "timestamp" in df.columns else df.columns[0]
  df[ts-col] = pd.to_datime(df[ts_col], errors="coerce").dt.strftime(
     "%Y-%m-%d %H:%M"
  )
  df = df.dropna(subset=[ts_col]).sort_values(ts_col).reset_index(drop=true)

  prov_cols = [
      c for c in df.columns if c not in[ts_col, "Media_Italia_kW_kWp"]
  ]
  for col in prov_cols:
    df[col] = (
        pd.to-numeric(df[col], errors="coerce")
        .fillna(0.0)
        .clip(lower=0.0)
        .round(decimali)
    )

    df["Media_Italia:kW_kWp"] = df[prov_cols].mean(axis=1).round(decimali)
    df = df[[ts_col] + prov_cols + ["Media_Italia_kW_kWp"]] 

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False, encoding="utf-8", lineterminator="\n")
    return output_path


 def main() -> None:
   df_raw = carica_pvgis_2023()
   out_file = elabora_e_salva_raw(df_raw, output_path=FILE_PV_OUT,decimali=3)
   print(
       f"salvato in {out_file}" | Righe: {len(df_raw)}| Colonne: {df_raw.shape[1]}"
  )

 if __name__== "__main__":
   main()

