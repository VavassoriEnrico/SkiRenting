import { CalendarCheck, Clock, RotateCcw, Search, Wallet, X } from 'lucide-react';
import { useEffect, useState } from 'react';

import { useAuth } from '../../auth/AuthProvider';
import { StatCard } from '../../components/ui/StatCard';
import { apiGet } from '../../lib/api';
import { normalizeCustomerText } from '../customers/customer';
import { historyDate, historyMoney } from '../rentals/rental-history';
import { ReturnPaymentDialog } from './ReturnPaymentDialog';
import { ReturnRegistrationDialog } from './ReturnRegistrationDialog';
import { ReturnBookingsSection } from './ReturnBookingsSection';
import { ReturnDetailsDialog } from './ReturnDetailsDialog';
import { pendingItems, todayInRome, returnState } from './returns';
import type { ReturnBooking, TodayReturns } from './returns';

export function ReturnsPage() {
  const { session, location } = useAuth();
  const [day, setDay] = useState(todayInRome);
  useEffect(() => {
    const updateDay = () => setDay(todayInRome());
    const timer = window.setInterval(updateDay, 60_000);
    window.addEventListener('focus', updateDay);
    return () => { window.clearInterval(timer); window.removeEventListener('focus', updateDay); };
  }, []);
  return session && location
    ? <TodayReturnsPage key={`${location.id}:${session.access_token}:${day}`} token={session.access_token} locationId={location.id} locationName={location.name} />
    : <p role="status">Seleziona una sede per consultare i rientri.</p>;
}

