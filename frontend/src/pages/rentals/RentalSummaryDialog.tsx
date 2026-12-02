import { Download, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { apiGet } from '../../lib/api';
import type { HistoryDetails } from './rental-history';
import { validateReportPeriod } from '../documents/report-period';
import type { ReportPeriod } from '../documents/report-period';
import { rentalScopeLabel } from '../documents/rental-summary';
import type { RentalReportScope } from '../documents/rental-summary';

export function RentalSummaryDialog({token,locationId,locationName,scope,onClose}:{token:string;locationId:string;locationName:string;scope:RentalReportScope;onClose:()=>void}){
  const dialog=useRef<HTMLDialogElement>(null),request=useRef<AbortController|null>(null),pending=useRef(false);
  const [mode,setMode]=useState<'all'|'period'>('all'),[startsOn,setStartsOn]=useState(''),[endsOn,setEndsOn]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState('');
  useEffect(()=>{dialog.current?.showModal();return()=>request.current?.abort();},[]);
  async function download(){
    if(pending.current)return;setError('');
    const period:ReportPeriod=mode==='all'?{mode:'all'}:{mode:'period',startsOn,endsOn};
    try{validateReportPeriod(period);}catch(cause){setError((cause as Error).message);return;}
    pending.current=true;setBusy(true);const c=new AbortController();request.current=c;
    const query=new URLSearchParams({view:scope.view,rental_kind:scope.kind});
    if(scope.seasonId)query.set('season_id',scope.seasonId);
    if(period.mode==='period'){query.set('from_date',period.startsOn);query.set('to_date',period.endsOn);}
    try{
      const [bookings,{downloadRentalSummary}]=await Promise.all([
        apiGet<HistoryDetails[]>(`/locations/${locationId}/rental-report?${query}`,token,c.signal),import('../documents/rental-summary-pdf'),
      ]);
      if(!c.signal.aborted)downloadRentalSummary(bookings,{locationId,locationName,period,scope,generatedAt:new Date()});
    }catch(cause){if(!c.signal.aborted)setError(cause instanceof Error?cause.message:'Impossibile creare il riepilogo noleggi.');}
    finally{if(!c.signal.aborted){pending.current=false;setBusy(false);}}
  }
  return <dialog ref={dialog} className="sale-dialog" aria-labelledby="rental-summary-title" onCancel={event=>{event.preventDefault();onClose();}}><form noValidate onSubmit={event=>{event.preventDefault();void download();}}>
    <div className="sale-dialog-header"><div><p className="sale-dialog-eyebrow">{locationName} · {rentalScopeLabel(scope)}</p><h2 id="rental-summary-title">Riepilogo noleggi</h2></div><button className="icon-button" type="button" aria-label="Chiudi riepilogo noleggi" onClick={onClose}><X size={20}/></button></div>
    <div className="sale-dialog-body"><fieldset className="rental-booking-fields" disabled={busy}><legend className="sr-only">Ambito del riepilogo</legend><div className="rental-payment-options"><label><input type="radio" name="rental-report-period" checked={mode==='all'} onChange={()=>{setMode('all');setError('');}}/>Tutto l’elenco</label><label><input type="radio" name="rental-report-period" checked={mode==='period'} onChange={()=>{setMode('period');setError('');}}/>Periodo dal–al</label></div>
    {mode==='period'&&<div className="rental-form-grid report-period-fields"><label>Dal<input type="date" value={startsOn} onChange={event=>{setStartsOn(event.target.value);setError('');}}/></label><label>Al<input type="date" min={startsOn||undefined} value={endsOn} onChange={event=>{setEndsOn(event.target.value);setError('');}}/></label></div>}
    <p className="rental-form-hint">Include i noleggi dell’elenco e della tipologia selezionata, indipendentemente da ricerca e filtro per stato. Gli annullati sono esclusi.</p><p className="rental-form-hint">Il periodo comprende i noleggi presenti anche per un solo giorno nelle date scelte. Totale, pagato e saldo riguardano l’intero noleggio: non sono gli incassi del solo periodo.</p><p className="rental-form-hint">Gli importi storici privi di dettaglio del pagamento restano separati dai metodi conosciuti.</p></fieldset>{error&&<p className="auth-error" role="alert">{error}</p>}</div>
    <div className="sale-dialog-footer"><button className="sales-button" type="button" onClick={onClose}>Chiudi</button><button className="sales-button sales-button-primary" type="submit" disabled={busy}><Download size={16}/>{busy?'Preparazione PDF…':'Scarica riepilogo PDF'}</button></div>
  </form></dialog>;
}
