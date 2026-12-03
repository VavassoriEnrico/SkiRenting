# Requisiti SkiRenting

Appunti raccolti con il cliente. Sono requisiti da sviluppare e decisioni da confermare,
non una descrizione di funzionalità già disponibili. Login, sedi e magazzino noleggio
sono collegati al backend; le altre pagine usano dati demo o segnaposto.

## Navigazione

- Panoramica: Dashboard e Analytics.
- Anagrafica: Clienti.
- Noleggi: Nuovo noleggio, Noleggi attuali e Storico noleggi.
- Vendite: Nuova vendita e Storico vendite.
- Operatività: Rientri e Riparazioni.
- Magazzino della sede selezionata: Magazzino noleggi e Magazzino vendite.
- Magazzino generale: Magazzino generale noleggi e Magazzino generale vendite.
- Amministrazione: Gestione.
- Noleggi attuali comprende prenotati, in preparazione e da riconsegnare;
  lo storico comprende conclusi, conclusi da saldare e annullati.
- Scheda preparazione noleggi: prevista; collocazione e flusso da definire.

## Dati e identificazione del materiale

- Database con clienti, materiale, prenotazioni/noleggi, vendite e pagamenti.
- Due tabelle distinte per materiale da noleggio e materiale da vendita.
- Ogni esemplare fisico noleggiabile/vendibile ha un codice individuale, anche a parità
  di marca e modello. Un paio di sci o bastoncini può costituire una singola unità.
- I codici sono stringhe e conservano eventuali zeri iniziali.
- Integrazione con etichette già stampate e lettori di codici a barre;
  modello del lettore e formato dei codici da verificare.
- Categorie: sci, snowboard, scarponi, bastoncini, casco, maschere, kit ARTVA, ciaspole.
- Sci: base, intermedio, avanzato, top-race, freeride, alpinismo, freestyle;
  lunghezza, marca, modello, codice.
- Snowboard: freeride o base, codice. Altri attributi da definire.
- Scarponi: millimetri, taglia scarpe, taglia in centimetri, marca, modello, codice.
- Magazzino vendita, colonne richieste (quantità e prezzo sempre presenti):
  vista generale tipo/marca/modello; sci tipo base, intermedio, avanzato, top-race,
  freeride o alpinismo, marca, modello e lunghezza; snowboard base o freeride,
  marca, modello e lunghezza; scarponi millimetri/taglia scarpe/taglia cm/marca/modello;
  bastoncini marca/altezza; casco taglia/colore; maschere, kit ARTVA e ciaspole marca/modello.
- La vista raggruppata del magazzino vendita permette di consultare tutti i codici
  univoci degli esemplari della stessa variante. Quantità derivata dagli esemplari.
- Categorie sci: nome categoria e prezzo per giorno.

## Clienti, noleggi e pagamenti

- Scheda noleggio con nome, cognome, cellulare, email, albergo, note, foto documento.
- Ricerca dello storico per cliente.
- Storico pagamenti separato: ID, ID prenotazione, importo, data, metodo di pagamento.
- Consentire più pagamenti riferiti allo stesso noleggio.
- Metodi di pagamento effettivi da concordare.
- Gestione preparazione, consegna e rientri da definire.

## Promozioni

- Card Promozioni in Gestione, con elenco, inserimento e rimozione.
- Nome, ID e data/ora di creazione, percentuale di sconto.
- Validità alternativa: data singola, uno o più giorni ricorrenti della settimana oppure periodo Dal/Al, estremi inclusi.
- Configurazioni condivise tra le sedi; rimozione logica per preservare i record.
- Valide esclusivamente per noleggi di una giornata: data esatta, giorno della settimana o data compresa nel periodo.
- Si applica solo lo sconto più alto tra promozioni valide e albergo, senza cumulo.
- Per noleggi di più giorni valgono solo gli eventuali sconti albergo.
- Nel nuovo noleggio si possono aggiornare cellulare/email del cliente esistente,
  mantenendo nome e cognome bloccati; modifiche salvate nell'anagrafica.

## Vendite

- Storico con ricerca per nome/cognome, email o cellulare.
- Filtro per categoria del materiale venduto.
- Elenco: marca, prezzo, data, tipo di pagamento, nome e cognome acquirente.
- Popup con tutti i dati disponibili della vendita e del cliente.
- Campi richiesti: ID oggetto, prezzo, data, ID cliente, metodo di pagamento;
  ulteriori informazioni sul materiale da definire.
