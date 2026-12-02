import { useEffect, useRef, useState } from 'react';
import { Trash2, X } from 'lucide-react';
import { apiDelete } from '../../lib/api';
import type { SavedSale } from './sale';
export function DeleteSaleDialog({sale,token,locationId,onClose,onDeleted}:{sale:SavedSale;token:string;locationId:string;onClose:()=>void;onDeleted:()=>void}){
  const ref=useRef<HTMLDialogElement>(null),inFlight=useRef(false),request=useRef<AbortController|null>(null);
  const [busy,setBusy]=useState(false),[error,setError]=useState('');
  useEffect(()=>{ref.current?.showModal();return()=>request.current?.abort();},[]);
  async function remove(){
    if(inFlight.current)return;inFlight.current=true;setBusy(true);setError('');
    const c=new AbortController();request.current=c;
    try{await apiDelete(`/locations/${locationId}/sales/${sale.id}`,token,c.signal);if(!c.signal.aborted)onDeleted();}
    catch(cause){if(!c.signal.aborted)setError(cause instanceof Error?cause.message:'Impossibile eliminare la vendita.');}
    finally{if(!c.signal.aborted){inFlight.current=false;setBusy(false);}}
  }
  return <dialog className="sale-dialog" ref={ref} aria-labelledby="delete-sale-title" onCancel={e=>{e.preventDefault();if(!busy)onClose();}}><div className="sale-dialog-header"><h2 id="delete-sale-title">Elimina vendita n. {sale.sale_number}</h2><button className="icon-button" aria-label="Chiudi" disabled={busy} onClick={onClose}><X size={20}/></button></div><div className="sale-dialog-body"><p>Vuoi annullare questa vendita? Verrà rimossa dallo storico e le quantità saranno ripristinate nel magazzino di questa sede.</p><p>{sale.customer_snapshot.first_name} {sale.customer_snapshot.last_name} · {sale.items.reduce((n,item)=>n+item.quantity,0)} articoli</p>{error&&<p className="auth-error" role="alert">{error}</p>}</div><div className="sale-dialog-footer"><button className="sales-button" disabled={busy} onClick={onClose}>Annulla</button><button className="sales-button customer-delete-button" disabled={busy} onClick={()=>void remove()}><Trash2 size={16}/>{busy?'Eliminazione…':'Elimina vendita e ripristina articoli'}</button></div></dialog>;
}
