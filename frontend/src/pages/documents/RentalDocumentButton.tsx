import { Download } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { apiGet } from '../../lib/api';
import type { HistoryDetails } from '../rentals/rental-history';

export function RentalDocumentButton({bookingId,locationId,locationName,token}:{bookingId:string;locationId:string;locationName:string;token:string}){
  const [busy,setBusy]=useState(false),[error,setError]=useState('');
  const pending=useRef(false),request=useRef<AbortController|null>(null);
  useEffect(()=>()=>request.current?.abort(),[]);
  async function download(){
    if(pending.current)return;
    pending.current=true;setBusy(true);setError('');
    const controller=new AbortController();request.current=controller;
    try{
      // Anche dopo un saldo successivo il documento riporta i pagamenti aggiornati.
      const [booking,{downloadRentalDocument}]=await Promise.all([
        apiGet<HistoryDetails>(`/locations/${locationId}/rental-bookings/${bookingId}`,token,controller.signal),
        import('./rental-document-download'),
      ]);
      if(!controller.signal.aborted)downloadRentalDocument(booking,locationName);
    }catch(cause){if(!controller.signal.aborted)setError(cause instanceof Error?cause.message:'Impossibile creare la scheda noleggio.');}
    finally{if(!controller.signal.aborted){pending.current=false;setBusy(false);}}
  }
  return <><button className="sales-button" type="button" disabled={busy} onClick={()=>void download()}><Download size={16} aria-hidden="true"/>{busy?'Preparazione PDF…':'Scarica scheda noleggio'}</button>{error&&<p className="auth-error" role="alert">{error}</p>}</>;
}
