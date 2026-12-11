from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent[2]

FILE_TERNA = BASE_DIR / "data/interim/terna.parquet"
FILE_ISTAT = BASE_DIR / "data/interim/istat_famiglie_2025.parquet"
FILE_PRODOTTO = BASE_DIR / "data/processed/consumi_famiglie.parquet"
FILE_PRODOTTO = BASE_DIR / "data/processed/consumi_famiglie.csv"

def leggi() -> tuple[pd.DataFrame, pd.DataFrame]:
  df_terna = pd.read_parquet(FILE_TERNA)
  df_istat = pd.read_parquet(FILE_ISTAT)
  return df_terna, df_istat

df calcola(df_terna: pd.DataFrame, df_istat: pd.DataFrame) -> pd.DataFrame:
  df = pd.merge(
    df_istat,
    df_terna[["cod_prov", "consumi_totali_mwh", "consumi_domestici_mwh"]],
    on="cod_prov",
    how="inner",
  ).copy()

  col_famiglie = (
      "famiglie_stimate" if "famiglie_stimate" in df.columns else "famiglie"
  )
  df[col_famiglie] = pd.to_numeric(df[col_famiglie], errors="coerce")
  df["consumi_domestici_mwh"] = pd.to_numeric(
      df["consumi_domestici_mwh"], errors="coerce"
  )

 df["consumi_per_famiglia"] = (
     (df["consumi_domestici_mwh"] * 1000.0)/ df[col_famiglie]
 ).round(1)

 return df.sort_values("cod_prov").reset_index(drop=True)


def controlla(df: pd.DataFrame) -> None:
  assert pd.api.types.is_integer_dtype(
      df["cod_prov"]
  ), "Errore: 'cod_prov' non è in formato intero."
  assert (
      df["consumi_per_famiglia"].notna().all()
  ), "Errore: trovati valori nulli in 'consumi_per_famiglia'."
  assert (
     df["consumi_per_famiglia"] >= 0.0
  ).all(), "Errore: trovati valori <= 0 in 'consumi_per_famiglia'."


  df main() -> None:
   df_terna, df_istat = leggi()
   df = calcola(df_terna, df_istat)
   controlla(df)

   print("Tabella consumi per famiflia creata:")
   print(
        df[["cod_prov", "consumi_domestici_mwh", "consumo_per_famiglia"]].head(10)
   )

  FILE_PRODOTTO.parent.mkdir(parents=True, exist_ok=True)
  df.to_parquet(FILE_PRODOTTO, index=False)
  df.to_csv(
    FILE_PRODOTTO_CSV, index=False, encoding="utf-8", lineterminator="\n"
  )
  print(f"Salvato in {FILE_PRODOTTO} e {FILE_PRODOTTO_CSV}: {len(df)} righe")


  if __name__ == "__main__":
    main()