- Funzione vendita in Operatività: acquisire e salvare prima nome, cognome,
  cellulare ed email; selezionare poi materiale, metodo di pagamento e confermare.
- Alla conferma del pagamento, l'esemplare esce dal magazzino disponibile
  e rimane registrato nello storico vendite.
- Non eliminare i riferimenti alle operazioni passate: modalità di archiviazione,
  stato venduto e snapshot dei dati storici da progettare nel backend.
- Da definire: vendita con più articoli e relativo schema testata/righe.
- Email automatica della ricevuta opzionale, da confermare con Umbi.

## Magazzini e report

- Carico di un ordine: inserire quantità per categoria e identificare i singoli
  esemplari con i rispettivi codici.
- Vendita e aggiornamento magazzino devono avvenire come un'unica operazione coerente.
- Report PDF vendite totali e ricevuta per ogni vendita con dati cliente.
- Report PDF magazzino restante, suddiviso per categorie, per i magazzini pertinenti.
- Altri report e analisi da concordare.

## Contesto

- Accesso da più noleggi distanti e da macOS, Linux e Windows tramite browser.
- React/TypeScript, backend Python/FastAPI e PostgreSQL su Supabase.
- Aziende/sedi, ruoli e separazione dei dati da definire prima del backend operativo.


## Controlli da fare più avanti

- Sidebar condensata: gli stagionali sono poco frequenti e condividono con i
  giornalieri Nuovo noleggio, Noleggi attuali e Storico noleggi. Nuovo noleggio
  parte da Giornaliero; gli elenchi hanno Tutti/Giornalieri/Stagionali e la scelta
  della stagione per gli stagionali. Magazzino sede e generale hanno ciascuno
  la scelta Noleggio/Vendita. Solleciti avrà una pagina distinta da Rientri in
  Operatività, da definire con l'utente prima dell'implementazione.

- Bastoncini: codice generico unico 1, condiviso fra sedi e riutilizzabile in
  noleggi giornalieri e stagionali contemporanei. Prezzo configurabile nei due
  listini; può comparire più volte nella stessa prenotazione, con una riga per
  paio. Un paio per ogni paio di sci è incluso a zero, anche senza scarponi;
  le paia in eccedenza seguono il listino. Rientro
  distinto per prenotazione, senza usare il solo codice per scegliere il cliente.

- Noleggi stagionali: nuova scheda, elenco consultabile per stagione e listino
  dedicato in Gestione. Una data di consegna globale per stagione, interpretata
  come restituzione e proposta a tutti i nuovi stagionali. Prezzi totali per
  gruppo, singolo oppure pack sci/snowboard + scarponi compatibili. I bastoncini
  sono facoltativi e inclusi solo nel pack sci.
  Riconoscimento automatico dai codici selezionati, senza scelta manuale e senza
  riutilizzare esemplari. Mantengono clienti, note, acconti, saldi e rientri del
  flusso esistente. Le prenotazioni confermate conservano date e importi storici.

- [ ] Controllare la gestione del materiale da sistemare e delle riparazioni:
  coerenza tra stato dell'articolo in magazzino (`rental_inventory.status`),
  interventi aperti in `material_repairs`, elenco Riparazioni e conteggio nella card.
  Verificare anche invio in riparazione e chiusura dell'intervento al nuovo noleggio.
- [ ] Sistemare la dashboard come ultimo intervento, dopo aver definito le altre funzionalità e i dati da riepilogare.

## Arrivi materiale vendita

- Il materiale in vendita è gestito per variante/sede/quantità, senza scansione o
  codice univoco per ciascun pezzo.
- Registrare un arrivo scegliendo tipo, categoria commerciale, marca, modello,
  caratteristiche specifiche e quantità; riusare le varianti già esistenti.
- Sommare un nuovo arrivo alla giacenza locale e mantenere separate le misure.
- Conservare data arrivo, quantità, eventuali prezzi unitari di acquisto/vendita,
  note e operatore. Lo stesso invio ritentato non deve duplicare il carico.

## Carico multiplo noleggio e cestino

