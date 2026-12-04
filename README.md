solaria-capstone

Capstone Project del Master in Data Science (Rome Business School).

Solaria: dove conviene il fotovoltaico con batteria per le comunità energetiche (CER) in Italia, provincia per provincia.

Le cartelle del progetto
src/etl/ programmi che scaricano e puliscono i dati, un file per fonte
src/api/ programmi che scaricano i dati ora per ora
src/models/ modelli di previsione
src/optim/ simulatore pannelli + batteria
src/geo/ analisi geografica
notebooks/ le prove, un notebook per fonte o analisi
data/raw/ i file originali scaricati dalle fonti, mai modificati
data/interim/ una tabella pulita per fonte (la creano i programmi)
data/processed/ la tabella finale province_master.parquet (la creano i programmi)
docs/ data dictionary e documentazione
reports/ risultati e report
tests/ test automatici
Installazione
Installa Python 3.12.
Crea l'ambiente virtuale e installa le librerie (Windows):
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
Crea nella cartella principale un file chiamato .env con le chiavi di accesso, una per riga:
ENTSOE_API_KEY=la_tua_chiave
Il file .env non va mai su GitHub (è già nel .gitignore).
I dati: cosa c'è nel repository e cosa no

Nel repository (arrivano con git pull):

data/raw/ con i file scaricati a mano: ISTAT, Terna, GSE, MEF
data/raw/prezzi/ con i prezzi ENTSO-E grezzi (in alternativa li riscarica src/etl/prezzi.py, ma ci vogliono ore)

Non nel repository:

data/raw/era5/ con il meteo ERA5 (file .nc): sono troppo pesanti per GitHub. Si trovano nella cartella Google Drive del gruppo e vanno copiati in data/raw/era5/
data/interim/ e data/processed/: si rigenerano lanciando i programmi (vedi sotto)

Regole per i file in data/raw/:

non si modificano mai: le correzioni si fanno nel programma che li legge
prima di fare commit di un file grande, controllane il peso: sopra i 50 MB parlane con il gruppo (GitHub rifiuta i file oltre i 100 MB)
in cima a ogni programma di src/etl/ ci sono la pagina da cui è stato scaricato il file e la data del download
Come rigenerare i dati

Dalla cartella principale del progetto, con l'ambiente .venv attivo, lancia i programmi in quest'ordine. La tabella dei codici delle province va fatta per prima perché serve a tutti gli altri.

python src/etl/province_codici.py
python src/etl/istat.py
python src/etl/terna.py
python src/etl/gse.py
python src/etl/mef.py
python src/etl/pvgis.py
python src/etl/prezzi.py
python src/etl/era5.py
python src/etl/unisci.py

I programmi non ancora pronti si aggiungono man mano. Ognuno crea da solo le cartelle che gli servono.

Fonti dei dati
ISTAT: codici di province e comuni, popolazione, unità locali delle imprese, confini https://www.istat.it
Terna: consumi elettrici per provincia https://www.terna.it/it/sistema-elettrico/statistiche
GSE: impianti fotovoltaici installati https://www.gse.it/dati-e-scenari/statistiche
MEF, Dipartimento delle Finanze: redditi IRPEF su base comunale https://www1.finanze.gov.it/finanze/pagina_dichiarazioni/public/dichiarazioni.php
ENTSO-E Transparency Platform: prezzi orari dell'energia per zona https://transparency.entsoe.eu
Commissione Europea, PVGIS: produzione fotovoltaica stimata https://re.jrc.ec.europa.eu/pvg_tools/en/
Copernicus Climate Data Store: meteo orario ERA5 https://cds.climate.copernicus.eu

Tutti i dati sono pubblici. Il riutilizzo richiede di citare la fonte: le licenze sono indicate sui siti di ciascun ente.