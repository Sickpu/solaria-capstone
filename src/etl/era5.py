"""
era5.py

Cosa fa: scarica da Copernicus (Climate Data Store) i dati meteo ERA5 ora per ora
su tutta l'Italia, un anno per richiesta: irraggiamento solare al suolo e temperatura
a 2 metri. Ogni anno diventa un file NetCDF in data/raw/era5/.
Le richieste partono una alla volta: Copernicus rifiuta più richieste in coda
contemporanee sullo stesso dataset. Un anno per richiesta riduce le attese in coda
(5 richieste invece di 60).
Se il programma si interrompe, quando riparte salta gli anni già scaricati.

Fonte: Copernicus Climate Change Service, "ERA5 hourly data on single levels
       from 1940 to present" (reanalysis-era5-single-levels)
       https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels
Accesso: libreria cdsapi; il token sta nel file .cdsapirc nella cartella utente
         (mai nel progetto). Serve aver accettato la licenza del dataset sul sito.

File prodotti:  data/raw/era5/era5_AAAA.nc (uno per anno, NON vanno su GitHub).
                Copernicus lo manda come zip con due NetCDF dentro (sole e temperatura),
                che il programma estrae in data/raw/era5/era5_AAAA/
Variabili:      ssrd = surface_solar_radiation_downwards (J/m², accumulata nell'ora)
                t2m  = 2m_temperature (kelvin)
Area:           riquadro che contiene tutta l'Italia, griglia 0,25° (circa 25 km)
Orari:          UTC

Note:
    - Conversioni (da fare nel programma che porta i dati sulle province):
      irraggiamento Wh/m² = ssrd / 3600; temperatura °C = t2m - 273,15.
    - Ogni richiesta può restare in coda sul sito anche 4-5 ore prima di partire:
      si può lasciare andare e rilanciare quando si vuole.
Autore: Michael
"""

import time
import zipfile
from pathlib import Path

import cdsapi

# Costanti
DATASET = "reanalysis-era5-single-levels"
ANNI = range(2021, 2026)                    # 2021-2025, come i prezzi
VARIABILI = ["surface_solar_radiation_downwards", "2m_temperature"]
AREA_ITALIA = [47.1, 6.6, 36.6, 18.6]       # nord, ovest, sud, est
CARTELLA = Path("data/raw/era5")
TENTATIVI = 3
PAUSA_SECONDI = 60


def richiesta_anno(anno):
    """Prepara la richiesta per un anno intero, tutte le ore."""
    return {
        "product_type": ["reanalysis"],
        "variable": VARIABILI,
        "year": [str(anno)],
        "month": [f"{m:02d}" for m in range(1, 13)],
        "day": [f"{g:02d}" for g in range(1, 32)],   # i giorni che non esistono vengono ignorati
        "time": [f"{h:02d}:00" for h in range(24)],
        "area": AREA_ITALIA,
        "data_format": "netcdf",
        "download_format": "unarchived",
    }


def estrai(file_anno, anno):
    """Copernicus manda uno zip con due NetCDF: li estrae in data/raw/era5/era5_AAAA/."""
    if zipfile.is_zipfile(file_anno):
        with zipfile.ZipFile(file_anno) as z:
            z.extractall(CARTELLA / f"era5_{anno}")


def scarica_anno(anno):
    """Scarica un anno, se non c'è già. Riprova qualche volta se fallisce."""
    file_anno = CARTELLA / f"era5_{anno}.nc"
    if file_anno.exists() and file_anno.stat().st_size > 0:
        if not (CARTELLA / f"era5_{anno}").exists():
            estrai(file_anno, anno)           # scaricato ma non ancora estratto
        print(f"[GIÀ FATTO] {file_anno.name}")
        return

    client = cdsapi.Client()
    file_temp = file_anno.with_suffix(".part")
    for tentativo in range(1, TENTATIVI + 1):
        try:
            print(f"[SCARICO] {anno} (tentativo {tentativo})")
            client.retrieve(DATASET, richiesta_anno(anno), str(file_temp))
            file_temp.rename(file_anno)       # il nome definitivo solo a download finito
            estrai(file_anno, anno)
            print(f"[OK] {file_anno.name}")
            return
        except Exception as errore:
            print(f"[ERRORE] {anno}: {errore}")
            if tentativo < TENTATIVI:
                time.sleep(PAUSA_SECONDI)

    print(f"[FALLITO] {anno}: rilancia il programma più tardi")


def main():
    CARTELLA.mkdir(parents=True, exist_ok=True)
    for anno in ANNI:                         # uno alla volta: regola di Copernicus
        scarica_anno(anno)
    print(f"\nFatto: {len(list(CARTELLA.glob('era5_????.nc')))} anni su {len(ANNI)} in {CARTELLA}")


if __name__ == "__main__":
    main()