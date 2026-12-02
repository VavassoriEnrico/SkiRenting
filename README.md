# SkiRenting

Gestionale per negozi e noleggi di sci, con accesso da più sedi.

- Frontend: React, TypeScript e Vite.
- Backend: Python e FastAPI.
- Database: PostgreSQL su Supabase, con SQLAlchemy.
- Autenticazione: Supabase Auth, con verifica FastAPI e selezione della sede.

## Preparazione

Richiede Node.js 22.12+ e Python 3.11+. Dalla radice del progetto:

```sh
npm install
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements-dev.txt
```

Su Windows, usare `py -m venv backend/.venv` e
`backend\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt`.
Se l'ambiente Python esiste già e le dipendenze sono installate, saltare quei passaggi.

## Avvio

```sh
npm run dev
```

- Frontend / login: http://127.0.0.1:5174/login
- Backend / Swagger: http://127.0.0.1:8001/docs

Il comando avvia i due processi con ricaricamento automatico; `Ctrl+C` li ferma entrambi.
Login, profilo, sedi e magazzino noleggio sono collegati al backend. Compilare `frontend/.env` e
`backend/.env` ed eseguire le policy SQL seguendo [login e sedi](docs/login-e-sedi.md).
La health e la schermata iniziale funzionano anche senza configurazione;
le altre pagine sono protette dal login. Il magazzino noleggio legge gli articoli reali
della sede selezionata. Clienti, noleggi, rientri, riparazioni e magazzini sono collegati
ai dati reali; dashboard e analytics restano da completare.
Dettagli: [magazzino noleggio](docs/magazzino-noleggio.md).

Comandi separati: `npm run dev:frontend` e `npm run dev:backend`.
Verifica TypeScript: `npm run typecheck`. Build frontend: `npm run build`.
Test frontend: `npm run test --workspace frontend`.

Documentazione: [frontend](frontend/README.md) e [backend](backend/README.md).

## Vendite

Dopo le migrazioni precedenti, eseguire [037_sales.sql](backend/sql/037_sales.sql)
nel SQL Editor del progetto Supabase configurato nel backend. La query può essere
rieseguita e non popola vendite di prova.

Nuova vendita riusa la scelta cliente del noleggio e mostra una tabella ricercabile
degli articoli del magazzino vendite della sede. Quantità e prezzi vengono ricontrollati
alla conferma; vendita, righe e riduzione del magazzino sono una sola transazione.
Il pagamento è solamente registrato. Marca, modello, caratteristiche e recapiti
sono salvati come erano alla vendita, indipendentemente da modifiche successive.

Lo storico permette ricerca, filtro per tipo e dettaglio di tutti gli articoli.
Il cestino richiede conferma, annulla la vendita e ripristina le quantità nella
stessa sede una sola volta. Se la giacenza era archiviata, viene riaperta con i
soli pezzi della vendita annullata. Le registrazioni restano conservate nel database.
La ricevuta PDF della singola vendita è disponibile dopo la conferma e nello
storico, con la stessa intestazione e lo stesso logo della scheda noleggio.
Il pulsante **Scarica riepilogo PDF** nello storico esporta tutte le vendite
della sede oppure un periodo dal–al, con articoli raggruppati e totali per metodo
di pagamento. Le vendite annullate sono escluse; ricerca e filtri della tabella
non limitano il documento.

La pagina **Magazzino → Articoli dismessi** distingue Noleggio e Vendita.
Eseguire anche [038_retired_inventory_actions.sql](backend/sql/038_retired_inventory_actions.sql)
per il cestino nei dismessi e la riattivazione delle giacenze vendita.
Il cestino dei dismessi rimuove la riga dall’elenco conservando lo storico.

