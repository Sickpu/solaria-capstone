"""
comuni.py

Cosa fa: legge il foglio "Comuni" del file dei confini ISTAT e salva una
tabella con una riga per comune e il codice della provincia a cui appartiene.

File di partenza: data/raw/Confini_ISTAT_2025_centroidi.xlsx (foglio "Comuni")
    (confini ISTAT al 01/01/2025, versione generalizzata: 7.896 comuni)
File prodotto:    data/interim/comuni.parquet
Colonne prodotte: cod_comune, cod_provincia
Note:             - cod_comune è il codice ISTAT a 6 cifre come testo
                    (es. "001001" per Agliè): le prime 3 cifre sono la provincia.
                  - cod_provincia è il codice storico a 3 cifre come testo
                    (es. "001"), lo stesso di cod_prov in province_codici.parquet.
Autore: Luca
"""

from pathlib import Path

import pandas as pd

# Dove sono i file. I percorsi partono dalla cartella principale del progetto.
FILE_PARTENZA = Path("data/raw/Confini_ISTAT_2025_centroidi.xlsx")
FOGLIO = "Comuni"
FILE_PRODOTTO = Path("data/interim/comuni.parquet")

COLONNE = {
    "PRO_COM_T": "cod_comune",
    "COD_PROV_T": "cod_provincia",
}


def leggi():
    """Apre il foglio Comuni e lo restituisce come tabella (tutto come testo)."""
    df = pd.read_excel(
        FILE_PARTENZA,
        sheet_name=FOGLIO,
        usecols=list(COLONNE),
        dtype=str,
        keep_default_na=False,
    )
    return df


def pulisci(df):
    """Tiene solo le 2 colonne utili, le rinomina e uniforma i codici."""
    df = df[list(COLONNE)].rename(columns=COLONNE)
    df["cod_comune"] = df["cod_comune"].str.strip().str.zfill(6)
    df["cod_provincia"] = df["cod_provincia"].str.strip().str.zfill(3)
    df = df.sort_values("cod_comune").reset_index(drop=True)
    return df


def controlla(df):
    """Si ferma con un messaggio se qualcosa non va."""
    assert len(df) > 7800, f"Troppi pochi comuni: {len(df)}"
    assert (df != "").all().all(), "Ci sono celle vuote"
    assert df["cod_comune"].is_unique, "Codici comune duplicati"
    assert df["cod_comune"].str.fullmatch(r"\d{6}").all(), "cod_comune non a 6 cifre"
    assert df["cod_provincia"].str.fullmatch(r"\d{3}").all(), "cod_provincia non a 3 cifre"
    assert (df["cod_comune"].str[:3] == df["cod_provincia"]).all(), (
        "Le prime 3 cifre del comune non corrispondono alla provincia"
    )
    assert df["cod_provincia"].nunique() == 107, "Attese 107 province"


def main():
    df = leggi()
    df = pulisci(df)
    controlla(df)
    FILE_PRODOTTO.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(FILE_PRODOTTO, index=False)
    print(f"Salvato {FILE_PRODOTTO}: {len(df)} righe")


if __name__ == "__main__":
    main()
