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

