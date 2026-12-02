import { CalendarDays, Pencil, Trash2, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

import { apiGet } from '../../lib/api';
import { RentalDeleteDialog } from '../rentals/RentalDeleteDialog';
import { CustomerDialog } from './CustomerDialog';
import { CustomerDocument } from './CustomerDocument';
import { RentalHistoryDialog } from '../rentals/RentalHistoryDialog';
import { historyDate, historyDuration, historyMoney } from '../rentals/rental-history';
import { customerBirthDate, skillLevels, type Customer } from './customer';

type CustomerBookings = {
  customer: Customer; booking_count: number;
  bookings: { id: string; booking_number: number; location_id: string; location_name: string;
    starts_on: string; ends_on: string; total: string | null; paid_amount: string; balance?:string|null; is_legacy?:boolean; legacy_code?:string|null }[];
};

export function CustomerBookingsDialog({ customer, token, onClose, onBookingCountChange, onCustomerSaved }: {
  onCustomerSaved?:(customer:Customer)=>void;
  customer: Customer; token: string; onClose: () => void; onBookingCountChange?: (count: number) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [data, setData] = useState<CustomerBookings | null>(null);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  const [page, setPage] = useState(0);
  const [deleting, setDeleting] = useState<CustomerBookings['bookings'][number] | null>(null);
  const [notice, setNotice] = useState('');
  const [editing,setEditing]=useState(false);
  const [selectedBooking, setSelectedBooking] = useState<CustomerBookings['bookings'][number] | null>(null);
  useEffect(() => { dialog.current?.showModal(); }, []);
  useEffect(() => {
    const controller = new AbortController();
    setData(null); setError(''); setPage(0);
    apiGet<CustomerBookings>(`/customers/${customer.id}/bookings`, token, controller.signal)
      .then((result) => { if (!controller.signal.aborted) setData(result); })
      .catch((cause) => { if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : 'Impossibile caricare le prenotazioni.'); });
    return () => controller.abort();
  }, [token, customer.id, attempt]);
  const nestedOpen=editing||!!deleting||!!selectedBooking;
  const profile = data?.customer || customer;
  const name = [profile.first_name,profile.last_name].filter(Boolean).join(' ').trim() || 'Cliente senza nome';
  const bookings = data?.bookings || [];
  const currentPage = Math.min(page, Math.max(0, Math.ceil(bookings.length / 20) - 1));
  const visible = bookings.slice(currentPage * 20, (currentPage + 1) * 20);
  return <><dialog ref={dialog} className="sale-dialog customer-bookings-dialog" aria-labelledby="customer-bookings-title" onClose={()=>{if(!nestedOpen)onClose();}} onCancel={event=>{if(nestedOpen)event.preventDefault();else onClose();}} onClick={(event) => {
    if (nestedOpen || event.target !== event.currentTarget) return;
    const rect = event.currentTarget.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) onClose();
  }}>
    <div className="sale-dialog-header"><div><p className="sale-dialog-eyebrow">Scheda cliente</p><h2 id="customer-bookings-title">{name}</h2></div><div className="sales-row-actions"><button type="button" className="sales-button" disabled={nestedOpen||!data} onClick={()=>setEditing(true)}><Pencil size={16} aria-hidden="true"/>Modifica</button><button type="button" className="icon-button" aria-label="Chiudi prenotazioni cliente" autoFocus disabled={nestedOpen} onClick={onClose}><X size={20} aria-hidden="true" /></button></div></div>
    <div className="sale-dialog-body">
      <dl className="customer-profile-contacts"><div><dt>Telefono</dt><dd>{profile.phone||'—'}</dd></div><div><dt>Email</dt><dd>{profile.email||'—'}</dd></div></dl>
      <section className="sale-detail-section" aria-label="Storico prenotazioni">
        <h3>Prenotazioni</h3>
        {notice && <p className="customer-action-notice" role="status">{notice}</p>}
      {error ? <div className="rentals-empty"><p className="auth-error" role="alert">{error}</p><button type="button" className="sales-button" onClick={() => setAttempt((value) => value + 1)}>Riprova prenotazioni</button></div> : !data ? <p role="status">Caricamento prenotazioni…</p> : <>
        <div className="customer-bookings-summary"><CalendarDays size={22} aria-hidden="true" /><strong role="status">{data.booking_count} {data.booking_count === 1 ? 'prenotazione' : 'prenotazioni'}</strong><span>Dalla più recente alla più vecchia</span></div>
        <div className="rentals-table-scroll" role="region" aria-label="Prenotazioni del cliente, scorrimento orizzontale" tabIndex={0}><table className="rentals-table"><caption className="sr-only">Prenotazioni in ordine di data di inizio decrescente, con totale, pagato e residuo</caption><thead><tr><th scope="col">Noleggio</th><th scope="col">Data inizio</th><th scope="col">Data fine</th><th scope="col">Durata</th><th scope="col">Sede</th><th scope="col">Totale</th><th scope="col">Pagato</th><th scope="col">Residuo</th><th scope="col">Azioni</th></tr></thead><tbody>
          {visible.map((booking) => <tr key={booking.id} className="inventory-clickable-row" onClick={(event) => { if (!(event.target as HTMLElement).closest('button,a')) setSelectedBooking(booking); }}><th scope="row"><button type="button" className="sale-id-link" aria-haspopup="dialog" aria-label={`Apri noleggio ${booking.is_legacy ? booking.legacy_code : booking.booking_number}`} onClick={() => setSelectedBooking(booking)}>{booking.is_legacy?`Cod. ${booking.legacy_code}`:`N° ${booking.booking_number}`}</button>{booking.is_legacy&&<span className="rental-secondary">Storico importato</span>}</th><td>{historyDate(booking.starts_on)}</td><td>{historyDate(booking.ends_on)}</td><td>{historyDuration(booking.starts_on, booking.ends_on)}</td><td>{booking.location_name}</td><td>{historyMoney(booking.total)}</td><td>{historyMoney(booking.paid_amount)}</td><td className="customer-booking-balance">{historyMoney(booking.balance??null)}</td><td><button type="button" className="icon-button customer-delete-button" title="Elimina prenotazione" aria-label={`Elimina prenotazione ${booking.is_legacy ? booking.legacy_code : booking.booking_number}`} onClick={() => setDeleting(booking)}><Trash2 size={16} aria-hidden="true" /></button></td></tr>)}
          {bookings.length === 0 && <tr><td colSpan={9}><div className="rentals-empty"><h3>Nessuna prenotazione registrata per questo cliente</h3></div></td></tr>}
        </tbody></table></div>
        {bookings.length > 20 && <div className="rental-equipment-pagination"><span>{currentPage * 20 + 1}–{Math.min((currentPage + 1) * 20, bookings.length)} di {bookings.length}</span><div><button type="button" className="sales-button" disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)}>Precedenti</button><button type="button" className="sales-button" disabled={(currentPage + 1) * 20 >= bookings.length} onClick={() => setPage(currentPage + 1)}>Successivi</button></div></div>}
        <p className="rental-form-hint">Il conteggio comprende le prenotazioni registrate nelle sedi a cui hai accesso.</p>
      </>}
      </section>
      <details className="rental-detail-fold customer-profile-fold"><summary>Altri dati personali</summary><dl className="sale-details-grid">
        {[
          ['Data di nascita',customerBirthDate(profile.birth_date)],
          ['Livello',profile.skill_level?skillLevels[profile.skill_level]:null],
          ['Lingua',profile.language],['Paese',profile.country_code],
        ].map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value||'—'}</dd></div>)}
      </dl></details>
      <details className="rental-detail-fold customer-profile-fold"><summary>Note cliente</summary><p className="history-notes">{profile.notes||'Nessuna nota per questo cliente.'}</p></details>
      <CustomerDocument customerId={customer.id} token={token} minimal/>
    </div>
    <div className="sale-dialog-footer"><button type="button" className="sales-button" disabled={nestedOpen} onClick={onClose}>Chiudi</button></div>
  </dialog>
    {editing&&<CustomerDialog customer={profile} mode="edit" token={token} onClose={()=>setEditing(false)} onDeleted={onClose} onSaved={updated=>{
      setData(current=>current?{...current,customer:{...current.customer,...updated}}:current);
      onCustomerSaved?.(updated);setEditing(false);setNotice('Cliente aggiornato.');
    }}/>}
    {deleting && <RentalDeleteDialog booking={{ ...deleting, customer: profile }} locationId={deleting.location_id} token={token} onClose={() => setDeleting(null)} onDeleted={id => {
      const remaining = data?.bookings.filter(booking => booking.id !== id) || [];
      setData(current => current ? { ...current, bookings: remaining, booking_count: remaining.length } : null);
      onBookingCountChange?.(remaining.length); setDeleting(null); setNotice('Prenotazione eliminata.');
      setSelectedBooking(current => current?.id === id ? null : current);
    }} />}
    {selectedBooking && <RentalHistoryDialog key={selectedBooking.id} id={selectedBooking.id} locationId={selectedBooking.location_id} locationName={selectedBooking.location_name} token={token} onClose={() => setSelectedBooking(null)} />}
  </>;
}
