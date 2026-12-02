import { useEffect, useRef, useState } from 'react';
import { Plus, Search, Trash2 } from 'lucide-react';
import { apiGet, apiPost } from '../../lib/api';
import type { Customer } from '../customers/customer';
import type { GeneralSaleInventory } from '../inventory/general-inventory';
import { filterSaleInventory } from '../inventory/sale-inventory';
import { sizeLabel } from '../inventory/rental-inventory';
import { moneyToCents } from '../operations/rental-payment';
import { saleMoney } from './sale';
import type { SavedSale } from './sale';
import './sale-checkout.css';

type Props = { token: string; locationId?: string; locationName?: string; customer: Customer | null; phoneComplete: boolean; customerSaving: boolean; beforeConfirm: () => Promise<void>; onBusyChange: (busy: boolean) => void; onPendingChange: (pending:boolean) => void; onConfirmed: (sale: SavedSale) => void };
export function SaleCheckout({ token, locationId, locationName, customer, phoneComplete, customerSaving, beforeConfirm, onBusyChange, onPendingChange, onConfirmed }: Props) {
  const [inventory, setInventory] = useState<GeneralSaleInventory | null>(null);
  const [query,setQuery] = useState(''); const [category,setCategory] = useState('');
  const [page,setPage]=useState(0);
  const [quantities,setQuantities] = useState<Record<string,number>>({});
  const [method,setMethod] = useState(''); const [otherMethod,setOtherMethod] = useState('');
  const [notes,setNotes] = useState(''); const [error,setError] = useState('');
  const [loadError,setLoadError] = useState(''); const [attempt,setAttempt] = useState(0);
  const [busy,setBusy] = useState(false); const inFlight=useRef(false);
  // La richiesta resta identica dopo un errore di rete: un ritentativo non duplica la vendita.
  const pending=useRef<{ id:string; payload: Record<string,unknown> } | null>(null);
  const [uncertain,setUncertain]=useState(false);
  const controller=useRef<AbortController|null>(null);
  useEffect(()=>()=>controller.current?.abort(),[]);
  useEffect(()=>{
    const request=new AbortController();setInventory(null);setLoadError('');
    if(locationId) apiGet<GeneralSaleInventory>(`/locations/${locationId}/sale-inventory`,token,request.signal)
      .then(data=>{if(!request.signal.aborted)setInventory(data);})
      .catch(cause=>{if(!request.signal.aborted)setLoadError(cause instanceof Error?cause.message:'Impossibile caricare gli articoli.');});
    return()=>request.abort();
  },[locationId,token,attempt]);
  const items=inventory?.items || [];
  const selected=items.filter(item=>Object.hasOwn(quantities,item.id));
  const missing=Object.keys(quantities).some(id=>!items.some(item=>item.id===id));
  const totalCents=selected.reduce((sum,item)=>sum+(moneyToCents(String(item.price)) || 0)*quantities[item.id],0);
  const validLines=selected.length>0&&selected.length<=100&&!missing&&selected.every(item=>item.price!==null&&Number.isInteger(quantities[item.id])&&quantities[item.id]>0&&quantities[item.id]<=item.quantity);
  const paymentMethod=(method==='Altro'?otherMethod:method).trim();
  const canConfirm=!customerSaving&&!!customer&&phoneComplete&&!!locationId&&validLines&&!!paymentMethod&&!!inventory;
  async function confirm(){
    if(inFlight.current||(!pending.current&&!canConfirm))return;
    inFlight.current=true;setBusy(true);onBusyChange(true);setError('');
    const request=new AbortController();controller.current=request;
    try {
      if(!pending.current){
        await beforeConfirm();if(request.signal.aborted)return;
        pending.current={id:crypto.randomUUID(),payload:{customer_id:customer!.id,items:selected.map(item=>({inventory_id:item.id,quantity:quantities[item.id],expected_unit_price:Number(item.price).toFixed(2)})),payment_method:paymentMethod,expected_total:(totalCents/100).toFixed(2),notes:notes.trim()||null}};
      }
      onPendingChange(true);
      const sale=await apiPost<SavedSale>(`/locations/${locationId}/sales`,token,{sale_id:pending.current.id,...pending.current.payload},request.signal);
      if(!request.signal.aborted)onConfirmed(sale);
    }catch(cause){
      if(!request.signal.aborted){
        const message=cause instanceof Error?cause.message:'Impossibile confermare la vendita.';setError(message);
        // Errori espliciti di validazione/conflitto non hanno registrato la vendita.
        const rejected=/Disponibilità o prezzi modificati|non più disponibile|Controlla cliente|037_sales\.sql|Non sei autorizzato/.test(message);
        if(rejected){pending.current=null;setUncertain(false);onPendingChange(false);}else setUncertain(!!pending.current);
      }
    }finally{if(!request.signal.aborted){inFlight.current=false;setBusy(false);onBusyChange(false);}}
  }
  const filtered=filterSaleInventory(items,category,query);
  const pageSize=10;
  const currentPage=Math.min(page,Math.max(0,Math.ceil(filtered.length/pageSize)-1));
  const visible=filtered.slice(currentPage*pageSize,(currentPage+1)*pageSize);
  return <div className="sale-checkout">
    <section className="sale-work-section" aria-labelledby="sale-material-title">
      <h2 id="sale-material-title">Articoli in vendita {locationName&&`· ${locationName}`}</h2>
      {loadError&&<p className="auth-error" role="alert">{loadError}</p>}
      <div className="category-filters sale-stock-filters" role="group" aria-label="Tipo di materiale"><button type="button" className={`category-filter${!category?' is-selected':''}`} aria-pressed={!category} disabled={busy||uncertain} onClick={()=>{setCategory('');setPage(0);}}>Tutti</button>{inventory?.categories.map(c=><button key={c.id} type="button" className={`category-filter${category===c.id?' is-selected':''}`} aria-pressed={category===c.id} disabled={busy||uncertain} onClick={()=>{setCategory(c.id);setPage(0);}}>{c.name}</button>)}</div>
      <div className="rentals-filters"><div className="rental-search"><Search size={17}/><input aria-label="Cerca articoli" type="search" placeholder="Cerca marca, modello, tipo o misura…" value={query} disabled={busy||uncertain} onChange={e=>{setQuery(e.target.value);setPage(0);}}/></div>

      <button className="sales-button" type="button" disabled={busy||uncertain} onClick={()=>setAttempt(n=>n+1)}>Aggiorna articoli</button></div>
      {!inventory&&!loadError&&<p role="status">{locationId?'Caricamento articoli…':'Seleziona una sede.'}</p>}
      <div className="rentals-table-scroll"><table className="rentals-table"><thead><tr><th>Tipo</th><th>Marca</th><th>Modello</th><th>Misura</th><th>Disponibili</th><th>Prezzo</th><th>Azioni</th></tr></thead><tbody>
        {visible.map(item=><tr key={item.id}><td>{item.variant.category.name}</td><td>{item.variant.brand}</td><td>{item.variant.model}<span className="rental-secondary">{[item.variant.year,item.variant.sale_details?.category_label].filter(Boolean).join(' · ')}</span></td><td>{sizeLabel(item.variant)}</td><td>{item.quantity}</td><td>{item.price===null?'Da definire':saleMoney(item.price)}</td><td><button className="sales-button" type="button" aria-label={`Aggiungi ${item.variant.brand} ${item.variant.model}`} disabled={busy||uncertain||item.price===null||(quantities[item.id]||0)>=item.quantity} onClick={()=>setQuantities(q=>({...q,[item.id]:(q[item.id]||0)+1}))}><Plus size={15}/>Aggiungi</button></td></tr>)}
        {inventory&&!filtered.length&&<tr><td colSpan={7}>Nessun articolo disponibile per questa ricerca.</td></tr>}
      </tbody></table></div>
      {filtered.length>pageSize&&<div className="rental-equipment-pagination"><span>{currentPage*pageSize+1}–{Math.min((currentPage+1)*pageSize,filtered.length)} di {filtered.length}</span><div><button className="sales-button" type="button" disabled={busy||uncertain||currentPage===0} onClick={()=>setPage(currentPage-1)}>Precedenti</button><button className="sales-button" type="button" disabled={busy||uncertain||(currentPage+1)*pageSize>=filtered.length} onClick={()=>setPage(currentPage+1)}>Successivi</button></div></div>}
    </section>
    <section className="sale-work-section" aria-labelledby="sale-recap-title"><h2 id="sale-recap-title">Riepilogo vendita</h2>
      {missing&&<p className="auth-error" role="alert">Un articolo selezionato non è più disponibile. Rimuovilo dal riepilogo.</p>}
      {Object.keys(quantities).length>0?<div className="rentals-table-scroll"><table className="rentals-table"><thead><tr><th>Articolo</th><th>Misura</th><th>Quantità</th><th>Prezzo unitario</th><th>Totale</th><th>Azioni</th></tr></thead><tbody>
      {Object.keys(quantities).map(id=>{const item=items.find(entry=>entry.id===id);return <tr key={id}><td>{item?`${item.variant.brand} ${item.variant.model}`:'Articolo non disponibile'}{item&&<span className="rental-secondary">{[item.variant.year,item.variant.sale_details?.category_label].filter(Boolean).join(' · ')}</span>}</td><td>{item?sizeLabel(item.variant):'—'}</td><td><input aria-label={`Quantità ${item?.variant.model||id}`} type="number" min={1} max={item?.quantity||1} step={1} value={quantities[id]} disabled={busy||uncertain} onChange={e=>setQuantities(q=>({...q,[id]:Number(e.target.value)}))}/>{item&&quantities[id]>item.quantity&&<span role="alert">Disponibili: {item.quantity}</span>}</td><td>{item?.price!=null?saleMoney(item.price):'Da definire'}</td><td>{item?.price!=null?saleMoney((moneyToCents(String(item.price))||0)*quantities[id]/100):'—'}</td><td><button className="icon-button" type="button" aria-label={`Rimuovi ${item?.variant.model||id}`} disabled={busy||uncertain} onClick={()=>setQuantities(q=>{const next={...q};delete next[id];return next;})}><Trash2 size={17}/></button></td></tr>;})}
      </tbody></table></div>:<p className="rental-form-hint">Aggiungi gli articoli dalla tabella qui sopra.</p>}
    </section>
    <details className="rental-detail-fold sale-checkout-notes"><summary>Note vendita</summary><label><span className="sr-only">Note vendita</span><textarea rows={2} maxLength={5000} value={notes} disabled={busy||uncertain} onChange={e=>setNotes(e.target.value)}/></label></details>
    <section className="sale-work-section sale-checkout-finish" aria-labelledby="sale-finish-title"><h2 id="sale-finish-title">Pagamento e conferma</h2>
      <div className="sale-checkout-final-row">
        <div className="sale-checkout-total">Totale vendita<strong>{saleMoney(totalCents/100)}</strong></div>
        <div className="sale-checkout-payment"><label>Metodo di pagamento *<select aria-label="Metodo di pagamento" value={method} disabled={busy||uncertain} onChange={e=>setMethod(e.target.value)}><option value="">Seleziona metodo</option>{['Contanti','Carta','Bonifico','Altro'].map(value=><option key={value}>{value}</option>)}</select></label>
          {method==='Altro'&&<label>Specifica metodo<input maxLength={100} value={otherMethod} disabled={busy||uncertain} onChange={e=>setOtherMethod(e.target.value)}/></label>}
        </div>
        <button className="sales-button sales-button-primary" type="button" disabled={busy||(!uncertain&&!canConfirm)} onClick={()=>void confirm()}>{busy?'Conferma in corso…':uncertain?'Riprova la stessa conferma':'Conferma vendita'}</button>
      </div>
      <p className="rental-form-hint">Il pagamento viene solo registrato nel gestionale.</p>
      {error&&<p role="alert" className="auth-error">{error}</p>}
      {uncertain&&<p role="status">Esito da verificare: puoi riprovare la stessa conferma senza duplicare la vendita. Controlla lo storico prima di abbandonare la pagina.</p>}
      {!canConfirm&&!uncertain&&<p className="rental-form-hint">Seleziona il cliente, completa il cellulare, aggiungi gli articoli disponibili con prezzo e scegli il pagamento.</p>}
    </section>
  </div>;
}
