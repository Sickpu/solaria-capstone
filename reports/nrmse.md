 Proposta NRMSE

Per valutare quanto sono precise le previsioni, utilizziamo tre misure:

* MAE: misura l’errore medio tra previsione e valore reale.
* RMSE: misura l’errore dando più peso agli errori grandi.
* NRMSE: permette di confrontare gli errori rispetto a un valore di riferimento.

Prezzi dell’energia:

Per i prezzi, calcoliamo l’RMSE considerando tutte le ore e lo dividiamo per la media dei valori assoluti dei prezzi reali.

Formula:
NRMSE = RMSE / media dei valori assoluti dei prezzi reali × 100

Produzione fotovoltaica

Per il solare consideriamo soltanto le ore in cui la produzione reale è maggiore di zero, escludendo le ore notturne.

Utilizziamo due misure:

1. Misura principale

Dividiamo l’RMSE per la potenza installata dell’impianto.

Formula:
NRMSE = RMSE / potenza installata × 100

2. Misura aggiuntiva

Dividiamo l’RMSE per la produzione media reale nelle ore considerate.

Formula:
NRMSE = RMSE / produzione media nelle ore diurne × 100

La prima misura è quella principale. La seconda permette di confrontare il risultato utilizzando un criterio di valutazione diverso (piu preciso).