- Per un arrivo di più esemplari identici compilare modello e caratteristiche una
  volta, indicare la quantità e inserire un codice diverso per ogni esemplare.
  Eventuale matricola individuale; prezzi unitari, stato e note condivisi.
- Salvare il carico in un'unica operazione: un codice errato o già presente
  annulla l'intero inserimento. Ritentativi identici non duplicano gli articoli.
- Il cestino del magazzino noleggio permette di selezionare i singoli codici:
  conserva storico e riparazioni e impedisce l'eliminazione di materiale impegnato
  o in riparazione. I codici archiviati non sono riutilizzabili.

## Consultazione dismessi e ordinamento clienti

- Gestione contiene **Articoli dismessi** per il materiale da noleggio, con codici,
  caratteristiche, sede, data quando disponibile e scheda con statistiche di
  utilizzo/riparazioni. Si riusa rental_inventory, senza spostare o duplicare righe.
- Gli operatori possono dismettere gli esemplari; storico e riferimenti restano
  conservati. La pagina include anche quelli precedentemente archiviati.
- Clienti ordinabili in entrambi i versi per cognome, nome, numero prenotazioni,
  età, email, telefono e note, applicando l'ordine prima della paginazione e
  mantenendo i dati mancanti in fondo.

- Dalla pagina Articoli dismessi si può riattivare un esemplare con conferma,
  mantenendo ID, codice, sede e storico. Torna attivo/noleggiabile/prenotabile;
  riparazioni aperte e catalogo disabilitato bloccano l'operazione.

## Lista operativa numerata — riferimento stabile

Numerazione concordata il 24 novembre 2026: conservarla per i prossimi riferimenti
in chat. **9 e 23 completati per conferma dell'utente. 6 e 7 implementati; applicare le nuove migrazioni 035 e 036.**
Le altre attività rimangono in sospeso; quelle indicate come decisioni non sono
funzionalità già approvate. Le nuove migrazioni successive alla 034 sono separate
dalla verifica già conclusa al punto 23.

