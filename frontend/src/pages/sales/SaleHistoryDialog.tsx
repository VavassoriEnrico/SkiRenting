import { Trash2, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { apiGet } from '../../lib/api';
import { SaleReceiptButton } from '../documents/SaleReceiptButton';
import { materialDetails, saleDate, saleMoney } from './sale';
import type { SavedSale } from './sale';

export function SaleHistoryDialog({saleId,locationId,locationName,token,onClose,onDelete,actionOpen=false}:{onDelete?:(sale:SavedSale)=>void;actionOpen?:boolean;saleId:string;locationId:string;locationName:string;token:string;onClose:()=>void}){
  const dialog=useRef<HTMLDialogElement>(null);
  const [sale,setSale]=useState<SavedSale|null>(null),[error,setError]=useState(''),[attempt,setAttempt]=useState(0);
  useEffect(()=>{dialog.current?.showModal();},[]);
  useEffect(()=>{
    const c=new AbortController();setSale(null);setError('');
    apiGet<SavedSale>(`/locations/${locationId}/sales/${saleId}`,token,c.signal)
      .then(data=>{if(!c.signal.aborted)setSale(data);})
      .catch(cause=>{if(!c.signal.aborted)setError(cause instanceof Error?cause.message:'Impossibile aprire la vendita.');});
    return()=>c.abort();
  },[saleId,locationId,token,attempt]);
  return <dialog ref={dialog} className="sale-dialog rental-history-dialog sale-history-sheet" aria-labelledby="sale-details-title" onClose={()=>{if(!actionOpen)onClose();}} onCancel={event=>{if(actionOpen)event.preventDefault();else onClose();}} onClick={event=>{
    if(actionOpen||event.target!==event.currentTarget)return;
    const rect=event.currentTarget.getBoundingClientRect();
    if(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom)onClose();
  }}>
    <div className="sale-dialog-header"><div><p className="sale-dialog-eyebrow">{locationName} · Scheda vendita</p><h2 id="sale-details-title">{sale?`Vendita n. ${sale.sale_number}`:'Dettaglio vendita'}</h2>{sale&&<p className="page-description"><span className={`rental-status ${sale.deleted_at?'history-status-cancelled':'history-status-completed'}`}>{sale.deleted_at?'Annullata':'Completata'}</span></p>}</div><button className="icon-button" type="button" aria-label="Chiudi dettaglio vendita" disabled={actionOpen} onClick={onClose} autoFocus><X size={20} aria-hidden="true"/></button></div>
    <div className="sale-dialog-body">{error?<div className="auth-error" role="alert">{error}<div><button className="sales-button" type="button" onClick={()=>setAttempt(n=>n+1)}>Riprova dettaglio</button></div></div>:!sale?<p role="status">Caricamento dettaglio…</p>:<>
      <div className="sale-history-overview">
        <section className="sale-detail-section" aria-labelledby="sale-customer-title"><h3 id="sale-customer-title">Cliente</h3><dl className="sale-details-grid"><div className="sale-history-customer"><dt>Nome e cognome</dt><dd>{sale.customer_snapshot.first_name} {sale.customer_snapshot.last_name}</dd></div><div><dt>Cellulare</dt><dd>{sale.customer_snapshot.phone||'—'}</dd></div><div><dt>Email</dt><dd>{sale.customer_snapshot.email||'—'}</dd></div></dl></section>
        <section className="sale-detail-section" aria-labelledby="sale-payment-title"><h3 id="sale-payment-title">Pagamento registrato</h3><dl className="sale-details-grid"><div><dt>Registrazione vendita</dt><dd>{saleDate(sale.created_at)}</dd></div><div><dt>Metodo</dt><dd>{sale.payment_method}</dd></div></dl></section>
      </div>
      <dl className="sale-history-total" aria-label="Riepilogo vendita"><div><dt>Totale vendita</dt><dd>{saleMoney(sale.total)}</dd></div><div><dt>Articoli</dt><dd>{sale.items.reduce((sum,item)=>sum+item.quantity,0)}</dd></div></dl>
      <section className="sale-detail-section" aria-labelledby="sale-items-title"><h3 id="sale-items-title">Articoli venduti ({sale.items.reduce((sum,item)=>sum+item.quantity,0)})</h3><div className="rentals-table-scroll" role="region" aria-label="Articoli della vendita" tabIndex={0}><table className="rentals-table history-items-table"><thead><tr><th>Tipo</th><th>Marca / modello</th><th>Caratteristiche</th><th>Quantità</th><th>Prezzo unitario</th><th>Importo</th></tr></thead><tbody>{sale.items.map(item=><tr key={item.id}><td>{item.material_snapshot.category}{item.material_snapshot.category_label&&<span className="rental-secondary">{item.material_snapshot.category_label}</span>}</td><td><span className="rental-primary">{item.material_snapshot.brand}</span><span className="rental-secondary">{item.material_snapshot.model}</span>{item.material_snapshot.year&&<span className="rental-secondary">Anno {item.material_snapshot.year}</span>}</td><td>{materialDetails(item.material_snapshot.details)}</td><td>{item.quantity}</td><td>{saleMoney(item.unit_price)}</td><td>{saleMoney(item.total)}</td></tr>)}</tbody></table></div></section>
      <section className="sale-detail-section sale-history-notes" aria-labelledby="sale-notes-title"><details className="rental-detail-fold"><summary><h3 id="sale-notes-title">Note vendita</h3></summary><p className="history-notes">{sale.notes||'Nessuna nota per questa vendita.'}</p></details></section>
    </>}</div>
    <div className="sale-dialog-footer">{sale&&!sale.deleted_at&&onDelete&&<button className="sales-button customer-delete-button sale-history-delete" type="button" disabled={actionOpen} onClick={()=>onDelete(sale)}><Trash2 size={16} aria-hidden="true"/>Annulla vendita</button>}{sale&&<SaleReceiptButton saleId={sale.id} token={token} locationId={locationId} locationName={locationName}/>}<button className="sales-button" type="button" disabled={actionOpen} onClick={onClose}>Chiudi</button></div>
  </dialog>;
}
