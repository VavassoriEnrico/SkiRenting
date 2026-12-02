import { demoSaleReceipt } from './sale-receipt-demo';
import { rentalDocumentLogo } from './rental-document-logo';
import { Download, FileText, RotateCcw } from 'lucide-react';
import { useEffect, useState } from 'react';
import { defaultRentalDocumentSettings, demoRentalDocument } from './rental-document-demo';
import './rental-document.css';

export function RentalDocumentTemplatePage({mode='rental'}:{mode?:'rental'|'sale'}){
  const isSale=mode==='sale';
  const [settings,setSettings]=useState({...defaultRentalDocumentSettings});
  const [url,setUrl]=useState('');
  const [error,setError]=useState('');
  const [attempt,setAttempt]=useState(0);
  useEffect(()=>{
    let active=true;let next='';setError('');setUrl('');
    (async()=>{
      let pdf;
      if(isSale){
        const {createSaleReceipt}=await import('./sale-receipt-pdf');if(!active)return;
        pdf=createSaleReceipt(demoSaleReceipt,'Madesimo',settings,true);
      }else{
        const {createRentalDocument}=await import('./rental-document-pdf');if(!active)return;
        pdf=createRentalDocument(demoRentalDocument,settings);
      }
      next=URL.createObjectURL(pdf.output('blob'));setUrl(next);
    })().catch(()=>{if(active)setError('Impossibile creare l’anteprima PDF. Riprova.');});
    return()=>{active=false;if(next)URL.revokeObjectURL(next);};
  },[settings,attempt,isSale]);
  return <div className="dashboard-page rental-template-page"><div className="dashboard-heading"><div><div className="page-heading"><span className="heading-icon"><FileText size={21}/></span><h1>{isSale?'Modello ricevuta vendita':'Modello scheda noleggio'}</h1></div><p className="page-description">Una bozza con dati di prova da rivedere insieme al proprietario.</p></div><a className="sales-button sales-button-primary" href={url||undefined} download={isSale?'ricevuta-vendita-demo.pdf':'scheda-noleggio-demo.pdf'}><Download size={17}/>Scarica PDF di prova</a></div>
  <div className="rental-template-layout"><section className="rental-template-editor" aria-labelledby="template-settings"><h2 id="template-settings">Intestazione e testi</h2><img className="rental-template-logo" src={rentalDocumentLogo} alt="Logo Powder Ski Rent"/><p className="rental-form-hint">Puoi provare i testi nell’anteprima. Le modifiche restano in questa pagina fino alla sua chiusura; scarica il PDF per conservare la bozza.</p>
  <label>Nome del noleggio<input maxLength={100} value={settings.businessName} onChange={e=>setSettings(s=>({...s,businessName:e.target.value}))}/></label>
  <label>Indirizzo<textarea maxLength={200} value={settings.businessAddress} onChange={e=>setSettings(s=>({...s,businessAddress:e.target.value}))}/></label>
  <label>Contatti e partita IVA<textarea maxLength={250} value={settings.businessContacts} onChange={e=>setSettings(s=>({...s,businessContacts:e.target.value}))}/></label>
  {!isSale&&<label>Condizioni del noleggio<textarea rows={6} maxLength={3000} value={settings.conditions} onChange={e=>setSettings(s=>({...s,conditions:e.target.value}))}/></label>}
  <button className="sales-button" type="button" onClick={()=>setSettings({...defaultRentalDocumentSettings})}><RotateCcw size={16}/>Ripristina bozza</button>
  <p className="rental-form-hint">{isSale?'Esempio con più articoli, quantità e pagamento. Non viene creata alcuna vendita.':'Esempio: 3 giorni, due pack, casco, sconto albergo e acconto. Non viene creata alcuna prenotazione.'}</p>
  </section><section className="rental-template-preview" aria-labelledby="template-preview"><h2 id="template-preview">Anteprima PDF</h2>{error&&<p className="auth-error" role="alert">{error}<button className="sales-button" onClick={()=>setAttempt(n=>n+1)}>Riprova anteprima</button></p>}{!url&&!error&&<p role="status">Creazione anteprima…</p>}{url&&<><iframe title={isSale?'Anteprima ricevuta vendita con dati di prova':'Anteprima scheda noleggio con dati di prova'} src={url}/><p className="rental-form-hint">Se l’anteprima non è disponibile, <a href={url} target="_blank" rel="noreferrer">apri il PDF</a> oppure scaricalo. Lo stesso file potrà essere condiviso via email o WhatsApp.</p></>}</section></div></div>;
}