1. Rivedere definitivamente la grafica del nuovo noleggio.
2. Definire preparazione e consegna effettiva del materiale e passaggi di stato.
3. Realizzare l'eventuale scheda/elenco di preparazione noleggi.
4. **IMPLEMENTATO — Scheda noleggio PDF con cliente, date, materiale, codici, pack, importi e pagamenti aggiornati.** Intestazione e condizioni da concordare al punto 5.
5. Concordare intestazione, condizioni e spazio firma del documento.
6. **IMPLEMENTATO (migrazione 035) — Cellulare obbligatorio nel nuovo noleggio.** Un cliente storico senza numero deve essere integrato quando torna e viene selezionato per un nuovo noleggio. Nessuna modifica massiva ai clienti che non tornano. Applicare a giornalieri e stagionali.
7. **IMPLEMENTATO (migrazione 036) — Mantenere la foto documento.** Implementare caricamento e consultazione nel nuovo noleggio e nella scheda cliente; foto facoltativa in Storage privato.
8. Inserire i listini definitivi giornalieri/stagionali quando disponibili.
9. **COMPLETATO — Alberghi reali e percentuali di sconto già sistemati dall'utente.**
10. Confermare i metodi di pagamento col proprietario.
11. Provare la pistola reale in noleggi, carichi e rientri.
12. Controllare focus, Invio e scansioni rapide consecutive.
13. Uniformare minuscole/maiuscole nei campi codice.
14. Chiarire la regola del doppio scan nei rientri.
15. Verificare rientri parziali, ritardi e bastoncini generici di prenotazioni diverse.
16. Controllo complessivo della coerenza tra magazzino, riparazioni, card e chiusura al rinoleggio.
17. Caricare il materiale reale per la vendita quando disponibile.
18. Provare i moduli di carico col proprietario e confermare le caratteristiche necessarie.
19. Verificare la distribuzione reale del materiale fra Madesimo e Boscone.
20. Controllare le prenotazioni storiche senza cliente associato (22 nella prova locale).
21. Verificare i collegamenti fra materiale storico e attuale per le statistiche individuali.
22. Controllare i dati anomali storici conservati senza correzioni automatiche.
23. **COMPLETATO — Migrazioni e configurazione Supabase fino alla 034 verificate dall'utente.**
24. **IMPLEMENTATO — Schema vendita con testata e righe per più prodotti (037).**
25. **IMPLEMENTATO — Vendita: cliente, prodotti/quantità, pagamento e conferma.**
26. **IMPLEMENTATO — Quantità e vendita registrate atomicamente, con verifica disponibilità e ritentativi senza duplicati.**
27. **IMPLEMENTATO — Storico vendite collegato ai dati reali.**
28. **IMPLEMENTATO — Ricerca, filtri e popup vendite collegati ai record effettivi.**
29. **IMPLEMENTATO — PDF della singola vendita con dati reali, stesso logo e intestazione del noleggio.**
30. **IMPLEMENTATO — Riepilogo PDF delle vendite della sede, completo o per periodo, con totali per metodo di pagamento.**
31. Concordare dati e diciture del documento da consegnare al cliente.
32. Confermare l'eventuale ricevuta via email.
33. Realizzare i solleciti per il materiale non riconsegnato (rimandati).
34. Scegliere WhatsApp manuale o API.
35. Definire destinatari/testi, prevenzione doppi invii ed esiti dei solleciti.
36. Decidere e realizzare l'email di conferma noleggio.
37. PDF magazzino restante, per categoria e sede.
38. Concordare ulteriori esportazioni, per esempio Excel/CSV.
39. Scegliere le metriche definitive di dashboard e analytics.
40. Collegare la dashboard ai dati reali.
41. Costruire le analytics.
42. Definire filtri, confronti ed esportazioni delle analisi.
43. Stabilire attendibilità e limiti delle analisi storiche.
44. Rifinire la dashboard come ultimo intervento.
45. DA DECIDERE — Modifica di noleggi già confermati.
46. DA DECIDERE — Proroga noleggio e ricalcolo.
47. DA DECIDERE — Annullamento distinto dall'eliminazione dallo storico.
48. DA DECIDERE — Correzione/storno di pagamenti registrati per errore.
49. DA DECIDERE — Rettifiche quantità vendita dopo errori/inventario.
50. DA DECIDERE — Resi vendita.
51. DA DECIDERE — Permessi differenti fra operatori e responsabile.
52. Prova completa di giornalieri/stagionali, pack, sconti, acconti, saldi e rientri.
53. Prova di carichi, trasferimenti, riparazioni, dismissioni e riattivazioni.
54. Prova con due computer simultanei.
55. Prova di interruzioni di connessione e ritentativi.
56. Verifica macOS/Windows/Linux e schermi effettivi.
57. Pubblicazione frontend/backend e indirizzi definitivi.
58. Configurazione/verifica recupero accesso e password.
59. Backup e prova di ripristino.
60. Prestazioni con storico completo e pulizia dati di prova.
61. Aggiornare la documentazione iniziale superata.
62. Guida operativa e prova finale col proprietario.

Ulteriore richiesta dello stesso turno: dalla scheda cliente poter eliminare una
prenotazione con la stessa conferma dello storico, mantenendo aperta la scheda e
aggiornando il conteggio anche nella tabella clienti.

Stato delle richieste aggiuntive: eliminazione prenotazioni dalla scheda cliente
implementata con conferma, aggiornamento del conteggio e mantenimento del popup.
Corretto anche il conteggio utilizzi del singolo esemplare: include i noleggi
importati riconosciuti per codice, con uguaglianza case-insensitive ma simboli e
zeri iniziali preservati. Prenotazioni distinte contate una volta; data utilizzo
storica derivata dall'inizio originale, non dalla creazione dell'importazione.
L'utente ha confermato che ora il conteggio sembra funzionare.

Foto documento (punto 7): disponibile anche lo scatto dalla webcam del PC, con
anteprima, possibilità di rifare e conferma di salvataggio. Nessun audio;
caricamento file mantenuto come alternativa. Riusa Storage privato e migrazione 036.


Vendite — 26 novembre 2026: implementate nuova vendita e storico reale tramite
037_sales.sql (sales e sale_items). Cliente con lo stesso form del noleggio,
articoli in tabella con ricerca e quantità, metodo di pagamento e note.
Conferma atomica con verifica prezzi/disponibilità, snapshot e ritentativo senza duplicati.
Per richiesta dell'utente, il cestino nello storico annulla logicamente la vendita
con conferma e ripristina le quantità della sede una sola volta. Le righe restano
conservate nel database. L'utente ha confermato che storico e cancellazione con
ripristino del magazzino funzionano; aggiornamento del registro di collaudo rinviato
alla fine delle prove, come richiesto.


