import { CalendarPlus, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { apiPost } from '../../lib/api';
import { historyDate, historyMoney } from './rental-history';
import type { HistoryDetails } from './rental-history';
import { nextRentalEnd } from './rental-extension';
import type { RentalExtensionQuote } from './rental-extension';
import { seasonalPackRows } from '../seasonal/seasonal-packs';

type ConfirmPayload={request_id:string;ends_on:string;previous_ends_on:string;quote_hash:string};
export function RentalExtensionDialog({booking,token,locationId,locationName,onClose,onSaved}:{booking:HistoryDetails;token:string;locationId:string;locationName:string;onClose:()=>void;onSaved:(result:HistoryDetails)=>void}){
 const dialog=useRef<HTMLDialogElement>(null),request=useRef<AbortController|null>(null),inFlight=useRef(false),pending=useRef<ConfirmPayload|null>(null);
 const [endsOn,setEndsOn]=useState(()=>nextRentalEnd(booking.ends_on));
 const [quote,setQuote]=useState<RentalExtensionQuote|null>(null),[busy,setBusy]=useState<'quote'|'confirm'|null>(null),[uncertain,setUncertain]=useState(false),[error,setError]=useState('');
 useEffect(()=>{dialog.current?.showModal();return()=>request.current?.abort();},[]);
 const rows=seasonalPackRows((quote?.items||[]).map(item=>({item,id:item.code==='1'?item.id:booking.items.find(line=>line.id===item.id)?.rental_inventory_id||item.id,pricing:item.price_mode,mainId:item.pack_main_id,includedWithSkis:item.code==='1'})));
 const matches=quote?.ends_on===endsOn;
 async function calculate(){
  if(inFlight.current||pending.current)return;setError('');
  if(!endsOn||endsOn<=booking.ends_on){setError('Scegli una data successiva alla riconsegna attuale.');return;}
  inFlight.current=true;setBusy('quote');setQuote(null);const c=new AbortController();request.current=c;
  try{const result=await apiPost<RentalExtensionQuote>(`/locations/${locationId}/rental-bookings/${booking.id}/extension-quote`,token,{ends_on:endsOn},c.signal);if(!c.signal.aborted)setQuote(result);}
  catch(cause){if(!c.signal.aborted)setError(cause instanceof Error?cause.message:'Impossibile calcolare la proroga.');}
  finally{if(!c.signal.aborted){inFlight.current=false;setBusy(null);}}
 }
 async function confirm(){
  if(inFlight.current||(!pending.current&&(!quote||!matches)))return;
  if(!pending.current)pending.current={request_id:crypto.randomUUID(),ends_on:quote!.ends_on,previous_ends_on:quote!.previous_ends_on,quote_hash:quote!.quote_hash};
  inFlight.current=true;setBusy('confirm');setError('');const c=new AbortController();request.current=c;
  try{const result=await apiPost<HistoryDetails>(`/locations/${locationId}/rental-bookings/${booking.id}/extensions`,token,pending.current,c.signal);if(!c.signal.aborted)onSaved(result);}
  catch(cause){if(!c.signal.aborted){
   setError(cause instanceof Error?cause.message:'Impossibile confermare la proroga.');
   const status=(cause as {status?:number})?.status;
   if(status&&[400,403,404,409,422].includes(status)){pending.current=null;setUncertain(false);setQuote(null);}else setUncertain(true);
  }}finally{if(!c.signal.aborted){inFlight.current=false;setBusy(null);}}
 }
 function close(){if(!inFlight.current)onClose();}
 return <dialog ref={dialog} className="sale-dialog rental-history-dialog" aria-labelledby="rental-extension-title" onCancel={event=>{event.preventDefault();close();}}>
  <div className="sale-dialog-header"><div><p className="sale-dialog-eyebrow">{locationName} · {booking.customer.first_name} {booking.customer.last_name}</p><h2 id="rental-extension-title">Proroga noleggio n. {booking.booking_number}</h2></div><button className="icon-button" type="button" aria-label="Chiudi proroga" disabled={!!busy} onClick={close}><X size={20}/></button></div>
  <div className="sale-dialog-body"><section className="sale-detail-section"><h3>Nuova riconsegna</h3><p>Periodo attuale: {historyDate(booking.starts_on)} – {historyDate(booking.ends_on)}.</p><fieldset className="rental-booking-fields" disabled={!!busy||uncertain}><div className="rental-form-grid report-period-fields"><label>Nuova data di riconsegna<input type="date" min={nextRentalEnd(booking.ends_on)} value={endsOn} onChange={event=>{setEndsOn(event.target.value);setQuote(null);setError('');}}/></label></div><button className="sales-button" type="button" onClick={()=>void calculate()}>{busy==='quote'?'Calcolo…':'Calcola proroga'}</button></fieldset><p className="rental-form-hint">Si ricalcola l’intero noleggio con la tariffa della nuova durata. I pack assegnati e i pagamenti registrati restano invariati. La proroga riguarda tutto il materiale ancora fuori.</p></section>
   {quote&&matches&&<><section className="sale-detail-section"><h3>Anteprima prezzi · {quote.days} giorni</h3><div className="rentals-table-scroll"><table className="rentals-table"><thead><tr><th>Codice</th><th>Marca / modello</th><th>Formula</th><th>Prezzo al giorno ({quote.previous_days} {quote.previous_days===1?'giorno':'giorni'})</th><th>Prezzo al giorno ({quote.days} giorni)</th><th>Totale ({quote.previous_days} {quote.previous_days===1?'giorno':'giorni'})</th><th>Totale ({quote.days} giorni)</th></tr></thead><tbody>{rows.map(({item,formula})=><tr key={item.id}><td>{item.code}</td><td>{item.brand} {item.model}</td><td>{formula}</td><td>{historyMoney(item.old_daily_price)}</td><td>{historyMoney(item.daily_price)}</td><td>{historyMoney(item.old_amount)}</td><td>{historyMoney(item.amount)}</td></tr>)}</tbody></table></div></section>
   {quote.discount_note&&<p className="rental-inventory-notice">{quote.discount_note}</p>}<dl className="rental-recap-totals"><div><dt>Totale precedente</dt><dd>{historyMoney(quote.previous_total)}</dd></div><div><dt>Nuovo totale · sconto {quote.discount_percent}%</dt><dd>{historyMoney(quote.total)}</dd></div><div><dt>Variazione</dt><dd>{historyMoney(quote.difference)}</dd></div><div><dt>Già pagato</dt><dd>{historyMoney(quote.paid_amount)}</dd></div><div className="rental-recap-total"><dt>Nuovo saldo</dt><dd>{historyMoney(quote.balance)}</dd></div></dl></>}
   {error&&<p className="auth-error" role="alert">{error}</p>}{uncertain&&<p role="status">Esito da verificare: riprova la stessa conferma per evitare duplicati. Controlla il noleggio prima di iniziare una nuova proroga.</p>}
  </div><div className="sale-dialog-footer"><button className="sales-button" type="button" disabled={!!busy} onClick={close}>Chiudi</button><button className="sales-button sales-button-primary" type="button" disabled={!!busy||(!uncertain&&(!quote||!matches))} onClick={()=>void confirm()}><CalendarPlus size={16}/>{busy==='confirm'?'Conferma in corso…':uncertain?'Riprova la stessa conferma':'Conferma proroga'}</button></div>
 </dialog>;
}
