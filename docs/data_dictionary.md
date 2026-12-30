# Data Dictionary – Solaria

## terna

* *File:* data/interim/terna.parquet
* *Programma:* src/etl/terna.py
* *Contenuto:* consumi elettrici per provincia e per settore

| Colonna | Cosa misura | Unità | Fonte | Anno | Come è calcolata |
| :--- | :--- | :--- | :--- | :--- | :--- |
| cod_prov | Codice ISTAT dell'Unità territoriale sovracomunale (Uts) | numero | ISTAT | 2025 | Già presente come codice ISTAT dell'Uts |
| consumi_totali_mwh | Elettricità totale consumata in un anno | MWh | Terna | 2025 | Somma dei settori × 1.000 (conversione da GWh a MWh) |
| consumi_domestici_mwh | Consumi elettrici del settore domestico | MWh | Terna | 2025 | Dal file Terna (consumo_2025.xlsx), convertito da GWh a MWh |
| consumi_industria_mhw | Consumi elettrici del settore industriale | MWh | Terna | 2025 | Dal file Terna (consumo_2025.xlsx), convertito da GWh a MWh |
|consumi_agricoltura_mhw | Consumi elettrici del settore agricolo | MWh | Terna | 2025 | Dal file Terna (consumo_2025.xlsx), convertito da GWh a MWh |
| consumi_terziario_mhw | Consumi elettrici del settore terziario | MWh | Terna | 2025 | Dal file Terna (consumo_2025.xlsx), convertito da GWh a MWh |

---

## istat

* *File:* data/interim/istat.parquet
* *Programma:* src/etl/istat.py
* *Contenuto:* popolazione e imprese attive per provincia

| Colonna | Cosa misura | Unità | Fonte | Anno | Come è calcolata |
| cod_prov | Codice ISTAT dell'Unità territoriale sovracomunale (Uts) | numero | ISTAT | 2025 | Già presente come codice ISTAT dell'Uts |
| popolazione_n | popolazione residente al 1/1/25 | numero | Istat | 2025 | Dal file (popolazione_provice_2025.xlsx) |
| imprese_n | imprese attive per provicia | numero | Istat | 2023 | Dal file (imprese_province_2023.xlsx) |

---

## gse

* *File:* data/interim/gse.parquet
* *Programma:* src/etl/gse.py
* *Contenuto:* impianti fotovoltaici già installati 

| Colonna | Cosa misura | Unità | Fonte | Anno | Come è calcolata |
| cod_prov | Codice ISTAT dell'Unità territoriale sovracomunale (Uts) | numero | ISTAT | 2025 | Già presente come codice ISTAT dell'Uts |
| fv_impianti_n | numero impianti | numero | GSE | 2025 | Dal file (fotovoltaico_prov_2025.pdf) |
| fv_potenza_kw | misura la potenza degli impianti presenti | kw | GSE | 2025 | Dal file (fotovoltaico_prov_2025.pdf) |