Aggiornamento 2 dicembre 2026: completati i collegamenti del cestino per sede nel
magazzino generale vendite e della pagina Articoli dismessi nella sezione Magazzino.
La pagina distingue Noleggio/Vendita con gli stessi pulsanti delle altre pagine;
entrambi hanno cestino con conferma, e la vendita ha anche Riattiva.
Il cestino nei dismessi nasconde la riga dall’elenco, conservando storico e
collegamenti. La riattivazione vendita mantiene quantità e sede archiviate.
Richiede l’esecuzione di 038_retired_inventory_actions.sql in Supabase; non ancora
confermata dall’utente. Verifiche locali: 290 test frontend, 571 backend superati,
1 test backend saltato per assenza del file privato di importazione.


Modello scheda noleggio — 2 dicembre 2026: bozza in Gestione → Modello scheda
noleggio (/management/modello-noleggio), con dati dimostrativi e PDF A4 di una pagina.
Intestazione, indirizzo, contatti e condizioni sono modificabili nell’anteprima;
le modifiche della pagina sono temporanee. Dati di prova e impostazioni iniziali
sono separati in frontend/src/pages/documents/rental-document-demo.ts; il generatore
è rental-document-pdf.ts. Copia di esempio: docs/modelli/scheda-noleggio-demo.pdf.
Comprende due pack, materiale incluso, prezzi giornalieri e totali, sconto albergo,
acconto, saldo, note e spazi firma. Nessuna prenotazione creata o modificata.
Punti 4 e 5: bozza disponibile, da concordare col proprietario e poi collegare
ai noleggi reali. Consegna preferita digitale (email o WhatsApp); stampa facoltativa.
Invio effettivo non ancora implementato: servizio e mittente da configurare.
Verifiche: 295 test frontend e build superati; PDF visionato e controllato.


Scheda PDF collegata ai noleggi reali — 2 dicembre 2026: pulsante Scarica scheda
noleggio dopo la conferma e nel dettaglio condiviso da attuali, storico e scheda
cliente. Disponibile per giornalieri e stagionali; questi ultimi mostrano importi
totali senza prezzi al giorno. Usa snapshot di materiale e formule pack, date,
albergo, promozione/sconto, note e importi restituiti dal dettaglio backend.
Rilegge il dettaglio a ogni download per includere saldi successivi e conserva
l’arrotondamento del totale calcolato dal backend. I record importati mantengono
gli importi storici e l’indicazione delle informazioni di pagamento mancanti.
Nessuna nuova tabella o migrazione necessaria. Modello in Gestione ancora
consultabile con dati dimostrativi; intestazione e condizioni iniziali da definire
col proprietario. Invio email/WhatsApp non ancora configurato.
Verifiche: 307 test frontend superati, build riuscita e PDF giornaliero/stagionale
visionati con dati sintetici. Le prove nell’app con noleggi reali restano da fare.


Logo Powder Ski Rent — 2 dicembre 2026: immagine originale fornita dall’utente
inserita nel modello e nei PDF reali, con proporzioni e sfondo grigio conservati.
Asset frontend/src/assets/powder-ski-rent.webp, condiviso tramite
rental-document-logo.ts. Nome iniziale del noleggio impostato a Powder Ski Rent;
indirizzo, contatti e condizioni restano da definire. Rigenerato il PDF di prova
con logo, verificato su una pagina A4; 307 test frontend e build superati.


Ricevute e uniformità vendite — 2 dicembre 2026: ricevuta singola collegata alla
conferma, alle azioni dello storico e al popup. Logo, intestazione, colori e
impaginazione condivisi con la scheda noleggio tramite document-pdf-layout.ts;
usa gli stessi dati fissi hardcoded già aggiornati dall’utente. Riporta cliente,
sede, data/ora, articoli con caratteristiche e quantità, prezzi e totale salvati,
metodo di pagamento e note; non riusa le condizioni specifiche del noleggio.
Legge il dettaglio vendita aggiornato prima del download, con verifica della sede;
una vendita annullata è indicata come tale nel PDF. Nessuna nuova migrazione.
Anteprima in Gestione → Modello ricevuta vendita e PDF di prova in
 docs/modelli/ricevuta-vendita-demo.pdf. Riepilogo PDF generale (punto 30) implementato nell’aggiornamento seguente.
