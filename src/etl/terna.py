from pathlib import Path
import pandas as pd

FILE_PARTENZA = Path("data/raw/terna/consumo_provinciale_2025.xlsx")
FILE_PRODOTTO = Path("data/interim/terna.provinciale_2025.parquet")

CODICI_ISTAT_PROVINCE = {
    "torino": "001", "vercelli": "002", "novara": "003", "cuneo": "004",
    "asti": "005", "alessandria": "006", "aosta": "007", "valle d'aosta": "007",
    "imperia": "008", "savona": "009", "genova": "010", "la spezia": "011",
    "varese": "012", "como": "013", "sondrio": "014", "milano": "015",
    "bergamo": "016", "brescia": "017", "pavia": "018", "cremona": "019",
    "mantova": "020", "bolzano": "021", "bolzano/bozen": "021", "trento": "022",
    "verona": "023", "vicenza": "024", "belluno": "025", "treviso": "026",
    "venezia": "027", "padova": "028", "rovigo": "029", "udine": "030",
    "gorizia": "031", "trieste": "032", "piacenza": "033", "parma": "034",
    "reggio nell'emilia": "035", "reggio emilia": "035", "modena": "036",
    "bologna": "037", "ferrara": "038", "ravenna": "039",
    "forlì-cesena": "040", "forli-cesena": "040", "pesaro e urbino": "041",
    "ancona": "042", "macerata": "043", "ascoli piceno": "044",
    "massa-carrara": "045", "massa carrara": "045", "lucca": "046",
    "pistoia": "047", "firenze": "048", "livorno": "049", "pisa": "050",
    "arezzo": "051", "siena": "052", "grosseto": "053", "perugia": "054",
    "terni": "055", "viterbo": "056", "rieti": "057", "roma": "058",
    "latina": "059", "frosinone": "060", "caserta": "061", "benevento": "062",
    "napoli": "063", "avellino": "064", "salerno": "065", "l'aquila": "066",
    "teramo": "067", "pescara": "068", "chieti": "069", "campobasso": "070",
    "foggia": "071", "bari": "072", "taranto": "073", "brindisi": "074",
    "lecce": "075", "potenza": "076", "matera": "077", "cosenza": "078",
    "catanzaro": "079", "reggio di calabria": "080", "reggio calabria": "080",
    "trapani": "081", "palermo": "082", "messina": "083", "agrigento": "084",
    "caltanissetta": "085", "enna": "086", "catania": "087", "ragusa": "088",
    "siracusa": "089", "sassari": "090", "nuoro": "091", "cagliari": "092",
    "pordenone": "093", "isernia": "094", "oristano": "095", "biella": "096",
    "lecco": "097", "lodi": "098", "rimini": "099", "prato": "100",
    "crotone": "101", "vibo valentia": "102", "verbano-cusio-ossola": "103",
    "verbano cusio ossola": "103", "monza e della brianza": "108",
    "monza e brianza": "108", "fermo": "109", "barletta-andria-trani": "110",
    "barletta andria trani": "110", "sud sardegna": "111",
}


def leggi():
    return pd.read_excel(FILE_PARTENZA, header=2)


def pulisci(df):
    df = df.dropna(subset=["Provincia", "Settore"]).copy()
    df["Provincia"] = df["Provincia"].astype(str).str.strip()
    df["Settore"] = df["Settore"].astype(str).str.strip().str.lower()
    df["Sum of Consumi (GWh)"] = pd.to_numeric(
        df["Sum of Consumi (GWh)"], errors="coerce"
    ).fillna(0)

    chiave_prov = df["Provincia"].str.lower()
    df["cod_prov"] = chiave_prov.map(CODICI_ISTAT_PROVINCE).fillna(df["Provincia"])
    return df


def trasforma(df):
    tabella = df.pivot_table(
        index="cod_prov",
        columns="Settore",
        values="Sum of Consumi (GWh)",
        aggfunc="sum",
        fill_value=0,
    ).reset_index()

    tutti_i_settori = [c for c in tabella.columns if c != "cod_prov"]

    risultato = pd.DataFrame()
    risultato["cod_prov"] = tabella["cod_prov"]
    risultato["consumi_totali"] = tabella[tutti_i_settori].sum(axis=1)
    risultato["consumi_domestici"] = tabella.get("domestico", 0.0)
    risultato["consumi_industria"] = tabella.get("industria", 0.0)
    risultato["consumi_agricoltura"] = tabella.get("agricoltura", 0.0)

    return risultato


def main():
    df = leggi()
    df = pulisci(df)
    df = trasforma(df)

    print("Tabella finale creata:")
    print(df.head(10))

    FILE_PRODOTTO.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(FILE_PRODOTTO, index=False)
    print(f"Salvato {FILE_PRODOTTO}: {len(df)} righe")

if __name__ == "__main__":
    main()