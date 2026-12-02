import { Download, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { apiGet } from '../../lib/api';
import type { SavedSale } from './sale';
import { validateSummaryPeriod } from '../documents/sales-summary';
import type { SalesSummaryPeriod } from '../documents/sales-summary';

export function SalesSummaryDialog({token,locationId,locationName,onClose}:{token:string;locationId:string;locationName:string;onClose:()=>void}){
  const dialog=useRef<HTMLDialogElement>(null),request=useRef<AbortController|null>(null),pending=useRef(false);
  const [mode,setMode]=useState<'all'|'period'>('all'),[startsOn,setStartsOn]=useState(''),[endsOn,setEndsOn]=useState('');
  const [busy,setBusy]=useState(false),[error,setError]=useState('');
  useEffect(()=>{dialog.current?.showModal();return()=>request.current?.abort();},[]);
  async function download(){
    if(pending.current)return;setError('');
    const period:SalesSummaryPeriod=mode==='all'?{mode:'all'}:{mode:'period',startsOn,endsOn};
    try{validateSummaryPeriod(period);}catch(cause){setError((cause as Error).message);return;}
    pending.current=true;setBusy(true);const c=new AbortController();request.current=c;
    try{
      const [sales,{downloadSalesSummary}]=await Promise.all([
        apiGet<SavedSale[]>(`/locations/${locationId}/sales`,token,c.signal),import('../documents/sales-summary-pdf'),
      ]);
      if(!c.signal.aborted)downloadSalesSummary(sales,{locationId,locationName,period,generatedAt:new Date()});
    }catch(cause){if(!c.signal.aborted)setError(cause instanceof Error?cause.message:'Impossibile creare il riepilogo vendite.');}
    finally{if(!c.signal.aborted){pending.current=false;setBusy(false);}}
  }
  return <dialog ref={dialog} className="sale-dialog" aria-labelledby="sales-summary-title" onCancel={event=>{event.preventDefault();onClose();}}>
    <form noValidate onSubmit={event=>{event.preventDefault();void download();}}>
      <div className="sale-dialog-header"><div><p className="sale-dialog-eyebrow">{locationName} · Report PDF</p><h2 id="sales-summary-title">Riepilogo vendite</h2></div><button className="icon-button" type="button" aria-label="Chiudi riepilogo vendite" onClick={onClose}><X size={20}/></button></div>
      <div className="sale-dialog-body"><fieldset className="rental-booking-fields" disabled={busy}><legend className="sr-only">Ambito del riepilogo</legend><div className="rental-payment-options"><label><input type="radio" name="sales-summary-scope" checked={mode==='all'} onChange={()=>{setMode('all');setError('');}}/>Tutte le vendite</label><label><input type="radio" name="sales-summary-scope" checked={mode==='period'} onChange={()=>{setMode('period');setError('');}}/>Periodo dal–al</label></div>
      {mode==='period'&&<div className="rental-form-grid report-period-fields"><label>Dal<input type="date" required value={startsOn} onChange={event=>{setStartsOn(event.target.value);setError('');}}/></label><label>Al<input type="date" required min={startsOn||undefined} value={endsOn} onChange={event=>{setEndsOn(event.target.value);setError('');}}/></label></div>}
      <p className="rental-form-hint">Comprende tutte le vendite della sede o del periodo scelto, indipendentemente dalla ricerca e dal tipo di materiale selezionati nello storico. Le vendite annullate sono escluse.</p><p className="rental-form-hint">Il PDF contiene gli articoli raggruppati per vendita e i totali per metodo di pagamento.</p>
      </fieldset>{error&&<p role="alert" className="auth-error">{error}</p>}</div>
      <div className="sale-dialog-footer"><button className="sales-button" type="button" onClick={onClose}>Chiudi</button><button className="sales-button sales-button-primary" type="submit" disabled={busy}><Download size={16}/>{busy?'Preparazione PDF…':'Scarica riepilogo PDF'}</button></div>
    </form>
  </dialog>;
}
