"""
consumi_tipo.py

Cosa fa: costruisce i consumi elettrici ora per ora, per un anno, di tre
clienti tipo di una comunità energetica (condominio, PMI, municipio),
partendo dai profili standard di carico BDEW e dai consumi annui ipotizzati.
Serve al simulatore pannelli + batteria (fase 2 e fase 8).

File di partenza:
    data/raw/bdew/Repräsentative Profile VDEW.xls
        BDEW, profili standard di carico elettrico VDEW (1999), fogli H0 e G1.
        https://www.bdew.de/energie/standardlastprofile-strom/
        Scaricato a mano il 03/12/2026.
        Ogni foglio ha 96 quarti d'ora (l'orario indica la FINE del quarto
        d'ora: 00:15 ... 00:00) per 3 stagioni (Winter, Sommer,
        Übergangszeit) e 3 tipi di giorno (Samstag, Sonntag, Werktag).

File prodotto:    data/interim/serie/consumi_tipo.parquet
Colonne prodotte: data_ora_utc, cliente, consumo_kwh

Ipotesi (da scrivere nel data dictionary):
    - anno di riferimento 2023 (non bisestile, 8.760 ore)
    - condominio: 16 famiglie x 2.700 kWh (famiglia tipo ARERA) con profilo H0,
      più 4.320 kWh di parti comuni distribuiti uguali su tutte le ore
    - PMI: laboratorio/ufficio aperto nei feriali, 50.000 kWh, profilo G1
    - municipio: 500 m2 x ~110 kWh/m2 (benchmark ENEA uffici), 55.000 kWh,
      profilo G1
    - stagioni BDEW: inverno 1/11-20/3, estate 15/5-14/9, resto transizione
    - tipi di giorno BDEW con i festivi italiani: domeniche e festivi =
      Sonntag, sabati e 24/31 dicembre = Samstag, resto = Werktag
    - semplificazione: non si applica la "dinamizzazione" giornaliera del
      profilo H0, perché ogni profilo viene riscalato sul consumo annuo.

Autore: Michael
"""

from pathlib import Path

import holidays
import pandas as pd

# Dove sono i file. I percorsi partono dalla cartella principale del progetto.
FILE_BDEW = Path("data/raw/bdew/Repräsentative Profile VDEW.xls")
FILE_PRODOTTO = Path("data/interim/serie/consumi_tipo.parquet")

ANNO = 2023

# cliente: (foglio BDEW, consumo annuo in kWh)
CLIENTI = {
    "condominio": ("H0", 16 * 2_700),
    "pmi": ("G1", 50_000),
    "municipio": ("G1", 55_000),
}
# consumo delle parti comuni del condominio, aggiunto costante su ogni ora
PARTI_COMUNI_CONDOMINIO_KWH = 4_320


def profilo_orario(nome_foglio):
    """Legge un foglio BDEW e restituisce il profilo a ore:
    stagione, tipo_giorno, ora (0-23), potenza_w (media dei 4 quarti d'ora)."""
    df = pd.read_excel(FILE_BDEW, sheet_name=nome_foglio, header=[1, 2])
    df = df[df.iloc[:, 0].notna()]
    df = df.set_index(df.columns[0])
    lunga = df.stack([0, 1]).reset_index()
    lunga.columns = ["orario", "stagione", "tipo_giorno", "potenza_w"]
    lunga["potenza_w"] = pd.to_numeric(lunga["potenza_w"])
    lunga["stagione"] = lunga["stagione"].str.strip()
    lunga["tipo_giorno"] = lunga["tipo_giorno"].str.strip()

    # l'orario indica la fine del quarto d'ora: 00:00 è l'ultimo del giorno
    minuti = lunga["orario"].apply(lambda t: t.hour * 60 + t.minute).replace(0, 1440)
    lunga["ora"] = (minuti - 15) // 60
    return lunga.groupby(["stagione", "tipo_giorno", "ora"])["potenza_w"].mean().reset_index()


