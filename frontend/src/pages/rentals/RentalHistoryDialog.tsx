import { RentalExtensionDialog } from './RentalExtensionDialog';
import { canExtendRental } from './rental-extension';
import { RentalDocumentButton } from '../documents/RentalDocumentButton';
import { X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

import { useAuth } from '../../auth/AuthProvider';
import { apiGet } from '../../lib/api';
import { customerBirthDate, skillLevels } from '../customers/customer';
import { historyDate, historyDuration, historyMoney, historyStatuses, historyTime, historyStatus } from './rental-history';
import type { HistoryDetails, HistoryBooking } from './rental-history';
import { seasonalPackRows } from '../seasonal/seasonal-packs';

export function RentalHistoryDialog({ id, locationId, locationName, token, onClose, onPay, allowExtension=false, onUpdated }: {
  id: string; locationId: string; locationName: string; token: string; onClose: () => void; onPay?: (booking: HistoryBooking) => void; allowExtension?:boolean; onUpdated?:(booking:HistoryDetails)=>void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [data, setData] = useState<HistoryDetails | null>(null);
  const [error, setError] = useState('');
  const [extending,setExtending]=useState(false);
  const [attempt, setAttempt] = useState(0);
  const { operator } = useAuth();
  const operatorName = (id: string | null) => operator?.profile.id === id ? operator.profile.name : id || 'Non indicato';
  const itemRows = seasonalPackRows((data?.items || []).map(item => ({ item, id: item.code_snapshot==='1'?item.id:(item.rental_inventory_id||item.id), pricing: item.seasonal_pricing, mainId: item.seasonal_pack_main_id })));
  useEffect(() => { dialog.current?.showModal(); }, []);
  useEffect(() => {
    const controller = new AbortController();
    setError(''); setData(null);
    apiGet<HistoryDetails>(`/locations/${locationId}/rental-bookings/${id}`, token, controller.signal)
      .then((result) => { if (!controller.signal.aborted) setData(result); })
      .catch((cause) => { if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : 'Impossibile aprire il noleggio.'); });
    return () => controller.abort();
  }, [id, locationId, token, attempt]);

  return <dialog ref={dialog} className="sale-dialog rental-history-dialog" aria-labelledby="rental-history-title" onClose={()=>{if(!extending)onClose();}} onCancel={event=>{if(extending)event.preventDefault();else onClose();}} onClick={(event) => {
    if (extending || event.target !== event.currentTarget) return;
    const rect = event.currentTarget.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) onClose();
  }}>
    <div className="sale-dialog-header"><div><p className="sale-dialog-eyebrow">{locationName} · Scheda noleggio</p><h2 id="rental-history-title">{data ? data.is_legacy?`Noleggio importato · ${data.legacy_code}`:`Noleggio ${data.rental_kind==='seasonal'?'stagionale ':''}n. ${data.booking_number}` : 'Dettaglio noleggio'}</h2>{data && <p className="page-description">{historyDate(data.starts_on)} – {historyDate(data.ends_on)} · <span className={`rental-status history-status-${historyStatus(data)}`}>{historyStatuses[historyStatus(data)]}</span></p>}</div><button className="icon-button" type="button" aria-label="Chiudi dettaglio noleggio" disabled={extending} onClick={onClose} autoFocus><X size={20} aria-hidden="true" /></button></div>
    <div className="sale-dialog-body">
      {error ? <div className="auth-error" role="alert">{error}<div><button type="button" className="sales-button" onClick={() => setAttempt((value) => value + 1)}>Riprova dettaglio</button></div></div> : !data ? <p role="status">Caricamento dettaglio…</p> : <>
        {data.is_legacy&&<p className="rental-inventory-notice">Storico importato come interamente saldato, con gli importi originali del CSV. Data e metodo del pagamento non sono indicati. {!data.customer_id&&'Anagrafica da associare: sono presenti clienti con dati identici.'}</p>}
        <section className="sale-detail-section" aria-labelledby="history-period-title"><h3 id="history-period-title">Periodo del noleggio</h3><dl className="sale-details-grid"><div><dt>Data inizio</dt><dd>{historyDate(data.starts_on)}</dd></div><div><dt>Data fine</dt><dd>{historyDate(data.ends_on)}</dd></div><div><dt>Durata</dt><dd>{historyDuration(data.starts_on, data.ends_on)}</dd></div></dl></section>
        <section className="sale-detail-section" aria-labelledby="history-customer-title"><h3 id="history-customer-title">Cliente</h3><dl className="sale-details-grid"><div><dt>Nome e cognome</dt><dd>{data.customer.first_name} {data.customer.last_name}</dd></div><div><dt>Email</dt><dd>{data.customer.email || '—'}</dd></div><div><dt>Cellulare</dt><dd>{data.customer.phone || '—'}</dd></div><div><dt>Albergo del soggiorno</dt><dd>{data.is_legacy?(data.legacy_hotel_name||'Non indicato nel CSV'):(data.hotel?.name || 'Nessun albergo')}</dd></div>{data.customer.birth_date && <div><dt>Data di nascita</dt><dd>{customerBirthDate(data.customer.birth_date)}</dd></div>}{data.customer.skill_level && <div><dt>Livello</dt><dd>{skillLevels[data.customer.skill_level]}</dd></div>}{data.customer.language && <div><dt>Lingua</dt><dd>{data.customer.language}</dd></div>}{data.customer.country_code && <div><dt>Paese</dt><dd>{data.customer.country_code}</dd></div>}</dl>{data.customer.notes && <div className="rental-booking-notes"><h3>Note cliente</h3><p>{data.customer.notes}</p></div>}</section>
        <section className="sale-detail-section" aria-labelledby="history-notes-title"><h3 id="history-notes-title">Note prenotazione</h3><p className="history-notes">{data.notes || 'Nessuna nota per questo noleggio.'}</p></section>
        <section className="sale-detail-section" aria-labelledby="history-material-title"><h3 id="history-material-title">Materiale assegnato ({data.items.length})</h3><div className="rentals-table-scroll" role="region" aria-label="Materiale del noleggio" tabIndex={0}><table className="rentals-table history-items-table"><thead><tr><th scope="col">Codice</th><th scope="col">Marca / modello</th><th scope="col">Misura</th><th scope="col">Formula</th>{data.rental_kind!=='seasonal'&&<th scope="col">€/giorno</th>}<th scope="col">{data.is_legacy?'Pagato (CSV)':'Importo'}</th><th scope="col">Consegna</th><th scope="col">Rientro</th></tr></thead><tbody>
          {itemRows.map(({item,formula}) => <tr key={item.id}><th scope="row" className="unit-code">{item.code_snapshot}</th><td><span className="rental-primary">{item.brand_snapshot}</span><span className="rental-secondary">{item.model_snapshot}</span></td><td>{item.size_snapshot || '—'}</td><td>{data.is_legacy?'Non indicata':formula}</td>{data.rental_kind!=='seasonal'&&<td>{historyMoney(item.daily_price)}</td>}<td>{historyMoney(data.is_legacy?(item.legacy_reported_paid_amount??null):item.amount)}</td><td>{data.is_legacy?historyDate(data.starts_on):historyTime(item.delivered_at)}</td><td>{data.is_legacy?(item.legacy_returned_on?historyDate(item.legacy_returned_on):'Non indicato'):historyTime(item.returned_at)}</td></tr>)}
          {data.items.length === 0 && <tr><td colSpan={data.rental_kind==='seasonal'?7:8}>Nessun articolo registrato.</td></tr>}
        </tbody></table></div></section>
        <section className="sale-detail-section" aria-labelledby="history-payments-title"><h3 id="history-payments-title">Pagamenti registrati</h3><div className="rentals-table-scroll" role="region" aria-label="Pagamenti del noleggio" tabIndex={0}><table className="rentals-table history-payments-table"><thead><tr><th scope="col">Data e ora pagamento</th><th scope="col">Metodo</th><th scope="col">Importo</th><th scope="col">Note</th><th scope="col">Operatore</th></tr></thead><tbody>
          {data.payments.map((payment) => <tr key={payment.id}><th scope="row"><span className="rental-primary">{historyTime(payment.paid_at)}</span><span className="rental-secondary">Registrato: {historyTime(payment.created_at)}</span></th><td>{payment.payment_method}</td><td>{historyMoney(payment.amount)}</td><td className="history-notes">{payment.notes || '—'}</td><td className="history-reference">{operatorName(payment.created_by)}</td></tr>)}
          {data.payments.length === 0 && <tr><td colSpan={5}>{data.is_legacy?'Il CSV non specifica data e metodo dei pagamenti; gli importi riportati sono visibili sopra.':'Nessun pagamento registrato.'}</td></tr>}
        </tbody></table></div></section>
        <dl className="rental-recap-totals">{data.promotion_name && <div><dt>Promozione applicata</dt><dd>{data.promotion_name}</dd></div>}{!data.is_legacy&&<><div><dt>Subtotale materiale</dt><dd>{historyMoney(data.subtotal)}</dd></div><div><dt>Sconto applicato ({Number(data.discount_percent).toLocaleString('it-IT')}%)</dt><dd>{historyMoney(data.discount_amount)}</dd></div></>}<div><dt>Totale noleggio</dt><dd>{historyMoney(data.total)}</dd></div><div><dt>Pagato</dt><dd>{historyMoney(data.paid_amount)}</dd></div><div className="rental-recap-total"><dt>Residuo</dt><dd>{historyMoney(data.balance)}</dd></div></dl>
        <details className="history-metadata"><summary>Informazioni di registrazione</summary><dl className="sale-details-grid"><div><dt>ID prenotazione</dt><dd>{data.id}</dd></div><div><dt>ID cliente</dt><dd>{data.customer_id||'Da associare'}</dd></div><div><dt>Creata il</dt><dd>{historyTime(data.created_at)}</dd></div><div><dt>Ultima modifica</dt><dd>{historyTime(data.updated_at)}</dd></div><div><dt>Operatore creazione</dt><dd>{operatorName(data.created_by)}</dd></div></dl></details>
      </>}
    </div>
    {extending&&data&&<RentalExtensionDialog booking={data} token={token} locationId={locationId} locationName={locationName} onClose={()=>setExtending(false)} onSaved={updated=>{setExtending(false);setData(updated);onUpdated?.(updated);}}/>}
    <div className="sale-dialog-footer">{data&&allowExtension&&canExtendRental(data)&&<button className="sales-button" type="button" disabled={extending} onClick={()=>setExtending(true)}>Proroga noleggio</button>}{data&&<RentalDocumentButton key={data.id} bookingId={data.id} token={token} locationId={locationId} locationName={locationName}/>} {data && onPay && historyStatus(data) === 'awaiting_payment' && <button className="sales-button sales-button-primary" type="button" onClick={() => onPay(data)}>Registra pagamento</button>}<button className="sales-button" type="button" disabled={extending} onClick={onClose}>Chiudi</button></div>
  </dialog>;
}
