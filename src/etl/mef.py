"""
mef.py

Cosa fa: legge i redditi IRPEF dei comuni italiani pubblicati dal MEF,
li somma per provincia, calcola il reddito medio per contribuente e
salva una tabella con una riga per provincia.

File di partenza:
    data/raw/mef/Redditi_e_principali_variabili_IRPEF_su_base_comunale_CSV_2023.csv
        MEF, Dipartimento delle Finanze: redditi e principali variabili
        IRPEF su base comunale, anno di imposta 2023 (dichiarazioni 2024).
        https://www1.finanze.gov.it/finanze/pagina_dichiarazioni/public/dichiarazioni.php
        Scaricato a mano il 01/12/2026.
    data/raw/istat/Elenco_Province_Uts.xlsx
        ISTAT, codici delle province/unità territoriali sovracomunali,
        usato per collegare la sigla della provincia al codice cod_prov.
        https://www.istat.it/classificazione/codici-dei-comuni-delle-province-e-delle-regioni/
        Scaricato a mano il 30/11/2026.

File prodotto:    data/interim/mef.parquet
Colonne prodotte: cod_prov, contribuenti_n, reddito_totale_eur, reddito_medio_eur

Note:
    - reddito_medio_eur = somma dei redditi complessivi dei comuni della
      provincia / somma dei contribuenti (non la media delle medie comunali).
    - Esclusa la riga "Mancante/errata" del MEF (5.722 contribuenti senza
      comune di residenza, circa lo 0,01% del totale).
    - La sigla "NA" (Napoli) viene letta come testo, non come valore mancante.

Autore: Michael
"""

import pandas as pd
from pathlib import Path

# Costanti

FILE_MEF = Path("data/raw/mef/Redditi_e_principali_variabili_IRPEF_su_base_comunale_CSV_2023.csv")
FILE_CODICI = Path("data/raw/istat/Elenco_Province_Uts.xlsx")
FILE_PRODOTTO = Path("data/interim/mef.parquet")

"""Legge il CSV dei redditi comunali del MEF."""
def leggi():
    mef = pd.read_csv(FILE_MEF, sep=";", keep_default_na=False, na_values=[""])  
    return mef

"""Somma i redditi per provincia, calcola il medio e aggiunge cod_prov."""
def pulisci(mef):
    mef.columns = mef.columns.str.strip()
    redditi = mef[["Sigla Provincia", "Reddito complessivo - Frequenza", "Reddito complessivo - Ammontare in euro"]]
    maschera = redditi["Sigla Provincia"] != "0"
    redditi = redditi[maschera]
    redditi_prov = redditi.groupby("Sigla Provincia")[["Reddito complessivo - Frequenza", "Reddito complessivo - Ammontare in euro"]].sum()
    redditi_prov = redditi_prov.reset_index()
    redditi_prov["reddito_medio_eur"] = redditi_prov["Reddito complessivo - Ammontare in euro"] / redditi_prov["Reddito complessivo - Frequenza"]
    codici = pd.read_excel(FILE_CODICI, 
        usecols=["Codice Provincia/Uts", "Sigla automobilistica"], 
        dtype=str, 
        keep_default_na=False, 
        na_values=[""])
    redditi_prov = redditi_prov.merge(codici,
        left_on="Sigla Provincia", 
        right_on="Sigla automobilistica",
        how="left")
    redditi_prov = redditi_prov.rename(columns={
        "Codice Provincia/Uts": "cod_prov",
        "Reddito complessivo - Frequenza": "contribuenti_n",
        "Reddito complessivo - Ammontare in euro": "reddito_totale_eur",})
    redditi_prov["cod_prov"] = redditi_prov["cod_prov"].astype(int)
    redditi_prov = redditi_prov[["cod_prov", "contribuenti_n", "reddito_totale_eur", "reddito_medio_eur"]]
    return redditi_prov


def controlla(df):
    """Si ferma con un messaggio se qualcosa non va."""
    assert len(df) == 107, f"Attese 107 province, trovate {len(df)}"
    assert df["cod_prov"].is_unique, "Ci sono province ripetute"
    assert not df.isna().any().any(), "Ci sono valori mancanti (provincia senza codice?)"
    assert df["reddito_medio_eur"].between(10_000, 40_000).all(), "Reddito medio fuori dall'intervallo 10.000-40.000 euro"



def main():
    df = leggi()
    df = pulisci(df)
    controlla(df)
    FILE_PRODOTTO.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(FILE_PRODOTTO, index=False)
    print(f"Salvato {FILE_PRODOTTO}: {len(df)} righe")


if __name__ == "__main__":
    main()