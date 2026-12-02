import { Download } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { apiGet } from '../../lib/api';
import type { SavedSale } from '../sales/sale';

export function SaleReceiptButton({saleId,locationId,locationName,token,compact=false}:{saleId:string;locationId:string;locationName:string;token:string;compact?:boolean}){
  const [busy,setBusy]=useState(false),[error,setError]=useState('');
  const pending=useRef(false),request=useRef<AbortController|null>(null);
  useEffect(()=>()=>request.current?.abort(),[]);
  async function download(){
    if(pending.current)return;pending.current=true;setBusy(true);setError('');
    const c=new AbortController();request.current=c;
    try{
      const [sale,{downloadSaleReceipt}]=await Promise.all([
        apiGet<SavedSale>(`/locations/${locationId}/sales/${saleId}`,token,c.signal),import('./sale-receipt-pdf'),
      ]);
      if(!c.signal.aborted)downloadSaleReceipt(sale,locationName);
    }catch(cause){if(!c.signal.aborted)setError(cause instanceof Error?cause.message:'Impossibile creare la ricevuta.');}
    finally{if(!c.signal.aborted){pending.current=false;setBusy(false);}}
  }
  return <><button type="button" className={compact?'icon-button':'sales-button'} title="Scarica ricevuta vendita" aria-label={compact?`Scarica ricevuta vendita ${saleId}`:undefined} disabled={busy} onClick={()=>void download()}><Download size={16} aria-hidden="true"/>{!compact&&(busy?'Preparazione PDF…':'Scarica ricevuta vendita')}</button>{error&&<p role="alert" className="auth-error">{error}</p>}</>;
}
