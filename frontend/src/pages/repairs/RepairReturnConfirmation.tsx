import { useEffect, useRef, useState } from 'react';
import { X } from 'lucide-react';
import { apiPost } from '../../lib/api';
import { repairTypes } from './repair';
import type { RepairType } from './repair';

export type RepairDraft={repair_id:string;code:string;repair_type:RepairType;notes:string|null};
export function RepairReturnConfirmation({draft,bookingId,token,locationId,onClose,onSaved}:{
  draft:RepairDraft;bookingId:string;token:string;locationId:string;onClose:()=>void;onSaved:()=>void;
}){
  const dialog=useRef<HTMLDialogElement>(null);
  const request=useRef<AbortController|null>(null);
  const inFlight=useRef(false);
  const [saving,setSaving]=useState(false);
  const [error,setError]=useState('');
  useEffect(()=>{dialog.current?.showModal();return()=>request.current?.abort();},[]);
  async function confirm(){
    if(inFlight.current)return;
    const controller=new AbortController();request.current=controller;
    inFlight.current=true;setSaving(true);setError('');
    try{
      await apiPost(`/locations/${locationId}/repairs`,token,{...draft,return_booking_id:bookingId},controller.signal);
      if(!controller.signal.aborted)onSaved();
    }catch(cause){if(!controller.signal.aborted)setError(cause instanceof Error?cause.message:'Impossibile registrare rientro e riparazione.');}
    finally{if(!controller.signal.aborted){inFlight.current=false;setSaving(false);}}
  }
  return <dialog ref={dialog} className="sale-dialog repair-completion-dialog" aria-labelledby="repair-return-title"
    onClose={onClose} onCancel={event=>{if(saving)event.preventDefault();else onClose();}}>
    <div className="sale-dialog-header"><div><p className="sale-dialog-eyebrow">Articolo {draft.code}</p><h2 id="repair-return-title">Articolo attualmente noleggiato</h2></div><button type="button" className="icon-button" aria-label="Chiudi conferma rientro e riparazione" disabled={saving} onClick={onClose}><X size={20}/></button></div>
    <div className="sale-dialog-body"><p>L'articolo è attualmente noleggiato, vuoi farlo rientrare per mandarlo in riparazione?</p><p><strong>{draft.code}</strong> · {repairTypes[draft.repair_type]}</p><p>Verranno registrati insieme il rientro e l’invio in riparazione. Il prezzo e i pagamenti del noleggio rimangono invariati.</p>{error&&<p className="auth-error" role="alert">{error}</p>}</div>
    <div className="sale-dialog-footer"><button autoFocus type="button" className="sales-button" disabled={saving} onClick={onClose}>Annulla</button><button type="button" className="sales-button sales-button-primary" disabled={saving} onClick={()=>void confirm()}>{saving?'Salvataggio…':'Fai rientrare e manda in riparazione'}</button></div>
  </dialog>;
}
