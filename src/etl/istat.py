"""
istat.py

Cosa fa: legge i due file ISTAT per provincia (popolazione e imprese),
li unisce per codice provincia e salva una tabella con una riga per
provincia (107 righe).

File di partenza: data/raw/istat/popolazione_province_2025.xlsx (foglio "Popolazione_province")
                      popolazione residente al 01/01/2025, IstatData [22_289_DF_DCIS_POPRES1_1]
                      https://esploradati.istat.it (scaricato il 02/12/2026)
                  data/raw/istat/imprese_province_2023.xlsx (foglio "Imprese_province")
                      imprese attive 2023 (ASIA), IstatData [183_277_DF_DICA_ASIAUE1P_4]
                      https://esploradati.istat.it (scaricato il 02/12/2026)
                  data/raw/istat/Elenco_Province_Uts.xlsx
                      ISTAT, elenco province/UTS al 01/01/2025, per passare dal
                      codice provincia storico al codice Uts
                      https://www.istat.it/classificazione/codici-dei-comuni-delle-province-e-delle-regioni/
                  data/interim/province_codici.parquet (per il controllo dei codici)
File prodotto:    data/interim/istat.parquet
Colonne prodotte: cod_prov, popolazione_n, imprese_n
Note:             - cod_prov è il codice Uts come numero intero (es. Torino 201).
                    I due file ISTAT hanno il codice storico a 3 cifre
                    (colonna cod_prov_storico): il passaggio al codice Uts si fa
                    per codice con l'elenco ISTAT, mai per nome.
                  - anni diversi: popolazione al 01/01/2025, imprese 2023
                    (ultimo anno ISTAT disponibile per provincia).
                  - imprese_n conta 1 impresa = 1 unità giuridica attiva: il totale
                    Italia (4.715.753) è diverso da quello della Tavola 9 (4.616.886).
Autore: Luca
"""

from pathlib import Path

import pandas as pd

# Dove sono i file. I percorsi partono dalla cartella principale del progetto.
FILE_POPOLAZIONE = Path("data/raw/istat/popolazione_province_2025.xlsx")
FILE_IMPRESE = Path("data/raw/istat/imprese_province_2023.xlsx")
FILE_CODICI = Path("data/raw/istat/Elenco_Province_Uts.xlsx")
FILE_PROVINCE = Path("data/interim/province_codici.parquet")
FILE_PRODOTTO = Path("data/interim/istat.parquet")

TOTALE_ITALIA_POPOLAZIONE = 58_943_464  # ISTAT, 01/01/2025
TOTALE_ITALIA_IMPRESE = 4_715_753       # ISTAT ASIA, 2023


def leggi():
    """Apre i file originali e li restituisce come tabelle."""
    pop = pd.read_excel(FILE_POPOLAZIONE, sheet_name="Popolazione_province", dtype={"cod_prov_storico": str})
    imp = pd.read_excel(FILE_IMPRESE, sheet_name="Imprese_province", dtype={"cod_prov_storico": str})
    codici = pd.read_excel(
        FILE_CODICI,
        usecols=["Codice Provincia (storico)", "Codice Provincia/Uts"],
        dtype=str,
        keep_default_na=False,
    )
    return pop, imp, codici


def pulisci(pop, imp, codici):
    """Tiene solo codice e valore, passa al codice Uts e unisce le due tabelle per cod_prov."""
    pop = pop[["cod_prov_storico", "popolazione_residente"]].rename(
        columns={"popolazione_residente": "popolazione_n"}
    )
    imp = imp[["cod_prov_storico", "imprese_attive"]].rename(
        columns={"imprese_attive": "imprese_n"}
    )
    for t in (pop, imp):
        t["cod_prov_storico"] = t["cod_prov_storico"].str.strip().str.zfill(3)
    df = pop.merge(imp, on="cod_prov_storico", how="outer", validate="one_to_one")

    codici = codici.rename(columns={
        "Codice Provincia (storico)": "cod_prov_storico",
        "Codice Provincia/Uts": "cod_prov",
    })
    codici["cod_prov_storico"] = codici["cod_prov_storico"].str.strip().str.zfill(3)
    df = df.merge(codici, on="cod_prov_storico", how="left", validate="one_to_one")
    assert df["cod_prov"].notna().all(), "Province senza codice Uts"

    df["cod_prov"] = df["cod_prov"].astype(int)
    df["popolazione_n"] = df["popolazione_n"].astype("int64")
    df["imprese_n"] = df["imprese_n"].astype("int64")
    df = df[["cod_prov", "popolazione_n", "imprese_n"]].sort_values("cod_prov").reset_index(drop=True)
    return df


def controlla(df):
    """Si ferma con un messaggio se qualcosa non va."""
    assert len(df) == 107, f"Attese 107 province, trovate {len(df)}"
    assert df.notna().all().all(), "Ci sono valori mancanti"
    assert df["cod_prov"].is_unique, "Codici provincia duplicati"
    assert pd.api.types.is_integer_dtype(df["cod_prov"]), "cod_prov non è un intero"
    assert (df["popolazione_n"] > 0).all() and (df["imprese_n"] > 0).all(), "Valori nulli o negativi"
    assert df["popolazione_n"].sum() == TOTALE_ITALIA_POPOLAZIONE, "Somma popolazione diversa dal totale Italia"
    assert df["imprese_n"].sum() == TOTALE_ITALIA_IMPRESE, "Somma imprese diversa dal totale Italia"
    province = set(pd.read_parquet(FILE_PROVINCE)["cod_prov"])
    assert set(df["cod_prov"]) == province, "cod_prov non corrispondono a province_codici.parquet"


def main():
    pop, imp, codici = leggi()
    df = pulisci(pop, imp, codici)
    controlla(df)
    FILE_PRODOTTO.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(FILE_PRODOTTO, index=False)
    print(f"Salvato {FILE_PRODOTTO}: {len(df)} righe")


if __name__ == "__main__":
    main()
