import time
import pandas as pd
import requests

# ==============================================================================
# 1. LOCALITÀ DA SIMULARE (modifica o aggiungi città/coordinate)
# ==============================================================================
LOCALITA = [
    {"nome": "Roma", "lat": 41.9028, "lon": 12.4964},
    {"nome": "Milano", "lat": 45.4642, "lon": 9.1900},
    {"nome": "Napoli", "lat": 40.8518, "lon": 14.2681},
    {"nome": "Torino", "lat": 45.0703, "lon": 7.6869},
    {"nome": "Palermo", "lat": 38.1157, "lon": 13.3615},
]

# ==============================================================================
# 2. PARAMETRI IMPIANTO E RICHIESTA PVGIS
# ==============================================================================
# Endpoint ufficiale PVGIS 5.3 (copertura 2005-2023).
# Se disponi di un endpoint PVGIS 6 / beta valido, puoi aggiornare PVGIS_URL.
PVGIS_URL = "https://re.jrc.ec.europa.eu/api/v5_3/seriescalc"

ANNO_TARGET = 2025
PROVA_ANNO_2025 = True  # Se True prova 2025; se l'API lo rifiuta, riprova senza filtro anno

PARAMS_IMPIANTO = {
    "peakpower": 3.0,  # Potenza nominale impianto in kWp
    "loss": 14.0,  # Perdite di sistema in %
    "angle": 30,  # Inclinazione moduli (tilt) in gradi
    "aspect": 0,  # Orientamento (azimuth): 0 = Sud
    "mountingplace": "free",  # "free" oppure "building"
    "pvcalculation": 1,  # 1 = calcola produzione PV; 0 = solo irraggiamento
    "outputformat": "json",
    "browser": 0,
}

HEADERS = {"User-Agent": "VSCode-PVGIS-2025-Script/1.0"}


def chiama_pvgis(lat: float, lon: float, extra_params: dict) -> pd.DataFrame:
  params = {"lat": lat, "lon": lon, **PARAMS_IMPIANTO, **extra_params}
  resp = requests.get(PVGIS_URL, params=params, headers=HEADERS, timeout=60)
  resp.raise_for_status()
  payload = resp.json()

  hourly = payload.get("outputs", {}).get("hourly", [])
  if not hourly:
    raise ValueError("Nessun dato orario restituito da PVGIS.")

  df = pd.DataFrame(hourly)
  # Formato tipico PVGIS: "YYYYMMDD:HHMM" (ora UTC / solare)
  df["time"] = pd.to_datetime(df["time"], format="%Y%m%d:%H%M")
  return df


def scarica_localita(nome: str, lat: float, lon: float):
  if PROVA_ANNO_2025:
    try:
      df = chiama_pvgis(
          lat, lon, {"startyear": ANNO_TARGET, "endyear": ANNO_TARGET}
      )
      return df, f"Anno {ANNO_TARGET} confermato"
    except requests.HTTPError as exc:
      print(
          f"  [Avviso] Richiesta {ANNO_TARGET} non accettata per {nome}"
          f" ({exc}). Provo serie disponibile più recente..."
      )

  # Fallback: scarica la serie storica predefinita disponibile sull'endpoint
  df = chiama_pvgis(lat, lon, {})
  anno_max = int(df["time"].dt.year.max())
  df_ultimo = df[df["time"].dt.year == anno_max].copy()
  return df_ultimo, f"Fallback su ultimo anno disponibile ({anno_max})"


def main():
  tutte_le_serie = []
  riepilogo = []

  for loc in LOCALITA:
    nome = loc["nome"]
    lat = loc["lat"]
    lon = loc["lon"]
    print(f"Elaborazione {nome} ({lat}, {lon})...")

    try:
      df_loc, stato = scarica_localita(nome, lat, lon)
      df_loc.insert(0, "localita", nome)
      df_loc.insert(1, "lat", lat)
      df_loc.insert(2, "lon", lon)
      df_loc.insert(3, "stato_periodo", stato)

      file_csv = f"pvgis_orario_{nome.lower().replace(' ', '_')}.csv"
      df_loc.to_csv(file_csv, index=False)
      tutte_le_serie.append(df_loc)

      # Calcolo totale produzione annua (in PVGIS "P" è in Watt per ora -> kWh/h)
      prod_kwh = df_loc["P"].sum() / 1000.0 if "P" in df_loc.columns else None
      riepilogo.append({
          "localita": nome,
          "ore_registrate": len(df_loc),
          "stato_periodo": stato,
          "produzione_stimata_kwh": (
              round(prod_kwh, 2) if prod_kwh is not None else None
          ),
      })
      print(f"  OK -> {file_csv} ({len(df_loc)} righe | {stato})")

    except Exception as e:
      print(f"  [Errore] {nome}: {e}")
      riepilogo.append({
          "localita": nome,
          "ore_registrate": 0,
          "stato_periodo": f"Errore: {e}",
          "produzione_stimata_kwh": None,
      })

    time.sleep(1.5)

  if tutte_le_serie:
    df_combinato = pd.concat(tutte_le_serie, ignore_index=True)
    df_combinato.to_csv("pvgis_produzione_oraria_combinata.csv", index=False)
    print(
        "\nFile combinato salvato: pvgis_produzione_oraria_combinata.csv"
    )

  df_riepilogo = pd.DataFrame(riepilogo)
  df_riepilogo.to_csv("pvgis_riepilogo_localita.csv", index=False)
  print("Riepilogo salvato: pvgis_riepilogo_localita.csv")
  print("\n--- RIEPILOGO ---")
  print(df_riepilogo.to_string(index=False))


if __name__ == "__main__":
  main()