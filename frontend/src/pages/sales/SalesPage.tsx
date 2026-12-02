import { DeleteSaleDialog } from './DeleteSaleDialog';
import './sale-checkout.css';
import { useEffect, useRef, useState } from 'react';
import { Banknote, Eye, ReceiptText, Search, ShoppingBag, Users, X, Trash2 } from 'lucide-react';
import { useAuth } from '../../auth/AuthProvider';
import { apiGet } from '../../lib/api';
import { StatCard } from '../../components/ui/StatCard';
import { materialDetails, saleDate, saleMoney } from './sale';
import type { SavedSale } from './sale';

export function SalesPage(){
  const {session,location}=useAuth();
  return session&&location?<History key={`${session.access_token}:${location.id}`} token={session.access_token} locationId={location.id} locationName={location.name}/>:<p role="status">Seleziona una sede per vedere le vendite.</p>;
}
function History({token,locationId,locationName}:{token:string;locationId:string;locationName:string}){
  const [sales,setSales]=useState<SavedSale[]|null>(null),[error,setError]=useState(''),[attempt,setAttempt]=useState(0);
  const [deleting,setDeleting]=useState<SavedSale|null>(null);
  const [query,setQuery]=useState(''),[category,setCategory]=useState(''),[page,setPage]=useState(0),[selected,setSelected]=useState<SavedSale|null>(null);
  useEffect(()=>{const c=new AbortController();setError('');apiGet<SavedSale[]>(`/locations/${locationId}/sales`,token,c.signal).then(data=>{if(!c.signal.aborted)setSales(data);}).catch(cause=>{if(!c.signal.aborted)setError(cause instanceof Error?cause.message:'Impossibile caricare le vendite.');});return()=>c.abort();},[token,locationId,attempt]);
  const categories=[...new Map((sales||[]).flatMap(s=>s.items.map(i=>[i.material_snapshot.category_id,i.material_snapshot.category] as const))).entries()];
  const text=query.trim().toLocaleLowerCase('it-IT');const phone=text.replace(/[\s()+.\-]/g,'');
  const filtered=(sales||[]).filter(s=>{
    const c=s.customer_snapshot;const search=[c.first_name,c.last_name,`${c.last_name} ${c.first_name}`,c.email,c.phone,s.sale_number,...s.items.flatMap(i=>[i.material_snapshot.brand,i.material_snapshot.model,i.material_snapshot.category])].join(' ').toLocaleLowerCase('it-IT');
    return (!category||s.items.some(i=>i.material_snapshot.category_id===category))&&(search.includes(text)||(/^\d+$/.test(phone)&&(c.phone||'').replace(/[\s()+.\-]/g,'').includes(phone)));
  });
  const visible=filtered.slice(page*50,(page+1)*50);
  return <div className="dashboard-page sales-page"><div className="dashboard-heading"><div><div className="page-heading"><span className="heading-icon"><ShoppingBag size={21}/></span><h1>Storico vendite</h1></div><p className="page-description">Vendite registrate a {locationName}, con articoli, cliente e pagamento.</p></div></div>
    <section className="stats-section tone-indigo rentals-summary"><div className="stats-grid"><StatCard label="Vendite totali" value={String(sales?.length||0)} detail="Tutto lo storico della sede" icon={ReceiptText}/><StatCard label="Totale vendite" value={saleMoney((sales||[]).reduce((sum,s)=>sum+Math.round(Number(s.total)*100),0)/100)} detail="Importo complessivo" icon={Banknote}/><StatCard label="Acquirenti" value={String(new Set((sales||[]).map(s=>s.customer_id)).size)} detail="Clienti distinti" icon={Users}/></div></section>
    {error&&<div className="auth-error" role="alert">{error}<button className="sales-button" type="button" onClick={()=>setAttempt(n=>n+1)}>Riprova</button></div>}
    <section className="rentals-panel"><div className="rentals-panel-heading"><h2>Vendite</h2><span role="status">{filtered.length} di {sales?.length||0}</span></div><div className="rentals-filters"><div className="rental-search"><Search size={17}/><input type="search" aria-label="Cerca vendite" placeholder="Nome, cognome, email, cellulare o articolo…" value={query} onChange={e=>{setQuery(e.target.value);setPage(0);}}/></div><select aria-label="Tipo di materiale venduto" value={category} onChange={e=>{setCategory(e.target.value);setPage(0);}}><option value="">Tutti i materiali</option>{categories.map(([id,name])=><option key={id} value={id}>{name}</option>)}</select></div>
      {!sales&&!error&&<p role="status">Caricamento vendite…</p>}
      <div className="rentals-table-scroll"><table className="rentals-table"><thead><tr><th>Vendita</th><th>Acquirente</th><th>Articoli</th><th>Data e ora</th><th>Pagamento</th><th>Totale</th><th>Azioni</th></tr></thead><tbody>{visible.map(s=><tr key={s.id}><td><button className="sale-id-link" onClick={()=>setSelected(s)}>N. {s.sale_number}</button></td><td>{s.customer_snapshot.first_name} {s.customer_snapshot.last_name}<span className="rental-secondary">{s.customer_snapshot.email}</span><span className="rental-secondary">{s.customer_snapshot.phone}</span></td><td>{s.items.map(i=><span className="rental-secondary" key={i.id}>{i.quantity} × {i.material_snapshot.brand} {i.material_snapshot.model}</span>)}</td><td>{saleDate(s.created_at)}</td><td>{s.payment_method}</td><td>{saleMoney(s.total)}</td><td><button className="icon-button" aria-label={`Apri vendita ${s.sale_number}`} onClick={()=>setSelected(s)}><Eye size={17}/></button><button type="button" className="icon-button customer-delete-button" aria-label={`Elimina vendita ${s.sale_number}`} onClick={()=>setDeleting(s)}><Trash2 size={17}/></button></td></tr>)}{sales&&!visible.length&&<tr><td colSpan={7}>Nessuna vendita da mostrare.</td></tr>}</tbody></table></div>
      {filtered.length>50&&<div className="rental-customer-actions"><button className="sales-button" disabled={!page} onClick={()=>setPage(p=>p-1)}>Precedente</button><span>Pagina {page+1} di {Math.ceil(filtered.length/50)}</span><button className="sales-button" disabled={(page+1)*50>=filtered.length} onClick={()=>setPage(p=>p+1)}>Successiva</button></div>}
    </section>{deleting&&<DeleteSaleDialog sale={deleting} token={token} locationId={locationId} onClose={()=>setDeleting(null)} onDeleted={()=>{setSales(current=>current?.filter(s=>s.id!==deleting.id)||[]);setDeleting(null);setSelected(null);setPage(0);}}/>}{selected&&<RealSaleDetails sale={selected} onClose={()=>setSelected(null)}/>}
  </div>;
}
function RealSaleDetails({sale,onClose}:{sale:SavedSale;onClose:()=>void}){
  const ref=useRef<HTMLDialogElement>(null);
  useEffect(()=>{ref.current?.showModal();},[]);
  const c=sale.customer_snapshot;
  return <dialog ref={ref} className="sale-dialog" onCancel={e=>{e.preventDefault();onClose();}} aria-labelledby="sale-details-title"><div className="sale-dialog-header"><h2 id="sale-details-title">Vendita n. {sale.sale_number}</h2><button className="icon-button" aria-label="Chiudi dettaglio vendita" onClick={onClose}><X size={20}/></button></div><div className="sale-dialog-body"><p><strong>{c.first_name} {c.last_name}</strong><br/>{c.email||'Email non indicata'} · {c.phone||'Cellulare non indicato'}</p><p>{saleDate(sale.created_at)} · {sale.payment_method}</p><div className="rentals-table-scroll"><table className="rentals-table"><thead><tr><th>Tipo</th><th>Marca / modello</th><th>Caratteristiche</th><th>Quantità</th><th>Prezzo unitario</th><th>Totale</th></tr></thead><tbody>{sale.items.map(i=><tr key={i.id}><td>{i.material_snapshot.category}{i.material_snapshot.category_label&&<span className="rental-secondary">{i.material_snapshot.category_label}</span>}</td><td>{i.material_snapshot.brand} {i.material_snapshot.model}{i.material_snapshot.year&&<span className="rental-secondary">Anno {i.material_snapshot.year}</span>}</td><td>{materialDetails(i.material_snapshot.details)}</td><td>{i.quantity}</td><td>{saleMoney(i.unit_price)}</td><td>{saleMoney(i.total)}</td></tr>)}</tbody></table></div>{sale.notes&&<p>Note: {sale.notes}</p>}<p className="sale-grand-total">Totale <strong>{saleMoney(sale.total)}</strong></p></div><div className="sale-dialog-footer"><button className="sales-button" onClick={onClose}>Chiudi</button></div></dialog>;
}
