import { historyDate, historyTime, historyMoney } from '../rentals/rental-history';
import { seasonalPackRows } from '../seasonal/seasonal-packs';
import { returnState } from './returns';
import type { ReturnBooking } from './returns';

export function ReturnBookingDetails({ booking }: { booking: ReturnBooking }) {
  const state = returnState(booking);
  const returned = booking.items.filter(item=>item.returned_at).length;
  const rows=seasonalPackRows(booking.items.map(item=>({item,id:item.code_snapshot==='1'?item.id:(item.rental_inventory_id||item.id),pricing:item.seasonal_pricing,mainId:item.seasonal_pack_main_id})));
  return <>
    <div className={`return-state-banner return-state-${state.color}`} role="status"><strong>{state.label}</strong><p>{returned} di {booking.items.length} articoli rientrati</p></div>
    <div className="return-customer-period">
      <section className="sale-detail-section"><h3>Cliente</h3><dl className="sale-details-grid">
        <div className="return-customer-name"><dt>Nome e cognome</dt><dd>{booking.customer.first_name} {booking.customer.last_name}</dd></div>
        <div><dt>Cellulare</dt><dd>{booking.customer.phone||'—'}</dd></div><div><dt>Email</dt><dd>{booking.customer.email||'—'}</dd></div>
      </dl></section>
      <section className="sale-detail-section"><h3>Periodo del noleggio</h3><dl className="sale-details-grid">
        <div><dt>Data inizio</dt><dd>{historyDate(booking.starts_on)}</dd></div><div><dt>Rientro previsto</dt><dd>{historyDate(booking.ends_on)}</dd></div>
      </dl></section>
    </div>
    <dl className="return-totals" aria-label="Riepilogo economico"><div><dt>Totale noleggio</dt><dd>{historyMoney(booking.total)}</dd></div><div><dt>Pagato</dt><dd>{historyMoney(booking.paid_amount)}</dd></div><div><dt>Da saldare</dt><dd>{historyMoney(booking.balance)}</dd></div></dl>
    <section className="sale-detail-section" aria-labelledby="return-items-title">
      <h3 id="return-items-title">Materiale · {returned} di {booking.items.length} rientrati</h3>
      <div className="rentals-table-scroll" role="region" aria-label="Materiale da riconsegnare" tabIndex={0}><table className="rentals-table return-detail-items"><thead><tr><th scope="col">Codice</th><th scope="col">Materiale</th><th scope="col">Misura</th><th scope="col">Formula</th><th scope="col">Rientro</th></tr></thead><tbody>
        {rows.map(({item,formula})=><tr key={item.id}><th scope="row" className="unit-code">{item.code_snapshot}</th><td><span className="rental-primary">{item.brand_snapshot}</span><span className="rental-secondary">{item.model_snapshot}</span></td><td>{item.size_snapshot||'—'}</td><td>{formula}</td><td><span className={`rental-status ${item.returned_at?'status-active':'status-confirmed'}`}>{item.returned_at?`Rientrato · ${historyTime(item.returned_at)}`:'Da restituire'}</span></td></tr>)}
      </tbody></table></div>
    </section>
    {booking.notes&&<details className="rental-detail-fold return-notes"><summary>Note prenotazione</summary><p className="history-notes">{booking.notes}</p></details>}
  </>;
}
