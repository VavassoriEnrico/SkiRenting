import { DeleteRentalItemsDialog } from './DeleteRentalItemsDialog';
import { DeleteSaleStockDialog } from './DeleteSaleStockDialog';
import type { SaleStock } from './general-inventory';
import { Archive, X } from 'lucide-react';
import { useEffect,useRef,useState } from 'react';
import type { Location } from '../../lib/api';
import { repairTypes } from '../repairs/repair';
import { rentalStatuses, variantFields } from './rental-inventory';
import { rowQuantity, salePrice } from './general-inventory';
import { RentalUnitDialog } from './RentalUnitDialog';
import { RentalInventoryRates } from './RentalInventoryRates';
import type { TransferResult } from './RentalItemTransfer';
import type { GeneralItem, GeneralRow } from './general-inventory';

export function GeneralInventoryDialog({row,locations,onClose,mode='rental',token,onTransferred,onDeleted,onArchived}:{row:GeneralRow;locations:Location[];onClose:()=>void;mode?:'rental'|'sale';token?:string;onTransferred?:(result:TransferResult,name:string)=>void;onDeleted?:(id:string)=>void;onArchived?:(ids:string[])=>void}){
  const dialog=useRef<HTMLDialogElement>(null);
  const [deleting,setDeleting]=useState<SaleStock|null>(null);
  const [archiving,setArchiving]=useState<GeneralItem|null>(null);
  const [viewed,setViewed]=useState<GeneralItem|null>(null);
  const groups = [...new Map(row.units.map(unit => [unit.group.id, unit.group])).values()];
  useEffect(()=>{dialog.current?.showModal();},[]);
  return <dialog ref={dialog} className={`sale-dialog general-inventory-dialog inventory-stock-dialog general-inventory-stock-dialog${mode==='sale'?' general-sale-stock-dialog':''}`} aria-labelledby="general-inventory-dialog-title" onClose={()=>{if(!viewed&&!deleting&&!archiving)onClose();}} onCancel={event=>{if(viewed||deleting||archiving)event.preventDefault();else onClose();}} onClick={event=>{
    if(viewed||deleting||archiving||event.target!==event.currentTarget)return;
    const rect=event.currentTarget.getBoundingClientRect();
    if(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom)onClose();
  }}>
    <div className="sale-dialog-header"><div><p className="sale-dialog-eyebrow">Magazzino generale {mode==='sale'?'vendite':'noleggi'} · {row.variant.category.name}</p><h2 id="general-inventory-dialog-title">{row.variant.brand} {row.variant.model}</h2><p className="page-description">{rowQuantity(row)} esemplari complessivi</p></div><button type="button" className="icon-button" aria-label="Chiudi elenco esemplari" disabled={Boolean(viewed||deleting||archiving)} autoFocus onClick={onClose}><X size={20} aria-hidden="true" /></button></div>
    <div className="sale-dialog-body"><section className="sale-detail-section">
      <h3>Scheda materiale</h3>
      <dl className="sale-details-grid">{mode==='sale'&&<div><dt>Categoria vendita</dt><dd>{row.stocks?.[0]?.variant.sale_details?.category_label||'—'}</dd></div>}{variantFields(row.variant).map(field=><div key={field.label}><dt>{field.label}</dt><dd>{field.value}</dd></div>)}{mode==='rental'&&<><div><dt>Gruppo noleggio</dt><dd>{groups.map(group=>group.name).join(', ') || '—'}</dd></div><div><dt>Quantità</dt><dd>{rowQuantity(row)}</dd></div></>}</dl>
    </section>
      {mode==='rental'&&token&&groups.map(group=><RentalInventoryRates key={group.id} token={token} groupId={group.id} groupName={group.name} title={groups.length > 1 ? `Tariffa · ${group.name}` : 'Tariffa'} />)}
      {mode==='sale'&&<p className="rental-form-hint">Archivia sposta negli articoli dismessi l’intera giacenza della variante nella sede indicata.</p>}
      {mode==='sale'?locations.map(location=>{
        const stocks=(row.stocks||[]).filter(stock=>stock.location.id===location.id);
        const quantity=stocks.reduce((total,stock)=>total+stock.quantity,0);
        return <section key={location.id} className="general-location-section" aria-labelledby={`general-location-${location.id}`}>
          <div className="general-location-heading"><h3 id={`general-location-${location.id}`}>{location.name}</h3><span className="rentals-count">{quantity} esemplari</span></div>
          {stocks.length===0?<p className="rental-form-hint">Nessun esemplare in questa sede.</p>:<div className="rentals-table-scroll" role="region" aria-label={`Esemplari a ${location.name}`} tabIndex={0}>
            <table className="rentals-table general-sale-stock-table"><thead><tr><th scope="col">Quantità</th><th scope="col">Prezzo unitario</th><th scope="col">Azioni</th></tr></thead>
              <tbody>{stocks.map(stock=><tr key={stock.id}><td>{stock.quantity}</td><td>{salePrice(stock.price)}{stock.notes&&<details className="general-sale-stock-notes"><summary>Note</summary><p>{stock.notes}</p></details>}</td><td><button className="sales-button" type="button" aria-label={`Archivia ${stock.variant.brand} ${stock.variant.model} da ${location.name}`} disabled={!token||!onDeleted} onClick={()=>setDeleting(stock)}><Archive size={17} aria-hidden="true"/>Archivia</button></td></tr>)}</tbody>
            </table>
          </div>}
        </section>;
      }):locations.map(location=>{
        const units=row.units.filter(unit=>unit.location.id===location.id).sort((a,b)=>a.code.localeCompare(b.code,'it',{numeric:true}));
        return <section key={location.id} className="general-location-section" aria-labelledby={`general-location-${location.id}`}><div className="general-location-heading"><h3 id={`general-location-${location.id}`}>{location.name}</h3><span className="rentals-count">{units.length} esemplari</span></div>{units.length===0?<p className="rental-form-hint">Nessun esemplare in questa sede.</p>:<div role="region" aria-label={`Esemplari a ${location.name}`}><ul className="inventory-detail-codes">{units.map(unit=><li key={unit.id}><span className="unit-code">{unit.code}</span><div className="sales-row-actions"><button className="sales-button inventory-transfer-button" type="button" aria-label={`Vedi ${unit.code}`} disabled={!token} onClick={()=>setViewed(unit)}>Vedi</button><button className="icon-button customer-delete-button" type="button" title="Dismetti esemplare" aria-label={`Dismetti esemplare ${unit.code}`} disabled={!token||!onArchived||unit.is_generic} onClick={()=>setArchiving(unit)}><Archive size={17} aria-hidden="true" /></button></div><div className="general-unit-description"><span className={unit.open_repair?'repair-badge':'rental-secondary'}>{unit.open_repair?`In riparazione · ${repairTypes[unit.open_repair.repair_type]}`:rentalStatuses[unit.status]}</span><span>{unit.group.name}</span>{(!unit.is_rentable||!unit.is_bookable)&&<span>Noleggio disabilitato</span>}</div></li>)}</ul></div>}</section>;
      })}
      {mode==='rental'&&<p className="rental-form-hint">Ogni codice identifica un esemplare distinto. Lo stato di magazzino non indica la disponibilità per le date di un noleggio.</p>}
      {archiving&&token&&<DeleteRentalItemsDialog items={[archiving]} token={token} locationId={archiving.location.id} locationName={archiving.location.name} onClose={()=>setArchiving(null)} onDeleted={ids=>{onArchived?.(ids);setArchiving(null);}}/>}
      {deleting&&token&&<DeleteSaleStockDialog item={deleting} token={token} locationId={deleting.location.id} locationName={deleting.location.name} onClose={()=>setDeleting(null)} onDeleted={id=>{onDeleted?.(id);setDeleting(null);}}/>}
      {viewed&&token&&<RentalUnitDialog className="inventory-stock-dialog rental-stock-unit-dialog" key={viewed.id} item={viewed} token={token} source={viewed.location} destinations={locations.filter(location=>location.id!==viewed.location.id)} directTransfer onClose={()=>setViewed(null)} onTransferred={(result,name)=>{onTransferred?.(result,name);setViewed(null);}} />}
    </div><div className="sale-dialog-footer"><button className="sales-button" type="button" disabled={Boolean(viewed||deleting||archiving)} onClick={onClose}>Chiudi</button></div>
  </dialog>;
}
