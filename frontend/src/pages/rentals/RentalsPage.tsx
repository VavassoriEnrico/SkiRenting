import { currentRentalFilters, matchesCurrentRental } from './current-rentals';
import type { CurrentRentalFilter } from './current-rentals';
import { todayInRome } from '../returns/returns';
import { RentalSummaryDialog } from './RentalSummaryDialog';
import { CalendarCheck, CalendarDays, Eye, Search, Trash2, Wallet, X, Download } from 'lucide-react';
import { useEffect, useState } from 'react';

import { useAuth } from '../../auth/AuthProvider';
import { StatCard } from '../../components/ui/StatCard';
import { apiGet } from '../../lib/api';
import { normalizeCustomerText } from '../customers/customer';
import { ReturnPaymentDialog } from '../returns/ReturnPaymentDialog';
import { RentalHistoryDialog } from './RentalHistoryDialog';
import { RentalDeleteDialog } from './RentalDeleteDialog';
import { historyDate, historyMoney, historyStatuses, historyStatus, rentalIsPaid } from './rental-history';
import type { HistoryBooking, HistoryDisplayStatus } from './rental-history';

type RentalView = 'all' | 'current' | 'history';

export function RentalsPage({ view = 'all', seasonId, seasonName, rentalKind='daily' }: { view?: RentalView; seasonId?:string; seasonName?:string; rentalKind?:'all'|'daily' }) {
  const { session, location } = useAuth();
  return session && location ? <RentalHistory key={`${view}:${seasonId}:${location.id}:${session.access_token}`} rentalKind={rentalKind} view={view} seasonId={seasonId} seasonName={seasonName} token={session.access_token} locationId={location.id} locationName={location.name} /> : <p role="status">Seleziona una sede per consultare i noleggi.</p>;
}