Corretta la conferma vendita: ora usa la stessa scheda di conferma del noleggio,
con riepilogo, ricevuta, nuova vendita e collegamento allo storico, tutti allineati.
Lo storico apre il popup anche cliccando sulla riga, con la stessa struttura del
noleggio; i pulsanti di download ed eliminazione non aprono il dettaglio.
Verifiche: 319 test frontend, 318 test API backend e build superati; PDF visionato.


Riepilogo vendite — 2 dicembre 2026: pulsante Scarica riepilogo PDF nello storico,
con scelta Tutte le vendite oppure Periodo dal–al. Usa dati riletti dalla sede
selezionata al download, indipendentemente da ricerca, categoria e paginazione
della tabella. Date comprese nel periodo secondo Europe/Rome, estremi inclusi.
Esclude gli annullamenti e raggruppa ogni vendita una sola volta, con cliente,
articoli, quantità, metodo e totale registrato. Testata con ambito, sede e data di
generazione, numero vendite, pezzi e importo complessivo; chiusura con totali per
metodo di pagamento. Logo e intestazione condivisi con gli altri PDF.
Genera anche report vuoti con zero vendite, senza inventare date o movimenti.
PDF dimostrativo in docs/modelli/riepilogo-vendite-demo.pdf.
Verifiche: 334 test frontend e build superati; PDF visionato. Nessuna modifica
backend o nuova migrazione. Aggiornamento del registro di collaudo rinviato,
come richiesto dall’utente, alla conclusione delle prove manuali.


Riepilogo PDF noleggi — 2 dicembre 2026: richiesto e implementato con lo stesso
stile del riepilogo vendite, negli attuali e nello storico. Rispetta sede, tipo,
stagione ed elenco attuali/storico aperto, ignorando ricerca e filtro per stato.
Periodo opzionale dal–al per sovrapposizione inclusiva del periodo di noleggio.
Gli importi sono quelli complessivi del noleggio e i pagamenti comprendono anche
quelli registrati fuori dalle date scelte: questo non è un report degli incassi
nel periodo. Annullati e righe eliminate esclusi; report aggiornato al download.
Testata con numero noleggi/articoli, totale, pagato e saldo; dettaglio con cliente,
date, stato, materiale e formule pack; pagato distinto per metodo. Importi privi
di metodo sono indicati separatamente; totali/residui storici mancanti non sono
trasformati in zero e sono segnalati nei totali noti. Mantiene la convenzione di
saldo e gli importi dei noleggi importati. Backend legge i dettagli in blocco,
con verifica della sede e paginazione delle letture; nessuna nuova query SQL.
PDF di esempio in docs/modelli/riepilogo-noleggi-demo.pdf.
Verifiche: 344 test frontend, 323 test API e build superati; PDF visionato.

Sostituzioni materiale — 2 dicembre 2026: accessibili dalla scheda condivisa dei
noleggi iniziati, giornalieri e stagionali, per gli articoli ancora fuori.
Scelta di un nuovo esemplare della stessa categoria nella sede, con ricerca e
paginazione da tre articoli. Conferma atomica: il vecchio torna disponibile e il
nuovo viene assegnato fino alla scadenza; importi, pagamenti e collegamenti pack
rimangono invariati. Registro con data/ora e snapshot di entrambi gli articoli,
visibile nella scheda e considerato nei conteggi utilizzi del materiale precedente.
Richiede 040_rental_item_exchanges.sql. Il ricalcolo di eventuali differenze di
prezzo per il cambio resta da concordare; questa versione mantiene il prezzo.

Filtri Noleggi attuali — 2 dicembre 2026: pulsanti sempre visibili con lo stile
delle categorie del magazzino: Tutti, Effettuati oggi, Da riconsegnare oggi,
Attualmente fuori, Rientrati oggi. Effettuati usa la data di inizio; fuori include
i noleggi iniziati con materiale ancora da restituire, anche scaduti. Rientrati
usa la data/ora effettiva dell'ultimo articolo restituito (giorno locale italiano),
anche per rientri anticipati, tardivi e noleggi da saldare. La vista Tutti è
l'unione senza duplicati; esclude prenotazioni future e annullate. I rientri di
oggi rimangono consultabili anche nello storico. Il riepilogo PDF degli attuali
segue la stessa selezione generale; i filtri della tabella non limitano il PDF.
Il backend espone last_returned_at calcolato dai rientri esistenti: nessuna nuova
query Supabase da eseguire. Verificati 37 test frontend mirati, 333 test API e build.

