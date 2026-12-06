from pathlib import Path
import pandas as pd

FILE_PARTENZA = Path("data/raw/terna/consumo_provinciale_2025.xlsx")
FILE_PRODOTTO = Path("data/interim/terna_parquet")

CODICI_ISTAT_PROVINCE = {
    "torino": 1, "vercelli": 2, "novara": 3, "cuneo": 4,
    "asti": 5, "alessandria": 6, "aosta": 7, "valle d'aosta": 7,
    "imperia": 8, "savona": 9, "genova": 10, "la spezia": 11,
    "varese": 12, "como": 13, "sondrio": 14, "milano": 15,
    "bergamo": 16, "brescia": 17, "pavia": 18, "cremona": 19,
    "mantova": 20, "bolzano": 21, "bolzano/bozen": 21, "trento": 22,
    "verona": 23, "vicenza": 24, "belluno": 25, "treviso": 26,
    "venezia": 27, "padova": 28, "rovigo": 29, "udine": 30,
    "gorizia": 31, "trieste": 32, "piacenza": 33, "parma": 34,
    "reggio nell'emilia": 35, "reggio emilia": 35, "modena": 36,
    "bologna": 37, "ferrara": 38, "ravenna": 39,
    "forlì-cesena": 40, "forli-cesena": 40, "pesaro e urbino": 41,
    "ancona": 42, "macerata": 43, "ascoli piceno": 44,
    "massa-carrara": 45, "massa carrara": 45, "lucca": 46,
    "pistoia": 47, "firenze": 48, "livorno": 49, "pisa": 50,
    "arezzo": 51, "siena": 52, "grosseto": 53, "perugia": 54,
    "terni": 55, "viterbo": 56, "rieti": 57, "roma": 58,
    "latina": 59, "frosinone": 60, "caserta": 61, "benevento": 62,
    "napoli": 63, "avellino": 64, "salerno": 65, "l'aquila": 66,
    "teramo": 67, "pescara": 68, "chieti": 69, "campobasso": 70,
    "foggia": 71, "bari": 72, "taranto": 73, "brindisi": 74,
    "lecce": 75, "potenza": 76, "matera": 77, "cosenza": 78,
    "catanzaro": 79, "reggio di calabria": 80, "reggio calabria": 80,
    "trapani": 81, "palermo": 82, "messina": 83, "agrigento": 84,
    "caltanissetta": 85, "enna": 86, "catania": 87, "ragusa": 88,
    "siracusa": 89, "sassari": 90, "nuoro": 91, "cagliari": 92,
    "pordenone": 93, "isernia": 94, "oristano": 95, "biella": 96,
    "lecco": 97, "lodi": 98, "rimini": 99, "prato": 100,
    "crotone": 101, "vibo valentia": 102, "verbano-cusio-ossola": 103,
    "verbano cusio ossola": 103, "monza e della brianza": 108,
    "monza e brianza": 108, "fermo": 109, "barletta-andria-trani": 110,
    "sud sardegna": 111,
}

def leggi():
    return pd.read_excel(FILE_PARTENZA, header=2)

def pulisci(df):
    df = df.dropna(subset=["Provincia", "Settore"]).copy()
    df["Provincia"] = df["Provincia"].astype(str).str.strip()
    df["Settore"] = df["Settore"].astype(str).str.strip().str.lower()
    
    df["Sum of Consumi (GWh)"] = pd.to_numeric(
        df["Sum of Consumi (GWh)"], errors="coerce"
    )

    chiave_prov = df["Provincia"].str.lower()
    df["cod_prov"] = chiave_prov.map(CODICI_ISTAT_PROVINCE)
    
    df = df.dropna(subset=["cod_prov"]).copy()
    df["cod_prov"] = df["cod_prov"].astype(int)
    return df


def trasforma(df):
    tabella = df.pivot_table(
        index="cod_prov",
        columns="Settore",
        values="Sum of Consumi (GWh)",
        aggfunc="sum",
        dropna=False,
    ).reset_index()

    tutti_i_settori = [c for c in tabella.columns if c != "cod_prov"]

    risultato = pd.DataFrame()
    risultato["cod_prov"] = tabella["cod_prov"].astype(int)
    
    risultato["consumi_totali_mwh"] = tabella[tutti_i_settori].sum(axis=1, min_count=1) * 1000
    risultato["consumi_domestici_mwh"] = tabella.get("domestico", pd.Series(dtype=float)) * 1000
    risultato["consumi_industria_mwh"] = tabella.get("industria", pd.Series(dtype=float)) * 1000
    risultato["consumi_agricoltura_mwh"] = tabella.get("agricoltura", pd.Series(dtype=float)) * 1000

    return risultato


def controlla(df):
    print("\n--- Esecuzione Controlli ---")
    
    if pd.api.types.is_integer_dtype(df["cod_prov"]):
        print("'cod_prov' è in formato numerico (intero).")
    else:
        print("Errore: 'cod_prov' non è numerico.")
        
    nulli = df.isnull().sum()
    negativi = (df.select_dtypes(include='number') < 0).sum().sum()
    
    print("Conteggio valori nulli (celle vuote) per colonna:")
    for col, count in nulli.items():
        print(f"   - {col}: {count}")
        
    print(f"Valori negativi trovati: {negativi}")
    print("---------------------------\n")


def main():
    df = leggi()
    df = pulisci(df)
    df = trasforma(df)

    controlla(df)

    print("Tabella finale creata:")
    print(df.head(10))

    FILE_PRODOTTO.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(FILE_PRODOTTO, index=False)
    print(f"Salvato {FILE_PRODOTTO}: {len(df)} righe")

if __name__ == "__main__":
    main()