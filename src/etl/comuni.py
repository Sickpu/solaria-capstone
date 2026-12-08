"""
comuni.py

Cosa fa: legge il foglio "Comuni" del file dei confini ISTAT e salva una
tabella con una riga per comune e il codice Uts della provincia a cui appartiene.

File di partenza: data/raw/istat/Confini_ISTAT_2025_centroidi.xlsx (foglio "Comuni")
                      ISTAT, Confini delle unità amministrative a fini statistici,
                      versione generalizzata al 01/01/2025 (7.896 comuni)
                      https://www.istat.it/storage/cartografia/confini_amministrativi/generalizzati/2025/Limiti01012025_g.zip
                      (scaricato il 03/12/2026; dagli shapefile è stato costruito l'Excel)
                  data/raw/istat/Elenco_Province_Uts.xlsx
                      ISTAT, elenco province/UTS al 01/01/2025, per passare dal
                      codice provincia storico al codice Uts
                      https://www.istat.it/classificazione/codici-dei-comuni-delle-province-e-delle-regioni/
File prodotto:    data/interim/comuni.parquet
Colonne prodotte: cod_comune, cod_provincia
Note:             - cod_comune è il codice ISTAT a 6 cifre come testo (es. "001001").
                  - cod_provincia è il codice Uts come numero intero, lo stesso
                    di cod_prov in province_codici.parquet (es. Torino 201).
                    Il passaggio dal codice storico (prime 3 cifre del comune)
                    al codice Uts si fa per codice con l'elenco ISTAT, mai per nome.
Autore: Luca
"""

from pathlib import Path

import pandas as pd

# Dove sono i file. I percorsi partono dalla cartella principale del progetto.
FILE_CONFINI = Path("data/raw/istat/Confini_ISTAT_2025_centroidi.xlsx")
FOGLIO = "Comuni"
FILE_CODICI = Path("data/raw/istat/Elenco_Province_Uts.xlsx")
FILE_PRODOTTO = Path("data/interim/comuni.parquet")


def leggi():
    """Apre il foglio Comuni e l'elenco province (tutto come testo)."""
    comuni = pd.read_excel(
        FILE_CONFINI,
        sheet_name=FOGLIO,
        usecols=["PRO_COM_T", "COD_PROV_T"],
        dtype=str,
        keep_default_na=False,
    )
    codici = pd.read_excel(
        FILE_CODICI,
        usecols=["Codice Provincia (storico)", "Codice Provincia/Uts"],
        dtype=str,
        keep_default_na=False,
    )
    return comuni, codici


def pulisci(comuni, codici):
    """Tiene codice comune e codice provincia storico, poi lo sostituisce con il codice Uts."""
    comuni = comuni.rename(columns={"PRO_COM_T": "cod_comune", "COD_PROV_T": "cod_prov_storico"})
    comuni["cod_comune"] = comuni["cod_comune"].str.strip().str.zfill(6)
    comuni["cod_prov_storico"] = comuni["cod_prov_storico"].str.strip().str.zfill(3)

    codici = codici.rename(columns={
        "Codice Provincia (storico)": "cod_prov_storico",
        "Codice Provincia/Uts": "cod_provincia",
    })
    codici["cod_prov_storico"] = codici["cod_prov_storico"].str.strip().str.zfill(3)
    codici["cod_provincia"] = codici["cod_provincia"].astype(int)

    df = comuni.merge(codici, on="cod_prov_storico", how="left", validate="many_to_one")
    assert df["cod_provincia"].notna().all(), "Comuni senza codice Uts"
    df["cod_provincia"] = df["cod_provincia"].astype(int)
    df = df[["cod_comune", "cod_provincia"]].sort_values("cod_comune").reset_index(drop=True)
    return df


def controlla(df):
    """Si ferma con un messaggio se qualcosa non va."""
    assert len(df) > 7800, f"Troppi pochi comuni: {len(df)}"
    assert df.notna().all().all() and (df["cod_comune"] != "").all(), "Ci sono celle vuote"
    assert df["cod_comune"].is_unique, "Codici comune duplicati"
    assert df["cod_comune"].str.fullmatch(r"\d{6}").all(), "cod_comune non a 6 cifre"
    assert pd.api.types.is_integer_dtype(df["cod_provincia"]), "cod_provincia non è un intero"
    assert df["cod_provincia"].nunique() == 107, "Attese 107 province"
    # Controllo a campione: Agliè (Torino) e Milano
    trovati = df.set_index("cod_comune")["cod_provincia"]
    assert trovati["001001"] == 201, "Agliè dovrebbe stare in Torino (201)"
    assert trovati["015146"] == 215, "Milano dovrebbe stare in Milano (215)"


def main():
    comuni, codici = leggi()
    df = pulisci(comuni, codici)
    controlla(df)
    FILE_PRODOTTO.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(FILE_PRODOTTO, index=False)
    print(f"Salvato {FILE_PRODOTTO}: {len(df)} righe")


if __name__ == "__main__":
    main()
