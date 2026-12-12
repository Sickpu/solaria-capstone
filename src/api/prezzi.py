import os
import time
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from entsoe import EntsoePandasClient

# Zone elettriche italiane
ZONE = {
    "IT_NORD": "NORD",
    "IT_CNOR": "CNOR",
    "IT_CSUD": "CSUD",
    "IT_SUD": "SUD",
    "IT_CALA": "CALA",
    "IT_SICI": "SICI",
    "IT_SARD": "SARD",
}

# Periodo dei dati: dal 2021 al 2025
INIZIO = pd.Timestamp("2021-01-01", tz="Europe/Rome")
FINE = pd.Timestamp("2026-01-01", tz="Europe/Rome")

# Cartelle e file
CARTELLA_RAW = Path("data/raw/prezzi")
CARTELLA_CACHE = Path("data/cache/prezzi")
FILE_PRODOTTO = Path("data/interim/serie/prezzi_orari.parquet")

# Pausa tra le richieste
PAUSA_SECONDI = 1



def crea_client():
    """Crea il collegamento alla piattaforma ENTSO-E."""

    load_dotenv()

    chiave = os.getenv("ENTSOE_API_KEY")

    if not chiave:
        raise RuntimeError(
            "Chiave ENTSO-E non trovata nel file .env"
        )

    return EntsoePandasClient(
        api_key=chiave,
        retry_count=3,
        retry_delay=10
    )

def leggi():
    """Legge e riunisce i file mensili dei prezzi già disponibili."""

    pezzi = []

    for file in sorted(CARTELLA_RAW.glob("*.parquet")):

        nome_zona, periodo = file.stem.split("_")
        anno, mese = periodo.split("-")

        df = pd.read_parquet(file)

        inizio = pd.Timestamp(
            f"{anno}-{mese}-01",
            tz="Europe/Rome"
        )

        fine = inizio + pd.DateOffset(months=1)

        prezzi = df["prezzo"].copy()

        prezzi.index = pd.to_datetime(
            prezzi.index,
            utc=True
        )

        inizio_utc = inizio.tz_convert("UTC")
        fine_utc = fine.tz_convert("UTC")

        prezzi = prezzi[
            (prezzi.index >= inizio_utc)
            & (prezzi.index < fine_utc)
        ]

        pezzo = prezzi.rename_axis(
            "data_ora_utc"
        ).reset_index(name="prezzo_eur_mwh")

        pezzo["zona"] = nome_zona

        pezzi.append(pezzo)

    if not pezzi:
        raise RuntimeError("Nessun file dei prezzi trovato.")

    return pd.concat(pezzi, ignore_index=True)

def pulisci(df):
    """Sistema i prezzi in una tabella oraria uniforme."""

    df = df.copy()

    df["data_ora_utc"] = pd.to_datetime(
        df["data_ora_utc"],
        utc=True
    )

    df = df.set_index("data_ora_utc")

    pezzi = []

    for zona, gruppo in df.groupby("zona"):

        serie = gruppo["prezzo_eur_mwh"].resample("h").mean()

        pezzo = serie.rename(
            "prezzo_eur_mwh"
        ).reset_index()

        pezzo["zona"] = zona

        pezzi.append(pezzo)

    return pd.concat(pezzi, ignore_index=True)

def controlla(df):
    """Verifica la qualità dei dati dei prezzi."""

    zone_attese = set(ZONE.values())
    zone_trovate = set(df["zona"].unique())

    if zone_trovate != zone_attese:
        raise ValueError("Mancano una o più zone elettriche.")

    if df["data_ora_utc"].duplicated().any():
        # Il controllo corretto considera insieme ora e zona.
        if df.duplicated(subset=["data_ora_utc", "zona"]).any():
            raise ValueError("Sono presenti orari duplicati.")

    if df["prezzo_eur_mwh"].isna().any():
        raise ValueError("Sono presenti prezzi mancanti.")
def main():
    """Prepara e salva il file unico dei prezzi."""

    df = leggi()

    df = pulisci(df)

    df = df.sort_values(
        ["zona", "data_ora_utc"]
    ).reset_index(drop=True)

    controlla(df)

    FILE_PRODOTTO.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    df.to_parquet(
        FILE_PRODOTTO,
        index=False
    )

    print("File salvato:", FILE_PRODOTTO)
    print("Righe totali:", len(df))


if __name__ == "__main__":
    main()
    