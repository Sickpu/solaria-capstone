"""
gse.py

Cofa fa: legge il file PDF della distribuzione degli impinati fotovoltaici nelle province scaricato dal sito gse, lo pulisce e salva una tabella con una riga per provincia.
File di partenza:data/raw/gse/fotovoltaico_prov_2025.pdf
(scaricato a mano il 20/12/2026)
FILE_PRODOTTO = Path("data/interim/gse.parquet")
colonne prodotte: cod-prov, fv_impianti_n, fv_potenza_kw)
Autore: Martina
"""

import re
import sys
from pathlib import Path
import pdfplumber
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parent))
import province_codici

FILE_PARTENZA = Path("data/raw/gse/fotovoltaico_prov_2025.pdf")
FILE_CORRISPONDENZE = Path("data/reference/corrispondenze_province.csv")
FILE_CODICI = Path("data/interim/province_codici.parquet")
FILE_PRODOTTO = Path("data/interim/gse.parquet")

CORREZIONI_GSE = {
    "calabria crotone": "crotone",
    "reggio di calabria": "reggio calabria",
    "campania caserta": "caserta",
    "forli - cesena": "forlì-cesena",
    "lazio rieti": "rieti",
    "monza e brianza": "monza e della brianza",
    "marche fermo": "fermo",
    "sardegna oristano": "oristano",
    "sicilia messina": "messina",
    "trentino alto bolzano": "bolzano",
    "adige trento": "trento",
    "valle d'aosta aosta": "valle d'aosta",
    "veneto treviso": "treviso",
}

def to_float(val: str) -> float:
    if not val:
        return 0.0
   
    pulito = val.replace(" ", "").replace(".", "").replace(",", ".")
    return float(pulito)

def estrai_colonne_pagina(pagina) -> dict[str, float]:
    testo = pagina.extract_text() or ""
    risultati = {}


    pattern = re.compile(r"([A-Za-zÀ-ÿ'’\-\s/]+?)\s+(\d[\d\.\s]*\d|\d)(?=\s+\d)")

    for linea in testo.split("\n"):
        for match in pattern.finditer(linea):
            nome = match.group(1).strip()
            if len(nome) < 3 or nome.lower() in {"italia", "totale", "nord", "centro", "sud", "isole"}:
                continue
            risultati[nome] = to_float(match.group(2))

    return risultati

def leggi() -> pd.DataFrame:
    with pdfplumber.open(FILE_PARTENZA) as pdf:
        # Pagina 15 (indice 14) = impianti; Pagina 27 (indice 26) = potenza
        impianti_map = estrai_colonne_pagina(pdf.pages[14])
        potenza_map = estrai_colonne_pagina(pdf.pages[26])

    righe = []
    for prov, n_imp in impianti_map.items():
        pot_mw = potenza_map.get(prov, 0.0)
        righe.append({
            "Provincia": prov,
            "fv_impianti_n": int(n_imp),
            "fv_potenza_kw": round(pot_mw * 1000.0, 2),
        })

    return pd.DataFrame(righe)

def pulisci(df: pd.DataFrame) -> pd.DataFrame:
    chiave_prov = df["Provincia"].astype(str).str.strip().str.lower()
    chiave_prov = chiave_prov.replace(CORREZIONI_GSE)

    if FILE_CORRISPONDENZE.exists():
        corr = pd.read_csv(FILE_CORRISPONDENZE)
        mappa_nomi = dict(
            zip(
                corr["nome_grezzo"].astype(str).str.strip().str.lower(),
                corr["nome_ufficiale"].astype(str).str.strip().str.lower(),
            )
        )
        chiave_prov = chiave_prov.replace(mappa_nomi)

    df["_chiave_prov"] = chiave_prov

    if FILE_CODICI.exists():
        df_codici = pd.read_parquet(FILE_CODICI, columns=["cod_prov", "nome_provincia"])
    else:
        df_codici = province_codici.pulisci(province_codici.leggi())

    df_codici["_chiave_prov"] = df_codici["nome_provincia"].astype(str).str.strip().str.lower()

    df = df.merge(
        df_codici[["_chiave_prov", "cod_prov"]].drop_duplicates(),
        on="_chiave_prov",
        how="inner",
    ).drop(columns=["_chiave_prov"])

    mancanti = set(df_codici["cod_prov"]) - set(df["cod_prov"])
    if mancanti:
        nomi_mancanti = df_codici[df_codici["cod_prov"].isin(mancanti)]["nome_provincia"].tolist()
        print(f"Attenzione, mancano {len(mancanti)} province: {nomi_mancanti}")

    return (
        df[["cod_prov", "fv_impianti_n", "fv_potenza_kw"]]
        .drop_duplicates(subset=["cod_prov"], keep="first")
        .sort_values("cod_prov")
        .reset_index(drop=True)
    )

if __name__ == "__main__":
    df = leggi()
    df = pulisci(df)
    FILE_PRODOTTO.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(FILE_PRODOTTO, index=False)
    print(f"Salvato {FILE_PRODOTTO}: {len(df)} righe")