function RentalHistory({ token, locationId, locationName, view, seasonId, seasonName, rentalKind }: { token: string; locationId: string; locationName: string; view: RentalView; seasonId?:string; seasonName?:string; rentalKind:'all'|'daily' }) {
  const isSeasonal = !!seasonId;
  const includeLegacy = !isSeasonal && view==='history' && rentalKind==='all';
  const [bookings, setBookings] = useState<HistoryBooking[] | null>(null);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  const [query, setQuery] = useState('');
  const [today,setToday]=useState(todayInRome);
  const [currentFilter,setCurrentFilter]=useState<CurrentRentalFilter>('all');
  useEffect(()=>{
    const update=()=>setToday(todayInRome());
    const timer=window.setInterval(update,60_000);
    window.addEventListener('focus',update);
    return ()=>{window.clearInterval(timer);window.removeEventListener('focus',update);};
  },[]);
  const [status, setStatus] = useState<HistoryDisplayStatus | ''>('');
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [page, setPage] = useState(0);
  const [paying, setPaying] = useState<HistoryBooking | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [deleting, setDeleting] = useState<HistoryBooking | null>(null);
  const [summaryOpen,setSummaryOpen]=useState(false);
  const [notice, setNotice] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    setError(''); setBookings(null);
    apiGet<HistoryBooking[]>(isSeasonal?`/locations/${locationId}/seasonal-bookings?season_id=${seasonId}`:`/locations/${locationId}/rental-bookings?scope=all${includeLegacy?'&include_legacy=true':''}`, token, controller.signal)
      .then((result) => { if (!controller.signal.aborted) setBookings(result); })
      .catch((cause) => { if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : 'Impossibile caricare i noleggi.'); });
    return () => controller.abort();
  }, [token, locationId, attempt, view, seasonId, isSeasonal, includeLegacy, today]);

  const terms = normalizeCustomerText(query).trim().split(/\s+/);
  const invalidPeriod = !!(from && to && to < from);
  const isClosed = (booking: HistoryBooking) => ['completed', 'awaiting_payment', 'cancelled', 'imported'].includes(historyStatus(booking));
  const scopedBookings = (bookings || []).filter(booking => (rentalKind==='all' || isSeasonal || (!booking.is_legacy && booking.rental_kind !== 'seasonal'))
    && (view === 'all' || (view === 'history' ? isClosed(booking) : matchesCurrentRental(booking,today))));
  const statusOptions = Object.entries(historyStatuses).filter(([value]) => view === 'all' || (view === 'history' ? ['completed','awaiting_payment','cancelled','imported'].includes(value) : ['confirmed','preparing','active'].includes(value)));
  const filtered = scopedBookings.filter((booking) => {
    const text = normalizeCustomerText([booking.booking_number, booking.customer.first_name, booking.customer.last_name, booking.customer.email, booking.customer.phone].join(' '));
    const phone = (booking.customer.phone || '').replace(/\D/g, '');
    return !invalidPeriod && (view!=='current'||matchesCurrentRental(booking,today,currentFilter)) && (!status || historyStatus(booking) === status) && (!from || booking.ends_on >= from) && (!to || booking.starts_on <= to)
      && terms.every((term) => text.includes(term) || (/^[+\d().-]+$/.test(term) && term.replace(/\D/g, '').length > 0 && phone.includes(term.replace(/\D/g, ''))));
  });
  const currentPage = Math.min(page, Math.max(0, Math.ceil(filtered.length / 20) - 1));
  const visible = filtered.slice(currentPage * 20, (currentPage + 1) * 20);
  const hasFilters = !!(query || status || from || to || currentFilter!=='all');
  function reset() { setCurrentFilter('all');setQuery(''); setStatus(''); setFrom(''); setTo(''); setPage(0); }

  return <div className="dashboard-page rentals-page">
    <div className="dashboard-heading"><div><div className="page-heading"><span className="heading-icon"><CalendarDays size={21} aria-hidden="true" /></span><h1>{isSeasonal ? (view === 'history' ? 'Storico noleggi stagionali' : 'Noleggi stagionali attuali') : view === 'current' ? 'Noleggi attuali' : view === 'history' ? 'Storico noleggi' : 'Storico noleggi'}</h1></div><p className="page-description">{isSeasonal ? `Stagione ${seasonName} · Noleggi stagionali ${view === 'history' ? 'conclusi, da saldare e annullati' : 'iniziati oggi, ancora fuori e rientrati oggi'} di ${locationName}.` : view === 'current' ? `Noleggi iniziati oggi, ancora fuori e rientrati oggi di ${locationName}.` : view === 'history' ? `Noleggi conclusi, da saldare e annullati di ${locationName}.` : `Tutti i noleggi di ${locationName}, dalle prenotazioni ai noleggi conclusi.`}</p></div><button className="sales-button" type="button" onClick={() => setAttempt((value) => value + 1)}>Aggiorna</button></div>
    <div className="sales-page-actions"><button className="sales-button" type="button" onClick={()=>setSummaryOpen(true)}><Download size={16}/>Scarica riepilogo PDF</button></div>
    {view==='history'&&rentalKind==='all'&&bookings?.some(booking=>booking.is_legacy)&&<p className="rental-inventory-notice">I noleggi storici sono importati come interamente saldati, con gli importi originali del CSV. Data e metodo di pagamento e formula pack restano non indicati quando assenti nel file.</p>}
    {notice && <p className="customer-action-notice" role="status">{notice}</p>}
    {view==='current'&&<div className="page-mode-switch category-filters" role="group" aria-label="Situazione dei noleggi"><div className="sr-only">Filtra i noleggi attuali</div>{currentRentalFilters.map(([value,label])=><button key={value} type="button" className={`category-filter${currentFilter===value?' is-selected':''}`} aria-pressed={currentFilter===value} onClick={()=>{setCurrentFilter(value);setPage(0);}}>{label}</button>)}</div>}
    {bookings && <section className="stats-section tone-indigo rentals-summary" aria-label="Riepilogo dei noleggi filtrati"><div className="stats-grid"><StatCard label="Noleggi" value={String(filtered.length)} detail="Nella selezione corrente" icon={CalendarDays} /><StatCard label="Completati" value={String(filtered.filter((booking) => historyStatus(booking) === 'completed').length)} detail="Materiale restituito e saldo completato" icon={CalendarCheck} /><StatCard label="Ancora da saldare" value={String(filtered.filter((booking) => booking.status !== 'cancelled' && Number(booking.balance) > 0).length)} detail="Noleggi con un importo residuo da pagare" icon={Wallet} /></div></section>}
    <section className="rentals-panel" aria-labelledby="history-list-title"><div className="rentals-panel-heading"><h2 id="history-list-title">Elenco noleggi</h2>{bookings && <span className="rentals-count" role="status">{filtered.length} di {scopedBookings.length}</span>}</div>
      <div className="rentals-filters history-filters"><div className="rental-search"><Search size={17} aria-hidden="true" /><label className="sr-only" htmlFor="rental-history-search">Cerca cliente, email, telefono o numero noleggio</label><input id="rental-history-search" type="search" placeholder="Cliente, email, telefono o numero…" value={query} onChange={(event) => { setQuery(event.target.value); setPage(0); }} /></div>{view!=='current'&&<label className="period-select"><span className="sr-only">Stato noleggio</span><select value={status} onChange={(event) => { setStatus(event.target.value as HistoryDisplayStatus | ''); setPage(0); }}><option value="">Tutti gli stati</option>{statusOptions.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>}<label className="history-date-filter">Dal<input type="date" value={from} onChange={(event) => { setFrom(event.target.value); setPage(0); }} /></label><label className="history-date-filter">Al<input type="date" min={from || undefined} value={to} onChange={(event) => { setTo(event.target.value); setPage(0); }} /></label>{hasFilters && <button className="reset-filters" type="button" onClick={reset}><X size={14} aria-hidden="true" />Azzera filtri</button>}</div>
      {invalidPeriod && <p className="auth-error hotels-error" role="alert">La fine del filtro non può precedere l’inizio.</p>}
      {error ? <div className="rentals-empty"><p className="auth-error" role="alert">{error}</p><button type="button" onClick={() => setAttempt((value) => value + 1)}>Riprova</button></div> : !bookings ? <div className="rentals-empty" role="status">Caricamento noleggi…</div> : <>
        <div className="rentals-table-scroll" role="region" aria-label="Elenco noleggi della sede" tabIndex={0}><table className="rentals-table history-bookings-table"><caption className="sr-only">Noleggi della sede attiva con prezzi e pagamenti registrati</caption><thead><tr><th scope="col">Numero</th><th scope="col">Cliente</th><th scope="col">Periodo</th><th scope="col">Stato</th><th scope="col">Articoli</th><th scope="col">Formula</th><th scope="col">Totale</th><th scope="col">Pagato</th><th scope="col">Residuo</th><th scope="col" className="rental-actions-cell">Azioni</th></tr></thead><tbody>
          {visible.map((booking) => <tr className="inventory-clickable-row" key={booking.id} onClick={(event) => { if (!(event.target as HTMLElement).closest('button')) setSelectedId(booking.id); }}><th scope="row">{booking.is_legacy?`Cod. ${booking.legacy_code}`:`N° ${booking.booking_number}`}{booking.is_legacy&&<span className="rental-secondary">Storico importato</span>}{booking.rental_kind==='seasonal'&&<span className="rental-secondary">Stagionale</span>}</th><td><span className="rental-primary">{booking.customer.first_name} {booking.customer.last_name}</span><span className="rental-secondary">{booking.customer.email || booking.customer.phone || '—'}</span></td><td><span className="rental-primary">{historyDate(booking.starts_on)}</span><span className="rental-secondary">al {historyDate(booking.ends_on)}</span></td><td><span className={`rental-status history-status-${rentalIsPaid(booking)?'completed':'awaiting_payment'}`}>{rentalIsPaid(booking)?'Saldato':'Da saldare'}</span></td><td>{booking.item_count}</td><td>{booking.is_legacy?'Non indicata':booking.rental_formula==='mixed'?'Pack + singoli':booking.rental_formula==='pack'?'Pack':'Singolo'}</td><td>{historyMoney(booking.total)}</td><td>{historyMoney(booking.paid_amount)}{booking.is_legacy&&<span className="rental-secondary">Importo dal CSV</span>}</td><td>{historyMoney(booking.balance)}</td><td className="rental-actions-cell"><div className="sales-row-actions"><button className="icon-button" type="button" aria-label={`Apri noleggio ${booking.booking_number}`} aria-haspopup="dialog" onClick={() => setSelectedId(booking.id)}><Eye size={17} aria-hidden="true" /></button>{historyStatus(booking) === 'awaiting_payment' && <button className="sales-button" type="button" aria-label={`Registra pagamento noleggio ${booking.booking_number}`} onClick={() => { setSelectedId(null); setPaying(booking); }}>Registra pagamento</button>}<button type="button" className="icon-button customer-delete-button" title="Elimina prenotazione" aria-label={`Elimina prenotazione ${booking.booking_number}`} onClick={() => {setNotice('');setSelectedId(null);setDeleting(booking);}}><Trash2 size={16} aria-hidden="true" /></button></div></td></tr>)}
          {filtered.length === 0 && <tr><td colSpan={10}><div className="rentals-empty"><Search size={25} aria-hidden="true" /><h3>{bookings.length === 0 ? 'Nessun noleggio registrato in questa sede' : 'Nessun noleggio corrisponde ai filtri'}</h3>{hasFilters && <button type="button" onClick={reset}>Azzera filtri</button>}</div></td></tr>}
        </tbody></table></div>
        <div className="rental-equipment-pagination history-pagination"><span>{filtered.length ? `${currentPage * 20 + 1}–${Math.min((currentPage + 1) * 20, filtered.length)} di ${filtered.length}` : '0 noleggi'}</span><div><button className="sales-button" type="button" disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)}>Precedenti</button><button className="sales-button" type="button" disabled={(currentPage + 1) * 20 >= filtered.length} onClick={() => setPage(currentPage + 1)}>Successivi</button></div></div>
      </>}
    </section>
    {summaryOpen&&<RentalSummaryDialog token={token} locationId={locationId} locationName={locationName} scope={{view,kind:isSeasonal?'seasonal':rentalKind,seasonId,seasonName}} onClose={()=>setSummaryOpen(false)}/>}
    {deleting && <RentalDeleteDialog key={deleting.id} booking={deleting} locationId={locationId} token={token} onClose={()=>setDeleting(null)} onDeleted={id=>{
      setBookings(current=>current?.filter(booking=>booking.id!==id)||null);setDeleting(null);setNotice('Prenotazione eliminata.');
    }}/>}
    {paying && <ReturnPaymentDialog key={paying.id} booking={paying} token={token} locationId={locationId} onClose={() => setPaying(null)} onSaved={(booking) => {
      setPaying(null);
      setBookings((current) => current?.map((row) => row.id === booking.id ? booking : row) || null);
      setSelectedId(booking.id);
    }} />}
    {selectedId && <RentalHistoryDialog allowExtension={view!=='history'} onUpdated={updated=>{setBookings(current=>current?.map(row=>row.id===updated.id?updated:row)||null);setNotice('Noleggio aggiornato.');}} key={selectedId} id={selectedId} token={token} locationId={locationId} locationName={locationName} onClose={() => setSelectedId(null)} onPay={(booking) => { setSelectedId(null); setPaying(booking); }} />}
  </div>;
}
