"""
terna.py
Cosa fa: Estrae i dati di consumo elettrico provinciale da un file Excel fornito da Terna, li pulisce,
e salva una tabella con una riga per provincia (107)

FILE_PARTENZA = Path("data/raw/terna/consumo_2025.xlsx")
(scaricato a mano dal sito terna il giorno 06/12/2026)
FILE_PRODOTTO = Path("data/interim/terna.parquet")
Colonne prodotte: cod_prov,consumi_totali_mwh, consumi_domestici_mwh, consumi_industria_mwh, consumi_agricoltura_mwh
consumi_terziario_mwh
Autore: Martina
"""

import pandas as pd
from pathlib import Path

FILE_PARTENZA = Path("data/raw/terna/consumo_2025.xlsx")
FILE_CODICI = Path("data/interim/province_codici.parquet")
FILE_CORRISPONDENZE = Path("src/etl/corrispondenze_nomi.csv")
FILE_PRODOTTO = Path("data/interim/terna.parquet")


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

    df_codici = pd.read_parquet(FILE_CODICI, columns=["cod_prov", "nome_provincia"]).copy()
    df_codici["_chiave_prov"] = (
        df_codici["nome_provincia"].astype(str).str.strip().str.lower()
    )

    df = df.merge(
        df_codici[["_chiave_prov", "cod_prov"]].drop_duplicates(),
        on="_chiave_prov",
        how="left",
    ).drop(columns=["_chiave_prov"])

    mancanti = df.loc[df["cod_prov"].isna(), "Provincia"].unique().tolist()
    assert df["cod_prov"].notna().all(), (
        f"Province senza corrispondenza (aggiungile a {FILE_CORRISPONDENZE}): {mancanti}"
    )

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
    risultato["consumi_terziario_mwh"] = tabella.get("servizi", pd.Series(dtype=float)) * 1000

    return risultato


def controlla(df):
    assert len(df) == 107, f"Attese 107 province, trovate {len(df)}"
    assert df["cod_prov"].is_unique, "Ci sono province ripetute"
    assert pd.api.types.is_integer_dtype(df["cod_prov"]), (
        "Errore: 'cod_prov' non è in formato numerico (intero)."
    )

    nulli = df.isnull().sum()
    colonne_con_nulli = nulli[nulli > 0].to_dict()
    assert not colonne_con_nulli, (
        f"Errore: trovati valori nulli nelle seguenti colonne: {colonne_con_nulli}"
    )

    negativi = (df.select_dtypes(include="number") < 0).sum().sum()
    assert negativi == 0, (
        f"Errore: trovati {negativi} valori negativi nella tabella."
    )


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

if __name__== "__main__":
    main()