def stagione(d):
    """Stagioni BDEW: inverno 1/11-20/3, estate 15/5-14/9, il resto transizione."""
    if (d.month, d.day) >= (11, 1) or (d.month, d.day) <= (3, 20):
        return "Winter"
    if (5, 15) <= (d.month, d.day) <= (9, 14):
        return "Sommer"
    return "Übergangszeit"


def tipo_giorno(d, festivi):
    """Regole BDEW con i festivi italiani."""
    if d in festivi or d.weekday() == 6:
        return "Sonntag"
    if d.weekday() == 5 or (d.month, d.day) in [(12, 24), (12, 31)]:
        return "Samstag"
    return "Werktag"


def calendario():
    """Tutte le ore dell'anno in ora italiana, con ora del giorno, stagione e tipo di giorno."""
    cal = pd.DataFrame({
        "data_ora": pd.date_range(f"{ANNO}-01-01", f"{ANNO + 1}-01-01", freq="h",
                                  tz="Europe/Rome", inclusive="left")
    })
    cal["ora"] = cal["data_ora"].dt.hour
    data = cal["data_ora"].dt.date
    festivi = holidays.country_holidays("IT", years=ANNO)
    cal["stagione"] = data.apply(stagione)
    cal["tipo_giorno"] = data.apply(lambda d: tipo_giorno(d, festivi))
    return cal


def leggi():
    """Legge i profili BDEW che servono (un foglio per profilo)."""
    fogli = {foglio for foglio, _ in CLIENTI.values()}
    return {foglio: profilo_orario(foglio) for foglio in fogli}


def pulisci(profili):
    """Abbina ogni ora dell'anno al profilo e la riscala sul consumo annuo di ciascun cliente."""
    cal = calendario()
    pezzi = []
    for cliente, (foglio, consumo_annuo) in CLIENTI.items():
        t = cal.merge(profili[foglio], on=["stagione", "tipo_giorno", "ora"], how="left")
        assert t["potenza_w"].notna().all(), f"{cliente}: ore senza valore del profilo"
        # ogni ora prende la sua quota del profilo, moltiplicata per il consumo annuo
        t["consumo_kwh"] = t["potenza_w"] / t["potenza_w"].sum() * consumo_annuo
        if cliente == "condominio":
            t["consumo_kwh"] += PARTI_COMUNI_CONDOMINIO_KWH / len(cal)
        t["cliente"] = cliente
        pezzi.append(t)

    df = pd.concat(pezzi, ignore_index=True)
    df["data_ora_utc"] = df["data_ora"].dt.tz_convert("UTC")
    df = df[["data_ora_utc", "cliente", "consumo_kwh"]]
    return df.sort_values(["cliente", "data_ora_utc"], ignore_index=True)


def controlla(df):
    """Si ferma con un messaggio se qualcosa non va."""
    ore_anno = len(pd.date_range(f"{ANNO}-01-01", f"{ANNO + 1}-01-01", freq="h",
                                 tz="UTC", inclusive="left"))
    assert set(df["cliente"]) == set(CLIENTI), "Manca qualche cliente"
    assert (df["cliente"].value_counts() == ore_anno).all(), f"Attese {ore_anno} ore per cliente"
    assert not df.duplicated(["data_ora_utc", "cliente"]).any(), "Ci sono ore ripetute"
    assert df["consumo_kwh"].notna().all(), "Ci sono consumi mancanti"
    assert (df["consumo_kwh"] > 0).all(), "Ci sono consumi nulli o negativi"
    assert str(df["data_ora_utc"].dt.tz) == "UTC", "Le date non sono in UTC"

    totali = df.groupby("cliente")["consumo_kwh"].sum()
    for cliente, (_, consumo_annuo) in CLIENTI.items():
        atteso = consumo_annuo + (PARTI_COMUNI_CONDOMINIO_KWH if cliente == "condominio" else 0)
        assert abs(totali[cliente] - atteso) < 1, f"{cliente}: totale {totali[cliente]:.0f} invece di {atteso}"


def main():
    profili = leggi()
    df = pulisci(profili)
    controlla(df)
    FILE_PRODOTTO.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(FILE_PRODOTTO, index=False)
    print(f"Salvato {FILE_PRODOTTO}: {len(df)} righe")


if __name__ == "__main__":
    main()
