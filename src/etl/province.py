"""
province.py

Cosa fa: legge l'elenco ufficiale ISTAT delle province/UTS e salva una
tabella anagrafica pulita con una riga per provincia (107 righe).

File di partenza: data/raw/Elenco Province_Uts Data Indagine 01-01-2025 Stampa 30112026185637.xlsx
    (elenco ISTAT province/UTS al 01/01/2025)
File prodotto:    data/interim/province_codici.parquet
Colonne prodotte: cod_prov, sigla, nome_provincia, regione
Note:             - cod_prov è il codice provincia storico a 3 cifre, come testo
                    (es. "001" per Torino), lo stesso usato nei codici comune.
                  - i nomi bilingue tengono solo la parte italiana
                    (es. "Bolzano/Bozen" -> "Bolzano").
                  - il file va letto senza trasformare "NA" in valore mancante,
                    altrimenti si perde la sigla di Napoli.
Autore: Luca
"""

from pathlib import Path

import pandas as pd

# Dove sono i file. I percorsi partono dalla cartella principale del progetto.
FILE_PARTENZA = Path(
    "data/raw/Elenco Province_Uts Data Indagine 01-01-2025 Stampa 30112026185637.xlsx"
)
FILE_PRODOTTO = Path("data/interim/province_codici.parquet")

COLONNE = {
    "Codice Provincia (storico)": "cod_prov",
    "Sigla automobilistica": "sigla",
    "Provincia/Uts": "nome_provincia",
    "Regione": "regione",
}


def leggi():
    """Apre il file originale e lo restituisce come tabella (tutto come testo)."""
    df = pd.read_excel(FILE_PARTENZA, dtype=str, keep_default_na=False)
    return df


def pulisci(df):
    """Tiene solo le 4 colonne utili, le rinomina e pulisce i nomi."""
    df = df[list(COLONNE)].rename(columns=COLONNE)
    for col in df.columns:
        df[col] = df[col].str.strip()
    # Nomi bilingue: tengo solo la parte italiana prima della "/"
    for col in ["nome_provincia", "regione"]:
        df[col] = df[col].str.split("/").str[0].str.strip()
    df["cod_prov"] = df["cod_prov"].str.zfill(3)
    df = df.sort_values("cod_prov").reset_index(drop=True)
    return df


def controlla(df):
    """Si ferma con un messaggio se qualcosa non va."""
    assert len(df) == 107, f"Attese 107 province, trovate {len(df)}"
    assert (df != "").all().all(), "Ci sono celle vuote"
    assert df["cod_prov"].is_unique, "Codici provincia duplicati"
    assert df["sigla"].is_unique, "Sigle duplicate"
    assert df["cod_prov"].str.fullmatch(r"\d{3}").all(), "cod_prov non a 3 cifre"
    assert df["sigla"].str.fullmatch(r"[A-Z]{2}").all(), "Sigla non valida"
    assert df["regione"].nunique() == 20, "Attese 20 regioni"


def main():
    df = leggi()
    df = pulisci(df)
    controlla(df)
    FILE_PRODOTTO.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(FILE_PRODOTTO, index=False)
    print(f"Salvato {FILE_PRODOTTO}: {len(df)} righe")


if __name__ == "__main__":
    main()
