import { CircleCheck } from 'lucide-react';
import { Link } from 'react-router-dom';
import { SaleReceiptButton } from '../documents/SaleReceiptButton';
import { saleDate, saleMoney } from './sale';
import type { SavedSale } from './sale';

export function SaleSuccess({sale,token,locationName,onNew}:{sale:SavedSale;token:string;locationName:string;onNew:()=>void}){
  const customer=sale.customer_snapshot;
  return <div className="dashboard-page"><section className="operations-preview" aria-labelledby="sale-confirmed-title"><div className="page-heading"><span className="heading-icon"><CircleCheck size={23} aria-hidden="true"/></span><h1 id="sale-confirmed-title">Vendita n. {sale.sale_number} {sale.deleted_at?'annullata':'confermata'}</h1></div>
    <p className="page-description">{sale.deleted_at?'Questa vendita è stata annullata.':`La vendita di ${customer.first_name} ${customer.last_name} è stata salvata.`}</p>
    <dl className="sale-details-grid rental-recap-details"><div><dt>Sede</dt><dd>{locationName}</dd></div><div><dt>Data e ora</dt><dd>{saleDate(sale.created_at)}</dd></div><div><dt>Articoli venduti</dt><dd>{sale.items.reduce((sum,item)=>sum+item.quantity,0)}</dd></div><div><dt>Metodo di pagamento</dt><dd>{sale.payment_method}</dd></div><div><dt>Totale vendita</dt><dd>{saleMoney(sale.total)}</dd></div></dl>
    {sale.notes&&<div className="rental-booking-notes"><h3>Note vendita</h3><p>{sale.notes}</p></div>}
    <div className="rental-success-actions"><SaleReceiptButton saleId={sale.id} token={token} locationId={sale.location_id} locationName={locationName}/><button className="sales-button sales-button-primary" type="button" onClick={onNew}>Nuova vendita</button><Link className="sales-button" to="/vendite">Apri storico vendite</Link></div>
  </section></div>;
}
