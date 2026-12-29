"""
gse.py

Cosa fa: legge il file PDF della distribuzione degli impianti fotovoltaici nelle province scaricato dal sito gse, lo pulisce e salva una tabella con una riga per provincia.
File di partenza:data/raw/gse/fotovoltaico_prov_2025.pdf
(scaricato a mano il 20/12/2026)
FILE_PRODOTTO = Path("data/interim/gse.parquet")
colonne prodotte: cod_prov, fv_impianti_n, fv_potenza_kw)
Autore: Martina
"""

import sys
from pathlib import Path
import pdfplumber
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parent))
import province_codici

FILE_PARTENZA = Path("data/raw/gse/fotovoltaico_prov_2025.pdf")
FILE_CORRISPONDENZE = Path("src/etl/corrispondenze_nomi.csv")
FILE_CODICI = Path("data/interim/province_codici.parquet")
FILE_PRODOTTO = Path("data/interim/gse.parquet")


def to_float(val: str) -> float:
    pulito = val.replace(" ", "").replace(".", "").replace(",", ".")
    return float(pulito)


def estrai_meta_pagina(subpagina, is_destra: bool) -> list[dict]:
    words = subpagina.extract_words(keep_blank_chars=False)
    if not words:
        return []

    offset = 240.0 if is_destra else 0.0
    soglia_reg_prov = 95.0 + offset
    soglia_prov_num = 165.0 + offset
    soglia_num_pot = 205.0 + offset
    soglia_pot_perc = 240.0 + offset

    parole_ordinate = sorted(words, key=lambda w: (round(w["top"] / 3), w["x0"]))
    righe_parole = []
    riga_corrente = []
    top_corrente = None

    for w in parole_ordinate:
        if top_corrente is None or abs(w["top"] - top_corrente) <= 3:
            riga_corrente.append(w)
            if top_corrente is None:
                top_corrente = w["top"]
        else:
            righe_parole.append(riga_corrente)
            riga_corrente = [w]
            top_corrente = w["top"]
    if riga_corrente:
        righe_parole.append(riga_corrente)

    risultati = []
    parole_escluse = {
        "provincia",
        "regione",
        "valori",
        "assoluti",
        "italia",
        "totale",
        "nord",
        "centro",
        "sud",
        "isole",
    }

    for riga in righe_parole:
        prov_tokens = []
        num_tokens = []
        pot_tokens = []

        for w in riga:
            xc = (w["x0"] + w["x1"]) / 2
            if xc < soglia_reg_prov or xc >= soglia_pot_perc:
                continue
            elif xc < soglia_prov_num:
                prov_tokens.append(w["text"])
            elif xc < soglia_num_pot:
                num_tokens.append(w["text"])
            else:
                pot_tokens.append(w["text"])

        nome_prov = " ".join(prov_tokens).strip()
        num_str = "".join(num_tokens).strip()
        pot_str = "".join(pot_tokens).strip()

        if not nome_prov or nome_prov.lower() in parole_escluse:
            continue
        if not num_str or not pot_str or not num_str[0].isdigit() or not pot_str[0].isdigit():
            continue

        risultati.append({
            "Provincia": nome_prov,
            "fv_impianti_n": int(to_float(num_str)),
            "fv_potenza_kw": round(to_float(pot_str) * 1000.0, 2),
        })

    return risultati


def leggi() -> pd.DataFrame:
    with pdfplumber.open(FILE_PARTENZA) as pdf:
        pagina = pdf.pages[14]

        sx = pagina.crop((0, 0, 290, pagina.height))
        dx = pagina.crop((290, 0, pagina.width, pagina.height))

        righe = estrai_meta_pagina(sx, is_destra=False) + estrai_meta_pagina(dx, is_destra=True)

    return pd.DataFrame(righe)


def pulisci(df: pd.DataFrame) -> pd.DataFrame:
    chiave_prov = (
        df["Provincia"]
        .astype(str)
        .str.strip()
        .str.lower()
        .str.replace(r"\s*-\s*", "-", regex=True)
        .str.replace("’", "'", regex=False)
    )

    if FILE_CORRISPONDENZE.exists():
        corr = pd.read_csv(FILE_CORRISPONDENZE)
        mappa_nomi = dict(
            zip(
                corr.iloc[:, 0].astype(str).str.strip().str.lower(),
                corr.iloc[:, 1].astype(str).str.strip().str.lower(),
            )
        )
        chiave_prov = chiave_prov.replace(mappa_nomi)

    varianti_gse = {
        "forli-cesena": "forlì-cesena",
        "monza e brianza": "monza e della brianza",
    }
    chiave_prov = chiave_prov.replace(varianti_gse)

    df["_chiave_prov"] = chiave_prov

    if FILE_CODICI.exists():
        df_codici = pd.read_parquet(FILE_CODICI, columns=["cod_prov", "nome_provincia"])
    else:
        df_codici = province_codici.pulisci(province_codici.leggi())

    df_codici["_chiave_prov"] = (
        df_codici["nome_provincia"]
        .astype(str)
        .str.strip()
        .str.lower()
        .str.replace("’", "'", regex=False)
    )

    df_unito = df_codici[["_chiave_prov", "cod_prov", "nome_provincia"]].drop_duplicates().merge(
        df[["_chiave_prov", "fv_impianti_n", "fv_potenza_kw"]],
        on="_chiave_prov",
        how="left",
    )

    mancanti = df_unito[df_unito["fv_impianti_n"].isna()]["nome_provincia"].tolist()
    assert not mancanti, f"Province non trovate nel PDF ({len(mancanti)}): {mancanti}"

    return (
        df_unito[["cod_prov", "fv_impianti_n", "fv_potenza_kw"]]
        .astype({"fv_impianti_n": "int64"})
        .sort_values("cod_prov")
        .reset_index(drop=True)
    )


def controlla(df: pd.DataFrame) -> None:
    assert len(df) == 107, f"Attese 107 province, trovate {len(df)}"
    assert df["cod_prov"].is_unique, "Ci sono cod_prov duplicati"
    assert not df.isna().any().any(), "Sono presenti valori mancanti (NaN)"

    tot_impianti = int(df["fv_impianti_n"].sum())
    assert tot_impianti == 2_090_496, f"Totale impianti atteso 2.090.496, ottenuto {tot_impianti}"

    tot_potenza_mw = df["fv_potenza_kw"].sum() / 1000.0
    assert abs(tot_potenza_mw - 43_687) < 5, f"Totale potenza atteso ~43.687 MW, ottenuto {tot_potenza_mw:.2f} MW"


if __name__ == "__main__":
    df = leggi()
    df = pulisci(df)
    controlla(df)
    FILE_PRODOTTO.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(FILE_PRODOTTO, index=False)
    print(
        f"Salvato {FILE_PRODOTTO}: {len(df)} righe | "
        f"Impianti: {df['fv_impianti_n'].sum()} | "
        f"MW: {df['fv_potenza_kw'].sum() / 1000:.2f}"
    )