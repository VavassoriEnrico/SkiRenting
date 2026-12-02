import { useEffect, useState } from 'react';
import { apiGet } from '../../lib/api';
import { historyTime } from './rental-history';
import type { HistoryDetails } from './rental-history';
type Exchange = {id:string;created_at:string;previous_item:HistoryDetails['items'][number];replacement_item:HistoryDetails['items'][number]};
export function RentalExchangeHistory({booking,locationId,token}:{booking:HistoryDetails;locationId:string;token:string}){
  const [rows,setRows]=useState<Exchange[]>([]);
  const [error,setError]=useState('');
  useEffect(()=>{
    const controller=new AbortController();setRows([]);setError('');
    apiGet<Exchange[]>(`/locations/${locationId}/rental-bookings/${booking.id}/exchanges`,token,controller.signal)
      .then(data=>{if(!controller.signal.aborted)setRows(data);})
      .catch(cause=>{if(!controller.signal.aborted)setError(cause instanceof Error?cause.message:'Storico sostituzioni non disponibile.');});
    return ()=>controller.abort();
  },[booking.id,booking.updated_at,locationId,token]);
  if(!rows.length&&!error)return null;
  return <section className="sale-detail-section rental-detail-fold-section"><details className="rental-detail-fold"><summary><h3>Sostituzioni materiale</h3></summary>{error?<p className="auth-error" role="alert">{error}</p>:<div className="rentals-table-scroll"><table className="rentals-table"><thead><tr><th>Data e ora del cambio</th><th>Articolo rientrato</th><th>Articolo consegnato</th></tr></thead><tbody>{rows.map(row=><tr key={row.id}><td>{historyTime(row.created_at)}</td><td><strong>{row.previous_item.code_snapshot}</strong> · {row.previous_item.brand_snapshot} {row.previous_item.model_snapshot} · {row.previous_item.size_snapshot||'—'}</td><td><strong>{row.replacement_item.code_snapshot}</strong> · {row.replacement_item.brand_snapshot} {row.replacement_item.model_snapshot} · {row.replacement_item.size_snapshot||'—'}</td></tr>)}</tbody></table></div>}</details></section>;
}