In **Gestione → Modello scheda noleggio** è disponibile la bozza PDF con dati di
prova. I testi sono modificabili per l’anteprima corrente; scaricare il file per
conservare una prova. Il modello iniziale e i dati dimostrativi sono in
`frontend/src/pages/documents/rental-document-demo.ts`, il PDF di esempio in
[scheda-noleggio-demo.pdf](docs/modelli/scheda-noleggio-demo.pdf).
La scheda è scaricabile con dati reali dopo la conferma e dal dettaglio dei noleggi
attuali e dello storico, anche stagionali e importati. Il PDF rilegge pagamenti e
saldo aggiornati e usa importi e materiale salvati, senza consultare il listino
attuale. L’invio email/WhatsApp resta da collegare. Intestazione e condizioni
iniziali sono condivise con il modello; le prove dei testi nell’anteprima non
modificano la configurazione dei documenti reali.

In **Gestione → Modello ricevuta vendita** è disponibile l’anteprima con dati di
prova: [ricevuta-vendita-demo.pdf](docs/modelli/ricevuta-vendita-demo.pdf).
Intestazione e logo sono condivisi con il noleggio; non vengono copiate le sue
condizioni contrattuali. Il download rilegge la vendita dalla sede autorizzata e
indica l’eventuale annullamento, preservando importi e descrizioni salvati.

Esempio di [riepilogo vendite](docs/modelli/riepilogo-vendite-demo.pdf).
I report usano i giorni italiani (Europe/Rome), includono entrambe le date scelte
e rileggono i dati prima del download. Non richiedono nuove query Supabase.

Il riepilogo PDF è disponibile anche nei **noleggi attuali e nello storico**,
per giornalieri, stagionali della stagione selezionata oppure tutti i tipi.
Segue l’elenco aperto e permette tutto l’elenco o un periodo dal–al: il periodo
comprende i noleggi che si sovrappongono alle date scelte. Totale, pagato e saldo
riguardano l’intero noleggio, non gli incassi delle sole date selezionate.
Il dettaglio è letto in blocco tramite `GET /locations/{id}/rental-report`, senza
nuove migrazioni. Importi e metodi mancanti dello storico sono indicati come tali.
Esempio: [riepilogo noleggi](docs/modelli/riepilogo-noleggi-demo.pdf).

## Sostituzioni nei noleggi

Eseguire [040_rental_item_exchanges.sql](backend/sql/040_rental_item_exchanges.sql)
dopo le migrazioni precedenti. Nella scheda di un noleggio iniziato, giornaliero o
stagionale, **Sostituisci** permette di scegliere un esemplare della stessa
categoria nella sede: ricerca e pagine da tre articoli. Sono esclusi materiale
occupato nel periodo residuo, dismesso, non abilitato e con riparazioni aperte.

La conferma libera il vecchio codice e assegna il nuovo in un'unica transazione,
con controllo finale della disponibilità e protezione dalle doppie conferme.
Scadenza, importi concordati, pack e pagamenti restano invariati. La scheda mostra
le sostituzioni con data, ora ed entrambi i materiali. Il registro
`rental_item_exchanges` conserva gli snapshot precedenti e alimenta i conteggi
utilizzi dei vecchi esemplari; `rental_booking_items` mantiene le righe economiche
correnti senza duplicare importi. Il codice generico dei bastoncini non richiede
un cambio di esemplare. Noleggi futuri, conclusi e importati non sono modificabili
con questa funzione.

## Riparazioni e rientro dell'articolo

La pagina Riparazioni consente sia l'invio sia il completamento manuale tramite
**Segna riparato**. Per la conferma del rientro di un articolo ancora noleggiato,
eseguire [041_repair_with_rental_return.sql](backend/sql/041_repair_with_rental_return.sql)
dopo 040. Il backend richiede una conferma riferita al noleggio effettivo: il
rientro del codice e l'apertura dell'intervento sono atomici e possono essere
ritentati con lo stesso ID. Prezzi e pagamenti rimangono invariati. La funzione
non crea altre tabelle e continua a usare `material_repairs` e il registro rientri.
