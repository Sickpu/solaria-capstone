"""
era5.py

Cosa fa: scarica da Copernicus (Climate Data Store) i dati meteo ERA5 ora per ora
su tutta l'Italia, un mese alla volta: irraggiamento solare al suolo e temperatura
a 2 metri. Ogni mese diventa un file NetCDF in data/raw/era5/.
Se il programma si interrompe, quando riparte salta i mesi già scaricati.

Fonte: Copernicus Climate Change Service, "ERA5 hourly data on single levels
       from 1940 to present" (reanalysis-era5-single-levels)
       https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels
Accesso: libreria cdsapi; il token sta nel file .cdsapirc nella cartella utente
         (mai nel progetto). Serve aver accettato la licenza del dataset sul sito.

File prodotti:  data/raw/era5/era5_AAAA_MM.nc (uno per mese, NON vanno su GitHub)
Variabili:      ssrd = surface_solar_radiation_downwards (J/m², accumulata nell'ora)
                t2m  = 2m_temperature (kelvin)
Area:           riquadro che contiene tutta l'Italia, griglia 0,25° (circa 25 km)
Orari:          UTC

Note:
    - Conversioni (da fare nel programma che porta i dati sulle province):
      irraggiamento Wh/m² = ssrd / 3600; temperatura °C = t2m - 273,15.
    - Ogni richiesta resta in coda sul sito per qualche minuto: tutto il periodo
      può richiedere ore. Si può lasciare andare e rilanciare quando si vuole.
Autore: Michael
"""

import time
from pathlib import Path

import cdsapi

# Costanti
DATASET = "reanalysis-era5-single-levels"
ANNI = range(2021, 2026)                    # 2021-2025, come i prezzi
MESI = range(1, 13)
VARIABILI = ["surface_solar_radiation_downwards", "2m_temperature"]
AREA_ITALIA = [47.1, 6.6, 36.6, 18.6]       # nord, ovest, sud, est
CARTELLA = Path("data/raw/era5")
TENTATIVI = 3
PAUSA_SECONDI = 60


def richiesta_mese(anno, mese):
    """Prepara la richiesta per un mese intero, tutte le ore."""
    return {
        "product_type": ["reanalysis"],
        "variable": VARIABILI,
        "year": [str(anno)],
        "month": [f"{mese:02d}"],
        "day": [f"{g:02d}" for g in range(1, 32)],   # i giorni che non esistono vengono ignorati
        "time": [f"{h:02d}:00" for h in range(24)],
        "area": AREA_ITALIA,
        "data_format": "netcdf",
        "download_format": "unarchived",
    }


def scarica_mese(client, anno, mese):
    """Scarica un mese, se non c'è già. Riprova qualche volta se fallisce."""
    file_mese = CARTELLA / f"era5_{anno}_{mese:02d}.nc"
    if file_mese.exists() and file_mese.stat().st_size > 0:
        print(f"[GIÀ FATTO] {file_mese.name}")
        return

    file_temp = file_mese.with_suffix(".part")
    for tentativo in range(1, TENTATIVI + 1):
        try:
            print(f"[SCARICO] {anno}-{mese:02d} (tentativo {tentativo})")
            client.retrieve(DATASET, richiesta_mese(anno, mese), str(file_temp))
            file_temp.rename(file_mese)          # il nome definitivo solo a download finito
            print(f"[OK] {file_mese.name}")
            return
        except Exception as errore:
            print(f"[ERRORE] {anno}-{mese:02d}: {errore}")
            if tentativo < TENTATIVI:
                time.sleep(PAUSA_SECONDI)

    raise RuntimeError(f"Download di {anno}-{mese:02d} fallito dopo {TENTATIVI} tentativi")


def main():
    CARTELLA.mkdir(parents=True, exist_ok=True)
    client = cdsapi.Client()
    for anno in ANNI:
        for mese in MESI:
            scarica_mese(client, anno, mese)
    print(f"\nFatto: {len(list(CARTELLA.glob('era5_*.nc')))} mesi in {CARTELLA}")


if __name__ == "__main__":
    main()
