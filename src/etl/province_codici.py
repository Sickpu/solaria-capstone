"""
province_codici.py

Cosa fa: legge l'elenco ufficiale ISTAT delle province/UTS e salva la tabella
dei codici delle province, con una riga per provincia (107 righe).
Va lanciato per primo: la usano tutti gli altri programmi.

File di partenza: data/raw/istat/Elenco_Province_Uts.xlsx
    ISTAT, elenco delle province/unità territoriali sovracomunali al 01/01/2025
    https://www.istat.it/classificazione/codici-dei-comuni-delle-province-e-delle-regioni/
    (scaricato a mano il 30/11/2026)
File prodotto:    data/interim/province_codici.parquet
Colonne prodotte: cod_prov, sigla, nome_provincia, regione
Note:             - cod_prov è il codice Uts (colonna "Codice Provincia/Uts")
                    come numero intero, lo stesso usato da MEF e Terna
                    (es. Torino 201, Milano 215, Cagliari 292, Sud Sardegna 111).
                  - i nomi bilingue tengono solo la parte italiana
                    (es. "Bolzano/Bozen" -> "Bolzano").
                  - il file va letto senza trasformare "NA" in valore mancante,
                    altrimenti si perde la sigla di Napoli.
Autore: Luca
"""

from pathlib import Path

import pandas as pd

# Dove sono i file. I percorsi partono dalla cartella principale del progetto.
FILE_PARTENZA = Path("data/raw/istat/Elenco_Province_Uts.xlsx")
FILE_PRODOTTO = Path("data/interim/province_codici.parquet")

COLONNE = {
    "Codice Provincia/Uts": "cod_prov",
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
    df["cod_prov"] = df["cod_prov"].astype(int)
    df = df.sort_values("cod_prov").reset_index(drop=True)
    return df


def controlla(df):
    """Si ferma con un messaggio se qualcosa non va."""
    assert len(df) == 107, f"Attese 107 province, trovate {len(df)}"
    assert (df[["sigla", "nome_provincia", "regione"]] != "").all().all(), "Ci sono celle vuote"
    assert df["cod_prov"].is_unique, "Codici provincia duplicati"
    assert pd.api.types.is_integer_dtype(df["cod_prov"]), "cod_prov non è un intero"
    assert df["sigla"].is_unique, "Sigle duplicate"
    assert df["sigla"].str.fullmatch(r"[A-Z]{2}").all(), "Sigla non valida"
    assert df["regione"].nunique() == 20, "Attese 20 regioni"
    # Controllo a campione sui codici Uts indicati nel progetto
    attesi = {"TO": 201, "MI": 215, "CA": 292, "SU": 111}
    trovati = df.set_index("sigla")["cod_prov"]
    for sigla, codice in attesi.items():
        assert trovati[sigla] == codice, f"{sigla}: atteso {codice}, trovato {trovati[sigla]}"


def main():
    df = leggi()
    df = pulisci(df)
    controlla(df)
    FILE_PRODOTTO.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(FILE_PRODOTTO, index=False)
    print(f"Salvato {FILE_PRODOTTO}: {len(df)} righe")


if __name__ == "__main__":
    main()
