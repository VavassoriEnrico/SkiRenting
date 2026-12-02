import { RepairReturnConfirmation } from './RepairReturnConfirmation';
import type { RepairDraft } from './RepairReturnConfirmation';
import { Check, Eye, Plus, Search, Wrench, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';

import { useAuth } from '../../auth/AuthProvider';
import { apiGet, apiPost } from '../../lib/api';
import { sizeLabel } from '../inventory/rental-inventory';
import type { RentalItem } from '../inventory/rental-inventory';
import { RentalUnitDialog } from '../inventory/RentalUnitDialog';
import { historyTime } from '../rentals/rental-history';
import { RepairRentalConfirmation } from './RepairRentalConfirmation';
import { repairTypes } from './repair';
import type { Repair, RepairType } from './repair';

export function RepairsPage() {
  const { session,location } = useAuth();
  return session && location ? <Repairs key={`${location.id}:${session.access_token}`} token={session.access_token} locationId={location.id} locationName={location.name} /> : <p role="status">Seleziona una sede per consultare le riparazioni.</p>;
}

function Repairs({token,locationId,locationName}:{token:string;locationId:string;locationName:string}) {
  const [repairs,setRepairs] = useState<Repair[]|null>(null);
  const [loadError,setLoadError] = useState('');
  const [attempt,setAttempt] = useState(0);
  const [query,setQuery] = useState('');
  const [filter,setFilter] = useState<RepairType|''>('');
  const [adding,setAdding] = useState(false);
  const [returnRequest,setReturnRequest]=useState<{draft:RepairDraft;bookingId:string}|null>(null);
  const [selected,setSelected] = useState<RentalItem|null>(null);
  const [completing,setCompleting] = useState<Repair|null>(null);
  const [code,setCode] = useState('');
  const [type,setType] = useState<RepairType>('edges_and_wax');
  const [notes,setNotes] = useState('');
  const [requestId,setRequestId] = useState(()=>crypto.randomUUID());
  const [saving,setSaving] = useState(false);
  const [error,setError] = useState('');
  const [notice,setNotice] = useState('');
  const [page,setPage] = useState(0);
  const request = useRef<AbortController|null>(null);
  const inFlight = useRef(false);
  useEffect(()=>()=>request.current?.abort(),[]);
  useEffect(()=>{
    const controller = new AbortController();
    setRepairs(null);setLoadError('');
    apiGet<Repair[]>(`/locations/${locationId}/repairs`,token,controller.signal)
      .then(data=>{if(!controller.signal.aborted)setRepairs(data);})
      .catch(cause=>{if(!controller.signal.aborted)setLoadError(cause instanceof Error?cause.message:'Impossibile caricare le riparazioni.');});
    return ()=>controller.abort();
  },[token,locationId,attempt]);
  function edited(){setRequestId(crypto.randomUUID());setError('');setNotice('');}
  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault();if(!code.trim()||inFlight.current)return;
    const controller = new AbortController();request.current=controller;
    inFlight.current=true;setSaving(true);setError('');setNotice('');
    const draft:RepairDraft={repair_id:requestId,code:code.trim(),repair_type:type,notes:notes.trim()||null};
    try{
      await apiPost(`/locations/${locationId}/repairs`,token,draft,controller.signal);
      if(!controller.signal.aborted){setNotice(`Articolo ${code.trim()} segnato in riparazione.`);setCode('');setNotes('');setAdding(false);setRequestId(crypto.randomUUID());setAttempt(value=>value+1);}
    }catch(cause){
      if(!controller.signal.aborted){
        const details=(cause as {details?:{code?:string;booking_id?:string}})?.details;
        if(details?.code==='repair_return_required'&&details.booking_id)setReturnRequest({draft,bookingId:details.booking_id});
        else setError(cause instanceof Error?cause.message:'Impossibile registrare la riparazione.');
      }
    }
    finally{if(!controller.signal.aborted){inFlight.current=false;setSaving(false);}}
  }
  const terms = query.trim().toLocaleLowerCase('it-IT').split(/\s+/);
  const filtered = (repairs||[]).filter(repair=>{
    const text=[repair.item.code,repair.item.variant.brand,repair.item.variant.model,sizeLabel(repair.item.variant),repairTypes[repair.repair_type],repair.notes].join(' ').toLocaleLowerCase('it-IT');
    return (!filter||repair.repair_type===filter)&&terms.every(term=>text.includes(term));
  });
  const currentPage=Math.min(page,Math.max(0,Math.ceil(filtered.length/20)-1));
  return <div className="dashboard-page repairs-page">
    <div className="dashboard-heading">
      <div><div className="page-heading"><span className="heading-icon"><Wrench size={21} aria-hidden="true" /></span><h1>Riparazioni</h1></div><p className="page-description">Sci e snowboard da sistemare · {locationName}</p></div>
      <div className="sales-page-actions"><button className="sales-button" type="button" onClick={()=>setAttempt(value=>value+1)}>Aggiorna</button><button className="sales-button sales-button-primary" type="button" disabled={saving||!!returnRequest} aria-expanded={adding} aria-controls="new-repair-form" onClick={()=>setAdding(value=>!value)}><Plus size={17} aria-hidden="true"/>Nuova riparazione</button></div>
    </div>
    {notice&&<p className="customer-action-notice" role="status">{notice}</p>}
    {adding&&<section id="new-repair-form" className="rentals-panel repair-create" aria-labelledby="new-repair-title">
      <div className="rentals-panel-heading"><h2 id="new-repair-title">Segna un articolo in riparazione</h2><button className="icon-button" type="button" aria-label="Chiudi nuova riparazione" disabled={saving||!!returnRequest} onClick={()=>setAdding(false)}><X size={19}/></button></div>
      <form className="rental-customer-body" onSubmit={submit}>
        <fieldset className="rental-booking-fields rental-form-grid" disabled={saving||!!returnRequest}>
          <label>Codice materiale<input autoFocus required maxLength={200} autoComplete="off" autoCapitalize="characters" value={code} onChange={event=>{setCode(event.target.value.toUpperCase());edited();}} placeholder="Scansiona o scrivi il codice" /></label>
          <label>Intervento<select value={type} onChange={event=>{setType(event.target.value as RepairType);edited();}}>{Object.entries(repairTypes).map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label>
          <label className="rental-form-wide">Note riparazione<textarea rows={2} maxLength={5000} value={notes} onChange={event=>{setNotes(event.target.value);edited();}} /></label>
        </fieldset>
        {error&&<p className="auth-error" role="alert">{error}</p>}
        <button className="sales-button sales-button-primary" type="submit" disabled={saving||!!returnRequest||!code.trim()}>{saving?'Salvataggio…':'Segna in riparazione'}</button>
      </form>
    </section>}
    <div className="category-filters repair-filters" role="group" aria-label="Tipo di intervento">
      <button className={`category-filter${!filter?' is-selected':''}`} type="button" aria-pressed={!filter} onClick={()=>{setFilter('');setPage(0);}}>Tutti</button>
      {Object.entries(repairTypes).map(([value,label])=><button key={value} className={`category-filter${filter===value?' is-selected':''}`} type="button" aria-pressed={filter===value} onClick={()=>{setFilter(value as RepairType);setPage(0);}}>{label}</button>)}
    </div>
    <section className="rentals-panel repairs-list" aria-labelledby="repairs-list-title">
      <div className="rentals-panel-heading"><h2 id="repairs-list-title">Da riparare</h2>{repairs&&<span className="rentals-count">{filtered.length} di {repairs.length}</span>}</div>
      <div className="rentals-filters"><div className="rental-search"><Search size={17} aria-hidden="true" /><label className="sr-only" htmlFor="repair-search">Cerca codice, marca, modello o intervento</label><input id="repair-search" type="search" value={query} placeholder="Codice, marca, modello o intervento…" onChange={event=>{setQuery(event.target.value);setPage(0);}} /></div></div>
      {loadError?<div className="rentals-empty"><p className="auth-error" role="alert">{loadError}</p><button type="button" onClick={()=>setAttempt(value=>value+1)}>Riprova riparazioni</button></div>:!repairs?<p className="rentals-empty" role="status">Caricamento riparazioni…</p>:<>
        <div className="rentals-table-scroll" role="region" aria-label="Riparazioni della sede" tabIndex={0}>
          <table className="rentals-table"><thead><tr><th scope="col">Codice</th><th scope="col">Materiale</th><th scope="col">Misura</th><th scope="col">Intervento</th><th scope="col">In riparazione dal</th><th scope="col">Azioni</th></tr></thead><tbody>
            {filtered.slice(currentPage*20,(currentPage+1)*20).map(repair=><tr key={repair.id} className="inventory-clickable-row" onClick={event=>{if(!(event.target as HTMLElement).closest('button,details'))setSelected(repair.item);}}>
              <th scope="row" className="unit-code">{repair.item.code}</th>
              <td><span className="rental-primary">{repair.item.variant.brand} {repair.item.variant.model}</span><span className="rental-secondary">{repair.item.variant.category.name}</span></td>
              <td>{sizeLabel(repair.item.variant)}</td><td>{repairTypes[repair.repair_type]}{repair.notes&&<details className="repair-notes"><summary>Note</summary><p>{repair.notes}</p></details>}</td><td>{historyTime(repair.sent_at)}</td>
              <td><div className="sales-row-actions"><button className="icon-button" type="button" aria-label={`Vedi articolo ${repair.item.code}`} onClick={()=>setSelected(repair.item)}><Eye size={18}/></button><button className="sales-button" type="button" aria-label={`Segna riparato ${repair.item.code}`} onClick={()=>setCompleting(repair)}><Check size={16} aria-hidden="true"/>Segna riparato</button></div></td>
            </tr>)}
            {filtered.length===0&&<tr><td colSpan={6}><div className="rentals-empty">{repairs.length?'Nessuna riparazione corrisponde alla ricerca.':'Nessuna riparazione da effettuare.'}</div></td></tr>}
          </tbody></table>
        </div>
        {filtered.length>20&&<div className="rental-equipment-pagination history-pagination"><span>{currentPage*20+1}–{Math.min((currentPage+1)*20,filtered.length)} di {filtered.length}</span><div><button className="sales-button" type="button" disabled={currentPage===0} onClick={()=>setPage(currentPage-1)}>Precedenti</button><button className="sales-button" type="button" disabled={(currentPage+1)*20>=filtered.length} onClick={()=>setPage(currentPage+1)}>Successivi</button></div></div>}
      </>}
    </section>
    {returnRequest&&<RepairReturnConfirmation draft={returnRequest.draft} bookingId={returnRequest.bookingId} token={token} locationId={locationId} onClose={()=>setReturnRequest(null)} onSaved={()=>{
      setNotice(`Articolo ${returnRequest.draft.code} rientrato e segnato in riparazione.`);setReturnRequest(null);setCode('');setNotes('');setAdding(false);setRequestId(crypto.randomUUID());setAttempt(value=>value+1);
    }}/>}
    {selected&&<RentalUnitDialog item={selected} token={token} source={{id:locationId,name:locationName}} destinations={[]} directTransfer onClose={()=>setSelected(null)} onTransferred={()=>{setSelected(null);setAttempt(value=>value+1);}}/>}
    {completing&&<RepairRentalConfirmation key={completing.id} forRental={false} item={{...completing.item,open_repair:{id:completing.id,repair_type:completing.repair_type,sent_at:completing.sent_at}}} token={token} locationId={locationId} onClose={()=>setCompleting(null)} onCompleted={()=>{
      setRepairs(current=>current?.filter(repair=>repair.id!==completing.id)||null);
      setNotice(`Articolo ${completing.item.code} riparato e nuovamente disponibile.`);setCompleting(null);
    }}/>}
  </div>;
}