function TodayReturnsPage({ token, locationId, locationName }: { token: string; locationId: string; locationName: string }) {
  const [data, setData] = useState<TodayReturns | null>(null);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  const [query, setQuery] = useState('');
  const [activeColor,setActiveColor]=useState<'red'|'yellow'|'green'>('red');
  const [selected, setSelected] = useState<ReturnBooking | null>(null);
  const [paying, setPaying] = useState<ReturnBooking | null>(null);
  const [registering, setRegistering] = useState(false);
  const [registerBooking, setRegisterBooking] = useState<ReturnBooking|null>(null);
  useEffect(() => {
    const controller = new AbortController();
    setData(null); setError('');
    apiGet<TodayReturns>(`/locations/${locationId}/rental-returns`, token, controller.signal)
      .then((result) => { if (!controller.signal.aborted) setData(result); })
      .catch((cause) => { if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : 'Impossibile caricare i rientri.'); });
    return () => controller.abort();
  }, [token, locationId, attempt]);
  const bookings = data?.bookings || [];
  const terms = normalizeCustomerText(query).trim().split(/\s+/);
  const visible = bookings.filter((booking) => {
    const text = normalizeCustomerText([booking.booking_number, booking.customer.first_name, booking.customer.last_name,
      booking.customer.email, booking.customer.phone, ...booking.items.flatMap((item) => [item.code_snapshot, item.brand_snapshot, item.model_snapshot])].join(' '));
    const phone = (booking.customer.phone || '').replace(/\D/g, '');
    return terms.every((term) => text.includes(term) || (/^[+\d().-]+$/.test(term) && term.replace(/\D/g, '').length > 0 && phone.includes(term.replace(/\D/g, ''))));
  });
  const pending=bookings.filter(booking=>pendingItems(booking)>0);
  const unpaid=bookings.filter(booking=>returnState(booking).color==='yellow');
  const overdue=pending.filter(booking=>booking.ends_on<(data?.due_on||''));
  const groups = [
    { color: 'red', label:'Da restituire', title: 'Materiale ancora da restituire' },
    { color: 'yellow', label:'Da saldare', title: 'Tutto rientrato, da saldare' },
    { color: 'green', label:'Completati', title: 'Completati' },
  ] as const;
  const activeGroup=groups.find(group=>group.color===activeColor)!;
  const activeBookings=visible.filter(booking=>returnState(booking).color===activeColor);

  return <div className="dashboard-page returns-page">
    <div className="dashboard-heading"><div><div className="page-heading"><span className="heading-icon"><RotateCcw size={21} aria-hidden="true" /></span><h1>Rientri</h1></div><p className="page-description">Riconsegne di oggi, materiale in ritardo e saldi aperti di {locationName}.</p></div><div className="sales-page-actions"><button type="button" className="sales-button" onClick={() => setAttempt((value) => value + 1)}>Aggiorna</button><button type="button" className="sales-button sales-button-primary" onClick={() => { setSelected(null); setRegistering(true); }}>Registra rientro</button></div></div>
    {data && <>
      <p className="returns-reference-date">Situazione al <strong>{historyDate(data.due_on)}</strong></p>
      <section className="stats-section tone-indigo rentals-summary" aria-label="Riepilogo rientri"><div className="stats-grid">
        <StatCard label="Da restituire" value={String(pending.length)} detail={`${pending.reduce((sum,booking)=>sum+pendingItems(booking),0)} articoli ancora fuori`} icon={CalendarCheck} />
        <StatCard label="In ritardo" value={String(overdue.length)} detail="Noleggi scaduti con materiale ancora fuori" icon={Clock} />
        <StatCard label="Da saldare" value={String(unpaid.length)} detail={`${historyMoney(String(unpaid.reduce((sum,booking)=>sum+Number(booking.balance),0)))} di saldo dopo il rientro`} icon={Wallet} />
      </div></section>
    </>}
    <div className="category-filters return-filters" role="group" aria-label="Stato dei rientri">{groups.map(group=><button key={group.color} type="button" className={`category-filter${activeColor===group.color?' is-selected':''}`} aria-label={group.label} aria-pressed={activeColor===group.color} onClick={()=>setActiveColor(group.color)}>{group.label}<span aria-hidden="true">{visible.filter(booking=>returnState(booking).color===group.color).length}</span></button>)}</div>
    <section className="rentals-panel returns-toolbar" aria-labelledby="returns-title">
      <div className="rentals-panel-heading"><h2 id="returns-title">Cerca un noleggio</h2>{data && <span className="rentals-count" role="status">{activeBookings.length} di {bookings.length}</span>}</div>
      <div className="rentals-filters"><div className="rental-search"><Search size={17} aria-hidden="true" /><label className="sr-only" htmlFor="returns-search">Cerca cliente, email, telefono, numero noleggio o materiale</label><input id="returns-search" type="search" placeholder="Cliente, noleggio o codice materiale…" value={query} onChange={(event) => setQuery(event.target.value)} /></div>{query && <button className="reset-filters" type="button" onClick={() => setQuery('')}><X size={14} aria-hidden="true" />Azzera ricerca</button>}</div>
      {error ? <div className="rentals-empty"><p className="auth-error" role="alert">{error}</p><button type="button" onClick={() => setAttempt((value) => value + 1)}>Riprova</button></div> : !data ? <p className="rentals-empty" role="status">Caricamento rientri…</p> : <>
        {visible.length === 0 && <div className="rentals-empty"><Search size={25} aria-hidden="true" /><h3>{bookings.length ? 'Nessun rientro corrisponde alla ricerca' : 'Nessun rientro o saldo da gestire'}</h3></div>}

      </>}
    </section>
    {data && !error && <ReturnBookingsSection key={`${activeColor}:${query}`} {...activeGroup} dueOn={data.due_on} onRegister={booking=>{setRegisterBooking(booking);setRegistering(true);}} bookings={activeBookings} onSelect={setSelected} onPay={(booking) => { setSelected(null); setPaying(booking); }} />}
    {paying && <ReturnPaymentDialog key={paying.id} booking={paying} token={token} locationId={locationId} onClose={() => setPaying(null)} onSaved={(booking) => { setActiveColor(returnState(booking).color);setPaying(null); setSelected(booking); setAttempt((value) => value + 1); }} />}
    {registering && <ReturnRegistrationDialog token={token} locationId={locationId} initialBooking={registerBooking} onClose={() => {setRegistering(false);setRegisterBooking(null);}} onSaved={(booking) => { setActiveColor(returnState(booking).color);setAttempt((value) => value + 1); }} />}
    {selected && <ReturnDetailsDialog key={selected.id} booking={selected} onClose={() => setSelected(null)} onPay={() => { setPaying(selected); setSelected(null); }} onRegister={() => { setRegisterBooking(selected); setSelected(null); setRegistering(true); }} />}
  </div>;
}
