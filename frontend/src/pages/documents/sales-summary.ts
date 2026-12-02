import { validateReportPeriod, reportDate, reportPeriodLabel } from './report-period';
import type { ReportPeriod } from './report-period';
import type { SavedSale } from '../sales/sale';
import { moneyToCents } from '../operations/rental-payment';

export type SalesSummaryPeriod = ReportPeriod;
export type SalesSummaryRequest = { locationId: string; locationName: string; period: SalesSummaryPeriod; generatedAt?: Date; demo?: boolean };
const localDate=new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/Rome',year:'numeric',month:'2-digit',day:'2-digit'});
export function saleLocalDate(timestamp:string){
  const date=new Date(timestamp);
  if(!Number.isFinite(date.getTime()))throw new Error('Una data dello storico vendite non è valida.');
  const parts=localDate.formatToParts(date);
  const part=(type:string)=>parts.find(value=>value.type===type)!.value;
  return `${part('year')}-${part('month')}-${part('day')}`;
}
export const validateSummaryPeriod=validateReportPeriod;
function add(a:number,b:number){
  const sum=a+b;if(!Number.isSafeInteger(sum))throw new Error('Gli importi del riepilogo superano il limite consentito.');return sum;
}
export function salesSummaryMoney(value:string){
  const cents=moneyToCents(String(value));
  if(cents===null)throw new Error('Un importo della vendita non è valido. Verifica lo storico.');
  return cents;
}
export const summaryEuros=(cents:number)=>new Intl.NumberFormat('it-IT',{style:'currency',currency:'EUR'}).format(cents/100);
export const summaryDate=reportDate;
export function summaryPeriodLabel(period:SalesSummaryPeriod){return reportPeriodLabel(period,'Tutte le vendite');}

export function prepareSalesSummary(sales:SavedSale[],locationId:string,period:SalesSummaryPeriod){
  validateSummaryPeriod(period);
  const unique=[...new Map(sales.map(sale=>[sale.id,sale])).values()];
  const selected=unique.filter(sale=>sale.location_id===locationId&&!sale.deleted_at).filter(sale=>{
    const day=saleLocalDate(sale.created_at);
    return period.mode==='all'||(day>=period.startsOn&&day<=period.endsOn);
  }).sort((a,b)=>Date.parse(a.created_at)-Date.parse(b.created_at)||a.sale_number-b.sale_number||a.id.localeCompare(b.id));
  let totalCents=0,pieces=0;
  const methods=new Map<string,{name:string;count:number;totalCents:number}>();
  for(const sale of selected){
    const amount=salesSummaryMoney(sale.total);totalCents=add(totalCents,amount);
    for(const item of sale.items){
      if(!Number.isSafeInteger(item.quantity)||item.quantity<1)throw new Error('Quantità non valida nello storico vendite.');
      pieces=add(pieces,item.quantity);
    }
    const name=sale.payment_method.trim()||'Non indicato',key=name.toLocaleLowerCase('it-IT');
    const method=methods.get(key)||{name,count:0,totalCents:0};
    method.count++;method.totalCents=add(method.totalCents,amount);methods.set(key,method);
  }
  return {sales:selected,count:selected.length,pieces,totalCents,
    methods:[...methods.values()].sort((a,b)=>a.name.localeCompare(b.name,'it')),
    firstDay:selected.length?saleLocalDate(selected[0].created_at):null,
    lastDay:selected.length?saleLocalDate(selected[selected.length-1].created_at):null};
}
