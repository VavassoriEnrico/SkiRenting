import type { HistoryDetails } from '../rentals/rental-history';
import { historyStatus } from '../rentals/rental-history';
import { moneyToCents } from '../operations/rental-payment';
import { validateReportPeriod } from './report-period';
import type { ReportPeriod } from './report-period';
export type RentalReportScope={view:'all'|'current'|'history';kind:'all'|'daily'|'seasonal';seasonId?:string;seasonName?:string};
export type RentalSummaryRequest={locationId:string;locationName:string;period:ReportPeriod;scope:RentalReportScope;generatedAt?:Date;demo?:boolean};
export function rentalScopeLabel(scope:RentalReportScope){return [scope.view==='current'?'Attuali':scope.view==='history'?'Storico':'Tutti i noleggi',scope.kind==='daily'?'Giornalieri':scope.kind==='seasonal'?'Stagionali':'Tutti i tipi',scope.seasonName].filter(Boolean).join(' · ');}
export function rentalSummaryCents(value:string|null){
  if(value===null)return null;
  const text=String(value),negative=text.startsWith('-'),cents=moneyToCents(negative?text.slice(1):text);
  if(cents===null)throw new Error('Un importo del riepilogo noleggi non è valido.');
  return negative?-cents:cents;
}
function add(a:number,b:number){const sum=a+b;if(!Number.isSafeInteger(sum))throw new Error('Importi o quantità oltre il limite consentito.');return sum;}
export function prepareRentalSummary(bookings:(HistoryDetails&{deleted_at?:string|null})[],request:RentalSummaryRequest){
  validateReportPeriod(request.period);const {scope,period}=request;
  const rows=[...new Map(bookings.map(row=>[row.id,row])).values()].filter(row=>{
    const state=historyStatus(row),closed=['completed','awaiting_payment','imported'].includes(state);
    return row.location_id===request.locationId&&!row.deleted_at&&row.status!=='cancelled'&&state!=='cancelled'
      &&(scope.view==='all'||closed===(scope.view==='history'))
      &&(scope.kind==='all'||(scope.kind==='seasonal'?row.rental_kind==='seasonal':!row.is_legacy&&row.rental_kind!=='seasonal'))
      &&(!scope.seasonId||row.season_id===scope.seasonId)
      &&(period.mode==='all'||(row.ends_on>=period.startsOn&&row.starts_on<=period.endsOn));
  }).sort((a,b)=>a.starts_on.localeCompare(b.starts_on)||a.booking_number-b.booking_number||a.id.localeCompare(b.id));
  let total=0,paid=0,balance=0,unknownTotal=0,unknownBalance=0,items=0,legacy=0,recordedPayments=0,methodTotal=0;
  const methods=new Map<string,{name:string;count:number;cents:number}>();
  for(const row of rows){
    const amount=rentalSummaryCents(row.total),residual=rentalSummaryCents(row.balance);
    if(amount===null)unknownTotal++;else total=add(total,amount);
    if(residual===null)unknownBalance++;else balance=add(balance,residual);
    paid=add(paid,rentalSummaryCents(row.paid_amount)!);items=add(items,row.items.length);if(row.is_legacy)legacy++;
    for(const payment of row.payments){
      const cents=rentalSummaryCents(payment.amount)!,name=payment.payment_method.trim()||'Non indicato',key=name.toLocaleLowerCase('it-IT');
      const method=methods.get(key)||{name,count:0,cents:0};method.count++;method.cents=add(method.cents,cents);methods.set(key,method);
      methodTotal=add(methodTotal,cents);recordedPayments++;
    }
  }
  return {rows,count:rows.length,items,total,paid,balance,unknownTotal,unknownBalance,legacy,recordedPayments,unattributed:paid-methodTotal,methods:[...methods.values()].sort((a,b)=>a.name.localeCompare(b.name,'it'))};
}
