"""
istat.py

Cosa fa: legge i due file ISTAT per provincia (popolazione e imprese),
li unisce per codice provincia e salva una tabella con una riga per
provincia (107 righe).

File di partenza: data/raw/popolazione_province_2025.xlsx (foglio "Popolazione_province")
                      popolazione residente al 01/01/2025, IstatData [22_289_DF_DCIS_POPRES1_1]
                  data/raw/imprese_province_2023.xlsx (foglio "Imprese_province")
                      imprese attive 2023 (ASIA), IstatData [183_277_DF_DICA_ASIAUE1P_4]
                  data/interim/province_codici.parquet (per il controllo dei codici)
File prodotto:    data/interim/istat.parquet
Colonne prodotte: cod_prov, popolazione_n, imprese_n
Note:             - l'unione è fatta per codice (cod_prov a 3 cifre come testo),
                    mai per nome.
                  - anni diversi: popolazione al 01/01/2025, imprese 2023
                    (ultimo anno ISTAT disponibile per provincia).
                  - imprese_n conta 1 impresa = 1 unità giuridica attiva: il totale
                    Italia (4.715.753) è diverso da quello della Tavola 9 (4.616.886).
Autore: Luca
"""

from pathlib import Path

import pandas as pd

# Dove sono i file. I percorsi partono dalla cartella principale del progetto.
FILE_POPOLAZIONE = Path("data/raw/popolazione_province_2025.xlsx")
FILE_IMPRESE = Path("data/raw/imprese_province_2023.xlsx")
FILE_PROVINCE = Path("data/interim/province_codici.parquet")
FILE_PRODOTTO = Path("data/interim/istat.parquet")

TOTALE_ITALIA_POPOLAZIONE = 58_943_464  # ISTAT, 01/01/2025
TOTALE_ITALIA_IMPRESE = 4_715_753       # ISTAT ASIA, 2023


def leggi():
    """Apre i due file originali e li restituisce come tabelle."""
    pop = pd.read_excel(
        FILE_POPOLAZIONE,
        sheet_name="Popolazione_province",
        dtype={"cod_prov": str, "codice_territorio_istat": str},
    )
    imp = pd.read_excel(
        FILE_IMPRESE,
        sheet_name="Imprese_province",
        dtype={"cod_prov": str, "codice_territorio_istat": str},
    )
    return pop, imp


def pulisci(pop, imp):
    """Tiene solo codice e valore, rinomina e unisce le due tabelle per cod_prov."""
    pop = pop[["cod_prov", "popolazione_residente"]].rename(
        columns={"popolazione_residente": "popolazione_n"}
    )
    imp = imp[["cod_prov", "imprese_attive"]].rename(
        columns={"imprese_attive": "imprese_n"}
    )
    for t in (pop, imp):
        t["cod_prov"] = t["cod_prov"].str.strip().str.zfill(3)
    df = pop.merge(imp, on="cod_prov", how="outer", validate="one_to_one")
    df["popolazione_n"] = df["popolazione_n"].astype("int64")
    df["imprese_n"] = df["imprese_n"].astype("int64")
    df = df.sort_values("cod_prov").reset_index(drop=True)
    return df


def controlla(df):
    """Si ferma con un messaggio se qualcosa non va."""
    assert len(df) == 107, f"Attese 107 province, trovate {len(df)}"
    assert df.notna().all().all(), "Ci sono valori mancanti"
    assert df["cod_prov"].is_unique, "Codici provincia duplicati"
    assert df["cod_prov"].str.fullmatch(r"\d{3}").all(), "cod_prov non a 3 cifre"
    assert (df["popolazione_n"] > 0).all() and (df["imprese_n"] > 0).all(), "Valori non positivi"
    assert df["popolazione_n"].sum() == TOTALE_ITALIA_POPOLAZIONE, "Somma popolazione diversa dal totale Italia"
    assert df["imprese_n"].sum() == TOTALE_ITALIA_IMPRESE, "Somma imprese diversa dal totale Italia"
    province = set(pd.read_parquet(FILE_PROVINCE)["cod_prov"])
    assert set(df["cod_prov"]) == province, "cod_prov non corrispondono a province_codici.parquet"


def main():
    pop, imp = leggi()
    df = pulisci(pop, imp)
    controlla(df)
    FILE_PRODOTTO.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(FILE_PRODOTTO, index=False)
    print(f"Salvato {FILE_PRODOTTO}: {len(df)} righe")


if __name__ == "__main__":
    main()