Rientri — 2 dicembre 2026: pagina e schede rese più essenziali, con tre sezioni
(Materiale ancora da restituire, Tutto rientrato da saldare, Completati), riepilogo
operativo e indicazione In ritardo. L'elenco comprende le scadenze di oggi, gli
arretrati ancora fuori e i saldi rimasti aperti dopo la riconsegna. Include anche
le riconsegne anticipate completate oggi e i saldi registrati oggi; esclude vecchi
noleggi già saldati, annullati, eliminati e storico importato. Il verde conserva
anche i noleggi con scadenza odierna già riconsegnati. Registra rientro è disponibile
direttamente nelle righe rosse, con contesto prenotazione per il codice 1. La
scheda mostra cliente, periodo, tre importi e tabella materiale con formula pack;
le note sono richiudibili. Rimane l'inserimento consecutivo dei codici. Nessuna
migrazione aggiuntiva: la selezione usa date, rientri e pagamenti esistenti.

Riparazioni — 2 dicembre 2026: pagina semplificata con form Nuova riparazione
richiamabile dal pulsante, filtri intervento sempre visibili, note richiudibili,
accesso alla scheda esemplare e Segna riparato per completare manualmente il lavoro.
Il completamento riusa la funzione esistente e aggiorna stato, data e operatore.
Per un articolo ancora noleggiato viene chiesto il consenso esplicito al rientro:
annullare non modifica il noleggio; confermare registra il rientro del solo codice
e apre l'intervento nella stessa transazione. Importi e pagamenti rimangono
invariati. Il consenso è collegato al noleggio trovato e non si applica a un nuovo
noleggio dello stesso esemplare. Richiede 041_repair_with_rental_return.sql dopo
040; non crea nuove tabelle. Verificati 635 test backend su PostgreSQL temporaneo,
28 test frontend mirati e build. Pubblicazione online da valutare alla fine.

Scheda cliente — 2 dicembre 2026: nome e recapiti in alto con Modifica; salvataggio
nella scheda e nell'anagrafica senza richiudere il profilo. Prenotazioni subito
visibili, ordinate dalla più recente, con totale, pagato e residuo esposto dal
backend. Dati personali e note in sezioni richiudibili, documento con apertura
su richiesta e funzioni foto esistenti. Elenco clienti mantenuto a 10 righe.
Verificati 35 test frontend, 5 test API e build; nessuna query Supabase aggiuntiva.

Storico vendite — 2 dicembre 2026: elenco da 10 righe, categorie con pulsanti
sempre visibili, ricerca su tutto lo storico e anteprima compatta degli articoli.
Scheda vendita uniformata alle altre: cliente e pagamento affiancati, totale in
evidenza, tutti gli articoli e note richiudibili. Ricevuta e annullamento accessibili
anche dalla scheda; annullare richiede la conferma esistente e ripristina le
quantità tramite il backend già presente. Verificati 19 test frontend e build;
nessuna migrazione Supabase aggiuntiva.

Nuova vendita — 2 dicembre 2026: disposizione in un'unica pagina con cliente e
recapiti in alto, dati secondari e note richiudibili, tabella materiale da 10 righe
con ricerca su tutto il magazzino e pulsanti categoria. Carrello conservato tra
pagine e filtri; totale, metodo e conferma allineati in fondo e adattati agli
schermi piccoli. Rimangono validazione quantità/prezzi, aggiornamento recapiti,
ritentativo della stessa vendita dopo esito incerto e scheda conferma con PDF.
Verificati 38 test frontend (inclusi i form noleggio condivisi) e build. Nessuna
query Supabase aggiuntiva.

