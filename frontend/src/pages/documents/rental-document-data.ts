import type { HistoryDetails } from '../rentals/rental-history';
import { historyStatus, historyStatuses, historyTime } from '../rentals/rental-history';
import { moneyToCents } from '../operations/rental-payment';
import { seasonalPackRows } from '../seasonal/seasonal-packs';
import type { RentalDocumentData } from './rental-document-demo';

function cents(value: string | null): number | null {
  if(value===null)return null;
  const parsed=moneyToCents(String(value));
  // Il saldo può essere negativo in caso di importi già pagati eccedenti il totale.
  const negative=String(value).startsWith('-')?moneyToCents(String(value).slice(1)):null;
  if(parsed===null&&negative===null)throw new Error('Un importo del noleggio non è valido. Verifica la scheda prima di scaricarla.');
  return parsed??-negative!;
}

export function rentalDocumentFromBooking(booking:HistoryDetails,locationName:string):RentalDocumentData {
  const legacy=!!booking.is_legacy;
  const rows=seasonalPackRows(booking.items.map(item=>({item,
    id:item.code_snapshot==='1'?item.id:(item.rental_inventory_id||item.id),
    pricing:item.seasonal_pricing,mainId:item.seasonal_pack_main_id,includedWithSkis:item.code_snapshot==='1'})));
  return {
    demo:false,rentalKind:legacy?'legacy':booking.rental_kind==='seasonal'?'seasonal':'daily',
    number:legacy?`Storico ${booking.legacy_code||booking.booking_number}`:String(booking.booking_number),
    location:locationName,kind:legacy?'Storico importato':booking.rental_kind==='seasonal'?'Stagionale':'Giornaliero',
    startsOn:booking.starts_on,endsOn:booking.ends_on,
    days:Math.round((Date.parse(`${booking.ends_on}T00:00:00Z`)-Date.parse(`${booking.starts_on}T00:00:00Z`))/86400000)+1,
    statusLabel:historyStatuses[historyStatus(booking)],
    customer:{name:[booking.customer.first_name,booking.customer.last_name].filter(Boolean).join(' ')||'Non indicato',
      phone:booking.customer.phone||'Non indicato',email:booking.customer.email||'',
      hotel:legacy?booking.legacy_hotel_name||'':booking.hotel?.name||''},
    items:rows.map(({item,formula})=>{
      const amount=cents(legacy?item.legacy_reported_paid_amount??null:item.amount);
      return {code:item.code_snapshot,material:[item.brand_snapshot,item.model_snapshot].filter(Boolean).join(' ')||'Non indicato',
        size:item.size_snapshot||'—',pack:legacy?'Non indicata':formula,
        dailyCents:legacy||booking.rental_kind==='seasonal'?null:cents(item.daily_price),totalCents:amount,
        included:!legacy&&item.seasonal_pricing==='included'&&amount===0};
    }),
    discountPercent:Number(booking.discount_percent||0),
    discountName:booking.promotion_name?`Promozione: ${booking.promotion_name}`:booking.hotel&&Number(booking.discount_percent)>0?`Sconto albergo: ${booking.hotel.name}`:'Sconto applicato',
    totals:{subtotal:cents(booking.subtotal),discount:cents(booking.discount_amount),total:cents(booking.total),paid:cents(booking.paid_amount)!,balance:cents(booking.balance)},
    payments:booking.payments.map(payment=>({date:historyTime(payment.paid_at),method:payment.payment_method,amountCents:cents(payment.amount)!})),
    notes:booking.notes||'',
    notice:legacy?'Noleggio importato. Importi originali dello storico; data e metodo dei pagamenti non disponibili.'
      +(booking.legacy_paid_in_full?' Registrato come interamente saldato.':''):undefined,
  };
}
