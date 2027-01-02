## prezzi_orari

- File: `data/interim/serie/prezzi_orari.parquet`
- Programma: `src/etl/prezzi.py`
- Contenuto: prezzo dell'energia elettrica sul mercato del giorno prima, ora per ora, per le 7 zone di mercato italiane, dal 1/1/2021 al 31/12/2025 (ora italiana). Una riga per ora e per zona: 306.768 righe.

| Colonna | Cosa misura | Unità | Fonte | Anno | Come è calcolata |
|---|---|---|---|---|---|
| data_ora_utc | Inizio dell'ora di riferimento | data e ora UTC | ENTSO-E Transparency Platform | 2021-2025 | Orari di ENTSO-E convertiti in UTC. Dal 1/10/2025 ENTSO-E pubblica prezzi ogni 15 minuti: si fa la media dei quattro quarti d'ora |
| zona | Zona di mercato elettrico | testo (NORD, CNOR, CSUD, SUD, CALA, SICI, SARD) | ENTSO-E | 2021-2025 | Codici ENTSO-E accorciati (IT_NORD → NORD, IT_CNOR → CNOR, ...) |
| prezzo_eur_mwh | Prezzo dell'energia in quell'ora e in quella zona | €/MWh | ENTSO-E | 2021-2025 | Valore scaricato, senza modifiche (media oraria dal 1/10/2025) |

## prezzi

- File: `data/interim/prezzi.parquet`
- Programma: `src/etl/zone_prezzi.py`
- Contenuto: zona di mercato di ogni provincia e prezzo medio dell'energia di quella zona. Una riga per provincia: 107 righe.

| Colonna | Cosa misura | Unità | Fonte | Anno | Come è calcolata |
|---|---|---|---|---|---|
| cod_prov | Codice della provincia | numero intero | ISTAT | 2025 | Codice ISTAT dell'Unità territoriale sovracomunale (Uts), da `province_codici.parquet` |
| zona | Zona di mercato a cui appartiene la provincia | testo | GME | dal 2021 | Assegnata in base alla regione, secondo la configurazione delle zone in vigore dal 2021 (es. l'Umbria è in CSUD) |
| prezzo_medio_eur_mwh | Prezzo medio dell'energia nella zona della provincia | €/MWh | ENTSO-E | 2025 | Media di tutte le ore del 2025 (anno in ora italiana) della zona, da `prezzi_orari.parquet` |
| prezzo_medio_2021_2025_eur_mwh | Prezzo medio dell'energia nella zona, su tutto il periodo | €/MWh | ENTSO-E | 2021-2025 | Media di tutte le ore dal 2021 al 2025 della zona. Più alto del 2025 perché include la crisi del gas del 2022 |

Nota: tutte le province della stessa zona hanno lo stesso prezzo. Nel 2025 le zone vanno da circa 112 €/MWh (SARD) a circa 117 €/MWh (CNOR).

## mef

- File: `data/interim/mef.parquet`
- Programma: `src/etl/mef.py`
- Contenuto: redditi delle persone fisiche (IRPEF) dichiarati nei comuni, sommati per provincia. Una riga per provincia: 107 righe.

| Colonna | Cosa misura | Unità | Fonte | Anno | Come è calcolata |
|---|---|---|---|---|---|
| cod_prov | Codice della provincia | numero intero | ISTAT | 2025 | Codice Uts, collegato alla sigla della provincia del MEF tramite `Elenco_Province_Uts.xlsx` |
| contribuenti_n | Numero di contribuenti con reddito complessivo dichiarato | numero di persone | MEF, Dipartimento delle Finanze | anno d'imposta 2023 | Somma dei comuni della provincia della colonna "Reddito complessivo - Frequenza" |
| reddito_totale_eur | Reddito complessivo dichiarato in totale | € | MEF | anno d'imposta 2023 | Somma dei comuni della provincia della colonna "Reddito complessivo - Ammontare in euro" |
| reddito_medio_eur | Reddito complessivo medio per contribuente | € | MEF | anno d'imposta 2023 | reddito_totale_eur ÷ contribuenti_n (somma ÷ somma, non media delle medie comunali) |

Note: esclusa la riga "Mancante/errata" del MEF (5.722 contribuenti senza comune di residenza, circa lo 0,01% del totale). La sigla "NA" (Napoli) è letta come testo e non come valore mancante.

## consumi_tipo

- File: `data/interim/serie/consumi_tipo.parquet`
- Programma: `src/etl/consumi_tipo.py`
- Contenuto: consumi elettrici ora per ora, per un anno, dei tre clienti tipo della comunità energetica. Una riga per ora e per cliente: 26.280 righe (3 × 8.760).

| Colonna | Cosa misura | Unità | Fonte | Anno | Come è calcolata |
|---|---|---|---|---|---|
| data_ora_utc | Inizio dell'ora di riferimento | data e ora UTC | calendario 2023 | 2023 | Ore del 2023 in ora italiana, convertite in UTC |
| cliente | Tipo di cliente | testo (condominio, pmi, municipio) | ipotesi del progetto | – | – |
| consumo_kwh | Energia consumata dal cliente in quell'ora | kWh | BDEW (profili standard di carico VDEW 1999), ARERA, ENEA | 2023 | Profilo orario BDEW (H0 per il condominio, G1 per PMI e municipio) riscalato in modo che la somma dell'anno sia uguale al consumo annuo ipotizzato (vedi sotto) |

Ipotesi sui consumi annui:

| Cliente | Consumo annuo | Profilo | Da dove viene |
|---|---|---|---|
| condominio | 47.520 kWh | H0 | 16 famiglie × 2.700 kWh (famiglia tipo ARERA) + 4.320 kWh di parti comuni, distribuiti uguali su tutte le ore |
| pmi | 50.000 kWh | G1 | piccolo laboratorio o ufficio aperto nei giorni feriali |
| municipio | 55.000 kWh | G1 | edificio da 500 m² × circa 110 kWh/m² (valore di riferimento ENEA per gli uffici) |

Altre regole: stagioni BDEW (inverno 1/11-20/3, estate 15/5-14/9, il resto transizione); domeniche e festivi italiani trattati come domenica, sabati e 24 e 31 dicembre come sabato, il resto come feriale. Non si applica la correzione giornaliera ("dinamizzazione") del profilo H0, perché ogni profilo viene comunque riscalato sul consumo annuo.

## Scelte del progetto

- **Codice provincia:** in tutte le tabelle `cod_prov` è il codice ISTAT dell'Unità territoriale sovracomunale (Uts), numero intero (es. Torino 201, Roma 258, Sud Sardegna 111).
- **Sardegna:** 5 province (divisione 2016), come Terna, GSE e MEF per gli anni 2023-2025. La nuova divisione in vigore dal 2026 non è usata.
- **Orari:** tutte le tabelle ora per ora sono in UTC, nella colonna `data_ora_utc`. Si converte in ora italiana solo per i grafici. Un anno completo ha 8.760 ore (8.784 negli anni bisestili).
- **Zone di mercato:** configurazione del GME in vigore dal 2021.
- **Misura di errore dei prezzi:** nRMSE = RMSE ÷ media dei valori assoluti dei prezzi reali × 100, su tutte le ore (dettagli in `reports/nrmse.md`).
- **Misura di errore della produzione solare:** solo le ore con produzione reale maggiore di zero. Misura principale: nRMSE = RMSE ÷ potenza installata × 100. Misura aggiuntiva: nRMSE = RMSE ÷ produzione media nelle ore considerate × 100.
- **Periodo di test delle previsioni:** gli ultimi 12 mesi di dati; il modello impara solo dai mesi precedenti.