Gestione — 2 dicembre 2026: card riordinate in Listini e convenzioni / Documenti
e archivio, stile uniforme e form di creazione alberghi/promozioni richiudibili.
Tariffe giornaliere in schede per gruppo, con durata e prezzi singolo/pack
affiancati, segnalazione delle modifiche e salvataggio per gruppo. Anche il
listino stagionale mantiene singolo e pack affiancati. Le frecce dei prezzi
modificano l'importo di un euro, preservando i centesimi e l'inserimento manuale.
Alberghi e promozioni da cinque righe per pagina; rimosso Aggiorna elenco dagli
alberghi. Controllato il ritorno alla pagina precedente eliminando l'ultima riga.
Verificati 32 test frontend e build; nessuna query Supabase aggiuntiva.

Articoli dismessi — 2 dicembre 2026: viste Noleggio/Vendita mantenute sempre
accessibili, pagine da 10 righe, marca e modello raggruppati, azioni Riattiva e
cestino distinte. Schede con caratteri più leggibili e titoli violetti; conservati
conteggi storici degli esemplari, conferme e riattivazione nelle sedi originali.
Verificati 28 test frontend e build, incluse le viste magazzino condivise. Nessuna
query Supabase aggiuntiva. Prossimo intervento: magazzini, secondo le indicazioni
dell'utente ancora da fornire.

3 dicembre 2026 — Esclusioni manuali dai pack: nel riepilogo di giornalieri e
stagionali ogni riga abbinata offre Togli dal pack; Consenti pack permette di
riattivare il riconoscimento automatico. Gli articoli esclusi non possono essere
riabbinati ad altri: usano la tariffa singola, con ricalcolo dal backend. Le righe
dei bastoncini generici sono indipendenti. La conferma conserva formule e prezzi;
proroghe e storico continuano a leggere quelli salvati. Necessaria la query 042,
da eseguire manualmente in Supabase; nessuna modifica remota eseguita.
Nel nuovo noleggio giornaliero il rientro è precompilato uguale all'inizio, inclusa
la regola dopo le 16. Se il periodo è ancora di un giorno segue i cambi di inizio;
una data di rientro modificata per una durata maggiore viene mantenuta. Gli
stagionali mantengono la data globale della stagione.
Verificati 652 test backend su PostgreSQL locale (uno saltato), 37 test frontend
mirati e build frontend. Test operativi reali da effettuare dopo la query 042.

3 dicembre 2026 — Precisazione bastoncini: sci e bastoncini NON formano un pack.
Si applica la tariffa singola dello sci con un paio di bastoncini gratuito per
ogni paio di sci, indipendentemente dalle esclusioni manuali dal pack. Il pack
richiede scarponi compatibili. Bastoncini soli o aggiuntivi seguono il loro listino.
Vale per giornalieri e stagionali. Riepilogo, scheda, PDF e proroghe distinguono
«Incluso con gli sci» da «Incluso nel pack»; niente esclusione manuale dei bastoncini.
Necessaria la query 043, da applicare dopo la 042. Nessuna tabella aggiuntiva e
nessuna modifica agli importi dei noleggi già confermati. Nessuna query remota
eseguita dall'assistente. Verificati 658 test backend (uno saltato), 68 test frontend
mirati e build frontend.

3 dicembre 2026 — Riepilogo pack semplificato: tabella condivisa fra nuovi noleggi
giornalieri e stagionali, con un'intestazione per Pack 1, Pack 2 ecc. e un unico
pulsante Sciogli pack per abbinamento. Scioglierlo esclude sia attrezzo sia scarponi,
senza riabbinamenti automatici ad altri articoli. I bastoncini gratuiti restano
vicini agli sci con la dicitura «Gratuiti con gli sci»; gli altri articoli sono
nella sezione Articoli singoli. Ripristina pack automatici azzera esplicitamente
le esclusioni. Prezzi e conferma continuano a usare le query 042/043, senza
migrazioni aggiuntive. Verificati 25 test frontend mirati e build.

3 dicembre 2026 — Unico elenco del materiale nei nuovi noleggi giornalieri e
stagionali: ricerca/codice rimangono sopra, rimozione spostata nella tabella con
pack e prezzi. Le righe rimangono visibili e rimovibili anche senza cliente/date
o durante errori di calcolo. Ogni rimozione del codice 1 decrementa di un solo
paio. Il pulsante Riunisci in pack ripristina tutti gli abbinamenti automatici
dopo uno scioglimento (prima denominato Ripristina pack automatici). Conferma
bloccata finché i prezzi non sono aggiornati; selezione e rimozione disabilitate
durante la conferma. Nessuna nuova query Supabase richiesta.
