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
Ricevute e report PDF delle vendite reali sono da implementare.

La pagina **Magazzino → Articoli dismessi** distingue Noleggio e Vendita.
Eseguire anche [038_retired_inventory_actions.sql](backend/sql/038_retired_inventory_actions.sql)
per il cestino nei dismessi e la riattivazione delle giacenze vendita.
Il cestino dei dismessi rimuove la riga dall’elenco conservando lo storico.
