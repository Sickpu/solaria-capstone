"""
prezzi.py

Cosa fa: scarica da ENTSO-E i prezzi del giorno prima (day-ahead) delle
7 zone di mercato italiane, un mese alla volta, li porta a valori orari
in UTC e salva una tabella con una riga per ora e per zona.

Fonte:            ENTSO-E Transparency Platform, libreria entsoe-py.
                  Chiave di accesso nel file .env (ENTSOE_API_KEY).
File grezzi:      data/raw/prezzi/<ZONA>_<AAAA-MM>.parquet (uno per zona e mese)
File prodotto:    data/interim/serie/prezzi_orari.parquet
Colonne prodotte: data_ora_utc, zona, prezzo_eur_mwh
Note:             dal 1/10/2025 ENTSO-E pubblica i prezzi ogni 15 minuti:
                  vengono riportati a orari con la media dei quattro quarti.
Autore: Michael
"""

import os
import time
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from entsoe import EntsoePandasClient

# Costanti
ZONE = {
    "IT_NORD": "NORD",
    "IT_CNOR": "CNOR",
    "IT_CSUD": "CSUD",
    "IT_SUD": "SUD",
    "IT_CALA": "CALA",
    "IT_SICI": "SICI",
    "IT_SARD": "SARD",
}
INIZIO = pd.Timestamp("2021-01-01", tz="Europe/Rome")
FINE = pd.Timestamp("2026-01-01", tz="Europe/Rome")   # escluso
CARTELLA_RAW = Path("data/raw/prezzi")
FILE_PRODOTTO = Path("data/interim/serie/prezzi_orari.parquet")
PAUSA_SECONDI = 1


def crea_client():
    """Legge la chiave da .env e crea il client ENTSO-E."""
    load_dotenv()
    chiave = os.getenv("ENTSOE_API_KEY")
    if chiave is None:
        raise RuntimeError("Manca ENTSOE_API_KEY nel file .env")
    return EntsoePandasClient(api_key=chiave, retry_count=3, retry_delay=10)


def leggi():
    """Scarica i prezzi di ogni zona un mese alla volta, oppure li legge dalla
    cache se il mese è già stato scaricato. Restituisce i dati grezzi:
    data (ora italiana), prezzo e zona, alla frequenza originale."""
    CARTELLA_RAW.mkdir(parents=True, exist_ok=True)
    mesi = pd.date_range(INIZIO, FINE, freq="MS")
    client = None          # lo creo solo se serve davvero scaricare qualcosa
    pezzi = []

    for codice_zona, nome_zona in ZONE.items():
        for inizio, fine in zip(mesi[:-1], mesi[1:]):
            file_pezzo = CARTELLA_RAW / f"{nome_zona}_{inizio.strftime('%Y-%m')}.parquet"

            if file_pezzo.exists():
                prezzi = pd.read_parquet(file_pezzo)["prezzo"]
            else:
                if client is None:
                    client = crea_client()
                prezzi = client.query_day_ahead_prices(codice_zona, start=inizio, end=fine)
                prezzi.to_frame("prezzo").to_parquet(file_pezzo)
                time.sleep(PAUSA_SECONDI)
                print(f"  scaricato {file_pezzo.name}")

            # tolgo la riga in più che cade sull'inizio del mese dopo
            prezzi = prezzi[prezzi.index < fine]

            pezzo = prezzi.rename("prezzo").rename_axis("data_ora").reset_index()
            pezzo["zona"] = nome_zona
            pezzi.append(pezzo)

        print(f"{nome_zona}: {len(mesi) - 1} mesi pronti")

    return pd.concat(pezzi, ignore_index=True)


def pulisci(df):
    """Porta le date in UTC, fa la media oraria per ogni zona, mette i nomi
    e l'ordine delle colonne del progetto."""
    df["data_ora_utc"] = pd.to_datetime(df["data_ora"], utc=True)

    orari = (
        df.set_index("data_ora_utc")
          .groupby("zona")["prezzo"]
          .resample("h")
          .mean()
          .reset_index()
    )

    orari = orari.rename(columns={"prezzo": "prezzo_eur_mwh"})
    orari = orari[["data_ora_utc", "zona", "prezzo_eur_mwh"]]
    return orari.sort_values(["zona", "data_ora_utc"], ignore_index=True)


def controlla(df):
    """Si ferma con un messaggio se qualcosa non va."""
    ore_attese = len(pd.date_range(INIZIO, FINE, freq="h", inclusive="left"))
    conteggi = df["zona"].value_counts()

    assert set(df["zona"]) == set(ZONE.values()), "Manca qualche zona"
    assert str(df["data_ora_utc"].dt.tz) == "UTC", "Le date non sono in UTC"
    assert not df.duplicated(["data_ora_utc", "zona"]).any(), "Ci sono ore ripetute"
    assert df["prezzo_eur_mwh"].notna().all(), "Ci sono ore senza prezzo"
    assert (conteggi == ore_attese).all(), f"Attese {ore_attese} ore per zona, trovate: {conteggi.to_dict()}"
    # limiti di prezzo del mercato europeo del giorno prima: -500 e 4000 €/MWh
    assert df["prezzo_eur_mwh"].between(-500, 4000).all(), "Prezzi fuori dai limiti del mercato"


def main():
    df = leggi()
    df = pulisci(df)
    controlla(df)
    FILE_PRODOTTO.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(FILE_PRODOTTO, index=False)
    print(f"Salvato {FILE_PRODOTTO}: {len(df)} righe")


if __name__ == "__main__":
    main()