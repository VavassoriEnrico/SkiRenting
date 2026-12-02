import { ChevronDown, ChevronUp } from 'lucide-react';

// Le frecce spostano il prezzo di un euro; i centesimi restano inseribili a mano.
export function RatePriceInput({id,form,label,value,disabled=false,onChange}:{
  id?:string;form?:string;label:string;value:string;disabled?:boolean;onChange:(value:string)=>void;
}){
  const amount=value===''?0:Number(value);
  const maximum=9999999999.99;
  function shift(delta:number){
    if(disabled||!Number.isFinite(amount))return;
    const cents=Math.max(0,Math.min(999999999999,Math.round(amount*100)+delta*100));
    onChange((cents/100).toFixed(2));
  }
  return <div className="rate-price-control">
    <input id={id} form={form} className="rate-price-input" type="number" min="0" max={maximum} step="0.01" inputMode="decimal" placeholder="Da configurare" aria-label={label} value={value} disabled={disabled} onChange={event=>onChange(event.target.value)} onKeyDown={event=>{
      if(event.key==='ArrowUp'||event.key==='ArrowDown'){event.preventDefault();shift(event.key==='ArrowUp'?1:-1);}
    }}/>
    <div className="rate-price-steppers">
      <button type="button" aria-label={`Aumenta di 1 € · ${label}`} title="Aumenta di 1 €" disabled={disabled||!Number.isFinite(amount)||amount>=maximum} onClick={()=>shift(1)}><ChevronUp size={13} aria-hidden="true"/></button>
      <button type="button" aria-label={`Diminuisci di 1 € · ${label}`} title="Diminuisci di 1 €" disabled={disabled||!Number.isFinite(amount)||amount<=0} onClick={()=>shift(-1)}><ChevronDown size={13} aria-hidden="true"/></button>
    </div>
  </div>;
}
