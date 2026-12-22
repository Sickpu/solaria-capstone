"""
zone_prezzi.py

Cosa fa: assegna a ogni provincia la sua zona di mercato elettrico e calcola
il prezzo medio dell'energia (mercato del giorno prima) per provincia.

File di partenza:
    data/interim/province_codici.parquet      (prodotto da province_codici.py)
    data/interim/serie/prezzi_orari.parquet   (prodotto da prezzi.py)
File prodotto:    data/interim/prezzi.parquet
Colonne prodotte: cod_prov, zona, prezzo_medio_eur_mwh, prezzo_medio_2021_2025_eur_mwh

Note:
    - Zone di mercato secondo la configurazione in vigore dal 2021 (GME):
      NORD = Valle d'Aosta, Piemonte, Liguria, Lombardia, Trentino-Alto Adige,
      Veneto, Friuli-Venezia Giulia, Emilia-Romagna; CNOR = Toscana, Marche;
      CSUD = Lazio, Umbria, Abruzzo, Campania; SUD = Molise, Puglia, Basilicata;
      CALA = Calabria; SICI = Sicilia; SARD = Sardegna.
    - prezzo_medio_eur_mwh = media oraria dell'anno 2025 (anno più recente).
    - prezzo_medio_2021_2025_eur_mwh = media su tutto il periodo (include la crisi 2022).
Autore: Michael
"""

from pathlib import Path
import pandas as pd

FILE_PROVINCE = Path("data/interim/province_codici.parquet")
FILE_PREZZI = Path("data/interim/serie/prezzi_orari.parquet")
FILE_PRODOTTO = Path("data/interim/prezzi.parquet")

ANNO_RIFERIMENTO = 2025

REGIONE_ZONA = {
    "Valle d'Aosta": "NORD",
    "Piemonte": "NORD",
    "Liguria": "NORD",
    "Lombardia": "NORD",
    "Trentino-Alto Adige": "NORD",
    "Veneto": "NORD",
    "Friuli-Venezia Giulia": "NORD",
    "Emilia-Romagna": "NORD",
    "Toscana": "CNOR",
    "Marche": "CNOR",
    "Lazio": "CSUD",
    "Umbria": "CSUD",
    "Abruzzo": "CSUD",
    "Campania": "CSUD",
    "Molise": "SUD",
    "Puglia": "SUD",
    "Basilicata": "SUD",
    "Calabria": "CALA",
    "Sicilia": "SICI",
    "Sardegna": "SARD",
}


def leggi():
    """Legge le province e i prezzi orari."""
    province = pd.read_parquet(FILE_PROVINCE)
    prezzi = pd.read_parquet(FILE_PREZZI)
    return province, prezzi


def pulisci(province, prezzi):
    """Assegna la zona a ogni provincia e aggiunge i prezzi medi della sua zona."""
    df = province[["cod_prov", "regione"]].copy()
    df["zona"] = df["regione"].map(REGIONE_ZONA)

    anno = prezzi["data_ora_utc"].dt.tz_convert("Europe/Rome").dt.year
    medio_anno = (prezzi[anno == ANNO_RIFERIMENTO]
                  .groupby("zona")["prezzo_eur_mwh"].mean()
                  .rename("prezzo_medio_eur_mwh"))
    medio_periodo = (prezzi.groupby("zona")["prezzo_eur_mwh"].mean()
                     .rename("prezzo_medio_2021_2025_eur_mwh"))

    df = df.merge(medio_anno, left_on="zona", right_index=True, how="left")
    df = df.merge(medio_periodo, left_on="zona", right_index=True, how="left")
    df = df[["cod_prov", "zona", "prezzo_medio_eur_mwh", "prezzo_medio_2021_2025_eur_mwh"]]
    return df.sort_values("cod_prov", ignore_index=True)


def controlla(df):
    """Si ferma con un messaggio se qualcosa non va."""
    assert len(df) == 107, f"Attese 107 province, trovate {len(df)}"
    assert df["cod_prov"].is_unique, "Ci sono province ripetute"
    assert df["zona"].notna().all(), "Province senza zona: controlla i nomi delle regioni"
    assert df["zona"].nunique() == 7, "Non ci sono tutte e 7 le zone"
    assert df.notna().all().all(), "Ci sono prezzi mancanti"
    assert df["prezzo_medio_eur_mwh"].between(30, 300).all(), "Prezzo medio poco plausibile"


def main():
    province, prezzi = leggi()
    df = pulisci(province, prezzi)
    controlla(df)
    FILE_PRODOTTO.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(FILE_PRODOTTO, index=False)
    print(f"Salvato {FILE_PRODOTTO}: {len(df)} righe")


if __name__ == "__main__":
    main()