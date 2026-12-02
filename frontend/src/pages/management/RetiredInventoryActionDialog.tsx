import { RotateCcw, Trash2, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { apiDelete, apiPost } from '../../lib/api';

type Props = { id: string; name: string; locationId: string; locationName: string; quantity?: number; kind: 'rental' | 'sale'; action: 'hide' | 'reactivate'; token: string; onClose: () => void; onDone: () => void };
export function RetiredInventoryActionDialog({id,name,locationId,locationName,quantity,kind,action,token,onClose,onDone}:Props){
  const dialog=useRef<HTMLDialogElement>(null),request=useRef<AbortController|null>(null),pending=useRef(false);
  const [busy,setBusy]=useState(false),[error,setError]=useState('');
  const restoring=action==='reactivate';
  useEffect(()=>{dialog.current?.showModal();return()=>request.current?.abort();},[]);
  function close(){if(!pending.current)onClose();}
  async function submit(){
    if(pending.current)return;pending.current=true;setBusy(true);setError('');
    const c=new AbortController();request.current=c;
    try{
      const path=`/locations/${locationId}/retired-inventory/${kind}/${id}`;
      if(restoring)await apiPost(`${path}/reactivate`,token,{},c.signal);
      else await apiDelete(path,token,c.signal);
      if(!c.signal.aborted)onDone();
    }catch(cause){if(!c.signal.aborted)setError(cause instanceof Error?cause.message:'Operazione non riuscita.');}
    finally{if(!c.signal.aborted){pending.current=false;setBusy(false);}}
  }
  return <dialog ref={dialog} className="sale-dialog" aria-labelledby="retired-action-title" onCancel={e=>{e.preventDefault();close();}}>
    <div className="sale-dialog-header"><h2 id="retired-action-title">{restoring?'Riattiva articolo vendita':'Elimina articolo dai dismessi'}</h2><button className="icon-button" type="button" aria-label="Chiudi conferma" disabled={busy} onClick={close}><X size={20}/></button></div>
    <div className="sale-dialog-body"><p><strong>{name}</strong> · {locationName}</p>{restoring?<p>L’articolo tornerà nel magazzino vendite di {locationName} con la quantità conservata alla dismissione: <strong>{quantity} pezzi</strong>.</p>:<p>L’articolo verrà rimosso dall’elenco dei dismessi. Noleggi, riparazioni, vendite e carichi precedenti rimarranno conservati.</p>}{error&&<p role="alert" className="auth-error">{error}</p>}</div>
    <div className="sale-dialog-footer"><button className="sales-button" type="button" disabled={busy} onClick={close}>Annulla</button><button className={`sales-button ${restoring?'sales-button-primary':'customer-delete-confirm'}`} type="button" disabled={busy} onClick={()=>void submit()}>{restoring?<RotateCcw size={16}/>:<Trash2 size={16}/>} {busy?'Salvataggio…':restoring?'Conferma riattivazione':'Elimina dai dismessi'}</button></div>
  </dialog>;
}
