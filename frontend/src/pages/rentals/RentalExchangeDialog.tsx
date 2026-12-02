import { useEffect, useRef, useState } from 'react';
import { X } from 'lucide-react';
import { apiGet, apiPost } from '../../lib/api';
import { sizeLabel } from '../inventory/rental-inventory';
import type { RentalInventory, RentalItem } from '../inventory/rental-inventory';
import { todayInRome } from '../returns/returns';
import type { HistoryDetails } from './rental-history';
import { historyDate } from './rental-history';

const pageSize=3;
type Item = HistoryDetails['items'][number];
export const canExchangeItem = (booking: HistoryDetails, item: Item) => !booking.is_legacy
  && ['confirmed','preparing','active'].includes(booking.status) && booking.starts_on <= todayInRome()
  && !item.returned_at && !!item.rental_inventory_id && item.code_snapshot !== '1';

export function RentalExchangeDialog({ booking, item, token, locationId, onClose, onSaved }: {
  booking: HistoryDetails; item: Item; token: string; locationId: string;
  onClose: () => void; onSaved: (updated: HistoryDetails) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const request = useRef<AbortController | null>(null);
  const inFlight = useRef(false);
  const pending = useRef<{request_id:string;old_inventory_id:string;new_inventory_id:string}|null>(null);
  const [items,setItems] = useState<RentalItem[] | null>(null);
  const [loadError,setLoadError] = useState('');
  const [error,setError] = useState('');
  const [query,setQuery] = useState('');
  const [selected,setSelected] = useState<RentalItem | null>(null);
  const [busy,setBusy] = useState(false);
  const [uncertain,setUncertain] = useState(false);
  const [attempt,setAttempt] = useState(0);
  const [page,setPage] = useState(0);
  useEffect(()=>{dialog.current?.showModal();return ()=>request.current?.abort();},[]);
  useEffect(()=>{
    const controller=new AbortController();
    setItems(null);setLoadError('');setSelected(null);setPage(0);
    const start=todayInRome();
    const end=booking.ends_on<start?start:booking.ends_on;
    Promise.all([
      apiGet<RentalInventory>(`/locations/${locationId}/rental-inventory`,token,controller.signal),
      apiGet<RentalInventory>(`/locations/${locationId}/rental-inventory?available_only=true&starts_on=${start}&ends_on=${end}`,token,controller.signal),
    ]).then(([all,available])=>{
      if(controller.signal.aborted)return;
      const original=all.items.find(row=>row.id===item.rental_inventory_id);
      if(!original)throw new Error('Articolo originale non trovato. Riapri la scheda del noleggio.');
      const assigned=new Set(booking.items.filter(row=>!row.returned_at).map(row=>row.rental_inventory_id));
      setItems(available.items.filter(row=>row.variant.category.id===original.variant.category.id
        && !assigned.has(row.id) && !row.is_generic && row.status==='active'
        && row.is_rentable && row.is_bookable && !row.open_repair));
    }).catch(cause=>{if(!controller.signal.aborted)setLoadError(cause instanceof Error?cause.message:'Impossibile caricare il materiale.');});
    return ()=>controller.abort();
  },[booking,item.rental_inventory_id,locationId,token,attempt]);
  const terms=query.toLocaleLowerCase('it-IT').trim().split(/\s+/);
  const results=(items||[]).filter(row=>terms.every(term=>[row.code,row.variant.brand,row.variant.model,sizeLabel(row.variant),row.group.name].join(' ').toLocaleLowerCase('it-IT').includes(term)));
  const currentPage=Math.min(page,Math.max(0,Math.ceil(results.length/pageSize)-1));
  async function save(){
    if(!selected||!item.rental_inventory_id||inFlight.current)return;
    inFlight.current=true;setBusy(true);setError('');
    pending.current ||= {request_id:crypto.randomUUID(),old_inventory_id:item.rental_inventory_id,new_inventory_id:selected.id};
    const controller=new AbortController();request.current=controller;
    try{
      const updated=await apiPost<HistoryDetails>(`/locations/${locationId}/rental-bookings/${booking.id}/items/${item.id}/exchange`,token,pending.current,controller.signal);
      if(!controller.signal.aborted)onSaved(updated);
    }catch(cause){
      if(controller.signal.aborted)return;
      setError(cause instanceof Error?cause.message:'Sostituzione non riuscita.');
      const status=(cause as {status?:number})?.status;
      if(status&&[400,403,404,409,422].includes(status)){
        pending.current=null;setUncertain(false);setAttempt(value=>value+1);
      }else setUncertain(true);
    }finally{inFlight.current=false;if(!controller.signal.aborted)setBusy(false);}
  }
  return <dialog ref={dialog} className="sale-dialog rental-history-dialog" aria-labelledby="exchange-title"
    onCancel={event=>{if(busy)event.preventDefault();else onClose();}} onClose={onClose}>
    <div className="sale-dialog-header"><div><p className="sale-dialog-eyebrow">Noleggio n. {booking.booking_number}</p><h2 id="exchange-title">Sostituisci articolo</h2></div><button type="button" className="icon-button" aria-label="Chiudi sostituzione" disabled={busy} onClick={onClose}><X size={20}/></button></div>
    <div className="sale-dialog-body">
      <section className="sale-detail-section"><h3>Articolo che rientra</h3><p><strong>{item.code_snapshot}</strong> · {item.brand_snapshot} {item.model_snapshot} · {item.size_snapshot||'Misura non indicata'}</p></section>
      <section className="sale-detail-section"><h3>Nuovo articolo</h3>
        <p className="rental-form-hint">Articoli della stessa categoria disponibili fino al {historyDate(booking.ends_on)}. Prezzo, pack e pagamenti rimangono invariati.</p>
        {loadError?<div className="auth-error" role="alert">{loadError}<button type="button" className="sales-button" onClick={()=>setAttempt(value=>value+1)}>Riprova caricamento</button></div>:items===null?<p role="status">Caricamento materiale…</p>:<>
          <label className="rental-form-grid">Cerca nuovo articolo<input type="search" placeholder="Codice, marca, modello o misura" value={query} disabled={busy||uncertain} onChange={event=>{setQuery(event.target.value.toUpperCase());setPage(0);}}/></label>
          <div className="rentals-table-scroll"><table className="rentals-table"><thead><tr><th>Codice</th><th>Marca / modello</th><th>Misura</th><th>Gruppo</th><th>Selezione</th></tr></thead><tbody>
            {results.slice(currentPage*pageSize,currentPage*pageSize+pageSize).map(row=><tr key={row.id}><th scope="row">{row.code}</th><td>{row.variant.brand} {row.variant.model}</td><td>{sizeLabel(row.variant)}</td><td>{row.group.name}</td><td><button type="button" className="sales-button" aria-label={`Seleziona ${row.code}`} aria-pressed={selected?.id===row.id} disabled={busy||uncertain} onClick={()=>{setSelected(row);setError('');pending.current=null;}}>{selected?.id===row.id?'Selezionato':'Seleziona'}</button></td></tr>)}
            {!results.length&&<tr><td colSpan={5}>Nessun articolo disponibile trovato.</td></tr>}
          </tbody></table></div>
          {results.length>pageSize&&<div className="rental-equipment-pagination"><span>{currentPage*pageSize+1}–{Math.min((currentPage+1)*pageSize,results.length)} di {results.length} articoli</span><button type="button" className="sales-button" disabled={busy||uncertain||currentPage===0} onClick={()=>setPage(currentPage-1)}>Precedenti</button><button type="button" className="sales-button" disabled={busy||uncertain||(currentPage+1)*pageSize>=results.length} onClick={()=>setPage(currentPage+1)}>Successivi</button></div>}
        </>}
      </section>
      {selected&&<p className="rental-inventory-notice"><strong>{item.code_snapshot} → {selected.code}</strong> · {selected.variant.brand} {selected.variant.model} · {sizeLabel(selected.variant)}. Il cambio sarà registrato con data e ora alla conferma.</p>}
      {error&&<p className="auth-error" role="alert">{error}</p>}
      {uncertain&&<p role="status">Esito non verificato: riprova la stessa conferma. Se chiudi, controlla la scheda prima di effettuare un altro cambio.</p>}
    </div>
    <div className="sale-dialog-footer"><button type="button" className="sales-button" disabled={busy} onClick={onClose}>Annulla</button><button type="button" className="sales-button sales-button-primary" disabled={busy||!selected} onClick={()=>void save()}>{busy?'Salvataggio…':uncertain?'Riprova la stessa conferma':'Conferma sostituzione'}</button></div>
  </dialog>;
}
